"""Phase 4: bid validation + framework stamping. Pure, offline."""
from learnloop.orchestration.bid import BidStatus, error_bid, make_bid


def test_priority_and_risk_are_stamped_not_from_model():
    # The model never sets these; they come from static tables.
    b = make_bid("motivator", 1, wants_to_speak=True, salience=2.0, confidence=-1.0, draft="ok?")
    assert b.priority == 20
    assert b.risk == "high"        # closes the 'model emits risk=low' safety hole
    assert b.eligible is True
    assert b.salience == 1.0 and b.confidence == 0.0   # clamped to [0,1]


def test_empty_draft_while_speaking_is_coerced_inert():
    b = make_bid("critic", 1, wants_to_speak=True, draft="   ")
    assert b.wants_to_speak is False
    assert b.status is BidStatus.ABSTAIN


def test_long_draft_is_truncated():
    b = make_bid("debugger", 1, wants_to_speak=True, draft=" ".join(["word"] * 200))
    assert len(b.draft.split()) <= 81  # 80 words + the ellipsis token


def test_error_bid_is_inert():
    b = error_bid("solver", 3, "boom")
    assert b.status is BidStatus.ERROR
    assert b.wants_to_speak is False
    assert b.priority == 80
