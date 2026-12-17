"""Fault localisation: a failing run may only be evidence against what failed."""
import pytest

from learnloop.coevolution import CoEvolution, infer_topics
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.faults import localise_fault
from learnloop.llm.base import LLMResponse
from learnloop.orchestration.orchestrator import Orchestrator
from learnloop.trace import JsonlTraceStore, Tracer
from learnloop.trace import event_types as et

TWO_SUM = '''def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums) + 1):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []


print("case 1:", two_sum([2, 7, 11, 15], 9))
print("case 2:", two_sum([3, 2, 4], 6))
'''

TWO_SUM_STDERR = '''Traceback (most recent call last):
  File "<stdin>", line 9, in <module>
  File "<stdin>", line 4, in two_sum
IndexError: list index out of range
'''


def test_a_print_label_is_not_string_work():
    """The `['\\"]` rule matched any quote anywhere, so every program with a
    print label read as evidence about the learner's string skill."""
    assert "strings" not in infer_topics(TWO_SUM)
    assert "strings" in infer_topics('name = "ada"\nprint(name.upper())')


def test_debugging_is_never_a_code_topic():
    assert "debugging" not in infer_topics(TWO_SUM)
    assert "debugging" not in infer_topics("try:\n    x = 1\nexcept Exception:\n    pass")


def test_keywords_inside_literals_and_comments_do_not_count():
    """"for" in a printed sentence used to register as a loop."""
    assert infer_topics('print("run the for loop again")') == ["io"]
    assert infer_topics("# for x in range(3)\nx = 1") == []


def test_two_sum_exercises_exactly_what_it_contains():
    assert infer_topics(TWO_SUM) == ["loops", "conditionals", "functions",
                                     "data_structures", "io"]


def test_code_that_demonstrates_nothing_claims_nothing():
    """The old `or ["functions"]` fallback asserted a concept nobody showed."""
    assert infer_topics("x = 1") == []


def test_index_error_blames_the_loop_bound_and_the_indexing():
    f = localise_fault(TWO_SUM, TWO_SUM_STDERR)
    assert f.localised is True
    assert f.error_type == "IndexError"
    assert set(f.concepts) == {"data_structures", "loops"}
    assert f.line == 4
    assert f.line_text.startswith("if nums[i] + nums[j]")


def test_a_timeout_blames_loops():
    f = localise_fault("while True:\n    pass\n", "", timed_out=True)
    assert f.localised is True and f.concepts == ("loops",)


def test_a_wrong_answer_blames_nothing():
    """AssertionError means the code ran and returned the wrong value."""
    f = localise_fault(TWO_SUM, 'Traceback (most recent call last):\n'
                                '  File "<stdin>", line 12, in <module>\n'
                                'AssertionError\n')
    assert f.localised is False
    assert f.concepts == ()
    assert f.error_type == "AssertionError"


def test_an_exception_outside_the_table_blames_nothing():
    f = localise_fault("x = undefined_name\n",
                       'Traceback (most recent call last):\n'
                       '  File "<stdin>", line 1, in <module>\n'
                       "NameError: name 'undefined_name' is not defined\n")
    assert f.localised is False and f.concepts == ()
    assert f.error_type == "NameError"


@pytest.mark.parametrize("stderr,expected", [
    ("TypeError: 'int' object is not subscriptable", {"data_structures"}),
    ("TypeError: 'int' object is not iterable", {"loops", "data_structures"}),
    ("TypeError: f() takes 2 positional arguments but 3 were given", {"functions"}),
    ("TypeError: unsupported operand type(s) for +: 'int' and 'str'", {"strings"}),
    ("ValueError: invalid literal for int() with base 10: 'abc'", {"strings"}),
    ("ValueError: not enough values to unpack (expected 3, got 2)", {"data_structures"}),
    ("AttributeError: 'int' object has no attribute 'split'", {"strings"}),
    ("AttributeError: 'int' object has no attribute 'append'", {"data_structures"}),
    ("KeyError: 'missing'", {"data_structures"}),
    ("ZeroDivisionError: division by zero", {"conditionals"}),
    ("RecursionError: maximum recursion depth exceeded", {"functions"}),
    ("UnboundLocalError: local variable 'total' referenced before assignment", {"functions"}),
])
def test_message_level_and_table_level_mappings(stderr, expected):
    f = localise_fault("x = 1\n", f'  File "<stdin>", line 1, in <module>\n{stderr}\n')
    assert set(f.concepts) == expected


