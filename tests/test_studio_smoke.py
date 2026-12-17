"""Phase 4: end-to-end studio turn with a STUB LLM + STUB sandbox, no Bedrock, no Docker."""
from learnloop.config import Settings
from learnloop.domain.tasks import FACTORIAL
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.orchestrator import Orchestrator
from learnloop.trace import JsonlTraceStore, Tracer
from learnloop.trace import event_types as et
from learnloop.trace.verify import check_one_speaker

_STUB_BIDS = (
    '{"debugger": {"wants_to_speak": true, "salience": 0.8, "confidence": 0.7, '
    '"draft": "What does the AssertionError tell you about factorial(0)?", "rationale": "failing test"}, '
    '"planner": {"wants_to_speak": false, "salience": 0.3, "confidence": 0.3, "draft": "", "rationale": "defer to debugger"}}'
)


class StubLLM:
    model = "stub-model"

    def __init__(self, text):
        self._text = text

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn", usage={})


class StubSandbox:
    name = "stub"

    def run(self, code, *, timeout_s=None, language="python"):
        return ExecutionResult(stdout="", stderr="AssertionError: factorial(0) -> 0, expected 1",
                               returncode=1, timed_out=False, duration_s=0.01)


def test_studio_turn_selects_one_speaker_and_logs_everything(tmp_path):
    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "costs", models_dir=tmp_path / "models")
    store = JsonlTraceStore(tmp_path)
    tracer = Tracer("sessSmoke", store)
    stub = StubLLM(_STUB_BIDS)
    orch = Orchestrator(settings, llm=stub, bid_llm=stub, sandbox=StubSandbox(),
                        tracer=tracer, session_id="sessSmoke")

    orch.set_task(FACTORIAL)
    orch.run_code()
    result = orch.step("I ran it; where should I look?")

    assert result.winner == "debugger"
    assert result.message

    events = store.load("sessSmoke")
    assert sum(1 for e in events if e.type == et.BID) == 2
    assert sum(1 for e in events if e.type == et.ARBITRATION_DECISION) == 1
    assert sum(1 for e in events if e.type == et.TUTOR_MESSAGE) == 1

    dbg_bid = next(e for e in events if e.type == et.BID and e.payload["agent"] == "debugger")
    assert dbg_bid.payload["grounded_in"]
    assert dbg_bid.payload["risk"] == "low" and dbg_bid.payload["priority"] == 90

    dec = next(e for e in events if e.type == et.ARBITRATION_DECISION)
    lat = dec.payload.get("latency_ms")
    assert lat is not None and {"total", "bid", "overhead"} <= set(lat)
    assert lat["total"] >= lat["bid"] >= 0

    ok, problems = check_one_speaker(events)
    assert ok, problems


def test_editing_code_without_rerun_clears_stale_grounding(tmp_path):
    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "costs", models_dir=tmp_path / "models")
    tracer = Tracer("sessStale", JsonlTraceStore(tmp_path))
    stub = StubLLM(_STUB_BIDS)
    orch = Orchestrator(settings, llm=stub, bid_llm=stub, sandbox=StubSandbox(),
                        tracer=tracer, session_id="sessStale")
    orch.set_task(FACTORIAL)
    orch.run_code()
    assert orch.last_result is not None and orch._last_evidence

    orch.set_code("def factorial(n):\n    return 1\n")
    assert orch.last_result is None
    assert orch._last_evidence == ()


def test_resending_identical_code_is_a_noop(tmp_path):
    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "costs", models_dir=tmp_path / "models")
    tracer = Tracer("sessSame", JsonlTraceStore(tmp_path))
    stub = StubLLM(_STUB_BIDS)
    orch = Orchestrator(settings, llm=stub, bid_llm=stub, sandbox=StubSandbox(),
                        tracer=tracer, session_id="sessSame")
    orch.set_task(FACTORIAL)
    orch.run_code()
    orch._code_changed = False
    orch.set_code(FACTORIAL.starter_code)
    assert orch._code_changed is False
    assert orch.last_result is not None
    assert orch._last_evidence
