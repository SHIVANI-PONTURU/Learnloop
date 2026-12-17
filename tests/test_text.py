"""The em-dash normalisation applied to every agent message."""
from learnloop.orchestration.bid import make_bid
from learnloop.text import clean_agent_text


def test_spaced_em_dash_becomes_a_comma():
    assert clean_agent_text("a loop \u2014 but it never ends") == "a loop, but it never ends"


def test_unspaced_em_dash_becomes_a_comma():
    assert clean_agent_text("think\u2014what happens?") == "think, what happens?"


def test_no_double_punctuation_when_already_punctuated():
    assert clean_agent_text("Careful, \u2014 the index") == "Careful, the index"


def test_en_dash_in_a_numeric_range_survives():
    assert clean_agent_text("lines 3\u20135") == "lines 3\u20135"


def test_fenced_code_is_never_rewritten():
    src = 'Prose \u2014 here.\n```python\nx = "a \u2014 b"\n```\nMore \u2014 prose.'
    out = clean_agent_text(src)
    assert '"a \u2014 b"' in out
    assert out.startswith("Prose, here.")
    assert out.endswith("More, prose.")


def test_empty_and_plain_text_are_unchanged():
    assert clean_agent_text("") == ""
    assert clean_agent_text("no dashes at all") == "no dashes at all"


def test_every_studio_draft_is_normalised():
    """The choke point: a bid is where a studio message is finalised."""
    b = make_bid("critic", 1, wants_to_speak=True,
                 draft="Your test passes \u2014 now what about an empty list?")
    assert "\u2014" not in b.draft
    assert b.draft == "Your test passes, now what about an empty list?"
