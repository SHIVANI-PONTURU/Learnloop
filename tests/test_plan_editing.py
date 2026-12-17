"""Editing the project after it exists: the Plan panel's Details and Sub-goals."""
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

    def run(self, code, *, timeout_s=None, language="python", stdin=""):
        return ExecutionResult(stdout="ok", stderr="", returncode=0,
                               timed_out=False, duration_s=0.01)


def _settings(tmp_path):
    return Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                    models_dir=tmp_path / "models", data_dir=tmp_path,
                    projects_dir=tmp_path / "projects", planner_approval_gate=False)


def _group(tmp_path, sub_goals=None, stub=None, details="Merge overlapping intervals."):
    mgr = GroupManager()
    stub = stub or StubLLM()
    grp = mgr.create(title="Merge intervals", details=details,
                     owner_id="alice_id", owner_name="alice",
                     sub_goals=sub_goals or [],
                     settings=_settings(tmp_path), llm=stub, bid_llm=stub,
                     sandbox=StubSandbox())
    mgr.join(grp.join_code, "bob_id", "bob")
    return mgr, grp


def _events(grp, kind):
    return [e for e in grp.store.load(grp.id) if e.type == kind]


def test_appending_a_sub_goal_keeps_the_existing_ids_and_owners():
    st = ProjectState(group_id="g1")
    st.ensure_participant("alice")
    st.set_sub_goals(_SUB_GOALS)
    st.assign_sub_goal("S2", owner="alice", owner_id="alice_id", status="doing")

    st.update_sub_goals(_SUB_GOALS + ["Write the README"])

    assert [g.id for g in st.sub_goals] == ["S1", "S2", "S3", "S4"]
    kept = st.find_sub_goal("S2")
    assert kept.owner == "alice" and kept.status == "doing", "an edit must not release work"


def test_a_deleted_id_is_never_reused():
    """S2 removed leaves a gap on purpose."""
    st = ProjectState(group_id="g1")
    st.set_sub_goals(_SUB_GOALS)

    st.update_sub_goals([_SUB_GOALS[0], _SUB_GOALS[2]])
    assert [g.id for g in st.sub_goals] == ["S1", "S3"]

    st.update_sub_goals([_SUB_GOALS[0], _SUB_GOALS[2], "Something new"])
    assert [g.id for g in st.sub_goals] == ["S1", "S3", "S4"]


def test_reordering_carries_the_owner_with_the_job_not_the_position():
    st = ProjectState(group_id="g1")
    st.ensure_participant("bob")
    st.set_sub_goals(_SUB_GOALS)
    st.assign_sub_goal("S3", owner="bob", owner_id="bob_id")

    st.update_sub_goals(list(reversed(_SUB_GOALS)))

    assert [g.id for g in st.sub_goals] == ["S3", "S2", "S1"]
    assert st.find_sub_goal("S3").owner == "bob"


def test_matching_ignores_case_and_stray_spacing():
    st = ProjectState(group_id="g1")
    st.ensure_participant("bob")
    st.set_sub_goals(["Write the merge loop"])
    st.assign_sub_goal("S1", owner="bob", owner_id="bob_id")

    assert st.update_sub_goals(["  write   the merge loop "]) == []
    assert st.find_sub_goal("S1").owner == "bob"


def test_an_unchanged_save_records_nothing():
    """Every accepted change becomes a trace event, so a no-op save must not look like an edit."""
    st = ProjectState(group_id="g1")
    st.set_sub_goals(_SUB_GOALS)
    assert st.update_sub_goals(_SUB_GOALS) == []
    assert st.set_brief("") == []


def test_the_id_counter_survives_a_save_and_load(tmp_path):
    from learnloop.orchestration.project import ProjectStore
    store = ProjectStore(tmp_path / "projects")
    st = ProjectState(group_id="g1")
    st.set_sub_goals(_SUB_GOALS)
    st.update_sub_goals([_SUB_GOALS[0]])
    store.save(st)

    fresh = ProjectStore(tmp_path / "projects").load("g1")
    fresh.update_sub_goals([_SUB_GOALS[0], "A new job"])
    assert [g.id for g in fresh.sub_goals] == ["S1", "S4"]


def test_a_document_written_before_the_counter_existed_still_never_reuses(tmp_path):
    """Old projects have no sub_goal_seq."""
    st = ProjectState.from_dict({"version": 1, "group_id": "g1", "sub_goals": [
        {"id": "S1", "title": "one"}, {"id": "S4", "title": "four"}]})
    st.update_sub_goals(["one", "four", "five"])
    assert [g.id for g in st.sub_goals] == ["S1", "S4", "S5"]


def test_editing_the_details_reaches_every_agent_not_just_the_document(tmp_path):
    """The load-bearing half of "the studio should update itself": the brief the agents actually."""
    _mgr, grp = _group(tmp_path)
    out = grp.edit_project("bob_id", "bob", details="Now it must also handle empty input.")

    assert out == {"changed": True, "fields": ["details"]}
    assert "empty input" in grp.orch.task.statement, "the agents' brief"
    assert "empty input" in grp.project.brief, "the Planner's document"
    assert "empty input" in grp.snapshot()["details"], "what the browser shows"


