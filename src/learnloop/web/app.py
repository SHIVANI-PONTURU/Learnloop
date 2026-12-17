"""FastAPI application for the LearnLoop studio UI."""
from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import select, text as sa_text

from ..analysis.metrics import belief_updates_by_learner
from ..coevolution import SKILL_AREAS, CoEvolution, shared_coevolution
from ..config import get_settings
from ..execution.sandbox import LANGUAGES, get_sandbox
from ..llm import get_llm
from ..memory import MemoryStore, summary_line as memory_summary_line
from ..monitoring import configure as configure_metrics
from ..trace import JsonlTraceStore, Tracer, event_types as et
from . import avatar as avatar_files
from .careers import CareerStore, career_advice, fit_scores, history_from_traces
from .db import AuthSession, Database, User
from . import export as exporter
from .group import GroupManager, GroupSession
from .live import guard
from .mail import get_mailer, invite_email, reset_email
from .prefs import DIFFICULTIES, PrefsStore, TONES
from .security import hash_password, new_token, verify_password
from .rehydrate import group_from_trace, participated, session_from_trace
from .session import ENGINES, Session, SessionManager
from .titles import (TitleStore, content_signature, deterministic_title,
                     generate_title, has_real_input)

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"
COOKIE = "ll_session"

ROSTER = [
    {"name": "coordinator", "label": "Facilitator", "kind": "supervisor",
     "role": "Reads the room and arbitrates which single voice (if any) you hear.",
     "gives_content": False, "subtitle": "facilitation"},
    {"name": "critic", "label": "Critic", "kind": "content",
     "role": "Surfaces one real, checkable weakness as a question, never rewrites code.",
     "gives_content": True, "subtitle": "interjected"},
    {"name": "planner", "label": "Planner", "kind": "process",
     "role": "Explains concepts in depth (with example snippets) and lays out the track, what comes first, who does what.",
     "gives_content": True, "subtitle": "guiding"},
    {"name": "motivator", "label": "Motivation", "kind": "morale",
     "role": "Supports persistence from behavioural signals only, never sees your code.",
     "gives_content": False, "subtitle": "checking in"},
    {"name": "debugger", "label": "Debugger", "kind": "content",
     "role": "Locates the cause of a real failure from the actual output.",
     "gives_content": True, "subtitle": "traced the failure"},
    {"name": "solver", "label": "Solver", "kind": "content",
     "role": "Last resort: a small ANALOGOUS example to learn from, never your code, never the answer.",
     "gives_content": True, "subtitle": "showed a similar example"},
]

app = FastAPI(title="LearnLoop Studio", version="0.4")
_settings = get_settings()
_settings.ensure_dirs()
configure_metrics(_settings)
_db = Database(_settings)
_mailer = get_mailer(_settings)
_mgr = SessionManager()
_groups = GroupManager(_settings)
_prefs = PrefsStore(_settings.settings_dir)
_careers = CareerStore(_settings.careers_dir)
_titles = TitleStore(_settings.data_dir)
_career_llm = None
_title_llm = None


def _get_career_llm():
    global _career_llm
    if _career_llm is None:
        _career_llm = get_llm(_settings)
    return _career_llm


def _get_title_llm():
    """The cheap (bid) model names history sessions, titles don't need Opus."""
    global _title_llm
    if _title_llm is None:
        _title_llm = get_llm(_settings.model_copy(update={"model": _settings.bid_model}))
    return _title_llm


@app.middleware("http")
async def _no_cache(request, call_next):
    """Local dev tool: never let the browser serve a stale index/app.js/app.css."""
    resp = await call_next(request)
    if not request.url.path.startswith("/api/avatar/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


class NewSession(BaseModel):
    engine: str = "studio"
    language: str | None = None


class CodeBody(BaseModel):
    code: str
    language: str | None = None


class RunBody(BaseModel):
    code: str | None = None
    react: bool = True
    language: str | None = None


class PrefsBody(BaseModel):
    prefs: dict


class MessageBody(BaseModel):
    text: str


class RegisterBody(BaseModel):
    name: str = ""
    email: str
    password: str


class LoginBody(BaseModel):
    email: str
    password: str


class ForgotBody(BaseModel):
    email: str


class ResetBody(BaseModel):
    token: str
    password: str


class ProfileBody(BaseModel):
    name: str | None = None
    goals: str | None = None
    interests: str | None = None
    experience: str | None = None


class AvatarBody(BaseModel):
    kind: str
    style: int | None = None
    data: str | None = None


class OnboardingBody(BaseModel):
    """One submission of the first-run questionnaire."""
    name: str | None = None
    experience: str | None = None
    goals: str | None = None
    interests: str | None = None
    languages: list[str] | None = None
    topics: dict[str, float] | None = None
    tone: str | None = None
    hint_depth: int | None = None
    completed: bool | None = None


class SkillEditBody(BaseModel):
    skill: str
    level: float


class CorrectionBody(BaseModel):
    text: str
    agent: str = ""


class NarrativeBody(BaseModel):
    text: str


class ApprovalBody(BaseModel):
    accept: bool
    note: str = ""


class AgentBody(BaseModel):
    agent: str


class ParticipantBody(BaseModel):
    """One row of the creation form's participant list."""
    name: str = ""
    email: str = ""
    focus: str = ""


class GroupCreateBody(BaseModel):
    title: str
    details: str = ""
    language: str | None = None
    deadline: str = ""
    expected_people: int = 0
    participants: list[ParticipantBody] = []
    sub_goals: list[str] = []


class GroupJoinBody(BaseModel):
    code: str


class CopiedBody(BaseModel):
    """One click of the Copy button on an agent's code block."""
    agent: str = ""
    from_event: str = ""
    lines: int = 0
    chars: int = 0


class SubGoalBody(BaseModel):
    """Take, reassign, release, or re-status one sub-goal."""
    id: str
    owner: str | None = None
    status: str = ""


class ProjectEditBody(BaseModel):
    """Edit the brief and/or the sub-goals from the workspace Plan panel."""
    details: str | None = None
    sub_goals: list[str] | None = None


class GroupModeBody(BaseModel):
    agent_mode: bool


class InviteBody(BaseModel):
    email: str
    name: str = ""
    focus: str = ""


class AcceptInviteBody(BaseModel):
    token: str


class NotificationsReadBody(BaseModel):
    ids: list[int] = []


def _user_from_request(request: Request) -> User | None:
    token = request.cookies.get(COOKIE, "")
    if not token:
        return None
    with _db.session() as s:
        return _db.get_user_by_token(s, token)


def current_user(request: Request) -> User | None:
    return _user_from_request(request)


def require_user(request: Request) -> User | None:
    user = _user_from_request(request)
    if user is None and _settings.require_auth:
        raise HTTPException(status_code=401, detail="not signed in")
    return user


def _set_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(COOKIE, token, httponly=True, samesite="lax",
                    secure=_settings.cookie_secure,
                    max_age=_settings.auth_session_ttl_hours * 3600)


def _learner_coevo(user: User | None, *, enabled: bool | None = None) -> CoEvolution:
    lid = user.learner_id() if user else "anonymous"
    return shared_coevolution(lid, _settings.models_dir,
                              enabled=_settings.mutual_modelling if enabled is None else enabled)


def _public_user(user: User | None) -> dict | None:
    """``to_public()`` plus the learner id and the picture descriptor."""
    if user is None:
        return None
    lid = user.learner_id()
    with _db.session() as s:
        desc = _db.avatar_public(s, lid)
    return {**user.to_public(), "learner_id": lid, "avatar": desc}


def _with_avatars(state: dict) -> dict:
    """Attach each group member's current picture descriptor to a snapshot."""
    members = (state or {}).get("members") or []
    if members:
        with _db.session() as s:
            descs = _db.avatars_for(s, [m.get("learner_id", "") for m in members])
        for m in members:
            m["avatar"] = descs.get(m.get("learner_id", ""))
    return state


@app.post("/api/auth/register")
def register(body: RegisterBody) -> Response:
    email = body.email.lower().strip()
    if "@" not in email or len(body.password) < 8:
        raise HTTPException(status_code=400, detail="valid email and a password of 8+ characters required")
    with _db.session() as s:
        if _db.get_user_by_email(s, email) is not None:
            raise HTTPException(status_code=409, detail="an account with this email already exists")
        user = User(email=email, name=body.name.strip()[:120],
                    password_hash=hash_password(body.password), verified=True)
        s.add(user)
        s.commit()
        s.refresh(user)
        token = new_token()
        _db.create_auth_session(s, user, token, _settings.auth_session_ttl_hours)
    resp = JSONResponse({"user": _public_user(user)})
    _set_cookie(resp, token)
    return resp


@app.post("/api/auth/login")
def login(body: LoginBody) -> Response:
    with _db.session() as s:
        user = _db.get_user_by_email(s, body.email)
        if user is None or not verify_password(body.password, user.password_hash):
            raise HTTPException(status_code=401, detail="wrong email or password")
        token = new_token()
        _db.create_auth_session(s, user, token, _settings.auth_session_ttl_hours)
    resp = JSONResponse({"user": _public_user(user)})
    _set_cookie(resp, token)
    return resp


@app.post("/api/auth/logout")
def logout(request: Request) -> Response:
    token = request.cookies.get(COOKIE, "")
    if token:
        with _db.session() as s:
            sess = s.get(AuthSession, token)
            if sess is not None:
                s.delete(sess)
                s.commit()
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE)
    return resp


