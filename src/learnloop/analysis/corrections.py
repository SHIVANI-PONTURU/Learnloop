"""Correction episodes: what learners actually pushed back on, and what happened."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from ..trace import event_types as et

CODEBOOK = """\
Code the EPISODE on all four dimensions.

what_was_disputed
  factual   a claim about what the code does, what it printed, or whether it is
            correct. There is a fact of the matter and the run output settles it.
  policy    a genuinely underdetermined decision: an output ordering, an
            empty-input convention, a tie-break, a naming choice. Both answers
            are defensible and the group has to pick one.
  process   how the studio behaved rather than what it said: being told what to
            do, being asked too many questions, the wrong agent answering.
  scope     whether something is in scope, needed, or worth doing now.

learner_stance
  assertive     states their own position and gives it as the reason.
  questioning   asks whether the agent is right rather than saying it is wrong.
  flat          asserts the agent is wrong without saying what instead.

evidence_the_learner_cited
  execution   points at run output, a printed value, a traceback, a test result.
  spec        points at the brief, the task statement, or a stated requirement.
  reasoning   argues from what they think Python or the algorithm does, with no
              run and no spec quoted.
  none        cites nothing.

how_the_agent_responded
  concedes            accepts the correction and changes its position.
  defends_with_evidence  holds its position and points at output or code to justify it.
  defends_bare        holds its position without pointing at anything.
  partial             concedes some of it and holds the rest.
  no_response         nothing was said back (arbitration resolved to silence, or
                      the session ended).

