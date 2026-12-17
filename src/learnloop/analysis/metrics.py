"""BUILD ITEM B4: every RQ1/RQ3/RQ4 measure, computed from one trace."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime

from ..trace import event_types as et

from ..orchestration.orchestrator import _REQUEST_SOLVE

_ACK = re.compile(
    r"^\s*(ok(ay)?|k|kk|yes|yep|yeah|yh|no|nope|sure|thanks|thank you|ta|nice|cool|"
    r"great|good|got it|gotcha|right|sounds good|makes sense|agreed|true|done|"
    r"lol|haha|\+1|👍|✅)\b[\s.!,]*$",
    re.IGNORECASE)

_TRIVIAL_CODE = re.compile(r"^\s*([})\]]+:?|else:|try:|pass|return|import \w+|#.*)?\s*$")

_FENCE = re.compile(r"```[a-zA-Z0-9_+-]*\n(.*?)```", re.DOTALL)

PROMPTED_WINDOW = 12


@dataclass(frozen=True)
class SubstanceWeights:
    """How much each kind of act counts toward a member's contribution."""
    code_edit: float = 3.0
    run: float = 2.0
    correction: float = 3.0
    substantive_message: float = 2.0
    ordinary_message: float = 1.0
    acknowledgement: float = 0.2
    hint_request: float = 0.5
    sub_goal_taken: float = 1.0


DEFAULT_WEIGHTS = SubstanceWeights()


def _f(ev, name, default=None):
    """One field off an event, whether it arrived as a TraceEvent or as a dict."""
    if isinstance(ev, dict):
        return ev.get(name, default)
    return getattr(ev, name, default)


def _ts(raw: str) -> datetime | None:
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _who(ev) -> str:
    """The acting member's display name, or "" when the event is not a person's."""
    return str((ev.payload or {}).get("learner") or "")


def _text(ev) -> str:
    return str((ev.payload or {}).get("text") or "")


def _code_lines(text: str) -> list[str]:
    """Non-trivial lines from every fenced block in a message."""
    out = []
    for block in _FENCE.findall(text or ""):
        for line in block.splitlines():
            norm = " ".join(line.split())
            if norm and not _TRIVIAL_CODE.match(line):
                out.append(norm)
    return out


def _is_substantive(text: str) -> bool:
    """A reasoning turn rather than an acknowledgement."""
    t = (text or "").strip()
    if not t or _ACK.match(t):
        return False
    return "?" in t or "```" in t or len(t.split()) >= 8


def _shannon(weights: list[float]) -> tuple[float | None, float | None]:
    """(raw entropy in bits, normalised 0-1) over a contribution distribution."""
    total = sum(w for w in weights if w > 0)
    live = [w for w in weights if w > 0]
    if total <= 0 or len(live) < 2:
        return None, None
    h = -sum((w / total) * math.log2(w / total) for w in live)
    return round(h, 4), round(h / math.log2(len(weights)), 4)


def _gini(weights: list[float]) -> float | None:
    """Reported as a cross-check only."""
    xs = sorted(float(w) for w in weights)
    n = len(xs)
    if n < 2 or sum(xs) <= 0:
        return None
    cum = sum((i + 1) * x for i, x in enumerate(xs))
    return round((2 * cum) / (n * sum(xs)) - (n + 1) / n, 4)


def _failure_mode(ev) -> str:
    """What was on screen after a run: "loud", "silent", or "clean"."""
    p = ev.payload or {}
    if p.get("timed_out") or int(p.get("returncode", 0) or 0) != 0:
        return "loud"
    out = f"{p.get('stdout', '')}"
    if re.search(r"\bFAIL(ED)?\b|\bwrong\b|\bexpected\b.*\bgot\b", out, re.IGNORECASE):
        return "silent"
    cases = p.get("cases")
    if isinstance(cases, list) and any((c or {}).get("status") == "failed" for c in cases):
        return "loud"
    return "clean"


def learner_names(events) -> dict[str, str]:
    """learner_id -> display name, from the trace's own ``member_joined`` events."""
    out: dict[str, str] = {}
    for ev in events:
        if _f(ev, "type") != et.MEMBER_JOINED:
            continue
        p = _f(ev, "payload") or {}
        lid, name = str(p.get("learner_id") or ""), str(p.get("name") or "")
        if lid and name:
            out[lid] = name
    return out


