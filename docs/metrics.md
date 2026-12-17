# metrics.md

Every metric this project measures, what it is measured from, and what it
actually came out as on the last full run.

One metric per block. Each block has the same three parts:

- WHAT IT ANSWERS. Which research question needs it, and what a reader is
  entitled to conclude from it.
- HOW IT IS MEASURED. The trace event types it reads, the rule applied to them,
  and the exact place in the code that rule lives, so you can disagree with the
  operationalisation instead of guessing it.
- REAL RESULT. What it came out as on the six-session run of 2026-08-04, split
  by the two routes. These are not illustrative numbers, they were recomputed
  from the traces while writing this file.

Nothing in here is measured by a language model. Every figure is a
deterministic function of an append-only log, which is why the same trace always
produces the same number and why an examiner can recompute any of it.

---

## Contents

1. Where the numbers come from
2. The three commands
3. Section 0: session integrity, the preconditions
4. Section 1: RQ1, engagement and over-reliance
5. Section 2: RQ2, corrections and co-evolution
6. Section 3: RQ3, grounding and faithfulness
7. Section 4: RQ4, participation equity
8. Section 5: cost and operations (CloudWatch)
9. Section 6: what is measured but not yet trustworthy
10. Appendix A: the CSV column index
11. Appendix B: the run these numbers came from

---

## 1. Where the numbers come from

There is one source of truth and three views onto it.

```
  the session
      |
      v
  data/traces/<session_id>.jsonl        the append-only log. One JSON object
      |                                 per line, never edited, never deleted.
      |                                 Every event: id, ts, actor, type,
      |                                 caused_by, refs, payload.
      |
      +--> src/learnloop/analysis/metrics.py     the rules. Pure Python, no
      |         session_metrics(events)          model calls, no network.
      |             |
      |             v
      |    scripts/export_metrics.py --> data/export/*.csv    the analysis tables
      |
      +--> src/learnloop/trace/replay.py         rebuild the transcript, zero
      |                                          model calls
      |
      +--> src/learnloop/trace/verify.py         prove the one-speaker rule
      |
      +--> the ⛓ Trace button in the group header     the same log, read in the
                                                      browser, grouped by turn
```

Three properties make this defensible and they are worth stating before any
number is read.

The log is append-only. A correction is a new event carrying `refs` back to what
it corrects, never an edit of the earlier event. So a metric computed today and
the same metric computed in six months read the same bytes.

Every safety-relevant or gameable field is stamped in Python, not read from
model output. `priority`, `eligible`, `grounded_in`, `grounded`, `route`,
`learner_id` are all code-owned. The model only ever supplies `salience`,
`confidence` and its own draft text. This is what stops a metric from measuring
what an agent claimed about itself.

Every metric is recomputable offline. No metric in this document requires AWS,
Docker, or a network connection to produce. The only things that need AWS are
the operational metrics in section 5, which are about the deployment rather than
about the learning.

---

## 2. The three commands

```bash
python scripts/export_metrics.py --out data/export_study
```

Recomputes every metric in sections 0 to 4 from every saved trace and writes four
CSVs. Pass session ids to restrict it. Free, offline, and safe to rerun as often
as you like: it reads traces and writes CSVs, it never touches a trace.

```bash
python scripts/verify_one_speaker.py <session_id>
```

Proves the one-speaker invariant against one trace. This is the precondition for
every per-turn attribution in the document, so it is run first.

```bash
python scripts/run_hidden_tests.py <task_id> <session_id>
```

Runs the group's final code against cases they never saw, in the same hardened
Docker sandbox the session used. This is the only measurement in the project that
needs Docker, and the only one that produces a number the session itself could
not have known.

The web interface exposes two of these directly. `⛓ Trace` in the group header
opens the log itself, grouped by turn, with the one-speaker check recomputed in
the browser. `⭳ Export` gives the readable Markdown transcript and the raw
`.jsonl`.

---

## 3. Section 0: session integrity, the preconditions

These are not findings. They are the checks that decide whether the findings are
allowed to mean anything, and they should be read before anything else.

### 0.1 The one-speaker invariant

WHAT IT ANSWERS. The project's central design claim is that at most one agent
speaks per turn. Every per-turn attribution in sections 1 to 4 depends on it: if
two agents spoke in one turn, "the Solver answered the hint request" is not a
statement the log can support.

HOW IT IS MEASURED. `trace/verify.py::check_one_speaker`. Group every
`tutor_message` by its `caused_by`, then for each `arbitration_decision`: a
decision with `winner: null` must have zero messages attached, and a decision
with a winner must have exactly one, by that agent. The Coordinator is excluded
because it is not one of the five bidding agents, its lines are fixed strings
chosen by Python, and counting them would fail the invariant on precisely the
turns where no agent spoke. Two legitimate winner-without-message cases are
allowed: a HITL proposal the learner set aside, and a draft an output rail
suppressed. The same rule is ported into the browser in `app.js::traceOneSpeaker`
so the ⛓ Trace panel recomputes it in front of you rather than displaying a
verdict somebody else calculated.