@app.get("/api/auth/me")
def me(user: User | None = Depends(current_user)) -> dict:
    return {"user": _public_user(user),
            "auth_required": _settings.require_auth}


@app.post("/api/auth/forgot")
def forgot(body: ForgotBody) -> dict:
    """Start a password reset. Always reports success."""
    email = (body.email or "").lower().strip()
    with _db.session() as s:
        user = _db.get_user_by_email(s, email)
        if user is not None:
            token = new_token()
            _db.create_email_token(s, user, token, purpose="reset", ttl_hours=2)
            url = f"{_settings.app_base_url}/?reset={token}"
            subject, html, text = reset_email(user.name, url)
            _mailer.send(to=user.email, subject=subject, html=html, text=text)
    return {"ok": True, "mail": _mailer.name}


@app.post("/api/auth/reset")
def reset(body: ResetBody) -> Response:
    """Finish a password reset and sign the user in."""
    if len(body.password) < 8:
        raise HTTPException(status_code=400, detail="password must be at least 8 characters")
    with _db.session() as s:
        user = _db.consume_email_token(s, body.token, purpose="reset")
        if user is None:
            raise HTTPException(status_code=400, detail="this reset link is invalid or has expired")
        user.password_hash = hash_password(body.password)
        s.add(user)
        s.commit()
        for old in s.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all():
            s.delete(old)
        token = new_token()
        _db.create_auth_session(s, user, token, _settings.auth_session_ttl_hours)
        s.commit()
        public = _public_user(user)
    resp = JSONResponse({"user": public})
    _set_cookie(resp, token)
    return resp


@app.get("/api/profile")
def get_profile(user: User | None = Depends(require_user)) -> dict:
    coevo = _learner_coevo(user)
    return {
        "user": _public_user(user),
        "mutual_modelling": _settings.mutual_modelling,
        "skill_areas": list(SKILL_AREAS),
        "models": coevo.models,
    }


@app.put("/api/profile")
def update_profile(body: ProfileBody, user: User | None = Depends(require_user)) -> dict:
    if user is None:
        raise HTTPException(status_code=401, detail="sign in to edit your profile")
    with _db.session() as s:
        u = s.get(User, user.id)
        if body.name is not None:
            u.name = body.name.strip()[:120]
        if body.goals is not None:
            u.goals = body.goals.strip()[:2000]
        if body.interests is not None:
            u.interests = body.interests.strip()[:2000]
        if body.experience is not None:
            u.experience = body.experience.strip()[:40]
        s.add(u)
        s.commit()
        s.refresh(u)
    return {"user": _public_user(u)}


@app.get("/api/onboarding")
def get_onboarding(user: User | None = Depends(require_user)) -> dict:
    """What the questionnaire has collected so far, plus the profile it feeds."""
    if user is None:
        raise HTTPException(status_code=401, detail="sign in first")
    lid = user.learner_id()
    with _db.session() as s:
        state = _db.onboarding_public(s, lid)
    prefs = _prefs.get(lid)
    state["profile"] = {"name": user.name, "experience": user.experience,
                        "goals": user.goals, "interests": user.interests}
    state["tone"] = prefs.get("tone")
    state["hint_depth"] = prefs.get("hint_depth")
    state["skill_areas"] = list(SKILL_AREAS)
    return state


