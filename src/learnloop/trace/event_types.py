"""Actor and event-type vocabulary for the trace.

One structure, many event types. Phase 2 emits the single-tutor-era events below;
later phases add the reserved ones to the SAME schema, so the trace stays the
single source of truth for every metric.
"""
from __future__ import annotations

# --- Actors ---
LEARNER = "learner"
TUTOR = "tutor"
RUNNER = "runner"
SYSTEM = "system"
# Phase 4 agents (the actor on an agent's message/bid is its own name):
COORDINATOR = "coordinator"
CRITIC = "critic"
PLANNER = "planner"
MOTIVATOR = "motivator"
DEBUGGER = "debugger"
SOLVER = "solver"

# --- Event types ---
SESSION_STARTED = "session_started"
TASK_LOADED = "task_loaded"
LEARNER_MESSAGE = "learner_message"
CODE_UPDATED = "code_updated"
TOOL_CALL = "tool_call"
TOOL_RESULT = "tool_result"
HINT_ESCALATED = "hint_escalated"
TUTOR_MESSAGE = "tutor_message"   # reused for an agent's message; actor carries which voice
SESSION_ENDED = "session_ended"
# Phase 4 (promoted from reserved):
BID = "bid"
ARBITRATION_DECISION = "arbitration_decision"
CONFIDENCE_STATEMENT = "confidence_statement"
GUARDRAIL_TRIGGER = "guardrail_trigger"

CURRENT_EVENT_TYPES = frozenset(
    {
        SESSION_STARTED, TASK_LOADED, LEARNER_MESSAGE, CODE_UPDATED, TOOL_CALL,
        TOOL_RESULT, HINT_ESCALATED, TUTOR_MESSAGE, SESSION_ENDED,
        BID, ARBITRATION_DECISION, CONFIDENCE_STATEMENT, GUARDRAIL_TRIGGER,
    }
)

# Reserved for later phases (same event schema):
#   correction · belief_update · hitl_pause · engagement_flag · metric
