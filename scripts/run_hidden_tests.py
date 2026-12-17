"""BUILD ITEM B5: score a group's final code against a task's hidden tests."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from learnloop.analysis.hidden_tests import TASKS, final_code, run_hidden_tests
from learnloop.config import get_settings
from learnloop.execution.sandbox import get_sandbox
from learnloop.trace import JsonlTraceStore


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Run a task's hidden tests on final code.")
    ap.add_argument("task", nargs="?", default="", help="task id, e.g. M3")
    ap.add_argument("session", nargs="?", default="", help="session id to take the code from")
    ap.add_argument("--code", default="", help="a .py file instead of a session")
    ap.add_argument("--list", action="store_true", help="list the known tasks and exit")
    args = ap.parse_args()

    if args.list or not args.task:
        print("Known tasks:")
        for t in TASKS.values():
            flag = f"  ({len(t.policy_sensitive)} policy-sensitive)" if t.policy_sensitive else ""
            print(f"  {t.id}  {t.name}  ->  {t.entry}(), {len(t.cases)} hidden cases{flag}")
        return 0 if args.list else 1

    settings = get_settings()
    if args.code:
        code = Path(args.code).read_text(encoding="utf-8")
        label = args.code
    elif args.session:
        code = final_code(JsonlTraceStore(settings.traces_dir).load(args.session))
        label = args.session
        if not code.strip():
            print(f"No code_updated event in {args.session}: the group never edited anything.")
            return 1
    else:
        print("Give a session id or --code path.")
        return 1

    report = run_hidden_tests(code, args.task, sandbox=get_sandbox(settings))
    print(f"\n{report.task_id} {report.task_name} against {label}")
    print(f"entry point: {report.entry}()\n")
    if report.crashed:
        print(f"  the code did not produce results: {report.crashed}")

    for c in report.cases:
        mark = "PASS" if c.passed else ("ERR " if c.error else "FAIL")
        tag = "  [policy-sensitive, score by the group's own decision]" if c.policy_sensitive else ""
        got = c.error or repr(c.got)
        print(f"  [{mark}] case {c.index}: {c.args!r} -> {got}"
              f"{'' if c.passed else f'   expected {c.expected!r}'}{tag}")

    task = TASKS[args.task.upper()]
    if task.policy_note:
        print(f"\nnote: {task.policy_note}")
    print(f"\nHIDDEN SCORE: {report.passed} / {report.total}"
          f"{f' (+{len(report.cases) - report.total} scored by hand)' if report.total != len(report.cases) else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