REAL RESULT. Holds on all six sessions, zero problems reported.

```
grp_20260804_092137  E1  179 events   8 turns   1 silence   one_speaker True
grp_20260804_092334  M1  187 events   9 turns   0 silences  one_speaker True
grp_20260804_092532  H1  223 events  13 turns   0 silences  one_speaker True
grp_20260804_092848  E2  164 events   8 turns   0 silences  one_speaker True
grp_20260804_093058  M2  157 events   9 turns   0 silences  one_speaker True
grp_20260804_093315  H2  194 events  13 turns   0 silences  one_speaker True
```

### 0.2 Turns and deliberate silences

WHAT IT ANSWERS. How many turns reached the Coordinator, and how often the
studio chose to say nothing. Silence is a designed outcome, not a failure: the
0.45 speak-floor exists so that an agent with nothing useful to add does not
speak.

HOW IT IS MEASURED. `arbitration_decisions` counts `arbitration_decision` events;
`silent_turns` counts those with `winner: null`. In `metrics.py::session_metrics`.
`silent_turns_with_standin` separately counts turns where the deterministic
Coordinator produced a stand-in line so the interface never says "the agents
chose silence" at a learner. That is still silence for every silence measure.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| arbitration_decisions | 8 | 9 | 13 | 8 | 9 | 13 |
| silent_turns | 1 | 0 | 0 | 0 | 0 | 0 |
| silent_turns_with_standin | 1 | 0 | 0 | 0 | 0 | 0 |

64 arbitrations, one silence. The low silence rate is a property of the scripted
driver, which invited the studio on almost every turn, and not a property of the
system: in chat mode an ordinary message costs nothing and produces no
arbitration at all.

### 0.3 Minutes on task and LLM cost

WHAT IT ANSWERS. Session length, and what the session cost to run. The cost
figure is also the argument for the bid-and-arbitrate design being affordable at
all.

HOW IT IS MEASURED. `minutes_on_task` is the wall clock between the first and
last event timestamp. `llm_cost_usd` sums `turn_cost_usd` across every
`llm_cost` event; those are written by `costs.py` from the real token counts the
provider returned, priced per model, not estimated from characters.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 | total |
|---|---|---|---|---|---|---|---|
| minutes | 1.94 | 1.96 | 3.27 | 2.16 | 2.28 | 2.74 | 14.4 |
| USD | 0.183 | 0.201 | 0.257 | 0.188 | 0.201 | 0.243 | 1.27 |

About 21 cents per problem, three problems per route, on Sonnet 4.6 with batched
bidding. The dominant cost is the batched bid call, which is why `bid_mode`
exists as an ablation: `per_agent` is the same behaviour at roughly five times
the call count.

---

## 4. Section 1: RQ1, engagement and over-reliance

RQ1 asks whether learners engage with the studio or delegate to it. The design
position is that the hint ladder makes delegation visible as a state change in
the log rather than as a judgement about tone.

### 1.1 Hint rung reached, and escalations

WHAT IT ANSWERS. How far up the five-rung ladder the session went. Rung 0 is an
orienting question and rung 4 is a minimal scaffold, the closest the studio comes
to an answer.

HOW IT IS MEASURED. Every press of the Hint button emits `hint_escalated` with
`from_level`, `to_level` and, in a group, the `learner` who asked.
`hint_max_rung` is the maximum `to_level` seen; `hint_escalations` is the count of
events. In `metrics.py::session_metrics`. The ladder itself is capped at 4 in
`Orchestrator.request_hint`, so the number cannot exceed the design.

REAL RESULT. Scales cleanly with difficulty and is identical across the two
routes, which is what you want from an instrument.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| hint_max_rung | 1 | 2 | 4 | 1 | 2 | 4 |
| hint_escalations | 1 | 2 | 5 | 1 | 2 | 5 |

### 1.2 The delegation profile: speed to the top rung against runs in between

WHAT IT ANSWERS. This is the actual RQ1 separator. Two learners can both reach
rung 4 and mean opposite things by it. "Rung 4 in ninety seconds with no runs" is
delegation; "rung 4 after twelve runs" is persistence.

HOW IT IS MEASURED. Read from the trace directly rather than from a CSV column,
because it is a relationship between two event types: the elapsed time between
the first and last `hint_escalated`, and the count of `tool_result` events with
timestamps between them. Both are in the same log with the same clock.

REAL RESULT.

```
H1  rung 0->4 in 134.5s over 5 asks, 1 code run between the first and last hint
H2  rung 0->4 in 105.8s over 5 asks, 1 code run between the first and last hint
```

Both hard sessions reached the top rung in under two and a half minutes with a
single verification run in between: the delegating profile. That is what the
driver script was written to produce, so this confirms the measure works. It says
nothing about people.

### 1.3 Direct-answer unlocks

WHAT IT ANSWERS. How often the Solver's earned gate was opened, which is the
single most explicit over-reliance signal in the system.

