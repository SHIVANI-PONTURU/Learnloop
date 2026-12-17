"""Build items B1 and B2 (RQ2): corrections in group sessions."""
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.trace import event_types as et
from learnloop.web.group import GroupManager

_PLANNER_BID = (
    '{"planner": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.8, '
    '"draft": "Shall we sketch the first step?", "rationale": "kickoff"}}'
)


class StubLLM:
    model = "stub-model"

    def __init__(self, text=_PLANNER_BID):
        self._text = text
        self.calls = 0

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        self.calls += 1
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn", usage={})


class StubSandbox:
    name = "stub"

    def run(self, code, *, timeout_s=None, language="python"):
        return ExecutionResult(stdout="", stderr="NameError: name 'x' is not defined",
                               returncode=1, timed_out=False, duration_s=0.01)


def _settings(tmp_path):
    return Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                    models_dir=tmp_path / "models", data_dir=tmp_path,
                    projects_dir=tmp_path / "projects", planner_approval_gate=False)


def _group(tmp_path, stub=None, **kw):
    mgr = GroupManager()
    stub = stub or StubLLM()
    grp = mgr.create(title="Merge intervals", details="Merge overlapping intervals.",
                     owner_id="alice_id", owner_name="alice",
                     settings=_settings(tmp_path), llm=stub, bid_llm=stub,
                     sandbox=StubSandbox(), **kw)
    return mgr, grp


def _events(grp, kind):
    return [e for e in grp.store.load(grp.id) if e.type == kind]


def test_chat_mode_records_a_keyword_correction_with_no_llm_call(tmp_path):
    stub = StubLLM()
    _mgr, grp = _group(tmp_path, stub=stub)
    grp.invoke("alice_id", "alice", "/learnloop where do we start?")
    calls_after_turn = stub.calls

    grp.chat("bob_id", "bob", "that's wrong, [1,4] and [4,5] do not overlap for a calendar")

    corrections = _events(grp, et.CORRECTION)
    assert len(corrections) == 1
    assert corrections[0].payload["route"] == "keyword"
    assert corrections[0].payload["learner"] == "bob"
    assert corrections[0].payload["learner_id"] == "bob_id"
    assert stub.calls == calls_after_turn
    assert _events(grp, et.BELIEF_UPDATE)


def test_chat_correction_needs_somebody_to_have_spoken(tmp_path):
    """The phrase list false-positives ("no, it works now!"), so with nothing to correct it stays."""
    _mgr, grp = _group(tmp_path)
    grp.chat("bob_id", "bob", "that's wrong I think")
    assert _events(grp, et.CORRECTION) == []


def test_chat_correction_lands_on_the_acting_member_not_the_owner(tmp_path):
    """Beliefs are per member. A correction typed by bob must move bob's model."""
    _mgr, grp = _group(tmp_path)
    grp.invoke("alice_id", "alice", "/learnloop where do we start?")
    grp.chat("bob_id", "bob", "no, it does not merge touching intervals")

    models = tmp_path / "models"
    assert (models / "bob_id.json").exists()
    import json
    bob = json.loads((models / "bob_id.json").read_text(encoding="utf-8"))
    assert bob["learner_model_of_ai"]["corrections"] == 1
    if (models / "alice_id.json").exists():
        alice = json.loads((models / "alice_id.json").read_text(encoding="utf-8"))
        assert alice["learner_model_of_ai"]["corrections"] == 0


def test_group_correct_records_agent_learner_and_route(tmp_path):
    _mgr, grp = _group(tmp_path)
    grp.invoke("alice_id", "alice", "/learnloop where do we start?")
    grp.correct("bob_id", "bob", "the empty list should return [], not crash",
                agent="planner")

    corr = _events(grp, et.CORRECTION)[-1]
    assert corr.payload["route"] == "button"
    assert corr.payload["corrected_agent"] == "planner"
    assert corr.payload["learner"] == "bob"
    assert corr.payload["learner_id"] == "bob_id"


def test_explicit_challenge_is_never_dropped_before_a_first_speaker(tmp_path):
    """STATE.md logged this as an open bug: a correction sent before any agent had spoken vanished."""
    _mgr, grp = _group(tmp_path)
    grp.correct("alice_id", "alice", "you have not even run it yet", agent="critic")
    corr = _events(grp, et.CORRECTION)
    assert len(corr) == 1
    assert corr[0].payload["corrected_agent"] == "critic"


def test_a_correction_causes_belief_updates_linked_back_to_it(tmp_path):
    """The co-evolution claim in one assertion: every belief update names the correction that."""
    _mgr, grp = _group(tmp_path)
    grp.invoke("alice_id", "alice", "/learnloop where do we start?")
    grp.correct("bob_id", "bob", "sorting first is required", agent="planner")

    corr = _events(grp, et.CORRECTION)[-1]
    caused = [e for e in _events(grp, et.BELIEF_UPDATE) if e.caused_by == corr.id]
    assert caused, "belief updates must link back to their correction"
    assert all("before" in e.payload and "after" in e.payload for e in caused)
