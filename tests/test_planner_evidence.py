"""The Planner asks before it allocates, and says why when it does."""
from learnloop.agents.personas import ROLE
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.project import ProjectState
from learnloop.web.group import GroupManager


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


def _settings(tmp_path, **kw):
    return Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                    models_dir=tmp_path / "models", data_dir=tmp_path,
                    projects_dir=tmp_path / "projects", planner_approval_gate=False, **kw)


def _cold_project(*names) -> ProjectState:
    st = ProjectState(group_id="g1", title="A group project")
    for n in names:
        st.ensure_participant(n)
    return st


def test_a_brand_new_roster_reads_as_unknown():
    st = _cold_project("alice", "bob")
    assert st.unknown_people() == ["alice", "bob"]


def test_anything_recorded_makes_a_person_known():
    st = _cold_project("alice", "bob", "carol")
    st.ensure_participant("alice", stated_skills="a bit of SQL")
    st.ensure_participant("bob", stated_focus="the parser")
    st.apply({"participants": [{"name": "carol", "inferred_focus": "writes the tests"}]})
    assert st.unknown_people() == []


def test_the_skills_question_is_the_first_instruction_on_a_cold_roster():
    st = _cold_project("alice", "bob")
    block = st.context_block()
    assert "YOU KNOW NOTHING ABOUT THESE PEOPLE YET: alice, bob" in block
    assert "takes priority over your other two" in block
    assert "'I have not done any of this' is a fine answer" in block


def test_the_roster_says_out_loud_that_skills_are_unknown():
    """A blank field is easy for a model to read past. A sentence is not."""
    st = _cold_project("alice")
    assert "SKILLS UNKNOWN" in st.context_block()

    st.ensure_participant("alice", stated_skills="pandas, a little Flask")
    block = st.context_block()
    assert "can do: pandas, a little Flask" in block
    assert "SKILLS UNKNOWN" not in block


def test_a_warm_roster_falls_back_to_the_ordinary_narrower_prompt():
    """The cold-start block must not fire once the Planner knows the team, or every turn opens by."""
    st = _cold_project("alice", "bob")
    st.ensure_participant("alice", stated_skills="SQL", stated_focus="the queries")
    st.ensure_participant("bob", stated_skills="React", stated_focus="the UI")
    block = st.context_block()
    assert "YOU KNOW NOTHING ABOUT THESE PEOPLE" not in block
    assert "You still do not know what these people can DO" not in block


def test_a_partially_known_team_is_asked_only_about_the_people_who_have_not_said():
    st = _cold_project("alice", "bob")
    st.ensure_participant("alice", stated_skills="SQL")
    st.ensure_participant("bob", stated_focus="the UI")
    block = st.context_block()
    assert "YOU KNOW NOTHING ABOUT THESE PEOPLE" not in block
    assert "You still do not know what these people can DO: bob" in block


def test_skills_are_recorded_from_what_the_person_said():
    st = _cold_project("alice")
    ups = st.apply({"participants": [{"name": "alice", "skills": "two years of Java"}]})
    assert st.participants["alice"].stated_skills == "two years of Java"
    assert any(u["path"].endswith("stated_skills") for u in ups)


def test_skills_and_wishes_and_observations_stay_three_separate_fields():
    """An assignment justified by "you said you know SQL" is checkable."""
    st = _cold_project("alice")
    st.ensure_participant("alice", stated_skills="SQL", stated_focus="the front end")
    st.apply({"participants": [{"name": "alice", "inferred_focus": "keeps fixing the CSS"}]})
    p = st.participants["alice"]
    assert (p.stated_skills, p.stated_focus, p.inferred_focus) == (
        "SQL", "the front end", "keeps fixing the CSS")


def test_the_planner_cannot_invent_skills_for_somebody_not_in_the_room():
    st = _cold_project("alice")
    st.apply({"participants": [{"name": "carol", "skills": "everything"}]})
    assert "carol" not in st.participants


def test_skills_survive_a_save_and_load(tmp_path):
    from learnloop.orchestration.project import ProjectStore
    store = ProjectStore(tmp_path / "projects")
    st = _cold_project("alice")
    st.ensure_participant("alice", stated_skills="a bit of C")
    store.save(st)
    assert ProjectStore(tmp_path / "projects").load("g1") \
        .participants["alice"].stated_skills == "a bit of C"


def _agreed(st: ProjectState) -> str:
    st.discussion_turns = 5
    st.agreed_scope = ["build the parser"]
    st.apply({"phase": "agreed"}, min_turns=3)
    return st.context_block()


