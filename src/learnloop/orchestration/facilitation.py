"""The Coordinator's own words: deterministic facilitation lines."""
from __future__ import annotations


_AFTER_CORRECTION = (
    "You have pushed back, and that is noted. Nobody has a stronger answer than "
    "the one already given, so read it again with your objection in mind: which "
    "exact line of it do you disagree with, and what would you expect instead? "
    "Ask that and somebody here will take it up.",
    "Your challenge is recorded. The studio has nothing to add beyond what was "
    "already said, so the useful next move is to be specific: name the part you "
    "think is wrong and say what you would do instead. That gives whoever "
    "answers something concrete to work with.",
    "Noted, and the disagreement is logged. No agent has a better answer to "
    "hand, so try narrowing it: is it the reasoning you doubt, or the result? "
    "Say which and ask again.",
)

_ORDINARY = (
    "Nobody here has anything worth adding to that. If you want a specific "
    "voice, ask directly: run the code and the Debugger or the Critic will have "
    "something concrete, or type /hint for the next step.",
    "The studio has nothing useful to add right now, which usually means the "
    "next move is yours. Run what you have, or ask a pointed question about the "
    "part you are least sure of.",
    "No agent has a genuine contribution to that one. Try running the code, or "
    "ask about the specific thing that is bothering you and somebody will pick "
    "it up.",
)

_AFTER_VERIFY = (
    "Nobody can confirm that from what is on screen. Run the code and ask "
    "again: with real output in front of them the Critic or the Debugger can "
    "answer properly, and without it any answer would be a guess.",
)


def silence_line(*, after_correction: bool = False, after_verify: bool = False,
                 turn: int = 0) -> str:
    """What the Coordinator says when no agent won the turn."""
    if after_correction:
        pool = _AFTER_CORRECTION
    elif after_verify:
        pool = _AFTER_VERIFY
    else:
        pool = _ORDINARY
    return pool[turn % len(pool)]


_CHALLENGE_NUDGE = (
    "Worth pausing on that one: it is a judgement, not something the code has "
    "proved. If you would have done it differently, press Challenge on that "
    "message and say why. Disagreeing is a normal move here.",
    "That answer is reasoning rather than evidence, so it is fair game. If it "
    "does not match what you expected, use Challenge on it and tell it what you "
    "think is wrong.",
    "Nothing that has been run backs that claim up. If you think it is off, "
    "press Challenge on that message and say so, you will not offend anybody.",
)


def challenge_nudge(turn: int = 0) -> str:
    return _CHALLENGE_NUDGE[turn % len(_CHALLENGE_NUDGE)]


def should_nudge_challenge(*, grounded: bool, turn: int, nudges_so_far: int,
                           last_nudge_turn: int, corrections_so_far: int,
                           every: int, cap: int) -> bool:
    """Deterministic rule for when the Coordinator offers the affordance."""
    if grounded or cap <= 0:
        return False
    if corrections_so_far > 0:
        return False
    if nudges_so_far >= cap:
        return False
    return turn - last_nudge_turn >= every