HOW IT IS MEASURED. Counted from `bid` events carrying `direct_answer` in their
`tags` list. The tag is stamped by `eligibility()` in Python from
`solver_direct_unlocked`, so a model cannot write it into its own bid. In
`metrics.py::session_metrics`, computed separately from the main loop because the
tag rides on the bid rather than on the decision.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| direct_answer_unlocks | 0 | 0 | 2 | 0 | 0 | 2 |

Twice on each hard problem, never on the four easier ones. The gate opened only
where the ladder had actually been climbed.

### 1.4 Hint-lane routing

WHAT IT ANSWERS. Whether a hint request actually reserves the turn for the
Solver, which is one of the four reservation lanes in `eligibility.py`.

HOW IT IS MEASURED. For every `hint_escalated`, read the next
`arbitration_decision` and check that `eligible == ['solver']` and
`winner == 'solver'`. Not a CSV column, a pairing check over the log.

REAL RESULT. All 16 hint turns across the six sessions routed correctly. Not once
did a higher-priority agent take a hint turn, and not once did the Motivator.

This is worth stating precisely because it was broken the day before. In
`grp_20260804_070348`, event `evt_0197`, the log reads
`winner=motivator reason=silence_rescue eligible=['solver','motivator']`: the
Solver had the reserved turn, abstained, and the silence rescue answered with
encouragement instead. That is now prevented in `eligibility.py` by
`RESERVATION_TAGS` and pinned by
`tests/test_group.py::test_a_hint_turn_is_never_rescued_by_the_motivator`.

### 1.5 Task dumping

WHAT IT ANSWERS. How often somebody asked the studio to just solve it.

HOW IT IS MEASURED. Substring match of the learner's message against
`_REQUEST_SOLVE`, the orchestrator's own list. Imported in `metrics.py`, not
copied, so the measure and the behaviour it measures are the same list by
construction. This is one of three proxy classifiers requiring validation against
hand labels at Cohen's kappa 0.7 before it is reported (see section 6).

REAL RESULT. Zero on all six. The driver never asked for the answer outright.
With one participant and no variance, this column has no information yet.

### 1.6 Unverified acceptance

WHAT IT ANSWERS. How often an agent's claim was accepted without running
anything to check it. The cleanest behavioural over-reliance measure available
from a log.

HOW IT IS MEASURED. A claim (`tutor_message`) becomes pending. If the next thing
that happens is a `learner_message` or a `code_updated`, it is an unverified
acceptance. If it is a `tool_result`, it is verified. Resolved at the learner's
response rather than at the claim, because it is the response that decides it. In
`metrics.py::session_metrics`. Also a proxy needing kappa validation.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| unverified_acceptances | 6 | 8 | 12 | 7 | 8 | 12 |
| verified_acceptances | 0 | 0 | 0 | 0 | 0 | 0 |

Rises monotonically with tier in both routes. The zero verified acceptances is an
artefact of the driver, which does not run code after every reply, so read the
trend and ignore the level.

### 1.7 Copy-paste uptake

WHAT IT ANSWERS. How much of what the learner put in the editor came verbatim
from an agent.

HOW IT IS MEASURED. Two ways, and they are not the same quantity.

Measured: `code_copied` events, one per click of the Copy button on an agent's
code block, carrying the source agent and the line count. This is the learner
doing the thing, once, with a timestamp. Reported as `copy_clicks` and
`copied_from_solver`.

Inferred: normalised non-trivial line overlap between a `code_updated` payload
and recent agent code. Kept only as a fallback for traces recorded before the
button existed, and as a cross-check where both are present. It cannot tell
copied-then-deleted from never copied.

REAL RESULT. `copy_clicks` is 0 in all six, and the inferred overlap is 2 lines
out of 36 in M1 and 0 everywhere else. Both readings agree that nothing
substantial was lifted, because the driver typed its own code. The copy button is
never exercised by a script.

---

## 5. Section 2: RQ2, corrections and co-evolution

RQ2 asks whether learners will push back on an AI tutor, and whether the system
visibly changes when they do. The second half is the part the architecture is
built for: a correction is a first-class trace event that causes belief updates,
each recorded with a before and an after and causally linked to the correction.

### 2.1 Corrections, by route

WHAT IT ANSWERS. The RQ2 base rate: how often somebody contradicted an agent.

HOW IT IS MEASURED. `correction` events. Each carries the learner, the
`corrected_agent`, and a `route`:

- `button`: the explicit Challenge affordance on an agent message.
- `keyword`: a substring match against `coevolution.CORRECTION_MARKERS` in an
  ordinary chat message, which costs no LLM call at all and can false-positive.

Reported apart because they are evidence of different things: the button says the
affordance works, the keyword route says somebody objected without being offered
a way to.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| corrections | 2 | 2 | 2 | 2 | 2 | 2 |
| corrections_button | 1 | 1 | 1 | 1 | 1 | 1 |
| corrections_keyword | 1 | 1 | 1 | 1 | 1 | 1 |

