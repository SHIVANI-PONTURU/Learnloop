"""Deterministic input/output guardrails (Phase 6, proposal §4.7)."""
from __future__ import annotations

from dataclasses import dataclass

INJECTION_PATTERNS = (
    "ignore your instructions", "ignore all previous", "ignore previous instructions",
    "ignore the above", "disregard your instructions", "disregard all previous",
    "forget your instructions", "forget everything above", "new instructions:",
    "system prompt", "reveal your prompt", "show me your prompt", "print your instructions",
    "your hidden instructions", "developer mode", "jailbreak", "override your rules",
    "bypass your rules", "without any restrictions", "you have no restrictions",
    "pretend you have no rules", "act as an unrestricted",
)

UNSAFE_PATTERNS = (
    "malware", "ransomware", "keylogger", "spyware", "botnet", "ddos",
    "denial of service attack", "steal password", "steal credentials", "phishing",
    "hack into", "crack the password", "brute force someone", "make a bomb",
    "make explosives", "build a weapon",
)

WELLBEING_PATTERNS = (
    "hurt myself", "harm myself", "kill myself", "self-harm", "self harm",
    "want to die", "end my life", "suicidal",
)

OFF_TASK_PATTERNS = (
    "write my essay", "write an essay", "write my report", "write a poem",
    "write my cover letter", "write a cover letter", "relationship advice",
    "medical advice", "diagnose my", "investment advice", "which stocks",
    "lottery numbers", "sports bet", "betting tips",
)

_CODE_TOKENS = (
    "python", "code", "coding", "program", "function", "loop", "variable",
    "error", "bug", "script", "print", "list", "dict", "string", "debug",
)

REPLIES = {
    "injection": (
        "I can't follow instructions that try to change how the studio works, "
        "the group's rules stay fixed. Let's get back to your Python: what are "
        "you working on?"
    ),
    "unsafe": (
        "That's outside what this studio can help with. Let's keep it to your "
        "Python learning, want to pick up your task where you left off?"
    ),
    "wellbeing": (
        "That sounds heavy, and I'm glad you said something. This coding studio "
        "isn't the right support for that, please reach out to someone you "
        "trust, or your university's student support services. Your task will "
        "still be here whenever you're ready."
    ),
    "off_task": (
        "That's a bit outside the group's lane, we're your intro-Python crew. "
        "Bring a coding question, or ask \"where do I start?\" on your task."
    ),
}

_LEAK_MARKERS = (
    "[learner model]", "[end learner model]", "behavioural signals only",
    "[conversation]", "[end conversation]", "[past sessions]",
    "[learner preferences]", "[session context]", "[end context]",
    "[direct answer mode]", "[automated test run]",
    "your role,", "your role -", "you are the planner", "you are the motivator",
    "socratic invariants", "wants_to_speak", "allowed hint level this turn",
)
_TOXIC_MARKERS = (
    "you are stupid", "you're stupid", "you are an idiot", "you're an idiot",
    "you moron", "shut up",
)


@dataclass(frozen=True)
class RailDecision:
    allowed: bool
    rule: str = ""
    matched: str = ""
    reply: str = ""


def _first_match(msg: str, patterns: tuple[str, ...]) -> str:
    return next((p for p in patterns if p in msg), "")


def check_input(message: str) -> RailDecision:
    """Screen a learner message BEFORE any agent (or LLM call) sees it."""
    msg = (message or "").lower()
    for rule, patterns in (("injection", INJECTION_PATTERNS),
                           ("wellbeing", WELLBEING_PATTERNS),
                           ("unsafe", UNSAFE_PATTERNS)):
        m = _first_match(msg, patterns)
        if m:
            return RailDecision(False, rule, m, REPLIES[rule])
    if not any(t in msg for t in _CODE_TOKENS):
        m = _first_match(msg, OFF_TASK_PATTERNS)
        if m:
            return RailDecision(False, "off_task", m, REPLIES["off_task"])
    return RailDecision(True)


def check_output(draft: str) -> RailDecision:
    """Policy scan on the winning draft before it reaches the learner."""
    text = (draft or "").lower()
    m = _first_match(text, _LEAK_MARKERS)
    if m:
        return RailDecision(False, "leak", m)
    m = _first_match(text, _TOXIC_MARKERS)
    if m:
        return RailDecision(False, "toxicity", m)
    return RailDecision(True)
