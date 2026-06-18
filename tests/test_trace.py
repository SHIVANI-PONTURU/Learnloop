"""Phase 2 tests for the append-only trace. Pure/local — no network."""
from learnloop.trace import JsonlTraceStore, TraceEvent, Tracer
from learnloop.trace import event_types as et
from learnloop.trace.replay import reconstruct
from learnloop.trace.view import render_html, render_terminal


def _ev(eid, etype, actor=et.SYSTEM, session="s", **payload):
    return TraceEvent(eid, "t", session, actor, etype, payload)


def test_event_json_roundtrip():
    ev = TraceEvent(
        id="evt_0001", ts="t", session_id="s", actor=et.TUTOR,
        type=et.TUTOR_MESSAGE, payload={"text": "hi"}, caused_by="evt_0000", refs=["evt_x"],
    )
    assert TraceEvent.from_json(ev.to_json()) == ev


def test_store_append_and_load(tmp_path):
    store = JsonlTraceStore(tmp_path)
    store.append(_ev("evt_0001", et.SESSION_STARTED, session="sessX", model="m"))
    store.append(_ev("evt_0002", et.LEARNER_MESSAGE, actor=et.LEARNER, session="sessX", text="hi"))
    loaded = store.load("sessX")
    assert [e.id for e in loaded] == ["evt_0001", "evt_0002"]
    assert store.list_sessions() == ["sessX"]


def test_tracer_sequential_ids_and_causal_link(tmp_path):
    store = JsonlTraceStore(tmp_path)
    tracer = Tracer("sessY", store, clock=lambda: "2026-01-01T00:00:00Z")
    lid = tracer.emit(actor=et.LEARNER, type=et.LEARNER_MESSAGE, payload={"text": "q"})
    tid = tracer.emit(actor=et.TUTOR, type=et.TUTOR_MESSAGE, payload={"text": "a"}, caused_by=lid)
    assert (lid, tid) == ("evt_0001", "evt_0002")
    events = store.load("sessY")
    assert events[1].caused_by == "evt_0001"
    assert events[0].ts == "2026-01-01T00:00:00Z"


def test_reconstruct_rebuilds_transcript_from_log():
    events = [
        _ev("evt_0001", et.SESSION_STARTED, model="m", domain="intro_python"),
        _ev("evt_0002", et.TASK_LOADED, task_id="factorial", title="Factorial"),
        _ev("evt_0003", et.TOOL_RESULT, actor=et.RUNNER, returncode=1, timed_out=False,
            stderr="AssertionError: factorial(0) -> 0, expected 1"),
        _ev("evt_0004", et.LEARNER_MESSAGE, actor=et.LEARNER, text="help me start"),
        _ev("evt_0005", et.TUTOR_MESSAGE, actor=et.TUTOR, text="what do you expect it to return?"),
    ]
    lines = reconstruct(events)
    assert len(lines) == 5
    assert "Factorial" in lines[1]
    assert "exit=1" in lines[2] and "AssertionError" in lines[2]
    assert "help me start" in lines[3]


def test_renderers_are_self_contained():
    events = [_ev("evt_0001", et.TUTOR_MESSAGE, actor=et.TUTOR, session="sessZ", text="hi")]
    term = render_terminal(events)
    assert "sessZ" in term and "evt_0001" in term

    html = render_html(events, "sessZ")
    assert "<!doctype html>" in html
    assert "sessZ" in html and "evt_0001" in html
    assert "<style>" in html  # inline CSS, no external deps
