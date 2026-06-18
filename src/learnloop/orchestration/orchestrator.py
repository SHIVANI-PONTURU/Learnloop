"""The supervisor: a hand-rolled, deterministic bid-and-arbitrate loop (Phase 4).

Per turn: log the learner message -> (run code if changed) -> derive behavioural
signals from the trace -> compute event-driven eligibility -> curate per-agent
context -> collect bids (error-isolated) -> rule-based arbitration -> at most ONE
speaker. Every bid and the full arbitration decision are written to the trace, so
any speaker selection is reconstructable from the log.

A hard per-turn budget kill-switch and the step cap guarantee bounded cost and
termination. ``OrchestratorState`` is serializable and ``ran_this_turn`` makes the
code-run idempotent — the seams the Phase 6 LangGraph/HITL port needs.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..agents.bidder import get_bidder
from ..config import Settings, get_settings
from ..domain.tasks import Task
from ..execution import ExecutionResult, get_sandbox
from ..llm import get_llm
from ..trace import event_types as et
from .arbitrate import ArbitrationDecision, arbitrate
from .context import curate
from .eligibility import eligibility
from .signals import derive_signals
from .state import OrchestratorState, TurnState

_REQUEST_SOLVE = ("just tell", "give me the answer", "give me the code", "just give",
                  "solve it", "write it for me", "do it for me", "full solution", "full code")
_REQUEST_HINT = ("hint", "i'm stuck", "im stuck", "help me")
_PLANNING = ("what next", "whats next", "what's next", "where do i start", "where to start",
             "how should i", "what should i do", "how do i approach", "how to start", "where do i begin")
_CONTENT_AGENTS = ("critic", "debugger", "solver")


@dataclass
class TurnResult:
    winner: str | None
    message: str | None
    decision: ArbitrationDecision


class Orchestrator:
    def __init__(self, settings: Settings | None = None, *, llm=None, bid_llm=None,
                 sandbox=None, tracer=None, session_id: str | None = None):
        self.settings = settings or get_settings()
        self.llm = llm or get_llm(self.settings)  # the speaker model (e.g. Opus)
        if bid_llm is not None:
            self.bid_llm = bid_llm
        elif self.settings.bid_provider == "primary":
            self.bid_llm = self.llm
        else:
            self.bid_llm = get_llm(self.settings.model_copy(update={"model": self.settings.bid_model}))
        self.sandbox = sandbox or get_sandbox(self.settings)
        self.tracer = tracer
        self.bidder = get_bidder(self.settings, self.bid_llm)

        sid = session_id or (tracer.session_id if tracer else "studio")
        self.state = OrchestratorState(session_id=sid)
        self.task: Task | None = None
        self.last_result: ExecutionResult | None = None
        self._code_changed = False
        self._last_evidence: tuple = ()
        self._last_learner_eid: str | None = None

    # --- tracing helper ---
    def _emit(self, **kw) -> str | None:
        return self.tracer.emit(**kw) if self.tracer else None

    # --- state mutations (mirror the Phase 1 tutor) ---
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

    def set_code(self, code: str) -> None:
        self.state.code = code
        self._code_changed = True
        # The edited code has no run output yet. Drop stale evidence + result so a
        # content agent can't be grounded in (or shown) a PREVIOUS run's output for
        # code that hasn't been executed — it stays ungrounded/ineligible until re-run.
        self.last_result = None
        self._last_evidence = ()
        self._emit(actor=et.LEARNER, type=et.CODE_UPDATED, payload={"code": code})

    def run_code(self) -> ExecutionResult:
        script = self.state.code
        if self.task and self.task.tests:
            script = self.state.code + "\n\n# --- task tests ---\n" + self.task.tests
        call_id = self._emit(actor=et.RUNNER, type=et.TOOL_CALL,
                             payload={"tool": "run_python", "sandbox": self.sandbox.name, "script": script})
        self.last_result = self.sandbox.run(script)
        res_id = self._emit(actor=et.RUNNER, type=et.TOOL_RESULT, caused_by=call_id, payload={
            "stdout": self.last_result.stdout, "stderr": self.last_result.stderr,
            "returncode": self.last_result.returncode, "timed_out": self.last_result.timed_out,
            "duration_s": self.last_result.duration_s})
        self._last_evidence = tuple(x for x in (res_id, call_id) if x)
        return self.last_result

    def request_hint(self) -> int:
        before = self.state.hint_level
        self.state.hint_level = min(before + 1, 4)
        self._emit(actor=et.LEARNER, type=et.HINT_ESCALATED,
                   payload={"from_level": before, "to_level": self.state.hint_level})
        return self.state.hint_level

    # --- the turn ---
    def step(self, message: str) -> TurnResult:
        self._last_learner_eid = self._emit(actor=et.LEARNER, type=et.LEARNER_MESSAGE, payload={"text": message})
        self.state.history.append({"role": "user", "content": message})
        state = self._build_turn_state(message)
        elig = eligibility(state)
        eligible_now = [a for a, (ok, _t) in elig.items() if ok]

        # Budget kill-switch (hard) — never start a turn over the session cap.
        if self.bidder.calls >= self.settings.max_session_llm_calls:
            self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER, caused_by=self._last_learner_eid,
                       payload={"rule": "session_budget_cap", "cap": self.settings.max_session_llm_calls})
            return self._silence(eligible_now, "budget_cap", 0)

        if not eligible_now:
            return self._silence(eligible_now, "no_eligible_agents", 0)

        curated, tags = {}, {}
        for a in eligible_now:
            evidence = self._last_evidence if a in _CONTENT_AGENTS else ()
            curated[a] = curate(a, state,
                                task_title=self.task.title if self.task else "(free-form session)",
                                task_statement=self.task.statement if self.task else "",
                                evidence_ids=evidence)
            tags[a] = elig[a][1]

        calls_before = self.bidder.calls
        try:
            bids = self.bidder.bid(curated, self.state.turn_index, tags)
        except Exception as exc:  # noqa: BLE001 - the bidder isolates per-call, but belt-and-braces
            self._emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER, caused_by=self._last_learner_eid,
                       payload={"rule": "bidder_crash", "error": str(exc)})
            return self._silence(eligible_now, "bidder_error", self.bidder.calls - calls_before)
        turn_calls = self.bidder.calls - calls_before

        bid_ids = []
        for b in bids:
            bid_ids.append(self._emit(actor=b.agent, type=et.BID, caused_by=self._last_learner_eid, payload=b.to_payload()))

        decision = arbitrate(bids, eligible=eligible_now,
                             speak_threshold=self.settings.speak_threshold,
                             llm_calls_this_turn=turn_calls)
        dec_id = self._emit(actor=et.COORDINATOR, type=et.ARBITRATION_DECISION,
                            caused_by=self._last_learner_eid, refs=[i for i in bid_ids if i],
                            payload=decision.to_payload())

        spoke_turn = self.state.turn_index  # the turn this decision belongs to (pre-increment)
        self.state.turn_index += 1
        self._code_changed = False

        if decision.winner is None:
            return TurnResult(None, None, decision)

        winner_bid = next(b for b in bids if b.agent == decision.winner)
        msg = winner_bid.draft
        self.state.history.append({"role": "assistant", "content": msg, "agent": decision.winner})
        self.state.speak_counts[decision.winner] = self.state.speak_counts.get(decision.winner, 0) + 1
        if decision.winner == "motivator":
            # Anchor on the turn the Motivator actually spoke (same frame the cooldown
            # check uses), so the gap matches the configured motivator_cooldown.
            self.state.last_motivator_turn = spoke_turn
        self._emit(actor=decision.winner, type=et.TUTOR_MESSAGE, caused_by=dec_id,
                   payload={"text": msg, "agent": decision.winner, "model": self.bid_llm.model})
        return TurnResult(decision.winner, msg, decision)

    # --- internals ---
    def _build_turn_state(self, message: str) -> TurnState:
        msg = message.lower()
        if any(k in msg for k in _REQUEST_SOLVE):
            req = "solve"
        elif any(k in msg for k in _REQUEST_HINT):
            req = "hint"
        else:
            req = ""
        planning = any(k in msg for k in _PLANNING)
        events = self.tracer.store.load(self.tracer.session_id) if self.tracer else []
        signals = derive_signals(events)
        cooldown = (self.state.turn_index - self.state.last_motivator_turn) < self.settings.motivator_cooldown
        return TurnState(
            turn_index=self.state.turn_index, code=self.state.code, code_changed=self._code_changed,
            last_result=self.last_result, hint_level=self.state.hint_level, learner_message=message,
            explicit_request=req, planning_intent=planning, signals=signals,
            motivator_on_cooldown=cooldown, speak_counts=dict(self.state.speak_counts))

    def _silence(self, eligible_now: list, reason: str, turn_calls: int) -> TurnResult:
        decision = ArbitrationDecision(
            turn=self.state.turn_index, winner=None, reason=reason, candidates=[],
            speak_threshold=self.settings.speak_threshold, weights={}, eligible=eligible_now,
            llm_calls_this_turn=turn_calls)
        self._emit(actor=et.COORDINATOR, type=et.ARBITRATION_DECISION,
                   caused_by=self._last_learner_eid, payload=decision.to_payload())
        self.state.turn_index += 1
        self._code_changed = False
        return TurnResult(None, None, decision)
