"""The agentic test terminal: automated edge-case testing for interactive code."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field

from .runner import ExecutionResult
from .sandbox import Sandbox, normalise_language

logger = logging.getLogger(__name__)

_INPUT_PATTERNS: dict[str, tuple[str, ...]] = {
    "python": (r"\binput\s*\(", r"\bsys\s*\.\s*stdin\b", r"\bfileinput\b"),
    "java":   (r"\bnew\s+Scanner\s*\(", r"\bBufferedReader\b", r"\bSystem\s*\.\s*in\b"),
    "c":      (r"\bscanf\s*\(", r"\bgets\s*\(", r"\bfgets\s*\([^;]*stdin",
               r"\bgetchar\s*\(", r"\bstdin\b"),
    "r":      (r"\breadline\s*\(", r"\breadLines\s*\(", r"\bscan\s*\("),
}

_FALLBACK_VALUES: tuple[tuple[str, str, str], ...] = (
    ("a normal value", "5", "the ordinary happy path"),
    ("no input at all", "", "should not crash when the user just presses enter"),
    ("text where a number is expected", "abc", "should not crash on bad input"),
    ("zero", "0", "watch for division or an empty-collection case"),
    ("a negative number", "-4", "watch for assumptions that the value is positive"),
)

_READ_COUNT_PATTERNS: dict[str, str] = {
    "python": r"\binput\s*\(",
    "java":   r"\.\s*next(?:Line|Int|Double|Float|Long|Boolean)?\s*\(|\breadLine\s*\(",
    "c":      r"\bscanf\s*\(|\bgets\s*\(|\bfgets\s*\(",
    "r":      r"\breadline\s*\(|\breadLines\s*\(",
}


def input_reads(code: str, language: str = "python") -> int:
    """How many separate values the program appears to read (at least 1)."""
    lang = normalise_language(language)
    n = len(re.findall(_READ_COUNT_PATTERNS[lang], code or ""))
    return max(1, min(n, 8))


def _fallback_cases(code: str, language: str, limit: int) -> list[tuple[str, str, str]]:
    reads = input_reads(code, language)
    out = []
    for name, value, expect in _FALLBACK_VALUES[:limit]:
        stdin = "" if value == "" else "".join(f"{value}\n" for _ in range(reads))
        out.append((name, stdin, expect))
    return out

_GEN_SYSTEM = (
    "You write test inputs for a beginner's program. You do not fix the program and you "
    "do not explain it. Reply with ONLY a JSON array of 3 to 5 objects, each "
    '{"name": short label, "stdin": exact text typed on standard input including trailing '
    'newlines, "expect": one short sentence on what should happen}. Cover the ordinary '
    "case plus the edge cases a beginner forgets: empty input, the wrong type, zero, a "
    "negative number, and a boundary value. Keep each stdin small."
)


@dataclass(frozen=True)
class CaseResult:
    name: str
    stdin: str
    expect: str
    result: ExecutionResult

    @property
    def ok(self) -> bool:
        """Hard evidence only: it ran to completion without crashing."""
        return self.result.ok

    @property
    def exhausted_input(self) -> bool:
        """The fixture ran out of lines before the program stopped asking."""
        err = (self.result.stderr or "")
        return not self.ok and ("EOFError" in err or "EOF when reading" in err)

    def error_line(self) -> str:
        """The last, most specific line of the traceback (what the learner sees)."""
        err = (self.result.stderr or "").strip().splitlines()
        return err[-1] if err else ""


@dataclass
class TestReport:
    __test__ = False

    language: str
    cases: list[CaseResult] = field(default_factory=list)
    generated_by: str = "fallback"

    @property
    def failures(self) -> list[CaseResult]:
        """Real code failures, excluding cases where the fixture simply ran out of input."""
        return [c for c in self.cases if not c.ok and not c.exhausted_input]

    @property
    def short_fixtures(self) -> list[CaseResult]:
        return [c for c in self.cases if c.exhausted_input]

    @property
    def passed(self) -> list[CaseResult]:
        return [c for c in self.cases if c.ok]

    @property
    def all_passed(self) -> bool:
        return bool(self.passed) and not self.failures

    def representative(self) -> ExecutionResult | None:
        """The result that stands for the suite in the rest of the engine."""
        if not self.cases:
            return None
        if self.failures:
            return self.failures[0].result
        if self.passed:
            return self.passed[-1].result
        return self.cases[-1].result

    def summary(self) -> str:
        """What the content agents are shown instead of a bare EOFError."""
        short = len(self.short_fixtures)
        head = (f"This program reads input, so it was run automatically against "
                f"{len(self.cases)} generated input case(s). "
                f"{len(self.passed)} passed, {len(self.failures)} failed"
                + (f", {short} inconclusive (the test input ran out)." if short else "."))
        lines = [head, ""]
        for i, c in enumerate(self.cases, start=1):
            typed = c.stdin.replace("\n", "\\n") or "(nothing)"
            verdict = "ok" if c.ok else ("inconclusive" if c.exhausted_input else "FAILED")
            lines.append(f"case {i}, {c.name}: typed {typed!r} -> {verdict}")
            if c.expect:
                lines.append(f"  expected: {c.expect}")
            out = (c.result.stdout or "").strip()
            if out:
                lines.append(f"  printed: {out[:400]}")
            if c.exhausted_input:
                lines.append("  the program asked for more input than this case supplied, "
                             "so it proves nothing about the code")
            elif not c.ok:
                if c.result.timed_out:
                    lines.append("  timed out")
                else:
                    lines.append(f"  error: {c.error_line()}")
        lines.append("")
        lines.append(
            "Talk about the specific cases that FAILED, using the input that broke them. "
            "Ignore the inconclusive ones. Never suggest that input() cannot be used here "
            "or that there is no terminal: the program was run with real typed input."
        )
        return "\n".join(lines)

    def to_payload(self) -> dict:
        return {
            "tool": "agentic_tests",
            "language": self.language,
            "generated_by": self.generated_by,
            "passed": len(self.passed),
            "failed": len(self.failures),
            "inconclusive": len(self.short_fixtures),
            "cases": [
                {"name": c.name, "stdin": c.stdin, "expect": c.expect,
                 "ok": c.ok, "exhausted_input": c.exhausted_input,
                 "returncode": c.result.returncode,
                 "timed_out": c.result.timed_out,
                 "stdout": c.result.stdout, "stderr": c.result.stderr,
                 "duration_s": round(c.result.duration_s, 3)}
                for c in self.cases
            ],
        }


def reads_input(code: str, language: str = "python") -> bool:
    """True when the program expects something typed on standard input."""
    lang = normalise_language(language)
    body = code or ""
    return any(re.search(p, body) for p in _INPUT_PATTERNS[lang])


def _parse_cases(text: str, limit: int) -> list[tuple[str, str, str]]:
    """Pull the JSON array out of the model's reply; tolerate stray prose."""
    try:
        i, j = text.index("["), text.rindex("]")
        data = json.loads(text[i : j + 1], strict=False)
    except (ValueError, json.JSONDecodeError) as exc:
        logger.warning("test-case generation unparseable (%s)", exc)
        return []
    out: list[tuple[str, str, str]] = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict):
            continue
        stdin = item.get("stdin")
        if not isinstance(stdin, str):
            continue
        name = str(item.get("name") or f"case {len(out) + 1}")[:80]
        expect = str(item.get("expect") or "")[:200]
        if stdin and not stdin.endswith("\n"):
            stdin += "\n"
        out.append((name, stdin, expect))
        if len(out) >= limit:
            break
    return out


