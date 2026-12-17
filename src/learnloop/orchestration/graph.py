"""Phase 6: the supervisor turn as an explicit LangGraph state machine."""
from __future__ import annotations

from typing import TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph


class TurnChannels(TypedDict, total=False):
    """The light routing state that flows between nodes."""

    message: str
    proceed: bool
    winner: str
    approval: dict | None


def build_turn_graph(orch):
    """Compile the turn pipeline around one Orchestrator instance."""
    g = StateGraph(TurnChannels)
    g.add_node("rails", orch._node_rails)
    g.add_node("classify", orch._node_classify)
    g.add_node("bid", orch._node_bid)
    g.add_node("arbitrate", orch._node_arbitrate)
    g.add_node("approval_gate", orch._node_approval_gate)
    g.add_node("speak", orch._node_speak)

    g.add_edge(START, "rails")
    g.add_conditional_edges(
        "rails", lambda ch: "classify" if ch.get("proceed") else END,
        {"classify": "classify", END: END})
    g.add_conditional_edges(
        "classify", lambda ch: "bid" if ch.get("proceed") else END,
        {"bid": "bid", END: END})
    g.add_conditional_edges(
        "bid", lambda ch: "arbitrate" if ch.get("proceed") else END,
        {"arbitrate": "arbitrate", END: END})
    g.add_conditional_edges(
        "arbitrate",
        lambda ch: "approval_gate" if orch._needs_approval(ch.get("winner", "")) else "speak",
        {"approval_gate": "approval_gate", "speak": "speak"})
    g.add_edge("approval_gate", "speak")
    g.add_edge("speak", END)

    return g.compile(checkpointer=MemorySaver())
