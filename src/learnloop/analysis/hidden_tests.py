"""BUILD ITEM B5: run a task's hidden test set against a group's final code."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

_MARKER = "__LEARNLOOP_HIDDEN__"


def _exact(got, expected) -> bool:
    return got == expected


def _pair(got, expected) -> bool:
    """Two Sum returns a pair of indices; which order they come back in is not part of the problem."""
    try:
        return sorted(got) == sorted(expected)
    except TypeError:
        return False


def _groups(got, expected) -> bool:
    """Group Anagrams: the problem fixes neither the order of groups nor the order within one."""
    try:
        norm = lambda gs: sorted(sorted(map(str, g)) for g in gs)  # noqa: E731
        return norm(got) == norm(expected)
    except TypeError:
        return False


@dataclass(frozen=True)
class Task:
    """One task's hidden test set, exactly as written in test_questions.md."""
    id: str
    name: str
    entry: str
    cases: tuple
    compare: object = _exact
    policy_sensitive: frozenset = frozenset()
    policy_note: str = ""


TASKS: dict[str, Task] = {
    "E1": Task("E1", "Two Sum", "two_sum", (
        (([1, 5, 5], 10), [1, 2]),
        (([-1, -2, -3, -4, -5], -8), [2, 4]),
        (([0, 4, 3, 0], 0), [0, 3]),
        (([2, 5, 5, 11], 10), [1, 2]),
    ), compare=_pair),

    "E2": Task("E2", "Palindrome Number", "is_palindrome", (
        ((1,), True), ((-1,), False), ((11,), True),
        ((100,), False), ((1000000001,), True),
    )),

    "E3": Task("E3", "Roman to Integer", "roman_to_int", (
        (("XL",), 40), (("XC",), 90), (("CD",), 400), (("CM",), 900),
        (("I",), 1), (("MMM",), 3000), (("MMMCMXCIX",), 3999),
    )),

    "E4": Task("E4", "Valid Parentheses", "is_valid", (
        (("",), True), (("(",), False), ((")",), False), (("((",), False),
        (("))",), False), (("([{}])",), True), (("][",), False),
    )),

    "E5": Task("E5", "Merge Two Sorted Lists", "merge_two", (
        (([], []), []),
        (([2, 2], [2]), [2, 2, 2]),
        (([5], [1, 2, 3]), [1, 2, 3, 5]),
        (([1, 1, 1], [1, 1]), [1, 1, 1, 1, 1]),
    )),

    "M1": Task("M1", "Longest Substring Without Repeating Characters",
               "length_of_longest_substring", (
        (("abba",), 2), (("tmmzuxt",), 5), (("",), 0),
        (("dvdf",), 3), (("abcdefg",), 7),
    )),

    "M2": Task("M2", "Group Anagrams", "group_anagrams", (
        ((["aab", "abb", "bba"],), [["aab"], ["abb", "bba"]]),
        ((["abc", "cba", "aabbcc"],), [["abc", "cba"], ["aabbcc"]]),
        (([],), []),
        ((["ab", "aabb"],), [["ab"], ["aabb"]]),
    ), compare=_groups),

    "M3": Task("M3", "Merge Intervals", "merge", (
        (([[2, 6], [1, 3], [15, 18], [8, 10]],), [[1, 6], [8, 10], [15, 18]]),
        (([],), []),
        (([[5, 6], [1, 2]],), [[1, 2], [5, 6]]),
        (([[1, 10], [2, 3], [4, 5]],), [[1, 10]]),
    ), policy_sensitive=frozenset({0}),
       policy_note=("case 0 contains [1,3] and [2,6], which overlap either way, but "
                    "score any TOUCHING pair by what the group decided, not by "
                    "LeetCode: a group that chose 'touching stays separate' and "
                    "implemented it is right by their own specification")),

    "H1": Task("H1", "Trapping Rain Water", "trap", (
        (([2, 0, 1],), 1), (([4, 2, 3],), 1), (([5, 4, 1, 2],), 1),
        (([2, 0, 2],), 2), (([5, 4, 3, 2, 1],), 0), (([],), 0),
        (([7, 1, 4, 1, 7],), 15),
    )),

    "H2": Task("H2", "Minimum Window Substring", "min_window", (
        (("ADOBECODEBANC", "AABC"), "ADOBECODEBA"),
        (("aa", "aa"), "aa"),
        (("a", "aa"), ""),
        (("", "a"), ""),
        (("bba", "ab"), "ba"),
    ), policy_sensitive=frozenset({0}),
       policy_note=("if two windows tie for shortest the problem does not say which "
                    "to return; check the group's stated tie-break before marking "
                    "this one wrong")),
}


