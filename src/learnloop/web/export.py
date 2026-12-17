"""Export a session (personal or group) as a readable Markdown transcript."""
from __future__ import annotations

import json
import re
from collections import Counter

from ..trace import event_types as et

_LABEL = {
    "critic": "Critic", "debugger": "Debugger", "planner": "Planner",
    "motivator": "Motivator", "solver": "Solver", "coordinator": "Coordinator",
    "tutor": "Tutor", "facilitator": "Coordinator",
}
_RUNG = ("Orienting question", "Conceptual nudge", "Leading question",
         "Located hint", "Minimal scaffold")

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(stem: str, ext: str) -> str:
    stem = _UNSAFE.sub("-", (stem or "session").strip())
    stem = re.sub(r"\.{2,}", ".", stem).strip("-.") or "session"
    return f"{stem[:80]}.{ext}"


def _label(agent: str) -> str:
    return _LABEL.get((agent or "").lower(), (agent or "agent").title())


def _fence(code: str, language: str = "python") -> str:
    code = (code or "").rstrip()
    if not code:
        return ""
    longest = max((len(m) for m in re.findall(r"`{3,}", code)), default=0)
    bar = "`" * max(3, longest + 1)
    return f"{bar}{language}\n{code}\n{bar}"


def _run_verdict(p: dict) -> str:
    """One line for a tool_result, reading a SUITE as a suite."""
    if p.get("tool") == "agentic_tests" or isinstance(p.get("cases"), list):
        cases = p.get("cases") or []
        passed = p.get("passed", sum(1 for c in cases if c.get("ok")))
        failed = p.get("failed", sum(1 for c in cases if c.get("ok") is False))
        skipped = p.get("inconclusive", max(0, len(cases) - passed - failed))
        ok = failed == 0 and passed > 0
        tail = f", {skipped} inconclusive" if skipped else ""
        return f"{'passed' if ok else 'failed'} ({passed} passed, {failed} failed{tail})"
    if p.get("timed_out"):
        return "timed out"
    rc = p.get("returncode")
    return "passed" if rc == 0 else f"failed (exit {rc})"


