"""RQ2 calibration: ``confidence_statement`` is actually emitted."""
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.orchestrator import Orchestrator
from learnloop.trace import JsonlTraceStore, Tracer
from learnloop.trace import event_types as et

_SPEAKS = (
    '{"planner": {"wants_to_speak": true, "salience": 0.8, "confidence": 0.65, '
    '"draft": "What is the first thing you want this to do?", "rationale": "kickoff"}}'
)
_SILENT = '{"planner": {"wants_to_speak": false, "salience": 0.1, "confidence": 0.1}}'
_CRITIC_SPEAKS = (
    '{"critic": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.7, '
    '"draft": "It passes. What happens on an empty list?", "rationale": "clean run"}, '
    '"planner": {"wants_to_speak": false}}'
)


class StubLLM:
    model = "stub-model"

    def __init__(self, text=_SPEAKS):
        self._text = text

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn", usage={})


class StubSandbox:
    name = "stub"

    def __init__(self, ok=True):
        self.ok = ok

    def run(self, code, *, timeout_s=None, language="python"):
        if self.ok:
            return ExecutionResult(stdout="all tests passed", stderr="", returncode=0,
                                   timed_out=False, duration_s=0.01)
        return ExecutionResult(stdout="", stderr="NameError: nope", returncode=1,
                               timed_out=False, duration_s=0.01)


def _orch(tmp_path, text=_SPEAKS, sandbox=None):
    settings = Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                        models_dir=tmp_path / "models", data_dir=tmp_path,
                        projects_dir=tmp_path / "projects", planner_approval_gate=False)
    store = JsonlTraceStore(settings.traces_dir)
    tracer = Tracer("sess_conf", store)
    stub = StubLLM(text)
    orch = Orchestrator(settings, tracer=tracer, session_id="sess_conf",
                        llm=stub, bid_llm=stub, sandbox=sandbox or StubSandbox())
    return orch, store


def _of(store, kind):
    return [e for e in store.load("sess_conf") if e.type == kind]


def test_a_landed_message_emits_exactly_one_confidence_statement(tmp_path):
    orch, store = _orch(tmp_path)
    orch.step("where do I start with this?")

    said = _of(store, et.CONFIDENCE_STATEMENT)
    spoke = _of(store, et.TUTOR_MESSAGE)
    assert len(spoke) == 1
    assert len(said) == 1
    assert said[0].payload["agent"] == "planner"
    assert said[0].payload["confidence"] == 0.65
    assert spoke[0].id in said[0].refs


def test_silence_states_no_confidence(tmp_path):
    """A turn nobody won is not a claim, so there is nothing to calibrate."""
    orch, store = _orch(tmp_path, text=_SILENT)
    orch.step("ok thanks")
    assert _of(store, et.CONFIDENCE_STATEMENT) == []


def test_grounded_is_stamped_from_real_tool_results(tmp_path):
    """The grounded/ungrounded split is what RQ3's whole analysis rests on, so it must come from."""
    orch, store = _orch(tmp_path, text=_CRITIC_SPEAKS)
    orch.set_code("print('hi')")
    orch.run_code()
    orch.step("does that look right?")

    said = _of(store, et.CONFIDENCE_STATEMENT)[-1]
    assert said.payload["agent"] == "critic"
    known = {e.id for e in store.load("sess_conf")}
    assert said.payload["grounded"] is True
    assert said.payload["grounded_in"], "grounded_in must name real trace event ids"
    assert set(said.payload["grounded_in"]) <= known


def test_the_planner_is_never_grounded_in_executed_code(tmp_path):
    """Worth pinning because it confounds RQ3's role stratification: the Planner never receives."""
    orch, store = _orch(tmp_path)
    orch.set_code("print('hi')")
    orch.run_code()
    orch.step("what should we do next?")

    said = _of(store, et.CONFIDENCE_STATEMENT)[-1]
    assert said.payload["agent"] == "planner"
    assert said.payload["grounded"] is False
    assert said.payload["grounding_source"] == "none"


def test_a_planner_claim_backed_by_a_web_search_is_grounded_and_labelled(tmp_path):
    """RQ3, the Planner's own within-role comparison (author ask, 2026-08-03)."""
    import learnloop.tools.websearch as ws

    orch, store = _orch(tmp_path)
    orch.settings.tavily_api_key = "test-key"
    monkey = [ws.SearchResult(title="Real Python: loops", url="https://realpython.com/x",
                              snippet="a tutorial")]
    original, ws.search = ws.search, lambda *a, **k: monkey
    try:
        orch.step("can you send me some links about python loops?")
    finally:
        ws.search = original

    said = _of(store, et.CONFIDENCE_STATEMENT)[-1]
    assert said.payload["agent"] == "planner"
    assert said.payload["grounded"] is True
    assert said.payload["grounding_source"] == "web_search"
    known = {e.id for e in store.load("sess_conf")}
    assert set(said.payload["grounded_in"]) <= known


def test_grounding_source_names_execution_for_a_content_agent(tmp_path):
    """The other half of the same split: a Critic grounded in a run is labelled as such, so the."""
    orch, store = _orch(tmp_path, text=_CRITIC_SPEAKS)
    orch.set_code("print('hi')")
    orch.run_code()
    orch.step("does that look right?")

    said = _of(store, et.CONFIDENCE_STATEMENT)[-1]
    assert said.payload["agent"] == "critic"
    assert said.payload["grounding_source"] == "execution"


def test_a_claim_with_no_run_behind_it_is_marked_ungrounded(tmp_path):
    """The ungrounded stratum has to fill up or there is no comparison to make."""
    orch, store = _orch(tmp_path)
    orch.step("roughly how many operations does this do on 10,000 items?")

    said = _of(store, et.CONFIDENCE_STATEMENT)[-1]
    assert said.payload["grounded"] is False
    assert said.payload["grounded_in"] == []


def test_the_hint_rung_rides_along(tmp_path):
    """Over-reliance and calibration are read together: a confident claim at rung 4 is a different."""
    orch, store = _orch(tmp_path)
    orch.request_hint()
    orch.request_hint()
    orch.step("what now?")
    assert _of(store, et.CONFIDENCE_STATEMENT)[-1].payload["hint_level"] == 2


def test_personas_ask_for_a_stated_position_on_open_questions(tmp_path):
    """RQ2 step 3: a learner can only correct a position that was taken."""
    from learnloop.agents.personas import system_for
    for agent in ("critic", "debugger", "solver", "planner"):
        text = system_for(agent)
        assert "NO SINGLE RIGHT ANSWER" in text
        assert "confidence as a percentage" in text
    assert "NO SINGLE RIGHT ANSWER" not in system_for("motivator")
