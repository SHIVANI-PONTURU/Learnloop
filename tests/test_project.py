"""ProjectState: the code-owned half of the Planner's project facilitation."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from learnloop.orchestration.eligibility import eligibility
from learnloop.orchestration.project import (PHASES, ProjectState, ProjectStore,
                                             days_until)
from learnloop.orchestration.signals import BehaviouralSignals
from learnloop.orchestration.state import TurnState


def make_state(**kw) -> ProjectState:
    st = ProjectState(group_id="grp_test", title="Weather dashboard", **kw)
    st.ensure_participant("Sam", learner_id="user_1", stated_focus="the data fetching")
    st.ensure_participant("Ada", learner_id="user_2")
    return st


def turn_state(**kw) -> TurnState:
    base = dict(turn_index=3, code="", code_changed=False, last_result=None,
                hint_level=0, learner_message="ok", explicit_request="",
                planning_intent=False, signals=BehaviouralSignals(),
                motivator_on_cooldown=True)
    base.update(kw)
    return TurnState(**base)


def test_assignment_refused_before_any_discussion():
    """A one-line brief must not produce a work breakdown. This is THE guard."""
    st = make_state()
    ups = st.apply({"phase": "assigned",
                    "assignments": [{"owner": "Sam", "task": "build everything"}]},
                   min_turns=3)
    assert st.phase == "eliciting"
    assert not st.has_assignments()
    assert any(u["path"] == "phase_gate" for u in ups)
    assert "0 of 3" in next(u["reason"] for u in ups if u["path"] == "phase_gate")


def test_assignment_refused_while_questions_are_open():
    st = make_state()
    st.discussion_turns = 9
    st.apply({"agreed_scope": ["a CLI that prints tomorrow's forecast"],
              "open_questions": ["which weather API?"]}, min_turns=3)
    st.apply({"phase": "assigned"}, min_turns=3)
    assert st.phase != "assigned"


def test_assignment_refused_with_nothing_agreed():
    st = make_state()
    st.discussion_turns = 9
    st.apply({"phase": "assigned"}, min_turns=3)
    assert st.phase != "assigned"


def test_assignment_allowed_once_earned():
    st = make_state()
    st.discussion_turns = 4
    st.apply({"agreed_scope": ["a CLI forecast tool"], "open_questions": []}, min_turns=3)
    st.apply({"phase": "assigned",
              "assignments": [{"owner": "Sam", "task": "fetch the API data",
                               "why": "they asked for it", "due": "2026-09-01"}]},
             min_turns=3)
    assert st.phase == "assigned"
    assert st.participants["sam"].assignments[0]["task"] == "fetch the API data"


def test_assignments_ignored_outside_the_assigned_phase():
    """Even a well-formed assignment list does nothing while still converging."""
    st = make_state()
    st.apply({"phase": "converging",
              "assignments": [{"owner": "Sam", "task": "do it all"}]}, min_turns=3)
    assert not st.has_assignments()


def test_unknown_owner_is_dropped_never_created():
    st = make_state()
    st.discussion_turns = 5
    st.apply({"agreed_scope": ["ship it"], "open_questions": []}, min_turns=3)
    st.apply({"phase": "assigned",
              "assignments": [{"owner": "Ghost", "task": "invented work"},
                              {"owner": "Ada", "task": "real work"}]}, min_turns=3)
    assert "ghost" not in st.participants
    assert st.participants["ada"].assignments[0]["task"] == "real work"


def test_unknown_participant_focus_is_dropped():
    st = make_state()
    st.apply({"participants": [{"name": "Nobody", "inferred_focus": "x"}]}, min_turns=3)
    assert "nobody" not in st.participants


def test_phase_never_regresses_except_via_revising():
    st = make_state()
    st.discussion_turns = 5
    st.apply({"agreed_scope": ["ship it"], "open_questions": []}, min_turns=3)
    st.apply({"phase": "assigned"}, min_turns=3)
    assert st.phase == "assigned"
    st.apply({"phase": "eliciting"}, min_turns=3)
    assert st.phase == "assigned"
    st.apply({"phase": "revising"}, min_turns=3)
    assert st.phase == "revising"
    assert st.revision == 1


def test_garbage_update_never_raises():
    st = make_state()
    for junk in (None, [], "phase: assigned", {"phase": 17}, {"assignments": "nope"},
                 {"participants": [None, 3, {"name": None}]}, {"milestones": ["x"]}):
        assert st.apply(junk, min_turns=3) is not None
    assert st.phase in PHASES


def test_names_match_case_and_space_insensitively():
    """Members arrive from a form, a join event and the model; one person, one row."""
    st = make_state()
    before = len(st.participants)
    st.ensure_participant("  sam ")
    assert len(st.participants) == before


def test_days_until_handles_missing_and_malformed():
    assert days_until("") is None
    assert days_until("not-a-date") is None
    assert days_until(None) is None


def test_days_until_counts_forwards_and_backwards():
    today = date(2026, 8, 2)
    assert days_until("2026-08-12", today=today) == 10
    assert days_until("2026-07-30", today=today) == -3


def test_overdue_deadline_is_stated_in_the_context_block():
    past = (date.today() - timedelta(days=4)).isoformat()
    st = make_state(deadline=past)
    assert "OVERDUE" in st.context_block()


def test_context_block_names_who_has_not_said_what_they_want():
    st = make_state()
    block = st.context_block()
    assert "Ada" in block
    assert "DO NOT assign tasks yet" in block


def test_context_block_switches_instruction_with_the_phase():
    st = make_state()
    st.discussion_turns = 5
    st.apply({"agreed_scope": ["ship it"], "open_questions": [], "phase": "agreed"},
             min_turns=3)
    block = st.context_block()
    assert "work breakdown NOW" in block
    assert "DO NOT assign tasks yet" not in block


def test_missing_members_are_flagged_to_the_planner():
    st = make_state(expected_people=4)
    assert "4 people were expected" in st.context_block()


@pytest.mark.parametrize("phase,tag", [
    ("eliciting", "project_scoping"),
    ("converging", "project_scoping"),
    ("agreed", "project_assign"),
    ("revising", "project_revise"),
])
def test_live_project_wakes_the_planner(phase, tag):
    ok, tags = eligibility(turn_state(project_phase=phase))["planner"]
    assert ok and tag in tags


def test_settled_project_does_not_wake_the_planner_on_every_message():
    """Once work is assigned the Planner stops volunteering, or it becomes noise."""
    ok, tags = eligibility(turn_state(project_phase="assigned"))["planner"]
    assert "project_scoping" not in tags and "project_assign" not in tags


def test_project_tags_are_not_filtered_out_as_trivial_in_group_mode():
    """group.py drops fallback/direct_ask/turn0 offers; these must survive."""
    from learnloop.web.group import _TRIVIAL_TAGS
    assert not (_TRIVIAL_TAGS & {"project_scoping", "project_assign", "project_revise"})


def test_failing_run_still_beats_project_scoping():
    """Project admin must not outrank a broken build: the Debugger stays live."""
    class _R:
        ok = False
    elig = eligibility(turn_state(project_phase="eliciting", last_result=_R()))
    assert elig["debugger"][0]


def test_store_round_trips_through_disk(tmp_path):
    store = ProjectStore(tmp_path)
    st = store.load("grp_x")
    st.title = "Thing"
    st.deadline = "2026-12-01"
    st.ensure_participant("Sam", learner_id="user_1", stated_focus="backend")
    st.discussion_turns = 4
    st.apply({"agreed_scope": ["ship"], "open_questions": [], "phase": "assigned",
              "assignments": [{"owner": "Sam", "task": "the parser"}]}, min_turns=3)
    store.save(st)

    fresh = ProjectStore(tmp_path).load("grp_x")
    assert fresh.title == "Thing"
    assert fresh.deadline == "2026-12-01"
    assert fresh.phase == "assigned"
    assert fresh.participants["sam"].assignments[0]["task"] == "the parser"


def test_missing_document_reads_as_a_blank_project(tmp_path):
    st = ProjectStore(tmp_path).load("never_seen")
    assert st.phase == "eliciting" and not st.participants


def test_joining_under_a_different_account_name_merges_the_roster_row():
    st = ProjectState(group_id="grp_x")
    st.ensure_participant("Shivani", email="shivani@example.com",
                          stated_focus="the merge loop")
    ups = st.ensure_participant("Shivani Ponturu", learner_id="user_7",
                                email="shivani@example.com")

    assert len(st.participants) == 1, "one human must not produce two roster rows"
    p = next(iter(st.participants.values()))
    assert p.name == "Shivani Ponturu"
    assert p.learner_id == "user_7"
    assert p.stated_focus == "the merge loop"
    assert any(u["path"].endswith(".name") for u in ups), "the rename must be logged"


def test_a_rename_carries_sub_goal_ownership_with_it():
    """Ownership is stored as a NAME (the Planner proposes owners before anybody has signed in)."""
    st = ProjectState(group_id="grp_x")
    st.set_sub_goals(["Sort the input", "Write the merge loop"])
    st.ensure_participant("Shivani", email="shivani@example.com")
    st.assign_sub_goal("S2", owner="Shivani", by="learner")

    st.ensure_participant("Shivani Ponturu", learner_id="user_7",
                          email="shivani@example.com")
    assert st.find_sub_goal("S2").owner == "Shivani Ponturu"


def test_the_learner_id_is_the_strongest_key():
    """Somebody who renames their account is still the same person."""
    st = ProjectState(group_id="grp_x")
    st.ensure_participant("Sam", learner_id="user_1")
    st.ensure_participant("Samantha Doe", learner_id="user_1")
    assert len(st.participants) == 1
    assert next(iter(st.participants.values())).name == "Samantha Doe"


def test_two_different_people_still_get_two_rows():
    """The merge must not go the other way: distinct addresses are distinct humans even when the."""
    st = ProjectState(group_id="grp_x")
    st.ensure_participant("Shivani", email="shivani@example.com")
    st.ensure_participant("Shivani K", learner_id="user_9",
                          email="shivani.k@example.com")
    assert len(st.participants) == 2


def test_a_model_proposed_name_can_never_rename_a_member():
    """Only a real join carries a learner_id, and only a real join may rewrite somebody's name."""
    st = ProjectState(group_id="grp_x")
    st.ensure_participant("Shivani", email="shivani@example.com")
    st.ensure_participant("shivani (the one doing the loop)",
                          email="shivani@example.com")
    assert next(iter(st.participants.values())).name == "Shivani"