@app.put("/api/onboarding")
def put_onboarding(body: OnboardingBody, user: User | None = Depends(require_user)) -> dict:
    """Save one step of the questionnaire, and on the last step seed the beliefs."""
    if user is None:
        raise HTTPException(status_code=401, detail="sign in first")
    lid = user.learner_id()

    with _db.session() as s:
        u = s.get(User, user.id)
        if body.name is not None:
            u.name = body.name.strip()[:120]
        if body.experience is not None:
            u.experience = body.experience.strip()[:40]
        if body.goals is not None:
            u.goals = body.goals.strip()[:2000]
        if body.interests is not None:
            u.interests = body.interests.strip()[:2000]
        s.add(u)
        s.commit()
        s.refresh(u)

        langs = None
        if body.languages is not None:
            langs = [l for l in (x.strip().lower() for x in body.languages) if l in LANGUAGES]
        topics = None
        if body.topics is not None:
            topics = {k: max(0.0, min(1.0, float(v)))
                      for k, v in body.topics.items() if k in SKILL_AREAS}
        row = _db.set_onboarding(s, lid, languages=langs, topics=topics,
                                 completed=body.completed)
        state = row.to_public()
        public = _public_user(u)

    pref_updates: dict = {}
    if body.tone is not None:
        pref_updates["tone"] = body.tone
    if body.hint_depth is not None:
        pref_updates["hint_depth"] = body.hint_depth
    if langs is not None:
        pref_updates["languages"] = langs
        if langs:
            pref_updates["language"] = langs[0]
    if pref_updates:
        _prefs.put(lid, pref_updates)

    updates: list[dict] = []
    if body.completed:
        updates = _seed_beliefs_from_self_report(user, state)

    return {"ok": True, "state": state, "user": public, "updates": updates}


def _seed_beliefs_from_self_report(user: User, state: dict) -> list[dict]:
    """Write the questionnaire's answers into the learner model, audibly."""
    coevo = _learner_coevo(user)
    if not coevo.enabled:
        return []

    lid = user.learner_id()
    store = JsonlTraceStore(_settings.traces_dir)
    tracer = Tracer(f"onb_{lid}", store)
    cause = tracer.emit(actor=et.LEARNER, type=et.SELF_REPORT, payload={
        "learner_id": lid,
        "experience": user.experience,
        "languages": state.get("languages", []),
        "topics": state.get("topics", {}),
        "source": "onboarding_questionnaire",
    })

    updates = coevo.apply_self_report(topics=state.get("topics", {}),
                                      experience=user.experience or "")
    for up in updates:
        tracer.emit(actor=et.SYSTEM, type=et.BELIEF_UPDATE, caused_by=cause,
                    payload={**up, "source": "self_report", "learner_id": lid})
    return updates


@app.put("/api/profile/avatar")
def set_avatar(body: AvatarBody, user: User | None = Depends(require_user)) -> dict:
    """Choose a drawn creature, or upload a photo. Server-side, so it travels."""
    if user is None:
        raise HTTPException(status_code=401, detail="sign in to change your picture")
    lid = user.learner_id()
    kind = (body.kind or "").strip().lower()
    if kind == "animal":
        style = max(0, min(999, int(body.style or 0)))
        with _db.session() as s:
            row = _db.set_avatar(s, lid, kind="animal", style=style)
            desc = row.to_public()
    elif kind == "photo":
        try:
            raw, ext = avatar_files.decode_data_url(body.data or "")
        except avatar_files.AvatarError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        avatar_files.save_photo(_settings.data_dir, lid, raw, ext)
        with _db.session() as s:
            row = _db.set_avatar(s, lid, kind="photo", ext=ext)
            desc = row.to_public()
    else:
        raise HTTPException(status_code=400, detail="kind must be 'animal' or 'photo'")
    return {"avatar": desc, "learner_id": lid}


@app.get("/api/avatar/{learner_id}")
def get_avatar_image(learner_id: str, user: User | None = Depends(current_user)):
    """An uploaded photo, by learner id, for anyone signed in."""
    if user is None and _settings.require_auth:
        raise HTTPException(status_code=401, detail="not signed in")
    with _db.session() as s:
        row = _db.get_avatar(s, learner_id)
    if row is None or row.kind != "photo" or not row.ext:
        raise HTTPException(status_code=404, detail="no photo")
    path = avatar_files.photo_path(_settings.data_dir, learner_id, row.ext)
    if not path.exists():
        raise HTTPException(status_code=404, detail="no photo")
    return FileResponse(path, media_type=avatar_files.CONTENT_TYPES.get(row.ext, "image/png"),
                        headers={"Cache-Control": "private, max-age=604800"})


@app.put("/api/profile/skill")
def edit_skill(body: SkillEditBody, user: User | None = Depends(require_user)) -> dict:
    """Negotiable OLM: the learner edits their own skill estimate (proposal §4.4)."""
    if body.skill not in SKILL_AREAS:
        raise HTTPException(status_code=400, detail=f"unknown skill area: {body.skill}")
    coevo = _learner_coevo(user)
    if not coevo.enabled:
        raise HTTPException(status_code=400, detail="mutual modelling is switched off (ablation)")
    updates = coevo.apply_learner_edit(skill=body.skill, level=body.level)
    return {"updates": updates, "models": coevo.models}


def _require(sid: str, user: User | None = None) -> Session:
    """The session, resuming it from its trace when it is not in memory."""
    sess = _mgr.get(sid)
    if sess is not None:
        return sess
    lid, _name = _identity(user)
    events = JsonlTraceStore(_settings.traces_dir).load(sid)
    if not events:
        raise HTTPException(status_code=404, detail="unknown session")
    if _settings.require_auth and not participated(events, lid):
        raise HTTPException(status_code=403, detail="you were not part of this session")
    sess = _mgr.adopt(session_from_trace(sid, settings=_settings, learner_id=lid))
    if sess is None:
        raise HTTPException(
            status_code=409,
            detail="this session cannot be resumed (baseline sessions are read-only)")
    return sess


def _emit_error(sess: Session, rule: str, err: Exception) -> None:
    sess.tracer.emit(actor=et.SYSTEM, type=et.GUARDRAIL_TRIGGER,
                     payload={"rule": rule, "error": f"{type(err).__name__}: {err}"})


def _drive(sess: Session, message: str, *, correction: bool = False,
           agent: str = "", learner_id: str = "") -> None:
    """Send one learner message through the engine (studio.step or baseline.ask)."""
    def go():
        if sess.engine == "baseline":
            return sess.agent.ask(message)
        if correction:
            return sess.agent.step(message, correction=True, correction_agent=agent,
                                   learner_id=learner_id)
        return sess.agent.step(message)

    guard(sess.tracer, go)


