"""Resuming a session from its trace: state comes back, invariants survive."""
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.trace import event_types as et
from learnloop.web.group import GroupManager
from learnloop.web.rehydrate import (group_from_trace, index_join_codes,
                                     participated, session_from_trace)

_PLANNER_BID = ('{"planner": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.8, '
                '"draft": "What shall we tackle first?", "rationale": "kickoff"}}')


class StubLLM:
    model = "stub-model"

    def __init__(self, text=_PLANNER_BID):
        self._text = text
        self.calls = 0

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        self.calls += 1
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn",
                           usage={"input_tokens": 100, "output_tokens": 50})


class StubSandbox:
    name = "stub"

    def __init__(self, ok=False):
        self.ok = ok

    def run(self, code, *, timeout_s=None, language="python", stdin=None):
        if self.ok:
            return ExecutionResult(stdout="42", stderr="", returncode=0,
                                   timed_out=False, duration_s=0.01)
        return ExecutionResult(stdout="", stderr="NameError: name 'x' is not defined",
                               returncode=1, timed_out=False, duration_s=0.01)


def _settings(tmp_path):
    return Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                    models_dir=tmp_path / "models", memory_dir=tmp_path / "memory",
                    settings_dir=tmp_path / "prefs", data_dir=tmp_path,
                    projects_dir=tmp_path / "projects",
                    require_auth=False)


def _group(tmp_path, stub=None, sandbox=None, mgr=None):
    mgr = mgr or GroupManager(_settings(tmp_path))
    grp = mgr.create(title="Weather dashboard", details="Build a CLI weather app.",
                     owner_id="alice_id", owner_name="alice",
                     settings=_settings(tmp_path),
                     llm=stub or StubLLM(), bid_llm=stub or StubLLM(),
                     sandbox=sandbox or StubSandbox())
    return mgr, grp


def test_resumed_session_restores_code_ladder_turn_and_history(tmp_path):
    from learnloop.web.session import SessionManager
    s = _settings(tmp_path)
    stub = StubLLM()
    sess = SessionManager().create("studio", learner_id="user_1", settings=s,
                                   llm=stub, bid_llm=stub, sandbox=StubSandbox(ok=True))
    sess.agent.set_code("x = 41 + 1\nprint(x)")
    sess.agent.request_hint()
    sess.agent.request_hint()
    sess.agent.step("what is going on here?")
    before = sess.agent

    revived = session_from_trace(sess.id, settings=s, learner_id="user_1")
    assert revived is not None
    a = revived.agent
    assert a.state.code == before.state.code
    assert a.state.hint_level == 2
    assert a.state.turn_index == before.state.turn_index
    assert [h["role"] for h in a.state.history] == [h["role"] for h in before.state.history]
    assert a.state.speak_counts == before.state.speak_counts
    assert a.bidder.calls == len(a.cost_tracker.records) > 0
    assert a.cost_tracker.totals()["cost_usd"] == before.cost_tracker.totals()["cost_usd"]


def test_resume_keeps_run_evidence_only_while_it_matches_the_code(tmp_path):
    """The stale-evidence rule is the reason grounding means anything: a run that predates the."""
    from learnloop.web.session import SessionManager
    s = _settings(tmp_path)
    stub = StubLLM()
    sess = SessionManager().create("studio", learner_id="user_1", settings=s,
                                   llm=stub, bid_llm=stub, sandbox=StubSandbox(ok=True))
    sess.agent.set_code("print(42)")
    sess.agent.run_code()
    kept = session_from_trace(sess.id, settings=s, learner_id="user_1")
    assert kept.agent.last_result is not None
    assert kept.agent.last_result.ok
    assert kept.agent._last_evidence

    sess.agent.set_code("print(43)   # edited after running")
    dropped = session_from_trace(sess.id, settings=s, learner_id="user_1")
    assert dropped.agent.last_result is None
    assert dropped.agent._last_evidence == ()


def test_resume_restores_standing_dismissals(tmp_path):
    from learnloop.web.session import SessionManager
    s = _settings(tmp_path)
    stub = StubLLM()
    sess = SessionManager().create("studio", learner_id="user_1", settings=s,
                                   llm=stub, bid_llm=stub, sandbox=StubSandbox())
    sess.agent.dismiss("motivator")
    revived = session_from_trace(sess.id, settings=s, learner_id="user_1")
    assert "motivator" in revived.agent.state.dismissed_until


def test_baseline_sessions_are_not_resumed(tmp_path):
    """Condition A is a controlled comparison; rebuilding its history silently would muddy it, so."""
    from learnloop.web.session import SessionManager
    s = _settings(tmp_path)
    sess = SessionManager().create("baseline", learner_id="user_1", settings=s,
                                   llm=StubLLM(), sandbox=StubSandbox())
    assert session_from_trace(sess.id, settings=s, learner_id="user_1") is None


def test_participation_is_the_access_gate(tmp_path):
    from learnloop.web.session import SessionManager
    stub = StubLLM()
    sess = SessionManager().create("studio", learner_id="user_1",
                                   settings=_settings(tmp_path),
                                   llm=stub, bid_llm=stub, sandbox=StubSandbox())
    events = sess.store.load(sess.id)
    assert participated(events, "user_1")
    assert not participated(events, "someone_else")
    assert not participated([], "user_1")


def test_group_resumes_with_code_members_title_and_mode(tmp_path):
    s = _settings(tmp_path)
    mgr, grp = _group(tmp_path)
    mgr.join(grp.join_code, "bob_id", "bob")
    grp.chat("alice_id", "alice", "lets split the work")
    grp.set_mode(True, name="alice")
    code, gid = grp.join_code, grp.id

    revived = group_from_trace(gid, settings=s)
    assert revived is not None
    assert revived.join_code == code
    assert set(revived.members) == {"alice_id", "bob_id"}
    assert revived.members["bob_id"]["name"] == "bob"
    assert revived.title == "Weather dashboard"
    assert revived.agent_mode is True
    assert [c["text"] for c in revived.chat_log] == ["lets split the work"]
    assert revived.settings.planner_approval_gate is False


def test_join_code_still_works_after_a_restart(tmp_path):
    """The author's report: after restarting the server the code said 'no group with that code'."""
    s = _settings(tmp_path)
    _mgr, grp = _group(tmp_path)
    code, gid = grp.join_code, grp.id

    restarted = GroupManager(s)
    assert restarted.get(gid) is None
    joined = restarted.join(code.lower(), "bob_id", "bob")
    assert joined is not None and joined.id == gid
    assert joined.is_member("bob_id")
    assert restarted.get(gid) is joined
    assert restarted.join("NOPE99", "eve_id", "eve") is None


def test_join_code_index_reads_one_line_per_trace(tmp_path):
    s = _settings(tmp_path)
    _mgr, grp = _group(tmp_path)
    index = index_join_codes(s)
    assert index.get(grp.join_code.upper()) == grp.id


def test_resumed_group_can_run_another_turn(tmp_path):
    s = _settings(tmp_path)
    _mgr, grp = _group(tmp_path)
    gid = grp.id
    grp.chat("alice_id", "alice", "where do we start?")

    revived = group_from_trace(gid, settings=s)
    revived.orch.llm = revived.orch.bid_llm = StubLLM()
    revived.orch.sandbox = StubSandbox()
    r = revived.invoke("alice_id", "alice", "how should we split this?")
    assert r.winner == "planner"
    events = revived.store.load(gid)
    assert sum(1 for e in events if e.type == et.SESSION_STARTED) == 1
    assert any(e.type == et.TUTOR_MESSAGE for e in events)
