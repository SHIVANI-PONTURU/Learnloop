"""Phase 4 interactive driver for the six-agent studio (and the baseline).

Run:
    python scripts/studio_run.py                 # uses Settings.engine ("studio" default)
    $env:LEARNLOOP_ENGINE="baseline"; python scripts/studio_run.py   # the single-tutor baseline

Same commands as the Phase 1 REPL (/task, /code, /run, /hint, /show, /quit). In
studio mode each learner message goes through bid -> arbitrate; the responding
agent is shown in brackets, and a silent turn is announced (and logged). Every turn
is written to data/traces/; view with trace_view.py, audit with verify_one_speaker.py.
Needs Docker running (or LEARNLOOP_SANDBOX=subprocess for unsafe dev).
"""
from __future__ import annotations

import logging
import sys

from learnloop.config import get_settings
from learnloop.domain.tasks import TASKS
from learnloop.orchestration.orchestrator import Orchestrator
from learnloop.trace import JsonlTraceStore, Tracer, event_types as et, new_session_id
from learnloop.tutor import SocraticTutor
from learnloop.tutor.prompts import HINT_LADDER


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


def _print_result(agent) -> None:
    lr = getattr(agent, "last_result", None)
    if lr is None:
        print("  (no run yet)")
        return
    print("  --- run output ---")
    for line in lr.summary().splitlines():
        print(f"  {line}")
    print("  ------------------")


def _respond(agent, msg: str, *, baseline: bool) -> None:
    try:
        if baseline:
            print(f"\nTutor: {agent.ask(msg)}\n")
        else:
            r = agent.step(msg)
            if r.winner is None:
                print(f"\n(the studio stayed silent — reason: {r.decision.reason} — logged)\n")
            else:
                print(f"\n[{r.winner}] {r.message}\n")
    except Exception as exc:  # noqa: BLE001
        print(f"\n[unavailable] {type(exc).__name__}: {exc}\n")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    logging.basicConfig(level=logging.WARNING, format="[%(levelname)s] %(message)s")
    settings = get_settings()
    baseline = settings.engine == "baseline"

    store = JsonlTraceStore(settings.traces_dir)
    session_id = new_session_id()
    tracer = Tracer(session_id, store)
    tracer.emit(actor=et.SYSTEM, type=et.SESSION_STARTED, payload={
        "engine": settings.engine, "bid_mode": settings.bid_mode, "model": settings.model,
        "bid_model": settings.bid_model, "domain": settings.domain})

    agent = (SocraticTutor(settings=settings, tracer=tracer) if baseline
             else Orchestrator(settings, tracer=tracer, session_id=session_id))

    print(f"LearnLoop — {'BASELINE single tutor' if baseline else 'STUDIO (six agents)'}.  /help, /quit.")
    print(f"Tasks: {', '.join(TASKS)}.   Trace: {store.path(session_id)}\n")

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
                print(f"  {tid}: {t.title}")
        elif raw.startswith("/task"):
            parts = raw.split(maxsplit=1)
            if len(parts) < 2 or parts[1] not in TASKS:
                print(f"  Available: {', '.join(TASKS)}")
                continue
            agent.set_task(TASKS[parts[1]])
            print(f"\nLoaded '{TASKS[parts[1]].title}'.\n{TASKS[parts[1]].statement}\n")
            print("Running starter code...")
            agent.run_code()
            _print_result(agent)
            _respond(agent, "I've loaded the starter code and run it. Where should I begin?", baseline=baseline)
        elif raw == "/code":
            agent.set_code(_read_code_block())
            print("Running your code...")
            agent.run_code()
            _print_result(agent)
            _respond(agent, "I've updated my code and run it.", baseline=baseline)
        elif raw == "/run":
            agent.run_code()
            _print_result(agent)
        elif raw == "/show":
            code = getattr(agent, "code", None) or getattr(getattr(agent, "state", None), "code", "")
            print("  --- current code ---")
            for line in (code or "(none)").splitlines():
                print(f"  {line}")
            print("  --------------------")
            _print_result(agent)
        elif raw == "/hint":
            level = agent.request_hint()
            print(f"  (hint level now {level}/{len(HINT_LADDER) - 1}: {HINT_LADDER[level][1]})")
            _respond(agent, "Can you give me a hint?", baseline=baseline)
        elif raw.startswith("/"):
            print("  Unknown command. /help")
        else:
            _respond(agent, raw, baseline=baseline)

    tracer.emit(actor=et.SYSTEM, type=et.SESSION_ENDED)
    print(f"Session saved: {store.path(session_id)}")
    print(f"View:    python scripts/trace_view.py {session_id}")
    print(f"Audit:   python scripts/verify_one_speaker.py {session_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