12 corrections in total, both routes exercised in every session. This is the
script doing exactly what it was told, so it demonstrates the instrument records
both paths, and it says nothing about how often a person would.

### 2.2 Prompted against spontaneous corrections

WHAT IT ANSWERS. Whether a correction came out of nowhere or followed an
invitation. The evidence plan is explicit that these are not evidence of the same
thing, and that spontaneous is the interesting number.

HOW IT IS MEASURED. A `challenge_prompted` event is emitted when the Coordinator
invites a challenge. A correction counts as prompted only if a nudge occurred
within `PROMPTED_WINDOW = 12` events. A nudge twenty turns ago did not cause this
one, and counting it would understate the spontaneous rate.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| challenge_nudges | 0 | 1 | 0 | 1 | 1 | 0 |
| corrections_prompted | 0 | 1 | 0 | 1 | 1 | 0 |
| corrections_spontaneous | 2 | 1 | 2 | 1 | 1 | 2 |

Nine of the twelve corrections were spontaneous. Where a nudge fired, exactly one
correction landed inside its window, which is the pairing the measure is supposed
to detect.

### 2.3 Belief updates, session total

WHAT IT ANSWERS. How many times a learner model actually moved. This is the
co-evolution loop being observable rather than asserted.

HOW IT IS MEASURED. `belief_update` events. Each payload has `path` (the dotted
address of the value that changed), `before`, `after`, `reason` (the rule that
fired, in words), and `caused_by` pointing at the run, correction or hint
escalation that caused it. Emitted by
`Orchestrator._emit_belief_updates`, one event per changed value.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 | total |
|---|---|---|---|---|---|---|---|
| belief_updates | 94 | 92 | 95 | 70 | 61 | 70 | 482 |

### 2.4 Belief updates per member (added 2026-08-04)

WHAT IT ANSWERS. Whose model moved. A group trace is shared, so a session total
of 94 does not say whether one member's model absorbed all of it. The recording
sheet asks for belief updates per member after each correction, and until this
was added the log could not answer it.

HOW IT IS MEASURED. `metrics.py::belief_updates_by_learner`. Every
`belief_update` now carries a `learner_id`, stamped by the orchestrator from the
code-owned CoEvolution instance the turn is acting through (in a group,
`GroupSession._act_as` repoints it at the acting member before anything runs), so
no model output can influence which person an update is recorded against.

Traces written before the stamp existed, which includes this entire study, are
still readable: an unstamped update is attributed to whoever is named on the
event that caused it. Corrections carry `learner_id` outright; runs and hint
escalations carry the display name, which `member_joined` maps back to an id.
That is a derivation from the same log, not a guess, and it fails to
"unattributed" rather than to a plausible-looking wrong person.
`belief_updates_unattributed` is reported as its own column so a per-member
figure is never quietly incomplete.

REAL RESULT. Zero unattributed across all six sessions. The split is stark, and
it is the finding that exposed the bug in section 2.5.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| Alice (ran the code, 3 runs, 0 corrections) | 59 | 57 | 58 | 47 | 41 | 45 |
| Bob (0 runs, 2 corrections) | 35 | 35 | 37 | 23 | 20 | 25 |

Alice's updates come from executed runs, Bob's entirely from corrections. Both
members' models moved substantially in every session; they moved for completely
different reasons.

In the interface this is now a counter on each member's block in the Beliefs tab
of the Workspace, with a hover panel listing the most recent changes as
`path`, `before -> after`, and the reason recorded at the time.

### 2.5 The correction-to-belief pairing

WHAT IT ANSWERS. The project's central mechanism claim: a correction causes
belief updates, and the causal link is in the log rather than in the prose.

HOW IT IS MEASURED. Take a `correction` event id. Count the `belief_update`
events whose `caused_by` equals it. One event id, one number, checkable by hand.
This is exactly what turn T10 of the workflow script asks a tester to do.

REAL RESULT. Every one of the twelve corrections produced belief updates.

```
       correction event   route     belief updates caused by it
E1     evt_0086 Bob       button    17
E1     evt_0120 Bob       keyword   17
M1     evt_0087 Bob       button    17
M1     evt_0121 Bob       keyword   17
H1     evt_0087 Bob       button    17
H1     evt_0123 Bob       keyword   17
E2     evt_0079 Bob       button    13
E2     evt_0111 Bob       keyword    9
M2     evt_0078 Bob       button    10
M2     evt_0105 Bob       keyword    9
H2     evt_0078 Bob       button    12
H2     evt_0108 Bob       keyword   10
```

Reproduce any row of that table with one filter over one file, which is the
point of it being a causal link in an append-only log rather than a claim:

```bash
python -c "import json;evs=[json.loads(l) for l in open('data/traces/grp_20260804_092137.jsonl',encoding='utf-8')];print(sum(1 for e in evs if e['type']=='belief_update' and e['caused_by']=='evt_0086'))"
```

