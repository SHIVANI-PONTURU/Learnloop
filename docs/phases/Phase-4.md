# Phase 4, Supervisor & the Six Agents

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
| Orchestration framework | **Hand-rolled deterministic loop now; LangGraph deferred to Phase 6** (where checkpoint/interrupt for HITL actually earns it). `OrchestratorState` is serializable so the port is mechanical. A documented, justified deviation from the proposal's named LangGraph. (The port happened as planned: `orchestration/graph.py` now runs this same loop as a checkpointed `StateGraph`, see Phase-6.md.) |
| Bidding | **Batched Sonnet call by default** (~1 call/turn, ~$0.12–0.36/session) with a **per-agent toggle** for ablation. The **Motivator always runs as its own isolated call** so its content-blindness holds at the prompt level. |
| Arbitration | **Priority-dominant scoring + a hard "content beats morale" drop** (the Motivator is unconditionally dropped whenever any content agent is live). Deterministic and fully logged. |
| (settled) | Rule-based arbitration first (LLM-arbitration swappable later); full-draft bid logging. |

## 2. How a turn works

```
learner_message
  -> (run code via sandbox if it changed; log tool_call/tool_result)
  -> derive behavioural signals FROM THE TRACE (no NLP)
  -> eligibility(state)              # pure Python, BEFORE any LLM call, budget throttle + audit gate
  -> curate(context) per eligible    # Motivator gets a content-blind context by construction
  -> bids                            # 1 batched Sonnet call (+ 1 isolated Motivator call); error-isolated
  -> arbitrate(bids)                 # deterministic, priority-dominant, fully logged -> AT MOST ONE winner
  -> the winner's draft is shown; silence is a first-class logged outcome (the
     Coordinator may still speak a fixed line, see "Since this was written")
```

Eligibility (event-driven): **Critic** = code changed and runs, hard (a passing run
must be acknowledged, never floored to silence); **Debugger** = a real failing run
(hard); **Planner** = planning moments (turn 0 is hard; a concept question is hard;
while a group project is being scoped, decided, or revised, `state.project_phase`
keeps it eligible too, hard once the group reaches "agreed" or "revising");
**Motivator** = sustained *behavioural* struggle, off cooldown, and never on a turn
where the learner explicitly asked for help; **Solver** = an explicit hint request
(always opens it), a solve request backed by at least one hint taken or visible
struggle, or a same-error streak of 3+ runs as a last resort, never turn 0. The
**Coordinator is the arbiter** (`arbitrate()`), not an LLM.

Four RESERVATIONS in `eligibility.py` can override this mix and hand the whole turn
to one agent: a hint request reserves it for the Solver; a verification question
("are we right?") reserves it for whoever spoke last; confusion ("I don't get it")
reserves it for the Planner's teaching lane; and withdrawal ("I don't want to do
this", "I give up") reserves it for the Motivator, the one case where morale
outranks content. Withdrawal is deliberately not a change to `arbitrate.py`'s
content-beats-morale rule, it is built as "no content agent is a candidate"
instead, so that rule stays untouched. A summon reserves the turn the same way,
except the Solver, whose earned gate cannot be bypassed (a Solver summon is mapped
onto an explicit solve request instead).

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
review of the orchestrator/bidder integration found 4 more real defects, all fixed
and regression-tested:
- **HIGH**, `set_code` left a stale run result/evidence, so an *edited-but-not-rerun*
  turn could pair new code with old output and stamp stale grounding ids. Now the
  result + evidence are cleared on edit (the agent stays ungrounded/ineligible until
  re-run). `test_editing_code_without_rerun_clears_stale_grounding`.
- **HIGH**, the Solver over-complete guard was bypassable by `py`/CRLF/unfenced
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
└── verify.py         # check_one_speaker(), the falsifiable invariant
scripts/
├── studio_run.py        # interactive studio (and the baseline via engine=baseline)
└── verify_one_speaker.py # audit any trace for the one-speaker invariant
tests/  (8 new; 26 offline cases pass)
```

The Phase 1 tutor is **reused** (Critic/Debugger/Solver import its
`SOCRATIC_SYSTEM_PROMPT` verbatim) and **kept as the Condition-A baseline**
(`LEARNLOOP_ENGINE=baseline`), so the study compares apples-to-apples.

Later additions layer onto this same engine rather than replacing it:
`orchestration/facilitation.py` (the Coordinator's own scripted lines),
`orchestration/project.py` (group projects), `tools/websearch.py` (the Planner's
resource lane), and `execution/harness.py` (interactive-code testing). They are
covered file by file under "Since this was written" below, where they belong
chronologically.

## 5. How to run / verify

> Environment setup (conda env, install, paths) is documented once in
> Phase-0.md. It is not repeated here.


```powershell
conda activate learnloop ; cd "C:\Users\dhara\OneDrive\Desktop\Learnloop"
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

