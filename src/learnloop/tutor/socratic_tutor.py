"""The single Socratic tutor (Phase 1), trace-instrumented (Phase 2).

One agent that guides via questions, grounds its claims in real execution output,
climbs a graduated hint ladder (never dumping a full solution), and states its
confidence. Framework-light by design — plain Python over the Bedrock provider.
The orchestration framework (LangGraph) arrives with the supervisor at Phase 4.

Grounding model (Phase 1): the harness runs the learner's current code each time
it changes and injects the *real* output into the prompt as verified ground truth;
the system prompt forbids inventing behaviour beyond it.

Tracing (Phase 2): an optional ``tracer`` records every step (task load, code
update, tool call + result, hint escalation, learner/tutor messages) with causal
links. When ``tracer`` is None it is a complete no-op, so the tutor behaves exactly
as in Phase 1.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..config import Settings, get_settings
from ..domain.tasks import Task
from ..execution import ExecutionResult, Sandbox, get_sandbox
from ..llm import LLMProvider, get_llm
from ..trace import event_types as et
from . import prompts

if TYPE_CHECKING:
    from ..trace import Tracer


@dataclass
class SocraticTutor:
    settings: Settings = field(default_factory=get_settings)
    llm: LLMProvider | None = None
    sandbox: Sandbox | None = None
    tracer: "Tracer | None" = None

    # Session state
    task: Task | None = None
    code: str = ""
    last_result: ExecutionResult | None = None
    hint_level: int = 0
    history: list[dict] = field(default_factory=list)  # pure dialogue: {"role","content"}

    def __post_init__(self) -> None:
        if self.llm is None:
            self.llm = get_llm(self.settings)
        if self.sandbox is None:
            self.sandbox = get_sandbox(self.settings)
        self._last_learner_event_id: str | None = None

    # --- tracing helper ----------------------------------------------------
    def _emit(
        self,
        *,
        actor: str,
        type: str,
        payload: dict[str, Any] | None = None,
        caused_by: str | None = None,
    ) -> str | None:
        if self.tracer is None:
            return None
        return self.tracer.emit(actor=actor, type=type, payload=payload, caused_by=caused_by)

    # --- state mutations ---------------------------------------------------
    def set_task(self, task: Task) -> None:
        """Load a task and its (buggy) starter code; reset the session."""
        self.task = task
        self.code = task.starter_code
        self.last_result = None
        self.hint_level = 0
        self.history = []
        self._last_learner_event_id = None
        self._emit(
            actor=et.SYSTEM,
            type=et.TASK_LOADED,
            payload={
                "task_id": task.id,
                "title": task.title,
                "statement": task.statement,
                "starter_code": task.starter_code,
            },
        )

    def set_code(self, code: str) -> None:
        self.code = code
        self._emit(actor=et.LEARNER, type=et.CODE_UPDATED, payload={"code": code})

    def run_code(self) -> ExecutionResult:
        """Run the current code (plus the task's tests, if any) and store the result."""
        script = self.code
        if self.task and self.task.tests:
            script = self.code + "\n\n# --- task tests ---\n" + self.task.tests
        call_id = self._emit(
            actor=et.RUNNER,
            type=et.TOOL_CALL,
            payload={"tool": "run_python", "sandbox": self.sandbox.name, "script": script},
        )
        self.last_result = self.sandbox.run(script)
        self._emit(
            actor=et.RUNNER,
            type=et.TOOL_RESULT,
            caused_by=call_id,
            payload={
                "stdout": self.last_result.stdout,
                "stderr": self.last_result.stderr,
                "returncode": self.last_result.returncode,
                "timed_out": self.last_result.timed_out,
                "duration_s": self.last_result.duration_s,
            },
        )
        return self.last_result

    def request_hint(self) -> int:
        """Climb one rung of the hint ladder (the 'earned scaffold' control)."""
        before = self.hint_level
        self.hint_level = min(self.hint_level + 1, prompts.MAX_HINT_LEVEL)
        self._emit(
            actor=et.LEARNER,
            type=et.HINT_ESCALATED,
            payload={
                "from_level": before,
                "to_level": self.hint_level,
                "name": prompts.HINT_LADDER[self.hint_level][1],
            },
        )
        return self.hint_level

    # --- conversation ------------------------------------------------------
    def ask(self, learner_message: str) -> str:
        """Send a learner message and return the tutor's grounded Socratic reply."""
        self.history.append({"role": "user", "content": learner_message})
        learner_eid = self._emit(
            actor=et.LEARNER, type=et.LEARNER_MESSAGE, payload={"text": learner_message}
        )
        resp = self.llm.complete(
            system=prompts.SOCRATIC_SYSTEM_PROMPT,
            messages=self._build_messages(),
            max_tokens=self.settings.max_tokens,
        )
        self.history.append({"role": "assistant", "content": resp.text})
        self._emit(
            actor=et.TUTOR,
            type=et.TUTOR_MESSAGE,
            caused_by=learner_eid,
            payload={
                "text": resp.text,
                "model": resp.model,
                "usage": resp.usage,
                "stop_reason": resp.stop_reason,
            },
        )
        return resp.text

    # --- internals ---------------------------------------------------------
    def _context_block(self) -> str:
        run_summary = (
            self.last_result.summary()
            if self.last_result is not None
            else "(the code has not been run yet)"
        )
        return prompts.build_context_block(
            task_title=self.task.title if self.task else "(free-form session)",
            task_statement=self.task.statement if self.task else "(no fixed task)",
            code=self.code or "(none yet)",
            run_summary=run_summary,
            allowed_hint_level=self.hint_level,
        )

    def _build_messages(self) -> list[dict]:
        """Dialogue history with the current grounding context fused into the latest turn."""
        last_user_idx = max(
            i for i, t in enumerate(self.history) if t["role"] == "user"
        )
        messages: list[dict] = []
        for i, turn in enumerate(self.history):
            content = turn["content"]
            if i == last_user_idx:
                content = self._context_block() + "\n\n[LEARNER]\n" + content
            messages.append({"role": turn["role"], "content": content})
        return messages
