"""Cost tracking: per-call pricing, session totals, JSON persistence. Pure, offline."""
import json

from learnloop.costs import CostTracker, cost_usd, price_for


def test_price_lookup_by_model_substring():
    assert price_for("global.anthropic.claude-opus-4-6-v1") == (5.00, 25.00)
    assert price_for("global.anthropic.claude-sonnet-4-6") == (3.00, 15.00)
    assert price_for("unknown-model") == (5.00, 25.00)


def test_cost_math():
    assert abs(cost_usd("claude-sonnet-4-6", 1000, 500) - 0.0105) < 1e-9


def test_tracker_records_and_persists_json(tmp_path):
    t = CostTracker(session_id="sessX", out_dir=tmp_path)
    t.record_call(model="claude-sonnet-4-6", usage={"input_tokens": 1000, "output_tokens": 500},
                  purpose="batched_bid", agents=["debugger", "planner"], turn=0)
    t.record_call(model="claude-sonnet-4-6", usage={"input_tokens": 200, "output_tokens": 100},
                  purpose="motivator_bid", agents=["motivator"], turn=0)

    totals = t.totals()
    assert totals["calls"] == 2
    assert totals["input_tokens"] == 1200 and totals["output_tokens"] == 600
    assert abs(totals["cost_usd"] - (0.0105 + 0.0021)) < 1e-6

    doc = json.loads((tmp_path / "sessX.json").read_text(encoding="utf-8"))
    assert doc["session_id"] == "sessX"
    assert len(doc["calls"]) == 2
    assert doc["calls"][0]["purpose"] == "batched_bid"
    assert doc["calls"][0]["agents"] == ["debugger", "planner"]
    assert doc["totals"] == totals


def test_tracker_handles_missing_usage(tmp_path):
    t = CostTracker(session_id="sessY", out_dir=tmp_path)
    rec = t.record_call(model="", usage=None, purpose="batched_bid", agents=["critic"], turn=1)
    assert rec["input_tokens"] == 0 and rec["output_tokens"] == 0 and rec["cost_usd"] == 0.0
    assert t.turn_records(1) == [rec]
