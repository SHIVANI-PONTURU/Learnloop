"""Bidders: turn curated per-agent context into structured Bids via the LLM."""
from __future__ import annotations

import json
import logging

from ..costs import CostTracker
from ..llm import LLMProvider
from ..monitoring import get_metrics
from ..orchestration.bid import Bid, error_bid, make_bid
from .personas import system_for
from .solver_filter import echoes_learner_code, is_overcomplete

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
        obj = json.loads(text[i : j + 1], strict=False)
        return obj if isinstance(obj, dict) else {}
    except (ValueError, json.JSONDecodeError) as exc:
        if text.strip():
            logger.warning("bid JSON unparseable (%s); raw text starts: %r", exc, text[:200])
        return {}


def _bid_from_slot(agent, turn, slot, *, tags, grounded_in, learner_code: str = "",
                   context_keys: tuple = ()) -> Bid:
    if not isinstance(slot, dict):
        return make_bid(agent, turn, wants_to_speak=False, tags=tags, context_keys=context_keys)
    draft = str(slot.get("draft", "") or "")
    if agent == "solver" and "direct_answer" not in tags:
        if is_overcomplete(draft):
            return make_bid(agent, turn, wants_to_speak=False, tags=tags, context_keys=context_keys,
                            rationale="solver draft over-complete; suppressed")
        if echoes_learner_code(draft, learner_code):
            return make_bid(agent, turn, wants_to_speak=False, tags=tags, context_keys=context_keys,
                            rationale="solver draft echoed/corrected the learner's own code; suppressed")
    proj = slot.get("project_update")
    return make_bid(
        agent, turn,
        wants_to_speak=bool(slot.get("wants_to_speak", False)),
        salience=slot.get("salience", 0.0),
        confidence=slot.get("confidence", 0.0),
        draft=draft,
        rationale=str(slot.get("rationale", "")),
        grounded_in=grounded_in,
        tags=tags,
        context_keys=context_keys,
        project_update=proj if isinstance(proj, dict) else None,
    )


class _BaseBidder:
    def __init__(self, llm: LLMProvider, *, max_calls: int | None = None,
                 cost_tracker: CostTracker | None = None):
        self.llm = llm
        self.calls = 0
        self.max_calls = max_calls
        self.cost_tracker = cost_tracker

    def _call(self, system: str, user: str, max_tokens: int, *,
              purpose: str, agents: list[str], turn: int) -> dict:
        if self.max_calls is not None and self.calls >= self.max_calls:
            raise RuntimeError("session LLM budget reached")
        self.calls += 1
        resp = self.llm.complete(system=system, messages=[{"role": "user", "content": user}], max_tokens=max_tokens)
        if self.cost_tracker is not None:
            self.cost_tracker.record_call(
                model=getattr(resp, "model", "") or "",
                usage=getattr(resp, "usage", None),
                purpose=purpose, agents=agents, turn=turn)
        data = _parse_json(resp.text)
        if not data and (resp.text or "").strip() and (
                self.max_calls is None or self.calls < self.max_calls):
            logger.warning("retrying unparseable bid call (%s)", purpose)
            get_metrics().bid_retry(reason=purpose)
            self.calls += 1
            resp = self.llm.complete(system=system, messages=[{"role": "user", "content": user}], max_tokens=max_tokens)
            if self.cost_tracker is not None:
                self.cost_tracker.record_call(
                    model=getattr(resp, "model", "") or "",
                    usage=getattr(resp, "usage", None),
                    purpose=purpose + "_retry", agents=agents, turn=turn)
            data = _parse_json(resp.text)
        return data

    def _motivator_bid(self, ctx, turn, tags) -> Bid:
        system = "You are the bidding stage for the MOTIVATOR in LearnLoop. " + _BID_INSTRUCTION + "\n\n" + system_for("motivator")
        user = f"Behavioural signals only:\n{ctx.text}\n\nReturn JSON for: [\"motivator\"]."
        try:
            data = self._call(system, user, 400, purpose="motivator_bid", agents=["motivator"], turn=turn)
        except Exception as exc:  # noqa: BLE001
            logger.warning("motivator bid call failed: %s", exc)
            return error_bid("motivator", turn, str(exc))
        return _bid_from_slot("motivator", turn, data.get("motivator"), tags=tags.get("motivator", ()),
                              grounded_in=(), context_keys=tuple(ctx.context_keys))


class BatchedBidder(_BaseBidder):
    mode = "batched"

    def bid(self, curated: dict, turn: int, tags: dict, *, learner_code: str = "") -> list[Bid]:
        bids: list[Bid] = []
        content = {a: c for a, c in curated.items() if a != "motivator"}
        if content:
            bids += self._batched(content, turn, tags, learner_code=learner_code)
        if "motivator" in curated:
            bids.append(self._motivator_bid(curated["motivator"], turn, tags))
        return bids

    def _batched(self, content: dict, turn: int, tags: dict, *, learner_code: str = "") -> list[Bid]:
        agents = list(content)
        system = (
            "You are the bidding stage of LearnLoop, a Socratic Python tutoring studio. Several "
            "specialist tutor-agents may respond to the learner; judge each INDEPENDENTLY. " + _BID_INSTRUCTION
        )
        slots = [f"=== AGENT: {a} ===\n{system_for(a)}\n\nContext for {a}:\n{content[a].text}" for a in agents]
        user = "\n\n".join(slots) + f"\n\nReturn one JSON object with a key for each of: {agents}."
        max_tokens = 1400 + (1400 if "planner" in agents else 0)
        try:
            data = self._call(system, user, max_tokens, purpose="batched_bid", agents=agents, turn=turn)
        except Exception as exc:  # noqa: BLE001
            logger.warning("batched bid call failed: %s", exc)
            return [error_bid(a, turn, str(exc)) for a in agents]
        return [
            _bid_from_slot(a, turn, data.get(a), tags=tags.get(a, ()),
                           grounded_in=content[a].grounded_in, learner_code=learner_code,
                           context_keys=tuple(content[a].context_keys))
            for a in agents
        ]


class PerAgentBidder(_BaseBidder):
    mode = "per_agent"

    def bid(self, curated: dict, turn: int, tags: dict, *, learner_code: str = "") -> list[Bid]:
        bids: list[Bid] = []
        for a, ctx in curated.items():
            if a == "motivator":
                bids.append(self._motivator_bid(ctx, turn, tags))
                continue
            system = "You are the bidding stage for one LearnLoop agent. " + _BID_INSTRUCTION + "\n\n" + system_for(a)
            user = f"Context for {a}:\n{ctx.text}\n\nReturn JSON for: [\"{a}\"]."
            max_tokens = 1800 if a == "planner" else 700
            try:
                data = self._call(system, user, max_tokens, purpose="per_agent_bid", agents=[a], turn=turn)
            except Exception as exc:  # noqa: BLE001
                logger.warning("per-agent bid call failed for %s: %s", a, exc)
                bids.append(error_bid(a, turn, str(exc)))
                continue
            bids.append(_bid_from_slot(a, turn, data.get(a), tags=tags.get(a, ()),
                                       grounded_in=ctx.grounded_in, learner_code=learner_code,
                                       context_keys=tuple(ctx.context_keys)))
        return bids


def get_bidder(settings, llm: LLMProvider, cost_tracker: CostTracker | None = None):
    cap = getattr(settings, "max_session_llm_calls", None)
    if settings.bid_mode == "per_agent":
        return PerAgentBidder(llm, max_calls=cap, cost_tracker=cost_tracker)
    return BatchedBidder(llm, max_calls=cap, cost_tracker=cost_tracker)
