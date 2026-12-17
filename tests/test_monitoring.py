"""CloudWatch EMF metrics: record shape, the off-by-default contract, wiring. Offline."""
import io
import json

import pytest

from learnloop.config import get_settings
from learnloop.costs import CostTracker
from learnloop.monitoring import Metrics, configure, get_metrics


def _emitter() -> tuple[Metrics, io.StringIO]:
    """A Metrics writing to a buffer instead of stdout, so tests can read it back."""
    buf = io.StringIO()
    m = Metrics(namespace="TestNS", enabled=True, dimensions={"Env": "test", "Engine": "studio"})
    m._stream = buf
    return m, buf


def _records(buf: io.StringIO) -> list[dict]:
    return [json.loads(line) for line in buf.getvalue().splitlines() if line.strip()]


def test_disabled_by_default_emits_nothing():
    """The default must be inert: the whole test suite and every laptop run go through these call."""
    m = Metrics()
    assert m.enabled is False
    buf = io.StringIO()
    m._stream = buf
    assert m.emit({"X": (1, "Count")}) is None
    assert buf.getvalue() == ""


def test_emf_record_shape_is_valid():
    m, buf = _emitter()
    m.emit({"LLMCostUSD": (0.0105, "None")}, purpose="batched_bid", turn=3)

    (rec,) = _records(buf)
    aws = rec["_aws"]
    assert isinstance(aws["Timestamp"], int)
    (block,) = aws["CloudWatchMetrics"]
    assert block["Namespace"] == "TestNS"
    assert block["Metrics"] == [{"Name": "LLMCostUSD", "Unit": "None"}]
    for dim in block["Dimensions"][0]:
        assert dim in rec
    assert rec["LLMCostUSD"] == 0.0105
    assert rec["purpose"] == "batched_bid" and rec["turn"] == 3
    assert "purpose" not in block["Dimensions"][0]


def test_bad_unit_is_rejected_loudly():
    """A wrong unit is accepted by json.dumps and then silently discarded by CloudWatch, which is."""
    m, _ = _emitter()
    with pytest.raises(ValueError, match="unsupported EMF unit"):
        m.emit({"X": (1, "Widgets")})


def test_turn_metric_distinguishes_silence_from_speech():
    m, buf = _emitter()
    m.turn(winner="debugger", reason="scored", latency_ms=1200, candidates=3, turn=1)
    m.turn(winner=None, reason="below_speak_floor", latency_ms=900, candidates=2, turn=2)

    spoke, silent = _records(buf)
    assert spoke["TurnSpoken"] == 1 and spoke["TurnSilent"] == 0
    assert spoke["winner"] == "debugger"
    assert silent["TurnSpoken"] == 0 and silent["TurnSilent"] == 1
    assert silent["winner"] == "none" and silent["reason"] == "below_speak_floor"


def test_sandbox_failure_and_error_are_separate_metrics():
    """A learner's crashing program is normal; a sandbox that cannot start is an operational fault."""
    m, buf = _emitter()
    m.sandbox_run(language="python", duration_s=0.4, ok=False, timed_out=False)
    m.sandbox_error(language="python", error="daemon unreachable")

    failure, error = _records(buf)
    assert failure["SandboxFailures"] == 1 and "SandboxErrors" not in failure
    assert error["SandboxErrors"] == 1 and "SandboxFailures" not in error


def test_cost_tracker_reports_every_call(monkeypatch, tmp_path):
    """The ledger is the single choke point for billable calls, so a new call site cannot forget."""
    m, buf = _emitter()
    monkeypatch.setattr("learnloop.costs.get_metrics", lambda: m)

    t = CostTracker(session_id="sessM", out_dir=tmp_path)
    t.record_call(model="claude-sonnet-4-6", usage={"input_tokens": 1000, "output_tokens": 500},
                  purpose="batched_bid", agents=["critic"], turn=0)

    (rec,) = _records(buf)
    assert rec["LLMCalls"] == 1
    assert rec["LLMInputTokens"] == 1000 and rec["LLMOutputTokens"] == 500
    assert abs(rec["LLMCostUSD"] - 0.0105) < 1e-9
    assert rec["session_id"] == "sessM" and rec["purpose"] == "batched_bid"


def test_configure_stamps_environment_dimensions():
    settings = get_settings().model_copy(update={
        "metrics_enabled": True, "metrics_namespace": "LearnLoopTest",
        "deployment_env": "ec2-test", "engine": "baseline",
    })
    try:
        m = configure(settings)
        assert m is get_metrics()
        assert m.namespace == "LearnLoopTest" and m.enabled is True
        assert m.dimensions == {"Env": "ec2-test", "Engine": "baseline"}
    finally:
        configure(get_settings())
        assert get_metrics().enabled is False
