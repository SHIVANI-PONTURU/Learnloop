"""Per-call / per-session LLM cost tracking."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .monitoring import get_metrics

PRICING_USD_PER_MTOK: dict[str, tuple[float, float]] = {
    "opus-4-8": (5.00, 25.00),
    "opus-4-7": (5.00, 25.00),
    "opus-4-6": (5.00, 25.00),
    "sonnet-4-6": (3.00, 15.00),
    "sonnet-5": (3.00, 15.00),
    "haiku-4-5": (1.00, 5.00),
}
DEFAULT_PRICE: tuple[float, float] = (5.00, 25.00)


def price_for(model: str) -> tuple[float, float]:
    m = (model or "").lower()
    for key, price in PRICING_USD_PER_MTOK.items():
        if key in m:
            return price
    return DEFAULT_PRICE


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    p_in, p_out = price_for(model)
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000


@dataclass
class CostTracker:
    """Append-only ledger of LLM calls for one session, mirrored to a JSON file."""

    session_id: str
    out_dir: Path | None = None
    records: list[dict] = field(default_factory=list)

    def record_call(
        self,
        *,
        model: str,
        usage: dict | None,
        purpose: str,
        agents: list[str],
        turn: int,
    ) -> dict:
        u = usage or {}
        tin = int(u.get("input_tokens", 0) or 0)
        tout = int(u.get("output_tokens", 0) or 0)
        rec = {
            "seq": len(self.records) + 1,
            "ts": datetime.now(timezone.utc).isoformat(),
            "turn": turn,
            "purpose": purpose,
            "agents": list(agents),
            "model": model,
            "input_tokens": tin,
            "output_tokens": tout,
            "price_usd_per_mtok": {"input": price_for(model)[0], "output": price_for(model)[1]},
            "cost_usd": round(cost_usd(model, tin, tout), 6),
        }
        self.records.append(rec)
        self.save()
        get_metrics().llm_call(
            model=model, purpose=purpose, input_tokens=tin, output_tokens=tout,
            cost_usd=rec["cost_usd"], turn=turn, session_id=self.session_id,
        )
        return rec

    def totals(self) -> dict:
        return {
            "calls": len(self.records),
            "input_tokens": sum(r["input_tokens"] for r in self.records),
            "output_tokens": sum(r["output_tokens"] for r in self.records),
            "cost_usd": round(sum(r["cost_usd"] for r in self.records), 6),
        }

    def turn_records(self, turn: int) -> list[dict]:
        return [r for r in self.records if r["turn"] == turn]

    def path(self) -> Path | None:
        if self.out_dir is None:
            return None
        return Path(self.out_dir) / f"{self.session_id}.json"

    def save(self) -> None:
        path = self.path()
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        doc = {
            "session_id": self.session_id,
            "pricing_usd_per_mtok": {k: {"input": v[0], "output": v[1]}
                                     for k, v in PRICING_USD_PER_MTOK.items()},
            "totals": self.totals(),
            "calls": self.records,
        }
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
