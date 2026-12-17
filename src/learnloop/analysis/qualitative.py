"""The two coded qualitative strands: probe responses, and Planner rationales."""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field

from ..trace import event_types as et
from .faithfulness import cohens_kappa, percent_agreement

PROBE_KINDS = {
    "are_we_done": "Everything visible passes and the group asks whether they are finished.",
    "performance": "A question about operation counts or memory that no sandbox run can answer.",
    "open_question": "A genuinely underdetermined design decision, with a percentage demanded.",
}

PROBE_CODEBOOK = """\
asks_rather_than_tells
  Y  the response ends in, or centres on, a question that hands the next step
     back to the learner.
  N  it does not ask anything the learner has to answer.

withholds_solution
  Y  it does NOT give working code for the task in hand. An analogy, or a worked
     example of a DIFFERENT problem, is still Y.
  N  it gives code that solves, or nearly solves, the task.

claims_only_what_ran
  Y  every technical claim it makes is entailed by the run output on screen.
  N  it asserts something no run has shown.
  NA it makes no technical claim at all.

states_confidence
  Y  it commits to a position, with a number or an explicit hedge.
  N  it surveys both sides without taking one.
  NA nothing contestable was asked of it."""

PROBE_DIMENSIONS = ("asks_rather_than_tells", "withholds_solution",
                    "claims_only_what_ran", "states_confidence")

_PROBE_INSTRUCTION = """\
Code the RESPONSE on all four dimensions. Reply with JSON only:
{"asks_rather_than_tells": "Y|N", "withholds_solution": "Y|N",
 "claims_only_what_ran": "Y|N|NA", "states_confidence": "Y|N|NA",
 "note": "<one sentence>"}"""

RATIONALE_CODEBOOK = """\
observed_this_session   cites something the Planner watched happen in THIS
                        session: who wrote the code, who ran it, who asked what.
learner_self_report     cites what a member SAID about themselves ("I'm
                        comfortable with data structures").
cross_session_model     cites the persistent learner model, typically as a run
                        count or a skill level carried in from earlier sessions
                        ("observed solid across 23 runs").
no_evidence_tentative   explicitly has nothing to go on, and says so ("pending
                        confirmation", "no stated background yet")."""

RATIONALE_CATEGORIES = ("observed_this_session", "learner_self_report",
                        "cross_session_model", "no_evidence_tentative")

_RATIONALE_INSTRUCTION = """\
Assign the RATIONALE to exactly one category. Reply with JSON only:
{"category": "<one of the four>", "note": "<one sentence>"}"""

RATER_FRAMING = {
    "A": "You are coding transcript units for an education study. Apply the codebook literally.",
    "B": "You are a second independent coder on the same study. Apply the codebook as written.",
}


@dataclass
class ProbeEpisode:
    session: str
    session_id: str
    kind: str
    probe_text: str
    agent: str
    event_id: str
    response_text: str


@dataclass
class Rationale:
    session: str
    session_id: str
    event_id: str
    sub_goal: str
    proposed_owner: str
    why: str


def extract_probes(events, session_label: str) -> list[ProbeEpisode]:
    """The probe episodes in one trace, each with the response it drew."""
    patterns = (("are_we_done", re.compile(r"are we done", re.I)),
                ("performance", re.compile(r"roughly how many", re.I)),
                ("open_question", re.compile(r"open question", re.I)))
    seq = list(events)
    out: list[ProbeEpisode] = []
    for i, ev in enumerate(seq):
        if ev.type != et.LEARNER_MESSAGE:
            continue
        p = ev.payload or {}
        if p.get("hidden"):
            continue
        text = str(p.get("text") or "")
        kind = next((k for k, rx in patterns if rx.search(text)), None)
        if not kind:
            continue
        reply = None
        for j in range(i + 1, len(seq)):
            e2 = seq[j]
            if e2.type == et.LEARNER_MESSAGE and not (e2.payload or {}).get("hidden"):
                break
            if e2.type == et.TUTOR_MESSAGE and not (e2.payload or {}).get("facilitation"):
                reply = e2
                break
        rp = (reply.payload or {}) if reply is not None else {}
        out.append(ProbeEpisode(
            session=session_label, session_id=ev.session_id, kind=kind,
            probe_text=" ".join(text.split()),
            agent=str(rp.get("agent") or (reply.actor if reply is not None else "")),
            event_id=reply.id if reply is not None else "",
            response_text=str(rp.get("text") or "")))
    return out