def transcript_markdown(events: list[dict], *, title: str = "",
                        session_id: str = "", mode: str = "session") -> str:
    """Render the trace as a Markdown transcript."""
    out: list[str] = []
    body: list[str] = []

    started = events[0]["ts"] if events else ""
    model = engine = language = ""
    members: list[str] = []
    task_title = task_statement = ""
    spoke = Counter()
    silences = 0
    turns = 0
    hint_top = 0
    runs = 0
    run_failures = 0
    corrections = 0
    nudges = 0
    assigned = 0
    cost_usd = 0.0
    llm_calls = 0
    last_code = ""
    pending_code = ""

    for ev in events:
        p = ev.get("payload") or {}
        t = ev.get("type")

        if t == et.SESSION_STARTED:
            model = p.get("model") or model
            engine = p.get("engine") or engine
        elif t == et.TASK_LOADED:
            task_title = p.get("title") or task_title
            task_statement = p.get("statement") or task_statement
            if p.get("revised"):
                body.append(f"> **Brief revised** by {p.get('learner') or 'someone'}.\n")
        elif t == et.MEMBER_JOINED:
            name = p.get("name") or "someone"
            if name not in members:
                members.append(name)
            body.append(f"> _{name} joined the group._\n")
        elif t == et.LEARNER_MESSAGE:
            if p.get("hidden"):
                continue
            who = p.get("learner") or "Learner"
            body.append(f"**{who}:** {(p.get('text') or '').strip()}\n")
        elif t == et.TUTOR_MESSAGE:
            agent = p.get("agent") or ev.get("actor") or "tutor"
            body.append(f"**{_label(agent)}:** {(p.get('text') or '').strip()}\n")
        elif t == et.CODE_UPDATED:
            last_code = p.get("code") or last_code
            language = p.get("language") or language
        elif t == et.TOOL_CALL:
            pending_code = p.get("script") or p.get("code") or ""
            language = p.get("language") or language
        elif t == et.TOOL_RESULT:
            runs += 1
            verdict = _run_verdict(p)
            if not verdict.startswith("passed"):
                run_failures += 1
            code = pending_code or last_code
            pending_code = ""
            block = [f"> **Ran the code** -> {verdict}"]
            if code:
                block.append("\n" + _fence(code, language or "python"))
            err = (p.get("stderr") or "").strip()
            outp = (p.get("stdout") or "").strip()
            if err:
                block.append("\n" + _fence(err, "text"))
            elif outp:
                block.append("\n" + _fence(outp, "text"))
            body.append("".join(block) + "\n")
        elif t == et.FAULT_LOCALISED:
            concepts = p.get("concepts_involved") or []
            where = f" at line {p['line']}" if p.get("line") else ""
            if concepts:
                body.append(f"> 🎯 _{p.get('error_type') or 'the failure'}{where} was read as "
                            f"evidence about {', '.join(c.replace('_', ' ') for c in concepts)}: "
                            f"{p.get('reason') or ''}._\n")
            else:
                body.append(f"> 🎯 _{p.get('error_type') or 'The failure'}{where} was not "
                            f"attributed to any skill: {p.get('reason') or ''}._\n")
        elif t == et.HINT_ESCALATED:
            to = int(p.get("to_level") or 0)
            hint_top = max(hint_top, to)
            who = p.get("learner") or "the learner"
            rung = _RUNG[to] if 0 <= to < len(_RUNG) else ""
            body.append(f"> 💡 _{who} asked for a hint. Ladder "
                        f"{p.get('from_level', 0)} -> {to} ({rung})._\n")
        elif t == et.ARBITRATION_DECISION:
            turns += 1
            if p.get("winner"):
                spoke[p["winner"]] += 1
            else:
                silences += 1
        elif t == et.CHALLENGE_PROMPTED:
            nudges += 1
            body.append(f"> 💬 _The Coordinator invited a challenge"
                        f"{(' to the ' + _label(p['agent'])) if p.get('agent') else ''}:_ "
                        f"{(p.get('text') or '').strip()}\n")
        elif t == et.SUB_GOAL_ASSIGNED:
            assigned += 1
            body.append(f"> 📌 _{p.get('owner') or 'someone'} took "
                        f"{p.get('sub_goal') or 'a sub-goal'}: "
                        f"{(p.get('title') or '').strip()}._\n")
        elif t == et.CORRECTION:
            corrections += 1
            body.append(f"> ⚡ _{p.get('learner') or 'the learner'} challenged "
                        f"{_label(p.get('corrected_agent') or 'tutor')}._\n")
        elif t == et.LLM_COST:
            cost_usd = (p.get("session") or {}).get("cost_usd", cost_usd)
            llm_calls = (p.get("session") or {}).get("calls", llm_calls)

    out.append(f"# {title or task_title or 'LearnLoop transcript'}\n")
    meta = [f"- Session: `{session_id}`", f"- Mode: {mode}"]
    if started:
        meta.append(f"- Started: {started}")
    if model:
        meta.append(f"- Model: {model}")
    if engine:
        meta.append(f"- Engine: {engine}")
    if members:
        meta.append(f"- Members: {', '.join(members)}")
    out.append("\n".join(meta) + "\n")

    if task_statement:
        out.append("## Task\n")
        out.append(task_statement.strip() + "\n")

    out.append("## Summary\n")
    who = ", ".join(f"{_label(a)} {n}" for a, n in spoke.most_common()) or "nobody"
    out.append("\n".join([
        f"- Turns arbitrated: {turns} ({silences} ended in deliberate silence)",
        f"- Who spoke: {who}",
        f"- Hint ladder reached: level {hint_top}"
        + (f" ({_RUNG[hint_top]})" if 0 <= hint_top < len(_RUNG) else ""),
        f"- Code runs: {runs} ({run_failures} failed)",
        f"- Learner corrections: {corrections}"
        + (f" (after {nudges} Coordinator nudge{'s' if nudges != 1 else ''})" if nudges else ""),
        f"- Sub-goals taken: {assigned}",
        f"- LLM calls: {llm_calls} · cost ${cost_usd:.4f}",
        f"- Trace events: {len(events)}",
    ]) + "\n")

    out.append("## Transcript\n")
    out.extend(body or ["_(nothing was said in this session)_\n"])

    out.append("\n---\n")
    out.append("Exported from LearnLoop. Every line above is derived from the "
               "append-only trace for this session and adds nothing to it; "
               "export the `.jsonl` alongside this file for the auditable "
               "record, which is what `replay.py` and `verify.check_one_speaker` "
               "read.\n")
    return "\n".join(out)


def transcript_jsonl(events: list[dict]) -> str:
    """The trace itself, one event per line, exactly as it is stored."""
    return "\n".join(json.dumps(e, ensure_ascii=False, default=str)
                     for e in events) + ("\n" if events else "")
