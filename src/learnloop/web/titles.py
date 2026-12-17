"""AI-generated session titles for the History list, cached per session."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from ..text import clean_agent_text

_LOCK = threading.Lock()

_CANNED = (
    "i've updated my code and run it",
    "i've loaded the starter code and run it",
    "can you give me a hint",
    "i'd like to hear from the",
    "we've gone quiet",
    "the group accepted an agent's offer",
    "i ran it; where should i look",
)

_TITLE_SYSTEM = (
    "You name a programming tutoring session in 3-6 words for a history list. "
    "Given the code the learner ran, any error, and their questions, output ONLY "
    "the title, no quotes, no trailing punctuation, Title Case. Name the TOPIC or "
    "PROBLEM (e.g. 'Factorial Off-by-One Bug', 'Java Loops Practice', "
    "'Reversing a Linked List'), never echo the learner's words verbatim."
)


def _is_canned(text: str) -> bool:
    t = (text or "").strip().lower()
    return not t or any(t.startswith(c) for c in _CANNED)


def _typed_questions(events) -> list[str]:
    out = []
    for e in events:
        if e.type == "learner_message":
            t = (e.payload.get("text") or "").strip()
            if not _is_canned(t):
                out.append(t)
    return out


def _last_code(events) -> str:
    code = ""
    for e in events:
        if e.type == "task_loaded" and e.payload.get("starter_code"):
            code = e.payload["starter_code"]
        elif e.type == "code_updated" and e.payload.get("code"):
            code = e.payload["code"]
        elif e.type == "tool_call" and e.payload.get("script"):
            code = e.payload["script"]
    return code


def _error_sig(events) -> str:
    sig = ""
    for e in events:
        if e.type == "tool_result":
            if e.payload.get("timed_out"):
                sig = "Timeout"
                continue
            stderr = e.payload.get("stderr", "") or ""
            m = re.search(r"([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception))", stderr)
            sig = m.group(1) if m else (sig if e.payload.get("returncode") else "")
    return sig


def _language(events) -> str:
    for e in events:
        if e.type == "tool_call" and e.payload.get("language"):
            return e.payload["language"]
    for e in events:
        if e.type == "session_started" and e.payload.get("language"):
            return e.payload["language"]
    return "python"


def has_real_input(events) -> bool:
    """True if the learner actually did something: typed a real question, ran code, or edited code."""
    for e in events:
        if e.type == "tool_result":
            return True
        if e.type == "code_updated" and (e.payload.get("code") or "").strip():
            return True
        if e.type == "learner_message" and not _is_canned(e.payload.get("text", "")):
            return True
    return False


def content_signature(events) -> str:
    n_q = sum(1 for e in events if e.type == "learner_message" and not _is_canned(e.payload.get("text", "")))
    n_run = sum(1 for e in events if e.type == "tool_result")
    return f"{n_q}:{n_run}:{_error_sig(events)}:{len(_last_code(events))}"


def deterministic_title(events) -> str:
    qs = _typed_questions(events)
    if qs:
        words = qs[0].split()
        title = " ".join(words[:8])
        return title[:60] + ("…" if len(words) > 8 or len(title) > 60 else "")
    lang = _language(events).capitalize()
    err = _error_sig(events)
    if err:
        return f"{lang}: {err} debugging"
    if _last_code(events).strip():
        return f"{lang} code session"
    return "(session)"


def _title_prompt(events) -> str:
    code = _last_code(events)[:1200]
    err = _error_sig(events)
    qs = _typed_questions(events)[:6]
    parts = [f"Language: {_language(events)}"]
    if code.strip():
        parts.append("Code the learner ran:\n" + code)
    if err:
        parts.append(f"Error encountered: {err}")
    if qs:
        parts.append("Learner questions:\n" + "\n".join(f"- {q}" for q in qs))
    return "\n\n".join(parts) + "\n\nTitle:"


def generate_title(llm, events) -> str:
    """One cheap LLM call -> a short title."""
    try:
        resp = llm.complete(system=_TITLE_SYSTEM,
                            messages=[{"role": "user", "content": _title_prompt(events)}],
                            max_tokens=24)
        title = clean_agent_text(resp.text or "").strip().strip('"').splitlines()[0].strip()
        title = re.sub(r"[.\s]+$", "", title)
        return title[:60] if title else deterministic_title(events)
    except Exception:  # noqa: BLE001
        return deterministic_title(events)


class TitleStore:
    def __init__(self, data_dir: Path | None):
        self.path = (Path(data_dir) / "titles.json") if data_dir else None
        self._cache: dict | None = None

    def _load(self) -> dict:
        if self._cache is not None:
            return self._cache
        if self.path and self.path.exists():
            try:
                self._cache = json.loads(self.path.read_text(encoding="utf-8"))
                return self._cache
            except (OSError, json.JSONDecodeError):
                pass
        self._cache = {}
        return self._cache

    def _save(self) -> None:
        if self.path is None:
            return
        with _LOCK:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._cache, ensure_ascii=False, indent=2),
                                 encoding="utf-8")

    def cached(self, sid: str, sig: str) -> str | None:
        rec = self._load().get(sid)
        return rec["title"] if rec and rec.get("sig") == sig else None

    def store(self, sid: str, sig: str, title: str, source: str) -> None:
        self._load()[sid] = {"title": title, "sig": sig, "source": source}
        self._save()

    def title_for(self, sid: str, events, *, llm=None, allow_llm: bool = True) -> str:
        """Return a title from the cache, an LLM if permitted, or a deterministic fallback."""
        sig = content_signature(events)
        hit = self.cached(sid, sig)
        if hit:
            return hit
        if allow_llm and llm is not None:
            title = generate_title(llm, events)
            self.store(sid, sig, title, "llm")
            return title
        return deterministic_title(events)
