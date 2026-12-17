"""Rebuild a LIVE session from its trace, so work survives a restart."""
from __future__ import annotations

import logging
from datetime import datetime

from ..coevolution import shared_coevolution
from ..config import Settings, get_settings
from ..domain.tasks import Task
from ..execution.runner import ExecutionResult
from ..orchestration.orchestrator import Orchestrator
from ..trace import JsonlTraceStore, Tracer, event_types as et

logger = logging.getLogger(__name__)


def _last(events: list, type_: str):
    for e in reversed(events):
        if e.type == type_:
            return e
    return None


def _first(events: list, type_: str):
    for e in events:
        if e.type == type_:
            return e
    return None


def participated(events: list, learner_id: str) -> bool:
    """Was this learner part of the session? The access gate for resuming."""
    if not events:
        return False
    if events[0].payload.get("learner_id") == learner_id:
        return True
    return any(e.type == et.MEMBER_JOINED and e.payload.get("learner_id") == learner_id
               for e in events)


def _result_from_payload(p: dict) -> ExecutionResult | None:
    """Rebuild the run result from a tool_result payload (plain or test suite)."""
    if p.get("tool") == "agentic_tests" or "cases" in p:
        cases = p.get("cases") or []
        real = [c for c in cases if not c.get("ok") and not c.get("exhausted_input")]
        passed = [c for c in cases if c.get("ok")]
        pick = (real or passed or cases)
        if not pick:
            return None
        c = pick[0] if real else pick[-1]
        return ExecutionResult(stdout=c.get("stdout", ""), stderr=c.get("stderr", ""),
                               returncode=c.get("returncode"),
                               timed_out=bool(c.get("timed_out")),
                               duration_s=float(c.get("duration_s") or 0.0))
    if "returncode" not in p and "stdout" not in p:
        return None
    return ExecutionResult(stdout=p.get("stdout", ""), stderr=p.get("stderr", ""),
                           returncode=p.get("returncode"),
                           timed_out=bool(p.get("timed_out")),
                           duration_s=float(p.get("duration_s") or 0.0))


def restore_orchestrator(orch: Orchestrator, events: list) -> None:
    """Replay a trace into a fresh Orchestrator so the next turn continues."""
    task_ev = _last(events, et.TASK_LOADED)
    if task_ev is not None:
        p = task_ev.payload
        orch.task = Task(id=p.get("task_id", "restored"), title=p.get("title", ""),
                         statement=p.get("statement", ""),
                         starter_code=p.get("starter_code", ""), tests=p.get("tests", "") or "")
        orch.state.task_id = orch.task.id

    started = _first(events, et.SESSION_STARTED)
    if started is not None and started.payload.get("language"):
        orch.language = started.payload["language"]

    code_ev = _last(events, et.CODE_UPDATED)
    if code_ev is not None:
        orch.state.code = code_ev.payload.get("code", "") or ""
        if code_ev.payload.get("language"):
            orch.language = code_ev.payload["language"]

    hint_ev = _last(events, et.HINT_ESCALATED)
    if hint_ev is not None:
        orch.state.hint_level = int(hint_ev.payload.get("to_level", 0) or 0)

    history: list[dict] = []
    speak_counts: dict[str, int] = {}
    turns = 0
    last_motivator = -100
    for e in events:
        if e.type == et.LEARNER_MESSAGE:
            who = e.payload.get("learner")
            text = e.payload.get("text", "")
            history.append({"role": "user",
                            "content": f"{who}: {text}" if who else text})
            orch._last_learner_eid = e.id
        elif e.type == et.TUTOR_MESSAGE:
            agent = e.payload.get("agent") or e.actor
            history.append({"role": "assistant", "content": e.payload.get("text", ""),
                            "agent": agent})
            speak_counts[agent] = speak_counts.get(agent, 0) + 1
            orch._last_speaker = (agent, e.id)
        elif e.type == et.ARBITRATION_DECISION:
            turns += 1
            if e.payload.get("winner") == "motivator":
                last_motivator = int(e.payload.get("turn", 0) or 0)
    orch.state.history = history
    orch.state.speak_counts = speak_counts
    orch.state.turn_index = turns
    orch.state.last_motivator_turn = last_motivator

    for e in events:
        if e.type == et.AGENT_DISMISSED:
            agent = e.payload.get("agent")
            until = int(e.payload.get("until_turn", 0) or 0)
            if agent:
                orch.state.dismissed_until[agent] = until
        elif e.type == et.AGENT_SUMMONED:
            pass

    res_ev = _last(events, et.TOOL_RESULT)
    if res_ev is not None:
        edited_after = code_ev is not None and code_ev.ts > res_ev.ts
        if not edited_after:
            result = _result_from_payload(res_ev.payload)
            if result is not None:
                orch.last_result = result
                call_ev = _last(events, et.TOOL_CALL)
                ids = [res_ev.id] + ([call_ev.id] if call_ev is not None else [])
                orch._last_evidence = tuple(ids)
                if res_ev.payload.get("tool") == "agentic_tests":
                    orch.last_report = _RestoredReport(res_ev.payload)

    records: list[dict] = []
    for e in events:
        if e.type == et.LLM_COST:
            records.extend(e.payload.get("calls") or [])
    if records:
        orch.cost_tracker.records = records
        orch.bidder.calls = len(records)

    orch._code_changed = False


