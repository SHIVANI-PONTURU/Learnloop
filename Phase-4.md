# Phase 4 — Supervisor & the Six Agents

**Goal (from the proposal):** "Bid-and-arbitrate orchestration with all six agents
and the one-speaker guardrail."
**Done when:** "Eligible agents bid, the Coordinator selects one, and every decision
is logged with its scores."

This phase turns the single Phase 1 tutor into the **six-agent studio**. It was
designed with a multi-agent exploration (four independent designs → synthesis →
adversarial stress-test) that caught six real contradictions, all fixed and
unit-verified below.

---

## 1. Decisions (yours)

| Decision | Choice |
|---|---|
| Orchestration framework | **Hand-rolled deterministic loop now; LangGraph deferred to Phase 6** (where checkpoint/interrupt for HITL actually earns it). `OrchestratorState` is serializable so the port is mechanical. A documented, justified deviation from the proposal's named LangGraph. |
| Bidding | **Batched Sonnet call by default** (~1 call/turn, ~$0.12–0.36/session) with a **per-agent toggle** for ablation. The **Motivator always runs as its own isolated call** so its content-blindness holds at the prompt level. |
| Arbitration | **Priority-dominant scoring + a hard "content beats morale" drop** (the Motivator is unconditionally dropped whenever any content agent is live). Deterministic and fully logged. |
| (settled) | Rule-based arbitration first (LLM-arbitration swappable later); full-draft bid logging. |

## 2. How a turn works

```
learner_message
  -> (run code via sandbox if it changed; log tool_call/tool_result)
  -> derive behavioural signals FROM THE TRACE (no NLP)
  -> eligibility(state)              # pure Python, BEFORE any LLM call — budget throttle + audit gate
  -> curate(context) per eligible    # Motivator gets a content-blind context by construction
  -> bids                            # 1 batched Sonnet call (+ 1 isolated Motivator call); error-isolated
  -> arbitrate(bids)                 # deterministic, priority-dominant, fully logged -> AT MOST ONE winner
  -> the winner's draft is shown; silence is a first-class logged outcome
```

Eligibility (event-driven): **Critic** = code changed and runs (working-but-flawed);
**Debugger** = a real failing run (hard); **Planner** = planning moments (turn 0 is
hard); **Motivator** = sustained *behavioural* struggle off cooldown; **Solver** =
earned/explicit request. The **Coordinator is the arbiter** (`arbitrate()`), not an
LLM.

## 3. The six adversarial fixes (all unit-verified)

| # | Bug the stress-test found | Fix (verified by a test) |
|---|---|---|
| 1 | Motivator was **mathematically mute** (max score 0.25 < floor 0.45) | `risk` no longer subtracted from score; safety via eligibility + the hard drop. `test_motivator_not_mute_*` |
| 2 | `risk` was **model-controlled** (could erase its own penalty) | `risk`/`priority`/`eligible` **stamped** from static tables in `make_bid`. `test_priority_and_risk_are_stamped_*` |
| 3 | Batched mode **broke the Motivator firewall + isolation** | Motivator runs as its **own isolated call**; batched slots parse independently. `test_context_curation`, `test_studio_smoke` |
| 4 | Silence floor could **swallow a needed speaker** (e.g. turn-1) | A sole **hard-event** candidate bypasses the floor. `test_sole_hard_event_candidate_*` |
| 5 | `grounded_in` was **never validated** | The orchestrator **stamps `grounded_in` from real `tool_result` ids**, not model echoes. `test_studio_smoke` |
| 6 | **No hard budget cap** | `max_session_llm_calls` kill-switch forces silence + a `guardrail_trigger`. |

Plus residual-risk fixes: the Motivator gates on the **same-error streak** (not bare
failure count), so fast red/green iteration isn't misread as distress
(`test_changing_errors_are_not_struggle`).

**Implementation review (second multi-agent pass, post-build).** An adversarial
review of the orchestrator/bidder integration found 4 more real defects — all fixed
and regression-tested:
- **HIGH** — `set_code` left a stale run result/evidence, so an *edited-but-not-rerun*
  turn could pair new code with old output and stamp stale grounding ids. Now the
  result + evidence are cleared on edit (the agent stays ungrounded/ineligible until
  re-run). `test_editing_code_without_rerun_clears_stale_grounding`.
