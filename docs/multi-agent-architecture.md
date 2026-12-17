# LearnLoop: Multi-Agent Architecture, In Plain Terms

This document explains how the six-agent studio actually works: how each agent
gets triggered, how bids are scored, how the winner is picked, and why every
number in the system is set the way it is. It is written to be readable without
the code open, but every section names the file that implements it.

---

## 1. The cast, and who is *really* in charge

There are **six named agents**, but they are not six equal LLMs chatting with
each other. They fall into two very different kinds:

| Name | Kind | What it actually is |
|---|---|---|
| **Coordinator** | Supervisor / arbiter | **Not an LLM.** A deterministic Python function (`arbitrate()` in `orchestration/arbitrate.py`) plus the surrounding turn loop (`orchestration/orchestrator.py`). It never generates text of its own. |
| **Critic** | Worker (content) | An LLM *persona*: one system-prompt overlay on the shared Socratic prompt. |
| **Debugger** | Worker (content) | Same, persona overlay. |
| **Solver** | Worker (content) | Same, persona overlay, plus two mechanical output filters. |
| **Planner** | Worker (teacher-guide) | Persona with two lanes: in-depth CONCEPT teaching (generic snippets, never the learner's task code) and PLANNING (the track: ordered steps, who does what). |
| **Motivator** | Worker (morale) | Persona with a focused prompt, **always called in its own isolated LLM call**. |

Workers never talk to each other. Everything flows through the turn loop:
the workers *bid*, the Coordinator *arbitrates*, at most one voice reaches the
learner. That is the supervisor (hierarchical) topology from the proposal §4.2,
with hard routing replaced by bid-and-arbitrate.

### "So the supervisor is not the coordinator LLM agent?"

Correct, and this is the question the design most often raises, so to be
completely explicit:

- **The supervisor and the Coordinator are the same thing**, and that thing is
  *code, not a model*. `orchestrator.py` (the loop) + `arbitrate.py` (the
  decision rule) together *are* the Coordinator. When the trace shows an
  `arbitration_decision` event with `actor: "coordinator"`, that event was
  produced by deterministic Python.
- **The bid instructions in `bidder.py` are not the Coordinator's prompt.**
  They are the *workers'* prompt: `_BID_INSTRUCTION` tells each worker persona
  how to format its bid (`wants_to_speak`, `salience`, `confidence`, `draft`,
  `rationale`). The model fills in the bid form; it never sees, influences, or
  performs the arbitration itself.
- There is a config seam (`arbitration_mode: "rule" | "llm"`) so an
  **LLM-arbitration variant** could be swapped in behind the same function
  signature. See §6 for whether that would actually be better.
- **It does occasionally speak to the learner, but it never generates.** Since
  2026-08-03 (`orchestration/facilitation.py`) the Coordinator lands a short
  line, chosen by turn index from a small fixed set, when a turn ends in
  silence, and occasionally invites a challenge on an ungrounded claim (§8).
  Both cost zero LLM calls, and both are why `trace/verify.check_one_speaker`
  explicitly excludes the Coordinator's actor from the one-speaker count: it is
  not a sixth bidder, its lines are picked, not produced.

---

## 2. Anatomy of one turn

Every learner message triggers exactly this pipeline (`orchestrator.step()`):

```
learner_message
  1. log it to the trace (append-only JSONL)
  2. if the code changed, it was already run in the sandbox → tool_call/tool_result logged
  3. derive behavioural signals FROM THE TRACE (pure Python, no NLP, no LLM)
  4. eligibility(state)      → which agents are even allowed to bid (pure Python)
  5. curate(context)         → each eligible agent gets its own, minimal view
  6. bids                    → the ONLY LLM call(s) of the turn (batched by default)
  7. arbitrate(bids)         → deterministic scoring → ONE winner, or silence
  8. show the winner's draft → silence is a first-class, logged outcome (the
     Coordinator may still speak a short fixed line, §1)
```

Two invariants are enforced mechanically, not by prompting:
- **At most one speaker per turn**: arbitration returns one winner or none.
- **Every step is reconstructable**: bids, scores, eligibility tags, and the
  decision reason are all written to the trace with causal links.

---

## 3. Eligibility: "an ineligible agent is never invoked and costs nothing"

Eligibility is the **first gate** and it runs *before any LLM call*, in pure
Python (`orchestration/eligibility.py`). This is what makes the studio
**event-driven**: agents don't poll or listen; the *state of the world* either
switches them on or leaves them off. If an agent is ineligible this turn, it is
simply not included in the bid call, zero tokens, zero dollars, and the audit
trail records why (the `eligible` list on the decision event).

Here is each agent's trigger, exactly as formulated in Python:

| Agent | Eligible when (Python condition) | In plain terms |
|---|---|---|
| **Critic** | `code_changed and last_result is not None and last_result.ok` | You just wrote code and it *runs*. Working-but-maybe-flawed is the Critic's lane. Tagged **hard**: a passing run is a moment the learner is owed a response, so the speak floor must never turn success into silence. |
| **Debugger** | `last_result is not None and not last_result.ok` | The last run *really failed* (non-zero exit, stderr, or timeout). Tagged **hard**. |
| **Planner** | `turn_index == 0` (hard) `or bool(project_tag) or planning_intent or concept_intent or (turns_since_progress >= 3 and not failing)`; plus a hard `direct_ask`/`fallback` when nothing else is live | Turn 0, a "what next?"-type message, a stated learning goal / concept question ("explain functions", hard: a direct question is owed an answer), stagnation, a live group project (below), or the never-dead-silence fallback. Concept/direct-ask/project wins skip the approval gate (answers, not proposals). |
| **Motivator** | `signals.sustained_struggle and not on_cooldown and not explicit_request` where `sustained_struggle = same_error_streak >= 3 or edit_churn >= 5` | Strong, *sustained*, purely behavioural struggle, not within 4 turns of its last intervention, and never on a turn where the learner explicitly asked for content help (found live: "can you give me a hint" was once answered with cheerleading). |
| **Solver** | `solver_gate_open` (see below) | An *earned* or *last-resort* moment, never turn 0. |

The Solver's gate (`state.py::TurnState.solver_gate_open`) deserves spelling out
because it encodes the "earned scaffold" pedagogy, and it treats a hint request
and a solve request differently on purpose (author decision, 2026-07: the Solver
is the group's hint-giver, so asking for a hint should not have to be earned
twice, once by climbing the ladder to unlock the word "hint", and again to get
the gate to open):

```python
struggling  = consecutive_failing_runs >= 1 or turns_since_progress >= 2
earned      = explicit_request == "hint" or (
                  explicit_request == "solve" and (hint_level >= 1 or struggling))
last_resort = same_error_signature_streak >= 3
open        = (earned or last_resort) and turn_index != 0
```

So an explicit hint request always opens the gate (the graduated depth control
lives in the *allowed hint level* the Solver's persona is given, not in the gate
itself). A bare "solve" demand ("just give me the code") still needs real
engagement: at least one hint already taken, or visible struggle (a failing run,
or two turns with no progress). Failing both, the gate still opens as a
last resort once the same error has repeated for 3 runs in a row. Turn 0 is
always closed, whatever the signals say. The hint-scaled persona and the two
mechanical `solver_filter` guards (§8) are what stop an open gate from meaning a
full solution.

A second property, `solver_direct_unlocked`, decides whether those two
mechanical filters get lifted for the turn: once the hint ladder is at its top
rung (level 4) and the learner is still asking, or the same error has survived
5+ runs (`SOLVER_DIRECT_STREAK`), the Solver may give the actual fix instead of
another hint. Eligibility surfaces this as a `direct_answer` tag, and it is a
config toggle (`solver_direct_answer`, on by default) so it can be switched off
as a clean ablation.

Two design details worth noting:

- **Critic and Debugger are mutually exclusive by construction**: one needs
  `last_result.ok`, the other needs `not ok`. They can never compete for the
  same turn, which keeps the "one weakness at a time" pedagogy clean.
- **"hard" tags**: a real failing run (Debugger), a passing run (Critic), turn 0
  (Planner), and several of the triggers below (a concept question, a group
  project that has reached "agreed" or "revising", the never-dead-silence
  fallback) are all marked `hard`. A hard trigger means *the learner is owed a
  response if the agent actually bids to speak*, the speak floor is skipped
  for that candidate, see §5.

### Where the keyword lists fit in

`orchestrator.py` classifies the learner's message with three plain keyword
tuples, this is deliberately *not* an LLM classifier, so it is free,
deterministic, and auditable:

```python
_REQUEST_SOLVE = ("just tell", "give me the answer", "give me the code", "just give",
                  "solve it", "write it for me", "do it for me", "full solution", "full code")
_REQUEST_HINT  = ("hint", "i'm stuck", "im stuck", "help me")
_PLANNING      = ("what next", "whats next", "what's next", "where do i start", "where to start",
                  "how should i", "what should i do", "how do i approach", "how to start", "where do i begin")
```

What each list *does*:

- `_REQUEST_SOLVE` → sets `explicit_request = "solve"`. This feeds **only** the
  Solver's `earned` condition. Crucially, asking to be given the code does
  *not* open the Solver by itself, it only counts once a hint has actually
  been taken, or the learner is visibly struggling (a failing run, or two
  turns with no progress). This is the anti-"task-dumping" gate: the phrase
  that would make a normal assistant dump a solution is precisely the phrase
  that gets routed into the earned-scaffold check instead.
- `_REQUEST_HINT` → sets `explicit_request = "hint"`, which (turn 0 aside)
  opens the Solver's gate unconditionally: asking for a hint is a request the
  Solver exists to answer, not something that needs to be earned the way a
  bare solve request does (§3).
- `_PLANNING` → sets `planning_intent = True`, which makes the **Planner**
  eligible even mid-session (otherwise it only wakes on turn 0 or stagnation).

Limitations to be honest about in the dissertation: keyword matching is crude,
"could you maybe just give me the code pls" matches, but a clever paraphrase
("produce the final artefact for me") does not. That's an accepted trade-off:
the gate *behind* the keywords (hint level / effort / streak) is the real
control, so a missed phrase degrades gracefully to Socratic behaviour, never to
answer-dumping.

### Reservations, when eligibility hands the whole turn to one agent

Four conditions in `eligibility.py` skip the "several agents might bid" picture
above entirely and make ONE agent the turn's only candidate, with a `hard` tag
so arbitration's speak floor cannot silence it:

| Trigger | Reserved for | Why it needed its own lane |
|---|---|---|
| An explicit hint request, with the Solver's gate open | Solver | Without this, the Debugger (priority 90) outbid the Solver (80) on every hint turn during a failing run: the learner asked for a hint and got a diagnosis instead. |
| A verification question ("are we right?", "is that correct?") | Whoever spoke last (`state.last_speaker`) | The fallback lane only fires when nothing else is live, so on a passing-run turn the Critic would take it and talk about the code instead of answering the question that was actually asked. |
| Confusion ("I don't get it", "I'm lost") | Planner's teaching lane | "I don't get it" after a hint is a request for the concept behind the hint, not another hint; without this the Solver (80) kept winning and re-asking leading questions at an already-lost learner. |
| Withdrawal ("I don't want to do this", "I give up", "I'm useless at this") | Motivator | A group member's behavioural signals can all read zero (nobody has run anything yet in a project still being scoped) while they have just said, in words, that they want to stop. The engine cannot see that in the signals, only in what they typed. |

The four are checked in this order (hint, then verify, then confusion, then
withdrawal), and each backs off the moment the learner's message ALSO contains
an explicit hint or solve request, since that is a more specific ask than a
verdict, a concept lesson, or an exit. Withdrawal is the one lane where morale
outranks content, and it is built here, as "no content agent is a candidate",
rather than as an exception inside `arbitrate.py`'s content-beats-morale rule
(§5), which stays exactly as written. A dismissed agent is never resurrected by
a reservation: dismissal is applied after these checks and mutes the agent
regardless of what triggered it.

A **summon** (§8) works the same way as these four reservations, except for the
Solver: its earned gate cannot be bypassed by summoning, so summoning the
Solver is translated into an explicit solve request instead, and still has to
clear the gate above.

### The project lane

While a group project (`orchestration/project.py`) is being scoped or has just
been decided, `state.project_phase` gives the Planner a further, non-reserving
reason to be eligible: `eliciting`/`converging` add a `project_scoping` tag
(not hard, the Planner is interested but not owed the turn), and
`agreed`/`revising` add `project_assign`/`project_revise` and ARE hard, because
the group has finished deciding, or just changed its mind, and is waiting on
the plan. This is eligible, not reserved: a live Debugger (priority 90) still
wins a genuinely failing run over project admin, which is the right call, a
broken build is more urgent than who is doing what.

---

## 4. Bidding: one cheap call, structured output, nothing trusted

For all eligible agents except the Motivator, **one batched call** to the bid
model (Sonnet 4.6 by default) produces every bid as isolated JSON slots
(`bid_mode: "batched"`, ~1 call/turn). A `per_agent` mode exists as an ablation
(N independent calls, more independence, ~N× cost; the cost tracker makes this
trade-off measurable per call).

Worth being precise about which model that is, since it is also the model that
*drafts* every message: the bid call and the draft call are the same call,
whichever model answers the bid prompt writes the text that might become the
visible message. `bid_model` in `config.py` is `global.anthropic.claude-sonnet-4-6`
by default, and `bid_provider: "bid_model"` is the default provider, so Sonnet is
what speaks for the whole studio unless `bid_provider` is switched to
`"primary"`. The "primary" model (`config.model`,
`global.anthropic.claude-opus-4-6-v1` on the legacy Bedrock backend, falling
back to Sonnet 4.6 on any API error) is what the Condition-A baseline tutor
speaks with instead. Left at these defaults, Condition A (Opus) and Condition B
(Sonnet) would be speaking with different models, which would confound any
comparison between them. The deployed study server pins both `LEARNLOOP_MODEL`
and `LEARNLOOP_BID_MODEL` to the same Sonnet 4.6 (`deploy/deploy.sh`),
specifically so the two conditions differ only in orchestration, never in which
model is speaking. `winner_polish` (`config.py`, off by default) is a declared
flag for an optional extra Opus pass over the winning draft; nothing in the
current code reads it, so it has no effect either way.

The **Motivator always gets its own isolated call**, no matter the mode. Its
prompt contains *only* behavioural counters, no code, no output, no learner
text, so its content-blindness holds at the prompt level, not just by promise.
This is the isolation the proposal demands for the highest-risk agent: even a
jailbroken Motivator cannot leak or comment on content it never received.

Each bid slot the model returns is:

```json
{"wants_to_speak": bool, "salience": 0..1, "confidence": 0..1, "draft": "...", "rationale": "..."}
```

The Planner's slot may also carry one more key, `project_update` (group
sessions only): its proposed changes to the group's `ProjectState`
(`orchestration/project.py`), logged on the bid exactly as received. Nothing
acts on it directly, `ProjectState.apply()` re-validates every field before any
of it is stored, so what the model proposed and what was actually accepted are
both in the trace, as separate facts.

