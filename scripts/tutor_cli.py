"""Phase 1 interactive REPL for the single Socratic tutor — now trace-instrumented.

Run:
    python scripts/tutor_cli.py

Bring a task and your code attempt; the tutor guides you with questions, grounds
its claims in the real run output, and only climbs toward a scaffold when you
explicitly ask for more help (/hint). Every turn is written to an append-only
trace under data/traces/, viewable with scripts/trace_view.py.

Commands:
    /tasks              list the built-in practice tasks
    /task <id>          load a task (loads its starter code, runs it, tutor opens)
    /code               enter/replace your code (finish with a line:  /end)
    /run                re-run your current code and show the output
    /show               show your current code and last run result
    /hint               ask for the next hint (climbs the hint ladder one rung)
    /reset              restart the current task from its starter code
    /help               show this help
    /quit               exit
Anything else is sent to the tutor as a message.
"""
from __future__ import annotations

import logging
import sys

from learnloop.config import get_settings
from learnloop.domain.tasks import TASKS
from learnloop.trace import JsonlTraceStore, Tracer, event_types as et, new_session_id
from learnloop.tutor import SocraticTutor
from learnloop.tutor.prompts import HINT_LADDER

BANNER = "LearnLoop — Socratic Tutor (Phase 1+2).  Type /help for commands, /quit to exit."


def _print_result(tutor: SocraticTutor) -> None:
    if tutor.last_result is None:
        print("  (no run yet)")
        return
    print("  --- run output ---")
    for line in tutor.last_result.summary().splitlines():
        print(f"  {line}")
    print("  ------------------")


def _print_tutor(text: str) -> None:
    print(f"\nTutor: {text}\n")


def _read_code_block() -> str:
    print("Paste your code. Finish with a line containing only:  /end")
    lines: list[str] = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "/end":
            break
        lines.append(line)
    return "\n".join(lines) + "\n"


def _safe_ask(tutor: SocraticTutor, message: str) -> None:
    try:
        _print_tutor(tutor.ask(message))
    except Exception as exc:  # noqa: BLE001 - surface any backend failure, keep the REPL alive
        print(f"\n[tutor unavailable] {type(exc).__name__}: {exc}\n")


def main() -> int:
    try:  # model output / trace arrows may contain non-cp1252 chars
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    logging.basicConfig(level=logging.WARNING, format="[%(levelname)s] %(message)s")
    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    session_id = new_session_id()
    tracer = Tracer(session_id, store)
    tracer.emit(
        actor=et.SYSTEM,
        type=et.SESSION_STARTED,
        payload={
            "domain": settings.domain,
            "mode": settings.mode,
            "model": settings.model,
            "fallback_model": settings.fallback_model,
            "aws_region": settings.aws_region,
        },
    )
    tutor = SocraticTutor(settings=settings, tracer=tracer)

    print(BANNER)
    print(f"Tasks: {', '.join(TASKS)}.  Load one with e.g.  /task factorial")
    print(f"Trace: {store.path(session_id)}\n")

    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue

        if raw in ("/quit", "/exit"):
            break
        elif raw == "/help":
            print(__doc__)
        elif raw == "/tasks":
            for tid, t in TASKS.items():
                print(f"  {tid}: {t.title} — {t.statement.splitlines()[0]}")
        elif raw.startswith("/task"):
            parts = raw.split(maxsplit=1)
            if len(parts) < 2 or parts[1] not in TASKS:
                print(f"  Unknown task. Available: {', '.join(TASKS)}")
                continue
            tutor.set_task(TASKS[parts[1]])
            print(f"\nLoaded '{tutor.task.title}'.\n{tutor.task.statement}\n")
            print("Starter code loaded (it has a bug to find). Running it...")
            tutor.run_code()
            _print_result(tutor)
            _safe_ask(tutor, "I've loaded the starter code and run it. Where should I begin?")
        elif raw == "/code":
            tutor.set_code(_read_code_block())
            print("Running your code...")
            tutor.run_code()
            _print_result(tutor)
            _safe_ask(tutor, "I've updated my code and run it — here's where I'm at.")
        elif raw == "/run":
            if not tutor.code:
                print("  No code yet. Use /code to enter some, or /task to load one.")
                continue
            tutor.run_code()
            _print_result(tutor)
        elif raw == "/show":
            print("  --- current code ---")
            for line in (tutor.code or "(none)").splitlines():
                print(f"  {line}")
            print("  --------------------")
            _print_result(tutor)
        elif raw == "/hint":
            level = tutor.request_hint()
            name = HINT_LADDER[level][1]
            print(f"  (hint level now {level}/{len(HINT_LADDER) - 1}: {name})")
            _safe_ask(tutor, "Can you give me a hint?")
        elif raw == "/reset":
            if tutor.task is None:
                print("  No task loaded.")
                continue
            tutor.set_task(tutor.task)
            print("  Session reset to the starter code.")
        elif raw.startswith("/"):
            print("  Unknown command. Type /help.")
        else:
            _safe_ask(tutor, raw)

    tracer.emit(actor=et.SYSTEM, type=et.SESSION_ENDED)
    print(f"Session saved: {store.path(session_id)}")
    print(f"View it:  python scripts/trace_view.py {session_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
