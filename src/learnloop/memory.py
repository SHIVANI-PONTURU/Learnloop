"""Cross-session learner memory: the missing layer, built ON the trace."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

_LOCK = threading.Lock()
_MAX_SESSIONS_KEPT = 50


def _first(events, etype):
    return next((e for e in events if e.type == etype), None)


def distill_session(session_id: str, events) -> dict | None:
    """One deterministic summary of a session's trace, or None if the learner did nothing."""
    learner_msgs = [e for e in events if e.type == "learner_message"]
    if not learner_msgs:
        return None

    started = _first(events, "session_started")
    task = _first(events, "task_loaded")
    runs = [e for e in events if e.type == "tool_result"]
    fails = [e for e in runs if e.payload.get("returncode") != 0 or e.payload.get("timed_out")]
    errors: list[str] = []
    for e in fails:
        stderr = e.payload.get("stderr", "") or ""
        m = re.search(r"([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception))", stderr)
        sig = "Timeout" if e.payload.get("timed_out") else (m.group(1) if m else "")
        if sig and sig not in errors:
            errors.append(sig)
    languages = sorted({e.payload.get("language", "python")
                        for e in events if e.type == "tool_call"})
    spoke: dict[str, int] = {}
    for e in events:
        if e.type == "tutor_message":
            a = e.payload.get("agent") or e.actor
            spoke[a] = spoke.get(a, 0) + 1
    hints = max((e.payload.get("to_level", 0) for e in events if e.type == "hint_escalated"),
                default=0)
    solved = any(r.payload.get("returncode") == 0 and not r.payload.get("timed_out")
                 for r in runs[-1:])
    corrections = sum(1 for e in events if e.type == "correction")
    mode = (started.payload.get("mode") if started else None) or "personal"

    return {
        "session_id": session_id,
        "started": getattr(events[0], "ts", ""),
        "mode": mode,
        "task": (task.payload.get("title") if task else None) or "(free-form)",
        "languages": languages or ["python"],
        "learner_messages": len(learner_msgs),
        "runs": len(runs),
        "failing_runs": len(fails),
        "error_signatures": errors[:5],
        "max_hint_level": hints,
        "agents_spoken": spoke,
        "corrections": corrections,
        "outcome": "solved" if (runs and solved) else ("unsolved" if runs else "no_runs"),
    }


def summary_line(s: dict) -> str:
    """One human/LLM-readable line per remembered session."""
    errs = f"; stuck on {', '.join(s['error_signatures'])}" if s["error_signatures"] else ""
    hint = f"; climbed to hint level {s['max_hint_level']}" if s["max_hint_level"] else ""
    return (f"- [{s['mode']}] {s['task']} ({'/'.join(s['languages'])}): "
            f"{s['runs']} runs, outcome {s['outcome']}{errs}{hint}; "
            f"{s['learner_messages']} messages, {s['corrections']} corrections.")


class MemoryStore:
    """Per-learner JSON store of distilled session summaries."""

    def __init__(self, memory_dir: Path | None, *, enabled: bool = True, settings=None):
        self.dir = Path(memory_dir) if memory_dir else None
        self.enabled = enabled and self.dir is not None
        self.settings = settings

    def _path(self, learner_id: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", learner_id or "anonymous")
        return self.dir / f"{safe}.json"

    def _load(self, learner_id: str) -> dict:
        p = self._path(learner_id)
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                pass
        return {"learner_id": learner_id, "sessions": []}

    def known_sessions(self, learner_id: str) -> set[str]:
        if not self.enabled:
            return set()
        return {s["session_id"] for s in self._load(learner_id)["sessions"]}

    def remember_session(self, learner_id: str, session_id: str, events) -> dict | None:
        """Distill and persist one session (idempotent per session id)."""
        if not self.enabled:
            return None
        summary = distill_session(session_id, events)
        if summary is None:
            return None
        recap = self._llm_recap(summary, events)
        if recap:
            summary["recap"] = recap
        with _LOCK:
            data = self._load(learner_id)
            data["sessions"] = [s for s in data["sessions"] if s["session_id"] != session_id]
            data["sessions"].append(summary)
            data["sessions"] = data["sessions"][-_MAX_SESSIONS_KEPT:]
            self.dir.mkdir(parents=True, exist_ok=True)
            self._path(learner_id).write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return summary

    def _llm_recap(self, summary: dict, events) -> str:
        """Optional one-paragraph recap from a SMALL model. "" unless switched on."""
        if not getattr(self, "settings", None):
            return ""
        s = self.settings
        if not (getattr(s, "memory_llm_summary", False) and getattr(s, "memory_summary_model", "")):
            return ""
        from .llm.mantle_small import complete_small
        facts = summary_line(summary).lstrip("- ")
        prompt = (
            "Rewrite these facts about one past coding-tutoring session as two short "
            "sentences addressed to the learner, starting with 'Last time'. State only "
            "what the facts say. No praise, no advice, no invented detail.\n\n"
            f"Facts: {facts}"
        )
        return complete_small(
            prompt, model=s.memory_summary_model, region=getattr(s, "aws_region", "us-east-1"),
            max_tokens=getattr(s, "memory_summary_max_tokens", 220),
            system="You write terse, factual session recaps for a learner.",
        )

    def sessions(self, learner_id: str) -> list[dict]:
        return self._load(learner_id)["sessions"] if self.enabled else []

    def context_block(self, learner_id: str, *, max_sessions: int = 3) -> str:
        """The [PAST SESSIONS] block injected beside the learner model."""
        if not self.enabled:
            return ""
        recent = self.sessions(learner_id)[-max_sessions:]
        if not recent:
            return ""
        lines = "\n".join(summary_line(s) for s in recent)
        return ("[PAST SESSIONS] (what this learner did before, use it to build on "
                "prior work and avoid re-explaining what they already solved; every "
                "line is distilled from real session traces)\n"
                f"{lines}\n[END PAST SESSIONS]")
