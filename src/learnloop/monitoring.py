"""CloudWatch metrics for cost and model behaviour, via Embedded Metric Format."""
from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field

_UNITS = {
    "Count", "Milliseconds", "Seconds", "Bytes", "Percent", "None",
}


@dataclass
class Metrics:
    """Emits EMF records to stdout. Inert unless explicitly enabled."""

    namespace: str = "LearnLoop"
    enabled: bool = False
    dimensions: dict[str, str] = field(default_factory=dict)
    _stream = sys.stdout

    def emit(self, metrics: dict[str, tuple[float, str]], **extra: object) -> dict | None:
        """Emit one record carrying one or more metrics."""
        if not self.enabled:
            return None

        values: dict[str, object] = {}
        defs: list[dict[str, str]] = []
        for name, (value, unit) in metrics.items():
            if unit not in _UNITS:
                raise ValueError(f"unsupported EMF unit '{unit}' for metric '{name}'")
            values[name] = float(value)
            defs.append({"Name": name, "Unit": unit})

        record = {
            "_aws": {
                "Timestamp": int(time.time() * 1000),
                "CloudWatchMetrics": [{
                    "Namespace": self.namespace,
                    "Dimensions": [list(self.dimensions)] if self.dimensions else [[]],
                    "Metrics": defs,
                }],
            },
            **self.dimensions,
            **{k: v for k, v in extra.items() if v is not None},
            **values,
        }
        print(json.dumps(record, ensure_ascii=False, default=str),
              file=self._stream, flush=True)
        return record

    def llm_call(self, *, model: str, purpose: str, input_tokens: int,
                 output_tokens: int, cost_usd: float, turn: int,
                 session_id: str | None = None) -> dict | None:
        """One LLM call: what it cost and how many tokens it moved."""
        return self.emit(
            {
                "LLMCostUSD": (cost_usd, "None"),
                "LLMInputTokens": (input_tokens, "Count"),
                "LLMOutputTokens": (output_tokens, "Count"),
                "LLMCalls": (1, "Count"),
            },
            model=model, purpose=purpose, turn=turn, session_id=session_id,
        )

    def turn(self, *, winner: str | None, reason: str, latency_ms: float,
             candidates: int, turn: int, session_id: str | None = None) -> dict | None:
        """One completed turn: who spoke, why, and how long the learner waited."""
        spoke = winner is not None
        return self.emit(
            {
                "Turns": (1, "Count"),
                "TurnSpoken": (1 if spoke else 0, "Count"),
                "TurnSilent": (0 if spoke else 1, "Count"),
                "TurnLatencyMs": (latency_ms, "Milliseconds"),
                "BidCandidates": (candidates, "Count"),
            },
            winner=winner or "none", reason=reason, turn=turn, session_id=session_id,
        )

    def sandbox_run(self, *, language: str, duration_s: float, ok: bool,
                    timed_out: bool) -> dict | None:
        """One code execution. A failure here is a learner bug, not a system fault."""
        return self.emit(
            {
                "SandboxRuns": (1, "Count"),
                "SandboxFailures": (0 if ok else 1, "Count"),
                "SandboxTimeouts": (1 if timed_out else 0, "Count"),
                "SandboxDurationMs": (duration_s * 1000, "Milliseconds"),
            },
            language=language,
        )

    def sandbox_error(self, *, language: str, error: str) -> dict | None:
        """The sandbox could not run at all (Docker unreachable, image missing)."""
        return self.emit({"SandboxErrors": (1, "Count")},
                         language=language, error=error)

    def bid_retry(self, *, reason: str) -> dict | None:
        """A bid call was retried because its JSON would not parse."""
        return self.emit({"BidRetries": (1, "Count")}, reason=reason)

    def guardrail(self, *, rail: str, direction: str) -> dict | None:
        """An input or output rail fired."""
        return self.emit({"GuardrailBlocks": (1, "Count")},
                         rail=rail, direction=direction)


_METRICS = Metrics()


def get_metrics() -> Metrics:
    return _METRICS


def configure(settings) -> Metrics:
    """Point the singleton at the running configuration. Called once at startup."""
    _METRICS.namespace = settings.metrics_namespace
    _METRICS.enabled = settings.metrics_enabled
    _METRICS.dimensions = {
        "Env": settings.deployment_env,
        "Engine": settings.engine,
    }
    return _METRICS