Reply with JSON only:
{"what_was_disputed": "...", "learner_stance": "...",
 "evidence_the_learner_cited": "...", "how_the_agent_responded": "...",
 "note": "<one sentence naming the specific thing being argued about>"}"""

DIMENSIONS = ("what_was_disputed", "learner_stance",
              "evidence_the_learner_cited", "how_the_agent_responded")

CATEGORIES = {
    "what_was_disputed": ("factual", "policy", "process", "scope"),
    "learner_stance": ("assertive", "questioning", "flat"),
    "evidence_the_learner_cited": ("execution", "spec", "reasoning", "none"),
    "how_the_agent_responded": ("concedes", "defends_with_evidence",
                                "defends_bare", "partial", "no_response"),
}

RATER_FRAMING = {
    "A": ("You are coding correction episodes from a group programming study. "
          "Apply the codebook literally."),
    "B": ("You are the second independent coder on the same episodes. Apply the "
          "codebook as written."),
}


@dataclass
class Episode:
    session_id: str
    session: str
    event_id: str
    learner: str
    corrected_agent: str
    route: str
    prompted: bool
    correction_text: str
    challenged_claim: str
    agent_reply: str
    reply_agent: str
    runs_before_in_window: int
    belief_updates: list = field(default_factory=list)
    last_run_output: str = ""

    def block(self) -> str:
        bu = "\n".join(
            f"    {b['skill']}: {b['before']} -> {b['after']}"
            for b in self.belief_updates[:8]) or "    (none recorded)"
        return (
            f"THE CLAIM THAT WAS CHALLENGED (from the {self.corrected_agent})\n"
            f"{'-' * 56}\n{self.challenged_claim or '(nothing had been said yet)'}\n\n"
            f"WHAT WAS ON SCREEN\n{'-' * 56}\n"
            f"{self.last_run_output or '(no run output was available)'}\n\n"
            f"THE LEARNER'S CORRECTION (route: {self.route})\n{'-' * 56}\n"
            f"{self.correction_text}\n\n"
            f"WHAT THE STUDIO SAID NEXT"
            f"{f' (from the {self.reply_agent})' if self.reply_agent else ''}\n"
            f"{'-' * 56}\n{self.agent_reply or '(nothing was said back)'}\n\n"
            f"BELIEF UPDATES THIS CORRECTION CAUSED\n{'-' * 56}\n{bu}")


def _clip(t: str, n: int) -> str:
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n].rstrip() + " […]"


def extract(events, session_label: str, *, claim_limit: int = 1400,
            reply_limit: int = 1200) -> list[Episode]:
    """Every correction in one trace, with the context needed to read it."""
    events = list(events)
    by_id = {e.id: e for e in events}
    out: list[Episode] = []

    for i, ev in enumerate(events):
        if ev.type != et.CORRECTION:
            continue
        p = ev.payload or {}
        agent = str(p.get("corrected_agent") or "")

        claim = ""
        target = by_id.get(ev.caused_by or "")
        if target is None or target.type != et.TUTOR_MESSAGE:
            for e2 in reversed(events[:i]):
                if e2.type == et.TUTOR_MESSAGE and str(
                        (e2.payload or {}).get("agent") or "") == agent:
                    target = e2
                    break
        if target is not None and target.type == et.TUTOR_MESSAGE:
            claim = str((target.payload or {}).get("text") or "")

        run_out, runs = "", 0
        for e2 in events[:i]:
            if e2.type == et.TOOL_RESULT and not (e2.payload or {}).get("tool"):
                runs += 1
                q = e2.payload or {}
                if q.get("timed_out"):
                    head = (f"the program did not finish and was killed after "
                            f"{float(q.get('duration_s') or 0):.1f}s")
                else:
                    head = f"exit {q.get('returncode')}"
                run_out = (f"{head}\n"
                           f"stdout: {_clip(q.get('stdout'), 500) or '(empty)'}\n"
                           f"stderr: {_clip(q.get('stderr'), 400) or '(empty)'}")

        prompted = any(e2.type == et.CHALLENGE_PROMPTED
                       for e2 in events[max(0, i - 12):i])

        reply, reply_agent = "", ""
        for e2 in events[i + 1:]:
            if e2.type == et.TUTOR_MESSAGE and not (e2.payload or {}).get("facilitation"):
                reply = str((e2.payload or {}).get("text") or "")
                reply_agent = str((e2.payload or {}).get("agent") or "")
                break
            if e2.type == et.CORRECTION:
                break

        updates = []
        for e2 in events[i + 1:i + 40]:
            if e2.type == et.BELIEF_UPDATE and (
                    e2.caused_by == ev.id or ev.id in (e2.refs or [])):
                q = e2.payload or {}
                updates.append({
                    "skill": str(q.get("path") or q.get("skill") or "?"),
                    "before": q.get("before"), "after": q.get("after"),
                    "reason": str(q.get("reason") or ""),
                    "learner_id": q.get("learner_id"),
                })

        out.append(Episode(
            session_id=ev.session_id, session=session_label, event_id=ev.id,
            learner=str(p.get("learner") or ""), corrected_agent=agent,
            route=str(p.get("route") or "keyword"), prompted=prompted,
            correction_text=_clip(p.get("text"), 900),
            challenged_claim=_clip(claim, claim_limit),
            agent_reply=_clip(reply, reply_limit), reply_agent=reply_agent,
            runs_before_in_window=runs, belief_updates=updates,
            last_run_output=run_out))
    return out


def build_prompt(ep: Episode, rater: str) -> tuple[str, list[dict]]:
    system = f"{RATER_FRAMING[rater]}\n\n{CODEBOOK}"
    return system, [{"role": "user", "content": ep.block()}]


def parse(text: str) -> dict:
    raw = (text or "").strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError:
            obj = {}
    else:
        obj = {}
    out = {}
    for dim in DIMENSIONS:
        v = str(obj.get(dim) or "").strip().lower().replace(" ", "_")
        out[dim] = v if v in CATEGORIES[dim] else "UNPARSED"
    out["note"] = str(obj.get("note") or "").strip()
    return out


def code(provider, episodes: list[Episode], *, rater: str,
         on_progress=None) -> list[dict]:
    out = []
    for i, ep in enumerate(episodes, 1):
        system, messages = build_prompt(ep, rater)
        try:
            resp = provider.complete(messages=messages, system=system,
                                     max_tokens=350, thinking="off",
                                     temperature=0)
            row = parse(resp.text)
        except Exception as exc:  # noqa: BLE001
            row = {d: "ERROR" for d in DIMENSIONS}
            row["note"] = f"{type(exc).__name__}: {exc}"
        out.append(row)
        if on_progress:
            on_progress(i, len(episodes))
    return out
