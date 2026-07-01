"""In-memory session manager for the web layer.

A ``Session`` owns one **live** engine instance (studio ``Orchestrator`` or baseline
``SocraticTutor``), its tracer/store, and a cursor into the append-only trace. Every
UI action runs the corresponding engine method and then returns the *new* trace
events it produced — so the browser renders from the same log the rest of LearnLoop
treats as ground truth (proposal §4.10).

Sessions are **free-form**: there is no preset task. The learner brings their own
Python in the editor; the studio runs it in the configured sandbox and grounds its
claims in the real output. The engine talks to the real Bedrock provider.

Sessions live in memory (one process, single learner — a local research tool); the
trace itself is durably written to ``data/traces/``.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime

from ..config import Settings, get_settings
from ..orchestration.orchestrator import Orchestrator
from ..trace import JsonlTraceStore, Tracer, event_types as et, new_session_id
from ..tutor import SocraticTutor

logger = logging.getLogger(__name__)

ENGINES = ("studio", "baseline")


def _make_agent(engine: str, settings: Settings, tracer: Tracer, sid: str):
    """Construct the live engine for the chosen condition."""
    if engine == "baseline":
        return SocraticTutor(settings=settings, tracer=tracer)
    return Orchestrator(settings, tracer=tracer, session_id=sid)


@dataclass
class Session:
    id: str
    engine: str
    settings: Settings
    store: JsonlTraceStore
    tracer: Tracer
    agent: object
    created: str
    cursor: int = 0  # how many trace events have already been handed to the client
    lock: threading.Lock = field(default_factory=threading.Lock)  # serialise engine calls

    # --- trace slicing ---------------------------------------------------
    def new_events(self) -> list[dict]:
        """Return (and consume) trace events emitted since the last call."""
        all_events = self.store.load(self.id)
        fresh = all_events[self.cursor:]
        self.cursor = len(all_events)
        return [e.to_dict() for e in fresh]

    def all_events(self) -> list[dict]:
        return [e.to_dict() for e in self.store.load(self.id)]

    # --- state snapshot --------------------------------------------------
    def code(self) -> str:
        return getattr(self.agent, "code", None) or getattr(
            getattr(self.agent, "state", None), "code", "") or ""

    def hint_level(self) -> int:
        a = self.agent
        return getattr(a, "hint_level", None) or getattr(getattr(a, "state", None), "hint_level", 0) or 0

    def last_run(self) -> dict | None:
        lr = getattr(self.agent, "last_result", None)
        if lr is None:
            return None
        return {"stdout": lr.stdout, "stderr": lr.stderr, "returncode": lr.returncode,
                "timed_out": lr.timed_out, "duration_s": round(lr.duration_s, 3),
                "ok": lr.ok, "summary": lr.summary()}

    def snapshot(self) -> dict:
        return {
            "session_id": self.id,
            "engine": self.engine,
            "model": self.settings.model,
            "bid_model": self.settings.bid_model,
            "sandbox": self.settings.sandbox,
            "speak_threshold": self.settings.speak_threshold,
            "code": self.code(),
            "hint_level": self.hint_level(),
            "last_run": self.last_run(),
        }


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(self, engine: str) -> Session:
        engine = engine if engine in ENGINES else "studio"
        settings = get_settings()
        settings.ensure_dirs()
        sid = new_session_id()
        if sid in self._sessions:  # uniquify if two land in the same second
            sid = f"{sid}_{len(self._sessions)}"
        store = JsonlTraceStore(settings.traces_dir)
        tracer = Tracer(sid, store)
        tracer.emit(actor=et.SYSTEM, type=et.SESSION_STARTED, payload={
            "engine": engine, "bid_mode": settings.bid_mode,
            "model": settings.model, "bid_model": settings.bid_model, "domain": settings.domain})
        agent = _make_agent(engine, settings, tracer, sid)
        sess = Session(id=sid, engine=engine, settings=settings, store=store,
                       tracer=tracer, agent=agent, created=datetime.now().isoformat())
        sess.cursor = len(store.load(sid))  # don't replay the session_started banner as chat
        self._sessions[sid] = sess
        logger.info("created live session %s (engine=%s)", sid, engine)
        return sess

    def get(self, sid: str) -> Session | None:
        return self._sessions.get(sid)
