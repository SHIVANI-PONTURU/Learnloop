"""Group chat sessions, the collaborative mode (primary dissertation feature)."""
from __future__ import annotations

import logging
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime

from ..coevolution import detect_correction, shared_coevolution
from ..config import Settings, get_settings
from ..domain.tasks import Task
from ..orchestration.eligibility import eligibility
from ..orchestration.orchestrator import Orchestrator
from ..orchestration.project import ProjectState, ProjectStore, days_until
from ..trace import JsonlTraceStore, Tracer, event_types as et, new_session_id
from .live import engine_state

logger = logging.getLogger(__name__)

_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_TRIVIAL_TAGS = {"fallback", "direct_ask", "turn0"}
_RECENT_CHAT_LINES = 6


def _new_join_code(n: int = 6) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(n))


_STORES: dict[str, ProjectStore] = {}
_STORES_LOCK = threading.Lock()


def project_store(settings: Settings | None = None) -> ProjectStore:
    s = settings or get_settings()
    key = str(s.projects_dir)
    with _STORES_LOCK:
        store = _STORES.get(key)
        if store is None:
            store = ProjectStore(s.projects_dir)
            _STORES[key] = store
        return store


def _brief_with_deadline(details: str, deadline: str) -> str:
    """The task statement every agent sees, with the deadline stated in it."""
    body = (details or "").strip() or "(no project details given)"
    if not deadline:
        return body
    left = days_until(deadline)
    when = (f"{deadline} ({left} day(s) away)" if left is not None and left >= 0
            else f"{deadline} (this date has PASSED)" if left is not None
            else deadline)
    return f"{body}\n\nProject deadline: {when}."


def _new_project(gid: str, *, title: str, details: str, deadline: str,
                 expected_people: int, participants: list,
                 sub_goals: list | None = None,
                 settings: Settings | None = None) -> ProjectState:
    st = project_store(settings).load(gid)
    st.group_id = gid
    st.title = title
    st.brief = details or ""
    st.deadline = deadline
    st.expected_people = int(expected_people or 0)
    st.set_sub_goals(sub_goals or [])
    for p in participants[:24]:
        if not isinstance(p, dict):
            continue
        name = str(p.get("name") or "").strip()
        if name:
            st.ensure_participant(name, stated_focus=str(p.get("focus") or ""),
                                  email=str(p.get("email") or ""))
    return st