def generate_cases(code: str, language: str, *, llm=None, limit: int = 4,
                   task: str = "") -> tuple[list[tuple[str, str, str]], str]:
    """Ask the model for stdin fixtures; fall back to fixed ones on any failure."""
    if llm is None:
        return _fallback_cases(code, language, limit), "fallback"
    reads = input_reads(code, language)
    user = (f"Language: {language}\n"
            f"{('Task: ' + task) if task else ''}\n\n"
            f"Program:\n```{language}\n{code}\n```\n\n"
            f"This program appears to read about {reads} value(s) from standard input, "
            f"so most cases should supply that many lines (one per prompt), in the order "
            f"the program asks for them. Return at most {limit} cases as the JSON array "
            f"described.")
    try:
        resp = llm.complete(system=_GEN_SYSTEM,
                            messages=[{"role": "user", "content": user}],
                            max_tokens=700)
    except Exception as exc:  # noqa: BLE001
        logger.warning("test-case generation call failed: %s", exc)
        return _fallback_cases(code, language, limit), "fallback"
    cases = _parse_cases(getattr(resp, "text", "") or "", limit)
    if not cases:
        return _fallback_cases(code, language, limit), "fallback"
    return cases, "model"


def run_suite(code: str, *, sandbox: Sandbox, language: str = "python",
              llm=None, limit: int = 4, task: str = "") -> TestReport:
    """Generate fixtures, run the program once per fixture, and report."""
    lang = normalise_language(language)
    cases, origin = generate_cases(code, lang, llm=llm, limit=limit, task=task)
    report = TestReport(language=lang, generated_by=origin)
    for name, stdin, expect in cases:
        try:
            res = sandbox.run(code, language=lang, stdin=stdin)
        except Exception:
            raise
        report.cases.append(CaseResult(name=name, stdin=stdin, expect=expect, result=res))
    return report