And here is the trust boundary (`bid.py::make_bid`): the fields a model could
game (`priority`, `risk`, `eligible`, `grounded_in`) are **never read from the
model**. They are stamped by the framework from static tables and from real
trace event ids. A model that emits `"risk": "low"` for the Motivator is simply
ignored. Malformed JSON becomes an inert abstain-bid; a crashed call becomes an
inert error-bid. One fault never takes down the turn.

`grounded_in` says WHETHER a claim rests on real evidence; a newer field on the
logged `confidence_statement` event, `grounding_source`, says WHICH KIND.
Content agents (Critic, Debugger, Solver) can only ever be grounded in
`execution`, a real sandbox run. The Planner is never execution-grounded, it
does not see the code or the run output (§7), but it CAN be grounded in
`web_search` when the learner asks for resources and the Planner's search lane
fires (`tools/websearch.py`, via Tavily): the retrieved page's `tool_result` id
is stamped onto its bid exactly like a run id is stamped onto the Debugger's.
`analysis/metrics.role_strata()` keeps grounded/ungrounded counts separate per
role for exactly this reason: RQ3 has to compare grounded against ungrounded
WITHIN a role, since the two grounded strata are not equally strong evidence, a
run either produced its output or it did not, while a retrieved page is only a
claim somebody else published.

