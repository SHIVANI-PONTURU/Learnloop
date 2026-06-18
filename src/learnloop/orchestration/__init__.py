"""Bid-and-arbitrate orchestration (Phase 4).

This package's pure core (bid, signals, state, eligibility, arbitrate) imports
nothing heavy, so the arbitration logic is unit-testable offline. The Orchestrator
itself (which drives LLM agents + the sandbox) lives in
``learnloop.orchestration.orchestrator`` and is imported directly when needed.
"""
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
