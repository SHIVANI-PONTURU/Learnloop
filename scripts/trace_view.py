"""View a LearnLoop session trace (turn-by-turn) from the append-only log.

Usage:
    python scripts/trace_view.py                       # list saved sessions
    python scripts/trace_view.py <session_id>          # render turn-by-turn (terminal)
    python scripts/trace_view.py <session_id> --html   # write a standalone HTML view
    python scripts/trace_view.py <session_id> --html out.html
"""
from __future__ import annotations

import argparse
import sys

from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore, event_types as et
from learnloop.trace.view import render_html, render_terminal


def main() -> int:
    try:  # trace summaries may contain non-cp1252 chars from model output
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="View a LearnLoop session trace.")
    ap.add_argument("session_id", nargs="?", help="session id (omit to list sessions)")
    ap.add_argument(
        "--html",
        nargs="?",
        const="",
        default=None,
        help="write standalone HTML (optionally to a given path)",
    )
    args = ap.parse_args()

    store = JsonlTraceStore(get_settings().traces_dir)

    if not args.session_id:
        sessions = store.list_sessions()
        if not sessions:
            print(f"No traces in {store.traces_dir}")
            return 0
        print(f"Sessions in {store.traces_dir}:")
        for sid in sessions:
            events = store.load(sid)
            task = next(
                (e.payload.get("title") for e in events if e.type == et.TASK_LOADED), "—"
            )
            print(f"  {sid}  ({len(events)} events, task: {task})")
        return 0

    events = store.load(args.session_id)
    if not events:
        print(f"No events for session '{args.session_id}'.")
        return 1

    if args.html is not None:
        out = args.html or str(store.traces_dir / f"{args.session_id}.html")
        with open(out, "w", encoding="utf-8") as f:
            f.write(render_html(events, args.session_id))
        print(f"Wrote {out}")
        return 0

    print(render_terminal(events))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