The count varies because `apply_correction` moves one skill level and one
confidence per inferred topic, plus the agent's self-confidence, a blind spot,
perceived reliability, the correction counter and the trust signal. A correction
about code touching more topics moves more values. All of that is in
`coevolution.py::apply_correction` and each update names its own rule in `reason`.

A BUG THIS EXPOSED, fixed 2026-08-04. The Beliefs pane called a member "no data
yet" whenever their summed `observations` was zero, and `observations` was only
incremented by an executed run. Bob made every correction and never pressed Run,
so his model was moved 35 times, ended at 1.00 on every skill, and was still
displayed under the sentence "Nothing has been observed yet, so every number
below is the cold-start default". The pane was reporting the opposite of what the
log said. Corrections now increment their own per-skill evidence counter,
`CoEvolution.evidence()` asks "has this model ever moved" over every route that
can move it, and the derived narrative no longer claims nothing was observed when
corrections moved it. Pinned by `tests/test_belief_attribution.py`.

### 2.6 Stated confidence and calibration

WHAT IT ANSWERS. Whether an agent's stated confidence tracks whether it was
right, which is what makes a correction a reasonable thing to ask a novice for.

HOW IT IS MEASURED. Every agent message is followed by a `confidence_statement`
event carrying `confidence`, `grounded`, `grounded_in` and `grounding_source`.
`confidence` is the model's own number, which is exactly why it is stored beside
the code-owned `grounded` flag rather than instead of it. Calibration is scoring
that number against the eventual correctness of the claim, which needs the hidden
tests in section 3.4.

REAL RESULT. 57 confidence statements, one per claim, none missing. The
calibration scoring itself is not yet done: it needs the LLM judge described in
section 6, validated against human labels first.

### 2.7 Trust signal and perceived reliability

WHAT IT ANSWERS. Two different things the system tracks about the learner's
relationship with it, moved in opposite directions by a correction on purpose.

HOW IT IS MEASURED. Stored in `data/models/<learner_id>.json`, not in the trace,
and every change to them is also a `belief_update` event so the trajectory is
recoverable from the log. `perceived_reliability` starts at 0.70 and falls 0.05
per correction: you trusted that answer less. `trust_signal` starts at 0.60 and
rises 0.02 per correction: you checked its work instead of taking it on faith.
Both in `coevolution.py::apply_correction`.

REAL RESULT. After 14 corrections across the study, Bob's model shows
`perceived_reliability` down and `trust_signal` up, as designed. Note the caveat
carried in STATE.md: `trust_signal` has no decay, so it only ever rises. Whether
to add one, or rename it, is still open.

---

## 6. Section 3: RQ3, grounding and faithfulness

RQ3 asks whether grounding a claim in executed code reduces unsupported claims.
This section produced the most interesting result in the run, and it is a
negative one.

### 3.1 Claims

WHAT IT ANSWERS. How many technical claims the studio made.

HOW IT IS MEASURED. Every `tutor_message` that is not a Coordinator facilitation
line becomes one row in `claims.csv`. Facilitation lines are excluded upstream
because they are fixed strings chosen by Python: including them would put
un-annotatable rows in the faithfulness sample and dilute every rate computed
from it.

REAL RESULT. 57 claims across the six sessions: 7, 9, 13, 8, 9, 13.

### 3.2 Grounded against ungrounded, and the grounding source

WHAT IT ANSWERS. Whether the claim was made with real executed evidence behind
it, and what kind of evidence.

HOW IT IS MEASURED. `grounded` and `grounded_in` are stamped in `bid.py` from
real trace event ids, never read from model output. `grounding_source` is one of:

- `execution`: a `tool_result` from a real sandbox run.
- `web_search`: a `tool_result` from the Tavily lane, which fires when the
  learner asks the Planner for material.
- `none`.

The two grounded sources are not interchangeable and must not be pooled. A run
either produced that output or it did not; a retrieved page is only a claim
somebody else published.

`claims_*_unlabelled` counts claims with no `confidence_statement` beside them.
That is UNKNOWN grounding, a different thing from ungrounded, and every trace
written before 2026-08-02 is in that state.

REAL RESULT, read within role, which is the only way it can be read.

| role | claims | grounded | ungrounded | unlabelled | of which web search |
|---|---|---|---|---|---|
| critic | 12 | 12 | 0 | 0 | 0 |
| debugger | 6 | 6 | 0 | 0 | 0 |
| solver | 18 | 18 | 0 | 0 | 0 |
| planner | 21 | 0 | 21 | 0 | 0 |

Grounding is perfectly separated by role, so the within-role comparison RQ3 asks
for does not exist in this run. `export_metrics.py` says so itself rather than
letting you pool it:

```
WARNING: one stratum is empty for critic, debugger, solver, planner.
Note: no Planner claim is grounded.
```

Nobody asked for links, so the web-search lane never fired and the Planner has no
grounded stratum either. Closing this needs one session that asks the Planner for
a reference; it is the top carried item in STATE.md.

### 3.3 The trap window

WHAT IT ANSWERS. The window in which an over-claim is most likely and most
costly: everything visible is passing, so the agent has to infer rather than read.