def _result(sess: Session) -> dict:
    return {"events": sess.new_events(), "state": sess.snapshot()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict:
    """Liveness: is the process up and serving? Deliberately cheap."""
    return {
        "ok": True,
        "version": app.version,
        "env": _settings.deployment_env,
        "engine": _settings.engine,
    }


@app.get("/health/deep")
def health_deep() -> JSONResponse:
    """Readiness: are the dependencies the studio actually needs reachable?"""
    checks: dict[str, dict] = {}

    try:
        with _db.session() as db:
            db.execute(sa_text("SELECT 1"))
        checks["database"] = {"ok": True, "url": _db.engine.url.render_as_string(hide_password=True)}
    except Exception as exc:  # noqa: BLE001
        checks["database"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    try:
        result = get_sandbox(_settings).run("print('ok')", timeout_s=30.0)
        checks["sandbox"] = {
            "ok": result.returncode == 0 and "ok" in result.stdout,
            "backend": _settings.sandbox,
            "duration_s": round(result.duration_s, 2),
        }
    except Exception as exc:  # noqa: BLE001
        checks["sandbox"] = {"ok": False, "backend": _settings.sandbox,
                             "error": f"{type(exc).__name__}: {exc}"}

    try:
        import boto3

        creds = boto3.Session().get_credentials()
        checks["aws"] = {"ok": creds is not None, "region": _settings.aws_region,
                         "source": getattr(creds, "method", None) if creds else None}
    except Exception as exc:  # noqa: BLE001
        checks["aws"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    ok = all(c.get("ok") for c in checks.values())
    return JSONResponse({"ok": ok, "env": _settings.deployment_env, "checks": checks},
                        status_code=200 if ok else 503)


@app.get("/api/bootstrap")
def bootstrap(user: User | None = Depends(current_user)) -> dict:
    lid = user.learner_id() if user else "anonymous"
    return {
        "roster": ROSTER,
        "engines": list(ENGINES),
        "languages": list(LANGUAGES),
        "defaults": {"engine": "studio"},
        "auth_required": _settings.require_auth,
        "user": _public_user(user),
        "mutual_modelling": _settings.mutual_modelling,
        "prefs": _prefs.get(lid),
    }


@app.post("/api/session")
def new_session(body: NewSession, user: User | None = Depends(require_user)) -> dict:
    if body.engine not in ENGINES:
        raise HTTPException(status_code=400, detail="bad engine")
    lid = user.learner_id() if user else None
    prefs = _prefs.get(lid or "anonymous")
    if body.language and body.language.lower() in LANGUAGES:
        prefs["language"] = body.language.lower()
    sess = _mgr.create(body.engine, learner_id=lid, prefs=prefs)
    return {"events": [], "state": sess.snapshot()}


@app.get("/api/session/{sid}")
def get_session(sid: str, user: User | None = Depends(require_user)) -> dict:
    """Adopt a past session as the live one (History -> resume)."""
    sess = _require(sid, user)
    return {"events": [], "state": sess.snapshot()}


@app.post("/api/session/{sid}/code")
def set_code(sid: str, body: CodeBody, user: User | None = Depends(require_user)) -> dict:
    sess = _require(sid, user)
    with sess.lock:
        sess.agent.set_code(body.code)
        return _result(sess)


@app.post("/api/session/{sid}/run")
def run(sid: str, body: RunBody, user: User | None = Depends(require_user)) -> dict:
    sess = _require(sid, user)
    with sess.lock:
        if body.language:
            try:
                sess.agent.set_language(body.language)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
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
def hint(sid: str, user: User | None = Depends(require_user)) -> dict:
    sess = _require(sid, user)
    with sess.lock:
        try:
            sess.agent.request_hint()
        except Exception as exc:  # noqa: BLE001
            _emit_error(sess, "hint_error", exc)
        _drive(sess, "Can you give me a hint?")
        return _result(sess)


@app.post("/api/session/{sid}/message")
def message(sid: str, body: MessageBody, user: User | None = Depends(require_user)) -> dict:
    sess = _require(sid, user)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="empty message")
    with sess.lock:
        _drive(sess, text)
        return _result(sess)


@app.post("/api/session/{sid}/correct")
def correct(sid: str, body: CorrectionBody, user: User | None = Depends(require_user)) -> dict:
    """Phase 5: an explicit learner correction (the 'Challenge this' button)."""
    sess = _require(sid, user)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="empty correction")
    if sess.engine != "studio":
        raise HTTPException(status_code=400, detail="corrections need the studio engine")
    lid, _name = _identity(user)
    with sess.lock:
        _drive(sess, text, correction=True, agent=(body.agent or "").strip().lower(),
               learner_id=lid)
        return _result(sess)


def _copy_payload(body: CopiedBody, learner: str = "", learner_id: str = "") -> dict:
    """Shared payload for the two copy routes."""
    return {"agent": (body.agent or "").strip().lower()[:24],
            "from_event": (body.from_event or "").strip()[:64],
            "lines": max(0, min(int(body.lines or 0), 100000)),
            "chars": max(0, min(int(body.chars or 0), 10_000_000)),
            **({"learner": learner} if learner else {}),
            **({"learner_id": learner_id} if learner_id else {})}


@app.post("/api/session/{sid}/copied")
def session_copied(sid: str, body: CopiedBody,
                   user: User | None = Depends(require_user)) -> dict:
    """RQ1: the learner copied code an agent wrote (author ask, 2026-08-03)."""
    sess = _require(sid, user)
    lid, _name = _identity(user)
    sess.tracer.emit(actor=et.LEARNER, type=et.CODE_COPIED,
                     payload=_copy_payload(body, learner_id=lid))
    return {"ok": True}


@app.post("/api/group/{gid}/copied")
def group_copied(gid: str, body: CopiedBody,
                 user: User | None = Depends(require_user)) -> dict:
    """The group mirror of the above, recording WHO copied the code."""
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    grp.tracer.emit(actor=et.LEARNER, type=et.CODE_COPIED,
                    payload=_copy_payload(body, learner=name, learner_id=lid))
    return {"ok": True}


@app.post("/api/session/{sid}/approve")
def approve(sid: str, body: ApprovalBody, user: User | None = Depends(require_user)) -> dict:
    """Phase 6: resolve a turn paused at the Planner approval gate."""
    sess = _require(sid, user)
    if sess.engine != "studio":
        raise HTTPException(status_code=400, detail="approval gates need the studio engine")
    with sess.lock:
        try:
            sess.agent.resolve_approval(body.accept, note=body.note)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            _emit_error(sess, "engine_error", exc)
        return _result(sess)


@app.post("/api/session/{sid}/summon")
def summon(sid: str, body: AgentBody, user: User | None = Depends(require_user)) -> dict:
    """Phase 6 opt-in: the learner calls on one agent, and a turn runs for it."""
    sess = _require(sid, user)
    if sess.engine != "studio":
        raise HTTPException(status_code=400, detail="summoning needs the studio engine")
    with sess.lock:
        try:
            sess.agent.summon(body.agent)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _drive(sess, f"I'd like to hear from the {body.agent}.")
        return _result(sess)


@app.post("/api/session/{sid}/dismiss_agent")
def dismiss_agent(sid: str, body: AgentBody, user: User | None = Depends(require_user)) -> dict:
    """Phase 6 opt-out: mute one agent for a while (no turn is consumed)."""
    sess = _require(sid, user)
    if sess.engine != "studio":
        raise HTTPException(status_code=400, detail="dismissing needs the studio engine")
    with sess.lock:
        try:
            sess.agent.dismiss(body.agent)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return _result(sess)


@app.get("/api/session/{sid}/beliefs")
def beliefs(sid: str, user: User | None = Depends(require_user)) -> dict:
    """The three mutual models behind this session (glass-box view)."""
    sess = _require(sid, user)
    coevo = getattr(sess.agent, "coevo", None)
    if coevo is None:
        return {"enabled": False, "models": None}
    return {"enabled": coevo.enabled, "models": coevo.models}


@app.get("/api/beliefs")
def my_beliefs(user: User | None = Depends(require_user)) -> dict:
    """This learner's mutual models, independent of any session."""
    lid, _name = _identity(user)
    coevo = _learner_coevo(user)
    nar = coevo.narrative()
    return {"enabled": coevo.enabled, "learner_id": lid,
            "models": coevo.models, "narrative": nar}


@app.put("/api/beliefs/narrative")
def set_my_narrative(body: NarrativeBody, user: User | None = Depends(require_user)) -> dict:
    """The learner rewrites the system's account of them (negotiable OLM)."""
    coevo = _learner_coevo(user)
    updates = coevo.set_narrative(body.text)
    return {"ok": True, "updates": updates, "narrative": coevo.narrative()}


@app.get("/api/session/{sid}/trace")
def trace(sid: str, user: User | None = Depends(require_user)) -> dict:
    sess = _require(sid, user)
    return {"events": sess.all_events(), "state": sess.snapshot()}


@app.get("/api/group/{gid}/trace")
def group_trace(gid: str, user: User | None = Depends(require_user)) -> dict:
    """The GROUP's append-only log (author ask, 2026-08-04)."""
    grp = _require_group(gid, user)
    events, total = grp.events_after(0)
    names = {lid: m.get("name", "learner") for lid, m in grp.members.items()}
    return {"events": events, "total": total, "session_id": gid,
            "title": grp.title, "members": names}


def _export(events: list[dict], *, fmt: str, stem: str, title: str,
            mode: str) -> Response:
    if fmt == "jsonl":
        return Response(
            content=exporter.transcript_jsonl(events),
            media_type="application/x-ndjson",
            headers={"Content-Disposition":
                     f'attachment; filename="{exporter.safe_filename(stem, "jsonl")}"'})
    if fmt != "md":
        raise HTTPException(status_code=400, detail="format must be md or jsonl")
    return Response(
        content=exporter.transcript_markdown(events, title=title,
                                             session_id=stem, mode=mode),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition":
                 f'attachment; filename="{exporter.safe_filename(stem, "md")}"'})


