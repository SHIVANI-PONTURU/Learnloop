"""The Tracer — the one object every component writes events to.

It assigns a sequential id and a timestamp, then appends to the store. Components
get back the new event's id so they can set ``caused_by`` on whatever they emit
next, building the causal chain.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from .event import TraceEvent
from .store import JsonlTraceStore


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Tracer:
    def __init__(
        self,
        session_id: str,
        store: JsonlTraceStore,
        *,
        clock: Callable[[], str] | None = None,
    ):
        self.session_id = session_id
        self.store = store
        self._seq = 0
        self._clock = clock or _utc_now_iso

    def emit(
        self,
        *,
        actor: str,
        type: str,
        payload: dict[str, Any] | None = None,
        caused_by: str | None = None,
        refs: list[str] | None = None,
    ) -> str:
        """Append one event and return its id."""
        self._seq += 1
        event = TraceEvent(
            id=f"evt_{self._seq:04d}",
            ts=self._clock(),
            session_id=self.session_id,
            actor=actor,
            type=type,
            payload=payload or {},
            caused_by=caused_by,
            refs=refs or [],
        )
        self.store.append(event)
        return event.id


def new_session_id() -> str:
    """A readable, sortable session id, e.g. sess_20260616_142530."""
    return "sess_" + datetime.now().strftime("%Y%m%d_%H%M%S")
