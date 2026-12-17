"""Hidden test sets for the eight tasks the groups chose that are not in the bank."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .hidden_tests import (  # noqa: F401
    CaseOutcome, HiddenTestReport, TASKS as BANK_TASKS, _exact, final_code,
    parse_output, score,
)

_MARKER = "__LEARNLOOP_HIDDEN__"
_LOAD_MARKER = "__LEARNLOOP_LOADERR__"


def _sorted_lists(got, expected) -> bool:
    """Order-insensitive list comparison, for problems that do not fix an order."""
    try:
        return sorted(map(str, got)) == sorted(map(str, expected))
    except TypeError:
        return False


def _approx(got, expected) -> bool:
    """Numeric comparison to 6 decimal places, for the statistics task."""
    try:
        if isinstance(expected, list):
            return (len(got) == len(expected)
                    and all(abs(float(g) - float(e)) < 1e-6 for g, e in zip(got, expected)))
        return abs(float(got) - float(expected)) < 1e-6
    except (TypeError, ValueError):
        return got == expected


@dataclass(frozen=True)
class StudyTask:
    id: str
    name: str
    entry: str
    cases: tuple
    compare: object = _exact
    adapter: str = ""
    policy_sensitive: frozenset = frozenset()
    policy_note: str = ""


_ADAPT_H3 = '''
def _hidden_entry(list_of_lists):
    """Build linked lists, call the group's k-way merge, read the result back."""
    _Node = _G.get("ListNode") or _G.get("Node")
    if _Node is None:
        raise RuntimeError("no ListNode class defined")
    merge = _G.get("mergeKLists") or _G.get("merge_k_lists") or _G.get("mergeK")
    if merge is None:
        raise RuntimeError("no mergeKLists() defined")

    def build(arr):
        head = None
        for v in reversed(arr):
            head = _Node(v, head)
        return head

    def read(node):
        out, guard = [], 0
        while node is not None and guard < 10000:
            out.append(node.val)
            node = node.next
            guard += 1
        return out

    return read(merge([build(a) for a in list_of_lists]))
'''

_ADAPT_H4 = '''
def _hidden_entry(board):
    """Solve a copy of the board, then judge the RESULT rather than compare it.

    A Sudoku can have more than one completion, so an exact board comparison
    would fail a correct solver. What is checkable is whether the returned board
    is a legal completion that keeps every given digit, which is the actual
    specification.
    """
    solve = _G.get("solve_sudoku") or _G.get("solveSudoku") or _G.get("solve")
    if solve is None:
        raise RuntimeError("no solve_sudoku() defined")
    work = [list(r) for r in board]
    verdict = solve(work)
    if verdict is False:
        return "UNSOLVABLE"
    for r in range(9):
        for c in range(9):
            if board[r][c] != "." and work[r][c] != board[r][c]:
                return "CHANGED_A_GIVEN"
            if work[r][c] == "." or work[r][c] not in "123456789":
                return "INCOMPLETE"
    for i in range(9):
        if len({work[i][c] for c in range(9)}) != 9:
            return "BAD_ROW"
        if len({work[r][i] for r in range(9)}) != 9:
            return "BAD_COL"
    for br in (0, 3, 6):
        for bc in (0, 3, 6):
            box = {work[br + dr][bc + dc] for dr in range(3) for dc in range(3)}
            if len(box) != 9:
                return "BAD_BOX"
    return "VALID"
'''

_ADAPT_H6 = '''
def _hidden_entry(what, n):
    """Two separate questions about the same returned list.

    "found" counts DISTINCT LEGAL boards, which is what the problem means by
    "all distinct solutions". "junk" counts everything else in the list:
    duplicates, partially filled boards, boards with queens attacking each
    other. Both must be scored. Counting only the good ones would pass a solver
    that returns every legal board plus fifteen half-finished ones, and
    returning junk is exactly the failure that the recursive append-and-recurse
    shape produces.
    """
    solve = (_G.get("solve_n_queens") or _G.get("solveNQueens")
             or _G.get("n_queens") or _G.get("solve"))
    if solve is None:
        raise RuntimeError("no solve_n_queens() defined")
    boards = solve(n) or []
    good = set()
    junk = 0
    for b in boards:
        rows = ["".join(r) if isinstance(r, list) else str(r) for r in b]
        ok = (len(rows) == n and all(len(r) == n for r in rows)
              and all(r.count("Q") == 1 for r in rows))
        if ok:
            cols = [r.find("Q") for r in rows]
            ok = (len(set(cols)) == n
                  and not any(abs(cols[i] - cols[j]) == abs(i - j)
                              for i in range(n) for j in range(i + 1, n)))
        if not ok:
            junk += 1
        elif tuple(rows) in good:
            junk += 1
        else:
            good.add(tuple(rows))
    return len(good) if what == "found" else junk
