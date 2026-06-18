"""Phase 4: behavioural signals (no NLP) + the Solver gate. Pure, offline."""
from dataclasses import dataclass

from learnloop.orchestration.signals import BehaviouralSignals, derive_signals, error_signature
from learnloop.orchestration.state import TurnState


class _E:  # stub TraceEvent
    def __init__(self, t, p):
        self.type, self.payload = t, p


def _fail(stderr):
    return _E("tool_result", {"returncode": 1, "timed_out": False, "stderr": stderr})


def test_error_signature_extracts_exception_type():
    assert error_signature("Traceback...\nAssertionError: x != y") == "AssertionError"
    assert error_signature("", timed_out=True) == "Timeout"


def test_same_error_streak_means_stuck():
    sig = derive_signals([_fail("AssertionError: a")] * 3)
    assert sig.same_error_signature_streak == 3
    assert sig.sustained_struggle is True


def test_changing_errors_are_not_struggle():
    # Fast red/green iteration: error changes each run -> progress, not distress.
    sig = derive_signals([_fail("NameError: x"), _fail("TypeError: y"), _fail("ValueError: z")])
    assert sig.same_error_signature_streak == 1
    assert sig.sustained_struggle is False


def test_passing_run_resets_streak():
    events = [_fail("AssertionError: a"), _E("tool_result", {"returncode": 0, "timed_out": False, "stderr": ""}),
              _fail("AssertionError: a")]
    assert derive_signals(events).consecutive_failing_runs == 1


@dataclass
class _R:
    ok: bool = False
    returncode: int = 1
    timed_out: bool = False
    stderr: str = "x"


def test_solver_gate_opens_only_when_earned():
    base = dict(code="x", code_changed=False, last_result=_R(), learner_message="", planning_intent=False,
                motivator_on_cooldown=False)
    closed = TurnState(turn_index=0, hint_level=0, explicit_request="solve",
                       signals=BehaviouralSignals(), **base)
    assert closed.solver_gate_open is False  # turn 0, no effort
    earned = TurnState(turn_index=4, hint_level=3, explicit_request="hint",
                       signals=BehaviouralSignals(runs_this_session=3, turns_since_progress=2), **base)
    assert earned.solver_gate_open is True
