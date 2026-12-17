"""Career guidance, a dedicated advisory voice OUTSIDE the bidding loop."""
from __future__ import annotations

import json

from ..text import clean_agent_text

CAREER_SYSTEM = (
    "You are LearnLoop's career-guidance mentor for a student learning Python. "
    "You are given (a) the student's own profile, (b) the studio's evidence-based "
    "beliefs about their skills (an open learner model built from real code runs, "
    "hints, and corrections), and (c) excerpts of their recent chat activity.\n\n"
    "Recommend 2-3 concrete career directions that fit the EVIDENCE, not flattery. "
    "For each: why it fits (cite the specific skills/behaviours you were shown), "
    "what to learn next (a realistic 3-step track), and one small project to start "
    "this week. Be honest about gaps the evidence shows, framed as next steps, "
    "never as verdicts. If the evidence is thin, say so and base advice on the "
    "stated goals/interests instead. Use short markdown sections with ## headings. "
    "Do not invent activity that is not in the excerpts."
)

_MAX_HISTORY_LINES = 60
_MAX_LINE_CHARS = 240

TRACKS: tuple[dict, ...] = (
    {"id": "data", "label": "Data analysis",
     "blurb": "Shaping, summarising and asking questions of data.",
     "weights": {"data_structures": 3, "loops": 2, "strings": 2, "io": 2,
                 "functions": 1, "conditionals": 1, "debugging": 1}},
    {"id": "backend", "label": "Backend and automation",
     "blurb": "Scripts and services that do a job reliably, unattended.",
     "weights": {"functions": 3, "io": 3, "debugging": 2, "conditionals": 2,
                 "data_structures": 2, "loops": 1, "strings": 1}},
    {"id": "web", "label": "Web development",
     "blurb": "Turning logic into something other people can click.",
     "weights": {"strings": 3, "functions": 2, "conditionals": 2,
                 "data_structures": 2, "io": 2, "loops": 1, "debugging": 1}},
    {"id": "qa", "label": "Testing and quality",
     "blurb": "Finding the case that breaks it, before a user does.",
     "weights": {"debugging": 4, "conditionals": 3, "functions": 2,
                 "loops": 1, "data_structures": 1, "strings": 1, "io": 1}},
    {"id": "research", "label": "Research and modelling",
     "blurb": "Expressing an idea precisely enough to compute it.",
     "weights": {"functions": 3, "loops": 3, "data_structures": 2,
                 "conditionals": 2, "debugging": 1, "strings": 1, "io": 1}},
)


def fit_scores(models: dict | None) -> list[dict]:
    """Deterministic career-fit shares from the open learner model."""
    skills = ((models or {}).get("ai_model_of_learner") or {}).get("skills") or {}

    def level(area: str) -> float:
        v = skills.get(area)
        if isinstance(v, dict):
            v = v.get("level", 0.0)
        try:
            return max(0.0, min(1.0, float(v)))
        except (TypeError, ValueError):
            return 0.0

    raw = []
    for t in TRACKS:
        total_w = sum(t["weights"].values()) or 1
        score = sum(w * level(a) for a, w in t["weights"].items()) / total_w
        raw.append({"id": t["id"], "label": t["label"], "blurb": t["blurb"],
                    "score": round(score, 4)})

    total = sum(r["score"] for r in raw)
    for r in raw:
        r["pct"] = round(100 * r["score"] / total, 1) if total > 0 else round(100 / len(raw), 1)
    raw.sort(key=lambda r: (-r["pct"], r["label"]))

    confs = []
    for area in set().union(*(t["weights"] for t in TRACKS)):
        v = skills.get(area)
        if isinstance(v, dict):
            try:
                confs.append(float(v.get("confidence", 0.0)))
            except (TypeError, ValueError):
                pass
    evidence = round(sum(confs) / len(confs), 3) if confs else 0.0
    for r in raw:
        r["evidence"] = evidence
    return raw