def test_editing_the_details_does_not_restart_the_session(tmp_path):
    """set_task() clears the code, the history and the turn counter."""
    _mgr, grp = _group(tmp_path)
    grp.set_code("alice_id", "print('hello')", name="alice")
    grp.orch.state.turn_index = 4
    grp.orch.state.hint_level = 2

    grp.edit_project("alice_id", "alice", details="An extra requirement.")

    assert grp.orch.state.code == "print('hello')"
    assert grp.orch.state.turn_index == 4
    assert grp.orch.state.hint_level == 2


def test_the_deadline_is_re_derived_and_cannot_be_edited_through_the_details(tmp_path):
    """The deadline is code-owned."""
    mgr = GroupManager()
    stub = StubLLM()
    grp = mgr.create(title="P", details="Original.", owner_id="a_id", owner_name="alice",
                     deadline="2099-01-01", settings=_settings(tmp_path),
                     llm=stub, bid_llm=stub, sandbox=StubSandbox())
    grp.edit_project("a_id", "alice", details="Rewritten, with no date in it.")

    assert "2099-01-01" in grp.orch.task.statement
    assert grp.deadline == "2099-01-01"


def test_a_details_edit_appends_a_revised_task_loaded_rather_than_editing_the_log(tmp_path):
    _mgr, grp = _group(tmp_path)
    grp.edit_project("bob_id", "bob", details="Extra requirement.")

    loaded = _events(grp, et.TASK_LOADED)
    assert len(loaded) == 2, "the original load plus one revision"
    assert loaded[0].payload.get("revised") is not True
    assert loaded[1].payload["revised"] is True
    assert loaded[1].payload["learner"] == "bob"


def test_an_edit_is_attributable_to_whoever_made_it(tmp_path):
    """Any member may edit, so who edited has to be in the log."""
    _mgr, grp = _group(tmp_path)
    grp.edit_project("bob_id", "bob", sub_goals=["Write the merge loop"])

    upd = _events(grp, et.PROJECT_STATE_UPDATED)[-1].payload
    assert upd["source"] == "learner_edit"
    assert upd["learner"] == "bob" and upd["learner_id"] == "bob_id"
    assert upd["fields"] == ["sub-goals"]

    proposed = _events(grp, et.SUB_GOAL_PROPOSED)[-1].payload
    assert proposed["source"] == "learner"
    assert [g["title"] for g in proposed["sub_goals"]] == ["Write the merge loop"]


def test_a_no_op_edit_writes_nothing_to_the_trace(tmp_path):
    _mgr, grp = _group(tmp_path, sub_goals=_SUB_GOALS)
    before = len(grp.store.load(grp.id))
    out = grp.edit_project("bob_id", "bob", details="Merge overlapping intervals.",
                           sub_goals=_SUB_GOALS)
    assert out == {"changed": False, "fields": []}
    assert len(grp.store.load(grp.id)) == before


def test_editing_costs_no_llm_call(tmp_path):
    """Writing down a requirement you just thought of must not be rationed by cost, for the same."""
    stub = StubLLM()
    _mgr, grp = _group(tmp_path, stub=stub)
    before = stub.calls
    grp.edit_project("bob_id", "bob", details="A new constraint.",
                     sub_goals=["One", "Two"])
    assert stub.calls == before


def test_one_section_can_be_saved_without_touching_the_other(tmp_path):
    """The panel saves Details and Sub-goals separately, so an untouched section arrives as None."""
    _mgr, grp = _group(tmp_path, sub_goals=_SUB_GOALS)
    grp.edit_project("alice_id", "alice", details="Only the details changed.")

    assert [g.title for g in grp.project.sub_goals] == _SUB_GOALS
    assert grp.project.brief == "Only the details changed."


def test_the_edited_state_is_what_the_next_turn_plans_from(tmp_path):
    """The Planner reads the ProjectState block, so a job added mid-project has to be in it, with."""
    _mgr, grp = _group(tmp_path, sub_goals=_SUB_GOALS)
    grp.edit_project("bob_id", "bob", sub_goals=_SUB_GOALS + ["Write the README"])
    grp.take_sub_goal("bob_id", "bob", "S4")

    block = grp.project.context_block()
    assert "S4: Write the README | taken by bob" in block


def test_the_edited_brief_survives_a_restart(tmp_path):
    """Rehydration reads the LAST task_loaded, which is why the revision is appended rather than."""
    from learnloop.web.rehydrate import group_from_trace
    settings = _settings(tmp_path)
    mgr = GroupManager()
    stub = StubLLM()
    grp = mgr.create(title="P", details="Original.", owner_id="a_id", owner_name="alice",
                     settings=settings, llm=stub, bid_llm=stub, sandbox=StubSandbox())
    grp.edit_project("a_id", "alice", details="Rewritten after two weeks.")

    fresh = group_from_trace(grp.id, settings=settings)
    assert "Rewritten after two weeks." in fresh.orch.task.statement
    assert fresh.project.brief == "Rewritten after two weeks."
