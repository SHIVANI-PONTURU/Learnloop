"""Actor and event-type vocabulary for the trace."""
from __future__ import annotations

LEARNER = "learner"
TUTOR = "tutor"
RUNNER = "runner"
SYSTEM = "system"
COORDINATOR = "coordinator"
CRITIC = "critic"
PLANNER = "planner"
MOTIVATOR = "motivator"
DEBUGGER = "debugger"
SOLVER = "solver"

SESSION_STARTED = "session_started"
TASK_LOADED = "task_loaded"
LEARNER_MESSAGE = "learner_message"
CODE_UPDATED = "code_updated"
TOOL_CALL = "tool_call"
TOOL_RESULT = "tool_result"
HINT_ESCALATED = "hint_escalated"
TUTOR_MESSAGE = "tutor_message"
SESSION_ENDED = "session_ended"
BID = "bid"
ARBITRATION_DECISION = "arbitration_decision"
CONFIDENCE_STATEMENT = "confidence_statement"
GUARDRAIL_TRIGGER = "guardrail_trigger"
LLM_COST = "llm_cost"
CORRECTION = "correction"
BELIEF_UPDATE = "belief_update"
SELF_REPORT = "self_report"
FAULT_LOCALISED = "fault_localised"
HITL_PAUSE = "hitl_pause"
HITL_RESUME = "hitl_resume"
AGENT_SUMMONED = "agent_summoned"
AGENT_DISMISSED = "agent_dismissed"
MEMBER_JOINED = "member_joined"
AGENT_OFFER = "agent_offer"
GROUP_MODE_CHANGED = "group_mode_changed"
MEMBER_INVITED = "member_invited"
PROJECT_STATE_UPDATED = "project_state_updated"
TASKS_ASSIGNED = "tasks_assigned"
SUB_GOAL_PROPOSED = "sub_goal_proposed"
SUB_GOAL_ASSIGNED = "sub_goal_assigned"
CODE_COPIED = "code_copied"
CHALLENGE_PROMPTED = "challenge_prompted"

CURRENT_EVENT_TYPES = frozenset(
    {
        SESSION_STARTED, TASK_LOADED, LEARNER_MESSAGE, CODE_UPDATED, TOOL_CALL,
        TOOL_RESULT, HINT_ESCALATED, TUTOR_MESSAGE, SESSION_ENDED,
        BID, ARBITRATION_DECISION, CONFIDENCE_STATEMENT, GUARDRAIL_TRIGGER,
        LLM_COST, CORRECTION, BELIEF_UPDATE,
        HITL_PAUSE, HITL_RESUME, AGENT_SUMMONED, AGENT_DISMISSED,
        MEMBER_JOINED, AGENT_OFFER, GROUP_MODE_CHANGED,
        MEMBER_INVITED, PROJECT_STATE_UPDATED, TASKS_ASSIGNED, SELF_REPORT,
        SUB_GOAL_PROPOSED, SUB_GOAL_ASSIGNED, CODE_COPIED, CHALLENGE_PROMPTED,
        FAULT_LOCALISED,
    }
)
