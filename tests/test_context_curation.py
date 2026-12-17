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
    assert "factorial" in ctx.text.lower()
    assert ctx.grounded_in == ("evt_9",)


def test_planner_sees_the_learner_message_and_its_own_replies_but_no_run_output():
    st = _state()
    st.learner_message = "i want to learn python functions"
    st.recent_agent_messages = [{"agent": "planner", "content": "What would you like to work on today?"}]
    ctx = curate("planner", st, task_title="(free-form session)", task_statement="")
    assert "i want to learn python functions" in ctx.text
    assert "What would you like to work on today?" in ctx.text
    assert "conversation" in ctx.context_keys
    assert "run_output" not in ctx.context_keys


def test_withdrawal_reaches_the_motivator_as_a_boolean_not_as_text():
    """The Motivator is the agent that answers "I don't want to do anything" (author report."""
    st = _state()
    st.learner_message = "i don't want to do anything with this factorial thing"
    st.disengaged_intent = True
    ctx = curate("motivator", st, task_title="Factorial",
                 task_statement="Write factorial(n)", evidence_ids=())
    text = ctx.text.lower()
    assert "disengaged" in ctx.context_keys
    assert "do not want to carry on" in text
    for forbidden in ("def ", "factorial", "return", "```"):
        assert forbidden not in text, f"Motivator context leaked: {forbidden!r}"


def test_a_normal_turn_carries_no_withdrawal_line():
    ctx = curate("motivator", _state(), task_title="Factorial",
                 task_statement="...", evidence_ids=())
    assert "disengaged" not in ctx.context_keys