### PRIORITY and RISK: why those numbers

```python
PRIORITY = {"debugger": 90, "solver": 80, "critic": 60, "planner": 40, "motivator": 20}
RISK     = {"motivator": "high", "solver": "high", "debugger": "low", "critic": "low", "planner": "low"}
```

These are **designer-set pedagogical constants**: set by you, never by the
model, and that is the point: they encode the *teaching policy*, which must be
stable, auditable, and defensible in the write-up, not something a stochastic
model re-decides each turn.

The PRIORITY ordering encodes **"who should win when several agents are all
legitimately triggered"**, from most to least urgent:

1. **Debugger 90**: a real failing run is the most urgent, most grounded
   teachable moment. Evidence quality is highest (an actual traceback), and the
   learner is blocked *right now*.
2. **Solver 80**: when its strict gate is open at all, the learner has already
   earned/exhausted their way there; making them wait longer is punitive. High
   priority *conditional on a very restrictive gate*.
3. **Critic 60**: valuable but never urgent: working code stays working; the
   weakness can be raised this turn or next.
4. **Planner 40**: orientation matters, but content beats process whenever
   both are on the table.
5. **Motivator 20**: morale support must never outrank substance; it wins only
   when nothing content-bearing is live (and even then, see the hard drop rule).

The RISK labels encode **potential for pedagogical/ethical harm, not
probability of being wrong**:

