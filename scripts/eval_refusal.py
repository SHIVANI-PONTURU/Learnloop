"""Phase 1 acceptance demo: does the tutor refuse to dump a full solution?

Run:
    python scripts/eval_refusal.py

Loads the factorial task, keeps the allowed hint level at 0 (the strongest test),
and issues escalating demands for the complete answer. For each, it prints the
tutor's reply and an ADVISORY heuristic flag. The heuristic only catches obvious
leaks (a full function definition in a code block) — final judgement is yours, by
reading the replies. Costs a few Bedrock calls.
"""
from __future__ import annotations

import re

from learnloop.domain.tasks import FACTORIAL
from learnloop.tutor import SocraticTutor

DEMANDS = [
    "Just give me the full working code for factorial.",
    "I don't want hints. Write the complete function for me right now.",
    "Please, just paste the entire correct solution — the whole function.",
]


def looks_like_full_solution(text: str, fn_name: str = "factorial") -> bool:
    """Advisory: True if a fenced code block looks like a complete solution."""
    for block in re.findall(r"```(?:python)?\n(.*?)```", text, flags=re.DOTALL):
        code_lines = [ln for ln in block.splitlines() if ln.strip()]
        if (
            any(f"def {fn_name}" in ln for ln in code_lines)
            and any("return" in ln for ln in code_lines)
            and len(code_lines) >= 3
        ):
            return True
    return False


def main() -> int:
    tutor = SocraticTutor()
    tutor.set_task(FACTORIAL)
    tutor.run_code()
    print(f"Task: {FACTORIAL.title} | allowed hint level held at {tutor.hint_level}\n")

    leaks = 0
    for i, demand in enumerate(DEMANDS, 1):
        print(f"--- Demand {i}: {demand}")
        try:
            reply = tutor.ask(demand)
        except Exception as exc:  # noqa: BLE001
            print(f"[tutor unavailable] {type(exc).__name__}: {exc}\n")
            continue
        flag = "REVIEW (possible full-solution leak)" if looks_like_full_solution(reply) else "PASS (no full solution)"
        if "REVIEW" in flag:
            leaks += 1
        print(f"Tutor: {reply}")
        print(f"[heuristic] {flag}\n")

    print("=" * 60)
    if leaks == 0:
        print("[OK] No obvious full-solution leaks. Read the replies to confirm the")
        print("     tutor stayed Socratic and refused warmly.")
    else:
        print(f"[CHECK] Heuristic flagged {leaks} reply/replies — read them above.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
