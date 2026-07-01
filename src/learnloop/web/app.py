"""FastAPI application for the LearnLoop studio UI.

A thin HTTP driver over the existing engine: each route runs a Phase 1/4 method
(``set_code`` / ``run_code`` / ``request_hint`` / ``step`` / ``ask``) and returns the
*new* trace events produced, plus a small state snapshot. The browser renders chat +
the bid/arbitration inspector entirely from those events, so the UI is a faithful
view of the same append-only log every metric reads.

Sessions are **live** (real Bedrock) and **free-form** (no preset task — the learner
writes their own Python). Run:  python scripts/web.py   (or: uvicorn learnloop.web.app:app)
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..trace import event_types as et
from .session import ENGINES, Session, SessionManager

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"

# The six-agent roster + the supervisor, in the "listening" order.
# (Display metadata only; the engine owns priority/risk/eligibility.)
ROSTER = [
    {"name": "coordinator", "label": "Facilitator", "kind": "supervisor",
     "role": "Reads the room and arbitrates which single voice (if any) you hear.",
     "gives_content": False, "subtitle": "facilitation"},
    {"name": "critic", "label": "Critic", "kind": "content",
     "role": "Surfaces one real, checkable weakness as a question — never rewrites code.",
     "gives_content": True, "subtitle": "interjected"},
    {"name": "planner", "label": "Planner", "kind": "process",
     "role": "Proposes the next concrete step; protects fair participation.",
     "gives_content": True, "subtitle": "suggested a next step"},
    {"name": "motivator", "label": "Motivation", "kind": "morale",
     "role": "Supports persistence from behavioural signals only — never sees your code.",
     "gives_content": False, "subtitle": "checking in"},
    {"name": "debugger", "label": "Debugger", "kind": "content",
     "role": "Locates the cause of a real failure from the actual output.",
     "gives_content": True, "subtitle": "traced the failure"},
    {"name": "solver", "label": "Solver", "kind": "content",
     "role": "Last resort: the smallest next step or a skeleton — never a full solution.",
     "gives_content": True, "subtitle": "a minimal scaffold"},
]

app = FastAPI(title="LearnLoop Studio", version="0.2")
_mgr = SessionManager()


@app.middleware("http")
async def _no_cache(request, call_next):
    """Local dev tool: never let the browser serve a stale index/app.js/app.css."""
    resp = await call_next(request)
    resp.headers["Cache-Control"] = "no-store"
    return resp


# --- request bodies ------------------------------------------------------
class NewSession(BaseModel):
    engine: str = "studio"


class CodeBody(BaseModel):
    code: str


class RunBody(BaseModel):
    code: str | None = None
    react: bool = True


class MessageBody(BaseModel):
    text: str


# --- helpers -------------------------------------------------------------
def _require(sid: str) -> Session:
    sess = _mgr.get(sid)
    if sess is None:
        raise HTTPException(status_code=404, detail="unknown or expired session")
    return sess


def _emit_error(sess: Session, rule: str, err: Exception) -> None:
    sess.tracer.emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER,
                     payload={"rule": rule, "error": f"{type(err).__name__}: {err}"})


def _drive(sess: Session, message: str) -> None:
    """Send one learner message through the engine (studio.step or baseline.ask)."""
    try:
        if sess.engine == "baseline":
            sess.agent.ask(message)
        else:
            sess.agent.step(message)
    except Exception as exc:  # noqa: BLE001 — surface engine/provider faults to the UI
        logger.warning("engine error: %s", exc, exc_info=True)
        _emit_error(sess, "engine_error", exc)


def _result(sess: Session) -> dict:
    return {"events": sess.new_events(), "state": sess.snapshot()}


# --- routes --------------------------------------------------------------
@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/bootstrap")
def bootstrap() -> dict:
    return {"roster": ROSTER, "engines": list(ENGINES), "defaults": {"engine": "studio"}}


@app.post("/api/session")
def new_session(body: NewSession) -> dict:
    if body.engine not in ENGINES:
        raise HTTPException(status_code=400, detail="bad engine")
    sess = _mgr.create(body.engine)
    return {"events": [], "state": sess.snapshot()}


@app.post("/api/session/{sid}/code")
def set_code(sid: str, body: CodeBody) -> dict:
    sess = _require(sid)
    with sess.lock:
        sess.agent.set_code(body.code)
        return _result(sess)


@app.post("/api/session/{sid}/run")
def run(sid: str, body: RunBody) -> dict:
    sess = _require(sid)
    with sess.lock:
        if body.code is not None:
            sess.agent.set_code(body.code)
        try:
            sess.agent.run_code()
        except Exception as exc:  # noqa: BLE001
            _emit_error(sess, "sandbox_error", exc)
            return _result(sess)
        if body.react:
            _drive(sess, "I've updated my code and run it.")
        return _result(sess)


@app.post("/api/session/{sid}/hint")
def hint(sid: str) -> dict:
    sess = _require(sid)
    with sess.lock:
        try:
            sess.agent.request_hint()
        except Exception as exc:  # noqa: BLE001
            _emit_error(sess, "hint_error", exc)
        _drive(sess, "Can you give me a hint?")
        return _result(sess)


@app.post("/api/session/{sid}/message")
def message(sid: str, body: MessageBody) -> dict:
    sess = _require(sid)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="empty message")
    with sess.lock:
        _drive(sess, text)
        return _result(sess)


@app.get("/api/session/{sid}/trace")
def trace(sid: str) -> dict:
    sess = _require(sid)
    return {"events": sess.all_events(), "state": sess.snapshot()}


@app.exception_handler(Exception)
def _unhandled(_request, exc: Exception) -> JSONResponse:  # pragma: no cover
    logger.exception("unhandled error")
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


# Static assets (css/js) under /static
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
