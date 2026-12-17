"""Phase 4: the deterministic arbiter + the six adversarial fixes. Pure, offline."""
from learnloop.orchestration.arbitrate import arbitrate
from learnloop.orchestration.bid import error_bid, make_bid


def _b(agent, **kw):
    kw.setdefault("wants_to_speak", True)
    return make_bid(agent, 1, **kw)


def test_motivator_not_mute_when_sole_and_strong():
    m = _b("motivator", salience=1.0, confidence=1.0, draft="Want to take a short break?", tags=("sustained_struggle",))
    assert arbitrate([m]).winner == "motivator"


def test_content_agent_drops_the_motivator():
    m = _b("motivator", salience=1.0, confidence=1.0, draft="break?", tags=("sustained_struggle",))
    d = _b("debugger", salience=0.5, confidence=0.6, draft="What does the error say?", grounded_in=("e1",), tags=("failing_run", "hard"))
    dec = arbitrate([m, d])
    assert dec.winner == "debugger"
    assert any(c.agent == "motivator" and c.reason == "content_over_morale" for c in dec.candidates)


def test_low_value_non_hard_candidate_is_silenced():
    c = _b("critic", salience=0.2, confidence=0.2, draft="hmm", grounded_in=("e2",), tags=("code_ok",))
    dec = arbitrate([c])
    assert dec.winner is None and dec.reason == "below_speak_floor"


def test_sole_hard_event_candidate_bypasses_the_floor():
    p = _b("planner", salience=0.4, confidence=0.5, draft="What should factorial(0) return?", tags=("turn0", "hard"))
    assert arbitrate([p]).winner == "planner"


def test_all_floored_best_hard_candidate_speaks():
    c = _b("critic", salience=0.1, confidence=0.1, draft="hmm", tags=("code_ok",))
    p = _b("planner", salience=0.2, confidence=0.2, draft="Where shall we start?", tags=("turn0", "hard"))
    dec = arbitrate([c, p])
    assert dec.winner == "planner"


def test_all_floored_with_no_hard_candidate_is_still_silence():
    a = _b("critic", salience=0.1, confidence=0.1, draft="hmm", grounded_in=("e1",), tags=("code_ok",))
    b = _b("planner", salience=0.1, confidence=0.1, draft="plan?", tags=("planning",))
    dec = arbitrate([a, b])
    assert dec.winner is None and dec.reason == "below_speak_floor"


def test_ungrounded_content_agent_is_demoted():
    ug = _b("debugger", salience=0.5, confidence=0.5, draft="x")
    cand = next(c for c in arbitrate([ug]).candidates if c.agent == "debugger")
    assert cand.reason == "ungrounded_demoted"


def test_error_bid_never_takes_down_the_turn():
    p = _b("planner", salience=0.4, confidence=0.5, draft="step one?", tags=("turn0", "hard"))
    assert arbitrate([error_bid("critic", 1), p]).winner == "planner"


def test_full_candidate_table_is_logged():
    d = arbitrate([_b("debugger", salience=0.6, confidence=0.6, draft="why?", grounded_in=("e1",), tags=("hard",)),
                   _b("planner", salience=0.5, confidence=0.5, draft="plan?")])
    payload = d.to_payload()
    agents = {c["agent"] for c in payload["candidates"]}
    assert {"debugger", "planner"} <= agents
    assert all("score" in c and "reason" in c and "breakdown" in c for c in payload["candidates"])


def test_deterministic_tie_break_favours_priority():
    a = _b("debugger", salience=0.5, confidence=0.5, draft="d?", grounded_in=("e1",))
    b = _b("critic", salience=0.5, confidence=0.5, draft="c?", grounded_in=("e1",))
    assert arbitrate([b, a]).winner == "debugger"
