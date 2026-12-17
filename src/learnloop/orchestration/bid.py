"""The structured Bid: one per eligible worker per turn."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Literal

from ..text import clean_agent_text

AgentName = Literal["critic", "planner", "motivator", "debugger", "solver"]
CONTENT_AGENTS = frozenset({"critic", "debugger", "solver"})

PRIORITY: dict[str, int] = {"debugger": 90, "solver": 80, "critic": 60, "planner": 40, "motivator": 20}
RISK: dict[str, str] = {"motivator": "high", "solver": "high", "debugger": "low", "critic": "low", "planner": "low"}

_MAX_DRAFT_WORDS = 160
_MAX_DRAFT_WORDS_WITH_CODE = 280
_MAX_DRAFT_WORDS_BY_AGENT = {"planner": 700}


class BidStatus(str, Enum):
    OK = "ok"
    ABSTAIN = "abstain"
    ERROR = "error"


@dataclass(frozen=True)
class Bid:
    agent: AgentName
    turn: int
    wants_to_speak: bool = False
    salience: float = 0.0
    confidence: float = 0.0
    draft: str = ""
    rationale: str = ""
    grounded_in: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    status: BidStatus = BidStatus.OK
    context_keys: tuple[str, ...] = ()
    project_update: dict = field(default_factory=dict, compare=False)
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
            **({"project_update": self.project_update} if self.project_update else {}),
        }


def _clamp01(x) -> float:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _truncate_words(s: str, agent: str = "") -> str:
    s = s or ""
    n = _MAX_DRAFT_WORDS_BY_AGENT.get(agent, _MAX_DRAFT_WORDS)
    if "```" in s:
        n = max(n, _MAX_DRAFT_WORDS_WITH_CODE)
    cut = None
    for count, m in enumerate(re.finditer(r"\S+", s), start=1):
        if count > n:
            break
        cut = m.end()
    else:
        return s
    out = s[:cut] + " ..."
    if out.count("```") % 2 == 1:
        out += "\n```"
    return out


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
    project_update: dict | None = None,
) -> Bid:
    """Build a validated, framework-stamped bid (non-raising)."""
    draft = _truncate_words(clean_agent_text(str(draft or "")), agent=agent)
    status = BidStatus.OK
    speak = bool(wants_to_speak)
    if speak and not draft.strip():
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
        project_update=(dict(project_update)
                        if agent == "planner" and isinstance(project_update, dict) else {}),
        priority=PRIORITY.get(agent, 0),
        risk=RISK.get(agent, "low"),
        eligible=True,
    )


def error_bid(agent: AgentName, turn: int, reason: str = "") -> Bid:
    """An inert bid for an agent whose bid call crashed, dropped in arbitration."""
    return Bid(
        agent=agent,
        turn=turn,
        wants_to_speak=False,
        status=BidStatus.ERROR,
        rationale=str(reason or "")[:200],
        priority=PRIORITY.get(agent, 0),
        risk=RISK.get(agent, "low"),
    )
