"""Append-only JSONL trace store: one file per session under ``data/traces/``.

JSONL is naturally append-only, human-readable, git-diffable, and trivially loaded
into pandas for the Phase 8 metric export.
"""
from __future__ import annotations

from pathlib import Path

from .event import TraceEvent


class JsonlTraceStore:
    def __init__(self, traces_dir: Path):
        self.traces_dir = Path(traces_dir)
        self.traces_dir.mkdir(parents=True, exist_ok=True)

    def path(self, session_id: str) -> Path:
        return self.traces_dir / f"{session_id}.jsonl"

    def append(self, event: TraceEvent) -> None:
        # Append + flush each event so a crash never loses prior events.
        with open(self.path(event.session_id), "a", encoding="utf-8") as f:
            f.write(event.to_json() + "\n")

    def load(self, session_id: str) -> list[TraceEvent]:
        path = self.path(session_id)
        if not path.exists():
            return []
        events: list[TraceEvent] = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(TraceEvent.from_json(line))
        return events

    def list_sessions(self) -> list[str]:
        return sorted(p.stem for p in self.traces_dir.glob("*.jsonl"))
