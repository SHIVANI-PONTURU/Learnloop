"""Behaviour shared by every live session, personal or group."""
from __future__ import annotations

import logging

from ..execution.runner import ExecutionResult
from ..trace import Tracer, event_types as et

logger = logging.getLogger(__name__)


def run_snapshot(last_result: ExecutionResult | None) -> dict | None:
    """The run panel's view of the most recent execution."""
    lr = last_result
    if lr is None:
        return None
    return {"stdout": lr.stdout, "stderr": lr.stderr, "returncode": lr.returncode,
            "timed_out": lr.timed_out, "duration_s": round(lr.duration_s, 3),
            "ok": lr.ok, "summary": lr.summary()}


def engine_state(engine) -> dict:
    """The snapshot fields both session kinds expose, read off the engine."""
    state = getattr(engine, "state", None)
    code = getattr(engine, "code", None) or getattr(state, "code", "") or ""
    hint_level = (getattr(engine, "hint_level", None)
                  or getattr(state, "hint_level", 0) or 0)
    until = getattr(state, "dismissed_until", None) or {}
    turn = getattr(state, "turn_index", 0)
    tracker = getattr(engine, "cost_tracker", None)
    report = getattr(engine, "last_report", None)
    return {
        "language": getattr(engine, "language", "python"),
        "code": code,
        "hint_level": hint_level,
        "last_run": run_snapshot(getattr(engine, "last_result", None)),
        "test_report": report.to_payload() if report is not None else None,
        "cost": tracker.totals() if tracker is not None else None,
        "pending_approval": getattr(engine, "pending_approval", None),
        "dismissed": {a: u for a, u in until.items() if turn < u},
    }


def guard(tracer: Tracer | None, fn, *, rule: str = "engine_error"):
    """Run one engine action; surface a fault into the trace instead of a 500."""
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        logger.warning("%s: %s", rule, exc, exc_info=True)
        if tracer is not None:
            tracer.emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER,
                        payload={"rule": rule, "error": f"{type(exc).__name__}: {exc}"})
        return None
