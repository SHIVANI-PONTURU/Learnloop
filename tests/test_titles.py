"""History titles: empty-session filtering, deterministic fallback, LLM titling, and."""
from learnloop.llm.base import LLMResponse
from learnloop.web.titles import (TitleStore, content_signature,
                                  deterministic_title, generate_title,
                                  has_real_input)


class _Ev:
    def __init__(self, type, payload=None, actor="system", ts="2026-07-07T10:00:00"):
        self.type = type
        self.payload = payload or {}
        self.actor = actor
        self.ts = ts


def _empty_session():
    return [_Ev("session_started", {"engine": "studio", "learner_id": "alice"})]


def _canned_only():
    return [_Ev("session_started", {"learner_id": "alice"}),
            _Ev("learner_message", {"text": "Can you give me a hint?"}, actor="learner")]


def _real_session():
    return [
        _Ev("session_started", {"learner_id": "alice", "language": "python"}),
        _Ev("code_updated", {"code": "def fact(n):\n    r=0\n    return r"}),
        _Ev("tool_call", {"language": "python", "script": "def fact(n):\n    r=0\n    return r"}),
        _Ev("tool_result", {"returncode": 1, "stderr": "AssertionError: fact(0) -> 0"}),
        _Ev("learner_message", {"text": "why is my factorial returning zero?"}, actor="learner"),
    ]


def test_empty_and_canned_sessions_have_no_real_input():
    assert has_real_input(_empty_session()) is False
    assert has_real_input(_canned_only()) is False
    assert has_real_input(_real_session()) is True


def test_deterministic_title_prefers_real_question_then_error():
    assert "factorial" in deterministic_title(_real_session()).lower()
    ev = [e for e in _real_session() if e.type != "learner_message"]
    t = deterministic_title(ev)
    assert "Python" in t and "AssertionError" in t


class _StubLLM:
    def __init__(self):
        self.calls = 0
    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        self.calls += 1
        assert "name a programming tutoring session" in system.lower()
        return LLMResponse(text='"Factorial Off-by-One Bug"', model="stub")


def test_generate_title_strips_quotes_and_punctuation():
    assert generate_title(_StubLLM(), _real_session()) == "Factorial Off-by-One Bug"


def test_generate_title_falls_back_on_llm_error():
    class Boom:
        def complete(self, **kw): raise RuntimeError("no bedrock")
    assert "factorial" in generate_title(Boom(), _real_session()).lower()


def test_titlestore_caches_and_reuses_until_content_changes(tmp_path):
    store = TitleStore(tmp_path)
    llm = _StubLLM()
    events = _real_session()
    t1 = store.title_for("sess1", events, llm=llm, allow_llm=True)
    t2 = store.title_for("sess1", events, llm=llm, allow_llm=True)
    assert t1 == t2 == "Factorial Off-by-One Bug"
    assert llm.calls == 1

    events2 = events + [_Ev("learner_message", {"text": "now it fails on 5 too"}, actor="learner")]
    assert content_signature(events2) != content_signature(events)
    store.title_for("sess1", events2, llm=llm, allow_llm=True)
    assert llm.calls == 2


def test_titlestore_without_llm_uses_fallback_and_does_not_cache(tmp_path):
    store = TitleStore(tmp_path)
    t = store.title_for("sess2", _real_session(), llm=None, allow_llm=False)
    assert "factorial" in t.lower()
    assert store.cached("sess2", content_signature(_real_session())) is None