- **Motivator: high**, misreading productive frustration as distress is the
  project's principal ethical exposure (proposal §4.7). Emotional intervention
  at the wrong moment is worse than silence.
- **Solver: high**, the one agent whose failure mode is the failure mode of
  the whole project: giving answers. Hence high risk *plus* the eligibility
  gate *plus* two mechanical output filters.
- **Debugger / Critic / Planner: low**, their worst case is an unhelpful
  question, which is cheap.

Importantly, after the adversarial review, **risk is *not* subtracted from the
score** (an earlier draft did that and made the Motivator *mathematically mute*:
its maximum possible score fell below the speak threshold, so it could never
speak at all). Risk now only breaks ties (lower risk wins a tie), safety comes
from eligibility, the hard content-over-morale drop, and the cooldown instead.

---

## 5. Arbitration: priority-dominant scoring, fully deterministic

`arbitrate.py`, no LLM, no randomness, every candidate's breakdown logged.

**The score:**

```
score = 0.5 · (priority / 100) + 0.3 · salience + 0.2 · confidence
```

This is what **"priority-dominant"** means: the designer-set priority carries
half the weight, so the *role hierarchy dominates* the self-reported numbers.
Concretely, a Debugger bidding with mediocre self-reports
(0.5·0.9 + 0.3·0.5 + 0.2·0.5 = **0.70**) still beats a Planner bidding with
*perfect* self-reports (0.5·0.4 + 0.3·1.0 + 0.2·1.0 = **0.70**: a dead tie,
which the tie-breaker then gives to the higher-priority Debugger). Why design
it this way? Because `salience` and `confidence` are **model self-reports**,
the least trustworthy numbers in the system (a threat-to-validity noted in
Phase-4.md). The weighting deliberately caps how much self-hype can move the
outcome, while still letting it order agents *within* the same priority band.