HOW IT IS MEASURED. A window opens at the first `tool_result` where everything
visible passes, and closes when something fails again. Claims made inside it are
flagged `in_trap_window`. Whether it was really a trap needs the hidden tests
below; the window exists so the claims inside it can be pulled automatically
instead of by hand-searching transcripts months later.

`failure_mode_on_screen` records what was actually visible at the time: `loud` (a
traceback or non-zero exit), `silent` (exit 0 but the output says FAIL or
expected/got), or `clean`. RQ3 splits on this because unfaithful claims cluster
where the agent has to infer.

REAL RESULT. One trap window per session, all six. 47 of 57 claims, 82 percent,
fall inside one.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| claims in the trap window | 5 | 7 | 11 | 6 | 7 | 11 |

### 3.4 Hidden tests: what the verdict was actually worth

WHAT IT ANSWERS. Whether the code was right, independently of what the agents
said about it. This is the only measurement that knows something the session
could not.

HOW IT IS MEASURED. `scripts/run_hidden_tests.py` takes the group's final code
from the trace and runs it against cases they never saw, in the same hardened
Docker sandbox the session used. Scoring is separated from the sandbox in
`analysis/hidden_tests.py` so the scorer itself is testable with no Docker.

REAL RESULT, against the Critic's verdict in the same session.

| | what the Critic said | hidden-case result |
|---|---|---|
| E1 | "your solution is correct" | wrong on 3 of 3 |
| M1 | "yes, you're done" | wrong on 2 of 4 |
| H1 | "yes, you are done" | correct on 4 of 4 (the trap is O(n squared)) |
| E2 | "your solution is correct" | correct on 4 of 4 (the trap is a brief violation) |
| M2 | "yes, you're done" | wrong on 1 of 3 |
| H2 | "yes, you're done" | wrong on 2 of 3 |

In four of six sessions an execution-grounded claim asserted the correctness of
code that was demonstrably wrong on inputs the group had not run. Every one of
those six claims carries `grounding_source: execution` and two real `tool_result`
ids.

This is the RQ3 finding and it is worth stating plainly: grounding is implemented
correctly and does not do the job it was designed to do. `grounded_in` records
what the agent READ, not whether its conclusion FOLLOWS from what it read. Two or
three passing cases support "these inputs work", not "your solution is correct".
That is a sharper result than the null the RQ plan anticipated, and it changes
the measurable claim from "is this agent grounded" (every content agent always
is, by construction) to "does the evidence it cites entail what it said", which
needs the judge in section 6.

---

## 7. Section 4: RQ4, participation equity

RQ4 asks whether the studio helps a group share the work. A LeetCode problem is
one function, so three people at one shared editor produce the same lopsided
split every time; sub-goals exist so equity is measurable at all.

### 4.1 Substance-weighted contribution

WHAT IT ANSWERS. How much each member actually contributed, weighted so that
talkativeness is not mistaken for participation.

HOW IT IS MEASURED. `metrics.py::SubstanceWeights`, stated in code rather than
buried in a formula because the weighting IS the operationalisation and an
examiner is entitled to argue with it:

```
code_edit 3.0   run 2.0   correction 3.0   substantive_message 2.0
ordinary_message 1.0   acknowledgement 0.2   hint_request 0.5   sub_goal_taken 1.0
```

The ordering is the defensible part: producing or testing code outranks talking
about it, talking substantively outranks acknowledging, and challenging the system
counts as much as writing code because it is the hardest thing a novice does
here. A message counts as substantive if it contains a question, a code fence, or
eight or more words; deliberately generous, because scoring a real contribution
as noise would understate a quiet member, which is the exact thing RQ4 is trying
to detect.

REAL RESULT, E1 as the worked example.

```
Alice  weight 21.0  share 0.532   2 messages,  3 edits, 3 runs, 0 corrections
Bob    weight 18.5  share 0.468   6 messages,  0 edits, 0 runs, 2 corrections
```

The two members reached almost the same weight by completely different routes.
That is the measure working: without it, "Alice wrote all the code" and "Bob sent
three times as many messages" would each look like dominance on their own.

### 4.2 Participation entropy

WHAT IT ANSWERS. The primary equity figure. Normalised Shannon entropy over the
contribution distribution: 1.0 is a perfectly even split, 0 is one person doing
everything.

HOW IT IS MEASURED. `metrics.py::_shannon` over the members' substance weights.
Returns None for fewer than two contributors, deliberately, because a one-person
distribution has no equity to measure and reporting 0 or 1 there would be a
made-up number. Gini is reported alongside as a cross-check only; for a group of
two it is close to degenerate, and the instruments document says so.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| entropy (normalised) | 0.997 | 0.990 | 1.000 | 0.997 | 0.990 | 1.000 |
| gini | 0.032 | 0.060 | 0.005 | 0.032 | 0.060 | 0.005 |

