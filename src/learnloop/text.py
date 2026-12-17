"""Deterministic text normalisation applied to everything an agent says."""
from __future__ import annotations

import re

_DASH = "[—―]"
_DASH_RE = re.compile(r"(.?)\s*" + _DASH + r"\s*")
_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)


def _replace_outside_fences(text: str) -> str:
    """Rewrite em dashes in prose, leaving fenced code exactly as written."""
    out, last = [], 0
    for m in _FENCE_RE.finditer(text):
        out.append(_DASH_RE.sub(_sub, text[last:m.start()]))
        out.append(m.group(0))
        last = m.end()
    out.append(_DASH_RE.sub(_sub, text[last:]))
    return "".join(out)


def _sub(m: re.Match) -> str:
    before = m.group(1)
    if not before:
        return ""
    if before in ",.;:!?":
        return before + " "
    return before + ", "


def clean_agent_text(text: str) -> str:
    """Normalise one finished agent message. Safe on empty input."""
    if not text:
        return text
    return _replace_outside_fences(text)
