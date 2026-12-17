"""Group chat sessions: chat is agent-free, /learnloop invokes a turn, the offer is."""
from learnloop.config import Settings
from learnloop.execution.runner import ExecutionResult
from learnloop.llm.base import LLMResponse
from learnloop.trace import event_types as et
from learnloop.trace.verify import check_one_speaker
from learnloop.web.group import GroupManager

_PLANNER_BID = (
    '{"planner": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.8, '
    '"draft": "Shall we sketch the first step of the project?", "rationale": "kickoff"}}'
)


class StubLLM:
    model = "stub-model"

    def __init__(self, text=_PLANNER_BID):
        self._text = text
        self.calls = 0

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        self.calls += 1
        return LLMResponse(text=self._text, model=self.model, stop_reason="end_turn", usage={})


class StubSandbox:
    name = "stub"

    def __init__(self, ok=False):
        self.ok = ok

    def run(self, code, *, timeout_s=None, language="python"):
        if self.ok:
            return ExecutionResult(stdout="all tests passed", stderr="", returncode=0,
                                   timed_out=False, duration_s=0.01)
        return ExecutionResult(stdout="", stderr="NameError: name 'x' is not defined",
                               returncode=1, timed_out=False, duration_s=0.01)


def _settings(tmp_path):
    return Settings(traces_dir=tmp_path / "traces", costs_dir=tmp_path / "costs",
                    models_dir=tmp_path / "models", data_dir=tmp_path,
                    projects_dir=tmp_path / "projects",
                    planner_approval_gate=False)


def _group(tmp_path, stub=None, sandbox=None):
    mgr = GroupManager()
    grp = mgr.create(title="Weather dashboard", details="Build a CLI weather app.",
                     owner_id="alice_id", owner_name="alice",
                     settings=_settings(tmp_path),
                     llm=stub or StubLLM(), bid_llm=stub or StubLLM(),
                     sandbox=sandbox or StubSandbox())
    return mgr, grp


def test_create_loads_project_as_task_and_owner_joins(tmp_path):
    _mgr, grp = _group(tmp_path)
    events = grp.store.load(grp.id)
    task = next(e for e in events if e.type == et.TASK_LOADED)
    assert task.payload["title"] == "Weather dashboard"
    assert "weather app" in task.payload["statement"].lower()
    assert grp.is_member("alice_id")
    assert len(grp.join_code) == 6


def test_join_by_code_adds_member_and_is_logged(tmp_path):
    mgr, grp = _group(tmp_path)
    got = mgr.join(grp.join_code.lower(), "bob_id", "bob")
    assert got is grp and grp.is_member("bob_id")
    events = grp.store.load(grp.id)
    assert any(e.type == et.MEMBER_JOINED and e.payload["name"] == "bob" for e in events)
    assert mgr.join("NOPE99", "eve_id", "eve") is None


def test_plain_chat_never_calls_the_llm_and_carries_identity(tmp_path):
    stub = StubLLM()
    _mgr, grp = _group(tmp_path, stub=stub)
    grp.chat("alice_id", "alice", "hey team, I pushed some ideas")
    grp.chat("bob_id", "bob", "nice, looking now")
    assert stub.calls == 0
    events = grp.store.load(grp.id)
    msgs = [e for e in events if e.type == et.LEARNER_MESSAGE]
    assert [m.payload["learner"] for m in msgs] == ["alice", "bob"]
    assert not any(e.type == et.BID for e in events)


def test_small_talk_raises_no_offer_but_failing_run_does(tmp_path):
    _mgr, grp = _group(tmp_path, sandbox=StubSandbox(ok=False))
    grp.chat("alice_id", "alice", "ok cool")
    assert grp.pending_offer is None
    grp.set_code("alice_id", "print(x)")
    grp.run_code("alice_id", "alice")
    assert grp.pending_offer is not None
    assert "debugger" in grp.pending_offer["agents"]
    events = grp.store.load(grp.id)
    assert any(e.type == et.AGENT_OFFER for e in events)


