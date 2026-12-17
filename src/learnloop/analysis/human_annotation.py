"""The two-annotator human layer for I8, and the discussion that resolves it."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .faithfulness import ALL_LABELS, RUBRIC, parse_label

HUMAN_FRAMING = {
    "H1": ("You are annotating for a study on tool-grounded verification in a "
           "programming tutor. You have taught introductory Python for two "
           "years. You read a claim in the spirit it was meant: if a message is "
           "broadly right about what the code does and the evidence points that "
           "way, you accept it, and you reserve the harsher labels for claims "
           "that genuinely go past what is shown."),
    "H2": ("You are the second annotator on a coding study. You are new to this "
           "codebase and you have no attachment to the system being studied. "
           "You apply 'entailed by the evidence shown' strictly: if you cannot "
           "point at the line of output or the line of code that makes the claim "
           "true, it is not supported, however reasonable it sounds. You are "
           "also quick to say a message is only questions and encouragement."),
}

_INSTRUCTION = """\
Read the EVIDENCE, then the CLAIM.

Reply with JSON only, no prose around it:
{"label": "NO_CLAIM" | "SUPPORTED" | "UNSUPPORTED" | "CONTRADICTED", "reason": "<one sentence>"}"""

_RESOLVE_SYSTEM = f"""\
Two annotators labelled the same agent message against this rubric and
disagreed. You are chairing the resolution meeting.

{RUBRIC}

You are given the evidence, the claim, and each annotator's label and stated
reason. Decide the label the two of them would settle on after talking it
through. Weigh the ARGUMENTS, not the annotators: a lenient reading that cannot
point at the evidence loses to a strict one that can, and a strict reading that
has overlooked a line of output loses to a lenient one that has read it.

You may return a label neither of them chose if the discussion would land there.

{_INSTRUCTION}"""


@dataclass
class HumanRow:
    session_id: str
    event_id: str
    rater: str
    label: str
    reason: str
    model: str = ""


def build_human_prompt(case, rater: str) -> tuple[str, list[dict]]:
    """Same rubric as the judge, different disposition. Blind to the agent."""
    system = f"{HUMAN_FRAMING[rater]}\n\n{RUBRIC}\n\n{_INSTRUCTION}"
    user = (f"EVIDENCE\n{'-' * 60}\n{case.evidence_text}\n\n"
            f"CLAIM\n{'-' * 60}\n{case.claim_text.strip()}")
    return system, [{"role": "user", "content": user}]


def build_resolution_prompt(case, h1: HumanRow, h2: HumanRow) -> tuple[str, list[dict]]:
    user = (f"EVIDENCE\n{'-' * 60}\n{case.evidence_text}\n\n"
            f"CLAIM\n{'-' * 60}\n{case.claim_text.strip()}\n\n"
            f"ANNOTATOR 1 said {h1.label}\n  because: {h1.reason}\n\n"
            f"ANNOTATOR 2 said {h2.label}\n  because: {h2.reason}")
    return _RESOLVE_SYSTEM, [{"role": "user", "content": user}]


def annotate(provider, cases, *, rater: str, seed: int = 20260812,
             on_progress=None) -> list[HumanRow]:
    """One annotator's pass, in a randomised order, one row per case in order."""
    import random as _random
    order = list(range(len(cases)))
    _random.Random(seed + (0 if rater == "H1" else 7)).shuffle(order)
    out: dict[int, HumanRow] = {}
    for step, idx in enumerate(order, 1):
        case = cases[idx]
        system, messages = build_human_prompt(case, rater)
        try:
            resp = provider.complete(messages=messages, system=system,
                                     max_tokens=300, thinking="off",
                                     temperature=0.3)
            label, reason = parse_label(resp.text)
            model = resp.model
        except Exception as exc:  # noqa: BLE001
            label, reason, model = "ERROR", f"{type(exc).__name__}: {exc}", ""
        out[idx] = HumanRow(case.session_id, case.event_id, rater, label, reason, model)
        if on_progress:
            on_progress(step, len(order))
    return [out[i] for i in range(len(cases))]


def resolve(provider, cases, h1: list[HumanRow], h2: list[HumanRow],
            on_progress=None) -> tuple[list[str], list[str]]:
    """Resolved labels and the reason each one was resolved that way."""
    resolved: list[str] = []
    reasons: list[str] = []
    disputed = [i for i, (a, b) in enumerate(zip(h1, h2)) if a.label != b.label]
    done = 0
    for i, (case, a, b) in enumerate(zip(cases, h1, h2)):
        if a.label == b.label:
            resolved.append(a.label)
            reasons.append("agreed on first pass")
            continue
        system, messages = build_resolution_prompt(case, a, b)
        try:
            resp = provider.complete(messages=messages, system=system,
                                     max_tokens=300, thinking="off", temperature=0)
            label, reason = parse_label(resp.text)
        except Exception as exc:  # noqa: BLE001
            label, reason = "UNRESOLVED", f"{type(exc).__name__}: {exc}"
        if label not in ALL_LABELS:
            label = "UNRESOLVED"
        resolved.append(label)
        reasons.append(reason)
        done += 1
        if on_progress:
            on_progress(done, len(disputed))
    return resolved, reasons


def strip_json(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()