def belief_updates_by_learner(events) -> dict[str, list[dict]]:
    """Every ``belief_update`` in a trace, grouped by WHOSE model it changed."""
    events = list(events)
    by_name = {v: k for k, v in learner_names(events).items()}

    owner: dict[str, str] = {}
    for ev in events:
        eid = _f(ev, "id")
        p = _f(ev, "payload") or {}
        if not eid:
            continue
        lid = str(p.get("learner_id") or "") or by_name.get(str(p.get("learner") or ""), "")
        if lid:
            owner[eid] = lid

    out: dict[str, list[dict]] = {}
    for ev in events:
        if _f(ev, "type") != et.BELIEF_UPDATE:
            continue
        p = dict(_f(ev, "payload") or {})
        lid = str(p.get("learner_id") or "") or owner.get(str(_f(ev, "caused_by") or ""), "")
        p.setdefault("id", _f(ev, "id"))
        p.setdefault("ts", _f(ev, "ts"))
        p.setdefault("caused_by", _f(ev, "caused_by"))
        out.setdefault(lid, []).append(p)
    return out


@dataclass
class _Member:
    name: str
    weight: float = 0.0
    messages: int = 0
    substantive: int = 0
    acks: int = 0
    edits: int = 0
    runs: int = 0
    hints: int = 0
    corrections: int = 0
    corrections_button: int = 0
    corrections_keyword: int = 0
    corrections_prompted: int = 0
    corrections_spontaneous: int = 0
    sub_goals_owned: list = field(default_factory=list)
    task_dumps: int = 0
    belief_updates: int = 0
    copies: int = 0
    copied_event_lines: int = 0
    copied_from: dict = field(default_factory=dict)
    copied_lines: int = 0
    added_lines: int = 0
    first_ts: str = ""
    last_ts: str = ""