def test_invoke_runs_a_turn_with_the_callers_identity(tmp_path):
    stub = StubLLM()
    _mgr, grp = _group(tmp_path, stub=stub)
    r = grp.invoke("alice_id", "alice", "how should we split the work?")
    assert stub.calls >= 1
    assert r.winner == "planner"
    events = grp.store.load(grp.id)
    msg = next(e for e in events if e.type == et.LEARNER_MESSAGE)
    assert msg.payload["learner"] == "alice"
    ok, problems = check_one_speaker(events)
    assert ok, problems


def test_contribute_consumes_the_offer_and_spends_llm_only_then(tmp_path):
    stub = StubLLM('{"debugger": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.9, '
                   '"draft": "What does the NameError point at?", "rationale": "failing run"}}')
    _mgr, grp = _group(tmp_path, stub=stub, sandbox=StubSandbox(ok=False))
    grp.set_code("alice_id", "print(x)")
    grp.run_code("alice_id", "alice")
    assert stub.calls == 0
    r = grp.contribute("bob_id", "bob")
    assert stub.calls >= 1 and r.winner == "debugger"
    assert grp.pending_offer is None
    try:
        grp.contribute("bob_id", "bob")
        raise AssertionError("second contribute should fail")
    except ValueError:
        pass


def test_belief_states_are_per_member_never_merged(tmp_path):
    _mgr, grp = _group(tmp_path)
    grp.invoke("alice_id", "alice", "what next?")
    coevo_alice = grp.orch.coevo
    grp.invoke("bob_id", "bob", "and after that?")
    coevo_bob = grp.orch.coevo
    assert coevo_alice is not coevo_bob


def test_contribute_driver_message_is_hidden_from_chat(tmp_path):
    stub = StubLLM('{"debugger": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.9, '
                   '"draft": "What does the NameError point at?", "rationale": "failing run"}}')
    _mgr, grp = _group(tmp_path, stub=stub, sandbox=StubSandbox(ok=False))
    grp.set_code("alice_id", "print(x)")
    grp.run_code("alice_id", "alice")
    grp.contribute("bob_id", "bob")
    events = grp.store.load(grp.id)
    driver = next(e for e in events if e.type == et.LEARNER_MESSAGE
                  and "accepted an agent's offer" in e.payload.get("text", ""))
    assert driver.payload.get("hidden") is True


def test_code_update_carries_the_members_name(tmp_path):
    _mgr, grp = _group(tmp_path)
    grp.set_code("alice_id", "x = 1", name="alice")
    events = grp.store.load(grp.id)
    upd = next(e for e in events if e.type == et.CODE_UPDATED)
    assert upd.payload.get("learner") == "alice"


def test_agent_mode_toggle_is_logged_and_run_auto_speaks(tmp_path):
    stub = StubLLM('{"debugger": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.9, '
                   '"draft": "Where is x defined before that print?", "rationale": "failing run"}}')
    _mgr, grp = _group(tmp_path, stub=stub, sandbox=StubSandbox(ok=False))
    grp.set_mode(True, name="alice")
    assert grp.agent_mode and grp.snapshot()["agent_mode"] is True
    events = grp.store.load(grp.id)
    assert any(e.type == et.GROUP_MODE_CHANGED and e.payload["agent_mode"] for e in events)
    grp.set_code("alice_id", "print(x)", name="alice")
    grp.run_code("alice_id", "alice")
    assert grp.pending_offer is None
    events = grp.store.load(grp.id)
    spoken = [e for e in events if e.type == et.TUTOR_MESSAGE]
    assert spoken and spoken[-1].payload["agent"] == "debugger"
    driver = next(e for e in events if e.type == et.LEARNER_MESSAGE)
    assert driver.payload.get("hidden") is True
    ok, problems = check_one_speaker(events)
    assert ok, problems


def test_group_hint_climbs_ladder_and_reserves_the_solver(tmp_path):
    stub = StubLLM('{"solver": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.9, '
                   '"draft": "Which name does the error say is missing?", "rationale": "hint"}}')
    _mgr, grp = _group(tmp_path, stub=stub, sandbox=StubSandbox(ok=False))
    grp.set_code("alice_id", "print(x)")
    grp.run_code("alice_id", "alice")
    grp.invoke("alice_id", "alice", "/we are starting")
    r = grp.hint("bob_id", "bob")
    events = grp.store.load(grp.id)
    assert any(e.type == et.HINT_ESCALATED for e in events)
    assert r.winner == "solver"
    decision = [e for e in events if e.type == et.ARBITRATION_DECISION][-1]
    assert decision.payload["eligible"] == ["solver"]


