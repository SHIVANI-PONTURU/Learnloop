"""Fault localisation: which skill a FAILING run is actually evidence about."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .coevolution import SKILL_AREAS

_LEARNER_FILES = ("<stdin>", "<string>", "main.py")

_FRAME = re.compile(r'File "([^"]*)", line (\d+)')
_EXC = re.compile(r"^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Interrupt))\b", re.M)

_STR_METHODS = frozenset("""
split rsplit splitlines join strip lstrip rstrip upper lower title capitalize
casefold replace startswith endswith find rfind index count format format_map
encode zfill ljust rjust center partition isdigit isalpha isalnum isspace
""".split())
_CONTAINER_METHODS = frozenset("""
append extend insert remove pop clear sort reverse keys values items get
update setdefault add discard union intersection difference copy
""".split())


@dataclass(frozen=True)
class Fault:
    """What a failing run is evidence against, and how sure we are of that."""

    error_type: str = ""
    line: int | None = None
    line_text: str = ""
    concepts: tuple[str, ...] = ()
    localised: bool = False
    in_test_block: bool = False
    reason: str = ""

    def payload(self) -> dict:
        """The ``fault_localised`` trace event body."""
        return {
            "status": "failed",
            "error_type": self.error_type,
            "line": self.line,
            "line_text": self.line_text,
            "concepts_involved": list(self.concepts),
            "localised": self.localised,
            "in_test_block": self.in_test_block,
            "reason": self.reason,
        }


def _exception_type(stderr: str) -> str:
    """Last exception name in the traceback (the one that actually propagated)."""
    matches = _EXC.findall(stderr or "")
    return matches[-1] if matches else ""


def _deepest_learner_frame(stderr: str) -> tuple[str, int] | None:
    """The innermost traceback frame that belongs to the learner's own script."""
    for fname, lineno in reversed(_FRAME.findall(stderr or "")):
        base = fname.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        if fname in _LEARNER_FILES or base in _LEARNER_FILES:
            try:
                return fname, int(lineno)
            except ValueError:
                return None
    return None


def _attribute_concepts(stderr: str) -> tuple[tuple[str, ...], str]:
    m = re.search(r"has no attribute '([A-Za-z_][A-Za-z0-9_]*)'", stderr or "")
    attr = m.group(1) if m else ""
    if attr in _STR_METHODS:
        return ("strings",), f"a string method ({attr}) was called on something that is not text"
    if attr in _CONTAINER_METHODS:
        return ("data_structures",), f"a container method ({attr}) was called on the wrong type"
    return (), "the attribute does not identify a tracked skill area"


def _type_error_concepts(stderr: str) -> tuple[tuple[str, ...], str]:
    msg = (stderr or "").lower()
    if "not subscriptable" in msg:
        return ("data_structures",), "indexing something that is not a container"
    if "not iterable" in msg:
        return ("loops", "data_structures"), "looping over something that is not a sequence"
    if "argument" in msg:
        return ("functions",), "the call did not match the function's parameters"
    if "not callable" in msg:
        return ("functions",), "calling something that is not a function"
    if "unsupported operand" in msg or "can only concatenate" in msg:
        return ("strings",), "mixing text and numbers in one operation"
    return (), "the TypeError message does not identify a tracked skill area"


def _value_error_concepts(stderr: str) -> tuple[tuple[str, ...], str]:
    msg = (stderr or "").lower()
    if "invalid literal" in msg:
        return ("strings",), "converting text that is not in the expected format"
    if "unpack" in msg:
        return ("data_structures",), "unpacking a sequence of the wrong length"
    return (), "the ValueError message does not identify a tracked skill area"


_TABLE: dict[str, tuple[tuple[str, ...], str]] = {
    "IndexError": (("data_structures", "loops"), "an index outside the sequence, usually a loop bound"),
    "KeyError": (("data_structures",), "a key that is not in the mapping"),
    "UnboundLocalError": (("functions",), "a local name used before it was assigned"),
    "RecursionError": (("functions",), "recursion that never reaches its base case"),
    "ZeroDivisionError": (("conditionals",), "a division that was not guarded against zero"),
    "StopIteration": (("loops",), "an iterator exhausted before the loop expected it"),
    "NameError": ((), "a misspelled or undefined name, which is not a tracked skill area"),
    "ModuleNotFoundError": ((), "a missing import, which is not a tracked skill area"),
    "ImportError": ((), "a missing import, which is not a tracked skill area"),
    "SyntaxError": ((), "a syntax slip, which is not one of the tracked skill areas"),
    "IndentationError": ((), "a syntax slip, which is not one of the tracked skill areas"),
    "TabError": ((), "a syntax slip, which is not one of the tracked skill areas"),
    "OverflowError": ((), "an arithmetic range problem, which is not a tracked skill area"),
    "MemoryError": ((), "a resource limit, which is not a tracked skill area"),
}

_BY_MESSAGE = {
    "AttributeError": _attribute_concepts,
    "TypeError": _type_error_concepts,
    "ValueError": _value_error_concepts,
}

_UNLOCALISABLE = {
    "AssertionError": "the code ran and returned the wrong answer, which does not "
                      "single out a concept",
}


def localise_fault(script: str, stderr: str, *, timed_out: bool = False,
                   learner_lines: int | None = None) -> Fault:
    """Work out which skill areas a failing run is evidence against."""
    if timed_out:
        return Fault(error_type="Timeout", concepts=("loops",), localised=True,
                     reason="the program never finished, which at this level means a loop "
                            "that does not terminate")

    lines = (script or "").splitlines()
    exc = _exception_type(stderr)
    frame = _deepest_learner_frame(stderr)
    line_no = frame[1] if frame else None
    line_text = ""
    if line_no is not None and 1 <= line_no <= len(lines):
        line_text = lines[line_no - 1].strip()
    in_tests = bool(learner_lines is not None and line_no is not None and line_no > learner_lines)

    if not exc:
        return Fault(line=line_no, line_text=line_text, in_test_block=in_tests,
                     reason="the run failed with no exception to read, so no skill can be blamed")

    if exc in _UNLOCALISABLE:
        return Fault(error_type=exc, line=line_no, line_text=line_text,
                     in_test_block=in_tests, reason=_UNLOCALISABLE[exc])

    if exc in _BY_MESSAGE:
        concepts, why = _BY_MESSAGE[exc](stderr)
    elif exc in _TABLE:
        concepts, why = _TABLE[exc]
    else:
        return Fault(error_type=exc, line=line_no, line_text=line_text,
                     in_test_block=in_tests,
                     reason=f"{exc} is not in the fault table, so no skill is blamed for it")

    concepts = tuple(c for c in concepts if c in SKILL_AREAS)
    if in_tests:
        why += " (raised inside the task's own test code)"
    return Fault(error_type=exc, line=line_no, line_text=line_text,
                 concepts=concepts, localised=bool(concepts),
                 in_test_block=in_tests, reason=why)