- **HIGH** — the Solver over-complete guard was bypassable by `py`/CRLF/unfenced
  formatting *and* its line threshold (6) was too high to catch a normal ~5-line
  solution. Broadened (CRLF-normalised, any fence label, unfenced scan) and the
  threshold corrected to 3. New `test_solver_filter` cases.
- the budget cap was only a pre-turn gate (could overshoot a few calls) → now a
  **true per-call ceiling** in the bidder.
- the Motivator cooldown was off-by-one (over-suppressed one turn) → anchored on the
  turn it actually spoke.

## 4. What was built

```
src/learnloop/orchestration/
├── bid.py            # Bid + framework-stamping (priority/risk/eligible) + validation
├── signals.py        # behavioural signals from the trace (no NLP); same-error gating
├── state.py          # TurnState + serializable OrchestratorState (Phase 6 seam)
├── eligibility.py    # event-driven eligibility (pure, pre-LLM)
├── arbitrate.py      # deterministic, fully-logged arbiter -> one speaker or silence
├── context.py        # per-agent context curation; Motivator content-blind by type
└── orchestrator.py   # the hand-rolled supervisor loop (the turn)
src/learnloop/agents/
├── personas.py       # role overlays; Critic/Debugger/Solver reuse SOCRATIC_SYSTEM_PROMPT verbatim
├── bidder.py         # BatchedBidder (default) + PerAgentBidder (ablation); Motivator isolated
└── solver_filter.py  # mechanical guard: reject an over-complete Solver draft
src/learnloop/trace/
├── event_types.py    # +6 agent actors; promoted bid/arbitration_decision/guardrail_trigger
├── replay.py         # summarise the new event types
└── verify.py         # check_one_speaker() — the falsifiable invariant
scripts/
├── studio_run.py        # interactive studio (and the baseline via engine=baseline)
└── verify_one_speaker.py # audit any trace for the one-speaker invariant
tests/  (8 new; 26 offline cases pass)
```

The Phase 1 tutor is **reused** (Critic/Debugger/Solver import its
`SOCRATIC_SYSTEM_PROMPT` verbatim) and **kept as the Condition-A baseline**
(`LEARNLOOP_ENGINE=baseline`), so the study compares apples-to-apples.

## 5. How to run / verify

```powershell
conda activate learnloop ; cd "C:\Users\dhara\OneDrive\Desktop\Multi-Agent Coding Studio\Learnloop"
pip install -e .
pytest                                  # all phases; Phase 4 adds 8 test files

# Docker running (the studio executes code in the sandbox):
python scripts/studio_run.py            # /task factorial -> bid/arbitrate; the responding agent is shown
python scripts/trace_view.py <id>       # see bids + the arbitration decision + who spoke
python scripts/verify_one_speaker.py <id>   # PROVE exactly one speaker per decision
```

**Acceptance:** in `studio_run.py`, eligible agents bid, the Coordinator selects one
(or logs silence), the trace shows every bid's score and the full arbitration
decision, and `verify_one_speaker.py` confirms the invariant. `pytest` is green.

## 6. Design choices flagged / threats to validity

1. **LangGraph deferred** to Phase 6 (a justified deviation — note it in the
   dissertation). The bid→arbitrate pattern is map→reduce, not a stateful graph.
2. **Salience/confidence are model self-reports** — "auditable" means the trace logs
   the self-reported numbers, not that they're trustworthy. Belongs in the
   threat-to-validity section; `priority`/`risk`/`eligible` are not self-reported.
3. **Batched bids** trade some agent independence for budget; the per-agent toggle
   lets you ABLATE batched-vs-per-agent empirically rather than assert independence.
4. Arbitration **weights + threshold** live in one tunable table — treat them as
   ablatable parameters and sensitivity-analyse on real traces.

## 7. Not in this phase

No mutual model / corrections (Phase 5), no guardrails or HITL pause (Phase 6), no
engagement/equity metrics (Phase 7). The LLM-arbitration variant and the LangGraph
port are wired as seams, not built.

---

**Next:** Phase 5 — co-evolutionary mutual modelling: the three models (AI's model of
the learner, the learner's model of the AI, the AI's self-model) and the
correction → belief-update loop, logged with before/after and linked to the
correction.
