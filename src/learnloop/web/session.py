"""In-memory session manager for the web layer."""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime

from ..coevolution import shared_coevolution
from ..config import Settings, get_settings
from ..orchestration.orchestrator import Orchestrator
from ..trace import JsonlTraceStore, Tracer, event_types as et, new_session_id
from ..tutor import SocraticTutor
from .live import engine_state

logger = logging.getLogger(__name__)

ENGINES = ("studio", "baseline")


def _make_agent(engine: str, settings: Settings, tracer: Tracer, sid: str,
                learner_id: str | None = None, *, llm=None, bid_llm=None, sandbox=None):
    """Construct the live engine for the chosen condition."""
    if engine == "baseline":
        return SocraticTutor(settings=settings, tracer=tracer, llm=llm, sandbox=sandbox)
    coevo = shared_coevolution(learner_id or sid, settings.models_dir,
                               enabled=settings.mutual_modelling)
    return Orchestrator(settings, tracer=tracer, session_id=sid, coevo=coevo,
                        llm=llm, bid_llm=bid_llm, sandbox=sandbox)


@dataclass
class Session:
    id: str
    engine: str
    settings: Settings
    store: JsonlTraceStore
    tracer: Tracer
    agent: object
    created: str
    learner_id: str | None = None
    cursor: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def new_events(self) -> list[dict]:
        """Return (and consume) trace events emitted since the last call."""
        all_events = self.store.load(self.id)
        fresh = all_events[self.cursor:]
        self.cursor = len(all_events)
        return [e.to_dict() for e in fresh]

    def all_events(self) -> list[dict]:
        return [e.to_dict() for e in self.store.load(self.id)]

    def snapshot(self) -> dict:
        return {
            "session_id": self.id,
            "engine": self.engine,
            "model": self.settings.model,
            "bid_model": self.settings.bid_model,
            "sandbox": self.settings.sandbox,
            "speak_threshold": self.settings.speak_threshold,
            **engine_state(self.agent),
        }


def _remember_past_sessions(learner_id: str | None, settings: Settings,
                            store: JsonlTraceStore) -> None:
    """Distill any past session traces memory does not know yet. Idempotent."""
    from ..memory import MemoryStore
    if not learner_id:
        return
    mem = MemoryStore(settings.memory_dir, enabled=getattr(settings, "memory_enabled", True),
                      settings=settings)
    if not mem.enabled:
        return
    known = mem.known_sessions(learner_id)
    for sid in store.list_sessions():
        if sid in known:
            continue
        try:
            events = store.load(sid)
        except Exception:  # noqa: BLE001
            continue
        if not events:
            continue
        mine = (events[0].payload.get("learner_id") == learner_id
                or any(e.type == et.MEMBER_JOINED and e.payload.get("learner_id") == learner_id
                       for e in events))
        if mine:
            mem.remember_session(learner_id, sid, events)


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(self, engine: str, *, learner_id: str | None = None,
               prefs: dict | None = None, settings: Settings | None = None,
               llm=None, bid_llm=None, sandbox=None) -> Session:
        """``settings``/``llm``/``bid_llm``/``sandbox`` are injectable for offline tests."""
        engine = engine if engine in ENGINES else "studio"
        settings = settings or get_settings()
        prefs = prefs or {}
        overrides = {}
        if prefs.get("language"):
            overrides["language"] = prefs["language"]
        if prefs.get("max_session_llm_calls"):
            overrides["max_session_llm_calls"] = prefs["max_session_llm_calls"]
        if overrides:
            settings = settings.model_copy(update=overrides)
        settings.ensure_dirs()
        sid = new_session_id()
        if sid in self._sessions:
            sid = f"{sid}_{len(self._sessions)}"
        store = JsonlTraceStore(settings.traces_dir)
        _remember_past_sessions(learner_id, settings, store)
        tracer = Tracer(sid, store)
        tracer.emit(actor=et.SYSTEM, type=et.SESSION_STARTED, payload={
            "engine": engine, "bid_mode": settings.bid_mode,
            "model": settings.model, "bid_model": settings.bid_model, "domain": settings.domain,
            "language": settings.language,
            "learner_id": learner_id or "anonymous",
            "mutual_modelling": settings.mutual_modelling,
            "prefs": {k: prefs[k] for k in ("difficulty", "tone", "hints_enabled",
                                            "explanations_enabled", "motivator_enabled",
                                            "solver_enabled") if k in prefs}})
        agent = _make_agent(engine, settings, tracer, sid, learner_id=learner_id,
                            llm=llm, bid_llm=bid_llm, sandbox=sandbox)
        if engine == "studio":
            from .prefs import prefs_context_block
            agent.prefs_block = prefs_context_block(prefs) if prefs else ""
            for agent_name, flag in (("motivator", "motivator_enabled"),
                                     ("solver", "solver_enabled")):
                if not prefs.get(flag, True):
                    agent.state.dismissed_until[agent_name] = 10**9
        sess = Session(id=sid, engine=engine, settings=settings, store=store,
                       tracer=tracer, agent=agent, created=datetime.now().isoformat(),
                       learner_id=learner_id)
        sess.cursor = len(store.load(sid))
        self._sessions[sid] = sess
        logger.info("created live session %s (engine=%s, language=%s)", sid, engine, settings.language)
        return sess

    def get(self, sid: str) -> Session | None:
        return self._sessions.get(sid)

    def adopt(self, sess: Session | None) -> Session | None:
        """Take ownership of a session rebuilt from its trace (see web/rehydrate)."""
        if sess is not None:
            self._sessions[sess.id] = sess
        return sess
