"""Four gaps found by reading one real session's trace (grp_20260805_090946)."""
from dataclasses import dataclass

from learnloop.analysis.metrics import session_metrics
from learnloop.coevolution import detect_correction
from learnloop.orchestration.eligibility import eligibility
from learnloop.orchestration.signals import BehaviouralSignals

from learnloop.orchestration.state import TurnState
from learnloop.trace import event_types as et
from learnloop.trace.event import TraceEvent
from learnloop.web.export import transcript_markdown

_N = [0]


def ev(type_, payload=None, *, actor="system"):
    _N[0] += 1
    return TraceEvent(id=f"evt_{_N[0]:04d}", ts=f"2026-08-05T09:{_N[0] % 60:02d}:00+00:00",
                      session_id="grp_t", actor=actor, type=type_,
                      payload=payload or {}, caused_by=None, refs=[])


def d(e):
    return {"id": e.id, "ts": e.ts, "actor": e.actor, "type": e.type,
            "caused_by": e.caused_by, "refs": e.refs, "payload": e.payload}


def test_learner_typed_sub_goals_are_counted_as_defined():
    """THE BUG. The study protocol tells the facilitator to type the three sub-goals into the."""
    events = [ev(et.SUB_GOAL_PROPOSED, {"source": "learner", "sub_goals": [
        {"id": "S1", "title": "Write the sliding-window function"},
        {"id": "S2", "title": "Write the test cases and check the output"},
        {"id": "S3", "title": "Decide the empty-string policy"}]})]
    assert session_metrics(events)["session"]["sub_goals_defined"] == 3


def test_task_defined_sub_goals_still_count():
    events = [ev(et.SUB_GOAL_PROPOSED, {"source": "task", "sub_goals": [
        {"id": "S1", "title": "a"}, {"id": "S2", "title": "b"}]})]
    assert session_metrics(events)["session"]["sub_goals_defined"] == 2


def test_a_later_definition_replaces_an_earlier_one():
    """The Plan panel re-emits the whole list on every save, so two saves are one definition of."""
    events = [
        ev(et.SUB_GOAL_PROPOSED, {"source": "learner", "sub_goals": [
            {"id": "S1", "title": "a"}, {"id": "S2", "title": "b"}]}),
        ev(et.SUB_GOAL_PROPOSED, {"source": "learner", "sub_goals": [
            {"id": "S1", "title": "a"}, {"id": "S2", "title": "b"},
            {"id": "S3", "title": "c"}]}),
    ]
    assert session_metrics(events)["session"]["sub_goals_defined"] == 3


def test_planner_suggestions_are_still_counted_separately():
    events = [ev(et.SUB_GOAL_PROPOSED, {"source": "learner", "sub_goals": [{"id": "S1"}]}),
              ev(et.SUB_GOAL_PROPOSED, {"source": "planner", "sub_goal": "S1", "title": "a"}),
              ev(et.SUB_GOAL_PROPOSED, {"source": "planner", "sub_goal": "S2", "title": "b"})]
    s = session_metrics(events)["session"]
    assert s["sub_goals_defined"] == 1 and s["planner_sub_goal_suggestions"] == 2


def test_the_hedged_objection_from_the_real_session_is_detected():
    """Verbatim from the session."""
    assert detect_correction(
        "I do not think that is right. All three tests pass, so saying the "
        "window logic is wrong is not supported by anything we have run.") is True


def test_contractions_and_typographic_apostrophes_are_one_marker():
    for text in ("that's wrong", "thats wrong", "that is wrong", "that’s wrong",
                 "I don't think that is right", "I do not think that's right"):
        assert detect_correction(text) is True, text


def test_the_markers_that_already_worked_still_work():
    assert detect_correction("No, that's wrong, the loop DOES run") is True
    assert detect_correction("actually, it prints 0 not 1") is True
    assert detect_correction("you misread my message") is True
    assert detect_correction("that's wrong, I disagree with that") is True


