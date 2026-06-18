"""Mechanical guard on Solver output — don't trust the prompt alone.

Rejects a Solver draft that looks like a complete working solution (a multi-line
function with a body), so an over-complete draft is suppressed BEFORE arbitration
even if the model ignored invariant 2.

Robust to formatting the model might use to slip a full solution past the guard:
CRLF line endings (common in real LLM output), ``py``/``python3`` fence labels, and
UNFENCED code dumped straight into prose.
"""
from __future__ import annotations

import re

# A legitimate Solver scaffold is a line or two (a signature, a single corrected
# line). A complete function with a body + return runs to 4+ lines, so anything
# longer than this with both `def` and `return` is treated as an over-complete dump.
_MAX_SCAFFOLD_LINES = 3
_FENCE = re.compile(r"```[ \t]*\w*[ \t]*\n(.*?)```", re.DOTALL)


def _looks_like_code(line: str) -> bool:
    return line[:1] in (" ", "\t") or line.lstrip().startswith(("def ", "return", "class ", "for ", "while ", "if "))


def is_overcomplete(draft: str, *, max_lines: int = _MAX_SCAFFOLD_LINES) -> bool:
    text = (draft or "").replace("\r\n", "\n").replace("\r", "\n")

    candidates = list(_FENCE.findall(text))
    # Unfenced fallback: keep only code-looking lines (indented or starting with a
    # keyword) so prose mentioning "def"/"return" can't trigger a false positive.
    candidates.append("\n".join(ln for ln in text.splitlines() if ln.strip() and _looks_like_code(ln)))

    for block in candidates:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) > max_lines and any("def " in ln for ln in lines) and any("return" in ln for ln in lines):
            return True
    return False
