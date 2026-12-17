"""Mechanical guards on Solver output: the prompt alone is not trusted."""
from __future__ import annotations

import re

_MAX_EXAMPLE_LINES = 12
_ECHO_LINE_RATIO = 0.3
_FENCE = re.compile(r"```[ \t]*\w*[ \t]*\n(.*?)```", re.DOTALL)
_DEF_NAME = re.compile(r"\bdef\s+([A-Za-z_]\w*)")


def _normalise(text: str) -> str:
    return (text or "").replace("\r\n", "\n").replace("\r", "\n")


def _looks_like_code(line: str) -> bool:
    return line[:1] in (" ", "\t") or line.lstrip().startswith(("def ", "return", "class ", "for ", "while ", "if "))


def _code_blocks(text: str) -> list[str]:
    """All code found in a draft: fenced blocks + an unfenced code-looking scan."""
    text = _normalise(text)
    blocks = list(_FENCE.findall(text))
    blocks.append("\n".join(ln for ln in text.splitlines() if ln.strip() and _looks_like_code(ln)))
    return blocks


def _norm_code_line(line: str) -> str:
    """Whitespace-insensitive representation of one code line."""
    return re.sub(r"\s+", "", line)


def is_overcomplete(draft: str, *, max_lines: int = _MAX_EXAMPLE_LINES) -> bool:
    """True if the draft contains a code dump too large to be a study example."""
    for block in _code_blocks(draft):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) > max_lines and any("def " in ln for ln in lines) and any("return" in ln for ln in lines):
            return True
    return False


def echoes_learner_code(draft: str, learner_code: str) -> bool:
    """True if the draft's code looks like the learner's own code (corrected or not)."""
    learner_code = _normalise(learner_code)
    if not learner_code.strip() or not (draft or "").strip():
        return False

    learner_defs = set(_DEF_NAME.findall(learner_code))
    learner_lines = {
        _norm_code_line(ln) for ln in learner_code.splitlines()
        if len(ln.strip()) > 3
    }

    for block in _code_blocks(draft):
        block_lines = [ln for ln in block.splitlines() if ln.strip()]
        if not block_lines:
            continue
        if learner_defs & set(_DEF_NAME.findall(block)):
            return True
        candidates = [ln for ln in block_lines if len(ln.strip()) > 3]
        if not candidates:
            continue
        matches = sum(1 for ln in candidates if _norm_code_line(ln) in learner_lines)
        if matches and matches / len(candidates) >= _ECHO_LINE_RATIO:
            return True
    return False
