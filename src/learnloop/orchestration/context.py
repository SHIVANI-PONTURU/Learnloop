"""Per-agent context curation: an explicit, auditable choice (proposal §4.3)."""
from __future__ import annotations

from dataclasses import dataclass

from ..agents.personas import style_for
from ..tutor.prompts import build_context_block
from .state import TurnState

_RECENT_OWN_MSGS = 3


@dataclass
class CuratedContext:
    agent: str
    text: str
    context_keys: tuple
    grounded_in: tuple


def _run_summary(state: TurnState) -> str:
    if state.test_report:
        return state.test_report
    lr = state.last_result
    return lr.summary() if lr is not None else "(the code has not been run yet)"


def _conversation_block(agent: str, state: TurnState) -> str:
    """The dialogue so far, the agent's own recent replies, and this turn's voice."""
    parts = []

    if state.transcript:
        lines = []
        for m in state.transcript:
            who = m.get("who") or ("agent" if m.get("role") == "agent" else "learner")
            label = who if m.get("role") == "learner" else f"{who} (you)" if who == agent else who
            lines.append(f"{label}: {m.get('content', '')}")
        parts.append("[DIALOGUE SO FAR, oldest first]\n" + "\n".join(lines))
        parts.append(
            "Respond to what was ACTUALLY said above.\n"
            "- If a learner answered a question an agent asked, engage with THAT answer "
            "first: say plainly whether it is right, wrong, or half right, and why. A "
            "correct answer deserves confirmation and one step onward; a wrong or partial "
            "one deserves to be named as such and probed.\n"
            "- Never re-ask a question that has already been answered, and never state or "
            "imply that nobody has responded when the dialogue above shows they have.\n"
            "- Do not open a brand-new line of questioning while an answer on the table is "
            "still unaddressed."
        )
    else:
        msg = (state.learner_message or "").strip()
        if msg:
            parts.append(f'The learner just said: "{msg}"')

    own = [m for m in state.recent_agent_messages if m.get("agent") == agent][-_RECENT_OWN_MSGS:]
    if own:
        lines = "\n".join(f"- {m.get('content', '')}" for m in own)
        parts.append(
            "Your recent messages this session (do NOT repeat their wording, structure, or "
            "opening; if the point still stands, make it from a different angle):\n" + lines
        )
    style = style_for(agent, state.turn_index)
    if style:
        parts.append(f"Voice for THIS turn: {style}")
    return "\n\n".join(parts)


def curate(
    agent: str,
    state: TurnState,
    *,
    task_title: str,
    task_statement: str,
    evidence_ids: tuple = (),
    learner_model: str = "",
    project_block: str = "",
    project_instruction: str = "",
    search_block: str = "",
    team_block: str = "",
) -> CuratedContext:
    if agent == "motivator":
        s = state.signals
        text = (
            "BEHAVIOURAL SIGNALS ONLY (you cannot see the code, output, or message text):\n"
            f"- consecutive failing runs: {s.consecutive_failing_runs}\n"
            f"- same-error streak: {s.same_error_signature_streak}\n"
            f"- edits this session: {s.edit_churn}\n"
            f"- runs this session: {s.runs_this_session}\n"
            f"- turns since progress: {s.turns_since_progress}\n"
        )
        keys = ["signals"]
        if state.summoned == "motivator":
            text += ("- the learner EXPLICITLY asked to hear from you this turn: "
                     "respond warmly; do not cite the signals as a reason to stay silent\n")
            keys.append("summoned")
        if state.disengaged_intent:
            text += ("- the learner has just said they do NOT want to carry on (they are "
                     "withdrawing, or running themselves down): this is your turn. Take it "
                     "seriously rather than brightly, acknowledge that they get to feel that "
                     "way, and ask ONE small, easy question that gives them a way back in or "
                     "a way to say what is really going on. Never lecture, never guilt them, "
                     "and do not cite the signals as a reason to stay silent\n")
            keys.append("disengaged")
        if state.rescue:
            text += ("- NO OTHER AGENT responded this turn and the learner is waiting: "
                     "briefly check in, acknowledge them, encourage the next small step, "
                     "and remind them they can ask for a hint or an explanation. Do not "
                     "cite the signals as a reason to stay silent\n")
            keys.append("rescue")
        return CuratedContext("motivator", text, tuple(keys), ())

    if agent == "planner":
        lr = state.last_result
        status = "no run yet" if lr is None else ("passing" if lr.ok else "failing")
        contrib = ", ".join(f"{k}:{v}" for k, v in sorted(state.speak_counts.items())) or "nobody yet"
        brief = (task_statement or "").strip() or "(no brief given)"
        text = (
            f"Language: {state.language}\n"
            "[PROJECT BRIEF, standing for the whole session, this is the goal every "
            "turn serves]\n"
            f"Title: {task_title}\n{brief}\n"
            "Plan only toward THIS brief. If it is already met, say the project is "
            "done rather than inventing further requirements or asking what is next; "
            "propose a new direction only if the learner asks for one.\n"
            "[END BRIEF]\n\n"
            f"Code present: {bool(state.code.strip())} (changed this turn: {state.code_changed}); "
            f"last run: {status}. Hint level: {state.hint_level}.\n"
            f"Who has spoken so far: {contrib}.\n"
        )
        keys = ["task", "light_progress"]
        if project_block:
            text += "\n" + project_block + "\n"
            keys.append("project_state")
        convo = _conversation_block(agent, state)
        if convo:
            text += "\n[CONVERSATION]\n" + convo + "\n[END CONVERSATION]\n"
            keys.append("conversation")
        if search_block:
            text += "\n" + search_block + "\n"
            keys.append("web_search")
        if learner_model:
            text += "\n" + learner_model
            keys.append("learner_model")
        if team_block:
            text += "\n" + team_block + "\n"
            keys.append("team_model")
        if project_instruction:
            text += "\n" + project_instruction + "\n"
            keys.append("project_instruction")
        return CuratedContext("planner", text, tuple(keys), tuple(evidence_ids))

    text = build_context_block(
        task_title=task_title,
        task_statement=task_statement,
        code=state.code or "(none yet)",
        run_summary=_run_summary(state),
        allowed_hint_level=state.hint_level,
        language=state.language,
    )
    convo = _conversation_block(agent, state)
    keys = ["task", "code", "run_output", "hint_level"]
    if agent == "solver" and state.solver_direct_unlocked:
        text += (
            "\n\n[DIRECT ANSWER MODE]\n"
            "The learner has exhausted the hint ladder (or the same error has survived "
            "many runs) and is still stuck. For THIS turn only, your hint limits are "
            "lifted: give the actual fix or working solution to their task, and explain "
            "it line by line so they learn from it. Be kind about it, they earned the "
            "answer by trying.\n[END DIRECT ANSWER MODE]"
        )
        keys.append("direct_answer")
    if convo:
        text = text + "\n\n[CONVERSATION]\n" + convo + "\n[END CONVERSATION]"
        keys.append("conversation")
    if learner_model:
        text = text + "\n\n" + learner_model
        keys.append("learner_model")
    return CuratedContext(agent, text, tuple(keys), tuple(evidence_ids))
