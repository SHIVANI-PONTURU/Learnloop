"""Bid-and-arbitrate orchestration (Phase 4)."""
from .arbitrate import ArbitrationDecision, Candidate, arbitrate
from .bid import Bid, BidStatus, CONTENT_AGENTS, PRIORITY, RISK, error_bid, make_bid
from .eligibility import eligibility, eligible_agents
from .signals import BehaviouralSignals, derive_signals, error_signature
from .state import OrchestratorState, TurnState

__all__ = [
    "Bid", "BidStatus", "CONTENT_AGENTS", "PRIORITY", "RISK", "make_bid", "error_bid",
    "BehaviouralSignals", "derive_signals", "error_signature",
    "TurnState", "OrchestratorState",
    "eligibility", "eligible_agents",
    "arbitrate", "ArbitrationDecision", "Candidate",
]
