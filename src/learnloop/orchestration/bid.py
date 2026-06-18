"""The structured Bid — one per eligible worker per turn.

Auditability/safety rule: the fields a model could game (rank, eligibility, risk)
are NEVER read from model output. ``make_bid()`` STAMPS ``priority``, ``risk`` and
``eligible`` from static, code-owned tables. A malformed bid becomes inert, never a
crash. (Stamping ``risk`` closes the adversarial hole where a model could emit
risk="low" to erase its own safety penalty.)
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal

AgentName = Literal["critic", "planner", "motivator", "debugger", "solver"]
CONTENT_AGENTS = frozenset({"critic", "debugger", "solver"})

# Static, code-owned tables — never model-set.
PRIORITY: dict[str, int] = {"debugger": 90, "solver": 80, "critic": 60, "planner": 40, "motivator": 20}
RISK: dict[str, str] = {"motivator": "high", "solver": "high", "debugger": "low", "critic": "low", "planner": "low"}

_MAX_DRAFT_WORDS = 80


class BidStatus(str, Enum):
    OK = "ok"
    ABSTAIN = "abstain"
    ERROR = "error"


@dataclass(frozen=True)
class Bid:
    agent: AgentName
    turn: int
    wants_to_speak: bool = False
    salience: float = 0.0       # 0..1 model self-report: how much this turn needs me
    confidence: float = 0.0     # 0..1 model self-report: how sure my draft is right
    draft: str = ""             # shown IF it wins
    rationale: str = ""         # logged, never shown
    grounded_in: tuple[str, ...] = ()   # trace event ids backing the claim (framework-stamped)
    tags: tuple[str, ...] = ()          # eligibility provenance
    status: BidStatus = BidStatus.OK
    context_keys: tuple[str, ...] = ()  # which curated slices it saw (audit of curation)
    # framework-stamped (never from the model):
    priority: int = 0
    risk: str = "low"
    eligible: bool = True

    def to_payload(self) -> dict:
        return {
            "agent": self.agent,
            "turn": self.turn,
            "wants_to_speak": self.wants_to_speak,
            "salience": self.salience,
            "confidence": self.confidence,
            "draft": self.draft,
            "rationale": self.rationale,
            "grounded_in": list(self.grounded_in),
            "tags": list(self.tags),
            "status": self.status.value,
            "context_keys": list(self.context_keys),
            "priority": self.priority,
            "risk": self.risk,
            "eligible": self.eligible,
        }


def _clamp01(x) -> float:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _truncate_words(s: str, n: int = _MAX_DRAFT_WORDS) -> str:
    words = (s or "").split()
    return s if len(words) <= n else " ".join(words[:n]) + " ..."


def make_bid(
    agent: AgentName,
    turn: int,
    *,
    wants_to_speak: bool = False,
    salience: float = 0.0,
    confidence: float = 0.0,
    draft: str = "",
    rationale: str = "",
    grounded_in: tuple[str, ...] = (),
    tags: tuple[str, ...] = (),
    context_keys: tuple[str, ...] = (),
) -> Bid:
    """Build a validated, framework-stamped bid (non-raising)."""
    draft = _truncate_words(str(draft or ""))
    status = BidStatus.OK
    speak = bool(wants_to_speak)
    if speak and not draft.strip():
        # claims to speak but has nothing to say -> inert
        speak = False
        status = BidStatus.ABSTAIN
    return Bid(
        agent=agent,
        turn=turn,
        wants_to_speak=speak,
        salience=_clamp01(salience),
        confidence=_clamp01(confidence),
        draft=draft,
        rationale=str(rationale or "")[:200],
        grounded_in=tuple(grounded_in),
        tags=tuple(tags),
        status=status,
        context_keys=tuple(context_keys),
        priority=PRIORITY.get(agent, 0),
        risk=RISK.get(agent, "low"),
        eligible=True,
    )


def error_bid(agent: AgentName, turn: int, reason: str = "") -> Bid:
    """An inert bid for an agent whose bid call crashed — dropped in arbitration."""
    return Bid(
        agent=agent,
        turn=turn,
        wants_to_speak=False,
        status=BidStatus.ERROR,
        rationale=str(reason or "")[:200],
        priority=PRIORITY.get(agent, 0),
        risk=RISK.get(agent, "low"),
    )
