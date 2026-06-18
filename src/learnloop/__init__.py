"""LearnLoop — a collaborative multi-agent Socratic coding studio.

MSc dissertation project. Built one verifiable layer at a time, following the
phased plan in the proposal:

    Phase 0  Scope & setup            <- you are here
    Phase 1  Single Socratic tutor    (baseline; guides via questions, grounds in run output)
    Phase 2  Trace & observability
    Phase 3  Tool use & sandbox
    Phase 4  Supervisor & six agents  (bid-and-arbitrate, one speaker per turn)
    Phase 5  Co-evolutionary mutual modelling
    Phase 6  Guardrails & HITL gates
    Phase 7  Engagement & equity
    Phase 8  Evaluation instrumentation
    Phase 9  Pilot -> main study -> analysis

The module map grows with each phase. Phase 0 ships:
    learnloop.config   central settings (incl. reproducibility-relevant params)
    learnloop.llm      provider-agnostic LLM interface + Anthropic provider
"""

__version__ = "0.0.1"
