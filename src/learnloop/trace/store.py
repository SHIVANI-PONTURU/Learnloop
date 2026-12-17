"""Append-only JSONL trace store: one file per session under ``data/traces/``."""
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

    def load_first(self, session_id: str) -> TraceEvent | None:
        """Read ONLY the first event (``session_started``)."""
        path = self.path(session_id)
        if not path.exists():
            return None
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    return TraceEvent.from_json(line)
        return None

    def list_sessions(self) -> list[str]:
        return sorted(p.stem for p in self.traces_dir.glob("*.jsonl"))