def test_library_frames_are_not_blamed_on_the_learner():
    """The innermost frame is often stdlib. Walk back to the learner's own."""
    stderr = ('Traceback (most recent call last):\n'
              '  File "<stdin>", line 3, in <module>\n'
              '  File "/usr/lib/python3.12/json/__init__.py", line 346, in loads\n'
              'ValueError: not enough values to unpack (expected 3, got 2)\n')
    f = localise_fault("a = 1\nb = 2\nc = 3\n", stderr)
    assert f.line == 3


def test_a_fault_inside_the_appended_tests_is_flagged():
    """Task tests are appended to the script, so a fault past the learner's own code is flagged."""
    script = "def f():\n    return 1\n\n# --- task tests ---\nassert f()[0] == 1\n"
    stderr = ('  File "<stdin>", line 5, in <module>\n'
              "TypeError: 'int' object is not subscriptable\n")
    f = localise_fault(script, stderr, learner_lines=2)
    assert f.in_test_block is True
    assert "test code" in f.reason


def test_the_payload_carries_the_whole_justification():
    p = localise_fault(TWO_SUM, TWO_SUM_STDERR).payload()
    assert p["status"] == "failed"
    assert p["error_type"] == "IndexError"
    assert p["line"] == 4
    assert set(p["concepts_involved"]) == {"data_structures", "loops"}
    assert p["localised"] is True and p["reason"]


def test_only_implicated_skills_lose_level(tmp_path):
    """THE REGRESSION: only the skills the failure implicates should lose a level."""
    c = CoEvolution("u", tmp_path, enabled=True, step=0.12, damping=0.6)
    before = {k: v["level"] for k, v in c.models["ai_model_of_learner"]["skills"].items()}
    c.apply_run_result(ok=False, topics=infer_topics(TWO_SUM), same_error_streak=0,
                       implicated=["data_structures", "loops"])
    after = c.models["ai_model_of_learner"]["skills"]

    assert after["loops"]["level"] < before["loops"]
    assert after["data_structures"]["level"] < before["data_structures"]
    for untouched in ("functions", "conditionals", "io", "strings", "debugging"):
        assert after[untouched]["level"] == before[untouched], untouched


def test_exercised_but_unimplicated_skills_still_count_as_evidence(tmp_path):
    """We watched them run, so observations and confidence move."""
    c = CoEvolution("u", tmp_path, enabled=True)
    conf_before = c.models["ai_model_of_learner"]["skills"]["functions"]["confidence"]
    c.apply_run_result(ok=False, topics=infer_topics(TWO_SUM), same_error_streak=0,
                       implicated=["loops"])
    fn = c.models["ai_model_of_learner"]["skills"]["functions"]
    assert fn["observations"] == 1
    assert fn["confidence"] > conf_before


def test_skills_the_code_never_touched_are_left_alone(tmp_path):
    c = CoEvolution("u", tmp_path, enabled=True)
    c.apply_run_result(ok=False, topics=infer_topics(TWO_SUM), same_error_streak=0,
                       implicated=["loops"])
    strings = c.models["ai_model_of_learner"]["skills"]["strings"]
    assert strings.get("observations", 0) == 0
    assert strings["confidence"] == 0.2


def test_an_unlocalisable_failure_moves_no_level(tmp_path):
    """A wrong answer is a real failure the studio cannot attribute."""
    c = CoEvolution("u", tmp_path, enabled=True)
    before = {k: v["level"] for k, v in c.models["ai_model_of_learner"]["skills"].items()}
    c.apply_run_result(ok=False, topics=infer_topics(TWO_SUM), same_error_streak=0,
                       implicated=[])
    after = c.models["ai_model_of_learner"]["skills"]
    assert all(after[k]["level"] == before[k] for k in before)
    assert after["loops"]["observations"] == 1


def test_debugging_rises_on_recovery_and_falls_on_a_stuck_streak(tmp_path):
    """Symmetry: debugging rises on a recovery and falls on a stuck streak."""
    c = CoEvolution("u", tmp_path, enabled=True, step=0.12, damping=0.6)
    start = c.models["ai_model_of_learner"]["skills"]["debugging"]["level"]

    c.apply_run_result(ok=True, topics=["loops"], same_error_streak=0, recovered=True)
    up = c.models["ai_model_of_learner"]["skills"]["debugging"]["level"]
    assert up > start

    c.apply_run_result(ok=False, topics=["loops"], same_error_streak=3, implicated=["loops"])
    assert c.models["ai_model_of_learner"]["skills"]["debugging"]["level"] < up