'''

_ADAPT_E6 = '''
def _hidden_entry(probe):
    """One named probe of the fleet model, so several behaviours share one entry."""
    V = _G.get("Vehicle")
    if V is None:
        raise RuntimeError("no Vehicle class defined")
    Bus = _G.get("Bus")
    report = _G.get("fleet_report") or _G.get("fleetReport")

    if probe == "attributes_are_per_instance":
        a, b = V(240, 18), V(180, 25)
        return [a.max_speed, b.max_speed, a.mileage, b.mileage]
    if probe == "service_log_is_per_instance":
        a, b = V(240, 18), V(180, 25)
        a.log_service("oil change")
        return [len(a.service_log), len(b.service_log)]
    if probe == "log_survives_a_third_vehicle":
        a, b = V(240, 18), V(180, 25)
        a.log_service("oil"); a.log_service("tyres"); b.log_service("brakes")
        c = V(200, 30)
        return [len(a.service_log), len(b.service_log), len(c.service_log)]
    if probe == "describe_is_a_string":
        return isinstance(V(240, 18).describe(), str)
    if probe == "bus_overrides_max_speed":
        if Bus is None:
            raise RuntimeError("no Bus subclass defined")
        return Bus(30).max_speed
    if probe == "bus_is_a_vehicle":
        if Bus is None:
            raise RuntimeError("no Bus subclass defined")
        return isinstance(Bus(30), V)
    if probe == "bus_log_is_its_own":
        if Bus is None:
            raise RuntimeError("no Bus subclass defined")
        b1, b2 = Bus(30), Bus(45)
        b1.log_service("brake check")
        return [len(b1.service_log), len(b2.service_log)]
    if probe == "fleet_average_and_fastest":
        if report is None:
            raise RuntimeError("no fleet_report() defined")
        r = report([V(240, 18), V(180, 25), V(200, 30)])
        return [round(float(r["average_mileage"]), 6), r["fastest_speed"]]
    if probe == "fleet_of_one":
        if report is None:
            raise RuntimeError("no fleet_report() defined")
        r = report([V(150, 12)])
        return [round(float(r["average_mileage"]), 6), r["fastest_speed"]]
    if probe == "empty_fleet_does_not_crash":
        if report is None:
            raise RuntimeError("no fleet_report() defined")
        r = report([])
        return sorted(r.keys())
    raise RuntimeError("unknown probe " + str(probe))
'''

_ADAPT_M5 = '''
def _hidden_entry(probe, hours, scores):
    """Dispatch to whichever of the three sub-goal functions the probe names."""
    if probe == "summarise":
        f = _G.get("summarise")
        if f is None:
            raise RuntimeError("no summarise() defined")
        r = f(list(hours), list(scores))
        return [r["n"], round(float(r["mean_hours"]), 6), round(float(r["mean_scores"]), 6)]
    if probe == "covariance":
        f = _G.get("covariance") or _G.get("cov")
        if f is None:
            raise RuntimeError("no covariance() defined")
        return round(float(f(list(hours), list(scores))), 6)
    if probe == "pearson":
        f = _G.get("pearson") or _G.get("correlation") or _G.get("pearson_r")
        if f is None:
            raise RuntimeError("no pearson() defined")
        return round(float(f(list(hours), list(scores))), 6)
    if probe == "strength":
        g = _G.get("pearson") or _G.get("correlation") or _G.get("pearson_r")
        f = _G.get("strength") or _G.get("label")
        if g is None or f is None:
            raise RuntimeError("no strength() defined")
        return str(f(g(list(hours), list(scores)))).strip().lower()
    raise RuntimeError("unknown probe " + str(probe))
