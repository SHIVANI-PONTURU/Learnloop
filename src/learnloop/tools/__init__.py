"""External tools the studio may call. Currently: web search (Planner only)."""
from .websearch import SearchResult, results_block, search, wants_resources

__all__ = ["SearchResult", "results_block", "search", "wants_resources"]