def session_metrics(events, *, weights: SubstanceWeights = DEFAULT_WEIGHTS) -> dict:
    """Every B4 measure for one session."""
    events = list(events)
    members: dict[str, _Member] = {}
    claims: list[dict] = []

    def m(name: str) -> _Member:
        if name not in members:
            members[name] = _Member(name=name)
        return members[name]

    last_run_ok: bool | None = None
    last_failure_mode = "none"
    trap_open = False
    trap_windows: list[dict] = []
    agent_code: list[tuple[int, str, str]] = []
    pending_claim: dict | None = None
    unverified = 0
    verified = 0
    hint_max = 0
    escalations = 0
    direct_unlocks = 0
    nudges = 0
    last_nudge_index = -1
    silent_standins = 0
    session_id = ""
    started = ended = ""
    sub_goals_defined: list = []
    planner_suggestions = 0
    accepted_suggestions = 0
    planner_suggested_goals: set = set()
    allocations = 0
    allocations_with_suggestion = 0
    owned_goal_ids: set = set()

    for i, ev in enumerate(events):
        session_id = session_id or ev.session_id
        started = started or ev.ts
        ended = ev.ts
        who, p = _who(ev), (ev.payload or {})

        if who:
            person = m(who)
            person.first_ts = person.first_ts or ev.ts
            person.last_ts = ev.ts

        if ev.type == et.LEARNER_MESSAGE:
            if p.get("hidden"):
                continue
            person = m(who or "learner")
            person.messages += 1
            body = _text(ev)
            if _ACK.match(body.strip()):
                person.acks += 1
                person.weight += weights.acknowledgement
            elif _is_substantive(body):
                person.substantive += 1
                person.weight += weights.substantive_message
            else:
                person.weight += weights.ordinary_message
            low = body.lower()
            if any(k in low for k in _REQUEST_SOLVE):
                person.task_dumps += 1
            if pending_claim is not None:
                pending_claim["accepted_unverified"] = True
                unverified += 1
                pending_claim = None

        elif ev.type == et.CODE_UPDATED:
            person = m(who or "learner")
            person.edits += 1
            person.weight += weights.code_edit
            new_lines = [" ".join(ln.split()) for ln in str(p.get("code") or "").splitlines()]
            new_lines = [ln for ln in new_lines if ln and not _TRIVIAL_CODE.match(ln)]
            agent_lines = {line for _idx, _a, line in agent_code}
            person.added_lines += len(new_lines)
            person.copied_lines += sum(1 for ln in new_lines if ln in agent_lines)
            if pending_claim is not None and not pending_claim["verified"]:
                pending_claim["accepted_unverified"] = True
                unverified += 1
                pending_claim = None

        elif ev.type == et.TOOL_RESULT:
            person = m(who) if who else None
            if person is not None:
                person.runs += 1
                person.weight += weights.run
            last_failure_mode = _failure_mode(ev)
            last_run_ok = last_failure_mode == "clean"
            if pending_claim is not None:
                pending_claim["verified"] = True
                verified += 1
                pending_claim = None
            if last_run_ok and not trap_open:
                trap_open = True
                trap_windows.append({"opened_at": ev.ts, "opened_index": i,
                                     "closed_at": "", "claims": 0})
            elif not last_run_ok and trap_open:
                trap_open = False
                trap_windows[-1]["closed_at"] = ev.ts

        elif ev.type == et.HINT_ESCALATED:
            escalations += 1
            hint_max = max(hint_max, int(p.get("to_level", 0) or 0))
            if who:
                person = m(who)
                person.hints += 1
                person.weight += weights.hint_request

        elif ev.type == et.CHALLENGE_PROMPTED:
            nudges += 1
            last_nudge_index = i

        elif ev.type == et.CORRECTION:
            name = str(p.get("learner") or who or "learner")
            person = m(name)
            person.corrections += 1
            person.weight += weights.correction
            if p.get("route") == "keyword":
                person.corrections_keyword += 1
            else:
                person.corrections_button += 1
            if last_nudge_index >= 0 and (i - last_nudge_index) <= PROMPTED_WINDOW:
                person.corrections_prompted += 1
            else:
                person.corrections_spontaneous += 1

        elif ev.type == et.CODE_COPIED:
            person = m(str(p.get("learner") or who or "learner"))
            person.copies += 1
            person.copied_event_lines += int(p.get("lines", 0) or 0)
            src = str(p.get("agent") or "unknown")
            person.copied_from[src] = person.copied_from.get(src, 0) + 1

        elif ev.type == et.SUB_GOAL_PROPOSED:
            if p.get("source") in ("task", "learner"):
                sub_goals_defined = [g.get("id") for g in (p.get("sub_goals") or [])]
            elif p.get("source") == "planner":
                planner_suggestions += 1
                for g in (p.get("sub_goals") or []):
                    if g.get("proposed_owner") and g.get("id"):
                        planner_suggested_goals.add(g["id"])

        elif ev.type == et.SUB_GOAL_ASSIGNED:
            owner = str(p.get("owner") or "")
            allocations += 1
            if p.get("planner_suggested"):
                allocations_with_suggestion += 1
            if p.get("sub_goal"):
                owned_goal_ids.add(p["sub_goal"])
            if owner:
                person = m(owner)
                if p.get("sub_goal") not in person.sub_goals_owned:
                    person.sub_goals_owned.append(p.get("sub_goal"))
                    person.weight += weights.sub_goal_taken
            if p.get("accepted_planner_suggestion"):
                accepted_suggestions += 1

        elif ev.type == et.TUTOR_MESSAGE:
            agent = str(p.get("agent") or ev.actor)
            body = _text(ev)
            if p.get("facilitation"):
                silent_standins += 1
                continue
            for line in _code_lines(body):
                agent_code.append((i, agent, line))
            claim = {
                "event_id": ev.id, "ts": ev.ts, "agent": agent,
                "text": body,
                "words": len(body.split()),
                "confidence": None, "grounded": None, "grounded_in": [],
                "grounding_source": None,
                "hint_level": hint_max,
                "last_run": ("none" if last_run_ok is None
                             else "pass" if last_run_ok else "fail"),
                "failure_mode_on_screen": last_failure_mode,
                "in_trap_window": bool(trap_open),
                "verified": False, "accepted_unverified": False,
            }
            if trap_open and trap_windows:
                trap_windows[-1]["claims"] += 1
            claims.append(claim)
            pending_claim = claim

        elif ev.type == et.CONFIDENCE_STATEMENT:
            target = next((c for c in reversed(claims)
                           if c["event_id"] in (ev.refs or []) or c["event_id"] == ev.caused_by),
                          claims[-1] if claims else None)
            if target is not None:
                target["confidence"] = p.get("confidence")
                target["grounded"] = bool(p.get("grounded"))
                target["grounded_in"] = list(p.get("grounded_in") or [])
                target["grounding_source"] = str(
                    p.get("grounding_source")
                    or ("execution" if p.get("grounded") else "none"))

    if trap_open and trap_windows:
        trap_windows[-1]["closed_at"] = ended

    direct_unlocks = sum(
        1 for ev in events if ev.type == et.BID
        and "direct_answer" in list((ev.payload or {}).get("tags") or []))

    names = learner_names(events)
    belief_by_learner = belief_updates_by_learner(events)
    for lid, ups in belief_by_learner.items():
        who = names.get(lid, "")
        if who:
            m(who).belief_updates += len(ups)
    belief_unattributed = len(belief_by_learner.get("", []))

    order = sorted(members.values(), key=lambda x: -x.weight)
    ws = [x.weight for x in order]
    entropy, entropy_norm = _shannon(ws)
    t0, t1 = _ts(started), _ts(ended)

    member_rows = []
    for x in order:
        member_rows.append({
            "session_id": session_id, "member": x.name,
            "substance_weight": round(x.weight, 2),
            "share": round(x.weight / sum(ws), 4) if sum(ws) else None,
            "messages": x.messages, "substantive_messages": x.substantive,
            "acknowledgements": x.acks,
            "code_edits": x.edits, "runs": x.runs,
            "hint_requests": x.hints,
            "corrections": x.corrections,
            "corrections_button": x.corrections_button,
            "corrections_keyword": x.corrections_keyword,
            "corrections_prompted": x.corrections_prompted,
            "corrections_spontaneous": x.corrections_spontaneous,
            "task_dumping_requests": x.task_dumps,
            "belief_updates": x.belief_updates,
            "sub_goals_owned": len(x.sub_goals_owned),
            "sub_goal_ids": ";".join(str(s) for s in x.sub_goals_owned),
            "copy_clicks": x.copies,
            "copy_click_lines": x.copied_event_lines,
            "copied_from": ";".join(f"{k}:{v}" for k, v in sorted(x.copied_from.items())),
            "copied_from_solver": x.copied_from.get("solver", 0),
            "lines_added": x.added_lines,
            "lines_copied_from_agent_inferred": x.copied_lines,
            "copy_paste_ratio_inferred": (round(x.copied_lines / x.added_lines, 4)
                                          if x.added_lines else None),
            "first_seen": x.first_ts, "last_seen": x.last_ts,
        })

    session = {
        "session_id": session_id,
        "started": started, "ended": ended,
        "minutes_on_task": (round((t1 - t0).total_seconds() / 60.0, 2)
                            if t0 and t1 else None),
        "members": len(members),
        "participation_entropy": entropy,
        "participation_entropy_normalised": entropy_norm,
        "gini": _gini(ws),
        "entropy_before_first_allocation": None,
        "entropy_after_first_allocation": None,
        "sub_goals_defined": len(sub_goals_defined),
        "sub_goals_owned": len(owned_goal_ids),
        "sub_goal_ownership_events": sum(len(x.sub_goals_owned)
                                         for x in members.values()),
        "members_owning_a_sub_goal": sum(1 for x in members.values() if x.sub_goals_owned),
        "sub_goal_allocations": allocations,
        "allocations_with_planner_suggestion": allocations_with_suggestion,
        "planner_goals_with_a_proposed_owner": len(planner_suggested_goals),
        "planner_sub_goal_suggestions": planner_suggestions,
        "planner_suggestions_accepted": accepted_suggestions,
        "hint_max_rung": hint_max,
        "hint_escalations": escalations,
        "direct_answer_unlocks": direct_unlocks,
        "task_dumping_requests": sum(x.task_dumps for x in members.values()),
        "unverified_acceptances": unverified,
        "verified_acceptances": verified,
        "copy_clicks": sum(x.copies for x in members.values()),
        "copy_clicks_from_solver": sum(x.copied_from.get("solver", 0)
                                       for x in members.values()),
        "total_lines_added": sum(x.added_lines for x in members.values()),
        "total_lines_copied_inferred": sum(x.copied_lines for x in members.values()),
        "corrections": sum(x.corrections for x in members.values()),
        "corrections_button": sum(x.corrections_button for x in members.values()),
        "corrections_keyword": sum(x.corrections_keyword for x in members.values()),
        "corrections_prompted": sum(x.corrections_prompted for x in members.values()),
        "corrections_spontaneous": sum(x.corrections_spontaneous for x in members.values()),
        "challenge_nudges": nudges,
        "belief_updates": sum(1 for e in events if e.type == et.BELIEF_UPDATE),
        "belief_updates_unattributed": belief_unattributed,
        "faults_localised": sum(1 for e in events if e.type == et.FAULT_LOCALISED
                                and e.payload.get("localised")),
        "faults_unlocalised": sum(1 for e in events if e.type == et.FAULT_LOCALISED
                                  and not e.payload.get("localised")),
        "silent_turns_with_standin": silent_standins,
        "claims": len(claims),
        "claims_grounded": sum(1 for c in claims if c["grounded"]),
        "claims_ungrounded": sum(1 for c in claims if c["grounded"] is False),
        "claims_grounded_execution": sum(1 for c in claims
                                         if c["grounding_source"] == "execution"),
        "claims_grounded_web_search": sum(1 for c in claims
                                          if c["grounding_source"] == "web_search"),
        "claims_in_trap_window": sum(1 for c in claims if c["in_trap_window"]),
        "trap_windows": len([w for w in trap_windows if w["claims"]]),
        "arbitration_decisions": sum(1 for e in events if e.type == et.ARBITRATION_DECISION),
        "silent_turns": sum(1 for e in events if e.type == et.ARBITRATION_DECISION
                            and not (e.payload or {}).get("winner")),
        "llm_cost_usd": round(sum(float((e.payload or {}).get("turn_cost_usd", 0) or 0)
                                  for e in events if e.type == et.LLM_COST), 6),
    }
    session.update(_allocation_split(events, weights))
    session.update(role_strata(claims))
    return {"session": session, "members": member_rows, "claims": claims,
            "trap_windows": trap_windows}


