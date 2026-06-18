"""Phase 4: the Motivator's context is content-blind BY CONSTRUCTION."""
from learnloop.orchestration.context import curate
from learnloop.orchestration.signals import BehaviouralSignals
from learnloop.orchestration.state import TurnState


def _state():
    return TurnState(
        turn_index=3,
        code="def factorial(n):\n    return n  # buggy",
        code_changed=True,
        last_result=None,
        hint_level=2,
        learner_message="my factorial function returns the wrong value",
        explicit_request="",
        planning_intent=False,
        signals=BehaviouralSignals(consecutive_failing_runs=2, same_error_signature_streak=2, edit_churn=3),
        motivator_on_cooldown=False,
    )


def test_motivator_context_contains_no_code_tokens():
    ctx = curate("motivator", _state(), task_title="Factorial",
                 task_statement="Write factorial(n) ... def factorial ... return n!", evidence_ids=())
    text = ctx.text.lower()
    for forbidden in ("def ", "factorial", "return", "```", "wrong value"):
        assert forbidden not in text, f"Motivator context leaked: {forbidden!r}"
    assert ctx.context_keys == ("signals",)
    assert ctx.grounded_in == ()


def test_content_agent_context_is_grounded():
    ctx = curate("debugger", _state(), task_title="Factorial", task_statement="...", evidence_ids=("evt_9",))
    assert "factorial" in ctx.text.lower()       # it DOES see the code
    assert ctx.grounded_in == ("evt_9",)
