"""The mechanical Solver guards (don't trust the prompt). Pure, offline."""
from learnloop.agents.solver_filter import echoes_learner_code, is_overcomplete

_LEARNER_CODE = (
    "def factorial(n):\n"
    "    result = 0\n"
    "    for i in range(1, n + 1):\n"
    "        result *= i\n"
    "    return result\n"
)


def test_large_program_dump_is_rejected():
    body = "\n".join(f"    x{i} = {i}" for i in range(12))
    draft = "Here you go:\n```python\ndef solve(n):\n" + body + "\n    return x0\n```"
    assert is_overcomplete(draft) is True


def test_small_example_with_def_and_return_is_allowed():
    draft = (
        "Here's how I solved a similar problem, summing a list:\n"
        "```python\ndef total(nums):\n    acc = 0\n    for x in nums:\n        acc += x\n    return acc\n```\n"
        "What plays the role of `acc` in your task, and what should it start at?"
    )
    assert is_overcomplete(draft) is False


def test_prose_only_is_allowed():
    assert is_overcomplete("What value should `result` start at, given factorial(0) == 1?") is False


def test_crlf_and_fence_labels_do_not_bypass():
    body = "\n".join(f"    y{i} = {i}" for i in range(12))
    full = "def solve(n):\n" + body + "\n    return y0\n"
    assert is_overcomplete("```py\r\n" + full.replace("\n", "\r\n") + "```") is True
    assert is_overcomplete("Sure:\n" + full) is True


def test_long_prose_mentioning_def_and_return_is_allowed():
    prose = ("Think about what your function should do. You used `def` to define it, "
             "and the `return` statement sends a value back. But what value should it "
             "send when n is 0? Walk through the loop in your head for n equal to zero. "
             "What does it produce, and is that what factorial(0) should be?")
    assert is_overcomplete(prose) is False


def test_corrected_version_of_learner_function_is_rejected():
    draft = (
        "Try this fix:\n```python\ndef factorial(n):\n    result = 1\n"
        "    for i in range(1, n + 1):\n        result *= i\n    return result\n```"
    )
    assert echoes_learner_code(draft, _LEARNER_CODE) is True


def test_single_corrected_line_with_same_def_is_rejected():
    draft = "```python\ndef factorial(n):\n    result = 1  # start here\n```"
    assert echoes_learner_code(draft, _LEARNER_CODE) is True


def test_verbatim_echo_of_learner_lines_is_rejected():
    draft = ("Look at these lines of yours:\n"
             "```python\n    for i in range(1, n + 1):\n        result *= i\n    return result\n```")
    assert echoes_learner_code(draft, _LEARNER_CODE) is True


def test_analogous_example_is_allowed():
    draft = (
        "Here's a similar problem, computing a running product of a list:\n"
        "```python\ndef product(nums):\n    acc = 1\n    for x in nums:\n        acc *= x\n    return acc\n```\n"
        "Notice what `acc` starts at. Can you apply the same idea?"
    )
    assert echoes_learner_code(draft, _LEARNER_CODE) is False


def test_prose_and_empty_inputs_are_safe():
    assert echoes_learner_code("", _LEARNER_CODE) is False
    assert echoes_learner_code("just words about factorial", _LEARNER_CODE) is False
    assert echoes_learner_code("```python\nx = 1\n```", "") is False


def test_direct_answer_tag_lifts_the_mechanical_guards():
    from learnloop.agents.bidder import _bid_from_slot
    full = ("```python\n" "def add(a, b):\n" "    return a + b\n\n"
            "def main():\n" "    print(add(2, 2))\n\n" "main()\n" "```\n"
            "Here is the working version, line by line...")
    learner_code = "def add(a, b):\n    return a - b\n"
    slot = {"wants_to_speak": True, "salience": 0.9, "confidence": 0.9, "draft": full}
    guarded = _bid_from_slot("solver", 5, slot, tags=("solver_gate",),
                             grounded_in=("ev1",), learner_code=learner_code)
    assert guarded.wants_to_speak is False
    direct = _bid_from_slot("solver", 5, slot, tags=("solver_gate", "direct_answer"),
                            grounded_in=("ev1",), learner_code=learner_code)
    assert direct.wants_to_speak is True


def _classify(message: str):
    """Run the orchestrator's intent classification on one message."""
    from learnloop.config import get_settings
    from learnloop.orchestration.orchestrator import Orchestrator
    s = get_settings().model_copy(update={"mutual_modelling": False, "memory_enabled": False})
    orch = Orchestrator(s, tracer=None, session_id="t", llm=None, bid_llm=None, sandbox=None)
    st = orch._build_turn_state(message)
    return st


def test_help_me_understand_is_a_concept_question_not_a_hint():
    """"help me" also fits "help me understand X", and a hint request RESERVES the whole turn for."""
    st = _classify("help me understand how recursion works")
    assert st.concept_intent is True
    assert st.explicit_request == ""


def test_an_unambiguous_hint_ask_still_wins_over_a_concept_word():
    st = _classify("give me a hint, i want to learn this properly")
    assert st.explicit_request == "hint"


def test_plain_stuck_is_still_a_hint():
    st = _classify("im stuck")
    assert st.explicit_request == "hint"


def test_verify_intent_is_detected():
    st = _classify("so are we right about the negative case?")
    assert st.verify_intent is True
