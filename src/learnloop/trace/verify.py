"""The one-speaker invariant check — makes the explainability claim falsifiable.

Pure (no config/LLM): given a list of trace events, confirm that every
arbitration_decision is honoured by the message log — silence has no message, and a
winner has exactly one message by that agent. Keyed per decision so it survives the
Phase 5 multi-round seam.
"""
from __future__ import annotations

from . import event_types as et


def check_one_speaker(events) -> tuple[bool, list[str]]:
    problems: list[str] = []
    by_cause: dict[str, list] = {}
    for e in events:
        if e.type == et.TUTOR_MESSAGE and e.caused_by:
            by_cause.setdefault(e.caused_by, []).append(e)

    for d in (e for e in events if e.type == et.ARBITRATION_DECISION):
        winner = d.payload.get("winner")
        children = by_cause.get(d.id, [])
        if winner is None:
            if children:
                problems.append(f"{d.id}: SILENCE but {len(children)} message(s) attached")
        elif len(children) != 1:
            problems.append(f"{d.id}: winner={winner} but {len(children)} message(s) attached")
        elif (children[0].payload.get("agent") or children[0].actor) != winner:
            problems.append(f"{d.id}: winner={winner} but message is by {children[0].actor}")
    return (not problems, problems)