def test_the_allocation_shape_is_spelled_out_when_work_is_handed_over():
    st = _cold_project("alice", "bob")
    st.ensure_participant("alice", stated_skills="SQL")
    st.ensure_participant("bob", stated_skills="React")
    block = _agreed(st)
    assert "HOW TO HAND SOMEBODY A TASK" in block
    assert "I am thinking of giving you" in block
    assert "Every allocation is a proposal" in block


def test_missing_evidence_has_to_be_admitted_rather_than_invented():
    st = _cold_project("alice", "bob")
    block = _agreed(st)
    assert "If you have no evidence for somebody, SAY SO" in block
    assert "You still have NO evidence about: alice, bob" in block
    assert "provisional until they answer" in block


def test_a_sub_goal_suggestion_carries_the_same_rule_as_a_full_assignment():
    """A suggestion IS an allocation to the person reading it, and it is the more common path, so."""
    st = _cold_project("alice")
    st.set_sub_goals(["Write the merge loop"])
    block = st.context_block()
    assert "HOW TO HAND SOMEBODY A TASK" in block
    assert "naming the evidence you used" in block


def test_the_bookkeeping_asks_for_the_reason_not_a_restatement_of_the_task():
    assert '"skills"' in ProjectState.UPDATE_INSTRUCTION
    assert "not a restatement of the task" in ProjectState.UPDATE_INSTRUCTION


def test_the_persona_carries_the_rule_even_with_no_project_document():
    """A group created before the project layer existed has no [PROJECT STATE] block at all, and."""
    assert "NEVER hand somebody a task without saying why they got it" in ROLE["planner"]
    assert "FIRST job is to ask what each of them can do" in ROLE["planner"]


def _group(tmp_path, settings=None):
    mgr = GroupManager()
    stub = StubLLM()
    grp = mgr.create(title="P", details="d.", owner_id="alice_id", owner_name="alice",
                     settings=settings or _settings(tmp_path),
                     llm=stub, bid_llm=stub, sandbox=StubSandbox())
    mgr.join(grp.join_code, "bob_id", "bob")
    return grp


def test_a_cold_member_is_reported_as_cold_not_omitted(tmp_path):
    """"No evidence about this person" is the finding the Planner acts on."""
    block = _group(tmp_path).team_context_block()
    assert "alice: NOTHING OBSERVED YET" in block
    assert "bob: NOTHING OBSERVED YET" in block
    assert "Ask, do not assume." in block


def test_observed_skills_are_reported_per_member_in_words_not_numbers(tmp_path):
    from learnloop.coevolution import shared_coevolution
    settings = _settings(tmp_path)
    grp = _group(tmp_path, settings)
    coevo = shared_coevolution("bob_id", settings.models_dir, enabled=True)
    coevo.models["ai_model_of_learner"]["skills"]["loops"] = {
        "level": 0.8, "confidence": 0.7, "observations": 6}
    coevo.models["ai_model_of_learner"]["skills"]["strings"] = {
        "level": 0.2, "confidence": 0.5, "observations": 3}

    block = grp.team_context_block()
    assert "bob: observed over 9 run(s)" in block
    assert "looks comfortable with loops" in block
    assert "still building confidence in strings" in block
    assert "0.8" not in block, "numbers are for the analysis, not for the chat"


def test_the_team_block_is_empty_when_mutual_modelling_is_off(tmp_path):
    """The pre-registered ablation stays clean: nothing derived from the learner model may reach a."""
    grp = _group(tmp_path, _settings(tmp_path, mutual_modelling=False))
    assert grp.team_context_block() == ""


def test_only_the_planner_sees_the_other_members_models(tmp_path):
    """A teammate's belief state is not the Critic's to put into a reply aimed at whoever happened."""
    from learnloop.orchestration.context import curate
    from learnloop.orchestration.signals import BehaviouralSignals
    from learnloop.orchestration.state import TurnState

    state = TurnState(turn_index=1, code="", code_changed=False, last_result=None,
                      hint_level=0, learner_message="hi", explicit_request="",
                      planning_intent=False, signals=BehaviouralSignals(),
                      motivator_on_cooldown=False)
    planner = curate("planner", state, task_title="t", task_statement="s",
                     team_block="[WHAT THE STUDIO HAS OBSERVED ABOUT EACH MEMBER]\n- bob: x")
    critic = curate("critic", state, task_title="t", task_statement="s",
                    team_block="[WHAT THE STUDIO HAS OBSERVED ABOUT EACH MEMBER]\n- bob: x")

    assert "team_model" in planner.context_keys and "- bob: x" in planner.text
    assert "team_model" not in critic.context_keys and "bob" not in critic.text
