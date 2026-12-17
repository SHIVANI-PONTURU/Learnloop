"""Database layer for the web platform (users, auth sessions, student profiles)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Integer, String, Text,
                        create_engine, select)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session as OrmSession, mapped_column, sessionmaker

from ..config import Settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(300))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    goals: Mapped[str] = mapped_column(Text, default="")
    interests: Mapped[str] = mapped_column(Text, default="")
    experience: Mapped[str] = mapped_column(String(40), default="beginner")
    prefs: Mapped[dict] = mapped_column(JSON, default=dict)

    def learner_id(self) -> str:
        return f"user_{self.id}"

    def to_public(self) -> dict:
        return {
            "id": self.id, "email": self.email, "name": self.name,
            "verified": self.verified, "goals": self.goals,
            "interests": self.interests, "experience": self.experience,
        }


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    token: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Avatar(Base):
    """A learner's chosen profile picture, so it follows them across machines."""

    __tablename__ = "avatars"
    learner_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), default="animal")
    style: Mapped[int] = mapped_column(Integer, default=0)
    ext: Mapped[str] = mapped_column(String(8), default="")
    version: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    def to_public(self) -> dict:
        """The small descriptor the browser renders from."""
        if self.kind == "photo":
            return {"kind": "photo", "v": self.version}
        return {"kind": "animal", "style": self.style}


class Onboarding(Base):
    """What the first-run questionnaire collected, per learner."""

    __tablename__ = "onboarding"
    learner_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    languages: Mapped[list] = mapped_column(JSON, default=list)
    topics: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    def to_public(self) -> dict:
        return {"completed": bool(self.completed),
                "languages": list(self.languages or []),
                "topics": dict(self.topics or {})}


class GroupInvite(Base):
    """An emailed invitation to join one group project (author ask, 2026-08-02)."""

    __tablename__ = "group_invites"
    token: Mapped[str] = mapped_column(String(128), primary_key=True)
    group_id: Mapped[str] = mapped_column(String(80), index=True)
    group_title: Mapped[str] = mapped_column(String(200), default="")
    email: Mapped[str] = mapped_column(String(320), index=True)
    focus: Mapped[str] = mapped_column(Text, default="")
    invited_by: Mapped[str] = mapped_column(String(80), default="")
    invited_by_name: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_by: Mapped[str] = mapped_column(String(80), default="")

    def to_public(self) -> dict:
        return {"token": self.token, "group_id": self.group_id,
                "group_title": self.group_title, "email": self.email,
                "focus": self.focus, "invited_by_name": self.invited_by_name,
                "accepted": self.accepted_at is not None}