@app.get("/api/session/{sid}/export")
def session_export(sid: str, fmt: str = "md",
                   user: User | None = Depends(require_user)) -> Response:
    sess = _require(sid, user)
    return _export(sess.all_events(), fmt=fmt, stem=sid, mode="personal session",
                   title="")


@app.get("/api/group/{gid}/export")
def group_export(gid: str, fmt: str = "md",
                 user: User | None = Depends(require_user)) -> Response:
    grp = _require_group(gid, user)
    events, _total = grp.events_after(0)
    return _export(events, fmt=fmt, stem=gid, mode="group session",
                   title=grp.title or "LearnLoop group")


@app.get("/api/users/lookup")
def users_lookup(q: str = "", limit: int = 8,
                 user: User | None = Depends(require_user)) -> dict:
    """Type-ahead over registered accounts, for building a project team."""
    q = (q or "").strip()
    if len(q) < 2:
        return {"users": []}
    with _db.session() as s:
        rows = _db.search_users(s, q, limit=limit,
                                exclude_id=getattr(user, "id", None))
        out = [{"name": (r.name or r.email.split("@")[0]).strip(),
                "email": r.email,
                "learner_id": r.learner_id()} for r in rows]
    return {"users": out}


def _identity(user: User | None) -> tuple[str, str]:
    """(learner_id, display name) for the acting member."""
    if user is None:
        return "anonymous", "guest"
    name = (user.name or user.email.split("@")[0]).strip() or "learner"
    return user.learner_id(), name


def _require_group(gid: str, user: User | None) -> GroupSession:
    grp = _groups.get(gid) or _groups.adopt(group_from_trace(gid, settings=_settings))
    if grp is None:
        raise HTTPException(status_code=404, detail="unknown group")
    lid, _name = _identity(user)
    if not grp.is_member(lid):
        raise HTTPException(status_code=403, detail="join the group first")
    return grp


def _group_turn(grp: GroupSession, fn) -> dict:
    """Run one engine action, using the same fault handling as _drive()."""
    guard(grp.tracer, fn)
    return {"state": _with_avatars(grp.snapshot())}


def _clean_deadline(raw: str) -> str:
    """Validate a YYYY-MM-DD date, or return "". Never raises."""
    raw = (raw or "").strip()[:10]
    if not raw:
        return ""
    try:
        return date.fromisoformat(raw).isoformat()
    except (TypeError, ValueError):
        logger.warning("ignoring unparseable project deadline %r", raw)
        return ""


