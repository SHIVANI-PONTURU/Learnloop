"""Replay: reconstruct a session's turn-by-turn record from the append-only log.

This is the Phase 2 "a full session can be replayed from the log" criterion —
deterministic reconstruction with NO model calls. If the log is complete, the
transcript can be rebuilt from it alone.
"""
from __future__ import annotations

from . import event_types as et
from .event import TraceEvent


def _clip(s: str, n: int = 100) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + "..."


def summarize_event(ev: TraceEvent) -> str:
    """A one-line, human-readable summary of an event, by type."""
    p = ev.payload
    t = ev.type
    if t == et.SESSION_STARTED:
        return f"session started (model={p.get('model')}, domain={p.get('domain')})"
    if t == et.TASK_LOADED:
        return f"task loaded: {p.get('title')} [{p.get('task_id')}]"
    if t == et.CODE_UPDATED:
        n = len(str(p.get("code", "")).splitlines())
        return f"learner updated code ({n} lines)"
    if t == et.TOOL_CALL:
        return f"run code via {p.get('tool', 'run_python')}"
    if t == et.TOOL_RESULT:
        if p.get("timed_out"):
            return "run result: TIMED OUT"
        rc = p.get("returncode")
        err = [ln for ln in str(p.get("stderr", "")).splitlines() if ln.strip()]
        tail = f" - {err[-1]}" if rc not in (0, None) and err else ""
        return f"run result: exit={rc}{tail}"
    if t == et.HINT_ESCALATED:
        return f"hint escalated {p.get('from_level')}->{p.get('to_level')} ({p.get('name')})"
    if t == et.LEARNER_MESSAGE:
        return f"learner: {_clip(str(p.get('text', '')))}"
    if t == et.TUTOR_MESSAGE:
        who = p.get("agent") or ev.actor
        return f"{who}: {_clip(str(p.get('text', '')))}"
    if t == et.BID:
        speak = "speak" if p.get("wants_to_speak") else "pass"
        return (f"bid {p.get('agent')}: {speak} "
                f"(sal={p.get('salience')}, conf={p.get('confidence')}, status={p.get('status')})")
    if t == et.ARBITRATION_DECISION:
        win = p.get("winner") or "SILENCE"
        return f"arbitrate -> {win} ({p.get('reason')}); eligible={p.get('eligible')}"
    if t == et.CONFIDENCE_STATEMENT:
        return f"confidence: {_clip(str(p.get('text', '')))}"
    if t == et.GUARDRAIL_TRIGGER:
        return f"guardrail: {p.get('rule')}"
    if t == et.SESSION_ENDED:
        return "session ended"
    return f"{t}: {p}"


def reconstruct(events: list[TraceEvent]) -> list[str]:
    """Ordered, human-readable transcript reconstructed purely from the log."""
    return [summarize_event(e) for e in events]
