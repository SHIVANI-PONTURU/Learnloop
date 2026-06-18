"""Behavioural signals derived PURELY from the trace — no NLP/sentiment.

The Motivator (highest-risk agent) triggers on these and only these. Crucially it
gates on the SAME-ERROR streak, not a bare failing-run count, so a learner doing
fast red/green iteration (changing errors = progress) is not misread as distress.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

EDIT_CHURN_GATE = 5
SAME_ERROR_GATE = 3


@dataclass
class BehaviouralSignals:
    consecutive_failing_runs: int = 0
    same_error_signature_streak: int = 0
    edit_churn: int = 0
    seconds_since_last_action: float = 0.0
    turns_since_progress: int = 0
    runs_this_session: int = 0
    last_error_signature: str = ""

    @property
    def sustained_struggle(self) -> bool:
        """STRONG + SUSTAINED, gated on a *stuck* (same-error) signal."""
        return (
            self.same_error_signature_streak >= SAME_ERROR_GATE
            or self.edit_churn >= EDIT_CHURN_GATE
        )


def error_signature(stderr: str, timed_out: bool = False) -> str:
    """A coarse fingerprint of a failure (exception type / 'Timeout')."""
    if timed_out:
        return "Timeout"
    lines = [ln.strip() for ln in (stderr or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    last = lines[-1]
    m = re.search(r"([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception))", last)
    return m.group(1) if m else last[:40]


def _result_ok(payload: dict) -> bool:
    return payload.get("returncode") == 0 and not payload.get("timed_out")


def derive_signals(events) -> BehaviouralSignals:
    """Compute signals from a chronological list of trace events (duck-typed:
    each has ``.type`` and ``.payload``)."""
    sig = BehaviouralSignals()
    results = [e for e in events if e.type == "tool_result"]
    sig.runs_this_session = len(results)
    sig.edit_churn = sum(1 for e in events if e.type == "code_updated")

    streak = 0
    same = 0
    last_sig = ""
    for e in reversed(results):
        if _result_ok(e.payload):
            break
        streak += 1
        es = error_signature(e.payload.get("stderr", ""), bool(e.payload.get("timed_out")))
        if same == 0:
            last_sig, same = es, 1
        elif es == last_sig:
            same += 1
        else:
            break  # error changed -> the "stuck" streak ends
    sig.consecutive_failing_runs = streak
    sig.same_error_signature_streak = same
    sig.turns_since_progress = streak
    sig.last_error_signature = last_sig
    return sig