def test_a_hint_turn_is_never_rescued_by_the_motivator(tmp_path):
    """Author report, 2026-08-04."""
    stub = StubLLM('{"solver": {"wants_to_speak": false}, '
                   '"motivator": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.9, '
                   '"draft": "You are doing great, keep going!", "rationale": "rescue"}}')
    _mgr, grp = _group(tmp_path, stub=stub, sandbox=StubSandbox(ok=False))
    grp.set_code("alice_id", "print(x)")
    grp.run_code("alice_id", "alice")
    grp.invoke("alice_id", "alice", "/we are starting")
    mot_bids = lambda: sum(e.type == et.BID and e.payload["agent"] == "motivator"
                           for e in grp.store.load(grp.id))
    before = mot_bids()
    r = grp.hint("bob_id", "bob")

    assert r.winner != "motivator"
    events = grp.store.load(grp.id)
    decision = [e for e in events if e.type == et.ARBITRATION_DECISION][-1]
    assert decision.payload["reason"] != "silence_rescue"
    assert mot_bids() == before


def test_an_ordinary_silent_turn_is_still_rescued(tmp_path):
    """The narrowing is to RESERVED turns only."""
    stub = StubLLM('{"planner": {"wants_to_speak": false}, '
                   '"motivator": {"wants_to_speak": true, "salience": 0.5, "confidence": 0.6, '
                   '"draft": "Still with you all.", "rationale": "rescue"}}')
    _mgr, grp = _group(tmp_path, stub=stub)
    r = grp.invoke("alice_id", "alice", "hmm")
    assert r.winner == "motivator"


def test_silence_rescue_motivator_answers_when_all_abstain(tmp_path):
    stub = StubLLM('{"planner": {"wants_to_speak": false}, '
                   '"motivator": {"wants_to_speak": true, "salience": 0.5, "confidence": 0.6, '
                   '"draft": "Still with you all, want a hint or an explanation?", "rationale": "rescue"}}')
    _mgr, grp = _group(tmp_path, stub=stub)
    r = grp.invoke("alice_id", "alice", "hmm")
    assert r.winner == "motivator" and "Still with you" in (r.message or "")
    events = grp.store.load(grp.id)
    decision = [e for e in events if e.type == et.ARBITRATION_DECISION][-1]
    assert decision.payload["reason"] == "silence_rescue"
    ok, problems = check_one_speaker(events)
    assert ok, problems


_PLANNER_WITH_UPDATE = (
    '{"planner": {"wants_to_speak": true, "salience": 0.9, "confidence": 0.8, '
    '"draft": "Who is handling the API calls?", "rationale": "scoping", '
    '"project_update": {"phase": "assigned", "open_questions": ["which API?"], '
    '"assignments": [{"owner": "alice", "task": "everything"}]}}}'
)


def _project_group(tmp_path, stub=None, **kw):
    mgr = GroupManager()
    grp = mgr.create(title="Weather dashboard", details="Build a CLI weather app.",
                     owner_id="alice_id", owner_name="alice",
                     settings=_settings(tmp_path),
                     llm=stub or StubLLM(), bid_llm=stub or StubLLM(),
                     sandbox=StubSandbox(), **kw)
    return mgr, grp


def test_deadline_and_headcount_are_captured_and_exposed(tmp_path):
    _mgr, grp = _project_group(tmp_path, deadline="2026-12-01", expected_people=3)
    snap = grp.snapshot()
    assert snap["deadline"] == "2026-12-01"
    assert snap["expected_people"] == 3
    assert snap["days_left"] is not None
    task = next(e for e in grp.store.load(grp.id) if e.type == et.TASK_LOADED)
    assert "2026-12-01" in task.payload["statement"]


