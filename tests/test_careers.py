"""Career guidance: prompt building is pure and evidence-grounded."""
from learnloop.llm.base import LLMResponse
from learnloop.web.careers import (build_career_prompt, career_advice,
                                   chat_lines_from_events)


class _Ev:
    def __init__(self, type, payload):
        self.type = type
        self.payload = payload


def test_chat_lines_extracts_learner_and_agent_messages():
    events = [
        _Ev("learner_message", {"text": "how do loops work?", "learner": "alice"}),
        _Ev("tutor_message", {"text": "What do you expect range(3) to yield?", "agent": "planner"}),
        _Ev("tool_result", {"stdout": "4"}),
        _Ev("learner_message", {"text": "ohh I see"}),
    ]
    lines = chat_lines_from_events(events)
    assert lines == [
        "alice: how do loops work?",
        "[planner]: What do you expect range(3) to yield?",
        "learner: ohh I see",
    ]


def test_prompt_carries_profile_beliefs_and_history_source():
    models = {"ai_model_of_learner": {
        "skills": {"loops": {"level": 0.6, "confidence": 0.7}},
        "misconceptions": ["thinks range includes the stop value"]}}
    p = build_career_prompt(
        profile={"name": "Alice", "experience": "beginner", "goals": "data career",
                 "interests": "games"},
        models=models,
        history_lines=["alice: how do loops work?"],
        history_source="group chat")
    assert "Alice" in p and "data career" in p
    assert "loops: level 0.6" in p
    assert "range includes the stop value" in p
    assert "source: group chat" in p
    assert "alice: how do loops work?" in p


def test_prompt_is_honest_when_evidence_is_thin():
    p = build_career_prompt(profile={}, models=None, history_lines=[],
                            history_source="no chat history yet")
    assert "(no chat history yet)" in p
    assert "no skill evidence yet" in p


def test_history_is_capped_not_dumped():
    lines = [f"alice: message {i} " + "x" * 500 for i in range(200)]
    p = build_career_prompt(profile={}, models=None, history_lines=lines,
                            history_source="group chat")
    assert "message 199" in p and "message 100" not in p
    assert "x" * 300 not in p


class _StubLLM:
    model = "stub"

    def complete(self, *, system=None, messages=None, max_tokens=None, **kw):
        assert "career-guidance mentor" in system
        return LLMResponse(text="## Path 1\nData analysis.", model=self.model)


def test_career_advice_returns_model_text():
    out = career_advice(_StubLLM(), profile={}, models=None,
                        history_lines=[], history_source="no chat history yet")
    assert out.startswith("## Path 1")


from learnloop.web.careers import TRACKS, CareerStore, fit_scores


def _model(**levels):
    return {"ai_model_of_learner": {
        "skills": {k: {"level": v, "confidence": 0.5} for k, v in levels.items()}}}


def test_fit_shares_sum_to_one_hundred():
    rows = fit_scores(_model(loops=0.8, conditionals=0.5, functions=0.7,
                             data_structures=0.3, strings=0.4, io=0.2, debugging=0.9))
    assert len(rows) == len(TRACKS)
    assert abs(sum(r["pct"] for r in rows) - 100) < 0.5


def test_fit_is_sorted_highest_first():
    rows = fit_scores(_model(debugging=1.0, conditionals=1.0, loops=0.1, functions=0.1,
                             data_structures=0.1, strings=0.1, io=0.1))
    assert rows[0]["label"] == "Testing and quality"
    assert [r["pct"] for r in rows] == sorted((r["pct"] for r in rows), reverse=True)


def test_a_debugger_and_a_data_wrangler_get_different_splits():
    """The whole point: the chart has to move with the evidence."""
    dbg = fit_scores(_model(debugging=1.0, conditionals=0.9, data_structures=0.1,
                            loops=0.1, functions=0.2, strings=0.1, io=0.1))
    dat = fit_scores(_model(debugging=0.1, conditionals=0.1, data_structures=1.0,
                            loops=0.9, functions=0.2, strings=0.8, io=0.7))
    assert dbg[0]["id"] == "qa"
    assert dat[0]["id"] == "data"


def test_no_evidence_splits_evenly_rather_than_picking_a_winner():
    rows = fit_scores(None)
    assert len({r["pct"] for r in rows}) == 1
    rows0 = fit_scores(_model(**{a: 0.0 for a in
                                 ("loops", "conditionals", "functions", "data_structures",
                                  "strings", "io", "debugging")}))
    assert len({r["pct"] for r in rows0}) == 1