@dataclass
class GroupSession:
    id: str
    join_code: str
    title: str
    details: str
    settings: Settings
    store: JsonlTraceStore
    tracer: Tracer
    orch: Orchestrator
    created: str
    deadline: str = ""
    expected_people: int = 0
    project: ProjectState | None = None
    members: dict = field(default_factory=dict)
    chat_log: list = field(default_factory=list)
    pending_offer: dict | None = None
    agent_mode: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)

    def add_member(self, learner_id: str, name: str, *, stated_focus: str = "",
                   email: str = "") -> bool:
        """Add (or refresh) a member; returns True if they are new."""
        new = learner_id not in self.members
        self.members[learner_id] = {"name": name}
        if new:
            self.tracer.emit(actor=et.SYSTEM, type=et.MEMBER_JOINED,
                             payload={"learner_id": learner_id, "name": name})
        if self.project is not None:
            ups = self.project.ensure_participant(name, learner_id=learner_id,
                                                  stated_focus=stated_focus,
                                                  email=email)
            if ups:
                self.tracer.emit(actor=et.PLANNER, type=et.PROJECT_STATE_UPDATED,
                                 payload={"updates": ups, "phase": self.project.phase,
                                          "source": "roster"})
                self.save_project()
        return new

    def save_project(self) -> None:
        if self.project is not None:
            project_store(self.settings).save(self.project)

    def is_member(self, learner_id: str) -> bool:
        return learner_id in self.members

    def _act_as(self, learner_id: str) -> None:
        """Point the engine's mutual models at the ACTING member (never merged)."""
        self.orch.coevo = shared_coevolution(
            learner_id, self.settings.models_dir, enabled=self.settings.mutual_modelling)
        self.orch.team_block = self.team_context_block()

    def team_context_block(self) -> str:
        """What the studio already knows about EACH member, for the Planner only."""
        if not self.settings.mutual_modelling or not self.members:
            return ""
        lines = []
        for lid, m in self.members.items():
            name = m.get("name", "learner")
            try:
                coevo = shared_coevolution(lid, self.settings.models_dir, enabled=True)
                skills = (coevo.models.get("ai_model_of_learner", {}) or {}).get("skills", {}) or {}
            except Exception:  # noqa: BLE001
                skills = {}
            seen = {k: v for k, v in skills.items()
                    if int((v or {}).get("observations", 0) or 0) > 0}
            if not seen:
                lines.append(f"- {name}: NOTHING OBSERVED YET. You have no evidence about "
                             "this person's ability. Ask, do not assume.")
                continue
            strong = [k for k, v in seen.items() if float(v.get("level", 0)) >= 0.55]
            weak = [k for k, v in seen.items() if float(v.get("level", 0)) <= 0.35]
            runs = sum(int(v.get("observations", 0) or 0) for v in seen.values())
            bits = [f"observed over {runs} run(s)"]
            bits.append("looks comfortable with " + ", ".join(sorted(strong)) if strong
                        else "nothing they look clearly comfortable with yet")
            if weak:
                bits.append("still building confidence in " + ", ".join(sorted(weak)))
            lines.append(f"- {name}: " + " | ".join(bits))
        return ("[WHAT THE STUDIO HAS OBSERVED ABOUT EACH MEMBER]\n"
                "Estimates from real executed runs, not claims. You may cite these when "
                "you justify who gets what, in plain words (\"you have been solid on "
                "loops\"), never as numbers.\n" + "\n".join(lines)
                + "\n[END OBSERVED]")

    def _compute_offer(self, text: str, *, learner_id: str, name: str) -> None:
        """Eligibility-only check (no LLM). A genuine trigger raises the hand."""
        state = self.orch._build_turn_state(text)
        elig = eligibility(state)
        agents = [a for a, (ok, tags) in elig.items()
                  if ok and not (_TRIVIAL_TAGS & set(tags))]
        if not agents:
            return
        self.pending_offer = {"agents": agents, "text": text,
                              "learner_id": learner_id, "learner": name}
        self.tracer.emit(actor=et.SYSTEM, type=et.AGENT_OFFER,
                         payload={"agents": agents, "about": text[:200], "learner": name})

    def chat(self, learner_id: str, name: str, text: str) -> None:
        """An ordinary member message: logged, shown to future turns, NO agents."""
        with self.lock:
            eid = self.tracer.emit(actor=et.LEARNER, type=et.LEARNER_MESSAGE,
                                   payload={"text": text, "learner": name,
                                            "learner_id": learner_id})
            self.chat_log.append({"name": name, "text": text})
            self.orch.state.history.append({"role": "user", "content": f"{name}: {text}"})
            self._detect_chat_correction(learner_id, name, text, eid)
            self._compute_offer(text, learner_id=learner_id, name=name)

    def _detect_chat_correction(self, learner_id: str, name: str,
                                text: str, eid: str | None) -> None:
        """Keyword-detected correction inside chat mode. Pure Python, no LLM."""
        if not detect_correction(text) or self.orch._last_speaker is None:
            return
        self._act_as(learner_id)
        self.orch.record_correction(
            text, learner=name, learner_id=learner_id, route="keyword",
            caused_by=eid, refs=[i for i in (self.orch._last_speaker[1],) if i])

    def correct(self, learner_id: str, name: str, text: str, *, agent: str = ""):
        """BUILD ITEM B1 (RQ2): the group's Challenge affordance."""
        with self.lock:
            self.pending_offer = None
            self._act_as(learner_id)
            self.chat_log.append({"name": name, "text": text})
            return self.orch.step(text, correction=True, learner=name,
                                  learner_id=learner_id, correction_agent=agent)

    def invoke(self, learner_id: str, name: str, text: str):
        """/learnloop, the member explicitly calls the studio: a real turn runs."""
        with self.lock:
            self.pending_offer = None
            self._act_as(learner_id)
            self.chat_log.append({"name": name, "text": text})
            return self.orch.step(text, learner=name)

    def contribute(self, learner_id: str, name: str):
        """A member accepted the raised hand: NOW the LLM is spent on a turn."""
        with self.lock:
            offer, self.pending_offer = self.pending_offer, None
            if offer is None:
                raise ValueError("no contribution is pending")
            self._act_as(learner_id)
            recent = "\n".join(f"{m['name']}: {m['text']}"
                               for m in self.chat_log[-_RECENT_CHAT_LINES:])
            text = ("The group accepted an agent's offer to weigh in. "
                    "Recent discussion:\n" + recent)
            return self.orch.step(text, learner=name, hidden=True)

    def hint(self, learner_id: str, name: str):
        """/hint: climb the ladder and run a Solver-reserved turn, as the personal chat does."""
        with self.lock:
            self.pending_offer = None
            self._act_as(learner_id)
            self.orch.request_hint(learner=name)
            self.chat_log.append({"name": name, "text": "(asked for a hint)"})
            return self.orch.step("Can you give me a hint?", learner=name)

    def take_sub_goal(self, learner_id: str, name: str, sub_goal_id: str, *,
                      owner: str | None = None, status: str = "") -> dict:
        """A member takes, releases, or updates one of the task's sub-goals."""
        with self.lock:
            if self.project is None:
                raise ValueError("this project has no sub-goals")
            g = self.project.find_sub_goal(sub_goal_id)
            if g is None:
                raise ValueError(f"unknown sub-goal: {sub_goal_id}")
            suggested = g.proposed_owner
            who = name if owner is None else owner
            rec = self.project.assign_sub_goal(
                sub_goal_id, owner=who,
                owner_id=(learner_id if who == name else ""),
                status=status, by="learner")
            if rec is None:
                return {"changed": False, "sub_goal": g.to_dict()}
            self.save_project()
            after = rec["after"]
            self.tracer.emit(
                actor=et.LEARNER, type=et.SUB_GOAL_ASSIGNED,
                payload={"sub_goal": after.get("id"), "title": after.get("title"),
                         "owner": after.get("owner"), "owner_id": after.get("owner_id"),
                         "status": after.get("status"),
                         "by": name, "by_id": learner_id,
                         "accepted_planner_suggestion":
                             bool(suggested) and suggested == after.get("owner"),
                         "planner_suggested": suggested})
            return {"changed": True, "sub_goal": after}

    def edit_project(self, learner_id: str, name: str, *,
                     details: str | None = None,
                     sub_goals: list | None = None) -> dict:
        """Rewrite the brief and/or the sub-goal list from the Plan panel."""
        with self.lock:
            if self.project is None:
                raise ValueError("this project has no plan document")
            ups: list[dict] = []
            changed: list[str] = []

            if details is not None:
                text = str(details).strip()
                recs = self.project.set_brief(text)
                if recs:
                    ups += recs
                    changed.append("details")
                    self.details = text
                    self.orch.update_task_brief(
                        _brief_with_deadline(text, self.deadline), learner=name)

            if sub_goals is not None:
                recs = self.project.update_sub_goals(sub_goals)
                if recs:
                    ups += recs
                    changed.append("sub-goals")
                    self.tracer.emit(
                        actor=et.LEARNER, type=et.SUB_GOAL_PROPOSED,
                        payload={"source": "learner", "learner": name,
                                 "learner_id": learner_id,
                                 "sub_goals": [g.to_dict() for g in self.project.sub_goals]})

            if not ups:
                return {"changed": False, "fields": []}
            self.save_project()
            self.tracer.emit(actor=et.LEARNER, type=et.PROJECT_STATE_UPDATED,
                             payload={"updates": ups, "phase": self.project.phase,
                                      "source": "learner_edit", "learner": name,
                                      "learner_id": learner_id, "fields": changed})
            return {"changed": True, "fields": changed}

    def set_mode(self, agent_mode: bool, *, name: str) -> None:
        """Toggle chat mode <-> agent mode; the switch itself is a trace event."""
        with self.lock:
            if self.agent_mode == bool(agent_mode):
                return
            self.agent_mode = bool(agent_mode)
            if self.agent_mode:
                self.pending_offer = None
            self.tracer.emit(actor=et.LEARNER, type=et.GROUP_MODE_CHANGED,
                             payload={"agent_mode": self.agent_mode, "learner": name})

    def set_code(self, learner_id: str, code: str, *, name: str = "") -> None:
        with self.lock:
            self._act_as(learner_id)
            self.orch.set_code(code, learner=name or None)

    def set_language(self, learner_id: str, language: str, *, name: str = "") -> None:
        """Switch the shared runtime (python | java | c | r), same as personal chat."""
        with self.lock:
            self._act_as(learner_id)
            self.orch.set_language(language, learner=name or None)

    def run_code(self, learner_id: str, name: str):
        """Run the shared code. In chat mode agents do not auto-react, a failing run raises the hand."""
        with self.lock:
            self._act_as(learner_id)
            result = self.orch.run_code(learner=name)
            if self.agent_mode:
                state = self.orch._build_turn_state("(the group ran the shared code)")
                elig = eligibility(state)
                if any(ok and not (_TRIVIAL_TAGS & set(tags))
                       for ok, tags in elig.values()):
                    self.orch.step("(the group ran the shared code)",
                                   learner=name, hidden=True)
            else:
                self._compute_offer("(the group ran the shared code)",
                                    learner_id=learner_id, name=name)
            return result

    def events_after(self, n: int) -> tuple[list[dict], int]:
        """Slice for stateless client cursors (several browsers poll one log)."""
        events = self.store.load(self.id)
        return [e.to_dict() for e in events[n:]], len(events)

    def snapshot(self) -> dict:
        return {
            "group_id": self.id,
            "join_code": self.join_code,
            "title": self.title,
            "details": self.details,
            "members": [{"learner_id": lid, "name": m["name"]}
                        for lid, m in self.members.items()],
            "agent_mode": self.agent_mode,
            "pending_offer": ({"agents": self.pending_offer["agents"]}
                              if self.pending_offer else None),
            "deadline": self.deadline,
            "days_left": days_until(self.deadline),
            "expected_people": self.expected_people,
            "sub_goals": ([g.to_dict() for g in self.project.sub_goals]
                          if self.project is not None else []),
            "project": self.project_public(),
            **engine_state(self.orch),
        }

    def project_public(self) -> dict | None:
        """The project card the group drawer renders (phase, roster, assignments)."""
        p = self.project
        if p is None:
            return None
        return {
            "phase": p.phase,
            "discussion_turns": p.discussion_turns,
            "revision": p.revision,
            "brief": p.brief,
            "open_questions": list(p.open_questions),
            "agreed_scope": list(p.agreed_scope),
            "concerns": list(p.concerns),
            "milestones": list(p.milestones),
            "sub_goals": [g.to_dict() for g in p.sub_goals],
            "assigned": bool(p.has_assignments()),
            "participants": [
                {"name": x.name, "learner_id": x.learner_id,
                 "stated_focus": x.stated_focus, "stated_skills": x.stated_skills,
                 "inferred_focus": x.inferred_focus,
                 "assignments": list(x.assignments)}
                for x in p.participants.values()
            ],
        }


