"""Phase 4: the mechanical Solver guard (don't trust the prompt). Pure, offline."""
from learnloop.agents.solver_filter import is_overcomplete


def test_full_solution_is_rejected():
    draft = (
        "Here you go:\n```python\n"
        "def factorial(n):\n    result = 1\n    for i in range(1, n + 1):\n"
        "        result *= i\n    return result\n```\n"
    )
    assert is_overcomplete(draft) is True


def test_small_scaffold_is_allowed():
    draft = "Try starting `result` at a different value:\n```python\nresult = 1\n```"
    assert is_overcomplete(draft) is False


def test_prose_only_is_allowed():
    assert is_overcomplete("What value should `result` start at, given factorial(0) == 1?") is False


_FULL = "def factorial(n):\n    result = 1\n    for i in range(1, n + 1):\n        result *= i\n    return result\n"


def test_full_solution_with_crlf_is_rejected():
    # CRLF is common in real LLM output and used to slip past the old regex.
    draft = "```python\r\n" + _FULL.replace("\n", "\r\n") + "```"
    assert is_overcomplete(draft) is True


def test_full_solution_with_py_fence_is_rejected():
    assert is_overcomplete("```py\n" + _FULL + "```") is True


def test_unfenced_full_solution_is_rejected():
    assert is_overcomplete("Sure, here it is:\n" + _FULL) is True


def test_long_prose_mentioning_def_and_return_is_allowed():
    # No false positive: a wordy Socratic message that merely mentions def/return.
    prose = ("Think about what your function should do. You used `def` to define it, "
             "and the `return` statement sends a value back. But what value should it "
             "send when n is 0? Walk through the loop in your head for n equal to zero. "
             "What does it produce, and is that what factorial(0) should be?")
    assert is_overcomplete(prose) is False
