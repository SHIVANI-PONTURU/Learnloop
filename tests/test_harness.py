"""The agentic test terminal: interactive code is tested, never blamed on the environment."""
from learnloop.execution.harness import (TestReport, generate_cases, input_reads,
                                         reads_input, run_suite)
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse


class StubLLM:
    model = "stub-model"

    def __init__(self, text: str):
        self._text = text
        self.calls = 0

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        self.calls += 1
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn", usage={})


class ScriptedSandbox:
    """Returns a canned result per stdin fixture, and records what it was fed."""
    name = "scripted"

    def __init__(self, outcomes: dict):
        self.outcomes = outcomes
        self.seen: list[str | None] = []

    def run(self, code, *, timeout_s=None, language="python", stdin=None):
        self.seen.append(stdin)
        rc, out, err = self.outcomes.get(stdin, (0, "ok", ""))
        return ExecutionResult(stdout=out, stderr=err, returncode=rc,
                               timed_out=False, duration_s=0.01)


def test_detects_interactive_code_per_language():
    assert reads_input("x = input('n? ')", "python")
    assert reads_input("Scanner sc = new Scanner(System.in);", "java")
    assert reads_input('scanf("%d", &n);', "c")
    assert reads_input('n <- readline("n? ")', "r")
    assert not reads_input("print(sum([1, 2, 3]))", "python")
    assert not reads_input("int main(){ return 0; }", "c")


def test_counts_reads_so_fixtures_are_long_enough():
    code = "a = input()\nb = input()\nc = input()\n"
    assert input_reads(code, "python") == 3
    cases, origin = generate_cases(code, "python", llm=None, limit=3)
    assert origin == "fallback"
    normal = next(c for c in cases if c[0] == "a normal value")
    assert normal[1].count("\n") == 3


def test_exhausted_input_is_inconclusive_not_a_failure():
    box = ScriptedSandbox({
        "5\n": (0, "fine", ""),
        "": (1, "", "Traceback...\nEOFError: EOF when reading a line"),
    })
    llm = StubLLM('[{"name":"normal","stdin":"5\\n","expect":"works"},'
                  ' {"name":"empty","stdin":"","expect":"no crash"}]')
    rep = run_suite("x = input()", sandbox=box, language="python", llm=llm, limit=2)
    assert [c.name for c in rep.passed] == ["normal"]
    assert rep.failures == []
    assert [c.name for c in rep.short_fixtures] == ["empty"]
    assert rep.all_passed is True
    assert rep.representative().ok is True


def test_real_failure_drives_the_debugger_and_is_named_in_the_summary():
    box = ScriptedSandbox({
        "5\n": (0, "25", ""),
        "abc\n": (1, "", "ValueError: invalid literal for int() with base 10: 'abc'"),
    })
    llm = StubLLM('[{"name":"normal","stdin":"5\\n","expect":"prints 25"},'
                  ' {"name":"text for a number","stdin":"abc\\n","expect":"should not crash"}]')
    rep = run_suite("n = int(input())", sandbox=box, language="python", llm=llm, limit=2)
    assert [c.name for c in rep.failures] == ["text for a number"]
    assert rep.all_passed is False
    assert rep.representative().ok is False
    text = rep.summary()
    assert "'abc'" in text and "FAILED" in text
    assert "cannot" not in text.split("Never suggest")[0].lower()
    assert "Never suggest that input() cannot be used here" in text


def test_model_fixtures_are_newline_terminated():
    box = ScriptedSandbox({})
    llm = StubLLM('[{"name":"no trailing newline","stdin":"7","expect":"fine"}]')
    run_suite("x = input()", sandbox=box, language="python", llm=llm, limit=1)
    assert box.seen == ["7\n"]


def test_unparseable_generation_falls_back_and_still_runs():
    box = ScriptedSandbox({})
    llm = StubLLM("I'm sorry, I can't do that.")
    rep = run_suite("x = input()", sandbox=box, language="python", llm=llm, limit=3)
    assert rep.generated_by == "fallback"
    assert len(rep.cases) == 3 and llm.calls == 1


def test_empty_report_is_harmless():
    rep = TestReport(language="python")
    assert rep.representative() is None
    assert rep.all_passed is False


def test_the_suite_payload_is_a_SUITE_not_a_single_run():
    """The shape every renderer has to branch on."""
    box = ScriptedSandbox({"5\n": (0, "25", "")})
    llm = StubLLM('[{"name":"normal","stdin":"5\\n","expect":"prints 25"}]')
    p = run_suite("n = int(input())", sandbox=box, language="python", llm=llm, limit=1).to_payload()

    assert p["tool"] == "agentic_tests"
    assert "returncode" not in p, "a suite has no single exit code; do not add one"
    assert (p["passed"], p["failed"], p["inconclusive"]) == (1, 0, 0)
    assert p["cases"][0]["ok"] is True
    assert p["cases"][0]["returncode"] == 0


def test_the_counts_a_renderer_shows_match_the_report():
    """"3/4 cases passed" has to be derivable from the payload alone, without re-deriving the."""
    box = ScriptedSandbox({
        "5\n": (0, "25", ""),
        "0\n": (0, "0", ""),
        "abc\n": (1, "", "ValueError: bad int"),
        "": (1, "", "EOFError: EOF when reading a line"),
    })
    llm = StubLLM('[{"name":"a","stdin":"5\\n","expect":"x"},'
                  ' {"name":"b","stdin":"0\\n","expect":"x"},'
                  ' {"name":"c","stdin":"abc\\n","expect":"x"},'
                  ' {"name":"d","stdin":"","expect":"x"}]')
    p = run_suite("n = int(input())", sandbox=box, language="python", llm=llm, limit=4).to_payload()

    assert (p["passed"], p["failed"], p["inconclusive"]) == (2, 1, 1)
    assert len(p["cases"]) == 4
    assert p["failed"] > 0
    ok_only = [c for c in p["cases"] if not (not c["ok"] and not c["exhausted_input"])]
    assert any(c["ok"] for c in ok_only)
