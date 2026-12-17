"""Build item B3 (RQ4): task-defined sub-goals, and who ends up owning them."""
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.project import ProjectState
from learnloop.trace import event_types as et
from learnloop.web.group import GroupManager

_SUB_GOALS = ["Sort and validate the input",
              "Write the merge loop",
              "Decide the touching-endpoint policy"]


class StubLLM:
    model = "stub-model"

    def __init__(self, text='{"planner": {"wants_to_speak": false}}'):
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


def _settings(tmp_path):
    return Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                    models_dir=tmp_path / "models", data_dir=tmp_path,
                    projects_dir=tmp_path / "projects", planner_approval_gate=False)


def _group(tmp_path, sub_goals=_SUB_GOALS, stub=None):
    mgr = GroupManager()
    stub = stub or StubLLM()
    grp = mgr.create(title="Merge intervals", details="Merge overlapping intervals.",
                     owner_id="alice_id", owner_name="alice", sub_goals=sub_goals,
                     settings=_settings(tmp_path), llm=stub, bid_llm=stub,
                     sandbox=StubSandbox())
    mgr.join(grp.join_code, "bob_id", "bob")
    return mgr, grp


def _events(grp, kind):
    return [e for e in grp.store.load(grp.id) if e.type == kind]


def test_ids_are_code_assigned_in_order(tmp_path):
    """S1..Sn come from the code, never from model output or the browser: they are the join key."""
    _mgr, grp = _group(tmp_path)
    assert [g.id for g in grp.project.sub_goals] == ["S1", "S2", "S3"]
    assert grp.project.sub_goals[2].title == "Decide the touching-endpoint policy"


def test_the_breakdown_is_logged_at_creation(tmp_path):
    """"Nobody took S3" is a finding, and it is only readable if S3 is logged even when no one."""
    _mgr, grp = _group(tmp_path)
    ev = _events(grp, et.SUB_GOAL_PROPOSED)
    assert len(ev) == 1
    assert ev[0].payload["source"] == "task"
    assert [g["id"] for g in ev[0].payload["sub_goals"]] == ["S1", "S2", "S3"]


def test_a_project_without_sub_goals_logs_nothing_and_stays_empty(tmp_path):
    _mgr, grp = _group(tmp_path, sub_goals=[])
    assert grp.project.sub_goals == []
    assert _events(grp, et.SUB_GOAL_PROPOSED) == []
    assert grp.snapshot()["sub_goals"] == []


def test_taking_a_sub_goal_emits_one_event_with_the_owner(tmp_path):
    _mgr, grp = _group(tmp_path)
    out = grp.take_sub_goal("bob_id", "bob", "S2")
    assert out["changed"] is True

    ev = _events(grp, et.SUB_GOAL_ASSIGNED)
    assert len(ev) == 1
    assert ev[0].payload["sub_goal"] == "S2"
    assert ev[0].payload["owner"] == "bob"
    assert ev[0].payload["owner_id"] == "bob_id"
    assert ev[0].payload["by"] == "bob"


def test_a_no_op_click_emits_nothing(tmp_path):
    """The entropy analysis counts allocation events, so a second identical click must not look."""
    _mgr, grp = _group(tmp_path)
    grp.take_sub_goal("bob_id", "bob", "S2")
    out = grp.take_sub_goal("bob_id", "bob", "S2")
    assert out["changed"] is False
    assert len(_events(grp, et.SUB_GOAL_ASSIGNED)) == 1


def test_releasing_clears_the_owner(tmp_path):
    _mgr, grp = _group(tmp_path)
    grp.take_sub_goal("bob_id", "bob", "S1")
    grp.take_sub_goal("bob_id", "bob", "S1", owner="")
    assert grp.project.find_sub_goal("S1").owner == ""
    assert _events(grp, et.SUB_GOAL_ASSIGNED)[-1].payload["owner"] == ""


def test_status_changes_are_recorded(tmp_path):
    _mgr, grp = _group(tmp_path)
    grp.take_sub_goal("alice_id", "alice", "S3")
    grp.take_sub_goal("alice_id", "alice", "S3", owner="alice", status="done")
    assert grp.project.find_sub_goal("S3").status == "done"


