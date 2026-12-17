"""Per-learner preferences, the Settings page's store (one JSON per learner)."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

_LOCK = threading.Lock()

DIFFICULTIES = ("beginner", "intermediate", "advanced")
TONES = ("socratic", "formal", "simple", "step_by_step")

DEFAULTS: dict = {
    "language": "python",
    "languages": [],
    "difficulty": "beginner",
    "tone": "socratic",
    "hint_depth": 5,
    "hints_enabled": True,
    "explanations_enabled": True,
    "motivator_enabled": True,
    "solver_enabled": True,
    "show_latency": True,
    "show_cost": True,
    "idle_nudge_s": 60,
    "max_session_llm_calls": 400,
}

TONE_LINES = {
    "socratic": "",
    "formal": ("Respond in a formal, precise register: complete sentences, correct "
               "terminology, no slang or emoji."),
    "simple": ("Respond in the SIMPLEST possible language: short sentences, everyday "
               "words, one idea at a time, as if to someone brand new to programming."),
    "step_by_step": ("Structure every response as small numbered steps the learner can "
                     "follow one at a time; never present more than one step's worth of "
                     "new thinking at once."),
}

LANGUAGE_LABELS = {"python": "Python", "java": "Java", "c": "C", "r": "R"}

DIFFICULTY_LINES = {
    "beginner": "",
    "intermediate": "Assume some experience: skip the basics unless asked.",
    "advanced": ("Assume an ADVANCED learner: be terse, use precise terminology, and "
                 "push toward edge cases and efficiency."),
}


def _clamp_int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def validate(updates: dict, base: dict) -> dict:
    """Merge ``updates`` into ``base``, keeping every field in its legal range."""
    out = json.loads(json.dumps(base))
    u = updates or {}
    if u.get("difficulty") in DIFFICULTIES:
        out["difficulty"] = u["difficulty"]
    if u.get("tone") in TONES:
        out["tone"] = u["tone"]
    if str(u.get("language", "")).lower() in ("python", "java", "c", "r"):
        out["language"] = str(u["language"]).lower()
    if isinstance(u.get("languages"), list):
        seen: list[str] = []
        for item in u["languages"]:
            name = str(item).lower().strip()
            if name in ("python", "java", "c", "r") and name not in seen:
                seen.append(name)
        out["languages"] = seen
    for flag in ("hints_enabled", "explanations_enabled", "motivator_enabled",
                 "solver_enabled", "show_latency", "show_cost"):
        if flag in u:
            out[flag] = bool(u[flag])
    if "idle_nudge_s" in u:
        out["idle_nudge_s"] = _clamp_int(u["idle_nudge_s"], 15, 600, 60)
    if "hint_depth" in u:
        out["hint_depth"] = _clamp_int(u["hint_depth"], 1, 5, 5)
    if "max_session_llm_calls" in u:
        out["max_session_llm_calls"] = _clamp_int(u["max_session_llm_calls"], 10, 2000, 400)
    return out


def prefs_context_block(prefs: dict) -> str:
    """The explicit, logged personalization block agents see (may be '')."""
    lines = [DIFFICULTY_LINES.get(prefs.get("difficulty", ""), "")]
    lines.append(TONE_LINES.get(prefs.get("tone", ""), ""))
    known = [l for l in (prefs.get("languages") or []) if l]
    if known:
        lines.append("The learner reports having written code in: "
                     + ", ".join(LANGUAGE_LABELS.get(l, l) for l in known)
                     + ". Do not assume familiarity with any other language.")
    if not prefs.get("explanations_enabled", True):
        lines.append("Formative-feedback mode is reduced: keep explanations minimal; "
                     "prefer a question over exposition.")
    lines = [ln for ln in lines if ln]
    if not lines:
        return ""
    return "[LEARNER PREFERENCES]\n" + "\n".join(f"- {ln}" for ln in lines) + "\n[END PREFERENCES]"


class PrefsStore:
    def __init__(self, settings_dir: Path | None):
        self.dir = Path(settings_dir) if settings_dir else None

    def _path(self, learner_id: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", learner_id or "anonymous")
        return self.dir / f"{safe}.json"

    def get(self, learner_id: str) -> dict:
        base = json.loads(json.dumps(DEFAULTS))
        if self.dir is None:
            return base
        p = self._path(learner_id)
        if p.exists():
            try:
                return validate(json.loads(p.read_text(encoding="utf-8")), base)
            except (OSError, json.JSONDecodeError):
                pass
        return base

    def put(self, learner_id: str, updates: dict) -> dict:
        merged = validate(updates, self.get(learner_id))
        if self.dir is not None:
            with _LOCK:
                self.dir.mkdir(parents=True, exist_ok=True)
                self._path(learner_id).write_text(
                    json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
        return merged