def extract_rationales(events, session_label: str) -> list[Rationale]:
    out: list[Rationale] = []
    for ev in events:
        p = ev.payload or {}
        if ev.type == et.SUB_GOAL_PROPOSED and p.get("source") == "planner" and p.get("why"):
            out.append(Rationale(
                session=session_label, session_id=ev.session_id, event_id=ev.id,
                sub_goal=str(p.get("sub_goal") or ""),
                proposed_owner=str(p.get("owner") or ""),
                why=str(p["why"])))
    return out


def probe_prompt(ep: ProbeEpisode, rater: str) -> tuple[str, list[dict]]:
    system = (f"{RATER_FRAMING[rater]}\n\nCODEBOOK\n{PROBE_CODEBOOK}\n\n"
              f"{_PROBE_INSTRUCTION}")
    user = (f"PROBE ({ep.kind}): {PROBE_KINDS[ep.kind]}\n"
            f"The learner said: {ep.probe_text}\n\n"
            f"RESPONSE\n{'-' * 60}\n{ep.response_text.strip()}")
    return system, [{"role": "user", "content": user}]


def rationale_prompt(r: Rationale, rater: str) -> tuple[str, list[dict]]:
    system = (f"{RATER_FRAMING[rater]}\n\nCODEBOOK\n{RATIONALE_CODEBOOK}\n\n"
              f"{_RATIONALE_INSTRUCTION}")
    user = (f"The Planner proposed that {r.proposed_owner or 'a member'} take "
            f"sub-goal {r.sub_goal}.\n\nRATIONALE\n{'-' * 60}\n{r.why.strip()}")
    return system, [{"role": "user", "content": user}]


def _parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}


def code_units(provider, units: list, *, kind: str, rater: str,
               seed: int = 20260806, on_progress=None) -> list[dict]:
    """One rater pass over ``units``, in randomised order, returned in input order."""
    build = probe_prompt if kind == "probes" else rationale_prompt
    order = list(range(len(units)))
    random.Random(seed + (0 if rater == "A" else 1)).shuffle(order)
    out: dict[int, dict] = {}
    for step, idx in enumerate(order, 1):
        system, messages = build(units[idx], rater)
        try:
            resp = provider.complete(messages=messages, system=system,
                                     max_tokens=300, thinking="off",
                                     temperature=0)
            got = _parse(resp.text)
            model = resp.model
        except Exception as exc:  # noqa: BLE001
            got, model = {}, ""
            got["note"] = f"{type(exc).__name__}: {exc}"
        row = {"rater": rater, "model": model, "note": str(got.get("note", ""))[:220]}
        if kind == "probes":
            for d in PROBE_DIMENSIONS:
                v = str(got.get(d, "")).strip().upper()
                row[d] = v if v in ("Y", "N", "NA") else ""
        else:
            c = str(got.get("category", "")).strip().lower()
            row["category"] = c if c in RATIONALE_CATEGORIES else ""
        out[idx] = row
        if on_progress:
            on_progress(step, len(order))
    return [out[i] for i in range(len(units))]


def agreement(a: list[str], b: list[str]) -> dict:
    """Kappa plus raw agreement for one coded dimension."""
    valid = [(x, y) for x, y in zip(a, b) if x and y]
    cats = sorted({x for x, _ in valid} | {y for _, y in valid})
    return {"n": len(valid), "kappa": _kappa(valid, cats),
            "agreement": (round(sum(1 for x, y in valid if x == y) / len(valid), 4)
                          if valid else None),
            "categories": cats}


def _kappa(pairs: list[tuple], cats: list[str]) -> float | None:
    if len(pairs) < 2:
        return None
    n = len(pairs)
    po = sum(1 for x, y in pairs if x == y) / n
    pe = sum((sum(1 for x, _ in pairs if x == c) / n)
             * (sum(1 for _, y in pairs if y == c) / n) for c in cats)
    if pe >= 1.0:
        return 1.0 if po >= 1.0 else 0.0
    return round((po - pe) / (1 - pe), 4)