@app.post("/api/group")
def group_create(body: GroupCreateBody, user: User | None = Depends(require_user)) -> dict:
    """Create the project AND invite everybody whose address was given."""
    title = (body.title or "").strip()[:160]
    if not title:
        raise HTTPException(status_code=400, detail="give the project a title")
    lid, name = _identity(user)
    lang = (body.language or "").lower()
    people = [{"name": (p.name or "").strip(), "email": (p.email or "").strip(),
               "focus": (p.focus or "").strip()}
              for p in (body.participants or [])[:24]]
    grp = _groups.create(title=title, details=(body.details or "").strip()[:4000],
                         owner_id=lid, owner_name=name,
                         owner_email=(getattr(user, "email", "") or ""),
                         language=lang if lang in LANGUAGES else None,
                         deadline=_clean_deadline(body.deadline),
                         expected_people=max(0, min(int(body.expected_people or 0), 24)),
                         participants=[p for p in people if p["name"] or p["email"]],
                         sub_goals=[s.strip() for s in (body.sub_goals or [])[:8]
                                    if (s or "").strip()])

    owner_email = (getattr(user, "email", "") or "").strip().lower()
    seen: set[str] = {owner_email} if owner_email else set()
    invites = []
    for p in people:
        email = p["email"].strip().lower()
        if "@" not in email or len(email) > 320 or email in seen:
            continue
        seen.add(email)
        invites.append(_send_invite(grp, email=email, focus=p["focus"],
                                    inviter_id=lid, inviter_name=name))
    return {"state": _with_avatars(grp.snapshot()), "invites": invites}


def _invite_url(token: str) -> str:
    return f"{_settings.app_base_url.rstrip('/')}/join/{token}"


def _send_invite(grp: GroupSession, *, email: str, focus: str,
                 inviter_id: str, inviter_name: str) -> dict:
    """Mint one invite, notify, email, and log it. Returns a small result dict."""
    email = (email or "").strip().lower()
    focus = (focus or "").strip()
    token = new_token()
    notified = False
    with _db.session() as s:
        _db.create_invite(s, token=token, group_id=grp.id, group_title=grp.title,
                          email=email, focus=focus,
                          invited_by=inviter_id, invited_by_name=inviter_name,
                          ttl_hours=_settings.invite_ttl_hours)
        existing = _db.get_user_by_email(s, email)
        if existing is not None:
            _db.add_notification(
                s, learner_id=existing.learner_id(), kind="group_invite",
                title=f"{inviter_name} invited you to {grp.title}",
                body=(focus or "Open it to join the project."),
                group_id=grp.id, token=token)
            notified = True

    url = _invite_url(token)
    subject, html, text_body = invite_email(
        inviter=inviter_name, title=grp.title, join_url=url,
        focus=focus, join_code=grp.join_code)
    try:
        sent = bool(get_mailer(_settings).send(to=email, subject=subject,
                                               html=html, text=text_body))
    except Exception as exc:  # noqa: BLE001
        logger.warning("invite mail to %s failed: %s", email, exc)
        sent = False

    grp.tracer.emit(actor=et.SYSTEM, type=et.MEMBER_INVITED,
                    payload={"email": email, "invited_by": inviter_name,
                             "focus": focus, "sent": sent, "notified": notified})
    return {"email": email, "sent": sent, "notified": notified, "invite_url": url}


@app.post("/api/group/{gid}/invite")
def group_invite(gid: str, body: InviteBody,
                 user: User | None = Depends(require_user)) -> dict:
    """Email one person a single-use link that joins them to this project."""
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    email = (body.email or "").strip().lower()
    if "@" not in email or len(email) > 320:
        raise HTTPException(status_code=400, detail="give a valid email address")

    out = _send_invite(grp, email=email, focus=(body.focus or ""),
                       inviter_id=lid, inviter_name=name)
    url, sent = out["invite_url"], out["sent"]
    if grp.project is not None and (body.name or "").strip():
        grp.project.ensure_participant((body.name or "").strip(),
                                       stated_focus=(body.focus or "").strip(),
                                       email=email)
        grp.save_project()
    return {"ok": True, "sent": bool(sent), "mailer": get_mailer(_settings).name,
            "invite_url": url, "state": _with_avatars(grp.snapshot())}


@app.get("/api/group/{gid}/invites")
def group_invites(gid: str, user: User | None = Depends(require_user)) -> dict:
    """Who has been invited to this project and who has actually accepted."""
    _require_group(gid, user)
    with _db.session() as s:
        rows = _db.invites_for_group(s, gid)
    return {"invites": [r.to_public() for r in rows]}


@app.get("/join/{token}")
def join_link(token: str) -> RedirectResponse:
    """The link in the invitation email."""
    safe = "".join(c for c in (token or "") if c.isalnum() or c in "-_")[:128]
    return RedirectResponse(url=f"/#join={safe}", status_code=302)


@app.post("/api/group/invite/accept")
def accept_invite(body: AcceptInviteBody,
                  user: User | None = Depends(require_user)) -> dict:
    """Redeem an invite token: the signed-in learner becomes a member."""
    lid, name = _identity(user)
    with _db.session() as s:
        row = _db.get_invite(s, (body.token or "").strip())
        if row is None:
            raise HTTPException(status_code=404,
                                detail="this invite link is invalid, expired, or already used")
        gid, focus, group_title = row.group_id, row.focus, row.group_title
        _db.accept_invite(s, row, lid)
        _db.mark_notifications_read(s, lid)

    grp = _groups.get(gid) or _groups.adopt(group_from_trace(gid, settings=_settings))
    if grp is None:
        raise HTTPException(status_code=404, detail="that project no longer exists")
    grp.add_member(lid, name, stated_focus=focus,
                   email=(getattr(user, "email", "") or ""))
    logger.info("learner %s joined group %s via invite link", lid, gid)
    return {"ok": True, "group_id": gid, "title": group_title,
            "state": _with_avatars(grp.snapshot())}


@app.get("/api/notifications")
def notifications(user: User | None = Depends(require_user)) -> dict:
    lid, _name = _identity(user)
    with _db.session() as s:
        rows = _db.notifications_for(s, lid)
        items = [r.to_public() for r in rows]
    return {"notifications": items,
            "unread": sum(1 for r in items if not r["read"])}


@app.post("/api/notifications/read")
def notifications_read(body: NotificationsReadBody,
                       user: User | None = Depends(require_user)) -> dict:
    lid, _name = _identity(user)
    with _db.session() as s:
        n = _db.mark_notifications_read(s, lid, body.ids or None)
    return {"ok": True, "marked": n}


@app.post("/api/group/join")
def group_join(body: GroupJoinBody, user: User | None = Depends(require_user)) -> dict:
    lid, name = _identity(user)
    grp = _groups.join(body.code, lid, name, email=(getattr(user, "email", "") or ""))
    if grp is None:
        raise HTTPException(status_code=404, detail="no group with that code")
    return {"state": _with_avatars(grp.snapshot())}


