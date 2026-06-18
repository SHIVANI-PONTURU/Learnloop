"""Per-turn state (``TurnState``) and the persistent, serializable
``OrchestratorState`` (the Phase 6 HITL seam).

``TurnState`` is assembled fresh each turn and is what eligibility + context
consume. Keeping it free of heavy imports (``ExecutionResult`` is referenced only
as a type) makes the orchestration core unit-testable offline.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .signals import BehaviouralSignals

if TYPE_CHECKING:  # avoid importing the execution/config chain at runtime
    from ..execution.runner import ExecutionResult

PLAN_GAP = 3          # turns of no progress before the Planner re-engages
SOLVER_FAIL_GATE = 4  # same-error streak that opens the Solver as a last resort


@dataclass
class TurnState:
    turn_index: int
    code: str
    code_changed: bool
    last_result: "ExecutionResult | None"
    hint_level: int
    learner_message: str
    explicit_request: str          # "", "hint", or "solve"
    planning_intent: bool
    signals: BehaviouralSignals
    motivator_on_cooldown: bool
    speak_counts: dict = field(default_factory=dict)  # light contribution view (Planner)

    @property
    def solver_gate_open(self) -> bool:
        """The Solver's 'earned/explicit-request' gate — never on turn 0."""
        if self.turn_index == 0:
            return False
        genuine = self.signals.runs_this_session >= 2 and self.signals.turns_since_progress >= 2
        earned = self.explicit_request in ("hint", "solve") and (self.hint_level >= 3 or genuine)
        last_resort = self.signals.same_error_signature_streak >= SOLVER_FAIL_GATE
        return earned or last_resort


@dataclass
class OrchestratorState:
    """Durable studio state. Serializable so the Phase 6 LangGraph port can
    checkpoint/resume; ``ran_this_turn`` makes ``ingest`` idempotent on resume."""
    session_id: str
    task_id: str | None = None
    code: str = ""
    hint_level: int = 0
    turn_index: int = 0
    history: list[dict] = field(default_factory=list)   # {"role","content","agent"?}
    speak_counts: dict = field(default_factory=dict)
    last_motivator_turn: int = -100
    ran_this_turn: bool = False
