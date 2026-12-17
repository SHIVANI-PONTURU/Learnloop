"""The Coordinator's two deterministic lines (author asks, 2026-08-03)."""
import pytest

from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.facilitation import (challenge_nudge, should_nudge_challenge,
                                                  silence_line)
from learnloop.orchestration.orchestrator import Orchestrator
from learnloop.trace import JsonlTraceStore, Tracer
from learnloop.trace import event_types as et
from learnloop.trace.verify import check_one_speaker

_SILENT = ('{"planner": {"wants_to_speak": false, "salience": 0.1, "confidence": 0.1}, '
           '"motivator": {"wants_to_speak": false}}')
_SPEAKS = ('{"planner": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.55, '
           '"draft": "I would sort first, maybe 60 percent sure.", "rationale": "open q"}}')


class StubLLM:
    model = "stub-model"

    def __init__(self, text=_SILENT):
        self._text = text
        self.calls = 0

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        self.calls += 1
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn", usage={})


class StubSandbox:
    name = "stub"

    def run(self, code, *, timeout_s=None, language="python"):
        return ExecutionResult(stdout="ok", stderr="", returncode=0,
                               timed_out=False, duration_s=0.01)


def _orch(tmp_path, text=_SILENT, **over):
    settings = Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                        models_dir=tmp_path / "models", data_dir=tmp_path,
                        projects_dir=tmp_path / "projects",
                        planner_approval_gate=False, **over)
    store = JsonlTraceStore(settings.traces_dir)
    stub = StubLLM(text)
    orch = Orchestrator(settings, tracer=Tracer("sess_fac", store), session_id="sess_fac",
                        llm=stub, bid_llm=stub, sandbox=StubSandbox())
    return orch, store, stub


def _of(store, kind):
    return [e for e in store.load("sess_fac") if e.type == kind]


def test_a_silent_turn_lands_a_coordinator_line(tmp_path):
    orch, store, _ = _orch(tmp_path, silence_rescue=False)
    orch.step("ok thanks")

    decisions = _of(store, et.ARBITRATION_DECISION)
    assert decisions and decisions[-1].payload["winner"] is None, "the turn really was silent"

    msgs = _of(store, et.TUTOR_MESSAGE)
    assert len(msgs) == 1
    assert msgs[-1].actor == et.COORDINATOR
    assert msgs[-1].payload["facilitation"] == "silence_standin"
    assert msgs[-1].payload["text"].strip()


def test_the_silence_is_still_recorded_for_the_analysis(tmp_path):
    """The measure must not move."""
    orch, store, _ = _orch(tmp_path, silence_rescue=False)
    orch.step("ok thanks")
    d = _of(store, et.ARBITRATION_DECISION)[-1]
    assert d.payload["winner"] is None
    assert "candidates" in d.payload


def test_the_stand_in_does_not_break_the_one_speaker_invariant(tmp_path):
    """The Coordinator is not one of the five bidding agents."""
    orch, store, _ = _orch(tmp_path, silence_rescue=False)
    orch.step("ok thanks")
    orch.step("still nothing?")
    ok, problems = check_one_speaker(store.load("sess_fac"))
    assert ok, problems


def test_a_challenged_turn_that_goes_quiet_gets_the_right_line(tmp_path):
    """The case the author raised."""
    orch, store, _ = _orch(tmp_path, silence_rescue=False)
    orch.step("what next?")
    orch._last_speaker = ("planner", "e_fake")
    orch.step("that is wrong, sorting first is required", correction=True)

    said = [e for e in _of(store, et.TUTOR_MESSAGE)
            if e.payload.get("facilitation") == "silence_standin"]
    assert said, "a silent turn after a correction still answers"
    assert said[-1].payload["after_correction"] is True
    assert "push" in said[-1].payload["text"].lower() or \
           "challenge" in said[-1].payload["text"].lower() or \
           "disagree" in said[-1].payload["text"].lower()


def test_the_stand_in_costs_no_model_call(tmp_path):
    """It is a fixed string chosen by Python."""
    orch, store, stub = _orch(tmp_path, silence_rescue=False)
    before = stub.calls
    orch.step("ok thanks")
    assert stub.calls - before <= 1


