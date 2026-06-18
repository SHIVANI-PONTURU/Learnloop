"""The six agents' personas + the bidders that turn context into structured bids."""
from .bidder import BatchedBidder, PerAgentBidder, get_bidder
from .personas import REUSES_SOCRATIC, ROLE, system_for

__all__ = ["get_bidder", "BatchedBidder", "PerAgentBidder", "system_for", "ROLE", "REUSES_SOCRATIC"]
