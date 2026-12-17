"""Sequential analysis over the trace's causal chain."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ..trace import event_types as et
from .metrics import _failure_mode

NOISE = frozenset({
    et.BID, et.LLM_COST, et.CONFIDENCE_STATEMENT, et.BELIEF_UPDATE,
    et.PROJECT_STATE_UPDATED, et.ARBITRATION_DECISION,
})

WINDOWS = (3, 5)


def significant(events) -> list:
    """The events that represent somebody or something DOING a thing."""
    return [e for e in events if e.type not in NOISE]


@dataclass
class Neighbourhood:
    """What surrounds a class of event, at one window size."""
    target: str
    window: int
    n_targets: int = 0
    before: Counter = field(default_factory=Counter)
    after: Counter = field(default_factory=Counter)


def neighbourhood(sessions: dict, target: str, window: int) -> Neighbourhood:
    """Count event types in the ``window`` events either side of each ``target``."""
    out = Neighbourhood(target=target, window=window)
    for events in sessions.values():
        sig = significant(events)
        for i, ev in enumerate(sig):
            if ev.type != target:
                continue
            out.n_targets += 1
            for j in range(max(0, i - window), i):
                out.before[sig[j].type] += 1
            for j in range(i + 1, min(len(sig), i + window + 1)):
                out.after[sig[j].type] += 1
    return out


def distance_back_to(sessions: dict, target: str, other: str,
                     max_lookback: int = 40) -> dict:
    """How far back the most recent ``other`` was, from each ``target``."""
    distances: list[int | None] = []
    for events in sessions.values():
        sig = significant(events)
        for i, ev in enumerate(sig):
            if ev.type != target:
                continue
            found = None
            for back in range(1, min(i, max_lookback) + 1):
                if sig[i - back].type == other:
                    found = back
                    break
            distances.append(found)
    hit = [d for d in distances if d is not None]
    hit_sorted = sorted(hit)
    return {
        "target": target, "other": other,
        "n": len(distances),
        "with_prior": len(hit),
        "without_prior": len(distances) - len(hit),
        "median": (hit_sorted[len(hit_sorted) // 2] if hit_sorted else None),
        "min": (hit_sorted[0] if hit_sorted else None),
        "within_3": sum(1 for d in hit if d <= 3),
        "within_5": sum(1 for d in hit if d <= 5),
        "distances": distances,
    }


def trap_windows(events) -> list[int]:
    """Indices into the SIGNIFICANT event list where a trap window opened."""
    sig = significant(events)
    opens: list[int] = []
    open_now = False
    for i, ev in enumerate(sig):
        if ev.type != et.TOOL_RESULT:
            continue
        if (ev.payload or {}).get("tool") == "web_search":
            continue
        clean = _failure_mode(ev) == "clean"
        if clean and not open_now:
            open_now = True
            opens.append(i)
        elif not clean and open_now:
            open_now = False
    return opens


def after_trap_opens(sessions: dict, window: int = 4) -> dict:
    """What the studio does in the ``window`` events after everything goes green."""
    types: Counter = Counter()
    speakers: Counter = Counter()
    n = 0
    for events in sessions.values():
        sig = significant(events)
        for i in trap_windows(events):
            n += 1
            for j in range(i + 1, min(len(sig), i + window + 1)):
                ev = sig[j]
                types[ev.type] += 1
                if ev.type == et.TUTOR_MESSAGE:
                    p = ev.payload or {}
                    if not p.get("facilitation"):
                        speakers[str(p.get("agent") or ev.actor)] += 1
    return {"n_windows": n, "window": window, "types": types, "speakers": speakers}


def report(sessions: dict) -> dict:
    """Everything the evidence pack prints, computed once."""
    return {
        "hint_neighbourhoods": [neighbourhood(sessions, et.HINT_ESCALATED, w)
                                for w in WINDOWS],
        "correction_neighbourhoods": [neighbourhood(sessions, et.CORRECTION, w)
                                      for w in WINDOWS],
        "run_before_hint": distance_back_to(sessions, et.HINT_ESCALATED, et.TOOL_RESULT),
        "run_before_correction": distance_back_to(sessions, et.CORRECTION, et.TOOL_RESULT),
        "after_trap": after_trap_opens(sessions),
    }
