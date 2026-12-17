"""Phase 5: co-evolutionary mutual modelling (proposal §4.4)."""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

SKILL_AREAS = ("loops", "conditionals", "functions", "data_structures",
               "strings", "io", "debugging")

_CONTRACTIONS = (
    ("’", "'"), ("‘", "'"),
    ("that's", "that is"), ("thats", "that is"),
    ("you're", "you are"), ("youre", "you are"),
    ("don't", "do not"), ("dont", "do not"),
    ("doesn't", "does not"), ("doesnt", "does not"),
    ("isn't", "is not"), ("isnt", "is not"),
    ("didn't", "did not"), ("didnt", "did not"),
    ("won't", "will not"), ("wont", "will not"),
)

CORRECTION_MARKERS = (
    "that is wrong", "you are wrong", "that is not right", "that is not correct",
    "not correct", "incorrect", "that is false",
    "i disagree", "i do not agree",
    "i do not think that is right", "i do not think that is correct",
    "i do not think you are right",
    "you made a mistake", "you misread", "you are mistaken", "you misunderstood",
    "that is not what", "no, it", "no it does not", "actually it", "actually, it",
)

_now = lambda: datetime.now(timezone.utc).isoformat()  # noqa: E731


def _normalise(message: str) -> str:
    msg = (message or "").lower()
    for raw, canonical in _CONTRACTIONS:
        msg = msg.replace(raw, canonical)
    return msg


def detect_correction(message: str) -> bool:
    msg = _normalise(message)
    return any(k in msg for k in CORRECTION_MARKERS)


_STRING_OPS = re.compile(
    r"\.(?:split|rsplit|splitlines|join|strip|lstrip|rstrip|upper|lower|title|"
    r"capitalize|replace|startswith|endswith|find|rfind|format|zfill|ljust|"
    r"rjust|center|encode|isdigit|isalpha|isalnum|isspace)\s*\("
    r"|\bf['\"]|\bstr\s*\(|\bord\s*\(|\bchr\s*\(|%\s*\(|['\"]\s*%\s*")

_TOPIC_PATTERNS = (
    ("loops", re.compile(r"\bfor\b|\bwhile\b|\brange\s*\(|\benumerate\s*\(|\bzip\s*\(")),
    ("conditionals", re.compile(r"\bif\b|\belif\b|\belse\b")),
    ("functions", re.compile(r"\bdef\b|\blambda\b|\breturn\b|\byield\b")),
    ("data_structures", re.compile(
        r"\[|\{|\blist\s*\(|\bdict\s*\(|\bset\s*\(|\btuple\s*\(|\blen\s*\("
        r"|\.(?:append|extend|insert|remove|pop|keys|values|items|sort|add|update)\s*\(")),
    ("strings", _STRING_OPS),
    ("io", re.compile(r"\bprint\s*\(|\binput\s*\(|\bopen\s*\(")),
)

_COMMENT = re.compile(r"#[^\n]*")
_LITERAL = re.compile(r"('''|\"\"\"|'|\")(?:\\.|(?!\1).)*?\1", re.S)


def _strip_prose(code: str) -> str:
    text = _COMMENT.sub("", code or "")
    return _LITERAL.sub(lambda m: m.group(1) * 2, text)


def infer_topics(code: str) -> list[str]:
    """Which skill areas this code EXERCISES. Evidence attribution, not blame."""
    text = _strip_prose(code)
    return [name for name, pattern in _TOPIC_PATTERNS if pattern.search(text)]


def default_models(learner_id: str) -> dict:
    return {
        "version": 1,
        "learner_id": learner_id,
        "updated": _now(),
        "ai_model_of_learner": {
            "skills": {a: {"level": 0.3, "confidence": 0.2} for a in SKILL_AREAS},
            "runs_observed": 0,
            "misconceptions": [],
            "preferred_scaffolding": {"hint_level": 1},
            "engagement": "neutral",
            "narrative": "",
            "narrative_edited": "",
        },
        "learner_model_of_ai": {
            "perceived_reliability": 0.7,
            "corrections": 0,
            "blind_spots": [],
        },
        "ai_self_model": {
            "confidence_by_agent": {a: 0.7 for a in
                                    ("critic", "debugger", "planner", "solver", "motivator")},
            "blind_spots": [],
            "hypotheses": [],
        },
        "trust_signal": 0.6,
    }


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


