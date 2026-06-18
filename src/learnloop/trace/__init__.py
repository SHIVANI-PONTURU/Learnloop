"""The append-only trace — the spine of LearnLoop (proposal §4.10).

One event structure for everything, logged with causal links; the single data
source for every later metric.
"""
from . import event_types
from .event import TraceEvent
from .store import JsonlTraceStore
from .tracer import Tracer, new_session_id

__all__ = ["TraceEvent", "JsonlTraceStore", "Tracer", "new_session_id", "event_types"]