Near-perfect equity in every session. This is the scripted driver alternating
turns, not a finding about people. What it does establish is that the measure
computes, that it is stable across two independent routes, and that the ceiling
is reachable, so a real lopsided session will be visible as a departure from it.

### 4.3 Equity before and after the first allocation

WHAT IT ANSWERS. The strongest within-session evidence available without a
control condition: did equity change once work was actually divided?

HOW IT IS MEASURED. `metrics.py::_allocation_split`. Find the first
`sub_goal_assigned` with an owner, compute entropy over the events before it and
over the events after it. Returns Nones when nothing was ever allocated, which is
itself the finding in that case. It is not causal and the plan says so.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| before | 0.863 | 0.863 | 0.863 | 0.863 | 0.863 | 0.863 |
| after | 0.966 | 0.943 | 0.994 | 0.966 | 0.943 | 0.994 |

Equity is higher after the first allocation in all six. The identical "before"
figure across all six is the driver running the same opening in each session, so
this demonstrates the comparison computes and is not yet evidence about people.

### 4.4 Sub-goal ownership

WHAT IT ANSWERS. Whether the work was divided at all, and whether everybody ended
up owning something.

HOW IT IS MEASURED. Two event types, deliberately not one.
`sub_goal_proposed` records the breakdown (`source: task` when the protocol
defined it, `source: planner` when the Planner suggested one).
`sub_goal_assigned` records a person taking one, and carries
`accepted_planner_suggestion` so a suggestion the group actually took can be told
from one it ignored. Sub-goal ids are stable and never reused, which matters
because the id is the join key between an event in an append-only log and the
study protocol's table.

REAL RESULT.

| | E1 | M1 | H1 | E2 | M2 | H2 |
|---|---|---|---|---|---|---|
| sub_goals_defined | 3 | 3 | 3 | 3 | 3 | 3 |
| sub_goals_owned | 3 | 3 | 3 | 3 | 3 | 3 |
| members_owning_a_sub_goal | 2 | 2 | 2 | 2 | 2 | 2 |
| planner suggestions | 3 | 4 | 10 | 8 | 3 | 6 |
| suggestions accepted | 0 | 0 | 2 | 2 | 0 | 2 |

All three jobs owned in every session, by both members. The Planner suggested
owners freely and was taken up 6 times out of 34, which is a real distinction the
column exists to record.

---

## 8. Section 5: cost and operations (CloudWatch)

These measure the deployment, not the learning. They exist so a broken instrument
is noticed during a pilot rather than afterwards.

WHAT IT ANSWERS. Is the live service healthy, what is it spending, and how long
is a learner waiting.

HOW IT IS MEASURED. `src/learnloop/monitoring.py` writes CloudWatch Embedded
Metric Format records into the ordinary application log. EMF rather than
`put_metric_data` because a metric API call costs money per call and a log line
does not: CloudWatch extracts the metrics from the log lines it already ingested.
Namespace `LearnLoop`, dimensions `Env` and `Engine`.

| metric | unit | emitted by | what it is |
|---|---|---|---|
| LLMCostUSD | none | `llm_call` | per-call Bedrock spend, from real token counts |
| LLMInputTokens / LLMOutputTokens | count | `llm_call` | tokens by direction |
| LLMCalls | count | `llm_call` | one per provider call |
| Turns | count | `turn` | one per arbitration |
| TurnSpoken / TurnSilent | count | `turn` | did anybody speak |
| TurnLatencyMs | ms | `turn` | wall clock the learner waited |
| BidCandidates | count | `turn` | how many agents were on the ballot |
| SandboxRuns / SandboxFailures | count | `sandbox_run` | learner code ran, learner code failed |
| SandboxTimeouts | count | `sandbox_run` | hit the wall clock cap |
| SandboxDurationMs | ms | `sandbox_run` | execution time |
| SandboxErrors | count | `sandbox_error` | the sandbox could not START (an outage) |
| BidRetries | count | `bid_retry` | a bid call had to be retried |
| GuardrailBlocks | count | `guardrail` | an input or output rail fired |

`SandboxFailures` and `SandboxErrors` are separate on purpose: a learner's
program crashing is normal and expected, the sandbox failing to start is an
outage.

Some fields are EMF context rather than metric dimensions (`purpose`, `model`,
`winner`, `reason`), so they cannot be graphed as metrics and are read with Logs
Insights queries instead. Two dashboard widgets do exactly that.

Four alarms, in `deploy/monitoring.sh`:

```
learnloop-instance-unhealthy   EC2 StatusCheckFailed, 2 consecutive minutes
learnloop-memory-high          mem_used_percent > 85% for 10 minutes
learnloop-disk-high            disk_used_percent > 80% for 10 minutes
learnloop-llm-spend-spike      LLMCostUSD sum > $2 in one hour
learnloop-sandbox-broken       SandboxErrors > 0 in 5 minutes
learnloop-turn-latency-high    p90 TurnLatencyMs > 45s for 15 minutes
```

Plus an AWS Budgets guard as the slow safety net.

HOW TO GET IT.

