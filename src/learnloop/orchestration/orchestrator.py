"""The supervisor: a deterministic bid-and-arbitrate loop, run as a LangGraph state machine."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace

from langgraph.types import Command, interrupt

from ..agents.bidder import get_bidder
from ..coevolution import CoEvolution, detect_correction, infer_topics
from ..config import Settings, get_settings
from ..costs import CostTracker
from ..domain.tasks import Task
from ..execution import ExecutionResult, get_sandbox
from ..execution.harness import reads_input, run_suite
from ..faults import localise_fault
from ..guardrails import check_input, check_output
from ..llm import get_llm
from ..monitoring import get_metrics
from ..trace import event_types as et
from .arbitrate import ArbitrationDecision, Candidate, arbitrate
from .context import curate
from .eligibility import AGENTS, eligibility, reservation
from .facilitation import challenge_nudge, should_nudge_challenge, silence_line
from .graph import build_turn_graph
from .project import ProjectState
from .signals import derive_signals, recovered_from_failure
from .state import OrchestratorState, TurnState

logger = logging.getLogger(__name__)

_REQUEST_SOLVE = ("just tell", "give me the answer", "give me the code", "just give",
                  "solve it", "write it for me", "do it for me", "full solution", "full code")
_REQUEST_HINT = ("hint", "i'm stuck", "im stuck", "help me")
_STRONG_HINT = ("hint", "i'm stuck", "im stuck")
_VERIFY = ("are we right", "are we correct", "is that right", "is this right",
           "is that correct", "is this correct", "did we get it", "did we get that",
           "am i right", "am i correct", "was i right", "is my answer",
           "is our answer", "correct?", "right?")
_PLANNING = ("what next", "whats next", "what's next", "where do i start", "where to start",
             "how should i", "what should i do", "how do i approach", "how to start", "where do i begin")
_LEARNING = ("learn", "explain", "teach", "what is", "what are", "how does", "how do",
             "understand", "concept", "new to", "practice", "practise", "example of")
_CONFUSED = ("i don't get", "i dont get", "don't understand", "dont understand",
             "i'm lost", "im lost", "makes no sense", "not making sense",
             "i'm confused", "im confused", "so confused", "what does that mean")
_DISENGAGED = (
    "i don't want to do", "i dont want to do", "i don't wanna", "i dont wanna",
    "don't want to do anything", "dont want to do anything",
    "don't feel like", "dont feel like", "not in the mood",
    "i give up", "giving up", "i quit", "i'm quitting", "im quitting",
    "can't be bothered", "cant be bothered", "i'm done with this", "im done with this",
    "sick of this", "fed up", "this is pointless", "what's the point", "whats the point",
    "i'm bored", "im bored", "this is boring", "too tired for this",
    "i'm useless", "im useless", "i'm rubbish at this", "im rubbish at this",
    "i'm terrible at this", "im terrible at this", "so bad at this", "i'm stupid", "im stupid",
)
_CONTENT_AGENTS = ("critic", "debugger", "solver")
_TRANSCRIPT_TURNS = 14


@dataclass
class TurnResult:
    winner: str | None
    message: str | None
    decision: ArbitrationDecision
    pending: dict | None = None


class Orchestrator:
    def __init__(self, settings: Settings | None = None, *, llm=None, bid_llm=None,
                 sandbox=None, tracer=None, session_id: str | None = None,
                 coevo: CoEvolution | None = None):
        self.settings = settings or get_settings()
        self.llm = llm or get_llm(self.settings)
        if bid_llm is not None:
            self.bid_llm = bid_llm
        elif self.settings.bid_provider == "primary":
            self.bid_llm = self.llm
        else:
            self.bid_llm = get_llm(self.settings.model_copy(update={"model": self.settings.bid_model}))
        self.sandbox = sandbox or get_sandbox(self.settings)
        self.tracer = tracer

        sid = session_id or (tracer.session_id if tracer else "studio")
        self.cost_tracker = CostTracker(session_id=sid, out_dir=self.settings.costs_dir)
        self.bidder = get_bidder(self.settings, self.bid_llm, cost_tracker=self.cost_tracker)
        self.coevo = coevo or CoEvolution(
            learner_id=sid, models_dir=self.settings.models_dir,
            enabled=self.settings.mutual_modelling)
        self.state = OrchestratorState(session_id=sid)
        self.language = getattr(self.settings, "language", "python")
        self.prefs_block = ""
        from ..memory import MemoryStore
        self.memory = MemoryStore(self.settings.memory_dir,
                                  enabled=getattr(self.settings, "memory_enabled", True))
        self.task: Task | None = None
        self.project: ProjectState | None = None
        self.on_project_change = None
        self.team_block = ""
        self.last_result: ExecutionResult | None = None
        self.last_report = None
        self._code_changed = False
        self._last_evidence: tuple = ()
        self._grounding_source: dict[str, str] = {}
        self._last_learner_eid: str | None = None
        self._last_speaker: tuple[str, str] | None = None
        self._corrections = 0
        self._nudges = 0
        self._last_nudge_turn = -99
        self._corrected_this_turn = False

        self.graph = build_turn_graph(self)
        self._turn: TurnState | None = None
        self._eligible_now: list[str] = []
        self._elig: dict = {}
        self._bids: list = []
        self._decision: ArbitrationDecision | None = None
        self._dec_id: str | None = None
        self._turn_result: TurnResult | None = None
        self._turn_calls = 0
        self._bid_ids: list = []
        self._pending_approval: dict | None = None
        self._pause_eid: str | None = None
        self._pause_emitted_turn = -1
        self._turn_t0 = 0.0
        self._bid_s = 0.0

    def _emit(self, **kw) -> str | None:
        return self.tracer.emit(**kw) if self.tracer else None

    def _graph_config(self) -> dict:
        return {"configurable": {"thread_id": self.state.session_id}}

    def set_task(self, task: Task) -> None:
        self.task = task
        self.state.task_id = task.id
        self.state.code = task.starter_code
        self.state.hint_level = 0
        self.state.turn_index = 0
        self.state.history = []
        self.state.speak_counts = {}
        self.state.last_motivator_turn = -100
        self.last_result = None
        self._code_changed = True
        self._emit(actor=et.SYSTEM, type=et.TASK_LOADED, payload={
            "task_id": task.id, "title": task.title, "statement": task.statement,
            "starter_code": task.starter_code})

    def update_task_brief(self, statement: str, *, title: str | None = None,
                          learner: str | None = None) -> None:
        """Rewrite the standing brief WITHOUT restarting the session."""
        if self.task is None:
            return
        if statement == self.task.statement and (title is None or title == self.task.title):
            return
        self.task = replace(self.task, statement=statement,
                            title=self.task.title if title is None else title)
        self._emit(actor=et.LEARNER if learner else et.SYSTEM, type=et.TASK_LOADED, payload={
            "task_id": self.task.id, "title": self.task.title,
            "statement": self.task.statement, "starter_code": self.task.starter_code,
            "revised": True, **({"learner": learner} if learner else {})})

    def set_code(self, code: str, *, learner: str | None = None) -> None:
        if code == self.state.code:
            return
        self.state.code = code
        self._code_changed = True
        self.last_result = None
        self.last_report = None
        self._last_evidence = ()
        payload: dict = {"code": code}
        if learner:
            payload["learner"] = learner
        self._emit(actor=et.LEARNER, type=et.CODE_UPDATED, payload=payload)

    def set_language(self, language: str, *, learner: str | None = None) -> None:
        """Switch the session's programming language."""
        from ..execution.sandbox import normalise_language
        lang = normalise_language(language)
        if lang == self.language:
            return
        self.language = lang
        self.last_result = None
        self.last_report = None
        self._last_evidence = ()
        payload: dict = {"code": self.state.code, "language": lang}
        if learner:
            payload["learner"] = learner
        self._emit(actor=et.LEARNER, type=et.CODE_UPDATED, payload=payload)

    def run_code(self, *, learner: str | None = None) -> ExecutionResult:
        """``learner`` (group mode) names the member who pressed Run."""
        script = self.state.code
        if self.task and self.task.tests and self.language == "python":
            script = self.state.code + "\n\n# --- task tests ---\n" + self.task.tests

        if (getattr(self.settings, "agentic_tests", True)
                and reads_input(self.state.code, self.language)):
            return self._run_agentic_tests(script, learner=learner)

        self.last_report = None
        who = {"learner": learner} if learner else {}
        call_id = self._emit(actor=et.RUNNER, type=et.TOOL_CALL,
                             payload={"tool": "run_code", "language": self.language,
                                      "sandbox": self.sandbox.name, "script": script, **who})
        self.last_result = self.sandbox.run(script, language=self.language)
        res_id = self._emit(actor=et.RUNNER, type=et.TOOL_RESULT, caused_by=call_id, payload={
            "stdout": self.last_result.stdout, "stderr": self.last_result.stderr,
            "returncode": self.last_result.returncode, "timed_out": self.last_result.timed_out,
            "duration_s": self.last_result.duration_s, **who})
        self._last_evidence = tuple(x for x in (res_id, call_id) if x)
        self._beliefs_from_run(script, res_id)
        return self.last_result

    def _run_agentic_tests(self, script: str, *, learner: str | None = None) -> ExecutionResult:
        """Run interactive code against generated edge cases (see execution/harness)."""
        who = {"learner": learner} if learner else {}
        call_id = self._emit(actor=et.RUNNER, type=et.TOOL_CALL,
                             payload={"tool": "agentic_tests", "language": self.language,
                                      "sandbox": self.sandbox.name, "script": script, **who})
        report = run_suite(
            script, sandbox=self.sandbox, language=self.language,
            llm=self.bid_llm,
            limit=getattr(self.settings, "agentic_test_cases", 4),
            task=self.task.statement if self.task else "")
        self.last_report = report
        self.last_result = report.representative()
        res_id = self._emit(actor=et.RUNNER, type=et.TOOL_RESULT, caused_by=call_id,
                            payload={**report.to_payload(), **who})
        self._last_evidence = tuple(x for x in (res_id, call_id) if x)
        if self.last_result is not None:
            self._beliefs_from_run(script, res_id)
        return self.last_result

    def request_hint(self, *, learner: str | None = None) -> int:
        """``learner`` (group mode) names who asked."""
        before = self.state.hint_level
        self.state.hint_level = min(before + 1, 4)
        eid = self._emit(actor=et.LEARNER, type=et.HINT_ESCALATED,
                         payload={"from_level": before, "to_level": self.state.hint_level,
                                  **({"learner": learner} if learner else {})})
        self._emit_belief_updates(self.coevo.apply_hint_escalation(self.state.hint_level), caused_by=eid)
        return self.state.hint_level

    def _beliefs_from_run(self, script: str, res_id: str | None) -> None:
        """Turn one executed run into belief updates, blaming only what failed."""
        res = self.last_result
        if res is None:
            return
        events = self.tracer.store.load(self.tracer.session_id) if self.tracer else []
        streak = derive_signals(events).same_error_signature_streak

        implicated: list[str] = []
        if not res.ok:
            fault = localise_fault(
                script, res.stderr, timed_out=res.timed_out,
                learner_lines=len((self.state.code or "").splitlines()))
            implicated = list(fault.concepts)
            self._emit(actor=et.SYSTEM, type=et.FAULT_LOCALISED, caused_by=res_id,
                       payload=fault.payload())

        updates = self.coevo.apply_run_result(
            ok=res.ok,
            topics=infer_topics(self.state.code),
            same_error_streak=streak,
            implicated=implicated,
            recovered=res.ok and recovered_from_failure(events))
        self._emit_belief_updates(updates, caused_by=res_id)

    def _emit_belief_updates(self, updates: list[dict], *, caused_by: str | None) -> None:
        """One trace event per changed value, stamped with WHOSE model changed."""
        lid = str(getattr(self.coevo, "learner_id", "") or "")
        for u in updates:
            self._emit(actor=et.SYSTEM, type=et.BELIEF_UPDATE, caused_by=caused_by,
                       payload={**u, **({"learner_id": lid} if lid else {})})

    def record_correction(self, text: str, *, agent: str | None = None,
                          learner: str = "", learner_id: str = "",
                          route: str = "button", caused_by: str | None = None,
                          refs: list | None = None) -> list[dict]:
        """A learner correction (typed or via the UI button): first-class event -> belief updates."""
        target_agent, target_eid = (self._last_speaker or ("tutor", None))
        agent = agent or target_agent
        corr_id = self._emit(actor=et.LEARNER, type=et.CORRECTION,
                             caused_by=caused_by or self._last_learner_eid,
                             refs=list(refs) if refs is not None
                                  else [i for i in (target_eid,) if i],
                             payload={"text": text, "corrected_agent": agent,
                                      "learner": learner, "learner_id": learner_id,
                                      "route": route})
        topics = infer_topics(self.state.code)
        if self.last_result is not None and not self.last_result.ok:
            topics = topics + ["debugging"]
        updates = self.coevo.apply_correction(
            agent=agent, learner_text=text, topics=topics)
        self._emit_belief_updates(updates, caused_by=corr_id)
        self._corrections += 1
        self._corrected_this_turn = True
        return updates

    def summon(self, agent: str) -> str | None:
        """The learner explicitly calls on one agent (proposal §4.8 opt-in)."""
        agent = (agent or "").lower()
        if agent not in AGENTS:
            raise ValueError(f"unknown agent: {agent}")
        self.state.summon_next = agent
        self.state.dismissed_until.pop(agent, None)
        return self._emit(actor=et.LEARNER, type=et.AGENT_SUMMONED, payload={"agent": agent})

    def dismiss(self, agent: str) -> str | None:
        """The learner mutes one agent for ``dismiss_turns`` turns (opt-out)."""
        agent = (agent or "").lower()
        if agent not in AGENTS:
            raise ValueError(f"unknown agent: {agent}")
        until = self.state.turn_index + self.settings.dismiss_turns
        self.state.dismissed_until[agent] = until
        if self.state.summon_next == agent:
            self.state.summon_next = ""
        return self._emit(actor=et.LEARNER, type=et.AGENT_DISMISSED,
                          payload={"agent": agent, "until_turn": until,
                                   "turns": self.settings.dismiss_turns})

    @property
    def pending_approval(self) -> dict | None:
        return dict(self._pending_approval) if self._pending_approval else None

    def resolve_approval(self, accept: bool, note: str = "") -> TurnResult:
        """Resume a turn paused at the Planner approval gate with the learner's decision."""
        if self._pending_approval is None:
            raise ValueError("no approval is pending")
        self.graph.invoke(Command(resume={"accept": bool(accept), "note": note}),
                          self._graph_config())
        return self._turn_result

    def step(self, message: str, *, correction: bool = False,
             learner: str | None = None, learner_id: str = "",
             hidden: bool = False, correction_agent: str = "") -> TurnResult:
        """Run one turn. ``learner`` names the member speaking in group mode."""
        if self._pending_approval is not None:
            self.resolve_approval(False, note="superseded by a new message")

        payload = {"text": message}
        if learner:
            payload["learner"] = learner
        if learner_id:
            payload["learner_id"] = learner_id
        if hidden:
            payload["hidden"] = True
        self._last_learner_eid = self._emit(actor=et.LEARNER, type=et.LEARNER_MESSAGE, payload=payload)
        self.state.history.append(
            {"role": "user", "content": f"{learner}: {message}" if learner else message})
        if correction:
            self.record_correction(message, agent=correction_agent or None,
                                   learner=learner or "", learner_id=learner_id,
                                   route="button")
        elif detect_correction(message) and self._last_speaker is not None:
            self.record_correction(message, learner=learner or "",
                                   learner_id=learner_id, route="keyword")

        self._turn_result = None
        self._turn_t0 = time.monotonic()
        self._bid_s = 0.0
        if not (correction or (detect_correction(message) and self._last_speaker)):
            self._corrected_this_turn = False
        self.graph.invoke({"message": message, "proceed": False, "winner": "", "approval": None},
                          self._graph_config())
        if self._pending_approval is not None:
            return TurnResult(None, None, self._decision, pending=self.pending_approval)
        return self._turn_result

    def _node_rails(self, ch: dict) -> dict:
        """Input rails: screen the message BEFORE any agent or LLM call."""
        if not self.settings.rails_enabled:
            return {"proceed": True}
        d = check_input(ch["message"])
        if d.allowed:
            return {"proceed": True}
        get_metrics().guardrail(rail=d.rule, direction="input")
        gid = self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER, caused_by=self._last_learner_eid,
                         payload={"rule": f"input_rail:{d.rule}", "matched": d.matched})
        self._emit(actor=et.COORDINATOR, type=et.TUTOR_MESSAGE, caused_by=gid,
                   payload={"text": d.reply, "agent": "coordinator", "rail": d.rule})
        decision = self._finish_silence([], f"input_blocked:{d.rule}", 0)
        self._turn_result = TurnResult(None, d.reply, decision)
        return {"proceed": False}

    def _node_classify(self, ch: dict) -> dict:
        """Signals -> TurnState -> event-driven eligibility (+ budget gate)."""
        state = self._build_turn_state(ch["message"])
        self._turn = state
        self._elig = eligibility(state)
        self._eligible_now = [a for a, (ok, _t) in self._elig.items() if ok]

        if self.bidder.calls >= self.settings.max_session_llm_calls:
            self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER, caused_by=self._last_learner_eid,
                       payload={"rule": "session_budget_cap", "cap": self.settings.max_session_llm_calls})
            self._turn_result = TurnResult(None, None, self._finish_silence(self._eligible_now, "budget_cap", 0))
            return {"proceed": False}
        if not self._eligible_now:
            self._turn_result = TurnResult(None, None, self._finish_silence(self._eligible_now, "no_eligible_agents", 0))
            return {"proceed": False}
        return {"proceed": True}

    def _node_bid(self, ch: dict) -> dict:
        """Curate per-agent context and collect bids, the turn's only LLM call(s)."""
        state = self._turn
        curated, tags = {}, {}
        learner_model = self.coevo.context_block()
        past = self.memory.context_block(
            getattr(self.coevo, "learner_id", self.state.session_id),
            max_sessions=getattr(self.settings, "memory_sessions_in_context", 3))
        if past:
            learner_model = (learner_model + "\n\n" + past).strip()
        if self.prefs_block:
            learner_model = (learner_model + "\n\n" + self.prefs_block).strip()
        search_block, search_eid = self._maybe_search(state)

        project_block = project_instruction = ""
        if self.project is not None and getattr(self.settings, "project_facilitation", True):
            project_block = self.project.context_block(
                min_turns=getattr(self.settings, "project_min_discussion_turns", 3))
            project_instruction = ProjectState.UPDATE_INSTRUCTION

        self._grounding_source = {}
        for a in self._eligible_now:
            evidence = self._last_evidence if a in _CONTENT_AGENTS else ()
            source = "execution" if evidence else "none"
            if a == "planner" and search_eid:
                evidence, source = (search_eid,), "web_search"
            self._grounding_source[a] = source
            curated[a] = curate(a, state,
                                task_title=self.task.title if self.task else "(free-form session)",
                                task_statement=self.task.statement if self.task else "",
                                evidence_ids=evidence,
                                learner_model=learner_model,
                                project_block=project_block if a == "planner" else "",
                                project_instruction=project_instruction if a == "planner" else "",
                                search_block=search_block if a == "planner" else "",
                                team_block=self.team_block if a == "planner" else "")
            tags[a] = self._elig[a][1]

        calls_before = self.bidder.calls
        records_before = len(self.cost_tracker.records)
        bid_t0 = time.monotonic()
        try:
            bids = self.bidder.bid(curated, self.state.turn_index, tags, learner_code=self.state.code)
        except Exception as exc:  # noqa: BLE001
            self._bid_s = time.monotonic() - bid_t0
            self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER, caused_by=self._last_learner_eid,
                       payload={"rule": "bidder_crash", "error": str(exc)})
            decision = self._finish_silence(self._eligible_now, "bidder_error", self.bidder.calls - calls_before)
            self._turn_result = TurnResult(None, None, decision)
            return {"proceed": False}
        self._bid_s = time.monotonic() - bid_t0
        self._bids = bids
        self._turn_calls = self.bidder.calls - calls_before

        self._bid_ids = []
        for b in bids:
            self._bid_ids.append(self._emit(actor=b.agent, type=et.BID,
                                            caused_by=self._last_learner_eid, payload=b.to_payload()))

        self._apply_project_update(bids)

        turn_cost_records = self.cost_tracker.records[records_before:]
        if turn_cost_records:
            self._emit(actor=et.SYSTEM, type=et.LLM_COST, caused_by=self._last_learner_eid, payload={
                "turn": self.state.turn_index,
                "calls": turn_cost_records,
                "turn_cost_usd": round(sum(r["cost_usd"] for r in turn_cost_records), 6),
                "session": self.cost_tracker.totals(),
            })
        return {"proceed": True}

    def _apply_project_update(self, bids: list) -> None:
        """Merge the Planner's proposed project update through the code gate."""
        if self.project is None or not getattr(self.settings, "project_facilitation", True):
            return
        self.project.discussion_turns += 1
        raw = next((b.project_update for b in bids
                    if b.agent == "planner" and b.project_update), None)
        ups = []
        if raw:
            try:
                ups = self.project.apply(
                    raw, min_turns=getattr(self.settings, "project_min_discussion_turns", 3))
            except Exception as exc:  # noqa: BLE001
                self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER,
                           caused_by=self._last_learner_eid,
                           payload={"rule": "project_update_rejected", "error": str(exc)})
                ups = []
        if ups:
            self._emit(actor=et.PLANNER, type=et.PROJECT_STATE_UPDATED,
                       caused_by=self._last_learner_eid,
                       payload={"updates": ups, "phase": self.project.phase,
                                "turn": self.state.turn_index})
            if any(u["path"].endswith(".assignments") for u in ups):
                self._emit(actor=et.PLANNER, type=et.TASKS_ASSIGNED,
                           caused_by=self._last_learner_eid,
                           payload={"revision": self.project.revision,
                                    "deadline": self.project.deadline,
                                    "assignments": {p.name: p.assignments
                                                    for p in self.project.participants.values()
                                                    if p.assignments}})
            for u in ups:
                if not u["path"].endswith(".proposed_owner"):
                    continue
                after = u["after"]
                self._emit(actor=et.PLANNER, type=et.SUB_GOAL_PROPOSED,
                           caused_by=self._last_learner_eid,
                           payload={"source": "planner", "sub_goal": after.get("id"),
                                    "title": after.get("title"),
                                    "owner": after.get("proposed_owner"),
                                    "why": after.get("proposed_why"),
                                    "turn": self.state.turn_index})
        if self.on_project_change is not None:
            try:
                self.on_project_change(self.project)
            except Exception as exc:  # noqa: BLE001
                logger.warning("project persist failed: %s", exc)

    def _maybe_search(self, state: TurnState) -> tuple[str, str | None]:
        """Retrieve links when the learner asked for material. ``("", None)`` otherwise."""
        if not getattr(self.settings, "web_search_enabled", True):
            return "", None
        if "planner" not in self._eligible_now:
            return "", None
        from ..tools import websearch
        if not websearch.wants_resources(state.learner_message):
            return "", None
        query = websearch.build_query(
            state.learner_message,
            project_title=(self.project.title if self.project else "")
            or (self.task.title if self.task else ""),
            language=state.language)
        call_eid = self._emit(actor=et.PLANNER, type=et.TOOL_CALL,
                              caused_by=self._last_learner_eid,
                              payload={"tool": "web_search", "provider": "tavily",
                                       "query": query})
        results = websearch.search(
            query,
            api_key=getattr(self.settings, "tavily_api_key", ""),
            max_results=getattr(self.settings, "web_search_max_results", 5),
            timeout=getattr(self.settings, "web_search_timeout_s", 8.0))
        result_eid = self._emit(actor=et.PLANNER, type=et.TOOL_RESULT, caused_by=call_eid,
                                payload={"tool": "web_search", "query": query,
                                         "count": len(results),
                                         "results": [r.to_dict() for r in results]})
        if not results:
            return ("[WEB SEARCH]\nA search for {!r} returned nothing (the tool may not be "
                    "configured). Tell the learner you could not fetch links right now and "
                    "help them another way. Do NOT write URLs from memory.\n"
                    "[END WEB SEARCH]".format(query), result_eid)
        return websearch.results_block(results, query), result_eid

    def _node_arbitrate(self, ch: dict) -> dict:
        """Deterministic scoring -> one winner or first-class silence."""
        decision = arbitrate(self._bids, eligible=self._eligible_now,
                             speak_threshold=self.settings.speak_threshold,
                             llm_calls_this_turn=self._turn_calls)
        if (decision.winner is None and self.settings.silence_rescue
                and decision.reason in ("no_live_candidates", "below_speak_floor")):
            rescued = self._rescue_silence(decision)
            if rescued is not None:
                decision = rescued
        self._decision = decision
        payload = decision.to_payload()
        payload["latency_ms"] = self._latency_ms()
        self._report_turn(decision, payload["latency_ms"])
        self._dec_id = self._emit(actor=et.COORDINATOR, type=et.ARBITRATION_DECISION,
                                  caused_by=self._last_learner_eid,
                                  refs=[i for i in self._bid_ids if i],
                                  payload=payload)
        return {"winner": decision.winner or "", "approval": None}

    def _rescue_silence(self, decision: ArbitrationDecision) -> ArbitrationDecision | None:
        """One isolated Motivator call when the turn would otherwise be silent."""
        state = self._turn
        if state is None or "motivator" in state.dismissed:
            return None
        reserved = reservation(self._elig)
        if reserved and reserved != "motivator":
            return None
        if any(b.agent == "motivator" for b in self._bids):
            return None
        state.rescue = True
        ctx = curate("motivator", state,
                     task_title=self.task.title if self.task else "(free-form session)",
                     task_statement=self.task.statement if self.task else "")
        records_before = len(self.cost_tracker.records)
        calls_before = self.bidder.calls
        t0 = time.monotonic()
        bid = self.bidder._motivator_bid(ctx, self.state.turn_index, {"motivator": ("rescue",)})
        self._bid_s += time.monotonic() - t0
        self._turn_calls += self.bidder.calls - calls_before
        self._bids.append(bid)
        self._bid_ids.append(self._emit(actor=bid.agent, type=et.BID,
                                        caused_by=self._last_learner_eid, payload=bid.to_payload()))
        rescue_records = self.cost_tracker.records[records_before:]
        if rescue_records:
            self._emit(actor=et.SYSTEM, type=et.LLM_COST, caused_by=self._last_learner_eid, payload={
                "turn": self.state.turn_index, "calls": rescue_records,
                "turn_cost_usd": round(sum(r["cost_usd"] for r in rescue_records), 6),
                "session": self.cost_tracker.totals()})
        if not bid.wants_to_speak or not bid.draft.strip():
            return None
        cand = Candidate("motivator", round(
            0.5 * (bid.priority / 100) + 0.3 * bid.salience + 0.2 * bid.confidence, 4),
            "silence_rescue", False,
            {"priority": bid.priority, "salience": bid.salience,
             "confidence": bid.confidence, "risk": bid.risk, "grounded": False})
        eligible = list(decision.eligible)
        if "motivator" not in eligible:
            eligible.append("motivator")
        return ArbitrationDecision(
            turn=decision.turn, winner="motivator", reason="silence_rescue",
            candidates=list(decision.candidates) + [cand],
            speak_threshold=decision.speak_threshold, weights=decision.weights,
            eligible=eligible, llm_calls_this_turn=self._turn_calls)

    def _report_turn(self, decision: ArbitrationDecision, latency: dict) -> None:
        """Mirror the arbitration outcome to CloudWatch (no-op unless enabled)."""
        get_metrics().turn(
            winner=decision.winner, reason=decision.reason,
            latency_ms=latency.get("total", 0),
            candidates=len(decision.candidates),
            turn=decision.turn, session_id=self.state.session_id,
        )

    def _latency_ms(self) -> dict:
        """Wall-clock timing for the current turn, and the LLM bid share within it."""
        total = (time.monotonic() - self._turn_t0) if self._turn_t0 else 0.0
        bid = min(self._bid_s, total)
        return {"total": int(total * 1000), "bid": int(bid * 1000),
                "overhead": int((total - bid) * 1000)}

    def _needs_approval(self, winner: str) -> bool:
        if winner != "planner" or not self.settings.planner_approval_gate:
            return False
        bid = next((b for b in self._bids if b.agent == "planner"), None)
        tags = set(bid.tags) if bid else set()
        return not ({"concept", "direct_ask", "fallback"} & tags)

    def _node_approval_gate(self, ch: dict) -> dict:
        """HITL gate: a Planner proposal pauses for learner approval (§4.8)."""
        winner_bid = next(b for b in self._bids if b.agent == self._decision.winner)
        proposal = {"gate": "planner_approval", "agent": self._decision.winner,
                    "proposal": winner_bid.draft, "turn": self._decision.turn}
        if self._pause_emitted_turn != self._decision.turn:
            self._pause_eid = self._emit(actor=et.COORDINATOR, type=et.HITL_PAUSE,
                                         caused_by=self._dec_id, payload=proposal)
            self._pause_emitted_turn = self._decision.turn
            self._pending_approval = proposal

        answer = interrupt(proposal)
        accept = bool(answer.get("accept")) if isinstance(answer, dict) else bool(answer)
        note = str(answer.get("note", ""))[:200] if isinstance(answer, dict) else ""
        self._emit(actor=et.LEARNER, type=et.HITL_RESUME, caused_by=self._pause_eid,
                   payload={"gate": "planner_approval", "accepted": accept, "note": note})
        self._pending_approval = None
        return {"approval": {"accept": accept, "note": note}}

    def _node_speak(self, ch: dict) -> dict:
        """Output rails + land the winning message (or record the silence)."""
        decision = self._decision
        spoke_turn = self.state.turn_index
        self.state.turn_index += 1
        self._code_changed = False

        if decision.winner is None:
            self._speak_for_silence(decision, spoke_turn)
            self._turn_result = TurnResult(None, None, decision)
            return {}

        approval = ch.get("approval")
        if approval is not None and not approval.get("accept", True):
            self._turn_result = TurnResult(None, None, decision)
            return {}

        winner_bid = next(b for b in self._bids if b.agent == decision.winner)
        msg = winner_bid.draft
        if self.settings.rails_enabled:
            d = check_output(msg)
            if not d.allowed:
                get_metrics().guardrail(rail=d.rule, direction="output")
                self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER, caused_by=self._dec_id,
                           payload={"rule": f"output_rail:{d.rule}", "matched": d.matched,
                                    "agent": decision.winner})
                self._turn_result = TurnResult(None, None, decision)
                return {}

        self.state.history.append({"role": "assistant", "content": msg, "agent": decision.winner})
        self.state.speak_counts[decision.winner] = self.state.speak_counts.get(decision.winner, 0) + 1
        if decision.winner == "motivator":
            self.state.last_motivator_turn = spoke_turn
        tutor_eid = self._emit(actor=decision.winner, type=et.TUTOR_MESSAGE, caused_by=self._dec_id,
                               payload={"text": msg, "agent": decision.winner, "model": self.bid_llm.model})
        self._last_speaker = (decision.winner, tutor_eid or "")
        self._emit_confidence(winner_bid, tutor_eid, spoke_turn)
        self._maybe_nudge_challenge(winner_bid, tutor_eid, spoke_turn)
        self._turn_result = TurnResult(decision.winner, msg, decision)
        return {}

    def _speak_for_silence(self, decision, turn: int) -> None:
        """A silent turn still lands a message, from the COORDINATOR."""
        if not getattr(self.settings, "coordinator_facilitation", True):
            return
        turn_state = self._turn
        after_verify = bool(turn_state and "verify" in " ".join(
            t for tags in (self._elig or {}).values() for t in (tags[1] if tags else ())))
        text = silence_line(after_correction=self._corrected_this_turn,
                            after_verify=after_verify, turn=turn)
        self._emit(actor=et.COORDINATOR, type=et.TUTOR_MESSAGE, caused_by=self._dec_id,
                   payload={"text": text, "agent": "coordinator",
                            "facilitation": "silence_standin",
                            "after_correction": self._corrected_this_turn,
                            "turn": turn})

    def _maybe_nudge_challenge(self, bid, tutor_eid: str | None, turn: int) -> None:
        """Occasionally invite the learner to challenge an ungrounded claim."""
        if not getattr(self.settings, "challenge_nudges", True):
            return
        grounded = bool(list(getattr(bid, "grounded_in", []) or []))
        if not should_nudge_challenge(
                grounded=grounded, turn=turn, nudges_so_far=self._nudges,
                last_nudge_turn=self._last_nudge_turn,
                corrections_so_far=self._corrections,
                every=getattr(self.settings, "challenge_nudge_every", 4),
                cap=getattr(self.settings, "challenge_nudge_max", 2)):
            return
        self._nudges += 1
        self._last_nudge_turn = turn
        self._emit(actor=et.COORDINATOR, type=et.CHALLENGE_PROMPTED,
                   caused_by=tutor_eid,
                   refs=[i for i in (tutor_eid,) if i],
                   payload={"text": challenge_nudge(self._nudges - 1),
                            "about_agent": bid.agent, "turn": turn,
                            "nudge_index": self._nudges})

    def _emit_confidence(self, bid, tutor_eid: str | None, turn: int) -> None:
        """One ``confidence_statement`` per message that actually lands (RQ2)."""
        grounded = list(getattr(bid, "grounded_in", []) or [])
        source = self._grounding_source.get(bid.agent, "execution" if grounded else "none")
        self._emit(actor=bid.agent, type=et.CONFIDENCE_STATEMENT, caused_by=tutor_eid,
                   refs=[i for i in (tutor_eid,) if i],
                   payload={"agent": bid.agent,
                            "confidence": round(float(getattr(bid, "confidence", 0.0) or 0.0), 3),
                            "salience": round(float(getattr(bid, "salience", 0.0) or 0.0), 3),
                            "grounded": bool(grounded),
                            "grounded_in": grounded,
                            "grounding_source": source if grounded else "none",
                            "hint_level": self.state.hint_level,
                            "turn": turn})

    def _build_turn_state(self, message: str) -> TurnState:
        msg = message.lower()
        if any(k in msg for k in _REQUEST_SOLVE):
            req = "solve"
        elif any(k in msg for k in _REQUEST_HINT):
            req = "hint"
        else:
            req = ""
        planning = any(k in msg for k in _PLANNING)
        concept = any(k in msg for k in _LEARNING)
        confused = any(k in msg for k in _CONFUSED)
        verify = any(k in msg for k in _VERIFY)
        disengaged = any(k in msg for k in _DISENGAGED)

        if req == "hint" and concept and not any(k in msg for k in _STRONG_HINT):
            req = ""

        summoned = self.state.summon_next
        self.state.summon_next = ""
        dismissed = tuple(a for a, until in self.state.dismissed_until.items()
                          if self.state.turn_index < until)
        if summoned == "solver":
            req = "solve"
            summoned = ""

        events = self.tracer.store.load(self.tracer.session_id) if self.tracer else []
        signals = derive_signals(events)
        cooldown = (self.state.turn_index - self.state.last_motivator_turn) < self.settings.motivator_cooldown
        if summoned == "motivator":
            cooldown = False
        if disengaged:
            cooldown = False
        recent = [
            {"agent": h.get("agent", ""), "content": h.get("content", "")}
            for h in self.state.history if h.get("role") == "assistant"
        ][-10:]
        transcript = []
        for h in self.state.history[-_TRANSCRIPT_TURNS:]:
            content = (h.get("content") or "").strip()
            if not content:
                continue
            if h.get("role") == "assistant":
                transcript.append({"role": "agent", "who": h.get("agent", "") or "agent",
                                   "content": content})
            else:
                who, _, said = content.partition(": ")
                if not said:
                    who, said = "the learner", content
                transcript.append({"role": "learner", "who": who, "content": said})
        return TurnState(
            turn_index=self.state.turn_index, code=self.state.code, code_changed=self._code_changed,
            last_result=self.last_result, hint_level=self.state.hint_level, learner_message=message,
            explicit_request=req, planning_intent=planning, concept_intent=concept,
            confusion_intent=confused, disengaged_intent=disengaged,
            test_report=self.last_report.summary() if self.last_report else "",
            solver_direct_enabled=getattr(self.settings, "solver_direct_answer", True),
            signals=signals,
            motivator_on_cooldown=cooldown, speak_counts=dict(self.state.speak_counts),
            recent_agent_messages=recent, transcript=transcript,
            verify_intent=verify,
            last_speaker=(self._last_speaker[0] if self._last_speaker else ""),
            summoned=summoned, dismissed=dismissed,
            language=self.language,
            project_phase=(self.project.phase
                           if self.project is not None
                           and getattr(self.settings, "project_facilitation", True) else ""))

    def _finish_silence(self, eligible_now: list, reason: str, turn_calls: int) -> ArbitrationDecision:
        decision = ArbitrationDecision(
            turn=self.state.turn_index, winner=None, reason=reason, candidates=[],
            speak_threshold=self.settings.speak_threshold, weights={}, eligible=eligible_now,
            llm_calls_this_turn=turn_calls)
        payload = decision.to_payload()
        payload["latency_ms"] = self._latency_ms()
        self._report_turn(decision, payload["latency_ms"])
        self._emit(actor=et.COORDINATOR, type=et.ARBITRATION_DECISION,
                   caused_by=self._last_learner_eid, payload=payload)
        self._decision = decision
        self.state.turn_index += 1
        self._code_changed = False
        return decision
