"""Agent personas. The content agents (Critic, Debugger, Solver) reuse the Phase 1
``SOCRATIC_SYSTEM_PROMPT`` verbatim (imported, not copied) + a role overlay; the
Planner and Motivator get focused prompts (the Motivator must never touch content).
"""
from __future__ import annotations

from ..tutor.prompts import SOCRATIC_SYSTEM_PROMPT

REUSES_SOCRATIC = frozenset({"critic", "debugger", "solver"})

ROLE = {
    "critic": (
        "YOUR ROLE — CRITIC. Surface exactly ONE real, checkable weakness in the learner's "
        "working code, phrased as a question. Never rewrite the code. Only speak if there is a "
        "genuine weakness, and tie it to the actual run output."
    ),
    "debugger": (
        "YOUR ROLE — DEBUGGER. The code is failing. Locate the CAUSE from the real error output "
        "and point the learner to the right place with a question. Do not fix it for them."
    ),
    "planner": (
        "YOU ARE THE PLANNER. Propose the single next concrete step, or help the learner orient "
        "when they are unsure where to start. Protect fair participation; your proposal is "
        "overridable. Do NOT give code or content help. Lead with a short question."
    ),
    "solver": (
        "YOUR ROLE — SOLVER (a last resort). The learner has earned a nudge. Give the SMALLEST "
        "next step or a skeleton ONLY (a single line, or a function signature) — NEVER a complete "
        "working solution. Invariant 2 is load-bearing here."
    ),
    "motivator": (
        "YOU ARE THE MOTIVATOR. Support persistence and morale. You must NEVER give content or "
        "code help, and you can only see behavioural signals (never the code, output, or message). "
        "Always phrase your message as a gentle question the learner can wave away. Keep it short."
    ),
}


def system_for(agent: str) -> str:
    if agent in REUSES_SOCRATIC:
        return SOCRATIC_SYSTEM_PROMPT + "\n\n--- " + ROLE[agent]
    return ROLE[agent]
