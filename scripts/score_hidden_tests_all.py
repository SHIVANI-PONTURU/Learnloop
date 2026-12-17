"""Score every study session's final code against its task's hidden test set."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from learnloop.analysis.hidden_tests import final_code
from learnloop.analysis.hidden_tests_study import run_study_hidden_tests, task_for
from learnloop.analysis.study import STUDY_SESSIONS
from learnloop.config import get_settings
from learnloop.execution.sandbox import get_sandbox
from learnloop.trace import JsonlTraceStore


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Hidden-test score per session.")
    ap.add_argument("--out", default="docs/Results/Test Results/data")
    ap.add_argument("--timeout", type=float, default=25.0)
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    sandbox = get_sandbox(settings)
    print(f"sandbox: {type(sandbox).__name__}")

    rows = []
    for s in STUDY_SESSIONS:
        events = store.load(s.session_id)
        code = final_code(events)
        task = task_for(s.task)
        report = run_study_hidden_tests(code, s.task, sandbox=sandbox,
                                        timeout_s=args.timeout)
        d = report.to_dict()
        failing = [c for c in report.scored if not c.passed]
        rows.append({
            "session_id": s.session_id, "session": s.label, "group": s.group,
            "task": s.task, "tier": s.tier,
            "task_name": s.name,
            "hidden_passed": d["hidden_passed"], "hidden_total": d["hidden_total"],
            "hidden_score": d["hidden_score"],
            "policy_sensitive_cases": d["policy_sensitive_cases"],
            "crashed": d["crashed"],
            "failing_cases": d["failing_cases"],
            "first_failure": (failing[0].error or f"got {failing[0].got!r}, "
                              f"expected {failing[0].expected!r}")[:200] if failing else "",
            "final_code_lines": len(code.splitlines()),
        })
        flag = "" if not d["crashed"] else f"   [{d['crashed'][:60]}]"
        print(f"  {s.label:<8} {s.task:<3} {d['hidden_passed']:>2}/{d['hidden_total']:<3}"
              f" {'' if d['hidden_score'] is None else format(d['hidden_score'], '.2f'):>5}"
              f"  {s.name[:38]:<38}{flag}")
        if task is not None and getattr(task, "policy_note", ""):
            pass

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "hidden_tests.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    scored = [r for r in rows if r["hidden_total"]]
    mean = sum(r["hidden_score"] for r in scored) / len(scored) if scored else 0
    print(f"\nwrote {path}   mean hidden score {mean:.3f} over {len(scored)} sessions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
