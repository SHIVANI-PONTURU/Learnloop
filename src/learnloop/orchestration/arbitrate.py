"""Rule-based arbitration: bids -> exactly one winner, or first-class silence.

Deterministic, no LLM, and FULLY logged: every candidate's score breakdown and the
reason it won/lost is recorded, so any speaker selection is reconstructable from the
trace. (An LLM-arbitration variant can later swap in behind this same signature.)

Design notes baked in from the adversarial review:
- ``risk`` is NOT subtracted from the score (that made the Motivator mathematically
  mute). Safety comes from (a) eligibility, (b) the hard 'content beats morale' drop,
  (c) the cooldown. ``risk`` only breaks ties.
- A single live candidate triggered by a HARD event (a real failing test, turn 0) is
  never floored to silence — the learner always gets a response when one is owed.
- Content agents with no grounding evidence are demoted (x0.5), not dropped.
"""
from __future__ import annotations

from dataclasses import dataclass

from .bid import Bid, BidStatus, CONTENT_AGENTS

SPEAK_THRESHOLD_DEFAULT = 0.45
GROUNDING_REQUIRED = CONTENT_AGENTS
_W_PRIORITY, _W_SALIENCE, _W_CONFIDENCE = 0.5, 0.3, 0.2
_RISK_RANK = {"low": 0, "med": 1, "high": 2}
WEIGHTS = {"priority": _W_PRIORITY, "salience": _W_SALIENCE, "confidence": _W_CONFIDENCE}


@dataclass(frozen=True)
class Candidate:
    agent: str
    score: float
    reason: str
    dropped: bool
    breakdown: dict


@dataclass(frozen=True)
class ArbitrationDecision:
    turn: int
    winner: str | None
    reason: str
    candidates: list[Candidate]
    speak_threshold: float
    weights: dict
    eligible: list[str]
    llm_calls_this_turn: int = 0

    def to_payload(self) -> dict:
        return {
            "turn": self.turn,
            "winner": self.winner,
            "reason": self.reason,
            "speak_threshold": self.speak_threshold,
            "weights": self.weights,
            "eligible": list(self.eligible),
            "llm_calls_this_turn": self.llm_calls_this_turn,
            "candidates": [
                {"agent": c.agent, "score": c.score, "reason": c.reason,
                 "dropped": c.dropped, "breakdown": c.breakdown}
                for c in self.candidates
            ],
        }


def _base_score(b: Bid) -> float:
    return _W_PRIORITY * (b.priority / 100) + _W_SALIENCE * b.salience + _W_CONFIDENCE * b.confidence


def arbitrate(
    bids: list[Bid],
    *,
    eligible: list[str] | None = None,
    speak_threshold: float = SPEAK_THRESHOLD_DEFAULT,
    llm_calls_this_turn: int = 0,
) -> ArbitrationDecision:
    turn = bids[0].turn if bids else 0
    eligible = eligible if eligible is not None else [b.agent for b in bids]

    content_live = any(
        b.wants_to_speak and b.status is BidStatus.OK and b.agent in CONTENT_AGENTS
        for b in bids
    )

    candidates: list[Candidate] = []
    for b in bids:
        breakdown = {
            "priority": b.priority, "salience": b.salience, "confidence": b.confidence,
            "risk": b.risk, "grounded": bool(b.grounded_in),
        }
        if b.status is BidStatus.ERROR:
            candidates.append(Candidate(b.agent, 0.0, "error_bid", True, breakdown))
        elif not b.wants_to_speak:
            candidates.append(Candidate(b.agent, 0.0, "abstained", True, breakdown))
        elif b.agent == "motivator" and content_live:
            # Hard safety guarantee: morale never outranks a live content agent.
            candidates.append(Candidate(b.agent, 0.0, "content_over_morale", True, breakdown))
        else:
            score = _base_score(b)
            reason = "scored"
            if b.agent in GROUNDING_REQUIRED and not b.grounded_in:
                score *= 0.5
                reason = "ungrounded_demoted"
            candidates.append(Candidate(b.agent, round(score, 4), reason, False, breakdown))

    live = [c for c in candidates if not c.dropped]
    if not live:
        return _decision(turn, None, "no_live_candidates", candidates, speak_threshold, eligible, llm_calls_this_turn)

    by_agent = {b.agent: b for b in bids}

    def sort_key(c: Candidate):
        b = by_agent[c.agent]
        return (c.score, b.priority, -_RISK_RANK.get(b.risk, 0), b.confidence)

    best = max(live, key=sort_key)

    if best.score < speak_threshold:
        # Exception: a single live candidate triggered by a hard event still speaks.
        sole_hard = len(live) == 1 and "hard" in by_agent[live[0].agent].tags
        if not sole_hard:
            return _decision(turn, None, "below_speak_floor", candidates, speak_threshold, eligible, llm_calls_this_turn)
        best = live[0]

    return _decision(turn, best.agent, "selected", candidates, speak_threshold, eligible, llm_calls_this_turn)


def _decision(turn, winner, reason, candidates, threshold, eligible, calls):
    return ArbitrationDecision(
        turn=turn, winner=winner, reason=reason, candidates=candidates,
        speak_threshold=threshold, weights=WEIGHTS, eligible=eligible,
        llm_calls_this_turn=calls,
    )
