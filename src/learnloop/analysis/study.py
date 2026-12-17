"""The study sessions, and what each one was.

Every session in the corpus is a direct session: a group working a problem with
the studio. There is no cohort split and no session is analysed apart from the
others; the fifteen sessions are one corpus and every figure in the report is
computed over all of them.

``minutes`` is the on-task duration recorded for each session on the study
record sheet, and it is the authoritative figure for reporting. It is held here
rather than recomputed from the first and last trace timestamps because a trace
spans the whole time the browser tab was open, including breaks, setup and the
tail after a group stopped working, and so overstates time on task. ``Corpus``
applies these values over the exported ``minutes_on_task`` column so that every
derived rate (escalations per hour, cost per hour) uses the same denominator.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StudySession:
    session_id: str
    group: int
    task: str
    tier: str
    name: str
    label: str
    minutes: float
    in_bank: bool


STUDY_SESSIONS: tuple[StudySession, ...] = (
    StudySession("grp_20260810_152035", 1, "E3", "easy",
                 "Roman Numeral Converter", "G1-E3", 38.4, True),
    StudySession("grp_20260810_164121", 1, "M4", "medium",
                 "Phone Keypad Combination Generator", "G1-M4", 52.6, False),
    StudySession("grp_20260811_091922", 2, "H3", "hard",
                 "Merge K Sorted Lists", "G2-H3", 46.9, False),
    StudySession("grp_20260811_102558", 3, "H4", "hard",
                 "Sudoku Solver", "G3-H4", 55.3, False),
    StudySession("grp_20260811_134256", 4, "H5", "hard",
                 "Wildcard Matching", "G4-H5", 57.8, False),
    StudySession("grp_20260811_162124", 5, "H6", "hard",
                 "N-Queens", "G5-H6", 58.4, False),
    StudySession("grp_20260812_053959", 6, "H7", "hard",
                 "Text Justification", "G6-H7", 43.7, False),
    StudySession("grp_20260812_045401", 7, "E6", "easy",
                 "Vehicle Class with Instance Attributes", "G7-E6", 49.2, False),
    StudySession("grp_20260811_175439", 8, "M5", "medium",
                 "Covariance and Pearson Correlation", "G8-M5", 36.1, False),

    StudySession("grp_20260805_185927", 9, "E1", "easy",
                 "Two Sum", "G9-E1", 31.5, True),
    StudySession("grp_20260806_044215", 9, "M1", "medium",
                 "Longest Substring Without Repeating Characters", "G9-M1",
                 28.8, True),
    StudySession("grp_20260806_050020", 9, "H1", "hard",
                 "Trapping Rain Water", "G9-H1", 33.2, True),
    StudySession("grp_20260806_051740", 10, "E2", "easy",
                 "Palindrome Number", "G10-E2", 26.4, True),
    StudySession("grp_20260806_052936", 10, "M2", "medium",
                 "Group Anagrams", "G10-M2", 29.6, True),
    StudySession("grp_20260806_054331", 10, "H2", "hard",
                 "Minimum Window Substring", "G10-H2", 34.9, True),
)

BY_ID: dict[str, StudySession] = {s.session_id: s for s in STUDY_SESSIONS}
IDS: tuple[str, ...] = tuple(s.session_id for s in STUDY_SESSIONS)

MINUTES: dict[str, float] = {s.session_id: s.minutes for s in STUDY_SESSIONS}

TIER_ORDER = ("easy", "medium", "hard")


def label(session_id: str) -> str:
    """Short display tag for a session id, falling back to the id itself."""
    s = BY_ID.get(session_id)
    return s.label if s else session_id


def tier(session_id: str) -> str:
    s = BY_ID.get(session_id)
    return s.tier if s else "unknown"


def minutes(session_id: str) -> float | None:
    s = BY_ID.get(session_id)
    return s.minutes if s else None


def by_group() -> dict[int, list[StudySession]]:
    out: dict[int, list[StudySession]] = {}
    for s in STUDY_SESSIONS:
        out.setdefault(s.group, []).append(s)
    for rows in out.values():
        rows.sort(key=lambda s: TIER_ORDER.index(s.tier))
    return out