1. **LangGraph was deferred** to Phase 6 (a justified deviation, noted in the
   dissertation) and has since been built there (`orchestration/graph.py`). The
   bid→arbitrate pattern is map→reduce, not a stateful graph, which is why
   deferring it cost nothing.
2. **Salience/confidence are model self-reports**, "auditable" means the trace logs
   the self-reported numbers, not that they're trustworthy. Belongs in the
   threat-to-validity section; `priority`/`risk`/`eligible` are not self-reported.
3. **Batched bids** trade some agent independence for budget; the per-agent toggle
   lets you ABLATE batched-vs-per-agent empirically rather than assert independence.
4. Arbitration **weights + threshold** live in one tunable table, treat them as
   ablatable parameters and sensitivity-analyse on real traces.
5. **Grounding now has two sources**, not one: content agents are grounded only in
   an executed run, but the Planner can also be grounded in a retrieved web page
   when the resource lane fires (`tools/websearch.py`). `confidence_statement`
   events stamp which one (`grounding_source`), and `analysis/metrics.role_strata()`
   keeps the two apart per role, treat them as different strengths of evidence in
   the RQ3 write-up, not as one pooled "grounded" bucket.

## 7. Not in this phase

No mutual model / corrections (Phase 5), no guardrails or HITL pause (Phase 6), no
engagement/equity metrics (Phase 7). The LLM-arbitration variant remains a seam
(`arbitration_mode: "llm"` is reserved, unbuilt); the LangGraph port, deferred
here, was subsequently built in Phase 6 (`orchestration/graph.py`).

---

**Next:** Phase 5, co-evolutionary mutual modelling: the three models (AI's model of
the learner, the learner's model of the AI, the AI's self-model) and the
correction → belief-update loop, logged with before/after and linked to the
correction.


---

## Since this was written

The bid-and-arbitrate core is unchanged: eligibility is still pre-LLM, arbitration
is still deterministic and fully logged, and `priority`, `risk`, `eligible` and
`grounded_in` are still stamped in code rather than read from model output. What
follows is added behaviour on top of that, not a change to it.

Draft caps were raised on 2026-07-13 because Debugger messages were being clipped
mid-thought: 160 words of prose, 280 when the draft contains a fenced code block,
700 for the Planner. Truncation cuts at a character position rather than
re-joining words, so formatting and newlines survive, and it never leaves a code
fence open.

Cross-agent transcript visibility (2026-07-30). Agents could previously see only
`assistant`-role history, so the learner's own turns were filtered out of their
context entirely. A Planner could therefore re-ask a question that had already
been answered and claim nobody had responded. There is now a `transcript` field
carrying both sides in order, capped at 14 turns, rendered into each agent's
context block and withheld from the Motivator (which stays content-blind by
construction).

A verify-intent lane (2026-07-30). A group that answered an agent's question and
asked "are we right?" could be met with silence, because the fallback lane is
pre-empted by any live content agent. A `_VERIFY` keyword list now reserves the
turn for the last speaker with a hard tag.

Concept questions versus hint requests (2026-07-30). `_REQUEST_HINT` matched
"help me", which also matches "help me understand recursion", routing a concept
question to the Solver instead of the Planner. A `_STRONG_HINT` subset must now
match before a hint request beats a concept question.

Em dashes are removed deterministically (2026-07-30). `personas.WRITING_STYLE`
had asked the models not to use them since 2026-07-26 and they kept appearing,
because a style instruction is a preference the model weighs against everything
else in the prompt. Every draft now passes through `learnloop.text.clean_agent_text`
inside `make_bid`, which rewrites em dashes outside fenced code and leaves code,
and en dashes in numeric ranges, alone. The baseline tutor applies the identical
pass, deliberately: a normalisation applied to one study arm and not the other
would be a difference between the conditions that has nothing to do with the thing
being compared.

The Solver's gate changed shape (2026-07, `state.py::TurnState.solver_gate_open`,
reflected in section 2 above): a hint request now always opens it, a bare solve
request still needs a hint already taken or visible struggle, and the last-resort
same-error streak is 3 runs, not 4. On top of that gate, once the ladder tops out
(hint level 4, learner still asking) or the same error survives 5+ runs
(`SOLVER_DIRECT_STREAK` in `state.py`), a `direct_answer` tag lifts the Solver's
two mechanical filters for that turn only (`solver_direct_answer` in config.py, on
by default, a clean ablation), so a genuinely stuck learner is finally given the
fix rather than another hint.