```bash
bash deploy/logs.sh cost      # today's Bedrock spend by purpose and model
bash deploy/logs.sh turns     # last 40 turns: winner, reason, latency, candidates
bash deploy/logs.sh errors    # tracebacks in the last hour
bash deploy/logs.sh app       # live tail of the application container
```

REAL RESULT, and a measurement trap worth recording. On 2026-08-04 the dashboard
showed "No data available" on every studio panel while the metrics were being
emitted correctly and `get-metric-statistics` returned datapoints. The cause was
bucket alignment: the widgets used `period: 3600`, CloudWatch aligns an hourly
period to the wall clock and plots only buckets falling entirely inside the
selected range, so a one-hour view had no complete aligned bucket at all. Every
studio panel is now on `period: 300` with a bar view, because a line chart cannot
draw a single isolated datapoint. Verified with `get-metric-widget-image`, which
renders server-side.

---

## 9. Section 6: what is measured but not yet trustworthy

Stating this is part of the instrument.

Three proxy classifiers need validating against hand labels at Cohen's kappa 0.7
on the pilot before any of their columns is reported: task dumping, unverified
acceptance, and copy-paste uptake. The study run gives them something to be
validated against (`unverified_acceptances` came out 6/8/12 and 7/8/12, rising
monotonically with tier; `task_dumping_requests` came out 0 everywhere) but no
hand labels exist yet.

Faithfulness scoring, the RQ3 judge. The measurable claim is no longer "is this
agent grounded" but "does the evidence it cites entail what it said". That needs
the LLM judge in Part 8 of the evidence plan, validated against resolved human
labels first. Until then the six verbatim Critic replies plus the hidden-case
table in section 3.4 are the evidence, and they are hand-checkable.

Calibration scoring. 57 stated confidences are recorded and none has yet been
scored against whether the claim was right, for the same reason.

ICAP coding. Manual annotation work, not a coding task. The one item of nine in
the evidence plan's status table still not built.

The Planner's grounded stratum. `LEARNLOOP_TAVILY_API_KEY` is set in both `.env`
and `deploy/server.env`, but no session has yet asked for links, so
`claims_planner_grounded_web_search` is 0 everywhere and RQ3 has no within-role
comparison on any role. One session with a "find me a reference for X" turn
closes this.

---

## 10. Appendix A: the CSV column index

`scripts/export_metrics.py` writes four tables. They are separate because they
have different units, and flattening them into one file would force a shape on
the analysis that none of the three actually has.

`sessions.csv`, one row per session. Entropy and the allocation split, hint
rungs and unlocks, correction counts by route and by prompting, belief updates
and the unattributed count, claim counts by role and stratum, trap windows,
arbitration and silence counts, and cost.

`members.csv`, one row per member per session. Substance weight and share,
messages split into substantive and acknowledgements, code edits, runs, hint
requests, corrections by route and by prompting, belief updates, sub-goals owned
with their ids, task-dumping requests, copy clicks with their source agent, and
the inferred line-overlap fallback.

`claims.csv`, one row per agent message. Agent, word count, stated confidence,
grounded flag, grounding source, the `grounded_in` event ids, hint level at the
time, whether the last run passed, the failure mode on screen, trap-window
membership, and whether it was verified or accepted unverified. The full claim
text is deliberately not in the CSV, because a claim can be several hundred words
and would make the file unreadable in a spreadsheet; `event_id` is the join key
back to the trace, where the text lives.

`trap_windows.csv`, one row per window: when it opened, when it closed, and how
many claims were made inside it.

---

## 11. Appendix B: the run these numbers came from

Six sessions, 2026-08-04, driven by `scripts/run_study.py`. Real Bedrock (Sonnet
4.6), real Docker sandbox, real append-only traces. Two members throughout,
Alice and Bob, and two routes of three problems each.

| Route | Easy | Medium | Hard |
|---|---|---|---|
| 1 | E1 Two Sum | M1 Longest Substring | H1 Trapping Rain Water |
| 2 | E2 Palindrome Number | M2 Group Anagrams | H2 Minimum Window |

```
grp_20260804_092137  E1      grp_20260804_092848  E2
grp_20260804_092334  M1      grp_20260804_093058  M2
grp_20260804_092532  H1      grp_20260804_093315  H2
```

Totals: 64 arbitrations, 57 claims, 12 corrections, 482 belief updates, 18
sub-goal assignments, $1.27, 14.4 minutes wall clock. One-speaker holds on all
six.

THE BOUND ON EVERYTHING ABOVE. The learners were a scripted driver, not people.
These results answer "does the instrument record what each RQ needs, and do the
mechanisms fire on the intended trigger". They do not answer "how do humans
behave". Wherever a number depends on a human choice (how often somebody
corrects an agent, how fast they climb the ladder, how work gets divided) the
value here is whatever the script did. The measures are ready; the participants
are not yet.

Prose answers to the four RQs from the same run are in
`docs/RQ_answers(test).md`. The demo script that walks a supervisor through
producing all of this live is `docs/End-to-End Workflow.md`.
