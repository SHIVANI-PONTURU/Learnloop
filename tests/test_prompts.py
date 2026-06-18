"""Phase 1 tests for the tutor's behaviour contract. Pure — no network."""
from learnloop.domain.tasks import FACTORIAL, TASKS
from learnloop.tutor import prompts


def test_system_prompt_encodes_the_four_invariants():
    p = prompts.SOCRATIC_SYSTEM_PROMPT
    assert "NEVER DUMP A FULL SOLUTION" in p
    assert "GUIDE WITH QUESTIONS" in p
    assert "GROUND EVERY CLAIM" in p
    assert "CONFIDENCE" in p
    # The hard rule must be explicit, not implied.
    assert "never output a complete, working solution" in p


def test_hint_ladder_has_five_rungs_with_scaffold_last():
    assert len(prompts.HINT_LADDER) == 5
    assert prompts.MAX_HINT_LEVEL == 4
    levels = [lvl for lvl, _, _ in prompts.HINT_LADDER]
    assert levels == [0, 1, 2, 3, 4]
    assert prompts.HINT_LADDER[4][1] == "Minimal scaffold"


def test_context_block_includes_grounding_and_allowed_level():
    block = prompts.build_context_block(
        task_title="Factorial",
        task_statement="...",
        code="def f(): pass",
        run_summary="exit code: 0\nstdout:\n(empty)\nstderr:\n(empty)",
        allowed_hint_level=2,
    )
    assert "Verified run output" in block
    assert "ground truth" in block
    assert "Allowed hint level this turn: 2/4" in block


def test_tasks_ship_buggy_starters_and_tests():
    assert set(TASKS) == {"factorial", "count_vowels"}
    # The factorial starter is deliberately wrong (result starts at 0).
    assert "result = 0" in FACTORIAL.starter_code
    assert FACTORIAL.tests  # has a test harness to ground the tutor