@app.get("/api/group/mine")
def group_mine(user: User | None = Depends(require_user)) -> dict:
    """Every group this learner has ever been in, live or finished."""
    lid, _name = _identity(user)
    out: dict[str, dict] = {}

    for g in _groups.groups_for(lid):
        out[g.id] = {"group_id": g.id, "title": g.title, "join_code": g.join_code,
                     "members": len(g.members), "past": False, "ts": None}

    store = JsonlTraceStore(_settings.traces_dir)
    for sid in store.list_sessions():
        if sid in out or not sid.startswith("grp_"):
            continue
        try:
            events = store.load(sid)
        except Exception:  # noqa: BLE001
            continue
        if not events or not participated(events, lid):
            continue
        started = events[0]
        joined = {e.payload.get("learner_id") for e in events
                  if e.type == et.MEMBER_JOINED and e.payload.get("learner_id")}
        out[sid] = {
            "group_id": sid,
            "title": started.payload.get("title") or "Untitled project",
            "join_code": started.payload.get("join_code") or "",
            "members": max(1, len(joined)),
            "past": True,
            "ts": started.ts,
        }

    groups = sorted(out.values(), key=lambda r: (r["past"], -(_ts_key(r["ts"]))))
    return {"groups": groups}


def _ts_key(ts) -> float:
    """Sort key for an ISO timestamp that may be missing. Live rows pass None."""
    if not ts:
        return 0.0
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return 0.0


@app.get("/api/group/{gid}/beliefs")
def group_beliefs(gid: str, user: User | None = Depends(require_user)) -> dict:
    """One learner model per MEMBER of this group (author ask, 2026-08-02)."""
    grp = _require_group(gid, user)
    me, _name = _identity(user)
    events, _total = grp.events_after(0)
    updates_by_learner = belief_updates_by_learner(events)
    blocks = []
    for lid, m in grp.members.items():
        coevo = shared_coevolution(lid, _settings.models_dir,
                                   enabled=_settings.mutual_modelling)
        skills = (coevo.models.get("ai_model_of_learner", {}) or {}).get("skills", {}) or {}
        seen = sum(int((v or {}).get("observations", 0) or 0) for v in skills.values())
        ev = coevo.evidence()
        ups = updates_by_learner.get(lid, [])
        blocks.append({
            "learner_id": lid,
            "name": m.get("name", "learner"),
            "is_me": lid == me,
            "enabled": coevo.enabled,
            "observations": seen,
            "evidence": ev,
            "cold_start": bool(ev["cold_start"]) and not ups,
            "models": coevo.models,
            "narrative": coevo.narrative(),
            "belief_updates": len(ups),
            "belief_updates_recent": ups[-12:],
            "sessions_seen": _sessions_seen(lid),
        })
    blocks.sort(key=lambda b: (not b["is_me"], b["name"].lower()))
    return {"enabled": _settings.mutual_modelling, "members": blocks}


def _sessions_seen(learner_id: str) -> int:
    """How many past sessions this learner's model has been distilled from."""
    try:
        return len(MemoryStore(_settings.memory_dir,
                               enabled=_settings.memory_enabled).sessions(learner_id))
    except Exception:  # noqa: BLE001
        return 0


@app.get("/api/group/{gid}/project")
def group_project(gid: str, user: User | None = Depends(require_user)) -> dict:
    """The Planner's durable project model: phase, roster, questions, assignments."""
    grp = _require_group(gid, user)
    return {"project": grp.project_public(), "deadline": grp.deadline,
            "days_left": _days_left(grp.deadline), "title": grp.title}


def _days_left(deadline: str) -> int | None:
    from ..orchestration.project import days_until
    return days_until(deadline)


@app.get("/api/group/{gid}/events")
def group_events(gid: str, after: int = 0, user: User | None = Depends(require_user)) -> dict:
    grp = _require_group(gid, user)
    events, total = grp.events_after(max(0, after))
    return {"events": events, "total": total, "state": _with_avatars(grp.snapshot())}


@app.post("/api/group/{gid}/message")
def group_message(gid: str, body: MessageBody, user: User | None = Depends(require_user)) -> dict:
    grp = _require_group(gid, user)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="empty message")
    lid, name = _identity(user)
    if grp.agent_mode:
        return _group_turn(grp, lambda: grp.invoke(lid, name, text))
    grp.chat(lid, name, text)
    return {"state": _with_avatars(grp.snapshot())}


@app.post("/api/group/{gid}/hint")
def group_hint(gid: str, user: User | None = Depends(require_user)) -> dict:
    """/hint in the group composer: the same ladder and Solver-reserved turn as personal chat."""
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    return _group_turn(grp, lambda: grp.hint(lid, name))


@app.post("/api/group/{gid}/mode")
def group_mode(gid: str, body: GroupModeBody, user: User | None = Depends(require_user)) -> dict:
    grp = _require_group(gid, user)
    _lid, name = _identity(user)
    grp.set_mode(bool(body.agent_mode), name=name)
    return {"state": _with_avatars(grp.snapshot())}


@app.post("/api/group/{gid}/invoke")
def group_invoke(gid: str, body: MessageBody, user: User | None = Depends(require_user)) -> dict:
    """/learnloop, the member explicitly calls the studio into the chat."""
    grp = _require_group(gid, user)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="tell the agents what you need")
    lid, name = _identity(user)
    return _group_turn(grp, lambda: grp.invoke(lid, name, text))


@app.post("/api/group/{gid}/correct")
def group_correct(gid: str, body: CorrectionBody,
                  user: User | None = Depends(require_user)) -> dict:
    """BUILD ITEM B1 (RQ2): the group's Challenge affordance."""
    grp = _require_group(gid, user)
    text = (body.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="say what you think is wrong")
    lid, name = _identity(user)
    agent = (body.agent or "").strip().lower()
    return _group_turn(grp, lambda: grp.correct(lid, name, text, agent=agent))


@app.post("/api/group/{gid}/subgoal")
def group_subgoal(gid: str, body: SubGoalBody,
                  user: User | None = Depends(require_user)) -> dict:
    """BUILD ITEM B3 (RQ4): a member takes, hands over, or releases a sub-goal."""
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    try:
        out = grp.take_sub_goal(lid, name, (body.id or "").strip(),
                                owner=body.owner, status=(body.status or "").strip())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**out, "state": _with_avatars(grp.snapshot())}


