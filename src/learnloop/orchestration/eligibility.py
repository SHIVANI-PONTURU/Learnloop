"""Event-driven eligibility, computed in pure Python BEFORE any LLM call."""
from __future__ import annotations

from .state import PLAN_GAP, TurnState

AGENTS = ("critic", "debugger", "planner", "motivator", "solver")

_ASK_HINTS = ("?", "learn", "explain", "teach", "what is", "what are", "how do",
              "how does", "understand", "concept", "help")

RESERVATION_TAGS = frozenset({
    "hint_request", "verify", "confusion", "disengaged", "summoned",
})


def reservation(elig: dict[str, tuple[bool, tuple]]) -> str:
    """The agent a turn was RESERVED for, or "" if it was an open turn."""
    for agent, (ok, tags) in elig.items():
        if ok and RESERVATION_TAGS.intersection(tags):
            return agent
    return ""


def eligibility(state: TurnState) -> dict[str, tuple[bool, tuple]]:
    """Return {agent: (eligible, tags)} for the five workers (Coordinator arbitrates)."""
    lr = state.last_result
    out: dict[str, tuple[bool, tuple]] = {}

    crit = state.code_changed and lr is not None and lr.ok
    out["critic"] = (crit, ("code_ok", "hard") if crit else ())

    dbg = lr is not None and not lr.ok
    out["debugger"] = (dbg, ("failing_run", "hard") if dbg else ())

    plan_hard = state.turn_index == 0
    project_tag = ""
    if state.project_phase in ("eliciting", "converging"):
        project_tag = "project_scoping"
    elif state.project_phase == "agreed":
        project_tag = "project_assign"
    elif state.project_phase == "revising":
        project_tag = "project_revise"
    plan = (
        plan_hard
        or bool(project_tag)
        or state.planning_intent
        or state.concept_intent
        or (state.signals.turns_since_progress >= PLAN_GAP and not (lr is not None and not lr.ok))
    )
    if plan_hard:
        ptags: tuple = ("turn0", "hard") + (("concept",) if state.concept_intent else ())
        if project_tag:
            ptags += (project_tag,)
    elif plan:
        ptags = ()
        if state.planning_intent:
            ptags += ("planning",)
        if state.concept_intent:
            ptags += ("concept", "hard")
        if project_tag:
            ptags += (project_tag,) + (("hard",) if project_tag != "project_scoping" else ())
        if not ptags:
            ptags = ("planning",)
    else:
        ptags = ()
    out["planner"] = (plan, ptags)

    mot = (state.signals.sustained_struggle
           and not state.motivator_on_cooldown
           and not state.explicit_request)
    out["motivator"] = (mot, ("sustained_struggle",) if mot else ())

    solv = state.solver_gate_open
    direct = ("direct_answer",) if (solv and state.solver_direct_unlocked) else ()
    out["solver"] = (solv, (("solver_gate",) + direct) if solv else ())

    if (state.explicit_request == "hint" and out["solver"][0]
            and "solver" not in state.dismissed):
        out = {a: ((True, ("hint_request", "hard") + direct) if a == "solver" else (False, ()))
               for a in out}

    if (state.verify_intent and not state.explicit_request
            and state.last_speaker and state.last_speaker in out
            and state.last_speaker not in state.dismissed):
        out = {a: ((True, ("verify", "hard")) if a == state.last_speaker else (False, ()))
               for a in out}

    if (state.confusion_intent and not state.explicit_request
            and "planner" not in state.dismissed):
        out = {a: ((True, ("confusion", "concept", "hard")) if a == "planner" else (False, ()))
               for a in out}

    if (state.disengaged_intent and not state.explicit_request
            and "motivator" not in state.dismissed):
        out = {a: ((True, ("disengaged", "hard")) if a == "motivator" else (False, ()))
               for a in out}

    for a in state.dismissed:
        if a in out:
            out[a] = (False, ())

    others_live = any(ok for a, (ok, _t) in out.items() if a != "planner")

    if (others_live and not reservation(out)
            and not any(ok for a, (ok, _t) in out.items()
                        if a not in ("planner", "motivator"))):
        others_live = False

    if not others_live and not out["planner"][0] and "planner" not in state.dismissed:
        msg = (state.learner_message or "").lower()
        tag = "direct_ask" if any(h in msg for h in _ASK_HINTS) else "fallback"
        out["planner"] = (True, (tag, "hard"))

    if state.summoned and state.summoned in out and state.summoned != "solver":
        out = {a: ((True, ("summoned", "hard")) if a == state.summoned else (False, ()))
               for a in out}

    return out


def eligible_agents(state: TurnState) -> list[str]:
    return [a for a, (ok, _tags) in eligibility(state).items() if ok]