def _skills_block(models: dict | None) -> str:
    m = (models or {}).get("ai_model_of_learner") or {}
    skills = m.get("skills") or {}
    if not skills:
        return "(no skill evidence yet, the learner hasn't worked with the studio much)"
    lines = []
    for k, v in sorted(skills.items()):
        if isinstance(v, dict):
            lines.append(f"- {k}: level {v.get('level', '?')} "
                         f"(confidence {v.get('confidence', '?')})")
        else:
            lines.append(f"- {k}: {v}")
    mis = m.get("misconceptions") or []
    if mis:
        lines.append("Observed misconceptions: " + "; ".join(str(x) for x in mis[:6]))
    eng = m.get("engagement")
    if eng:
        lines.append(f"Engagement: {json.dumps(eng) if isinstance(eng, dict) else eng}")
    return "\n".join(lines)


def build_career_prompt(*, profile: dict, models: dict | None,
                        history_lines: list[str], history_source: str) -> str:
    """Assemble the user prompt. Pure, no I/O, no LLM."""
    hist = [ln[:_MAX_LINE_CHARS] for ln in history_lines[-_MAX_HISTORY_LINES:]]
    history = "\n".join(hist) if hist else "(no chat history yet)"
    return (
        "STUDENT PROFILE (self-reported):\n"
        f"- name: {profile.get('name') or '(not given)'}\n"
        f"- experience: {profile.get('experience') or '(not given)'}\n"
        f"- goals: {profile.get('goals') or '(not given)'}\n"
        f"- interests: {profile.get('interests') or '(not given)'}\n\n"
        "STUDIO'S BELIEFS ABOUT THE STUDENT (open learner model, evidence-based):\n"
        f"{_skills_block(models)}\n\n"
        f"RECENT CHAT ACTIVITY (source: {history_source}):\n{history}\n\n"
        "Give your career guidance now."
    )


def history_from_traces(store, learner_id: str) -> tuple[list[str], str]:
    """Every chat line this learner produced, group chat preferred, from the traces."""
    from .rehydrate import participated

    group_rows: list[tuple[str, list]] = []
    personal_rows: list[tuple[str, list]] = []
    for sid in store.list_sessions():
        try:
            events = store.load(sid)
        except Exception:  # noqa: BLE001
            continue
        if not events or not participated(events, learner_id):
            continue
        is_group = events[0].payload.get("mode") == "group" or sid.startswith("grp_")
        (group_rows if is_group else personal_rows).append((events[0].ts, events))

    for rows, source in ((group_rows, "group chat"), (personal_rows, "personal chat")):
        rows.sort(key=lambda r: r[0])
        lines: list[str] = []
        for _ts, events in rows:
            lines += chat_lines_from_events(events)
        if lines:
            return lines, source
    return [], "no chat history yet"


def chat_lines_from_events(events) -> list[str]:
    """Learner/agent message lines from a session's trace events (duck-typed)."""
    lines: list[str] = []
    for e in events:
        p = getattr(e, "payload", None) or (e.get("payload") if isinstance(e, dict) else {}) or {}
        etype = getattr(e, "type", None) or (e.get("type") if isinstance(e, dict) else "")
        if etype == "learner_message":
            who = p.get("learner") or "learner"
            lines.append(f"{who}: {p.get('text', '')}")
        elif etype == "tutor_message":
            lines.append(f"[{p.get('agent', 'tutor')}]: {p.get('text', '')}")
    return lines


def career_advice(llm, *, profile: dict, models: dict | None,
                  history_lines: list[str], history_source: str,
                  max_tokens: int = 1800) -> str:
    prompt = build_career_prompt(profile=profile, models=models,
                                 history_lines=history_lines,
                                 history_source=history_source)
    resp = llm.complete(system=CAREER_SYSTEM,
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=max_tokens)
    return clean_agent_text(resp.text)


class CareerStore:
    """Every analysis a learner has run, newest last, one JSON file each."""

    MAX_KEPT = 25

    def __init__(self, directory) -> None:
        from pathlib import Path
        self.dir = Path(directory)

    def _path(self, learner_id: str):
        safe = "".join(c if (c.isalnum() or c in "-_") else "_" for c in str(learner_id))
        return self.dir / f"{safe}.json"

    def list(self, learner_id: str) -> list[dict]:
        p = self._path(learner_id)
        if not p.exists():
            return []
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return data if isinstance(data, list) else []

    def add(self, learner_id: str, entry: dict) -> list[dict]:
        rows = self.list(learner_id)
        rows.append(entry)
        rows = rows[-self.MAX_KEPT:]
        self.dir.mkdir(parents=True, exist_ok=True)
        self._path(learner_id).write_text(
            json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        return rows