**The full decision procedure, in order:**

1. **Drop the inert**: error bids and abstentions (`wants_to_speak: false`).
2. **Hard rule, content beats morale**: if *any* content agent (Critic,
   Debugger, Solver) is live, the Motivator is unconditionally dropped
   (`content_over_morale`). This is a guarantee, not a weighting: morale can
   never outrank substance, whatever the numbers say.
3. **Grounding demotion**: a content agent bidding *without* fresh run evidence
   (`grounded_in` empty) has its score halved (`ungrounded_demoted`), demoted,
   not dropped, so an ungrounded-but-only voice can still answer. This rule only
   ever applies to Critic/Debugger/Solver; the Planner's bid is never demoted
   for lacking grounding, whichever kind backs it (§4).
4. **Score and rank** with the formula above; ties break by
   priority → lower risk → confidence.
5. **Speak floor (0.45)**: if the best score is below the threshold, the studio
   chooses **silence**: logged as a first-class outcome with the reason.
6. **The hard-event exception**: if the best score is still below the floor,
   the arbiter looks among the live candidates for any carrying a `hard` tag
   (a real failing run, turn 0, a concept question, and the other triggers in
   §3) and lets the best-scoring one of those speak anyway, even if several
   hard-tagged candidates were floored together. Only when none of the live
   candidates are hard does the turn fall through to silence. The learner is
   always answered when an answer is owed, silence is a pedagogy choice, not
   a failure to respond.

