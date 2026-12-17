"""Cross-session memory: deterministic distillation from the trace, per-learner storage, and."""
from learnloop.memory import MemoryStore, distill_session, summary_line


class _Ev:
    def __init__(self, type, payload=None, actor="system", ts="2026-07-06T10:00:00"):
        self.type = type
        self.payload = payload or {}
        self.actor = actor
        self.ts = ts


def _session_events():
    return [
        _Ev("session_started", {"engine": "studio", "learner_id": "alice"}),
        _Ev("task_loaded", {"title": "Factorial"}),
        _Ev("learner_message", {"text": "where do I start?"}, actor="learner"),
        _Ev("tool_call", {"language": "python"}),
        _Ev("tool_result", {"returncode": 1, "stderr": "AssertionError: expected 1"}),
        _Ev("hint_escalated", {"from_level": 0, "to_level": 1}),
        _Ev("tutor_message", {"agent": "debugger", "text": "what does the error say?"},
            actor="debugger"),
        _Ev("tool_call", {"language": "python"}),
        _Ev("tool_result", {"returncode": 0, "stderr": ""}),
    ]


def test_distill_captures_the_session_shape():
    s = distill_session("sess1", _session_events())
    assert s["task"] == "Factorial"
    assert s["languages"] == ["python"]
    assert s["runs"] == 2 and s["failing_runs"] == 1
    assert s["error_signatures"] == ["AssertionError"]
    assert s["max_hint_level"] == 1
    assert s["agents_spoken"] == {"debugger": 1}
    assert s["outcome"] == "solved"
    assert "Factorial" in summary_line(s)


def test_sessions_with_no_learner_activity_are_not_remembered():
    assert distill_session("empty", [_Ev("session_started")]) is None


def test_store_roundtrip_idempotent_and_context_block(tmp_path):
    mem = MemoryStore(tmp_path, enabled=True)
    mem.remember_session("alice", "sess1", _session_events())
    mem.remember_session("alice", "sess1", _session_events())
    assert len(mem.sessions("alice")) == 1
    assert mem.known_sessions("alice") == {"sess1"}
    block = mem.context_block("alice")
    assert "[PAST SESSIONS]" in block and "Factorial" in block
    assert mem.context_block("bob") == ""


def test_disabled_memory_is_a_complete_noop(tmp_path):
    mem = MemoryStore(tmp_path, enabled=False)
    assert mem.remember_session("alice", "sess1", _session_events()) is None
    assert mem.context_block("alice") == ""
    assert mem.sessions("alice") == []


def test_recap_is_off_without_a_model_id(tmp_path):
    """Both switches are required."""
    from learnloop.config import Settings
    from learnloop.memory import MemoryStore
    s = Settings(memory_llm_summary=True, memory_summary_model="")
    mem = MemoryStore(tmp_path, enabled=True, settings=s)
    assert mem._llm_recap({"mode": "personal", "task": "t", "languages": ["python"],
                           "runs": 0, "failing_runs": 0, "error_signatures": [],
                           "max_hint_level": 0, "learner_messages": 1,
                           "corrections": 0, "outcome": "no_runs"}, []) == ""


def test_recap_is_off_without_settings(tmp_path):
    """The offline tests construct MemoryStore with no Settings; that must stay network-free."""
    from learnloop.memory import MemoryStore
    mem = MemoryStore(tmp_path, enabled=True)
    assert mem._llm_recap({"mode": "personal", "task": "t", "languages": ["python"],
                           "runs": 0, "failing_runs": 0, "error_signatures": [],
                           "max_hint_level": 0, "learner_messages": 1,
                           "corrections": 0, "outcome": "no_runs"}, []) == ""


def test_bare_model_id_is_refused_not_sent():
    """Mantle 404s on an unprefixed id, so it is caught before the request."""
    from learnloop.llm.mantle_small import complete_small
    assert complete_small("hi", model="gemma-4b", region="us-east-1") == ""


def test_empty_model_id_short_circuits():
    from learnloop.llm.mantle_small import complete_small
    assert complete_small("hi", model="", region="us-east-1") == ""


def test_non_claude_id_without_a_key_fails_soft(monkeypatch):
    """A side task must never raise into a turn or a page load."""
    from learnloop.llm import mantle_small
    monkeypatch.delenv("AWS_BEARER_TOKEN_BEDROCK", raising=False)
    monkeypatch.delenv("BEDROCK_API_KEY", raising=False)
    assert mantle_small.complete_small("hi", model="google.some-small-model",
                                       region="us-east-1") == ""
