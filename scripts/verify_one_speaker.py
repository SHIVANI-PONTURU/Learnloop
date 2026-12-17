"""Verify the one-speaker invariant over any session trace, making the claim falsifiable."""
from __future__ import annotations

import sys

from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore
from learnloop.trace import event_types as et
from learnloop.trace.verify import check_one_speaker


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    store = JsonlTraceStore(get_settings().traces_dir)
    sessions = [sys.argv[1]] if len(sys.argv) > 1 else store.list_sessions()
    if not sessions:
        print(f"No traces in {store.traces_dir}")
        return 0

    all_ok = True
    for sid in sessions:
        events = store.load(sid)
        n_dec = sum(1 for e in events if e.type == et.ARBITRATION_DECISION)
        ok, problems = check_one_speaker(events)
        all_ok = all_ok and ok
        status = "OK" if ok else "FAIL"
        print(f"[{status}] {sid}: {n_dec} arbitration decisions")
        for p in problems:
            print(f"        - {p}")
    print("\nOne-speaker invariant holds." if all_ok else "\nINVARIANT VIOLATED.")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