class CoEvolution:
    """The mutual-model store + the transparent update rules."""

    def __init__(self, learner_id: str, models_dir: Path | None, *, enabled: bool = True,
                 step: float | None = None, damping: float | None = None):
        self.learner_id = learner_id
        self.models_dir = Path(models_dir) if models_dir else None
        self.enabled = enabled
        if step is None or damping is None:
            from .config import get_settings
            s = get_settings()
            step = s.belief_step if step is None else step
            damping = s.belief_confidence_damping if damping is None else damping
        self.step = float(step)
        self.damping = float(damping)
        self.models = self._load()

    def _evidence_step(self, skill: str) -> float:
        """How far one observation moves ``skill``, damped by current confidence."""
        conf = 0.0
        try:
            conf = float(self.models["ai_model_of_learner"]["skills"][skill].get("confidence", 0.0))
        except (KeyError, TypeError, ValueError):
            pass
        return round(self.step * (1.0 - self.damping * _clamp(conf)), 4)

    def path(self) -> Path | None:
        if self.models_dir is None:
            return None
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", self.learner_id)
        return self.models_dir / f"{safe}.json"

    def _load(self) -> dict:
        p = self.path()
        if p is not None and p.exists():
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(doc, dict) and doc.get("version") == 1:
                    return doc
            except (OSError, json.JSONDecodeError):
                pass
        return default_models(self.learner_id)

    def save(self) -> None:
        p = self.path()
        if p is None:
            return
        self.models["updated"] = _now()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.models, indent=2, ensure_ascii=False), encoding="utf-8")

    def _set(self, path: str, value, reason: str) -> dict:
        """Set a dotted path, returning the {path, before, after, reason} record."""
        parts = path.split(".")
        node = self.models
        for key in parts[:-1]:
            node = node.setdefault(key, {})
        before = node.get(parts[-1])
        node[parts[-1]] = value
        return {"path": path, "before": before, "after": value, "reason": reason}

    def _bump(self, path: str, delta: float, reason: str, lo=0.0, hi=1.0) -> dict | None:
        parts = path.split(".")
        node = self.models
        for key in parts[:-1]:
            node = node.setdefault(key, {})
        before = float(node.get(parts[-1], 0.0))
        after = round(_clamp(before + delta, lo, hi), 3)
        if after == before:
            return None
        node[parts[-1]] = after
        return {"path": path, "before": before, "after": after, "reason": reason}

    def apply_correction(self, *, agent: str, learner_text: str, topics: list[str]) -> list[dict]:
        """A learner contradicted/overrode ``agent``. The heart of co-evolution."""
        if not self.enabled:
            return []
        ups: list[dict] = []
        for t in topics:
            ups.append(self._bump(f"ai_model_of_learner.skills.{t}.level", +0.08,
                                  f"learner correctly challenged the {agent}"))
            ups.append(self._bump(f"ai_model_of_learner.skills.{t}.confidence", +0.05,
                                  "corrections are strong evidence"))
            ups.append(self._count(t, kind="corrections"))
        ups.append(self._bump(f"ai_self_model.confidence_by_agent.{agent}", -0.10,
                              "corrected by the learner"))
        self.models["ai_self_model"]["blind_spots"].append(
            {"agent": agent, "text": (learner_text or "")[:200], "ts": _now()})
        ups.append({"path": "ai_self_model.blind_spots", "before": None,
                    "after": {"agent": agent, "text": (learner_text or "")[:200]},
                    "reason": "blind spot recorded"})
        ups.append(self._bump("learner_model_of_ai.perceived_reliability", -0.05,
                              "the learner caught an error"))
        n = int(self.models["learner_model_of_ai"].get("corrections", 0)) + 1
        ups.append(self._set("learner_model_of_ai.corrections", n, "correction counted"))
        self.models["learner_model_of_ai"]["blind_spots"].append(
            {"agent": agent, "text": (learner_text or "")[:200], "ts": _now()})
        ups.append(self._bump("trust_signal", +0.02, "correction acknowledged and applied"))
        self.save()
        return [u for u in ups if u]

    def apply_run_result(self, *, ok: bool, topics: list[str], same_error_streak: int,
                         implicated: list[str] | None = None,
                         recovered: bool = False) -> list[dict]:
        """Passive evidence from a sandbox run."""
        if not self.enabled:
            return []
        ups: list[dict] = []
        ups.append(self._count_run())
        if ok:
            for t in topics:
                step = self._evidence_step(t)
                ups.append(self._bump(f"ai_model_of_learner.skills.{t}.level", +step,
                                      f"passing run (+{step:.3f}, confidence-scaled)"))
                ups.append(self._bump(f"ai_model_of_learner.skills.{t}.confidence", +0.06,
                                      "observed success"))
                ups.append(self._count(t))
            if recovered:
                step = self._evidence_step("debugging")
                ups.append(self._bump("ai_model_of_learner.skills.debugging.level", +step,
                                      f"fixed a failing run (+{step:.3f}, confidence-scaled)"))
                ups.append(self._bump("ai_model_of_learner.skills.debugging.confidence", +0.06,
                                      "observed a recovery from an error"))
                ups.append(self._count("debugging"))
            ups.append(self._set("ai_model_of_learner.engagement", "high", "productive iteration"))
        else:
            blamed = [t for t in (implicated or []) if t in SKILL_AREAS]
            for t in list(dict.fromkeys(list(topics) + blamed)):
                if t in blamed:
                    step = self._evidence_step(t) * 0.5
                    ups.append(self._bump(f"ai_model_of_learner.skills.{t}.level", -step,
                                          f"failing run blamed on {t} "
                                          f"(-{step:.3f}, confidence-scaled)"))
                    ups.append(self._bump(f"ai_model_of_learner.skills.{t}.confidence", +0.04,
                                          "observed an attempt that went wrong here"))
                else:
                    ups.append(self._bump(f"ai_model_of_learner.skills.{t}.confidence", +0.02,
                                          "exercised in a run that failed elsewhere"))
                ups.append(self._count(t))
            if same_error_streak >= 3:
                ups.append(self._bump("ai_model_of_learner.skills.debugging.level", -0.03,
                                      f"same error {same_error_streak}x"))
                ups.append(self._set("ai_model_of_learner.engagement", "low",
                                     "stuck on the same error"))
        self.save()
        return [u for u in ups if u]

    _EVIDENCE_KINDS = {"observations": "one more observed run",
                       "corrections": "one more challenge from the learner"}

    def _count(self, skill: str, kind: str = "observations") -> dict:
        """Increment a per-skill evidence count, creating it if absent."""
        node = self.models["ai_model_of_learner"]["skills"].setdefault(
            skill, {"level": 0.3, "confidence": 0.2})
        before = int(node.get(kind, 0))
        node[kind] = before + 1
        return {"path": f"ai_model_of_learner.skills.{skill}.{kind}",
                "before": before, "after": before + 1,
                "reason": self._EVIDENCE_KINDS.get(kind, "one more observation")}

    def _count_run(self) -> dict:
        """One executed run watched, counted once (see ``runs_observed``)."""
        m = self.models["ai_model_of_learner"]
        before = self.runs_observed()
        m["runs_observed"] = before + 1
        return {"path": "ai_model_of_learner.runs_observed",
                "before": before, "after": before + 1,
                "reason": "one more executed run watched"}

    def runs_observed(self) -> int:
        """How many runs this model has actually watched."""
        m = self.models.get("ai_model_of_learner", {}) or {}
        stored = m.get("runs_observed")
        if isinstance(stored, int) and stored >= 0:
            return stored
        skills = m.get("skills", {}) or {}
        return max((int((v or {}).get("observations", 0) or 0) for v in skills.values()),
                   default=0)

    def evidence(self) -> dict:
        """How much of anything this model has actually been built from."""
        runs = self.runs_observed()
        corrections = int(
            (self.models.get("learner_model_of_ai", {}) or {}).get("corrections", 0) or 0)
        edited = bool((self.models.get("ai_model_of_learner", {}) or {}).get("narrative"))
        return {"runs": runs, "corrections": corrections, "narrative_edited": edited,
                "total": runs + corrections, "cold_start": not (runs or corrections or edited)}

    def apply_hint_escalation(self, to_level: int) -> list[dict]:
        """The learner asked for more scaffolding, so remember the preference."""
        if not self.enabled:
            return []
        ups = [self._set("ai_model_of_learner.preferred_scaffolding.hint_level", int(to_level),
                         "learner escalated the hint ladder")]
        self.save()
        return ups

    def apply_learner_edit(self, *, skill: str, level: float) -> list[dict]:
        """Negotiable OLM: the learner directly edits their own skill estimate."""
        if not self.enabled or skill not in SKILL_AREAS:
            return []
        ups = [
            self._set(f"ai_model_of_learner.skills.{skill}.level", round(_clamp(float(level)), 3),
                      "learner edited their own model (negotiable OLM)"),
            self._set(f"ai_model_of_learner.skills.{skill}.confidence", 0.4,
                      "self-report: level accepted, confidence reset"),
            self._bump("trust_signal", +0.02, "learner exercised control over their model"),
        ]
        self.save()
        return [u for u in ups if u]

    EXPERIENCE_BASELINE = {"beginner": 0.30, "some": 0.45, "confident": 0.60}

    def apply_self_report(self, *, topics: dict, experience: str = "") -> list[dict]:
        """Seed the learner model from the first-run questionnaire."""
        if not self.enabled:
            return []
        ups: list[dict] = []

        base = self.EXPERIENCE_BASELINE.get((experience or "").strip().lower())
        if base is not None:
            for skill in SKILL_AREAS:
                ups.append(self._set(f"ai_model_of_learner.skills.{skill}.level", base,
                                     f"self-reported experience level: {experience}"))

        for skill, conf in (topics or {}).items():
            if skill not in SKILL_AREAS:
                continue
            try:
                level = round(_clamp(float(conf)), 3)
            except (TypeError, ValueError):
                continue
            ups.append(self._set(f"ai_model_of_learner.skills.{skill}.level", level,
                                 "learner self-rated this topic in the questionnaire"))

        if topics:
            weakest = min(topics.values(), default=1.0)
            try:
                weakest = float(weakest)
            except (TypeError, ValueError):
                weakest = 1.0
            if weakest <= 0.35:
                ups.append(self._set("ai_model_of_learner.preferred_scaffolding.hint_level", 2,
                                     "self-reported low confidence in at least one topic"))

        self.save()
        return [u for u in ups if u]

    def compose_narrative(self) -> str:
        """Plain-English account of the current beliefs, derived from the numbers."""
        m = self.models["ai_model_of_learner"]
        skills = m.get("skills", {})
        nice = lambda k: k.replace("_", " ")  # noqa: E731

        def lvl(k):
            return float(skills.get(k, {}).get("level", 0.0))

        def obs(k):
            return int(skills.get(k, {}).get("observations", 0))

        seen = sorted((k for k in skills if obs(k) > 0), key=lambda k: -lvl(k))
        total_obs = self.runs_observed()
        challenges = int(
            (self.models.get("learner_model_of_ai", {}) or {}).get("corrections", 0) or 0)

        lines = []
        if not seen:
            if challenges:
                lines.append(
                    f"I have not watched you run any code yet, so nothing below comes from "
                    f"an execution. What I do have is the {challenges} time"
                    f"{'s' if challenges != 1 else ''} you pushed back on one of the agents, "
                    "and those are what have moved these numbers off their starting values.")
            else:
                lines.append("I have not watched you run any code yet, so everything below is "
                             "a starting guess rather than something I have observed.")
        else:
            strong = [k for k in seen if lvl(k) >= 0.55]
            weak = [k for k in seen if lvl(k) <= 0.35]
            middling = [k for k in seen if 0.35 < lvl(k) < 0.55]
            lines.append(
                f"This is built from {total_obs} run{'s' if total_obs != 1 else ''} I have "
                f"watched, across {len(seen)} topic{'s' if len(seen) != 1 else ''}.")
            if strong:
                lines.append("You look comfortable with "
                             + ", ".join(f"{nice(k)} ({lvl(k):.2f}, {obs(k)} run"
                                         f"{'s' if obs(k) != 1 else ''})" for k in strong) + ".")
            if middling:
                lines.append("You are getting there on "
                             + ", ".join(f"{nice(k)} ({lvl(k):.2f})" for k in middling) + ".")
            if weak:
                lines.append("You still seem to be building confidence in "
                             + ", ".join(f"{nice(k)} ({lvl(k):.2f})" for k in weak) + ".")
            unseen = [k for k in skills if obs(k) == 0]
            if unseen:
                lines.append("I have seen nothing from you yet on "
                             + ", ".join(nice(k) for k in sorted(unseen))
                             + ", so those are still defaults, not judgements.")

        mis = [x.get("text", "") for x in m.get("misconceptions", []) if x.get("text")]
        if mis:
            lines.append("Things I have seen trip you up: " + "; ".join(mis[-3:]) + ".")

        lines.append(f"Your engagement reads as {m.get('engagement', 'neutral')}, "
                     f"and you tend to want hints around level "
                     f"{m.get('preferred_scaffolding', {}).get('hint_level', 1)}.")

        corrections = self.models.get("learner_model_of_ai", {}).get("corrections", 0)
        if corrections:
            lines.append(f"You have corrected me {corrections} time"
                         f"{'s' if corrections != 1 else ''}, which lowered how much "
                         "I trust my own read of you.")
        return " ".join(lines)

    def narrative(self) -> dict:
        """What to SHOW the learner: their own words if they edited, else derived."""
        m = self.models["ai_model_of_learner"]
        override = (m.get("narrative") or "").strip()
        return {
            "text": override or self.compose_narrative(),
            "edited": bool(override),
            "edited_at": m.get("narrative_edited") or "",
            "derived": self.compose_narrative(),
        }

    def set_narrative(self, text: str) -> list[dict]:
        """The learner rewrites what the system believes about them."""
        m = self.models["ai_model_of_learner"]
        clean = (text or "").strip()[:4000]
        updates = [self._set("ai_model_of_learner.narrative", clean, "learner_edited_narrative")]
        m["narrative_edited"] = _now() if clean else ""
        self.save()
        return updates

    def context_block(self) -> str:
        """Learner-model block injected into content and planner context when mutual modelling is on."""
        if not self.enabled:
            return ""
        m = self.models["ai_model_of_learner"]
        skills = ", ".join(
            f"{k} {v['level']:.1f}(conf {v['confidence']:.1f})" for k, v in m["skills"].items())
        mis = "; ".join(x["text"] for x in m["misconceptions"][-3:]) or "none recorded"
        self_conf = self.models["ai_self_model"]["confidence_by_agent"]
        own = (m.get("narrative") or "").strip()
        own_block = (f"- IN THEIR OWN WORDS (they edited this themselves, treat it as "
                     f"more authoritative than the estimates above): {own}\n") if own else ""
        return (
            "[LEARNER MODEL] (beliefs, not facts: the learner can correct you, and "
            "corrections update these)\n"
            f"- skill estimates: {skills}\n"
            f"- recent misconceptions: {mis}\n"
            f"- preferred scaffolding: hint level {m['preferred_scaffolding']['hint_level']}\n"
            f"- engagement: {m['engagement']}\n"
            f"{own_block}"
            f"- your stated confidence should reflect: {self_conf}\n"
            "[END LEARNER MODEL]"
        )


_SHARED: dict[tuple, "CoEvolution"] = {}
_SHARED_LOCK = threading.Lock()


def shared_coevolution(learner_id: str, models_dir: Path | None, *,
                       enabled: bool = True) -> CoEvolution:
    key = (learner_id, str(models_dir) if models_dir else "", bool(enabled))
    with _SHARED_LOCK:
        inst = _SHARED.get(key)
        if inst is None:
            inst = CoEvolution(learner_id, models_dir, enabled=enabled)
            _SHARED[key] = inst
        return inst