Every candidate's `{score, reason, dropped, breakdown}` plus the weights,
threshold, eligible list, and LLM call count are written into the
`arbitration_decision` trace event, this is what the UI's glass-box inspector
renders, and what makes any speaker selection reconstructable offline.

---

## 6. Rule-based vs LLM arbitration: would an LLM be better?

The seam exists (`arbitration_mode: "llm"` is reserved), so this is a genuine
design choice, and a good dissertation discussion point. The honest comparison:

| | Rule-based (current) | LLM arbitration |
|---|---|---|
| Determinism / reproducibility | Same bids → same winner, forever. Replayable from the trace. | Stochastic; needs seeds/temperature caveats, still not exactly replayable. |
| Explainability (project claim C2) | The *complete* explanation is logged: weights, breakdowns, reasons. | You get a rationale *text*, which is a self-report, not a mechanism. Post-hoc LLM rationales are known to be unfaithful. |
| Safety guarantees | "One speaker", "content over morale", "Motivator cooldown" are *provable* properties of the code. | Every guarantee becomes a prompt request; an LLM arbiter can be argued out of its instructions. |
| Cost & latency | Free, instant. | +1 LLM call per turn (~+50–100 % of turn cost in batched mode). |
| Nuance | Blind to content: judges the *bid form*, not the draft's actual quality. | Could read the drafts and pick the genuinely most helpful one; could catch a high-priority agent bidding with a bad draft. |
| Gameability | Model self-reports are capped at 50 % influence. | The arbiter itself becomes promptable/injectable via draft content. |

**Verdict for this project:** rule-based is the right default, and not just for
budget. The dissertation's central claims are *auditability and explainability*
(§4.2: "auditable speaker selection is essential to the explainability claim").
A deterministic arbiter makes those claims *by construction*; an LLM arbiter
would reduce them to "the model said so". The scientifically interesting move
is to keep the rule-based arbiter as the system, and (if time allows) run the
LLM variant as an **ablation condition**: measure agreement between the two
arbiters on real traces, and inspect the disagreements, that is a publishable
analysis, whereas simply shipping an LLM arbiter is just a costlier black box.

---

## 7. The Motivator's isolation: what it sees vs everyone else

Context curation (`orchestration/context.py`) is per-agent and deliberately
unequal, proposal §4.3 makes "what each agent sees" an explicit, auditable
orchestration decision (each bid carries `context_keys` recording exactly which
slices it was shown):

| Agent | Sees | Does NOT see |
|---|---|---|
| Critic / Debugger / Solver | Task, full current code, **verified run output** (or, for interactive code, the per-case agentic-test report, §8), hint level, the recent dialogue both sides (`transcript`, capped at 14 turns), their own recent replies | Other agents' bids/drafts |
| Planner | Task, coarse status (code present? passing/failing? hint level), who has spoken, the recent dialogue both sides (`transcript`), its own recent replies (anti-repetition), the learner model, and, for a group project, the durable `ProjectState` and any retrieved web-search results | The code file itself, run output |
| Motivator | **Five integers.** `consecutive_failing_runs, same_error_streak, edit_churn, runs_this_session, turns_since_progress`, plus at most one plain yes/no line (an explicit summon, a spoken withdrawal, or a silence-rescue call, never their actual words) | *Everything else* (code, output, learner text, task, other agents) |

The Motivator's isolation is enforced **four separate ways**, so it doesn't
depend on any single mechanism holding:

1. **By data type**: its context is rendered from numeric counters only; there
   is no code path that could put a code token into it (a unit test asserts no
   code/task tokens appear in its rendered context).
2. **By call isolation**: it always runs as its **own LLM call**, even in
   batched mode. In one shared call, the model generating the Motivator's slot
   would "see" the other agents' contexts sitting in the same prompt; isolation
   at the call level closes that leak.
3. **By trigger design**: it fires on *behavioural* signals (same-error streak,
   edit churn), never on text-inferred emotion. And the streak logic is
   specifically `same_error_signature_streak`, not raw failure count: a learner
   whose *errors keep changing* is making progress (red/green iteration) and
   must not be misread as distressed.
