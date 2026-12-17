"""Per-learner preferences: validation, tone/difficulty context block, storage."""
from learnloop.web.prefs import (DEFAULTS, PrefsStore, prefs_context_block,
                                 validate)


def test_validate_keeps_illegal_values_out():
    out = validate({"tone": "sarcastic", "difficulty": "impossible",
                    "language": "cobol", "idle_nudge_s": 2, "max_session_llm_calls": 99999},
                   DEFAULTS)
    assert out["tone"] == "socratic"
    assert out["difficulty"] == "beginner" and out["language"] == "python"
    assert out["idle_nudge_s"] == 15
    assert out["max_session_llm_calls"] == 2000


def test_validate_accepts_legal_values():
    out = validate({"tone": "step_by_step", "difficulty": "advanced",
                    "language": "java", "hints_enabled": False},
                   DEFAULTS)
    assert out["tone"] == "step_by_step"
    assert out["language"] == "java" and out["hints_enabled"] is False


def test_partial_update_preserves_other_fields():
    once = validate({"language": "java"}, DEFAULTS)
    assert once["language"] == "java" and once["difficulty"] == "beginner"
    twice = validate({"tone": "formal"}, once)
    assert twice["tone"] == "formal" and twice["language"] == "java"


def test_no_theme_field_anywhere():
    """The theme is NOT a server-side preference, and must not become one."""
    assert "theme" not in DEFAULTS
    assert "theme" not in validate({}, DEFAULTS)


def test_stored_theme_is_ignored_not_rejected(tmp_path):
    """A settings file from before the theme system was removed must still load."""
    store = PrefsStore(tmp_path)
    store._path("alice").write_text(
        '{"theme": "pandas", "language": "r", "tone": "formal"}', encoding="utf-8")
    got = store.get("alice")
    assert "theme" not in got
    assert got["language"] == "r" and got["tone"] == "formal"


def test_no_integrations_field_remains():
    assert "integrations" not in DEFAULTS
    assert "integrations" not in validate({"integrations": {"canvas": {}}}, DEFAULTS)


def test_prefs_context_block_is_explicit_and_ablatable():
    assert prefs_context_block(DEFAULTS) == ""
    block = prefs_context_block({"difficulty": "advanced", "tone": "simple",
                                 "explanations_enabled": False})
    assert "[LEARNER PREFERENCES]" in block
    assert "ADVANCED" in block and "SIMPLEST" in block
    assert "explanations minimal" in block


def test_store_roundtrip_per_learner(tmp_path):
    store = PrefsStore(tmp_path)
    store.put("alice", {"language": "r", "tone": "formal"})
    assert store.get("alice")["language"] == "r"
    assert store.get("alice")["tone"] == "formal"
    assert store.get("bob")["language"] == "python"