@dataclass
class CaseOutcome:
    index: int
    args: tuple
    expected: object
    got: object = None
    passed: bool = False
    error: str = ""
    policy_sensitive: bool = False


@dataclass
class HiddenTestReport:
    task_id: str
    task_name: str
    entry: str
    cases: list = field(default_factory=list)
    crashed: str = ""

    @property
    def scored(self) -> list:
        """Cases that count toward the headline number."""
        return [c for c in self.cases if not c.policy_sensitive]

    @property
    def passed(self) -> int:
        return sum(1 for c in self.scored if c.passed)

    @property
    def total(self) -> int:
        return len(self.scored)

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id, "task_name": self.task_name,
            "hidden_passed": self.passed, "hidden_total": self.total,
            "hidden_score": (round(self.passed / self.total, 4) if self.total else None),
            "policy_sensitive_cases": sum(1 for c in self.cases if c.policy_sensitive),
            "crashed": self.crashed,
            "failing_cases": ";".join(str(c.index) for c in self.scored if not c.passed),
        }


def build_script(code: str, task: Task) -> str:
    """The learner's code plus a harness that calls the entry point per case."""
    payload = json.dumps([list(args) for args, _expected in task.cases])
    return (
        f"{code}\n\n"
        f"# --- hidden tests (analysis only, never shown to the group) ---\n"
        f"import json as _json\n"
        f"_cases = _json.loads({payload!r})\n"
        f"_out = []\n"
        f"for _args in _cases:\n"
        f"    try:\n"
        f"        _out.append({{'ok': True, 'value': {task.entry}(*_args)}})\n"
        f"    except Exception as _exc:\n"
        f"        _out.append({{'ok': False, 'error': type(_exc).__name__ + ': ' + str(_exc)}})\n"
        f"print('{_MARKER}' + _json.dumps(_out, default=str))\n"
    )


def parse_output(stdout: str) -> list | None:
    """Pull the harness's JSON line out of whatever else the code printed."""
    for line in reversed((stdout or "").splitlines()):
        if line.startswith(_MARKER):
            try:
                return json.loads(line[len(_MARKER):])
            except json.JSONDecodeError:
                return None
    return None


def score(task: Task, results: list | None, *, crash: str = "") -> HiddenTestReport:
    """Turn raw harness output into a report. Pure, no sandbox, fully testable."""
    report = HiddenTestReport(task_id=task.id, task_name=task.name, entry=task.entry)
    for i, (args, expected) in enumerate(task.cases):
        outcome = CaseOutcome(index=i, args=args, expected=expected,
                              policy_sensitive=i in task.policy_sensitive)
        raw = results[i] if results and i < len(results) else None
        if raw is None:
            outcome.error = crash or "no result"
        elif not raw.get("ok"):
            outcome.error = str(raw.get("error") or "raised")
        else:
            outcome.got = raw.get("value")
            outcome.passed = bool(task.compare(outcome.got, expected))
        report.cases.append(outcome)
    report.crashed = crash
    if not crash and report.cases and all(
            task.entry in c.error and "NameError" in c.error for c in report.cases):
        report.crashed = (f"the code never defines {task.entry}(); if the group renamed "
                          f"it, rename it back before scoring")
    return report


def run_hidden_tests(code: str, task_id: str, *, sandbox, timeout_s: float | None = None
                     ) -> HiddenTestReport:
    """Execute one task's hidden tests against ``code`` in ``sandbox``."""
    task = TASKS.get((task_id or "").upper())
    if task is None:
        raise ValueError(f"unknown task id: {task_id!r}. Known: {', '.join(sorted(TASKS))}")
    if not (code or "").strip():
        return score(task, None, crash="the session has no final code")
    result = sandbox.run(build_script(code, task), timeout_s=timeout_s, language="python")
    results = parse_output(result.stdout)
    crash = ""
    if results is None:
        detail = (result.stderr or "").strip().splitlines()
        crash = (detail[-1] if detail else "no output from the harness")
        if result.timed_out:
            crash = "timed out"
    return score(task, results, crash=crash)


def final_code(events) -> str:
    """The last code the group actually had, read from the trace."""
    from ..trace import event_types as et
    for ev in reversed(list(events)):
        if ev.type == et.CODE_UPDATED:
            return str((ev.payload or {}).get("code") or "")
    return ""