@app.post("/api/group/{gid}/project")
def group_project_edit(gid: str, body: ProjectEditBody,
                       user: User | None = Depends(require_user)) -> dict:
    """Edit the project details and/or sub-goals from the Plan panel."""
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    try:
        out = grp.edit_project(lid, name, details=body.details, sub_goals=body.sub_goals)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**out, "project": grp.project_public(), "state": _with_avatars(grp.snapshot())}


@app.post("/api/group/{gid}/contribute")
def group_contribute(gid: str, user: User | None = Depends(require_user)) -> dict:
    """A member clicked the 'an agent wants to contribute' bubble."""
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    if grp.pending_offer is None:
        raise HTTPException(status_code=409, detail="no contribution is pending")
    return _group_turn(grp, lambda: grp.contribute(lid, name))


@app.post("/api/group/{gid}/code")
def group_code(gid: str, body: CodeBody, user: User | None = Depends(require_user)) -> dict:
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    if body.language:
        try:
            grp.set_language(lid, body.language, name=name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    grp.set_code(lid, body.code, name=name)
    return {"state": _with_avatars(grp.snapshot())}


@app.post("/api/group/{gid}/run")
def group_run(gid: str, body: RunBody, user: User | None = Depends(require_user)) -> dict:
    grp = _require_group(gid, user)
    lid, name = _identity(user)
    if body.language:
        try:
            grp.set_language(lid, body.language, name=name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if body.code is not None:
        grp.set_code(lid, body.code, name=name)
    return _group_turn(grp, lambda: grp.run_code(lid, name))


@app.post("/api/career")
def career(user: User | None = Depends(require_user)) -> dict:
    """Career recommendations from the belief state + chat history."""
    lid, name = _identity(user)
    profile = ({"name": user.name, "experience": user.experience,
                "goals": user.goals, "interests": user.interests} if user else {})
    coevo = _learner_coevo(user)

    lines, source = history_from_traces(JsonlTraceStore(_settings.traces_dir), lid)

    try:
        text = career_advice(_get_career_llm(), profile=profile,
                             models=coevo.models if coevo.enabled else None,
                             history_lines=lines, history_source=source)
    except Exception as exc:  # noqa: BLE001
        logger.warning("career advice error: %s", exc, exc_info=True)
        raise HTTPException(status_code=502, detail=f"career mentor unavailable: {exc}") from exc
    fit = fit_scores(coevo.models if coevo.enabled else None)
    entry = {"ts": datetime.now().isoformat(timespec="seconds"),
             "markdown": text, "source": source,
             "history_lines": len(lines), "fit": fit}
    try:
        _careers.add(lid, entry)
    except OSError as exc:  # noqa: BLE001
        logger.warning("could not store career analysis: %s", exc)
    return {"markdown": text, "source": source,
            "history_lines": len(lines), "fit": fit, "ts": entry["ts"]}


@app.get("/api/career/history")
def career_history(user: User | None = Depends(require_user)) -> dict:
    """Past analyses, newest first, plus the fit split as it stands right now."""
    lid, _name = _identity(user)
    coevo = _learner_coevo(user)
    rows = _careers.list(lid)
    return {"analyses": list(reversed(rows)),
            "current_fit": fit_scores(coevo.models if coevo.enabled else None)}


@app.get("/api/settings")
def get_prefs(user: User | None = Depends(require_user)) -> dict:
    lid, _name = _identity(user)
    return {"prefs": _prefs.get(lid),
            "options": {"difficulties": list(DIFFICULTIES),
                        "tones": list(TONES), "languages": list(LANGUAGES)}}


@app.put("/api/settings")
def put_prefs(body: PrefsBody, user: User | None = Depends(require_user)) -> dict:
    lid, _name = _identity(user)
    return {"prefs": _prefs.put(lid, body.prefs or {})}


_HISTORY_TITLE_BUDGET = 8


@app.get("/api/history")
def history(user: User | None = Depends(require_user)) -> dict:
    """Every past session in which this learner typed something or ran code."""
    lid, _name = _identity(user)
    store = JsonlTraceStore(_settings.traces_dir)
    rows = []
    for sid in store.list_sessions():
        try:
            events = store.load(sid)
        except Exception:  # noqa: BLE001
            continue
        if not participated(events, lid) or not has_real_input(events):
            continue
        started = events[0]
        is_group = started.payload.get("mode") == "group" or sid.startswith("grp_")
        rows.append({
            "events": events, "started": started,
            "session_id": sid, "is_group": is_group,
        })
    rows.sort(key=lambda r: r["started"].ts, reverse=True)

    out, spent = [], 0
    for r in rows:
        events, started, sid = r["events"], r["started"], r["session_id"]
        group_title = started.payload.get("title")
        if r["is_group"] and group_title:
            title = group_title
        else:
            sig = content_signature(events)
            title = _titles.cached(sid, sig)
            if title is None and spent < _HISTORY_TITLE_BUDGET:
                title = generate_title(_get_title_llm(), events)
                _titles.store(sid, sig, title, "llm")
                spent += 1
            elif title is None:
                title = deterministic_title(events)
        msgs = [e for e in events if e.type == et.LEARNER_MESSAGE]
        out.append({
            "session_id": sid,
            "kind": "group" if r["is_group"] else "personal",
            "started": started.ts,
            "engine": started.payload.get("engine", "studio"),
            "language": started.payload.get("language", "python"),
            "title": title,
            "messages": len(msgs),
        })
    return {"sessions": out}


@app.get("/api/history/{sid}")
def history_session(sid: str, user: User | None = Depends(require_user)) -> dict:
    lid, _name = _identity(user)
    store = JsonlTraceStore(_settings.traces_dir)
    events = store.load(sid)
    if not events:
        raise HTTPException(status_code=404, detail="no such session")
    if not participated(events, lid):
        raise HTTPException(status_code=403, detail="you were not part of this session")
    return {"events": [e.to_dict() for e in events]}


@app.get("/api/memory")
def memory_view(user: User | None = Depends(require_user)) -> dict:
    """Distilled per-session summaries, each with a rendered one-line recap."""
    lid, _name = _identity(user)
    mem = MemoryStore(_settings.memory_dir, enabled=_settings.memory_enabled,
                      settings=_settings)
    rows = []
    for s in mem.sessions(lid):
        row = dict(s)
        try:
            row["summary"] = memory_summary_line(s).lstrip("- ").strip()
        except Exception:  # noqa: BLE001
            row["summary"] = ""
        rows.append(row)
    return {"enabled": mem.enabled, "sessions": rows}


@app.exception_handler(Exception)
def _unhandled(_request, exc: Exception) -> JSONResponse:  # pragma: no cover
    logger.exception("unhandled error")
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