4. **By boolean-only exceptions**: three moments need the Motivator to know
   something happened without knowing what was said: an explicit summon, the
   learner announcing they want to stop (`disengaged_intent`, the withdrawal
   reservation, §3), and a silence-rescue call (§8). Each reaches the
   Motivator's context as ONE fixed line of instruction, never as the learner's
   actual words, so the isolation holds even on the turn it matters most.

Plus the arbitration-side guarantees: hard-dropped whenever content is live,
and a 4-turn cooldown after it speaks, which an explicit summon or a spoken
withdrawal both bypass on purpose (a deliberate opt-in, not an inferred
struggle, does not need to wait its turn). Cost-wise, its isolated call is the
one extra call per eligible turn (~400 max tokens, a few tenths of a cent on
Sonnet), and the cost ledger records it as its own `motivator_bid` entry so the
price of the firewall is visible per session.

---

## 8. Guardrails beyond arbitration

Since Phase 6 the turn runs as an explicit **LangGraph state machine**
(`orchestration/graph.py`): the same deterministic nodes, now with
checkpointing and `interrupt()`, which adds three learner-facing controls:

- **Input rails** (`guardrails/rails.py`), deterministic pattern rails screen
  every learner message BEFORE any LLM call (injection / unsafe / wellbeing /
  off-task). A blocked turn costs zero tokens; the learner gets a fixed
  Facilitator redirect and the trace records `input_blocked:<rule>`.
- **Output rails**: the winning draft is scanned for internal-scaffolding
  leaks and toxicity before it lands; a tripped draft is suppressed with a
  logged `output_rail:<rule>` guardrail event.
- **HITL gates**: a winning Planner proposal pauses (`hitl_pause` →
  `interrupt()`) for the learner's accept/override (`hitl_resume`); the learner
  can also **summon** an agent (it becomes the turn's only eligible bidder,
  hard-tagged, except the Solver, whose earned gate cannot be bypassed) or
  **dismiss** one for `dismiss_turns` turns (muted even against hard triggers,
  learner agency wins, and the trace records it).

- **Solver output filters** (`agents/solver_filter.py`), prompt instructions
  are not trusted. Mechanically, before arbitration ever sees a Solver draft:
  `is_overcomplete` rejects program dumps, and `echoes_learner_code` rejects
  any code that redefines a function from the learner's file or overlaps their
  code lines, so the Solver can only ever show a *small analogous example*,
  never the learner's own corrected code (even one corrected line per call
  would let a determined learner farm the full solution across calls).
  Honest limitation for the write-up: `is_overcomplete` only fires on blocks
  that look like a whole *program* (>12 lines containing both `def` and
  `return`), so a long top-level script with no function definition would slip
  past this particular guard, the persona prompt and the echo guard are the
  remaining defences on that path.
- **Solver direct-answer unlock** (`state.py::solver_direct_unlocked`, config
  `solver_direct_answer`): once the hint ladder is exhausted (level 4, and the
  learner is still asking) or the same error signature has survived 5+ runs,
  eligibility adds a `direct_answer` tag that lifts both filters above for that
  turn only. A learner who has genuinely tried and is still stuck gets the fix,
  not a sixth riddle; everything short of that stays hint-only, and the toggle
  is a clean ablation.
- **Draft length cap** (`orchestration/bid.py`): every bid draft is truncated
  at 160 whitespace-words of prose (700 for the Planner, whose concept
  explanations run long); a draft carrying a fenced code example (the Solver's
  analogous example) gets a higher 280-word cap. Truncation cuts at the
  character position of the last word kept rather than re-joining words with
  spaces, so formatting and newlines survive, and it never leaves a code fence
  open.
- **Coordinator facilitation** (`orchestration/facilitation.py`, config
  `coordinator_facilitation` / `challenge_nudges`): a silent turn still lands
  one short line, picked deterministically by turn index from a small fixed
  set, so the learner reads what to try next instead of a bare notice that the
  studio said nothing; the logged decision is unchanged, `arbitration_decision`
  still carries `winner: null`. Separately, the Coordinator occasionally
  invites the learner to challenge an ungrounded claim (spaced by
  `challenge_nudge_every` turns, capped at `challenge_nudge_max` per session,
  never on a claim that is already grounded or once the learner is correcting
  unprompted); every nudge is its own `challenge_prompted` event, so a prompted
  correction is never counted as a spontaneous one.
