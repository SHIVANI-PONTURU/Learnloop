"""Per-agent context curation — an explicit, auditable choice (proposal §4.3).

The Motivator's context is content-blind BY CONSTRUCTION: its text is built from
numeric behavioural signals only and can hold no code/output/learner-text. (A test
asserts zero code tokens in the Motivator's rendered context.) Content agents reuse
the Phase 1 grounding block verbatim. Each agent's curation choice is logged via the
``context_keys`` carried on its bid.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..tutor.prompts import build_context_block
from .state import TurnState


@dataclass
class CuratedContext:
    agent: str
    text: str
    context_keys: tuple
    grounded_in: tuple  # real trace event ids (stamped by the orchestrator)


def _run_summary(state: TurnState) -> str:
    lr = state.last_result
    return lr.summary() if lr is not None else "(the code has not been run yet)"


def curate(
    agent: str,
    state: TurnState,
    *,
    task_title: str,
    task_statement: str,
    evidence_ids: tuple = (),
) -> CuratedContext:
    if agent == "motivator":
        s = state.signals
        text = (
            "BEHAVIOURAL SIGNALS ONLY (you cannot see the code, output, or message text):\n"
            f"- consecutive failing runs: {s.consecutive_failing_runs}\n"
            f"- same-error streak: {s.same_error_signature_streak}\n"
            f"- edits this session: {s.edit_churn}\n"
            f"- runs this session: {s.runs_this_session}\n"
            f"- turns since progress: {s.turns_since_progress}\n"
        )
        return CuratedContext("motivator", text, ("signals",), ())

    if agent == "planner":
        lr = state.last_result
        status = "no run yet" if lr is None else ("passing" if lr.ok else "failing")
        contrib = ", ".join(f"{k}:{v}" for k, v in sorted(state.speak_counts.items())) or "nobody yet"
        text = (
            f"Task: {task_title}\n{task_statement}\n\n"
            f"Code present: {bool(state.code.strip())} (changed this turn: {state.code_changed}); "
            f"last run: {status}. Hint level: {state.hint_level}.\n"
            f"Who has spoken so far: {contrib}.\n"
        )
        return CuratedContext("planner", text, ("task", "light_progress"), ())

    # content agents: critic, debugger, solver — full grounded context
    text = build_context_block(
        task_title=task_title,
        task_statement=task_statement,
        code=state.code or "(none yet)",
        run_summary=_run_summary(state),
        allowed_hint_level=state.hint_level,
    )
    return CuratedContext(agent, text, ("task", "code", "run_output", "hint_level"), tuple(evidence_ids))
