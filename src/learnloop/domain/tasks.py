"""Sample introductory-Python tasks for the Socratic tutor.

Each task ships a deliberately BUGGY starter so the tutor has something real to
work with from the first turn. ``tests`` (optional) is appended after the
learner's code when running, so the tutor sees pass/fail output as ground truth.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Task:
    id: str
    title: str
    statement: str
    starter_code: str
    tests: str = ""  # appended after the learner's code when running


FACTORIAL = Task(
    id="factorial",
    title="Factorial",
    statement=(
        "Write a function factorial(n) that returns n! (the product of 1..n).\n"
        "factorial(0) should return 1, and factorial(5) should return 120."
    ),
    starter_code=(
        "def factorial(n):\n"
        "    result = 0\n"  
        "    for i in range(1, n + 1):\n"
        "        result = result * i\n"
        "    return result\n"
    ),
    tests=(
        "assert factorial(0) == 1, f'factorial(0) -> {factorial(0)}, expected 1'\n"
        "assert factorial(5) == 120, f'factorial(5) -> {factorial(5)}, expected 120'\n"
        "print('all tests passed')\n"
    ),
)

COUNT_VOWELS = Task(
    id="count_vowels",
    title="Count vowels",
    statement=(
        "Write a function count_vowels(s) that returns how many vowels "
        "(a, e, i, o, u) are in the string s.\nCounting should be case-insensitive."
    ),
    starter_code=(
        "def count_vowels(s):\n"
        "    count = 0\n"
        "    for ch in s:\n"
        "        if ch in 'aeiou':\n" 
        "            count += 1\n"
        "    return count\n"
    ),
    tests=(
        "assert count_vowels('hello') == 2, f\"count_vowels('hello') -> {count_vowels('hello')}\"\n"
        "assert count_vowels('AEIOU') == 5, f\"count_vowels('AEIOU') -> {count_vowels('AEIOU')}\"\n"
        "print('all tests passed')\n"
    ),
)

TASKS: dict[str, Task] = {t.id: t for t in (FACTORIAL, COUNT_VOWELS)}