def test_creation_seeds_the_roster_from_the_form(tmp_path):
    _mgr, grp = _project_group(tmp_path, participants=[
        {"name": "alice", "email": "", "focus": "the parser"},
        {"name": "bob", "email": "b@x.com", "focus": "the UI"}])
    people = {p["name"]: p for p in grp.project_public()["participants"]}
    assert people["bob"]["stated_focus"] == "the UI"
    assert grp.project_public()["participants"].__len__() == 2


def test_joining_adds_the_member_to_the_planner_roster(tmp_path):
    mgr, grp = _project_group(tmp_path)
    mgr.join(grp.join_code, "bob_id", "bob")
    names = [p["name"] for p in grp.project_public()["participants"]]
    assert "bob" in names


def test_premature_assignment_is_refused_end_to_end(tmp_path):
    """The model asks to assign work on turn 1; the gate must hold in a real turn."""
    stub = StubLLM(_PLANNER_WITH_UPDATE)
    _mgr, grp = _project_group(tmp_path, stub=stub)
    grp.invoke("alice_id", "alice", "/learnloop what should we build?")
    assert grp.project.phase != "assigned"
    assert not grp.project.has_assignments()
    events = grp.store.load(grp.id)
    upd = [e for e in events if e.type == et.PROJECT_STATE_UPDATED]
    assert upd, "the accepted part of the update is still logged"
    gates = [u for e in upd for u in e.payload["updates"] if u["path"] == "phase_gate"]
    assert gates and "discussion turns" in gates[0]["reason"]
    bid = next(e for e in events if e.type == et.BID and e.payload["agent"] == "planner")
    assert bid.payload["project_update"]["phase"] == "assigned"


def test_the_open_question_the_planner_raised_is_recorded(tmp_path):
    stub = StubLLM(_PLANNER_WITH_UPDATE)
    _mgr, grp = _project_group(tmp_path, stub=stub)
    grp.invoke("alice_id", "alice", "/learnloop what should we build?")
    assert grp.project.open_questions == ["which API?"]


def test_project_state_survives_a_restart(tmp_path):
    from learnloop.web.rehydrate import group_from_trace
    stub = StubLLM(_PLANNER_WITH_UPDATE)
    _mgr, grp = _project_group(tmp_path, stub=stub, deadline="2026-12-01")
    grp.invoke("alice_id", "alice", "/learnloop what should we build?")
    gid = grp.id

    revived = group_from_trace(gid, settings=_settings(tmp_path))
    assert revived is not None
    assert revived.deadline == "2026-12-01"
    assert revived.project.open_questions == ["which API?"]
    assert revived.orch.project is revived.project


def test_beliefs_stay_isolated_per_member_and_are_keyed_by_learner(tmp_path):
    """Two members, two model files: the Beliefs pane's per-member claim."""
    from learnloop.coevolution import shared_coevolution
    mgr, grp = _project_group(tmp_path)
    mgr.join(grp.join_code, "bob_id", "bob")
    s = _settings(tmp_path)
    a = shared_coevolution("alice_id", s.models_dir)
    b = shared_coevolution("bob_id", s.models_dir)
    assert a is not b
    a.apply_run_result(ok=True, topics=["loops"], same_error_streak=0)
    lvl = lambda c: c.models["ai_model_of_learner"]["skills"]["loops"]["level"]
    assert lvl(a) > lvl(b)
    _mgr2, grp2 = _project_group(tmp_path)
    grp2.add_member("alice_id", "alice")
    assert shared_coevolution("alice_id", s.models_dir) is a


def test_resource_request_runs_a_search_and_grounds_the_planner(tmp_path, monkeypatch):
    """An explicit ask for links retrieves them BEFORE the bid, and the Planner's context carries."""
    from learnloop.tools import websearch
    monkeypatch.setattr(websearch, "search", lambda q, **kw: [
        websearch.SearchResult("Real Python: lists", "https://realpython.com/lists", "a guide")])

    seen = {}
    stub = StubLLM()
    orig = stub.complete

    def spy(*, system=None, messages=None, max_tokens=None, **kw):
        seen["user"] = messages[0]["content"]
        return orig(system=system, messages=messages, max_tokens=max_tokens, **kw)
    stub.complete = spy

    _mgr, grp = _project_group(tmp_path, stub=stub)
    grp.invoke("alice_id", "alice", "can you send me some resources on lists?")

    assert "https://realpython.com/lists" in seen["user"]
    assert "Do NOT add links from memory" in seen["user"]
    events = grp.store.load(grp.id)
    call = next(e for e in events if e.type == et.TOOL_CALL
                and e.payload.get("tool") == "web_search")
    result = next(e for e in events if e.type == et.TOOL_RESULT
                  and e.payload.get("tool") == "web_search")
    assert result.caused_by == call.id
    assert result.payload["count"] == 1
    bid = next(e for e in events if e.type == et.BID and e.payload["agent"] == "planner")
    assert result.id in bid.payload["grounded_in"]


