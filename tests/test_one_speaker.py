"""Phase 4: the falsifiable one-speaker invariant check. Pure, offline."""
from learnloop.trace import TraceEvent
from learnloop.trace import event_types as et
from learnloop.trace.verify import check_one_speaker


def _decision(eid, winner):
    return TraceEvent(eid, "t", "s", et.COORDINATOR, et.ARBITRATION_DECISION, {"winner": winner})


def _msg(eid, agent, caused_by):
    return TraceEvent(eid, "t", "s", agent, et.TUTOR_MESSAGE, {"agent": agent, "text": "hi"}, caused_by=caused_by)


def test_winner_with_one_message_passes():
    events = [_decision("d1", "debugger"), _msg("m1", "debugger", "d1")]
    assert check_one_speaker(events) == (True, [])


def test_silence_with_no_message_passes():
    assert check_one_speaker([_decision("d1", None)]) == (True, [])


def test_two_messages_for_one_decision_fails():
    events = [_decision("d1", "debugger"), _msg("m1", "debugger", "d1"), _msg("m2", "critic", "d1")]
    ok, problems = check_one_speaker(events)
    assert not ok and problems


def test_silence_with_a_message_fails():
    events = [_decision("d1", None), _msg("m1", "critic", "d1")]
    ok, problems = check_one_speaker(events)
    assert not ok and problems
