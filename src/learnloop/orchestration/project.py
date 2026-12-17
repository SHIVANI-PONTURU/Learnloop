"""The Planner's durable model of a group project (author ask, 2026-08-02)."""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

PHASES = ("eliciting", "converging", "agreed", "assigned", "revising")
_GATED = {"assigned"}

_MAX_LIST = 12
_MAX_TEXT = 400
_MAX_PARTICIPANTS = 24
_MAX_SUB_GOALS = 8

_now = lambda: datetime.now(timezone.utc).isoformat()  # noqa: E731


def _clean(text, limit: int = _MAX_TEXT) -> str:
    """One line of trusted-length plain text out of whatever the model sent."""
    if text is None:
        return ""
    s = str(text).replace("\r", " ").replace("\n", " ").strip()
    return re.sub(r"\s{2,}", " ", s)[:limit]


def _clean_list(items, limit: int = _MAX_LIST) -> list[str]:
    if isinstance(items, str):
        items = [items]
    if not isinstance(items, (list, tuple)):
        return []
    out = []
    for it in items:
        s = _clean(it)
        if s and s.lower() not in {o.lower() for o in out}:
            out.append(s)
    return out[:limit]


def _key(name: str) -> str:
    """Participants are matched case- and space-insensitively."""
    return re.sub(r"\s+", " ", str(name or "").strip()).lower()


def days_until(deadline: str, *, today: date | None = None) -> int | None:
    """Whole days from ``today`` to an ISO ``YYYY-MM-DD`` deadline."""
    if not deadline:
        return None
    try:
        d = date.fromisoformat(str(deadline)[:10])
    except (TypeError, ValueError):
        return None
    return (d - (today or date.today())).days


@dataclass
class Participant:
    """One human on the project."""
    name: str
    learner_id: str = ""
    email: str = ""
    stated_focus: str = ""
    inferred_focus: str = ""
    stated_skills: str = ""
    assignments: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"name": self.name, "learner_id": self.learner_id, "email": self.email,
                "stated_focus": self.stated_focus, "stated_skills": self.stated_skills,
                "inferred_focus": self.inferred_focus,
                "assignments": list(self.assignments)}

    @classmethod
    def from_dict(cls, d: dict) -> "Participant":
        return cls(name=_clean(d.get("name"), 80), learner_id=str(d.get("learner_id") or ""),
                   email=str(d.get("email") or "").strip().lower()[:320],
                   stated_focus=_clean(d.get("stated_focus")),
                   stated_skills=_clean(d.get("stated_skills")),
                   inferred_focus=_clean(d.get("inferred_focus")),
                   assignments=list(d.get("assignments") or []))

    def is_unknown(self) -> bool:
        """Nothing recorded about this person yet, in any of the three lanes."""
        return not (self.stated_skills or self.stated_focus or self.inferred_focus)


@dataclass
class SubGoal:
    """One named unit of work that can have an owner (build item B3, RQ4)."""
    id: str
    title: str
    owner: str = ""
    owner_id: str = ""
    status: str = "todo"
    assigned_by: str = ""
    proposed_owner: str = ""
    proposed_why: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "owner": self.owner,
                "owner_id": self.owner_id, "status": self.status,
                "assigned_by": self.assigned_by,
                "proposed_owner": self.proposed_owner, "proposed_why": self.proposed_why}

    @classmethod
    def from_dict(cls, d: dict) -> "SubGoal":
        status = str(d.get("status") or "todo").lower()
        return cls(id=_clean(d.get("id"), 8) or "S?",
                   title=_clean(d.get("title"), 200),
                   owner=_clean(d.get("owner"), 80),
                   owner_id=str(d.get("owner_id") or ""),
                   status=status if status in {"todo", "doing", "done"} else "todo",
                   assigned_by=str(d.get("assigned_by") or ""),
                   proposed_owner=_clean(d.get("proposed_owner"), 80),
                   proposed_why=_clean(d.get("proposed_why")))


def _highest_id(goals) -> int:
    """The largest numeric part of any S<n> id in ``goals`` (0 when there is none)."""
    best = 0
    for g in goals:
        m = re.fullmatch(r"[Ss](\d+)", str(getattr(g, "id", "") or ""))
        if m:
            best = max(best, int(m.group(1)))
    return best