def test_unknown_sub_goal_is_refused(tmp_path):
    import pytest
    _mgr, grp = _group(tmp_path)
    with pytest.raises(ValueError):
        grp.take_sub_goal("bob_id", "bob", "S9")


def test_taking_a_sub_goal_costs_no_llm_call(tmp_path):
    """Claiming work must never be rationed by cost, or RQ4 measures budget rather than."""
    stub = StubLLM()
    _mgr, grp = _group(tmp_path, stub=stub)
    before = stub.calls
    grp.take_sub_goal("bob_id", "bob", "S1")
    grp.take_sub_goal("alice_id", "alice", "S2")
    assert stub.calls == before


def test_planner_suggestion_is_not_an_assignment(tmp_path):
    st = ProjectState(group_id="g1")
    st.ensure_participant("alice")
    st.ensure_participant("bob")
    st.set_sub_goals(_SUB_GOALS)

    ups = st.apply({"sub_goal_assignments": [
        {"id": "S1", "owner": "bob", "why": "you said you like input validation"}]})

    assert ups, "a real suggestion produces an update record"
    g = st.find_sub_goal("S1")
    assert g.proposed_owner == "bob"
    assert g.owner == "", "a suggestion must not set the owner"


def test_planner_cannot_invent_a_person_or_a_sub_goal(tmp_path):
    st = ProjectState(group_id="g1")
    st.ensure_participant("alice")
    st.set_sub_goals(_SUB_GOALS)

    ups = st.apply({"sub_goal_assignments": [
        {"id": "S1", "owner": "carol"},
        {"id": "S99", "owner": "alice"},
    ]})
    assert ups == []
    assert st.find_sub_goal("S1").proposed_owner == ""


def test_accepting_the_suggestion_is_flagged_in_the_trace(tmp_path):
    """RQ4's real question in one boolean: did the group take the Planner's suggestion, or route."""
    _mgr, grp = _group(tmp_path)
    grp.project.apply({"sub_goal_assignments": [{"id": "S1", "owner": "bob"}]})

    grp.take_sub_goal("bob_id", "bob", "S1")
    accepted = _events(grp, et.SUB_GOAL_ASSIGNED)[-1].payload
    assert accepted["accepted_planner_suggestion"] is True
    assert accepted["planner_suggested"] == "bob"

    grp.project.apply({"sub_goal_assignments": [{"id": "S2", "owner": "bob"}]})
    grp.take_sub_goal("alice_id", "alice", "S2")
    overridden = _events(grp, et.SUB_GOAL_ASSIGNED)[-1].payload
    assert overridden["accepted_planner_suggestion"] is False
    assert overridden["planner_suggested"] == "bob"


def test_sub_goals_reach_the_planner_context_with_their_owners(tmp_path):
    st = ProjectState(group_id="g1")
    st.ensure_participant("alice")
    st.set_sub_goals(_SUB_GOALS)
    st.assign_sub_goal("S1", owner="alice", owner_id="alice_id")

    block = st.context_block()
    assert "S1: Sort and validate the input | taken by alice" in block
    assert "S2" in block and "UNCLAIMED" in block


def test_context_block_omits_sub_goals_entirely_when_there_are_none(tmp_path):
    st = ProjectState(group_id="g1")
    st.ensure_participant("alice")
    assert "Sub-goals" not in st.context_block()


def test_sub_goals_survive_a_save_and_load(tmp_path):
    """They live in the durable project document, so a group rebuilt after a server restart still."""
    from learnloop.orchestration.project import ProjectStore
    store = ProjectStore(tmp_path / "projects")
    st = ProjectState(group_id="g1")
    st.ensure_participant("alice")
    st.set_sub_goals(_SUB_GOALS)
    st.assign_sub_goal("S2", owner="alice", owner_id="alice_id", status="doing")
    store.save(st)

    fresh = ProjectStore(tmp_path / "projects").load("g1")
    g = fresh.find_sub_goal("S2")
    assert g.owner == "alice" and g.status == "doing" and g.owner_id == "alice_id"