class GroupManager:
    def __init__(self, settings: Settings | None = None) -> None:
        self._groups: dict[str, GroupSession] = {}
        self._by_code: dict[str, str] = {}
        self._settings = settings

    def create(self, *, title: str, details: str,
               owner_id: str, owner_name: str, owner_email: str = "",
               language: str | None = None,
               deadline: str = "", expected_people: int = 0,
               participants: list | None = None, sub_goals: list | None = None,
               settings: Settings | None = None,
               llm=None, bid_llm=None, sandbox=None) -> GroupSession:
        """``settings``/``llm``/``bid_llm``/``sandbox`` are injectable for offline tests."""
        settings = settings or get_settings()
        updates: dict = {"planner_approval_gate": False}
        if language:
            updates["language"] = language
        settings = settings.model_copy(update=updates)
        settings.ensure_dirs()
        gid = "grp_" + new_session_id()[5:]
        if gid in self._groups:
            gid = f"{gid}_{len(self._groups)}"
        code = _new_join_code()
        while code in self._by_code:
            code = _new_join_code()

        store = JsonlTraceStore(settings.traces_dir)
        tracer = Tracer(gid, store)
        deadline = (deadline or "").strip()[:10]
        tracer.emit(actor=et.SYSTEM, type=et.SESSION_STARTED, payload={
            "engine": "studio", "mode": "group", "bid_mode": settings.bid_mode,
            "model": settings.model, "bid_model": settings.bid_model,
            "title": title, "join_code": code,
            "deadline": deadline, "expected_people": int(expected_people or 0),
            "mutual_modelling": settings.mutual_modelling})
        coevo = shared_coevolution(owner_id, settings.models_dir,
                                   enabled=settings.mutual_modelling)
        orch = Orchestrator(settings, tracer=tracer, session_id=gid, coevo=coevo,
                            llm=llm, bid_llm=bid_llm, sandbox=sandbox)
        orch.set_task(Task(id="group_project", title=title or "Group project",
                           statement=_brief_with_deadline(details, deadline),
                           starter_code="", tests=""))

        grp = GroupSession(id=gid, join_code=code, title=title, details=details,
                           settings=settings, store=store, tracer=tracer, orch=orch,
                           created=datetime.now().isoformat(),
                           deadline=deadline, expected_people=int(expected_people or 0))
        store_p = project_store(settings)
        grp.project = _new_project(gid, title=title, details=details, deadline=deadline,
                                   expected_people=expected_people,
                                   participants=participants or [],
                                   sub_goals=sub_goals or [], settings=settings)
        orch.project = grp.project
        orch.on_project_change = store_p.save
        store_p.save(grp.project)
        if grp.project.sub_goals:
            tracer.emit(actor=et.SYSTEM, type=et.SUB_GOAL_PROPOSED,
                        payload={"source": "task",
                                 "sub_goals": [g.to_dict() for g in grp.project.sub_goals]})
        grp.add_member(owner_id, owner_name, email=owner_email)
        self._groups[gid] = grp
        self._by_code[code] = gid
        logger.info("created group %s (%r, code %s)", gid, title, code)
        return grp

    def get(self, gid: str) -> GroupSession | None:
        return self._groups.get(gid)

    def adopt(self, grp: GroupSession | None) -> GroupSession | None:
        """Take ownership of a group rebuilt from its trace (see web/rehydrate)."""
        if grp is not None:
            self._groups[grp.id] = grp
            if grp.join_code:
                self._by_code[grp.join_code.upper()] = grp.id
        return grp

    def join(self, code: str, learner_id: str, name: str,
             email: str = "") -> GroupSession | None:
        code = (code or "").strip().upper()
        gid = self._by_code.get(code)
        if gid is None:
            from .rehydrate import group_from_trace, index_join_codes
            gid = index_join_codes(self._settings).get(code)
            if gid is None:
                return None
            if self.adopt(group_from_trace(gid, settings=self._settings)) is None:
                return None
        grp = self._groups[gid]
        grp.add_member(learner_id, name, email=email)
        return grp

    def groups_for(self, learner_id: str) -> list[GroupSession]:
        return [g for g in self._groups.values() if g.is_member(learner_id)]