def test_ordinary_messages_are_still_not_corrections():
    for text in ("how do I fix this?", "can you give me a hint",
                 "I can't get this to run", "what should we do next?",
                 "the tests pass now, are we done?"):
        assert detect_correction(text) is False, text


@dataclass
class _R:
    ok: bool = True
    returncode: int = 0
    timed_out: bool = False
    stderr: str = ""


def _state(**kw):
    base = dict(
        turn_index=14, code="x = 1", code_changed=False, last_result=None, hint_level=2,
        learner_message="", explicit_request="", planning_intent=False,
        signals=BehaviouralSignals(), motivator_on_cooldown=False,
    )
    base.update(kw)
    return TurnState(**base)


def test_a_struggling_learner_asking_what_to_do_next_reaches_the_planner():
    """THE BUG, from evt_0255."""
    e = eligibility(_state(
        learner_message="We've gone quiet, any suggestions for our next step?",
        signals=BehaviouralSignals(edit_churn=5)))
    assert e["motivator"][0] is True
    assert e["solver"][0] is False
    assert e["planner"][0] is True
    assert "hard" in e["planner"][1]


def test_the_withdrawal_reservation_still_leaves_the_motivator_alone():
    """The one case where morale outranks content."""
    e = eligibility(_state(
        learner_message="honestly I give up, I'm useless at this",
        disengaged_intent=True, signals=BehaviouralSignals(same_error_signature_streak=3)))
    assert e["motivator"][0] is True and "disengaged" in e["motivator"][1]
    assert e["planner"][0] is False
    assert [a for a, (ok, _t) in e.items() if ok] == ["motivator"]


def test_a_content_agent_still_blocks_the_fallback():
    """The rule is about a MOTIVATOR-only ballot, not about any small ballot: a failing run is the."""
    e = eligibility(_state(last_result=_R(ok=False, returncode=1, stderr="Error"),
                           signals=BehaviouralSignals(same_error_signature_streak=3)))
    assert e["debugger"][0] is True
    assert e["planner"][0] is False


def test_a_hint_request_is_still_reserved_for_the_solver():
    e = eligibility(_state(explicit_request="hint", hint_level=1,
                           last_result=_R(ok=True),
                           signals=BehaviouralSignals(same_error_signature_streak=3)))
    assert [a for a, (ok, _t) in e.items() if ok] == ["solver"]


def _exported():
    return transcript_markdown([
        d(ev(et.SESSION_STARTED, {"model": "sonnet", "engine": "studio"})),
        d(ev(et.MEMBER_JOINED, {"name": "Prakhar", "learner_id": "user_20"})),
        d(ev(et.SUB_GOAL_ASSIGNED, {"sub_goal": "S1", "title": "Write the function",
                                    "owner": "Prakhar", "owner_id": "user_20"})),
        d(ev(et.TUTOR_MESSAGE, {"agent": "planner", "text": "Here is the split."},
             actor="planner")),
        d(ev(et.CHALLENGE_PROMPTED, {"agent": "planner",
                                     "text": "That answer is reasoning rather than evidence, "
                                             "so it is fair game."})),
        d(ev(et.LEARNER_MESSAGE, {"text": "that's wrong", "learner": "Prakhar"},
             actor="learner")),
        d(ev(et.CORRECTION, {"learner": "Prakhar", "corrected_agent": "planner",
                             "route": "keyword"}, actor="learner")),
    ], session_id="grp_t", mode="group session")


def test_the_challenge_nudge_appears_in_the_transcript():
    """It rendered as a pill in the group chat and was dropped by the exporter, so a session where."""
    md = _exported()
    assert "invited a challenge" in md
    assert "fair game" in md


def test_the_sub_goal_assignment_appears_in_the_transcript():
    md = _exported()
    assert "took S1" in md and "Write the function" in md


def test_the_summary_reports_nudges_beside_corrections():
    md = _exported()
    assert "- Learner corrections: 1 (after 1 Coordinator nudge)" in md
    assert "- Sub-goals taken: 1" in md