@dataclass
class ProjectState:
    group_id: str
    title: str = ""
    brief: str = ""
    deadline: str = ""
    expected_people: int = 0
    phase: str = "eliciting"
    participants: dict = field(default_factory=dict)
    open_questions: list = field(default_factory=list)
    agreed_scope: list = field(default_factory=list)
    concerns: list = field(default_factory=list)
    milestones: list = field(default_factory=list)
    sub_goals: list = field(default_factory=list)
    sub_goal_seq: int = 0
    discussion_turns: int = 0
    assigned_at: str = ""
    revision: int = 0
    updated: str = field(default_factory=_now)

    def to_dict(self) -> dict:
        return {
            "version": 1, "group_id": self.group_id, "title": self.title,
            "brief": self.brief, "deadline": self.deadline,
            "expected_people": self.expected_people, "phase": self.phase,
            "participants": [p.to_dict() for p in self.participants.values()],
            "open_questions": list(self.open_questions),
            "agreed_scope": list(self.agreed_scope), "concerns": list(self.concerns),
            "milestones": list(self.milestones), "discussion_turns": self.discussion_turns,
            "sub_goals": [g.to_dict() for g in self.sub_goals],
            "sub_goal_seq": self.sub_goal_seq,
            "assigned_at": self.assigned_at, "revision": self.revision,
            "updated": self.updated,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ProjectState":
        st = cls(group_id=str(d.get("group_id") or ""))
        st.title = _clean(d.get("title"), 160)
        st.brief = str(d.get("brief") or "")[:4000]
        st.deadline = str(d.get("deadline") or "")[:10]
        st.expected_people = int(d.get("expected_people") or 0)
        st.phase = d.get("phase") if d.get("phase") in PHASES else "eliciting"
        for p in d.get("participants") or []:
            part = Participant.from_dict(p)
            if part.name:
                st.participants[_key(part.name)] = part
        st.open_questions = _clean_list(d.get("open_questions"))
        st.agreed_scope = _clean_list(d.get("agreed_scope"))
        st.concerns = _clean_list(d.get("concerns"))
        st.milestones = [m for m in (d.get("milestones") or []) if isinstance(m, dict)][:_MAX_LIST]
        st.sub_goals = [SubGoal.from_dict(g) for g in (d.get("sub_goals") or [])
                        if isinstance(g, dict)][:_MAX_SUB_GOALS]
        st.sub_goal_seq = max(int(d.get("sub_goal_seq") or 0), _highest_id(st.sub_goals))
        st.discussion_turns = int(d.get("discussion_turns") or 0)
        st.assigned_at = str(d.get("assigned_at") or "")
        st.revision = int(d.get("revision") or 0)
        st.updated = str(d.get("updated") or _now())
        return st

    def _find_participant(self, name: str, learner_id: str, email: str):
        """The existing row for this human, matched on the strongest key available."""
        if learner_id:
            hit = next((p for p in self.participants.values()
                        if p.learner_id == learner_id), None)
            if hit is not None:
                return hit
        mail = (email or "").strip().lower()
        if mail:
            hit = next((p for p in self.participants.values()
                        if p.email and p.email == mail), None)
            if hit is not None:
                return hit
        return self.participants.get(_key(name))

    def _rekey(self, participant, old_name: str) -> None:
        """Re-file a participant after their display name changed, and carry the references with them."""
        for k, p in list(self.participants.items()):
            if p is participant:
                del self.participants[k]
        self.participants[_key(participant.name)] = participant
        old, new = _key(old_name), participant.name
        if not old or old == _key(new):
            return
        for g in self.sub_goals:
            if _key(g.owner) == old:
                g.owner = new
            if _key(g.proposed_owner) == old:
                g.proposed_owner = new
        for m in self.milestones:
            if isinstance(m, dict) and _key(m.get("owner")) == old:
                m["owner"] = new

    def ensure_participant(self, name: str, *, learner_id: str = "",
                           stated_focus: str = "", stated_skills: str = "",
                           email: str = "") -> list[dict]:
        """Add or enrich one member."""
        k = _key(name)
        if not k:
            return []
        mail = (email or "").strip().lower()[:320]
        ups: list[dict] = []
        p = self._find_participant(name, learner_id, mail)
        if p is None:
            if len(self.participants) >= _MAX_PARTICIPANTS:
                return []
            p = Participant(name=_clean(name, 80), learner_id=learner_id, email=mail,
                            stated_focus=_clean(stated_focus),
                            stated_skills=_clean(stated_skills))
            self.participants[k] = p
            ups.append({"path": f"participants.{k}", "before": None,
                        "after": p.to_dict(), "reason": "member added"})
            return ups
        clean_name = _clean(name, 80)
        if learner_id and clean_name and _key(clean_name) != _key(p.name):
            ups.append({"path": f"participants.{_key(p.name)}.name", "before": p.name,
                        "after": clean_name,
                        "reason": "same member, joined under their account name"})
            old_name, p.name = p.name, clean_name
            self._rekey(p, old_name)
        k = _key(p.name)
        if learner_id and p.learner_id != learner_id:
            ups.append({"path": f"participants.{k}.learner_id", "before": p.learner_id,
                        "after": learner_id, "reason": "member signed in"})
            p.learner_id = learner_id
        if mail and p.email != mail:
            ups.append({"path": f"participants.{k}.email", "before": p.email,
                        "after": mail, "reason": "member address known"})
            p.email = mail
        focus = _clean(stated_focus)
        if focus and focus != p.stated_focus:
            ups.append({"path": f"participants.{k}.stated_focus", "before": p.stated_focus,
                        "after": focus, "reason": "member stated what they will work on"})
            p.stated_focus = focus
        skills = _clean(stated_skills)
        if skills and skills != p.stated_skills:
            ups.append({"path": f"participants.{k}.stated_skills", "before": p.stated_skills,
                        "after": skills, "reason": "member stated what they can do"})
            p.stated_skills = skills
        return ups

    def unknown_people(self) -> list[str]:
        """Names the Planner has nothing at all recorded for (see Participant.is_unknown)."""
        return [p.name for p in self.participants.values() if p.is_unknown()]

    def named(self) -> list[str]:
        return [p.name for p in self.participants.values()]

    def set_sub_goals(self, titles) -> list[dict]:
        """Install the task's named sub-goals. Code-owned, set at creation."""
        clean = _clean_list(titles, _MAX_SUB_GOALS)
        before = [g.to_dict() for g in self.sub_goals]
        after = [SubGoal(id=f"S{i + 1}", title=t) for i, t in enumerate(clean)]
        if [g.to_dict() for g in after] == before:
            return []
        self.sub_goals = after
        self.sub_goal_seq = max(self.sub_goal_seq, len(after))
        self.updated = _now()
        return [{"path": "sub_goals", "before": before,
                 "after": [g.to_dict() for g in after],
                 "reason": "the task's named sub-goals"}]

    def set_brief(self, details: str) -> list[dict]:
        """Rewrite the project brief after creation (author ask, 2026-08-03)."""
        text = str(details or "")[:4000]
        if text == self.brief:
            return []
        before, self.brief = self.brief, text
        self.updated = _now()
        return [{"path": "brief", "before": before, "after": text,
                 "reason": "the group edited the project details"}]

    def update_sub_goals(self, titles) -> list[dict]:
        """Rewrite the sub-goal list mid-project, KEEPING ids and ownership."""
        clean = _clean_list(titles, _MAX_SUB_GOALS)
        before = [g.to_dict() for g in self.sub_goals]
        by_title = {g.title.lower(): g for g in self.sub_goals}
        after: list[SubGoal] = []
        for title in clean:
            kept = by_title.pop(title.lower(), None)
            if kept is not None:
                after.append(kept)
                continue
            self.sub_goal_seq += 1
            after.append(SubGoal(id=f"S{self.sub_goal_seq}", title=title))
        if [g.to_dict() for g in after] == before:
            return []
        self.sub_goals = after
        self.updated = _now()
        return [{"path": "sub_goals", "before": before,
                 "after": [g.to_dict() for g in after],
                 "reason": "the group edited the sub-goals"}]

    def find_sub_goal(self, sub_goal_id: str) -> "SubGoal | None":
        want = _clean(sub_goal_id, 8).upper()
        return next((g for g in self.sub_goals if g.id.upper() == want), None)

    def assign_sub_goal(self, sub_goal_id: str, *, owner: str = "", owner_id: str = "",
                        status: str = "", by: str = "learner") -> dict | None:
        """Give one sub-goal an owner (or release it with an empty ``owner``)."""
        g = self.find_sub_goal(sub_goal_id)
        if g is None:
            return None
        before = g.to_dict()
        name = _clean(owner, 80)
        if name:
            p = self.participants.get(_key(name))
            if p is None:
                return None
            g.owner, g.owner_id, g.assigned_by = p.name, (owner_id or p.learner_id), by
        elif owner == "":
            g.owner, g.owner_id, g.assigned_by = "", "", ""
        status = str(status or "").lower()
        if status in {"todo", "doing", "done"}:
            g.status = status
        after = g.to_dict()
        if after == before:
            return None
        self.updated = _now()
        return {"path": f"sub_goals.{g.id}", "before": before, "after": after,
                "reason": f"sub-goal {'released' if not g.owner else 'assigned'} by the {by}"}

    def sub_goal_owners(self) -> dict:
        """{sub_goal_id: owner_name} for whatever currently has an owner."""
        return {g.id: g.owner for g in self.sub_goals if g.owner}

    def _gate_phase(self, proposed: str, *, min_turns: int) -> tuple[str, str]:
        """Hold the model at the highest phase it has actually earned."""
        if proposed not in PHASES:
            return self.phase, ""
        if proposed == "revising":
            return proposed, ""
        if proposed in _GATED:
            if self.discussion_turns < min_turns:
                return (self.phase if self.phase != "assigned" else "assigned",
                        f"held at {self.phase}: only {self.discussion_turns} of "
                        f"{min_turns} discussion turns so far")
            if not self.agreed_scope:
                return self.phase, "held: nothing has been agreed yet"
            if self.open_questions:
                return self.phase, (f"held: {len(self.open_questions)} question(s) "
                                    "still unanswered")
        if PHASES.index(proposed) < PHASES.index(self.phase) and self.phase != "revising":
            return self.phase, ""
        return proposed, ""

    def apply(self, raw: dict, *, min_turns: int = 3) -> list[dict]:
        """Merge one model-proposed update. Returns before/after records."""
        if not isinstance(raw, dict):
            return []
        ups: list[dict] = []

        for fld in ("open_questions", "agreed_scope", "concerns"):
            if fld not in raw:
                continue
            after = _clean_list(raw.get(fld))
            before = list(getattr(self, fld))
            if after != before:
                setattr(self, fld, after)
                ups.append({"path": fld, "before": before, "after": after,
                            "reason": "planner revised its reading of the project"})

        for entry in (raw.get("participants") or [])[:_MAX_PARTICIPANTS]:
            if not isinstance(entry, dict):
                continue
            k = _key(entry.get("name"))
            p = self.participants.get(k)
            if p is None:
                continue
            inferred = _clean(entry.get("inferred_focus") or entry.get("focus"))
            if inferred and inferred != p.inferred_focus:
                ups.append({"path": f"participants.{k}.inferred_focus",
                            "before": p.inferred_focus, "after": inferred,
                            "reason": "planner inferred this from the discussion"})
                p.inferred_focus = inferred
            skills = _clean(entry.get("skills") or entry.get("stated_skills"))
            if skills and skills != p.stated_skills:
                ups.append({"path": f"participants.{k}.stated_skills",
                            "before": p.stated_skills, "after": skills,
                            "reason": "member told the planner what they can do"})
                p.stated_skills = skills

        if "milestones" in raw:
            after = []
            for m in (raw.get("milestones") or [])[:_MAX_LIST]:
                if not isinstance(m, dict):
                    continue
                title = _clean(m.get("title"), 160)
                if title:
                    after.append({"title": title, "due": str(m.get("due") or "")[:10],
                                  "owner": _clean(m.get("owner"), 80)})
            if after != self.milestones:
                ups.append({"path": "milestones", "before": list(self.milestones),
                            "after": after, "reason": "planner revised the schedule"})
                self.milestones = after

        if "phase" in raw:
            proposed = str(raw.get("phase") or "").strip().lower()
            gated, why = self._gate_phase(proposed, min_turns=min_turns)
            if why:
                ups.append({"path": "phase_gate", "before": proposed, "after": gated,
                            "reason": why})
            if gated != self.phase:
                ups.append({"path": "phase", "before": self.phase, "after": gated,
                            "reason": "project moved on"})
                if self.phase == "assigned" and gated == "revising":
                    self.revision += 1
                self.phase = gated

        if "assignments" in raw and self.phase == "assigned":
            ups += self._apply_assignments(raw.get("assignments"))

        if "sub_goal_assignments" in raw:
            ups += self._propose_sub_goals(raw.get("sub_goal_assignments"))

        if ups:
            self.updated = _now()
        return ups

    def _apply_assignments(self, rows) -> list[dict]:
        by_person: dict[str, list] = {k: [] for k in self.participants}
        for row in (rows or [])[:_MAX_LIST * 2]:
            if not isinstance(row, dict):
                continue
            k = _key(row.get("owner") or row.get("name"))
            if k not in by_person:
                continue
            task = _clean(row.get("task") or row.get("title"), 200)
            if not task:
                continue
            by_person[k].append({
                "task": task,
                "why": _clean(row.get("why") or row.get("reason")),
                "due": str(row.get("due") or "")[:10],
                "status": (str(row.get("status") or "todo").lower()
                           if str(row.get("status") or "todo").lower()
                           in {"todo", "doing", "done"} else "todo"),
            })
        ups = []
        for k, tasks in by_person.items():
            p = self.participants[k]
            if tasks and tasks != p.assignments:
                ups.append({"path": f"participants.{k}.assignments",
                            "before": list(p.assignments), "after": tasks,
                            "reason": "planner assigned work"})
                p.assignments = tasks
        if ups and not self.assigned_at:
            self.assigned_at = _now()
        return ups

    def _propose_sub_goals(self, rows) -> list[dict]:
        """The Planner suggesting who should take which sub-goal (build item B3)."""
        ups = []
        for row in (rows or [])[:_MAX_SUB_GOALS]:
            if not isinstance(row, dict):
                continue
            g = self.find_sub_goal(row.get("id") or row.get("sub_goal") or "")
            if g is None:
                continue
            name = _clean(row.get("owner") or row.get("name"), 80)
            p = self.participants.get(_key(name)) if name else None
            if p is None:
                continue
            why = _clean(row.get("why") or row.get("reason"))
            if p.name == g.proposed_owner and why == g.proposed_why:
                continue
            before = g.to_dict()
            g.proposed_owner, g.proposed_why = p.name, why
            ups.append({"path": f"sub_goals.{g.id}.proposed_owner", "before": before,
                        "after": g.to_dict(),
                        "reason": "planner suggested an owner for this sub-goal"})
        return ups

    def has_assignments(self) -> bool:
        return any(p.assignments for p in self.participants.values())

    def context_block(self, *, min_turns: int = 3) -> str:
        """The standing project block injected into the Planner's context."""
        left = days_until(self.deadline)
        if left is None:
            when = "no deadline given (ask for one, a plan without a date is not a plan)"
        elif left < 0:
            when = f"{self.deadline}, OVERDUE by {abs(left)} day(s)"
        else:
            when = f"{self.deadline}, {left} day(s) from today"

        roster = []
        for p in self.participants.values():
            bits = [p.name]
            bits.append(f"can do: {p.stated_skills}" if p.stated_skills
                        else "SKILLS UNKNOWN, they have not told you what they can do")
            bits.append(f"said they would work on: {p.stated_focus}" if p.stated_focus
                        else "has not said what they want to work on")
            if p.inferred_focus:
                bits.append(f"you concluded: {p.inferred_focus}")
            if p.assignments:
                bits.append("currently assigned: "
                            + "; ".join(f"{a['task']}"
                                        + (f" (due {a['due']})" if a.get("due") else "")
                                        for a in p.assignments))
            roster.append("- " + " | ".join(bits))
        if self.expected_people and len(self.participants) < self.expected_people:
            roster.append(f"- NOTE: {self.expected_people} people were expected, "
                          f"{len(self.participants)} have joined so far. Plan for who is "
                          "actually here, and say plainly that the rest are missing.")

        lines = [
            "[PROJECT STATE, maintained by you across the whole project]",
            f"Title: {self.title or '(untitled)'}",
            f"Deadline: {when}",
            f"Phase: {self.phase} (turn {self.discussion_turns} of discussion)",
            "Team:", *(roster or ["- (nobody recorded yet)"]),
            "Agreed so far: " + ("; ".join(self.agreed_scope) or "nothing yet"),
            "Still open: " + ("; ".join(self.open_questions) or "nothing you have asked"),
            "Your standing concerns: " + ("; ".join(self.concerns) or "none recorded"),
            *self._sub_goal_lines(),
            "",
            self._phase_instruction(min_turns=min_turns),
            "[END PROJECT STATE]",
        ]
        return "\n".join(lines)

    def _sub_goal_lines(self) -> list[str]:
        """The task's named sub-goals and who has each, for the Planner's context."""
        if not self.sub_goals:
            return []
        out = ["Sub-goals (fixed by the task, these are the jobs that can have owners):"]
        for g in self.sub_goals:
            if g.owner:
                who = f"taken by {g.owner} ({g.status})"
            elif g.proposed_owner:
                who = f"UNCLAIMED, you suggested {g.proposed_owner}, nobody has taken it yet"
            else:
                who = "UNCLAIMED, nobody has it"
            out.append(f"- {g.id}: {g.title} | {who}")
        unowned = [g.id for g in self.sub_goals if not g.owner]
        if unowned:
            out.append(f"  You may suggest an owner for {', '.join(unowned)}. A suggestion is "
                       "not an assignment: say who you think should take each and WHY, in one "
                       "line each, and let them accept or swap. Match the job to the person, "
                       "and make sure everybody ends up owning something.")
            out.append("  " + self._EVIDENCE_RULE.replace("\n", "\n  "))
        return out

    _EVIDENCE_RULE = (
        "HOW TO HAND SOMEBODY A TASK. Never just state the allocation. Say who it "
        "is for, what the job is, and THEN why you picked them, out loud, naming "
        "the evidence you used, in this shape:\n"
        "  \"<Name>, I am thinking of giving you <task>, because <what they told "
        "you they can do or want>, and <what this part of the project needs>.\"\n"
        "- Cite REAL evidence only: something they actually said, something you "
        "watched them do this project, or what the learner model shows they are "
        "strong at. Quote it back in a few words so they can check it.\n"
        "- If you have no evidence for somebody, SAY SO in the same sentence "
        "(\"I do not know your background yet, so this is a guess, tell me if it "
        "is wrong\") rather than inventing a reason that sounds confident.\n"
        "- Every allocation is a proposal. Close by inviting them to swap or push "
        "back. Never write as though it is settled."
    )

    def _phase_instruction(self, *, min_turns: int) -> str:
        left = days_until(self.deadline)
        unnamed = [p.name for p in self.participants.values() if not p.stated_focus]
        unknown = self.unknown_people()
        no_skills = [p.name for p in self.participants.values() if not p.stated_skills]

        if self.phase in ("eliciting", "converging"):
            need = max(0, min_turns - self.discussion_turns)
            common = (
                "DO NOT assign tasks yet. You do not know enough, and a work "
                "breakdown produced now would be guesswork dressed up as a plan.\n"
                "Ask at most TWO specific questions this turn, the ones whose answers "
                "would change the plan most. Prefer scope, data, and who can do what "
                "over trivia.\n"
            )
            if unknown:
                common += (
                    "THIS IS A NEW TEAM AND YOU KNOW NOTHING ABOUT THESE PEOPLE YET: "
                    f"{', '.join(unknown)}. Before anything else, ask them, BY NAME, "
                    "what they have done before and what they are comfortable with for "
                    "THIS project: languages and tools they have used, any part of this "
                    "they have built something like before, and what they would rather "
                    "not do. Ask it warmly and once, as a real question, not a form. "
                    "Make clear you are asking so you can match the work to them rather "
                    "than guess, and that 'I have not done any of this' is a fine "
                    "answer. This question takes priority over your other two.\n")
            elif no_skills:
                common += (f"You still do not know what these people can DO: "
                           f"{', '.join(no_skills)}. Ask them by name.\n")
            if unnamed:
                common += (f"You still do not know what these people want to work on: "
                           f"{', '.join(unnamed)}. Ask them by name.\n")
            if self.phase == "eliciting":
                return ("WHAT TO DO THIS TURN (phase: eliciting).\n" + common +
                        "Reflect back what you have understood in one sentence first, so "
                        "they can correct you.")
            return ("WHAT TO DO THIS TURN (phase: converging).\n" + common +
                    f"You may propose assignments once the group has agreed a scope and "
                    f"answered your open questions ({need} more turn(s) of discussion at "
                    "minimum). When you believe you are there, SAY SO and ask them to "
                    "confirm, rather than assuming it.")

        if self.phase == "agreed":
            sched = ("There is no deadline, so ask for one before you schedule anything."
                     if left is None else
                     f"You have {left} day(s). Work backwards from the deadline.")
            gap = (f"\nYou still have NO evidence about: {', '.join(unknown)}. Ask them "
                   "what they can do in the same message, and mark their task as "
                   "provisional until they answer." if unknown else "")
            return ("WHAT TO DO THIS TURN (phase: agreed).\n"
                    "The group has settled the scope. Produce the work breakdown NOW:\n"
                    "- one clear task per person, matched to what they said they can do "
                    "and what they said they want, not split evenly for the sake of it;\n"
                    f"- give each a due date. {sched}\n"
                    "- name what has to happen first and what depends on it;\n"
                    "- if the deadline is not achievable with the people you have, say so "
                    "plainly and propose what to cut. Do not pretend it fits.\n"
                    + self._EVIDENCE_RULE + gap)

        if self.phase == "assigned":
            return ("WHAT TO DO THIS TURN (phase: assigned).\n"
                    "Work is allocated. Do NOT re-issue the whole plan unprompted. Track "
                    "progress, answer what is asked, and speak up when something drifts: "
                    "a task nobody has touched, a change that breaks the schedule, or "
                    "scope creeping past what was agreed. If the group changes direction, "
                    "set phase to 'revising' and re-plan around the SAME deadline.")

        return ("WHAT TO DO THIS TURN (phase: revising).\n"
                "The project changed after work was assigned. Establish exactly what "
                "changed, say which existing assignments survive and which do not, and "
                "re-assign only what actually needs re-assigning. Re-check the deadline: "
                "if the change does not fit, say so.")

    UPDATE_INSTRUCTION = (
        'PROJECT BOOKKEEPING. Alongside your usual fields, include '
        '"project_update": an object with any of: "phase" (one of eliciting, '
        'converging, agreed, assigned, revising), "open_questions" (array of '
        'strings: what YOU still need answered), "agreed_scope" (array: what the '
        'group has actually settled, only things they really said), "concerns" '
        '(array: where you think they are being unrealistic or drifting off their '
        'own goal), "participants" (array of {"name", "skills", "inferred_focus"} '
        'for people already in the room, where "skills" is what THEY told you they '
        'can do, in their words, recorded only when they actually said it), '
        '"milestones" (array of {"title","due","owner"}), '
        '"sub_goal_assignments" (array of {"id","owner","why"} using the sub-goal '
        'IDs exactly as they appear in your context, e.g. "S1", suggesting who '
        'should take each unclaimed one, where "why" names the evidence you used), '
        'and, ONLY when phase is assigned, "assignments" (array of '
        '{"owner","task","why","due"}, where "why" is the same evidence-naming '
        'reason you gave them in your message, not a restatement of the task). '
        'Send the FULL current value of any list you '
        'include, not just additions. Omit a field to leave it unchanged. This is '
        'bookkeeping, not your message: never mention it to the group.'
    )


class ProjectStore:
    """One JSON document per group under ``data/projects/``."""

    def __init__(self, projects_dir: Path | None):
        self.dir = Path(projects_dir) if projects_dir else None
        self._lock = threading.Lock()
        self._cache: dict[str, ProjectState] = {}

    def _path(self, group_id: str) -> Path | None:
        if self.dir is None:
            return None
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", group_id)
        return self.dir / f"{safe}.json"

    def load(self, group_id: str) -> ProjectState:
        with self._lock:
            st = self._cache.get(group_id)
            if st is not None:
                return st
            p = self._path(group_id)
            if p is not None and p.exists():
                try:
                    doc = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(doc, dict) and doc.get("version") == 1:
                        st = ProjectState.from_dict(doc)
                except (OSError, json.JSONDecodeError):
                    st = None
            if st is None:
                st = ProjectState(group_id=group_id)
            self._cache[group_id] = st
            return st

    def save(self, state: ProjectState) -> None:
        p = self._path(state.group_id)
        if p is None:
            return
        with self._lock:
            self._cache[state.group_id] = state
            state.updated = _now()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(state.to_dict(), indent=2, ensure_ascii=False),
                         encoding="utf-8")
