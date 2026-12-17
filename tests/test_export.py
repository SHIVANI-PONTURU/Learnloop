"""Chat export (author ask, 2026-08-04): a readable Markdown transcript and the raw."""
import json

from learnloop.trace import event_types as et
from learnloop.web.export import (safe_filename, transcript_jsonl,
                                  transcript_markdown)


def ev(type_, payload=None, *, actor="system", eid="evt_0001", ts="2026-08-04T09:00:00+00:00"):
    return {"id": eid, "ts": ts, "actor": actor, "type": type_,
            "caused_by": None, "refs": [], "payload": payload or {}}


def _session():
    return [
        ev(et.SESSION_STARTED, {"model": "claude-opus", "engine": "studio"}),
        ev(et.TASK_LOADED, {"title": "Count the vowels", "statement": "Write count_vowels(s)."}),
        ev(et.MEMBER_JOINED, {"name": "alice", "learner_id": "a1"}),
        ev(et.LEARNER_MESSAGE, {"text": "where do I start?", "learner": "alice"}),
        ev(et.HINT_ESCALATED, {"from_level": 0, "to_level": 1, "learner": "alice"}),
        ev(et.BID, {"agent": "solver", "wants_to_speak": True}),
        ev(et.ARBITRATION_DECISION, {"winner": "solver", "reason": "selected", "turn": 1}),
        ev(et.TUTOR_MESSAGE, {"agent": "solver", "text": "Which characters count as vowels?"}),
        ev(et.TOOL_CALL, {"tool": "run_python", "script": "print(x)", "language": "python"}),
        ev(et.TOOL_RESULT, {"returncode": 1, "stdout": "", "stderr": "NameError: name 'x'"}),
        ev(et.ARBITRATION_DECISION, {"winner": None, "reason": "below_speak_floor", "turn": 2}),
        ev(et.LLM_COST, {"turn": 2, "calls": [], "turn_cost_usd": 0.01,
                         "session": {"cost_usd": 0.0321, "calls": 4}}),
    ]


def test_the_transcript_carries_the_dialogue_in_order():
    md = transcript_markdown(_session(), session_id="sess_1")
    assert md.index("where do I start?") < md.index("Which characters count as vowels?")
    assert "**alice:**" in md and "**Solver:**" in md


def test_the_hint_ladder_is_reported_with_its_rung_name():
    md = transcript_markdown(_session(), session_id="sess_1")
    assert "0 -> 1" in md and "Conceptual nudge" in md
    assert "Hint ladder reached: level 1" in md


def test_silence_is_counted_not_dropped():
    """The studio choosing to say nothing is a first-class outcome everywhere else in this system."""
    md = transcript_markdown(_session(), session_id="sess_1")
    assert "Turns arbitrated: 2 (1 ended in deliberate silence)" in md
    assert "Solver 1" in md


def test_a_failing_run_shows_its_code_and_its_error():
    md = transcript_markdown(_session(), session_id="sess_1")
    assert "Ran the code** -> failed (exit 1)" in md
    assert "print(x)" in md and "NameError" in md
    assert "Code runs: 1 (1 failed)" in md


def test_a_suite_payload_is_read_as_a_suite():
    """TestReport.to_payload() writes NO top-level returncode, so a naive ``returncode == 0``."""
    events = [ev(et.TOOL_RESULT, {"tool": "agentic_tests", "passed": 3, "failed": 0,
                                  "inconclusive": 1, "cases": [{}, {}, {}, {}]})]
    md = transcript_markdown(events, session_id="s")
    assert "passed (3 passed, 0 failed, 1 inconclusive)" in md
    assert "Code runs: 1 (0 failed)" in md


def test_hidden_driver_messages_stay_out_of_the_transcript():
    """Accepted-offer and auto-react drivers are real trace events that never render on screen; an."""
    events = [ev(et.LEARNER_MESSAGE, {"text": "SYNTHETIC", "hidden": True}),
              ev(et.LEARNER_MESSAGE, {"text": "a real one", "learner": "bob"})]
    md = transcript_markdown(events, session_id="s")
    assert "SYNTHETIC" not in md and "a real one" in md


def test_a_fence_inside_learner_code_cannot_break_the_document():
    code = 'def f():\n    """```\n    still code\n    """\n'
    events = [ev(et.TOOL_CALL, {"script": code, "language": "python"}),
              ev(et.TOOL_RESULT, {"returncode": 0})]
    md = transcript_markdown(events, session_id="s")
    assert "````python" in md
    assert "still code" in md


def test_the_jsonl_export_is_the_log_itself():
    events = _session()
    text = transcript_jsonl(events)
    back = [json.loads(line) for line in text.splitlines()]
    assert back == events


def test_the_export_is_deterministic():
    """Two exports of one log must be identical, for the same reason replay is: a transcript you."""
    assert transcript_markdown(_session(), session_id="s") == \
           transcript_markdown(_session(), session_id="s")


def test_filenames_cannot_escape_their_directory():
    assert safe_filename("../../etc/passwd", "md") == "etc-passwd.md"
    assert safe_filename("", "jsonl") == "session.jsonl"
    assert safe_filename("grp_20260804_070348", "md") == "grp_20260804_070348.md"


def test_an_empty_session_still_renders():
    md = transcript_markdown([], session_id="sess_empty")
    assert "sess_empty" in md and "nothing was said" in md
