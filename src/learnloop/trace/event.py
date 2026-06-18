"""The single trace-event structure.

Every event in LearnLoop — a learner message, a tool call and its result, a hint
escalation, and (in later phases) a bid, an arbitration decision, a correction, a
belief update, a guardrail trigger — shares this one shape: an id, a timestamp, the
actor, a type, a payload, and a causal link (``caused_by``) to the event that
caused it. The log is append-only; corrections are never edits, they are new events
that reference what they correct (``refs``).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class TraceEvent:
    id: str
    ts: str
    session_id: str
    actor: str
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
    caused_by: str | None = None
    refs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "TraceEvent":
        return cls(
            id=d["id"],
            ts=d["ts"],
            session_id=d["session_id"],
            actor=d["actor"],
            type=d["type"],
            payload=d.get("payload", {}),
            caused_by=d.get("caused_by"),
            refs=d.get("refs", []),
        )

    @classmethod
    def from_json(cls, line: str) -> "TraceEvent":
        return cls.from_dict(json.loads(line))