def test_evidence_strength_is_reported_separately_from_the_share():
    """A share off cold-start defaults must not look like a share off real runs."""
    thin = fit_scores({"ai_model_of_learner": {"skills": {
        "loops": {"level": 0.9, "confidence": 0.2}}}})
    firm = fit_scores({"ai_model_of_learner": {"skills": {
        "loops": {"level": 0.9, "confidence": 0.9}}}})
    assert thin[0]["evidence"] < firm[0]["evidence"]


def test_malformed_skill_values_do_not_raise():
    rows = fit_scores({"ai_model_of_learner": {"skills": {
        "loops": "nonsense", "functions": {"level": None}, "io": {"level": 5}}}})
    assert abs(sum(r["pct"] for r in rows) - 100) < 0.5


def test_store_round_trips_and_is_capped(tmp_path):
    st = CareerStore(tmp_path)
    assert st.list("user_1") == []
    for i in range(st.MAX_KEPT + 4):
        st.add("user_1", {"ts": f"t{i}", "markdown": "x"})
    rows = st.list("user_1")
    assert len(rows) == st.MAX_KEPT
    assert rows[-1]["ts"] == f"t{st.MAX_KEPT + 3}"
    assert st.list("user_2") == []


def test_a_corrupt_store_file_reads_as_empty(tmp_path):
    st = CareerStore(tmp_path)
    tmp_path.mkdir(parents=True, exist_ok=True)
    st._path("user_1").write_text("{ not json", encoding="utf-8")
    assert st.list("user_1") == []


from learnloop.trace import JsonlTraceStore, Tracer, event_types as et
from learnloop.web.careers import history_from_traces


def _session(store, sid, *, learner_id, mode, lines):
    """Write a trace the way a real session does: session_started, then chat."""
    t = Tracer(sid, store)
    t.emit(actor=et.SYSTEM, type=et.SESSION_STARTED,
           payload={"engine": "studio", "mode": mode, "learner_id": learner_id})
    if mode == "group":
        t.emit(actor=et.SYSTEM, type=et.MEMBER_JOINED,
               payload={"learner_id": learner_id, "name": "alice"})
    for who, text in lines:
        t.emit(actor=et.LEARNER, type=et.LEARNER_MESSAGE,
               payload={"text": text, "learner": who, "learner_id": learner_id})


def test_history_is_read_from_the_traces_not_from_live_sessions(tmp_path):
    """Nothing is registered in memory here at all."""
    store = JsonlTraceStore(tmp_path)
    _session(store, "grp_20260801_1", learner_id="alice_id", mode="group",
             lines=[("alice", "shall we start with the parser?")])

    lines, source = history_from_traces(store, "alice_id")
    assert source == "group chat"
    assert lines == ["alice: shall we start with the parser?"]


def test_group_history_still_wins_over_personal(tmp_path):
    store = JsonlTraceStore(tmp_path)
    _session(store, "sess_20260801_1", learner_id="alice_id", mode="personal",
             lines=[("alice", "a personal question")])
    _session(store, "grp_20260801_2", learner_id="alice_id", mode="group",
             lines=[("alice", "a group question")])

    lines, source = history_from_traces(store, "alice_id")
    assert source == "group chat"
    assert lines == ["alice: a group question"]


def test_personal_chat_is_the_fallback_when_there_are_no_groups(tmp_path):
    store = JsonlTraceStore(tmp_path)
    _session(store, "sess_20260801_1", learner_id="alice_id", mode="personal",
             lines=[("alice", "a personal question")])
    assert history_from_traces(store, "alice_id")[1] == "personal chat"


def test_somebody_elses_sessions_are_not_read(tmp_path):
    store = JsonlTraceStore(tmp_path)
    _session(store, "grp_20260801_1", learner_id="bob_id", mode="group",
             lines=[("bob", "bob's project")])
    assert history_from_traces(store, "alice_id") == ([], "no chat history yet")


def test_sessions_are_ordered_oldest_first_so_the_cap_keeps_the_recent_ones(tmp_path):
    """build_career_prompt keeps the LAST N lines, so the walk has to end on the most recent."""
    store = JsonlTraceStore(tmp_path)
    _session(store, "grp_20260101_old", learner_id="alice_id", mode="group",
             lines=[("alice", "the old one")])
    _session(store, "grp_20260801_new", learner_id="alice_id", mode="group",
             lines=[("alice", "the new one")])

    lines, _source = history_from_traces(store, "alice_id")
    assert lines == ["alice: the old one", "alice: the new one"]


def test_one_corrupt_trace_does_not_hide_the_rest(tmp_path):
    store = JsonlTraceStore(tmp_path)
    _session(store, "grp_20260801_1", learner_id="alice_id", mode="group",
             lines=[("alice", "a real line")])
    (tmp_path / "grp_broken.jsonl").write_text("{ not json\n", encoding="utf-8")

    lines, _source = history_from_traces(store, "alice_id")
    assert lines == ["alice: a real line"]
