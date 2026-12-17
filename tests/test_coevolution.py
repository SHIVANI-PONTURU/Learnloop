"""Phase 5: mutual models + the correction -> belief-update loop. Pure, offline."""
import json

from learnloop.coevolution import (
    CoEvolution, detect_correction, infer_topics, shared_coevolution,
)
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.orchestrator import Orchestrator
from learnloop.trace import JsonlTraceStore, Tracer
from learnloop.trace import event_types as et


def test_detect_correction_keywords():
    assert detect_correction("No, that's wrong, the loop DOES run") is True
    assert detect_correction("actually, it prints 0 not 1") is True
    assert detect_correction("you misread my message") is True
    assert detect_correction("how do I fix this?") is False


def test_infer_topics_from_code():
    topics = infer_topics("def f(xs):\n    for x in xs:\n        pass")
    assert "loops" in topics and "functions" in topics
    assert "debugging" not in topics


def test_correction_updates_all_three_models(tmp_path):
    co = CoEvolution("learner1", tmp_path)
    before_conf = co.models["ai_self_model"]["confidence_by_agent"]["debugger"]
    before_rel = co.models["learner_model_of_ai"]["perceived_reliability"]
    ups = co.apply_correction(agent="debugger", learner_text="no, that's wrong", topics=["loops"])

    assert co.models["ai_self_model"]["confidence_by_agent"]["debugger"] < before_conf
    assert co.models["learner_model_of_ai"]["perceived_reliability"] < before_rel
    assert co.models["learner_model_of_ai"]["corrections"] == 1
    assert co.models["ai_self_model"]["blind_spots"][-1]["agent"] == "debugger"
    for u in ups:
        assert "path" in u and "after" in u and "reason" in u
    doc = json.loads(co.path().read_text(encoding="utf-8"))
    assert doc["learner_model_of_ai"]["corrections"] == 1
    co2 = CoEvolution("learner1", tmp_path)
    assert co2.models["learner_model_of_ai"]["corrections"] == 1


def test_disabled_ablation_is_a_noop(tmp_path):
    co = CoEvolution("learner2", tmp_path, enabled=False)
    assert co.apply_correction(agent="critic", learner_text="wrong", topics=["loops"]) == []
    assert co.context_block() == ""
    assert not co.path().exists()


def test_shared_instance_prevents_stale_clobber(tmp_path):
    session_co = shared_coevolution("learner_shared", tmp_path)
    profile_co = shared_coevolution("learner_shared", tmp_path)
    assert session_co is profile_co

    profile_co.apply_learner_edit(skill="loops", level=0.9)
    session_co.apply_correction(agent="critic", learner_text="wrong",
                                topics=["functions"])
    reloaded = CoEvolution("learner_shared", tmp_path)
    assert reloaded.models["ai_model_of_learner"]["skills"]["loops"]["level"] == 0.9
    assert reloaded.models["learner_model_of_ai"]["corrections"] == 1


def test_learner_edit_negotiable_olm(tmp_path):
    co = CoEvolution("learner3", tmp_path)
    ups = co.apply_learner_edit(skill="loops", level=0.9)
    assert co.models["ai_model_of_learner"]["skills"]["loops"]["level"] == 0.9
    assert co.models["ai_model_of_learner"]["skills"]["loops"]["confidence"] == 0.4
    assert any("negotiable OLM" in u["reason"] for u in ups)
    assert co.apply_learner_edit(skill="not_a_skill", level=0.5) == []


_STUB_BIDS = (
    '{"debugger": {"wants_to_speak": true, "salience": 0.8, "confidence": 0.7, '
    '"draft": "What does the error say?", "rationale": "failing test"}, '
    '"planner": {"wants_to_speak": false, "salience": 0.2, "confidence": 0.2, "draft": "", "rationale": ""}}'
)


class StubLLM:
    model = "stub-model"

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        return LLMResponse(text=_STUB_BIDS, model=self.model, stop_reason="end_turn", usage={})


class StubSandbox:
    name = "stub"

    def run(self, code, *, timeout_s=None, language="python"):
        return ExecutionResult(stdout="", stderr="AssertionError: nope",
                               returncode=1, timed_out=False, duration_s=0.01)


def test_correction_is_first_class_and_linked(tmp_path):
    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "c", models_dir=tmp_path / "m")
    store = JsonlTraceStore(tmp_path)
    tracer = Tracer("sessCoevo", store)
    stub = StubLLM()
    orch = Orchestrator(settings, llm=stub, bid_llm=stub, sandbox=StubSandbox(),
                        tracer=tracer, session_id="sessCoevo")
    orch.set_code("def f(n):\n    return n")
    orch.run_code()
    r1 = orch.step("why does it fail?")
    assert r1.winner == "debugger"

    orch.step("No, that's wrong, the assert is about f(0).")

    events = store.load("sessCoevo")
    corrections = [e for e in events if e.type == et.CORRECTION]
    updates = [e for e in events if e.type == et.BELIEF_UPDATE]
    assert len(corrections) == 1
    corr = corrections[0]
    assert corr.payload["corrected_agent"] == "debugger"
    linked = [u for u in updates if u.caused_by == corr.id]
    assert linked, "belief updates must link to the correction that caused them"
    for u in linked:
        assert "before" in u.payload and "after" in u.payload and "reason" in u.payload

    assert orch.coevo.models["learner_model_of_ai"]["corrections"] == 1
    assert orch.coevo.models["ai_self_model"]["confidence_by_agent"]["debugger"] < 0.7


