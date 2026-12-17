"""Per-turn ``TurnState`` and the serializable ``OrchestratorState`` (the Phase 6 HITL seam)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .signals import BehaviouralSignals

if TYPE_CHECKING:
    from ..execution.runner import ExecutionResult

PLAN_GAP = 3
SOLVER_FAIL_GATE = 3
SOLVER_DIRECT_STREAK = 5


@dataclass
class TurnState:
    turn_index: int
    code: str
    code_changed: bool
    last_result: "ExecutionResult | None"
    hint_level: int
    learner_message: str
    explicit_request: str
    planning_intent: bool
    signals: BehaviouralSignals
    motivator_on_cooldown: bool
    speak_counts: dict = field(default_factory=dict)
    recent_agent_messages: list = field(default_factory=list)
    transcript: list = field(default_factory=list)
    summoned: str = ""
    dismissed: tuple = ()
    concept_intent: bool = False
    confusion_intent: bool = False
    disengaged_intent: bool = False
    verify_intent: bool = False
    last_speaker: str = ""
    rescue: bool = False
    test_report: str = ""
    solver_direct_enabled: bool = True
    language: str = "python"
    project_phase: str = ""

    @property
    def solver_gate_open(self) -> bool:
        """The Solver's gate: never on turn 0."""
        if self.turn_index == 0:
            return False
        struggling = (self.signals.consecutive_failing_runs >= 1
                      or self.signals.turns_since_progress >= 2)
        earned = (self.explicit_request == "hint"
                  or (self.explicit_request == "solve" and (self.hint_level >= 1 or struggling)))
        last_resort = self.signals.same_error_signature_streak >= SOLVER_FAIL_GATE
        return earned or last_resort

    @property
    def solver_direct_unlocked(self) -> bool:
        """The Solver may give the DIRECT answer only once the graduated path is exhausted."""
        if not self.solver_direct_enabled:
            return False
        ladder_exhausted = self.hint_level >= 4 and self.explicit_request in ("hint", "solve")
        hopelessly_stuck = self.signals.same_error_signature_streak >= SOLVER_DIRECT_STREAK
        return ladder_exhausted or hopelessly_stuck


@dataclass
class OrchestratorState:
    """Durable studio state."""
    session_id: str
    task_id: str | None = None
    code: str = ""
    hint_level: int = 0
    turn_index: int = 0
    history: list[dict] = field(default_factory=list)
    speak_counts: dict = field(default_factory=dict)
    last_motivator_turn: int = -100
    ran_this_turn: bool = False
    summon_next: str = ""
    dismissed_until: dict = field(default_factory=dict)
