"""The account type-ahead behind the group creation form (author ask, 2026-08-03)."""
from __future__ import annotations

from learnloop.config import Settings
from learnloop.web.db import Database, User


def _db(tmp_path):
    settings = Settings(data_dir=tmp_path, traces_dir=tmp_path / "traces",
                        costs_dir=tmp_path / "costs", models_dir=tmp_path / "models",
                        database_url=f"sqlite:///{tmp_path / 'test.db'}")
    db = Database(settings)
    with db.session() as s:
        s.add_all([
            User(email="shivani@example.com", name="Shivani Ponturu", password_hash="x"),
            User(email="shiv.other@example.com", name="Shiv Kumar", password_hash="x"),
            User(email="dharan@example.com", name="Dharan", password_hash="x"),
            User(email="ashish@example.com", name="Ashish", password_hash="x"),
        ])
        s.commit()
    return db


def _names(rows):
    return sorted(r.name for r in rows)


def test_a_name_prefix_finds_the_account(tmp_path):
    db = _db(tmp_path)
    with db.session() as s:
        assert _names(db.search_users(s, "shiv")) == ["Shiv Kumar", "Shivani Ponturu"]


def test_an_email_prefix_works_too(tmp_path):
    db = _db(tmp_path)
    with db.session() as s:
        assert _names(db.search_users(s, "dharan@")) == ["Dharan"]


def test_matching_is_a_PREFIX_not_a_substring(tmp_path):
    """The narrowing that keeps this from being a general enumeration surface: "ish" must not."""
    db = _db(tmp_path)
    with db.session() as s:
        assert db.search_users(s, "ish") == []


def test_a_one_character_query_returns_nothing(tmp_path):
    """An almost-empty box must never list the user table."""
    db = _db(tmp_path)
    with db.session() as s:
        assert db.search_users(s, "s") == []
        assert db.search_users(s, "") == []


def test_the_caller_can_exclude_themselves(tmp_path):
    """Row 0 of the creation form is the person creating it, who is already a member; offering."""
    db = _db(tmp_path)
    with db.session() as s:
        me = db.get_user_by_email(s, "shivani@example.com")
        assert _names(db.search_users(s, "shiv", exclude_id=me.id)) == ["Shiv Kumar"]


def test_a_wildcard_is_not_an_injection(tmp_path):
    """`%` in a LIKE pattern would match everything."""
    db = _db(tmp_path)
    with db.session() as s:
        assert db.search_users(s, "%%") == []
        assert db.search_users(s, "%a%") == []


def test_the_result_cap_holds(tmp_path):
    db = _db(tmp_path)
    with db.session() as s:
        assert len(db.search_users(s, "sh", limit=1)) == 1