def test_learner_model_reaches_content_agents_only(tmp_path):
    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "c", models_dir=tmp_path / "m")
    store = JsonlTraceStore(tmp_path)
    tracer = Tracer("sessCtx", store)
    stub = StubLLM()
    orch = Orchestrator(settings, llm=stub, bid_llm=stub, sandbox=StubSandbox(),
                        tracer=tracer, session_id="sessCtx")
    orch.set_code("x = 1")
    orch.run_code()
    orch.step("help")

    events = store.load("sessCtx")
    bids = [e for e in events if e.type == et.BID]
    for b in bids:
        keys = b.payload["context_keys"]
        if b.payload["agent"] in ("debugger", "critic", "solver", "planner"):
            assert "learner_model" in keys
        if b.payload["agent"] == "motivator":
            assert "learner_model" not in keys


def test_evidence_moves_a_belief_within_a_session(tmp_path):
    """Three passing runs must visibly change the estimate."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("u", tmp_path, enabled=True, step=0.12, damping=0.6)
    for _ in range(3):
        c.apply_run_result(ok=True, topics=["loops"], same_error_streak=0)
    assert c.models["ai_model_of_learner"]["skills"]["loops"]["level"] >= 0.55


def test_failing_runs_are_evidence_too(tmp_path):
    """Ordinary red iteration used to move nothing unless the SAME error repeated three times."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("u", tmp_path, enabled=True, step=0.12, damping=0.6)
    before = c.models["ai_model_of_learner"]["skills"]["strings"]["level"]
    c.apply_run_result(ok=False, topics=["strings"], same_error_streak=0,
                       implicated=["strings"])
    assert c.models["ai_model_of_learner"]["skills"]["strings"]["level"] < before


def test_confidence_damps_the_step(tmp_path):
    """A well-observed estimate should not lurch the way a cold-start one does."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("u", tmp_path, enabled=True, step=0.12, damping=0.6)
    cold = c._evidence_step("loops")
    c.models["ai_model_of_learner"]["skills"]["loops"]["confidence"] = 0.9
    warm = c._evidence_step("loops")
    assert warm < cold


def test_observations_are_counted_per_skill(tmp_path):
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("u", tmp_path, enabled=True)
    c.apply_run_result(ok=True, topics=["io"], same_error_streak=0)
    c.apply_run_result(ok=True, topics=["io"], same_error_streak=0)
    assert c.models["ai_model_of_learner"]["skills"]["io"]["observations"] == 2
    assert c.models["ai_model_of_learner"]["skills"]["loops"].get("observations", 0) == 0


def test_two_learners_with_different_histories_read_differently(tmp_path):
    """The actual complaint: the narrative was the same text for everybody."""
    from learnloop.coevolution import CoEvolution
    a = CoEvolution("a", tmp_path, enabled=True)
    b = CoEvolution("b", tmp_path, enabled=True)
    for _ in range(3):
        a.apply_run_result(ok=True, topics=["loops"], same_error_streak=0)
    for _ in range(3):
        b.apply_run_result(ok=False, topics=["strings"], same_error_streak=0)
    assert a.narrative()["derived"] != b.narrative()["derived"]


def test_a_learner_with_no_runs_is_told_so(tmp_path):
    """Distinct from "we looked and you are weak everywhere", which is what the cold-start model."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("fresh", tmp_path, enabled=True)
    assert "not watched you run any code yet" in c.narrative()["derived"]


def test_the_narrative_counts_runs_not_topic_touches(tmp_path):
    """Found 2026-08-05 while fixing the blanket penalty."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("u", tmp_path, enabled=True)
    c.apply_run_result(ok=True, topics=["loops", "conditionals", "functions",
                                        "data_structures", "io"], same_error_streak=0)
    assert c.runs_observed() == 1
    assert c.evidence()["runs"] == 1
    assert "built from 1 run " in c.narrative()["derived"]


def test_run_count_falls_back_to_a_lower_bound_on_older_model_files(tmp_path):
    """Files written before the counter existed have no runs_observed."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("legacy", tmp_path, enabled=True)
    c.apply_run_result(ok=True, topics=["loops", "io"], same_error_streak=0)
    c.apply_run_result(ok=True, topics=["loops"], same_error_streak=0)
    c.models["ai_model_of_learner"].pop("runs_observed")
    c.save()
    reloaded = CoEvolution("legacy", tmp_path, enabled=True)
    assert reloaded.runs_observed() == 2


def test_observation_count_survives_a_model_file_from_an_older_version(tmp_path):
    """Stored models predate the observations field; reading must not KeyError."""
    from learnloop.coevolution import CoEvolution
    c = CoEvolution("old", tmp_path, enabled=True)
    for sk in c.models["ai_model_of_learner"]["skills"].values():
        sk.pop("observations", None)
    c.save()
    reloaded = CoEvolution("old", tmp_path, enabled=True)
    assert reloaded.narrative()["derived"]
    reloaded.apply_run_result(ok=True, topics=["loops"], same_error_streak=0)
    assert reloaded.models["ai_model_of_learner"]["skills"]["loops"]["observations"] == 1
