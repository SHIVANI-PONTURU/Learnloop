"""Phase 4: event-driven eligibility. Pure, offline."""
from dataclasses import dataclass

from learnloop.orchestration.eligibility import eligibility
from learnloop.orchestration.signals import BehaviouralSignals
from learnloop.orchestration.state import TurnState


@dataclass
class _R:
    ok: bool = True
    returncode: int = 0
    timed_out: bool = False
    stderr: str = ""


def _state(**kw):
    base = dict(
        turn_index=2, code="x = 1", code_changed=False, last_result=None, hint_level=0,
        learner_message="", explicit_request="", planning_intent=False,
        signals=BehaviouralSignals(), motivator_on_cooldown=False,
    )
    base.update(kw)
    return TurnState(**base)


def test_debugger_on_failing_run_is_hard():
    e = eligibility(_state(last_result=_R(ok=False, returncode=1, stderr="Error")))
    assert e["debugger"][0] is True and "hard" in e["debugger"][1]
    assert e["critic"][0] is False


def test_critic_only_on_changed_working_code():
    e = eligibility(_state(code_changed=True, last_result=_R(ok=True)))
    assert e["critic"][0] is True
    assert e["debugger"][0] is False


def test_planner_turn0_is_hard():
    e = eligibility(_state(turn_index=0))
    assert e["planner"][0] is True and "hard" in e["planner"][1]


def test_motivator_only_on_sustained_struggle_off_cooldown():
    no = eligibility(_state(signals=BehaviouralSignals(same_error_signature_streak=3), motivator_on_cooldown=True))
    yes = eligibility(_state(signals=BehaviouralSignals(same_error_signature_streak=3), motivator_on_cooldown=False))
    assert no["motivator"][0] is False
    assert yes["motivator"][0] is True


def test_solver_closed_for_zero_effort_demand():
    e = eligibility(_state(turn_index=0, explicit_request="solve"))
    assert e["solver"][0] is False


def test_concept_intent_wakes_planner_hard_with_concept_tag():
    e = eligibility(_state(concept_intent=True))
    assert e["planner"][0] is True
    assert "concept" in e["planner"][1] and "hard" in e["planner"][1]


def test_direct_ask_fallback_wakes_planner_hard():
    e = eligibility(_state(learner_message="i want to learn python functions can you explain that concepts"))
    assert e["planner"][0] is True
    assert "direct_ask" in e["planner"][1] and "hard" in e["planner"][1]


def test_direct_ask_fallback_defers_to_live_content_agents():
    e = eligibility(_state(learner_message="can you explain this?",
                           last_result=_R(ok=False, returncode=1, stderr="Error")))
    assert e["debugger"][0] is True
    assert "direct_ask" not in e["planner"][1]


def test_small_talk_wakes_planner_as_fallback():
    e = eligibility(_state(learner_message="ok thanks"))
    assert e["planner"][0] is True
    assert "fallback" in e["planner"][1] and "hard" in e["planner"][1]
    assert not any(ok for a, (ok, _t) in e.items() if a != "planner")


def test_fallback_respects_a_dismissed_planner():
    e = eligibility(_state(learner_message="ok thanks", dismissed=("planner",)))
    assert not any(ok for ok, _t in e.values())


def test_dismissing_the_debugger_still_leaves_a_voice():
    e = eligibility(_state(learner_message="why does it fail?",
                           last_result=_R(ok=False, returncode=1, stderr="Error"),
                           dismissed=("debugger",)))
    assert e["debugger"][0] is False
    assert e["planner"][0] is True and "hard" in e["planner"][1]


def test_motivator_suppressed_when_learner_asks_for_help():
    e = eligibility(_state(signals=BehaviouralSignals(same_error_signature_streak=3),
                           explicit_request="hint"))
    assert e["motivator"][0] is False


def test_solver_opens_on_any_hint_request_after_turn0():
    e = eligibility(_state(explicit_request="hint", hint_level=0))
    assert e["solver"][0] is True


def test_hint_request_reserves_the_turn_for_the_solver():
    e = eligibility(_state(explicit_request="hint",
                           last_result=_R(ok=False, returncode=1, stderr="Error")))
    assert e["solver"][0] is True
    assert "hint_request" in e["solver"][1] and "hard" in e["solver"][1]
    assert not any(ok for a, (ok, _t) in e.items() if a != "solver")


def test_hint_reservation_respects_a_dismissed_solver():
    e = eligibility(_state(explicit_request="hint", dismissed=("solver",),
                           last_result=_R(ok=False, returncode=1, stderr="Error")))
    assert e["solver"][0] is False
    assert e["debugger"][0] is True


def test_passing_run_critic_is_hard():
    e = eligibility(_state(code_changed=True, last_result=_R(ok=True)))
    assert e["critic"][0] is True and "hard" in e["critic"][1]


def test_solver_opens_on_solve_request_with_a_failing_run():
    e = eligibility(_state(explicit_request="solve",
                           signals=BehaviouralSignals(consecutive_failing_runs=1)))
    assert e["solver"][0] is True


def test_solver_last_resort_at_same_error_streak_3():
    e = eligibility(_state(signals=BehaviouralSignals(same_error_signature_streak=3)))
    assert e["solver"][0] is True


def test_solver_still_closed_for_zero_effort_demand_mid_session():
    e = eligibility(_state(turn_index=1, explicit_request="solve"))
    assert e["solver"][0] is False