def test_it_can_be_turned_off_as_a_clean_ablation(tmp_path):
    orch, store, _ = _orch(tmp_path, silence_rescue=False, coordinator_facilitation=False)
    orch.step("ok thanks")
    assert _of(store, et.TUTOR_MESSAGE) == []


def test_wording_varies_by_turn_but_is_reproducible():
    """Variation by index, never by random choice: the same trace has to replay to the same text."""
    a, b = silence_line(turn=0), silence_line(turn=1)
    assert a != b
    assert silence_line(turn=0) == a
    assert silence_line(turn=3) == silence_line(turn=3)


def test_the_nudge_fires_on_an_ungrounded_claim(tmp_path):
    orch, store, _ = _orch(tmp_path, text=_SPEAKS)
    orch.step("should touching intervals merge?")

    nudges = _of(store, et.CHALLENGE_PROMPTED)
    assert len(nudges) == 1
    assert nudges[0].actor == et.COORDINATOR
    assert nudges[0].payload["about_agent"] == "planner"
    assert nudges[0].payload["text"].strip()
    assert _of(store, et.TUTOR_MESSAGE)[-1].id in nudges[0].refs


def test_a_grounded_claim_is_not_nudged():
    """A claim backed by a real run is one the learner can check by reading the output."""
    assert not should_nudge_challenge(grounded=True, turn=9, nudges_so_far=0,
                                      last_nudge_turn=-99, corrections_so_far=0,
                                      every=4, cap=2)


def test_nudging_stops_once_they_correct_unprompted():
    """The base rate needs no help once somebody is already doing it, and continuing would."""
    assert not should_nudge_challenge(grounded=False, turn=9, nudges_so_far=0,
                                      last_nudge_turn=-99, corrections_so_far=1,
                                      every=4, cap=2)


def test_nudges_are_spaced_and_capped():
    assert should_nudge_challenge(grounded=False, turn=4, nudges_so_far=1,
                                  last_nudge_turn=0, corrections_so_far=0,
                                  every=4, cap=2)
    assert not should_nudge_challenge(grounded=False, turn=3, nudges_so_far=1,
                                      last_nudge_turn=0, corrections_so_far=0,
                                      every=4, cap=2)
    assert not should_nudge_challenge(grounded=False, turn=99, nudges_so_far=2,
                                      last_nudge_turn=0, corrections_so_far=0,
                                      every=4, cap=2)


def test_the_cap_holds_across_a_whole_session(tmp_path):
    orch, store, _ = _orch(tmp_path, text=_SPEAKS, challenge_nudge_every=0)
    for i in range(8):
        orch.step(f"another open question {i}")
    assert len(_of(store, et.CHALLENGE_PROMPTED)) == 2


def test_nudges_can_be_turned_off_as_a_clean_ablation(tmp_path):
    orch, store, _ = _orch(tmp_path, text=_SPEAKS, challenge_nudges=False)
    orch.step("should touching intervals merge?")
    assert _of(store, et.CHALLENGE_PROMPTED) == []


def test_prompted_and_spontaneous_corrections_stay_separable(tmp_path):
    """The whole reason the nudge is a trace event."""
    orch, store, _ = _orch(tmp_path, text=_SPEAKS)
    orch.step("should touching intervals merge?")
    prompted_at = _of(store, et.CHALLENGE_PROMPTED)[0].ts

    orch.step("no, a calendar would not merge them", correction=True)
    corr = _of(store, et.CORRECTION)[-1]
    assert corr.payload["route"] == "button"
    assert corr.ts >= prompted_at, "the nudge came first, so this one is prompted"


def test_nudge_wording_varies_but_is_reproducible():
    assert challenge_nudge(0) != challenge_nudge(1)
    assert challenge_nudge(0) == challenge_nudge(0)


@pytest.mark.parametrize("turn", [0, 1, 2, 7, 40])
def test_every_line_is_non_empty_at_any_turn(turn):
    assert silence_line(turn=turn).strip()
    assert silence_line(after_correction=True, turn=turn).strip()
    assert silence_line(after_verify=True, turn=turn).strip()
    assert challenge_nudge(turn).strip()
