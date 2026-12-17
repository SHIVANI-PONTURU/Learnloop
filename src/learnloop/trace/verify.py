"""The one-speaker invariant check, which makes the explainability claim falsifiable."""
from __future__ import annotations

from . import event_types as et


def check_one_speaker(events) -> tuple[bool, list[str]]:
    problems: list[str] = []
    by_cause: dict[str, list] = {}
    for e in events:
        if e.type == et.TUTOR_MESSAGE and e.caused_by and e.actor != et.COORDINATOR:
            by_cause.setdefault(e.caused_by, []).append(e)

    suppressed: set[str] = set()
    pause_to_decision = {e.id: e.caused_by for e in events
                         if e.type == et.HITL_PAUSE and e.caused_by}
    for e in events:
        if (e.type == et.HITL_RESUME and not e.payload.get("accepted")
                and e.caused_by in pause_to_decision):
            suppressed.add(pause_to_decision[e.caused_by])
        if (e.type == et.GUARDRAIL_TRIGGER and e.caused_by
                and str(e.payload.get("rule", "")).startswith("output_rail:")):
            suppressed.add(e.caused_by)

    for d in (e for e in events if e.type == et.ARBITRATION_DECISION):
        winner = d.payload.get("winner")
        children = by_cause.get(d.id, [])
        if winner is None:
            if children:
                problems.append(f"{d.id}: SILENCE but {len(children)} message(s) attached")
        elif d.id in suppressed:
            if children:
                problems.append(f"{d.id}: winner={winner} was overridden/suppressed but a message still landed")
        elif len(children) != 1:
            problems.append(f"{d.id}: winner={winner} but {len(children)} message(s) attached")
        elif (children[0].payload.get("agent") or children[0].actor) != winner:
            problems.append(f"{d.id}: winner={winner} but message is by {children[0].actor}")
    return (not problems, problems)