class _RestoredReport:
    """Just enough of a TestReport to re-inject the per-case summary as context."""

    def __init__(self, payload: dict):
        self._payload = payload
        self.language = payload.get("language", "python")

    def summary(self) -> str:
        cases = self._payload.get("cases") or []
        head = (f"This program reads input, so it was run automatically against "
                f"{len(cases)} generated input case(s). "
                f"{self._payload.get('passed', 0)} passed, "
                f"{self._payload.get('failed', 0)} failed.")
        lines = [head, ""]
        for i, c in enumerate(cases, start=1):
            typed = (c.get("stdin") or "").replace("\n", "\\n") or "(nothing)"
            verdict = ("ok" if c.get("ok")
                       else "inconclusive" if c.get("exhausted_input") else "FAILED")
            lines.append(f"case {i}, {c.get('name')}: typed {typed!r} -> {verdict}")
            err = (c.get("stderr") or "").strip().splitlines()
            if verdict == "FAILED" and err:
                lines.append(f"  error: {err[-1]}")
        lines.append("")
        lines.append("Never suggest that input() cannot be used here: the program was run "
                     "with real typed input.")
        return "\n".join(lines)

    def to_payload(self) -> dict:
        return dict(self._payload)


def build_engine(sid: str, events: list, *, settings: Settings,
                 store: JsonlTraceStore, learner_id: str | None,
                 group: bool = False) -> tuple[Tracer, Orchestrator]:
    """A fresh, trace-restored engine for ``sid`` that appends to the same log."""
    started = _first(events, et.SESSION_STARTED)
    lang = (started.payload.get("language") if started else None) or settings.language
    updates: dict = {"language": lang}
    if group:
        updates["planner_approval_gate"] = False
    settings = settings.model_copy(update=updates)
    settings.ensure_dirs()

    tracer = Tracer(sid, store)
    coevo = shared_coevolution(learner_id or sid, settings.models_dir,
                               enabled=settings.mutual_modelling)
    orch = Orchestrator(settings, tracer=tracer, session_id=sid, coevo=coevo)
    restore_orchestrator(orch, events)
    return tracer, orch


def session_from_trace(sid: str, *, settings: Settings | None = None,
                       learner_id: str | None = None):
    """Rebuild a personal :class:`Session`. Returns None when there is no trace."""
    from .session import Session

    settings = settings or get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    events = store.load(sid)
    if not events:
        return None
    started = _first(events, et.SESSION_STARTED)
    engine = (started.payload.get("engine") if started else None) or "studio"
    if engine != "studio":
        return None
    tracer, orch = build_engine(sid, events, settings=settings, store=store,
                               learner_id=learner_id)
    sess = Session(id=sid, engine=engine, settings=orch.settings, store=store,
                   tracer=tracer, agent=orch, created=datetime.now().isoformat(),
                   learner_id=learner_id)
    sess.cursor = len(events)
    logger.info("resumed session %s from its trace (%d events)", sid, len(events))
    return sess


def group_from_trace(gid: str, *, settings: Settings | None = None):
    """Rebuild a :class:`GroupSession`, including its join code and members."""
    from .group import GroupSession

    settings = settings or get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    events = store.load(gid)
    if not events:
        return None
    started = _first(events, et.SESSION_STARTED)
    if started is None or started.payload.get("mode") != "group":
        return None

    owner = None
    members: dict = {}
    chat_log: list[dict] = []
    for e in events:
        if e.type == et.MEMBER_JOINED:
            lid = e.payload.get("learner_id")
            if lid:
                members[lid] = {"name": e.payload.get("name", "learner")}
                owner = owner or lid
        elif e.type == et.LEARNER_MESSAGE and not e.payload.get("hidden"):
            chat_log.append({"name": e.payload.get("learner", "learner"),
                             "text": e.payload.get("text", "")})

    tracer, orch = build_engine(gid, events, settings=settings, store=store,
                                learner_id=owner, group=True)
    task_ev = _last(events, et.TASK_LOADED)
    mode_ev = _last(events, et.GROUP_MODE_CHANGED)
    grp = GroupSession(
        id=gid,
        join_code=started.payload.get("join_code", ""),
        title=(task_ev.payload.get("title") if task_ev else started.payload.get("title", "")) or "",
        details=(task_ev.payload.get("statement") if task_ev else "") or "",
        settings=orch.settings, store=store, tracer=tracer, orch=orch,
        created=started.ts,
        members=members,
        chat_log=chat_log[-20:],
        agent_mode=bool(mode_ev.payload.get("agent_mode")) if mode_ev else False,
        deadline=str(started.payload.get("deadline") or "")[:10],
        expected_people=int(started.payload.get("expected_people") or 0),
    )
    from .group import project_store
    projects = project_store(settings)
    grp.project = projects.load(gid)
    grp.project.group_id = gid
    if not grp.project.title:
        grp.project.title = grp.title
    if not grp.project.deadline:
        grp.project.deadline = grp.deadline
    for lid, m in members.items():
        grp.project.ensure_participant(m.get("name", "learner"), learner_id=lid)
    orch.project = grp.project
    orch.on_project_change = projects.save
    logger.info("resumed group %s (code %s, %d members) from its trace",
                gid, grp.join_code, len(members))
    return grp


def index_join_codes(settings: Settings | None = None) -> dict[str, str]:
    """Map every past group's join code to its id, for joining after a restart."""
    settings = settings or get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    out: dict[str, str] = {}
    for sid in store.list_sessions():
        if not sid.startswith("grp_"):
            continue
        try:
            first = store.load_first(sid)
        except Exception:  # noqa: BLE001
            continue
        if first is None or first.payload.get("mode") != "group":
            continue
        code = first.payload.get("join_code")
        if code:
            out[str(code).upper()] = sid
    return out
