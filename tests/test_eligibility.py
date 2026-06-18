"""Phase 4: event-driven eligibility. Pure, offline."""
from dataclasses import dataclass

from learnloop.orchestration.eligibility import eligibility
from learnloop.orchestration.signals import BehaviouralSignals
from learnloop.orchestration.state import TurnState


@dataclass
class _R:  # stub ExecutionResult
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
    assert e["critic"][0] is False  # Critic & Debugger are mutually exclusive by design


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
    # "give me the answer" on turn 0 with no engagement -> Solver stays closed.
    e = eligibility(_state(turn_index=0, explicit_request="solve"))
    assert e["solver"][0] is False