def test_confusion_reserves_the_turn_for_the_planner():
    e = eligibility(_state(confusion_intent=True,
                           last_result=_R(ok=False, returncode=1, stderr="EOFError")))
    assert e["planner"][0] is True
    assert {"confusion", "concept", "hard"} <= set(e["planner"][1])
    assert all(not e[a][0] for a in e if a != "planner")


def test_explicit_hint_request_beats_confusion():
    e = eligibility(_state(confusion_intent=True, explicit_request="hint", hint_level=1,
                           last_result=_R(ok=False, returncode=1, stderr="Error")))
    assert e["solver"][0] is True and "hint_request" in e["solver"][1]
    assert e["planner"][0] is False


def test_solver_direct_answer_tag_after_ladder_exhausted():
    hinted = _state(explicit_request="hint", hint_level=4,
                    last_result=_R(ok=False, returncode=1, stderr="Error"))
    e = eligibility(hinted)
    assert e["solver"][0] is True and "direct_answer" in e["solver"][1]
    early = _state(explicit_request="hint", hint_level=2,
                   last_result=_R(ok=False, returncode=1, stderr="Error"))
    e2 = eligibility(early)
    assert e2["solver"][0] is True and "direct_answer" not in e2["solver"][1]


def test_solver_direct_answer_is_ablation_toggleable():
    off = _state(explicit_request="hint", hint_level=4, solver_direct_enabled=False,
                 last_result=_R(ok=False, returncode=1, stderr="Error"))
    e = eligibility(off)
    assert e["solver"][0] is True and "direct_answer" not in e["solver"][1]


def _st(**kw):
    """A TurnState with sane defaults for the routing tests below."""
    from learnloop.orchestration.state import BehaviouralSignals, TurnState
    base = dict(
        turn_index=3, code="print(1)", code_changed=False, last_result=None,
        hint_level=0, learner_message="", explicit_request="", planning_intent=False,
        signals=BehaviouralSignals(), motivator_on_cooldown=True,
    )
    base.update(kw)
    return TurnState(**base)


def test_verify_request_routes_back_to_the_agent_that_asked():
    """An agent asked a question, the group answered, and asked "are we right?"."""
    st = _st(learner_message="so are we right?", verify_intent=True, last_speaker="planner")
    elig = eligibility(st)
    assert elig["planner"][0] is True
    assert "verify" in elig["planner"][1] and "hard" in elig["planner"][1]
    assert [a for a, (ok, _t) in elig.items() if ok] == ["planner"]


def test_verify_request_goes_to_whoever_actually_asked():
    st = _st(learner_message="is that correct?", verify_intent=True, last_speaker="critic")
    elig = eligibility(st)
    assert elig["critic"][0] is True and "verify" in elig["critic"][1]
    assert elig["planner"][0] is False


def test_verify_with_no_previous_speaker_does_not_reserve():
    """Turn 0 has nobody to route back to, so the normal lanes apply."""
    st = _st(turn_index=0, learner_message="am i right?", verify_intent=True, last_speaker="")
    elig = eligibility(st)
    assert "verify" not in elig["planner"][1]


def test_explicit_hint_beats_a_verify_phrasing():
    """"give me a hint, is that right?" wants the hint, not a verdict."""
    st = _st(learner_message="give me a hint, is that right?", verify_intent=True,
             explicit_request="hint", last_speaker="planner", hint_level=1)
    elig = eligibility(st)
    assert elig["solver"][0] is True and "hint_request" in elig["solver"][1]


def test_withdrawal_reserves_the_turn_for_the_motivator():
    st = _st(turn_index=4, learner_message="i don't want to do anything",
             disengaged_intent=True, project_phase="eliciting")
    elig = eligibility(st)
    assert elig["motivator"][0] is True
    assert "disengaged" in elig["motivator"][1] and "hard" in elig["motivator"][1]
    assert [a for a, (ok, _t) in elig.items() if ok] == ["motivator"]


def test_withdrawal_beats_a_failing_run():
    """The one deliberate exception to content-beats-morale."""
    st = _st(learner_message="honestly i give up", disengaged_intent=True,
             last_result=_R(ok=False, returncode=1, stderr="IndexError"))
    elig = eligibility(st)
    assert elig["motivator"][0] is True
    assert elig["debugger"][0] is False


def test_withdrawal_does_not_override_an_explicit_ask_for_help():
    """"I give up, just give me a hint" is somebody asking, not somebody leaving."""
    st = _st(learner_message="i give up, give me a hint", disengaged_intent=True,
             explicit_request="hint", hint_level=1)
    elig = eligibility(st)
    assert elig["solver"][0] is True and "hint_request" in elig["solver"][1]
    assert elig["motivator"][0] is False


def test_withdrawal_beats_confusion_when_both_are_present():
    """Ordering, pinned: "I'm lost and I don't want to do this" is morale, not a request for the."""
    st = _st(learner_message="i'm lost and i don't wanna do this",
             confusion_intent=True, disengaged_intent=True)
    elig = eligibility(st)
    assert elig["motivator"][0] is True
    assert elig["planner"][0] is False


def test_a_dismissed_motivator_is_not_resurrected_by_withdrawal():
    """A learner who muted the Motivator does not get it back by being fed up."""
    st = _st(learner_message="i give up", disengaged_intent=True,
             dismissed=("motivator",))
    elig = eligibility(st)
    assert elig["motivator"][0] is False
    assert elig["planner"][0] is True