Two author asks from 2026-07-13 make sure a turn never lands with literally
nothing for the learner. `silence_rescue` (config.py, on by default): when every
bid abstains or is floored, the orchestrator calls the Motivator once more,
outside the normal scoring, as a rescue voice (`orchestrator._rescue_silence`);
the resulting `arbitration_decision.reason` is `silence_rescue`, so a rescued turn
stays distinguishable from an ordinary win. `agentic_tests` (`execution/harness.py`,
config.py): code that calls `input()` cannot be run by piping the source in, so
when the code reads input the harness asks the bid model for a handful of stdin
fixtures (`agentic_test_cases`, 4 by default), runs the program once per fixture in
the same hardened sandbox, and gives the agents a per-case report instead of a bare
`EOFError`. A case counts as FAILED only on hard evidence (a non-zero exit or a
timeout), never on the model's own guess at what should happen; the fixtures are
written to the trace, and a fixed fallback set is used if fixture generation itself
fails.

Withdrawal reserves the turn for the Motivator (2026-08-03, `state.disengaged_intent`,
keyword list `_DISENGAGED` in `orchestrator.py`). A group member typing "I don't
want to do anything" while a project is still being scoped hits every one of the
Motivator's normal behavioural triggers at zero (nobody has run anything yet), so
it was not even eligible, and the Planner answered with project admin instead. The
reservation is the one case where morale outranks content, and, like the
hint/verify/confusion reservations above, it is built in `eligibility.py` as "no
content agent is a candidate" rather than as a change to `arbitrate.py`. The
phrase list is deliberately narrow: an explicit hint/solve request in the same
breath still wins, and "I can't do this" is excluded because it reads just as well
as a struggle statement the Debugger should answer.

The Coordinator gained two scripted, zero-cost behaviours on 2026-08-03
(`orchestration/facilitation.py`). When a turn ends in silence, it now lands one
fixed line telling the learner what to try next, picked by turn index rather than
at random so a trace still replays identically, instead of the interface simply
reporting that the studio said nothing; the logged decision is unchanged
(`arbitration_decision.winner` is still null). Separately, under `challenge_nudges`
(on by default, `challenge_nudge_every=4` turns apart, `challenge_nudge_max=2` per
session), the Coordinator occasionally invites the learner to challenge an
ungrounded claim, never a grounded one, and never once the learner is already
correcting the studio unprompted; every nudge is its own `challenge_prompted`
trace event, so a prompted correction can never be miscounted as a spontaneous one.

Grounding now carries its source, not just a yes/no (2026-08-02/03). Content
agents are still grounded only in an executed run; the Planner is never
execution-grounded, but is grounded in a `tool_result` when its web-search lane
fires (`tools/websearch.py`, Tavily). Every `confidence_statement` event stamps
`grounding_source` as `execution`, `web_search`, or `none`, from real trace-event
ids exactly as `grounded_in` always was, never from the model, and
`analysis/metrics.role_strata()` now reports grounded/ungrounded counts per role so
RQ3 can be read within role rather than pooled across very differently-grounded
agents.

Group projects give the Planner a standing eligibility lane (2026-08-02,
`orchestration/project.py`). While `state.project_phase` is `eliciting` or
`converging` it keeps the Planner eligible with a `project_scoping` tag (not
hard); once the group reaches `agreed` or is `revising` the tag becomes
`project_assign` / `project_revise` and is hard, because the group is owed the
plan at that point. The Debugger (priority 90) still wins over a live project turn
on a real failure, a broken build outranks project admin. `ProjectState` itself
(the phase ladder, the realism gate against a premature work breakdown, sub-goal
ownership) is documented in that module's own docstring.

Sessions are no longer Python-only (`config.language`, one of
`python | java | c | r`; `execution/sandbox.py::LANGUAGES`). Each language has its
own hardened, network-disabled Docker recipe (Java on `eclipse-temurin:21`, C on
`gcc:13`, R on `r-base:4.4.2`, all with the same memory/CPU/pids limits as
Python), and switching language mid-session drops any run evidence the agents were
grounded in, the same rule editing code follows.

Current model configuration (`config.py`). The primary model is
`global.anthropic.claude-opus-4-6-v1` on the legacy Bedrock backend, falling back
to `global.anthropic.claude-sonnet-4-6` on any API error; the bid model, which is
what actually drafts every studio agent's message by default
(`bid_provider: "bid_model"`), is also `global.anthropic.claude-sonnet-4-6`. Left
at these defaults, the baseline tutor (Condition A, which speaks with the primary
model) and the studio (Condition B, which speaks with the bid model) would not be
using the same model. The deployed study server closes that gap by pinning both
`LEARNLOOP_MODEL` and `LEARNLOOP_BID_MODEL` to the same Sonnet 4.6
(`deploy/deploy.sh`), so the two conditions differ only in orchestration, never in
which model is speaking.

The full bug log for this layer is in STATE.md section 6.