def test_a_passing_run_does_not_credit_debugging_by_itself(tmp_path):
    c = CoEvolution("u", tmp_path, enabled=True)
    c.apply_run_result(ok=True, topics=["loops"], same_error_streak=0, recovered=False)
    assert c.models["ai_model_of_learner"]["skills"]["debugging"].get("observations", 0) == 0


_STUB_BIDS = ('{"debugger": {"wants_to_speak": false, "salience": 0.1, '
              '"confidence": 0.1, "draft": "", "rationale": ""}}')


class StubLLM:
    model = "stub-model"

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        return LLMResponse(text=_STUB_BIDS, model=self.model, stop_reason="end_turn", usage={})


class IndexErrorSandbox:
    """Replays the exact failure from the report."""
    name = "stub"

    def run(self, code, *, timeout_s=None, language="python", stdin=None):
        return ExecutionResult(stdout="", stderr=TWO_SUM_STDERR, returncode=1,
                               timed_out=False, duration_s=0.01)


def _orch(tmp_path, sandbox, session="sessFault"):
    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "c",
                        models_dir=tmp_path / "m", agentic_tests=False)
    store = JsonlTraceStore(tmp_path)
    stub = StubLLM()
    orch = Orchestrator(settings, llm=stub, bid_llm=stub, sandbox=sandbox,
                        tracer=Tracer(session, store), session_id=session)
    return orch, store


def test_the_reported_trace_no_longer_docks_every_skill(tmp_path):
    """Belief updates across seven skills reduce to the two the IndexError implicates."""
    orch, store = _orch(tmp_path, IndexErrorSandbox())
    orch.set_code(TWO_SUM)
    orch.run_code()

    events = store.load("sessFault")
    lowered = {e.payload["path"].split(".")[2]
               for e in events if e.type == et.BELIEF_UPDATE
               and e.payload["path"].endswith(".level")
               and e.payload["after"] < e.payload["before"]}
    assert lowered == {"loops", "data_structures"}


def test_the_fault_event_is_emitted_before_the_updates_it_justifies(tmp_path):
    orch, store = _orch(tmp_path, IndexErrorSandbox(), session="sessOrder")
    orch.set_code(TWO_SUM)
    orch.run_code()

    events = store.load("sessOrder")
    types = [e.type for e in events]
    assert et.FAULT_LOCALISED in types
    fault = next(e for e in events if e.type == et.FAULT_LOCALISED)
    beliefs = [e for e in events if e.type == et.BELIEF_UPDATE]
    assert types.index(et.FAULT_LOCALISED) < types.index(et.BELIEF_UPDATE)
    assert beliefs and all(b.caused_by == fault.caused_by for b in beliefs)
    assert set(fault.payload["concepts_involved"]) == {"data_structures", "loops"}


def test_no_fault_event_on_a_passing_run(tmp_path):
    class GreenSandbox:
        name = "stub"

        def run(self, code, *, timeout_s=None, language="python", stdin=None):
            return ExecutionResult(stdout="ok", stderr="", returncode=0,
                                   timed_out=False, duration_s=0.01)

    orch, store = _orch(tmp_path, GreenSandbox(), session="sessGreen")
    orch.set_code(TWO_SUM)
    orch.run_code()
    assert not [e for e in store.load("sessGreen") if e.type == et.FAULT_LOCALISED]


def test_red_then_green_credits_debugging_end_to_end(tmp_path):
    """The recovery signal must survive the trip through the trace it is derived from."""
    class FlipSandbox:
        name = "stub"
        calls = 0

        def run(self, code, *, timeout_s=None, language="python", stdin=None):
            FlipSandbox.calls += 1
            if FlipSandbox.calls == 1:
                return ExecutionResult(stdout="", stderr=TWO_SUM_STDERR, returncode=1,
                                       timed_out=False, duration_s=0.01)
            return ExecutionResult(stdout="ok", stderr="", returncode=0,
                                   timed_out=False, duration_s=0.01)

    orch, _ = _orch(tmp_path, FlipSandbox(), session="sessFlip")
    orch.set_code(TWO_SUM)
    orch.run_code()
    before = orch.coevo.models["ai_model_of_learner"]["skills"]["debugging"]["level"]
    orch.set_code(TWO_SUM.replace("len(nums) + 1", "len(nums)"))
    orch.run_code()
    assert orch.coevo.models["ai_model_of_learner"]["skills"]["debugging"]["level"] > before