class Notification(Base):
    """One item in a learner's bell menu."""

    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    learner_id: Mapped[str] = mapped_column(String(80), index=True)
    kind: Mapped[str] = mapped_column(String(40), default="group_invite")
    title: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    group_id: Mapped[str] = mapped_column(String(80), default="")
    token: Mapped[str] = mapped_column(String(128), default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    def to_public(self) -> dict:
        return {"id": self.id, "kind": self.kind, "title": self.title,
                "body": self.body, "group_id": self.group_id, "token": self.token,
                "read": bool(self.read),
                "created_at": self.created_at.isoformat() if self.created_at else ""}


class EmailToken(Base):
    __tablename__ = "email_tokens"
    token: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(30), default="verify")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Database:
    """Engine + session factory with the Postgres -> SQLite fallback."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.url = settings.database_url
        self.engine = self._connect()
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)

    def _connect(self):
        try:
            connect_args = {}
            if self.url.startswith("postgresql"):
                connect_args["connect_timeout"] = 3
            engine = create_engine(self.url, pool_pre_ping=True, connect_args=connect_args)
            with engine.connect():
                pass
            logger.info("database connected: %s", engine.url.render_as_string(hide_password=True))
            return engine
        except Exception as exc:  # noqa: BLE001
            if not self.settings.db_sqlite_fallback:
                raise
            sqlite_path = self.settings.data_dir / "learnloop.db"
            logger.warning(
                "PostgreSQL unreachable (%s: %s), falling back to SQLite at %s. "
                "Start your Postgres server (or set LEARNLOOP_DATABASE_URL) to use it.",
                type(exc).__name__, exc, sqlite_path)
            self.settings.data_dir.mkdir(parents=True, exist_ok=True)
            self.url = f"sqlite:///{sqlite_path}"
            return create_engine(self.url, connect_args={"check_same_thread": False})

    def session(self) -> OrmSession:
        return self.SessionLocal()

    def get_user_by_email(self, db: OrmSession, email: str) -> User | None:
        return db.scalar(select(User).where(User.email == email.lower().strip()))

    def search_users(self, db: OrmSession, q: str, *, limit: int = 8,
                     exclude_id: int | None = None) -> list[User]:
        """Registered people whose name or address STARTS WITH ``q``."""
        q = (q or "").strip().lower().replace("%", "").replace("_", "")
        if len(q) < 2:
            return []
        like = q + "%"
        stmt = (select(User)
                .where(User.email.ilike(like) | User.name.ilike(like))
                .order_by(User.name, User.email)
                .limit(max(1, min(int(limit or 8), 20))))
        rows = list(db.scalars(stmt))
        if exclude_id is not None:
            rows = [r for r in rows if r.id != exclude_id]
        return rows

    def get_user_by_token(self, db: OrmSession, token: str) -> User | None:
        if not token:
            return None
        sess = db.get(AuthSession, token)
        if sess is None:
            return None
        expires = sess.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < _utcnow():
            db.delete(sess)
            db.commit()
            return None
        return db.get(User, sess.user_id)

    def get_avatar(self, db: OrmSession, learner_id: str) -> Avatar | None:
        return db.get(Avatar, learner_id) if learner_id else None

    def avatar_public(self, db: OrmSession, learner_id: str) -> dict | None:
        """Descriptor for one learner, or ``None`` when they never chose one."""
        row = self.get_avatar(db, learner_id)
        return row.to_public() if row else None

    def avatars_for(self, db: OrmSession, learner_ids: list[str]) -> dict[str, dict]:
        """Descriptors for a whole member list in one query."""
        ids = [i for i in learner_ids if i]
        if not ids:
            return {}
        rows = db.scalars(select(Avatar).where(Avatar.learner_id.in_(ids))).all()
        return {r.learner_id: r.to_public() for r in rows}

    def set_avatar(self, db: OrmSession, learner_id: str, *, kind: str,
                   style: int | None = None, ext: str | None = None) -> Avatar:
        row = db.get(Avatar, learner_id)
        if row is None:
            row = Avatar(learner_id=learner_id)
        row.kind = kind
        if style is not None:
            row.style = int(style)
        if kind == "photo":
            row.ext = ext or row.ext or "png"
            row.version = int(row.version or 0) + 1
        row.updated_at = _utcnow()
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    def get_onboarding(self, db: OrmSession, learner_id: str) -> Onboarding | None:
        return db.get(Onboarding, learner_id) if learner_id else None

    def onboarding_public(self, db: OrmSession, learner_id: str) -> dict:
        """Always a dict, never None: "no row yet" and "skipped" both mean unfinished."""
        row = self.get_onboarding(db, learner_id)
        return row.to_public() if row else {"completed": False, "languages": [], "topics": {}}

    def set_onboarding(self, db: OrmSession, learner_id: str, *,
                       languages: list | None = None, topics: dict | None = None,
                       completed: bool | None = None) -> Onboarding:
        row = db.get(Onboarding, learner_id)
        if row is None:
            row = Onboarding(learner_id=learner_id, languages=[], topics={})
        if languages is not None:
            row.languages = list(languages)
        if topics is not None:
            row.topics = dict(topics)
        if completed is not None:
            row.completed = bool(completed)
        row.updated_at = _utcnow()
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    def create_invite(self, db: OrmSession, *, token: str, group_id: str,
                      group_title: str, email: str, focus: str = "",
                      invited_by: str = "", invited_by_name: str = "",
                      ttl_hours: int = 336) -> GroupInvite:
        row = GroupInvite(token=token, group_id=group_id, group_title=group_title[:200],
                          email=email.lower().strip()[:320], focus=(focus or "")[:2000],
                          invited_by=invited_by, invited_by_name=invited_by_name[:120],
                          expires_at=_utcnow() + timedelta(hours=ttl_hours))
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    def get_invite(self, db: OrmSession, token: str) -> GroupInvite | None:
        """A live invite, or None if it is unknown, expired, or already used."""
        if not token:
            return None
        row = db.get(GroupInvite, token)
        if row is None or row.accepted_at is not None:
            return None
        expires = row.expires_at
        if expires is not None and expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires is not None and expires < _utcnow():
            return None
        return row

    def accept_invite(self, db: OrmSession, row: GroupInvite, learner_id: str) -> GroupInvite:
        """Mark it used. Single-use by design: a forwarded link cannot add a crowd."""
        row.accepted_at = _utcnow()
        row.accepted_by = learner_id
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    def invites_for_group(self, db: OrmSession, group_id: str) -> list[GroupInvite]:
        return list(db.scalars(
            select(GroupInvite).where(GroupInvite.group_id == group_id)
            .order_by(GroupInvite.created_at)).all())

    def add_notification(self, db: OrmSession, *, learner_id: str, kind: str,
                         title: str, body: str = "", group_id: str = "",
                         token: str = "") -> Notification:
        row = Notification(learner_id=learner_id, kind=kind, title=title[:200],
                           body=(body or "")[:2000], group_id=group_id, token=token)
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    def notifications_for(self, db: OrmSession, learner_id: str,
                          limit: int = 30) -> list[Notification]:
        if not learner_id:
            return []
        return list(db.scalars(
            select(Notification).where(Notification.learner_id == learner_id)
            .order_by(Notification.created_at.desc()).limit(limit)).all())

    def mark_notifications_read(self, db: OrmSession, learner_id: str,
                                ids: list[int] | None = None) -> int:
        rows = db.scalars(select(Notification).where(
            Notification.learner_id == learner_id, Notification.read.is_(False))).all()
        touched = 0
        for r in rows:
            if ids and r.id not in ids:
                continue
            r.read = True
            db.add(r)
            touched += 1
        if touched:
            db.commit()
        return touched

    def create_auth_session(self, db: OrmSession, user: User, token: str, ttl_hours: int) -> AuthSession:
        sess = AuthSession(token=token, user_id=user.id,
                           expires_at=_utcnow() + timedelta(hours=ttl_hours))
        db.add(sess)
        db.commit()
        return sess

    def create_email_token(self, db: OrmSession, user: User, token: str,
                           purpose: str = "verify", ttl_hours: int = 48) -> EmailToken:
        t = EmailToken(token=token, user_id=user.id, purpose=purpose,
                       expires_at=_utcnow() + timedelta(hours=ttl_hours))
        db.add(t)
        db.commit()
        return t

    def consume_email_token(self, db: OrmSession, token: str, purpose: str = "verify") -> User | None:
        t = db.get(EmailToken, token)
        if t is None or t.purpose != purpose:
            return None
        expires = t.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        user = db.get(User, t.user_id) if expires >= _utcnow() else None
        db.delete(t)
        db.commit()
        return user