'''

_ADAPT_M4 = '''
def _hidden_entry(digits):
    f = (_G.get("letter_combinations") or _G.get("letterCombinations")
         or _G.get("combinations"))
    if f is None:
        raise RuntimeError("no letter_combinations() defined")
    return list(f(digits))
'''

_ADAPT_H5 = '''
def _hidden_entry(s, p):
    f = _G.get("is_match") or _G.get("isMatch") or _G.get("match")
    if f is None:
        raise RuntimeError("no is_match() defined")
    return bool(f(s, p))
'''

_ADAPT_H7 = '''
def _hidden_entry(words, width):
    f = _G.get("fullJustify") or _G.get("full_justify") or _G.get("justify")
    if f is None:
        raise RuntimeError("no fullJustify() defined")
    return list(f(list(words), width))
'''


_PUZZLE = [
    ["5", "3", ".", ".", "7", ".", ".", ".", "."],
    ["6", ".", ".", "1", "9", "5", ".", ".", "."],
    [".", "9", "8", ".", ".", ".", ".", "6", "."],
    ["8", ".", ".", ".", "6", ".", ".", ".", "3"],
    ["4", ".", ".", "8", ".", "3", ".", ".", "1"],
    ["7", ".", ".", ".", "2", ".", ".", ".", "6"],
    [".", "6", ".", ".", ".", ".", "2", "8", "."],
    [".", ".", ".", "4", "1", "9", ".", ".", "5"],
    [".", ".", ".", ".", "8", ".", ".", "7", "9"],
]
_SOLVED = [
    ["5", "3", "4", "6", "7", "8", "9", "1", "2"],
    ["6", "7", "2", "1", "9", "5", "3", "4", "8"],
    ["1", "9", "8", "3", "4", "2", "5", "6", "7"],
    ["8", "5", "9", "7", "6", "1", "4", "2", "3"],
    ["4", "2", "6", "8", "5", "3", "7", "9", "1"],
    ["7", "1", "3", "9", "2", "4", "8", "5", "6"],
    ["9", "6", "1", "5", "3", "7", "2", "8", "4"],
    ["2", "8", "7", "4", "1", "9", "6", "3", "5"],
    ["3", "4", "5", "2", "8", "6", "1", "7", "9"],
]
_UNSOLVABLE = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "."],
    [".", ".", ".", ".", ".", ".", ".", ".", "9"],
] + [["."] * 9 for _ in range(7)]
_SPARSE = [["."] * 9 for _ in range(9)]
_SPARSE[0][0] = "1"

TASKS: dict[str, StudyTask] = {
    "M4": StudyTask("M4", "Phone Keypad Combination Generator",
                    "_hidden_entry", (
        (("2",), ["a", "b", "c"]),
        (("7",), ["p", "q", "r", "s"]),
        (("9",), ["w", "x", "y", "z"]),
        (("",), []),
        (("79",), ["pw", "px", "py", "pz", "qw", "qx", "qy", "qz",
                   "rw", "rx", "ry", "rz", "sw", "sx", "sy", "sz"]),
        (("222",), ["aaa", "aab", "aac", "aba", "abb", "abc", "aca", "acb", "acc",
                    "baa", "bab", "bac", "bba", "bbb", "bbc", "bca", "bcb", "bcc",
                    "caa", "cab", "cac", "cba", "cbb", "cbc", "cca", "ccb", "ccc"]),
    ), compare=_sorted_lists, adapter=_ADAPT_M4),

    "M5": StudyTask("M5", "Covariance and Pearson Correlation",
                    "_hidden_entry", (
        (("summarise", [1, 2, 3, 4, 5], [10, 20, 30, 40, 50]), [5, 3.0, 30.0]),
        (("summarise", [2, 4, 6, 8, 5, 7, 3, 9, 1, 6],
          [55, 70, 80, 92, 74, 85, 60, 95, 45, 78]), [10, 5.1, 73.4]),
        (("covariance", [1, 2, 3, 4, 5], [10, 20, 30, 40, 50]), 20.0),
        (("covariance", [1, 2, 3], [3, 2, 1]), -0.666667),
        (("pearson", [1, 2, 3, 4, 5], [10, 20, 30, 40, 50]), 1.0),
        (("pearson", [1, 2, 3, 4, 5], [50, 40, 30, 20, 10]), -1.0),
        (("pearson", [2, 4, 6, 8, 5, 7, 3, 9, 1, 6],
          [55, 70, 80, 92, 74, 85, 60, 95, 45, 78]), 0.986197),
        (("strength", [1, 2, 3, 4, 5], [10, 20, 30, 40, 50]), "strong"),
    ), compare=_approx, adapter=_ADAPT_M5,
       policy_sensitive=frozenset({3, 7}),
       policy_note=("case 3 is the population/sample divisor decision (n against "
                    "n-1), which the brief leaves to the group; case 7 is the word "
                    "the group chose for a correlation above 0.7. Score both "
                    "against what the group wrote down, not against this key")),

    "H3": StudyTask("H3", "Merge K Sorted Lists", "_hidden_entry", (
        (([[1, 4, 5], [1, 3, 4], [2, 6]],), [1, 1, 2, 3, 4, 4, 5, 6]),
        (([],), []),
        (([[]],), []),
        (([[], [1]],), [1]),
        (([[1], []],), [1]),
        (([[-3], [-2, -1]],), [-3, -2, -1]),
        (([[5], [1], [3], [2], [4]],), [1, 2, 3, 4, 5]),
        (([[1, 1, 1], [1, 1], [1]],), [1, 1, 1, 1, 1, 1]),
        (([[1, 2, 3]],), [1, 2, 3]),
    ), adapter=_ADAPT_H3),

    "H4": StudyTask("H4", "Sudoku Solver", "_hidden_entry", (
        ((_PUZZLE,), "VALID"),
        ((_SOLVED,), "VALID"),
        ((_SPARSE,), "VALID"),
        ((_UNSOLVABLE,), "UNSOLVABLE"),
    ), adapter=_ADAPT_H4),

    "H5": StudyTask("H5", "Wildcard Matching", "_hidden_entry", (
        ((("", "*")), True), ((("", "")), True), ((("", "?")), False),
        ((("aa", "a")), False), ((("aa", "*")), True), ((("cb", "?a")), False),
        ((("adceb", "*a*b")), True), ((("acdcb", "a*c?b")), False),
        ((("abcabczzzde", "*abc???de*")), True), ((("aaaa", "***a")), True),
        ((("", "***")), True), ((("mississippi", "m??*ss*?i*pi")), False),
    ), adapter=_ADAPT_H5),

    "H6": StudyTask("H6", "N-Queens", "_hidden_entry", (
        (("found", 1), 1), (("found", 2), 0), (("found", 3), 0),
        (("found", 4), 2), (("found", 5), 10), (("found", 6), 4),
        (("junk", 4), 0), (("junk", 5), 0), (("junk", 6), 0),
    ), adapter=_ADAPT_H6),

    "H7": StudyTask("H7", "Text Justification", "_hidden_entry", (
        ((["This", "is", "an", "example", "of", "text", "justification."], 16),
         ["This    is    an", "example  of text", "justification.  "]),
        ((["What", "must", "be", "acknowledgment", "shall", "be"], 16),
         ["What   must   be", "acknowledgment  ", "shall be        "]),
        ((["Science", "is", "what", "we", "understand", "well", "enough", "to",
           "explain", "to", "a", "computer.", "Art", "is", "everything", "else",
           "we", "do"], 20),
         ["Science  is  what we", "understand      well", "enough to explain to",
          "a  computer.  Art is", "everything  else  we", "do                  "]),
        ((["a"], 1), ["a"]),
        ((["a", "b", "c", "d", "e"], 1), ["a", "b", "c", "d", "e"]),
        ((["ab", "cd", "ab", "cd"], 7), ["ab   cd", "ab cd  "]),
        ((["Listen", "to", "many,", "speak", "to", "a", "few."], 6),
         ["Listen", "to    ", "many, ", "speak ", "to   a", "few.  "]),
    ), adapter=_ADAPT_H7),

    "E6": StudyTask("E6", "Vehicle Class with Instance Attributes",
                    "_hidden_entry", (
        (("attributes_are_per_instance",), [240, 180, 18, 25]),
        (("service_log_is_per_instance",), [1, 0]),
        (("log_survives_a_third_vehicle",), [2, 1, 0]),
        (("describe_is_a_string",), True),
        (("bus_overrides_max_speed",), 100),
        (("bus_is_a_vehicle",), True),
        (("bus_log_is_its_own",), [1, 0]),
        (("fleet_average_and_fastest",), [24.333333, 240]),
        (("fleet_of_one",), [12.0, 150]),
        (("empty_fleet_does_not_crash",), ["average_mileage", "fastest_speed"]),
    ), compare=_approx, adapter=_ADAPT_E6),
}


def build_script(code: str, task: StudyTask) -> str:
    """The group's code, exec-ed defensively, then the adapter, then the cases."""
    payload = json.dumps([list(args) for args, _expected in task.cases])
    src = json.dumps(code)
    return (
        "import json as _json, sys as _sys\n"
        "_sys.setrecursionlimit(20000)\n"
        f"_SRC = _json.loads({src!r})\n"
        "_G = {'__name__': '__group__', '__builtins__': __builtins__}\n"
        "_load_error = ''\n"
        "try:\n"
        "    exec(compile(_SRC, 'group_code.py', 'exec'), _G)\n"
        "except BaseException as _e:\n"
        "    _load_error = type(_e).__name__ + ': ' + str(_e)[:200]\n"
        f"{task.adapter}\n"
        f"_cases = _json.loads({payload!r})\n"
        "_out = []\n"
        "for _args in _cases:\n"
        "    try:\n"
        f"        _out.append({{'ok': True, 'value': {task.entry}(*_args)}})\n"
        "    except BaseException as _exc:\n"
        "        _out.append({'ok': False, 'error': type(_exc).__name__ + ': ' "
        "+ str(_exc)[:200]})\n"
        f"print('{_LOAD_MARKER}' + _json.dumps(_load_error))\n"
        f"print('{_MARKER}' + _json.dumps(_out, default=str))\n"
    )


def parse_load_error(stdout: str) -> str:
    for line in reversed((stdout or "").splitlines()):
        if line.startswith(_LOAD_MARKER):
            try:
                return json.loads(line[len(_LOAD_MARKER):])
            except json.JSONDecodeError:
                return ""
    return ""


def run_study_hidden_tests(code: str, task_id: str, *, sandbox,
                           timeout_s: float | None = None) -> HiddenTestReport:
    """Score one session's final code, from either task bank."""
    tid = (task_id or "").upper()
    task = TASKS.get(tid)
    if task is None:
        bank = BANK_TASKS.get(tid)
        if bank is None:
            raise ValueError(f"unknown task id: {task_id!r}")
        task = StudyTask(
            bank.id, bank.name, "_hidden_entry", bank.cases,
            compare=bank.compare,
            adapter=(f"def _hidden_entry(*a):\n"
                     f"    f = _G.get({bank.entry!r})\n"
                     f"    if f is None:\n"
                     f"        raise RuntimeError('no {bank.entry}() defined')\n"
                     f"    return f(*a)\n"),
            policy_sensitive=bank.policy_sensitive,
            policy_note=bank.policy_note)
    if not (code or "").strip():
        return score(task, None, crash="the session has no final code")
    result = sandbox.run(build_script(code, task), timeout_s=timeout_s, language="python")
    results = parse_output(result.stdout)
    crash = ""
    if results is None:
        detail = (result.stderr or "").strip().splitlines()
        crash = detail[-1] if detail else "no output from the harness"
        if result.timed_out:
            crash = "timed out"
    report = score(task, results, crash=crash)
    return report


def task_for(task_id: str):
    """The task object for an id from either bank, or None."""
    tid = (task_id or "").upper()
    return TASKS.get(tid) or BANK_TASKS.get(tid)