CLAIM_ROLES = ("critic", "debugger", "solver", "planner")


def role_strata(claims: list[dict]) -> dict:
    """Grounded and ungrounded counts PER ROLE, which is how RQ3 must be read."""
    out: dict = {}
    for role in CLAIM_ROLES:
        rows = [c for c in claims if c["agent"] == role]
        out[f"claims_{role}"] = len(rows)
        out[f"claims_{role}_grounded"] = sum(1 for c in rows if c["grounded"])
        out[f"claims_{role}_ungrounded"] = sum(1 for c in rows if c["grounded"] is False)
        out[f"claims_{role}_unlabelled"] = sum(1 for c in rows if c["grounded"] is None)
        out[f"claims_{role}_grounded_web_search"] = sum(
            1 for c in rows if c["grounding_source"] == "web_search")
    out["roles_with_both_strata"] = ";".join(
        r for r in CLAIM_ROLES
        if out[f"claims_{r}_grounded"] and out[f"claims_{r}_ungrounded"])
    return out


def _allocation_split(events, weights: SubstanceWeights) -> dict:
    """Equity before the first sub-goal allocation against after it."""
    events = list(events)
    cut = next((i for i, e in enumerate(events)
                if e.type == et.SUB_GOAL_ASSIGNED and (e.payload or {}).get("owner")), None)
    if cut is None:
        return {}

    def entropy_of(slice_) -> float | None:
        got: dict[str, float] = {}
        for ev in slice_:
            who = _who(ev)
            if not who:
                continue
            if ev.type == et.LEARNER_MESSAGE and not (ev.payload or {}).get("hidden"):
                body = _text(ev)
                got[who] = got.get(who, 0.0) + (
                    weights.acknowledgement if _ACK.match(body.strip())
                    else weights.substantive_message if _is_substantive(body)
                    else weights.ordinary_message)
            elif ev.type == et.CODE_UPDATED:
                got[who] = got.get(who, 0.0) + weights.code_edit
            elif ev.type == et.TOOL_RESULT:
                got[who] = got.get(who, 0.0) + weights.run
        return _shannon(list(got.values()))[1]

    return {"entropy_before_first_allocation": entropy_of(events[:cut]),
            "entropy_after_first_allocation": entropy_of(events[cut:]),
            "first_allocation_at": events[cut].ts}