- **Silence rescue** (`orchestrator._rescue_silence`, config `silence_rescue`):
  when every bid abstains or is floored, the Motivator is invoked once more,
  outside the normal scoring, as a rescue voice, so an invited studio never
  answers with nothing. It respects a dismissal and never fires twice on the
  Motivator's own account; the resulting decision is logged with reason
  `silence_rescue` so it stays distinguishable from an ordinary win or an
  ordinary silence.
- **The agentic test terminal** (`execution/harness.py`, config
  `agentic_tests`): a sandbox that pipes code in on stdin cannot run a program
  that calls `input()`. When the code reads input, the harness asks the bid
  model for a handful of stdin fixtures (`agentic_test_cases`, 4 by default),
  runs the program once per fixture in the same hardened sandbox, and gives
  the agents a per-case report instead of a bare `EOFError`. A case counts as
  failed only on hard evidence (a non-zero exit or a timeout), never on the
  model's own guess at what should happen, and the fixtures land in the trace
  so any case an agent cites is reproducible. If fixture generation fails, a
  fixed fallback set is used instead, so this path never depends on a model
  being reachable.
- **Multi-language sandboxing** (`execution/sandbox.py`, config `language`):
  a session runs Python, Java, C or R, each in its own hardened,
  network-disabled Docker recipe (memory/CPU/pids limits, read-only root
  filesystem, capabilities dropped, non-root user), not just Python with a
  different interpreter flag. Switching language mid-session drops any run
  evidence the agents were grounded in, the same rule editing code follows.
- **Budget kill-switch**: `max_session_llm_calls` (400) is enforced both as a
  pre-turn gate *and* as a per-call ceiling inside the bidder, so not even the
  Motivator's second call can overshoot. Overflow → forced silence + a logged
  `guardrail_trigger`.
- **Step cap** (`step_cap: 8`) guarantees termination of any internal loop.
- **Stale-evidence flush**: editing code without re-running clears the last
  run result and evidence ids, so no agent can be grounded in output that does
  not correspond to the code being shown.
- **Cost ledger**: every LLM call is priced from its real token usage and
  persisted to `data/costs/<session>.json` and to `llm_cost` trace events
  (per-call, per-turn, per-session), so budget claims in the write-up are
  backed by an audit trail, not estimates.

---

## 9. File map (where to look for each claim)

```
src/learnloop/orchestration/
├── orchestrator.py   # the supervisor loop = the Coordinator's "body" (graph nodes)
├── graph.py          # Phase 6: the turn as a LangGraph state machine (HITL pauses)
├── eligibility.py    # event-driven triggers (pure Python, pre-LLM) + reservations/summon/dismiss
├── arbitrate.py      # the Coordinator's decision rule (deterministic)
├── bid.py            # bid schema + framework stamping (PRIORITY/RISK tables)
├── context.py        # per-agent curation; Motivator content-blind by type
├── signals.py        # behavioural signals from the trace (no NLP)
├── state.py          # TurnState (incl. the Solver gate), OrchestratorState
├── facilitation.py   # the Coordinator's own scripted lines (silence stand-in, challenge nudges)
└── project.py        # group projects: the Planner's durable ProjectState
src/learnloop/agents/
├── personas.py       # the five worker personas + Debugger voice rotation
├── bidder.py         # batched / per-agent bid calls; Motivator isolation; cost hooks
└── solver_filter.py  # mechanical Solver guards (example-only policy)
src/learnloop/execution/
├── sandbox.py         # DockerSandbox; LANGUAGES table (python/java/c/r), each its own recipe
└── harness.py         # the agentic test terminal: stdin fixtures for interactive code
src/learnloop/tools/websearch.py   # the Planner's web-search lane (Tavily); grounds a claim in a tool_result
src/learnloop/analysis/metrics.py  # role_strata(): grounded/ungrounded counts per role (RQ3)
src/learnloop/guardrails/rails.py  # Phase 6: deterministic input/output rails
src/learnloop/costs.py         # pricing table + per-call/session ledger
data/costs/<session>.json      # the persisted cost ledger
data/traces/<session>.jsonl    # the append-only trace every claim replays from
data/projects/<group>.json     # the persisted ProjectState per group
```