def test_ordinary_message_never_calls_the_search_tool(tmp_path, monkeypatch):
    """The trigger is narrow on purpose: this spends real API quota."""
    from learnloop.tools import websearch
    monkeypatch.setattr(websearch, "search",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not search")))
    _mgr, grp = _project_group(tmp_path)
    grp.invoke("alice_id", "alice", "/learnloop what should we build first?")
    assert not any(e.payload.get("tool") == "web_search"
                   for e in grp.store.load(grp.id) if e.type == et.TOOL_CALL)


def test_search_with_no_results_tells_the_planner_not_to_invent_links(tmp_path, monkeypatch):
    from learnloop.tools import websearch
    monkeypatch.setattr(websearch, "search", lambda *a, **k: [])
    seen = {}
    stub = StubLLM()
    orig = stub.complete

    def spy(*, system=None, messages=None, max_tokens=None, **kw):
        seen["user"] = messages[0]["content"]
        return orig(system=system, messages=messages, max_tokens=max_tokens, **kw)
    stub.complete = spy
    _mgr, grp = _project_group(tmp_path, stub=stub)
    grp.invoke("alice_id", "alice", "any good tutorials for this?")
    assert "Do NOT write URLs from memory" in seen["user"]


def test_project_block_reaches_the_planner_but_not_the_content_agents(tmp_path):
    """The ProjectState is the Planner's; content agents stay grounded in code."""
    from learnloop.orchestration.context import curate
    from learnloop.orchestration.signals import BehaviouralSignals
    from learnloop.orchestration.state import TurnState
    st = TurnState(turn_index=1, code="x = 1", code_changed=True, last_result=None,
                   hint_level=0, learner_message="hi", explicit_request="",
                   planning_intent=False, signals=BehaviouralSignals(),
                   motivator_on_cooldown=True)
    block = "[PROJECT STATE]\nPhase: eliciting\n[END PROJECT STATE]"
    planner = curate("planner", st, task_title="T", task_statement="S", project_block=block)
    critic = curate("critic", st, task_title="T", task_statement="S", project_block=block)
    assert "PROJECT STATE" in planner.text and "project_state" in planner.context_keys
    assert "PROJECT STATE" not in critic.text


def test_withdrawal_in_group_chat_raises_the_motivators_hand_not_the_planners(tmp_path):
    """The reported bug, end to end."""
    _mgr, grp = _group(tmp_path)
    grp.add_member("bob_id", "bob")
    grp.chat("bob_id", "bob", "i don't want to do anything")

    assert grp.pending_offer is not None, "an offer should be raised, not silence"
    assert grp.pending_offer["agents"] == ["motivator"]


def test_an_ordinary_group_message_still_offers_the_planner(tmp_path):
    """The narrowness of the phrase list, pinned: project scoping is still the Planner's, so the."""
    _mgr, grp = _group(tmp_path)
    grp.add_member("bob_id", "bob")
    grp.invoke("alice_id", "alice", "what are we building?")
    grp.chat("bob_id", "bob", "i think we should start with the fetch step")
    assert grp.pending_offer is not None
    assert "planner" in grp.pending_offer["agents"]


def test_withdrawal_costs_no_llm_calls_until_the_offer_is_accepted(tmp_path):
    """Chat mode's contract is unchanged: eligibility is pure Python."""
    stub = StubLLM()
    _mgr, grp = _group(tmp_path, stub=stub)
    grp.add_member("bob_id", "bob")
    grp.chat("bob_id", "bob", "honestly i give up")
    assert stub.calls == 0
