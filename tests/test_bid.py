"""Phase 4: bid validation + framework stamping. Pure, offline."""
from learnloop.orchestration.bid import BidStatus, error_bid, make_bid


def test_priority_and_risk_are_stamped_not_from_model():
    b = make_bid("motivator", 1, wants_to_speak=True, salience=2.0, confidence=-1.0, draft="ok?")
    assert b.priority == 20
    assert b.risk == "high"
    assert b.eligible is True
    assert b.salience == 1.0 and b.confidence == 0.0


def test_empty_draft_while_speaking_is_coerced_inert():
    b = make_bid("critic", 1, wants_to_speak=True, draft="   ")
    assert b.wants_to_speak is False
    assert b.status is BidStatus.ABSTAIN


def test_long_draft_is_truncated():
    b = make_bid("debugger", 1, wants_to_speak=True, draft=" ".join(["word"] * 400))
    assert len(b.draft.split()) <= 161


def test_draft_with_code_example_is_not_clipped():
    code = "\n".join(f"    step_{i} = compute(step_{i - 1}, {i})" for i in range(1, 12))
    draft = ("Here's how I solved a similar problem, a running computation:\n"
             "```python\ndef pipeline(xs):\n" + code + "\n```\n"
             "Walk through it: what plays the role of step_1 in your task?")
    b = make_bid("solver", 2, wants_to_speak=True, draft=draft)
    assert b.draft == draft


def test_planner_gets_a_larger_draft_budget():
    long_draft = " ".join(["word"] * 600)
    p = make_bid("planner", 1, wants_to_speak=True, draft=long_draft)
    assert p.draft == long_draft
    d = make_bid("debugger", 1, wants_to_speak=True, draft=long_draft)
    assert len(d.draft.split()) <= 161


def test_truncation_preserves_newlines_and_formatting():
    draft = "\n\n".join(f"## Section {i}\nline one\nline two" for i in range(40))
    b = make_bid("debugger", 1, wants_to_speak=True, draft=draft)
    assert len(b.draft.split()) <= 161
    assert "\n" in b.draft
    assert b.draft.startswith("## Section 0\nline one")


def test_truncated_draft_never_leaves_a_fence_open():
    draft = "intro\n```python\n" + "\n".join(f"x{i} = {i} + {i} + {i} + {i}" for i in range(80))
    b = make_bid("solver", 2, wants_to_speak=True, draft=draft)
    assert b.draft.count("```") % 2 == 0


def test_error_bid_is_inert():
    b = error_bid("solver", 3, "boom")
    assert b.status is BidStatus.ERROR
    assert b.wants_to_speak is False
    assert b.priority == 80


def test_bid_stays_hashable_with_project_bookkeeping():
    """Bid is frozen, so __hash__ is derived from the compared fields."""
    b = make_bid("planner", 0, wants_to_speak=True, draft="x",
                 project_update={"phase": "agreed"})
    assert hash(b)
    assert len({b, make_bid("planner", 0, wants_to_speak=True, draft="x")}) == 1


def test_project_update_is_planner_only():
    """A stray key in another agent's slot must never reach the project store."""
    assert make_bid("critic", 0, wants_to_speak=True, draft="x",
                    project_update={"phase": "assigned"}).project_update == {}
    assert make_bid("planner", 0, wants_to_speak=True, draft="x",
                    project_update={"phase": "assigned"}).project_update == {"phase": "assigned"}


def test_project_update_reaches_the_bid_payload_for_audit():
    p = make_bid("planner", 0, wants_to_speak=True, draft="x",
                 project_update={"phase": "assigned"}).to_payload()
    assert p["project_update"] == {"phase": "assigned"}
    assert "project_update" not in make_bid("planner", 0, draft="x").to_payload()
