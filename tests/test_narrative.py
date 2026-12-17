"""The narrative half of the open learner model, and cross-group persistence."""
from learnloop.coevolution import CoEvolution, shared_coevolution


def test_narrative_is_derived_before_any_edit(tmp_path):
    c = CoEvolution("user_1", tmp_path)
    n = c.narrative()
    assert n["edited"] is False
    assert n["text"] == n["derived"] and n["text"]


def test_learner_edit_overrides_and_persists(tmp_path):
    c = CoEvolution("user_1", tmp_path)
    updates = c.set_narrative("I am fine with loops, recursion is what breaks me.")
    assert updates and updates[0]["path"] == "ai_model_of_learner.narrative"
    assert updates[0]["reason"] == "learner_edited_narrative"

    again = CoEvolution("user_1", tmp_path)
    n = again.narrative()
    assert n["edited"] is True
    assert "recursion" in n["text"]
    assert n["derived"] and n["derived"] != n["text"]


def test_reset_clears_the_override(tmp_path):
    c = CoEvolution("user_1", tmp_path)
    c.set_narrative("my own words")
    c.set_narrative("")
    n = c.narrative()
    assert n["edited"] is False and n["text"] == n["derived"]


def test_learner_wording_reaches_the_agents(tmp_path):
    """An editable model that does not change behaviour is only cosmetic."""
    c = CoEvolution("user_1", tmp_path)
    assert "IN THEIR OWN WORDS" not in c.context_block()
    c.set_narrative("Please stop explaining loops to me.")
    block = c.context_block()
    assert "IN THEIR OWN WORDS" in block
    assert "stop explaining loops" in block


def test_model_follows_the_learner_across_groups(tmp_path):
    """The core of RQ2's persistence claim: beliefs are keyed by LEARNER, so a returning member."""
    first = CoEvolution("user_7", tmp_path)
    first.set_narrative("Second-year, confident with lists.")

    in_new_group = CoEvolution("user_7", tmp_path)
    assert in_new_group.narrative()["text"] == "Second-year, confident with lists."

    newcomer = CoEvolution("user_8", tmp_path)
    assert newcomer.narrative()["edited"] is False
    assert "Second-year" not in newcomer.narrative()["text"]


def test_members_never_share_one_model(tmp_path):
    a = shared_coevolution("user_1", tmp_path)
    b = shared_coevolution("user_2", tmp_path)
    a.set_narrative("A's view")
    assert b.narrative()["edited"] is False
    assert a is not b
