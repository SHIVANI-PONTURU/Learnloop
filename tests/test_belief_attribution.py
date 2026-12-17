"""Whose model moved, and whether the pane is allowed to say "no data"."""
from learnloop.analysis.metrics import (belief_updates_by_learner, learner_names,
                                        session_metrics)
from learnloop.coevolution import CoEvolution
from learnloop.trace import event_types as et
from learnloop.trace.event import TraceEvent

_N = [0]


def ev(type_, actor="system", payload=None, caused_by=None):
    _N[0] += 1
    return TraceEvent(id=f"evt_{_N[0]:04d}", ts=f"2026-08-04T09:{_N[0] % 60:02d}:00+00:00",
                      session_id="grp_t", actor=actor, type=type_,
                      payload=payload or {}, caused_by=caused_by, refs=[])


def joined(lid, name):
    return ev(et.MEMBER_JOINED, payload={"learner_id": lid, "name": name})


def update(path, before, after, reason="because", *, learner_id=None, caused_by=None):
    p = {"path": path, "before": before, "after": after, "reason": reason}
    if learner_id is not None:
        p["learner_id"] = learner_id
    return ev(et.BELIEF_UPDATE, payload=p, caused_by=caused_by)


def test_a_stamped_update_is_attributed_to_the_learner_it_names():
    events = [joined("l_a", "Alice"), joined("l_b", "Bob"),
              update("skills.loops.level", 0.3, 0.4, learner_id="l_a"),
              update("skills.loops.level", 0.3, 0.5, learner_id="l_b"),
              update("skills.io.level", 0.4, 0.5, learner_id="l_b")]
    got = belief_updates_by_learner(events)
    assert len(got["l_a"]) == 1
    assert len(got["l_b"]) == 2
    assert "" not in got


def test_an_unstamped_update_is_attributed_through_the_event_that_caused_it():
    """Traces written before the stamp existed include the whole 2026-08-04 study, so they have to."""
    events = [joined("l_a", "Alice"), joined("l_b", "Bob")]
    corr = ev(et.CORRECTION, actor="learner",
              payload={"text": "that is wrong", "corrected_agent": "critic",
                       "learner": "Bob", "learner_id": "l_b", "route": "button"})
    run = ev(et.TOOL_RESULT, actor="runner",
             payload={"returncode": 0, "stdout": "ok", "stderr": "", "learner": "Alice"})
    events += [corr, update("skills.loops.level", 0.3, 0.38, caused_by=corr.id),
               run, update("skills.io.level", 0.3, 0.35, caused_by=run.id)]
    got = belief_updates_by_learner(events)
    assert len(got["l_b"]) == 1
    assert len(got["l_a"]) == 1


def test_an_update_with_no_learner_anywhere_is_reported_rather_than_guessed():
    events = [joined("l_a", "Alice"), update("trust_signal", 0.6, 0.62)]
    got = belief_updates_by_learner(events)
    assert got[""] and "l_a" not in got
    assert session_metrics(events)["session"]["belief_updates_unattributed"] == 1


def test_learner_names_come_from_the_trace_not_from_a_snapshot():
    assert learner_names([joined("l_a", "Alice"), joined("l_b", "Bob")]) == {
        "l_a": "Alice", "l_b": "Bob"}


def test_each_member_row_carries_its_own_belief_update_count():
    """The recording sheet asks for belief updates per member after a correction, so it is a."""
    events = [joined("l_a", "Alice"), joined("l_b", "Bob"),
              ev(et.LEARNER_MESSAGE, actor="learner",
                 payload={"text": "hello there everyone, what should we do", "learner": "Alice"}),
              ev(et.LEARNER_MESSAGE, actor="learner",
                 payload={"text": "I will take the parsing job for now", "learner": "Bob"}),
              update("skills.loops.level", 0.3, 0.4, learner_id="l_a"),
              update("skills.loops.confidence", 0.2, 0.26, learner_id="l_a"),
              update("skills.io.level", 0.3, 0.5, learner_id="l_b")]
    out = session_metrics(events)
    by = {m["member"]: m for m in out["members"]}
    assert by["Alice"]["belief_updates"] == 2
    assert by["Bob"]["belief_updates"] == 1
    assert out["session"]["belief_updates"] == 3


def test_a_member_who_only_corrects_is_not_a_cold_start(tmp_path):
    """THE REPORTED BUG. Corrections move the model; runs were the only thing counted as evidence."""
    co = CoEvolution("l_b", tmp_path)
    assert co.evidence()["cold_start"] is True

    co.apply_correction(agent="critic", learner_text="that is wrong", topics=["loops"])

    ev_ = co.evidence()
    assert ev_["runs"] == 0
    assert ev_["corrections"] == 1
    assert ev_["cold_start"] is False
    assert co.models["ai_model_of_learner"]["skills"]["loops"]["corrections"] == 1


def test_a_correction_does_not_inflate_the_observed_run_count(tmp_path):
    """The two counters stay separate: compose_narrative says "built from N runs I have watched"."""
    co = CoEvolution("l_b", tmp_path)
    co.apply_correction(agent="critic", learner_text="no", topics=["loops"])
    assert co.models["ai_model_of_learner"]["skills"]["loops"].get("observations", 0) == 0


def test_a_run_still_counts_as_an_observation(tmp_path):
    co = CoEvolution("l_a", tmp_path)
    co.apply_run_result(ok=True, topics=["loops"], same_error_streak=0)
    ev_ = co.evidence()
    assert ev_["runs"] == 1 and ev_["corrections"] == 0 and ev_["cold_start"] is False


def test_the_narrative_does_not_claim_nothing_was_observed_when_corrections_moved_it(tmp_path):
    """The pane printed "everything below is a starting guess" directly above skill levels the."""
    co = CoEvolution("l_b", tmp_path)
    co.apply_correction(agent="critic", learner_text="no", topics=["loops"])
    text = co.compose_narrative()
    assert "starting guess" not in text
    assert "pushed back" in text and "1 time" in text


def test_the_narrative_is_unchanged_for_a_genuinely_new_learner(tmp_path):
    co = CoEvolution("l_new", tmp_path)
    assert "starting guess" in co.compose_narrative()


def test_a_learner_edited_narrative_also_counts_as_evidence(tmp_path):
    co = CoEvolution("l_c", tmp_path)
    co.set_narrative("I am fine with loops, it is dictionaries I struggle with")
    assert co.evidence()["cold_start"] is False
