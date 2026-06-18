"""Event-driven eligibility — computed in pure Python BEFORE any LLM call.

This is both the primary audit gate and the primary budget throttle: an ineligible
agent is never invoked and costs nothing. "hard" tags mark triggers (a real failing
test, the learner's first turn) that must not be silenced by the speak-floor when a
single, genuinely-needed agent is the only live candidate.
"""
from __future__ import annotations

from .state import PLAN_GAP, TurnState

AGENTS = ("critic", "debugger", "planner", "motivator", "solver")


def eligibility(state: TurnState) -> dict[str, tuple[bool, tuple]]:
    """Return {agent: (eligible, tags)} for the five workers (Coordinator arbitrates)."""
    lr = state.last_result
    out: dict[str, tuple[bool, tuple]] = {}

    # Critic: code just written and it RUNS (working-but-maybe-flawed). Failing code
    # is the Debugger's lane, so the two are mutually exclusive by construction.
    crit = state.code_changed and lr is not None and lr.ok
    out["critic"] = (crit, ("code_ok",) if crit else ())

    # Debugger: a real failure (non-zero exit, stderr, or timeout). Hard trigger.
    dbg = lr is not None and not lr.ok
    out["debugger"] = (dbg, ("failing_run", "hard") if dbg else ())

    # Planner: planning moments. Turn 0 is a hard trigger (always answer turn 1).
    plan_hard = state.turn_index == 0
    plan = (
        plan_hard
        or state.planning_intent
        or (state.signals.turns_since_progress >= PLAN_GAP and not (lr is not None and not lr.ok))
    )
    if plan_hard:
        ptags: tuple = ("turn0", "hard")
    elif plan:
        ptags = ("planning",)
    else:
        ptags = ()
    out["planner"] = (plan, ptags)

    # Motivator: sustained BEHAVIOURAL struggle, respecting the cooldown.
    mot = state.signals.sustained_struggle and not state.motivator_on_cooldown
    out["motivator"] = (mot, ("sustained_struggle",) if mot else ())

    # Solver: earned / explicit-request gate (never turn 0).
    solv = state.solver_gate_open
    out["solver"] = (solv, ("solver_gate",) if solv else ())

    return out


def eligible_agents(state: TurnState) -> list[str]:
    return [a for a, (ok, _tags) in eligibility(state).items() if ok]
