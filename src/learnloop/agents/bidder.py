"""Bidders: turn curated per-agent context into structured Bids via the LLM.

Two strategies behind one interface (config ``bid_mode``):
- BatchedBidder (default): ONE call produces all CONTENT/Planner bids as isolated
  JSON slots (~1 call/turn, cheap); the MOTIVATOR always runs as its OWN isolated
  call so its content-blindness holds at the prompt level, not just the input type.
- PerAgentBidder (ablation): one call per eligible agent (max independence, ~Nx cost).

``grounded_in`` is stamped by the orchestrator from REAL trace event ids (passed in
via the curated context), never echoed by the model — so invariant 3 is mechanically
backed. A bid call that crashes yields an inert ERROR bid (dropped in arbitration),
so one fault never takes down the turn.
"""
from __future__ import annotations

import json
import logging

from ..llm import LLMProvider
from ..orchestration.bid import Bid, error_bid, make_bid
from .personas import system_for
from .solver_filter import is_overcomplete

logger = logging.getLogger(__name__)

_BID_INSTRUCTION = (
    "For each agent, decide whether it should speak this turn. Obey each agent's role and, where "
    "it applies, the four Socratic invariants: guide with questions, NEVER dump a full solution, "
    "ground claims only in the real run output shown, and state confidence honestly. Respond with "
    "ONLY a JSON object mapping each agent name to "
    '{"wants_to_speak": bool, "salience": number 0..1, "confidence": number 0..1, '
    '"draft": string, "rationale": string}. Use wants_to_speak=false and an empty draft for any '
    "agent that should stay silent."
)


def _parse_json(text: str) -> dict:
    """Defensive: pull the first {...} object out of the model text."""
    try:
        i = text.index("{")
        j = text.rindex("}")
        obj = json.loads(text[i : j + 1])
        return obj if isinstance(obj, dict) else {}
    except (ValueError, json.JSONDecodeError):
        return {}


def _bid_from_slot(agent, turn, slot, *, tags, grounded_in) -> Bid:
    if not isinstance(slot, dict):
        return make_bid(agent, turn, wants_to_speak=False, tags=tags)
    draft = str(slot.get("draft", "") or "")
    if agent == "solver" and is_overcomplete(draft):
        return make_bid(agent, turn, wants_to_speak=False, tags=tags,
                        rationale="solver draft over-complete; suppressed")
    return make_bid(
        agent, turn,
        wants_to_speak=bool(slot.get("wants_to_speak", False)),
        salience=slot.get("salience", 0.0),
        confidence=slot.get("confidence", 0.0),
        draft=draft,
        rationale=str(slot.get("rationale", "")),
        grounded_in=grounded_in,
        tags=tags,
    )


class _BaseBidder:
    def __init__(self, llm: LLMProvider, *, max_calls: int | None = None):
        self.llm = llm
        self.calls = 0
        self.max_calls = max_calls  # hard ceiling: refuse to exceed it mid-turn

    def _call(self, system: str, user: str, max_tokens: int) -> dict:
        if self.max_calls is not None and self.calls >= self.max_calls:
            # A true ceiling: the caller catches this and yields an inert ERROR bid,
            # so even the Motivator's second (or per-agent) call cannot overshoot.
            raise RuntimeError("session LLM budget reached")
        self.calls += 1
        resp = self.llm.complete(system=system, messages=[{"role": "user", "content": user}], max_tokens=max_tokens)
        return _parse_json(resp.text)

    def _motivator_bid(self, ctx, turn, tags) -> Bid:
        system = "You are the bidding stage for the MOTIVATOR in LearnLoop. " + _BID_INSTRUCTION + "\n\n" + system_for("motivator")
        user = f"Behavioural signals only:\n{ctx.text}\n\nReturn JSON for: [\"motivator\"]."
        try:
            data = self._call(system, user, 400)
        except Exception as exc:  # noqa: BLE001
            logger.warning("motivator bid call failed: %s", exc)
            return error_bid("motivator", turn, str(exc))
        return _bid_from_slot("motivator", turn, data.get("motivator"), tags=tags.get("motivator", ()), grounded_in=())


class BatchedBidder(_BaseBidder):
    mode = "batched"

    def bid(self, curated: dict, turn: int, tags: dict) -> list[Bid]:
        bids: list[Bid] = []
        content = {a: c for a, c in curated.items() if a != "motivator"}
        if content:
            bids += self._batched(content, turn, tags)
        if "motivator" in curated:
            bids.append(self._motivator_bid(curated["motivator"], turn, tags))
        return bids

    def _batched(self, content: dict, turn: int, tags: dict) -> list[Bid]:
        agents = list(content)
        system = (
            "You are the bidding stage of LearnLoop, a Socratic Python tutoring studio. Several "
            "specialist tutor-agents may respond to the learner; judge each INDEPENDENTLY. " + _BID_INSTRUCTION
        )
        slots = [f"=== AGENT: {a} ===\n{system_for(a)}\n\nContext for {a}:\n{content[a].text}" for a in agents]
        user = "\n\n".join(slots) + f"\n\nReturn one JSON object with a key for each of: {agents}."
        try:
            data = self._call(system, user, 1400)
        except Exception as exc:  # noqa: BLE001
            logger.warning("batched bid call failed: %s", exc)
            return [error_bid(a, turn, str(exc)) for a in agents]
        return [
            _bid_from_slot(a, turn, data.get(a), tags=tags.get(a, ()), grounded_in=content[a].grounded_in)
            for a in agents
        ]


class PerAgentBidder(_BaseBidder):
    mode = "per_agent"

    def bid(self, curated: dict, turn: int, tags: dict) -> list[Bid]:
        bids: list[Bid] = []
        for a, ctx in curated.items():
            if a == "motivator":
                bids.append(self._motivator_bid(ctx, turn, tags))
                continue
            system = "You are the bidding stage for one LearnLoop agent. " + _BID_INSTRUCTION + "\n\n" + system_for(a)
            user = f"Context for {a}:\n{ctx.text}\n\nReturn JSON for: [\"{a}\"]."
            try:
                data = self._call(system, user, 700)
            except Exception as exc:  # noqa: BLE001
                logger.warning("per-agent bid call failed for %s: %s", a, exc)
                bids.append(error_bid(a, turn, str(exc)))
                continue
            bids.append(_bid_from_slot(a, turn, data.get(a), tags=tags.get(a, ()), grounded_in=ctx.grounded_in))
        return bids


def get_bidder(settings, llm: LLMProvider):
    cap = getattr(settings, "max_session_llm_calls", None)
    if settings.bid_mode == "per_agent":
        return PerAgentBidder(llm, max_calls=cap)
    return BatchedBidder(llm, max_calls=cap)
