# Phase 5, Co-Evolutionary Mutual Modelling

**Goal (from the proposal):** "Three mutual models and the correction → belief-update loop."
**Done when:** "A learner correction produces a logged belief update with before/after,
linked to the correction."

This phase also shipped alongside a platform upgrade (auth + database + mail +
student profile) and a set of Phase-4 reforms (cost tracking, Debugger voice
variety, Solver example-only policy), all documented below because they landed
together and touch the same files.

---

## 1. Decisions (yours / flagged to you)

| Decision | Choice |
|---|---|
| Update rule | **Transparent heuristics**, clamped to [0,1], exactly what the proposal prescribes for now; a Bayesian rule is an extension, not a prerequisite. Every rule is one readable line in `coevolution.py`. Correction, negotiable-edit and self-report deltas are fixed constants; only the passive run-evidence step scales with `config.belief_step` and `config.belief_confidence_damping` (section 3). |
| Persistence | Mutual models live in **JSON per learner** (`data/models/<learner_id>.json`), *not* the DB, research artefacts (traces, costs, models) stay file-based and server-independent; the DB holds only accounts + the human-entered profile. |
| Scope of a model | **Per learner, across sessions** when signed in (`user_<id>`), per session when anonymous. This is the "durable beliefs that persist and co-evolve" memory layer from proposal §4.3. |
| Correction detection | Keyword markers (same philosophy as the orchestrator's intent lists) **plus** an explicit UI affordance ("⚡ challenge this" on every agent message) so detection never gates the mechanism. |
| Ablation | `LEARNLOOP_MUTUAL_MODELLING=false` turns the loop off completely (no reads, writes, or context injection), the pre-registered ON/OFF condition from SCOPE.md. |
| Skill areas | Fixed, coarse list: loops, conditionals, functions, data_structures, strings, io, debugging. Which ones a run EXERCISED comes from transparent keyword rules over the code (`infer_topics`); which one a FAILURE is blamed on is a separate question answered by `faults.localise_fault` (section 3.1a). `debugging` is in neither: it is behaviour, not a construct, and moves only on recovery and repeated-error evidence. |

## 2. The three models (`src/learnloop/coevolution.py`)

One JSON document per learner:

1. **`ai_model_of_learner`** (the OLM): per-skill `{level, confidence, observations}`
   triples, observed misconceptions, preferred scaffolding (hint level), engagement,
   and a learner-editable narrative (section 3, and MyProfile.md in full).
2. **`learner_model_of_ai`**: perceived reliability, correction count, blind
   spots, reconstructed from the learner's corrections.
3. **`ai_self_model`**: per-agent confidence + blind spots (what the studio
   exposes and tempers when corrected).

Plus a scalar **`trust_signal`**.

## 3. The correction → belief-update loop

```
learner contradicts the last speaker  (keywords OR the "challenge this" button)
  -> CORRECTION event      (actor=learner, refs -> the corrected tutor_message)
  -> transparent update rules fire:
       learner skill level +0.08 / confidence +0.05 in the involved topics
       corrected agent's self-confidence -0.10, blind spot recorded
       perceived reliability -0.05, corrections += 1
       trust +0.02 (being heard raises agency-trust)
  -> one BELIEF_UPDATE event PER CHANGE: {path, before, after, reason},
     caused_by -> the CORRECTION event id          <- the acceptance criterion
  -> models saved to data/models/<learner>.json
```

These five numbers are fixed constants in `apply_correction`, not derived from
config: a correction is the strongest single piece of evidence the loop gets, so
it moves the model by the same fixed amount every time, regardless of how
confident the model currently is.

Passive evidence also updates beliefs (each linked to its cause in the trace), and
here two config values do the scaling: `belief_step` (0.12) and
`belief_confidence_damping` (0.6), both in `config.py`. The effective step for one
observation is `belief_step * (1 - belief_confidence_damping * confidence)`, so a
skill the studio is unsure of moves close to a full step and one it has watched
many times moves about half as far. These replaced a hard-coded 0.04 on
2026-07-30: at 0.04 a skill needed roughly seven passing runs on the same topic to
cross the 0.55 "comfortable" threshold, so within a single session no belief ever
visibly changed and every learner's open model read identically (author report:
"the belief state is not updating ... it seems like a pre-written script").

- a **passing run** raises the involved skills' level by the damped step above,
  confidence by a flat +0.06, and increments each skill's `observations` counter
  (`caused_by` → the `tool_result`); engagement is set to "high";
- a **failing run** counts too, but only against the skills the failure is
  actually attributed to (section 3.1a), at half that step and confidence +0.04,
  so a learner who never succeeds is not indistinguishable from one who never
  tries. Skills the code exercised but the failure did not implicate keep their
  level and get confidence +0.02 and an `observations` increment: we watched them
  run, and the run said nothing about whether they were right;
- **3+ same-error runs** additionally nudge `debugging` down by a flat 0.03 and
  set engagement to "low"; a **red run followed by a green one** raises it by the
  damped step, which is the only positive evidence about debugging there is;
- a **hint escalation** records the preferred scaffolding level.

### 3.1a Fault localisation (added 2026-08-05)

Before this, a failing run docked every skill area found anywhere in the file. A
`two_sum` whose only defect was an off-by-one loop bound produced 21
`belief_update` events lowering all seven skills at once, including `strings`
(the code's only string was a `print` label) and `debugging` (absent from the
code). The cause was that one function answered two different questions: which
concepts the code EXERCISES, and which concept is AT FAULT.

`faults.localise_fault(script, stderr, timed_out=, learner_lines=)` answers the
second, deterministically and with no model call, so a belief update stays
reproducible from the log by `replay.py`. It reads the deepest traceback frame
that belongs to the learner's own script (never a stdlib frame, never the
outermost test call site) and maps the exception through a code-owned table:
`IndexError` → data_structures + loops, `KeyError` → data_structures,
`ZeroDivisionError` → conditionals, `UnboundLocalError`/`RecursionError` →
functions, and so on. `TypeError`, `ValueError` and `AttributeError` are resolved
from the message text because each covers too many distinct mistakes to share one
entry. A timeout is the one case with no stack to read and is blamed on loops.

Two properties matter more than the table's contents. First, several entries map
to NOTHING on purpose (`NameError`, `SyntaxError`, `AssertionError`): where the
honest answer is that the failure does not single out a tracked skill, no level
moves, and picking something anyway is how the original bug happened. Second, the
table is a documented prior rather than an analysis. It cannot see that line 4's
`IndexError` was caused by line 3's `range` bound; it encodes the claim that an
out-of-range index in intro Python is usually a loop bound, which a reader can
inspect and disagree with.

Every failing run emits one `fault_localised` trace event (`caused_by` the
`tool_result`, immediately before the belief updates it justifies) carrying the
exception, the line, the line's source, the concepts and the reason, so
traceback → blame → penalty reads as one chain. `analysis/metrics` reports
`faults_localised` and `faults_unlocalised`, which is how "how often is this
instrument guessing" gets answered from the log rather than asserted.

A fourth pathway seeds beliefs with no run and no correction: the first-run
questionnaire (`apply_self_report`) sets skill levels directly from stated
experience and per-topic self-ratings, but leaves each skill's `confidence` at its
0.2 cold-start value, so the first executed run still outweighs anything
self-reported. It is its own `SELF_REPORT` event type (`trace/event_types.py`),
not a `CORRECTION`, because the provenance differs: a correction is grounded in
something the learner did, a self-report is the learner asserting something before
any evidence exists. Every `belief_update` this causes carries
`source="self_report"` in its payload, so an analysis can split
derived-from-evidence beliefs from self-asserted ones. Full walkthrough of the
questionnaire: MyProfile.md section 5.

**Prompted vs spontaneous corrections** (`orchestration/facilitation.py`, added
2026-08-03): RQ2 needs a correction base rate, and novices do not reliably
correct a system that sounds confident. The Coordinator, a deterministic non-LLM
voice, occasionally invites the learner to challenge whichever claim just landed
if it carried no grounding (`bid.grounded_in` empty, whether the missing evidence
would have been a run or a search result). Config: `challenge_nudges` (on by
default), `challenge_nudge_every=4` turns between nudges, `challenge_nudge_max=2`
per session, capped low on purpose: past a few, a repeated invitation measures
compliance with the interface rather than disagreement. Every nudge is its own
`CHALLENGE_PROMPTED` event, so `analysis/metrics.py` can split
`corrections_prompted` from `corrections_spontaneous` (prompted only if a nudge
landed at most `PROMPTED_WINDOW`, 12, trace events earlier), and it reports
`belief_updates` per session as a plain count of `belief_update` events. The nudge
changes nothing about the update rules above, only how often a correction is
invited to happen. Tests: `tests/test_facilitation.py`.

**Beliefs change behaviour**: when mutual modelling is ON, content agents and the
Planner receive a compact `[LEARNER MODEL]` block in their curated context (skill
estimates, misconceptions, scaffolding preference, self-confidence guidance, and
the learner's own edited narrative when they have written one, marked as more
authoritative than the numeric estimates). The Motivator never receives it, its
content-blindness is untouched (a test asserts `learner_model ∉ motivator.context_keys`).
Each bid's `context_keys` now records whether the model was shown (this audit
field is also newly *actually populated*, previously it was silently empty on
every bid).

**Negotiable OLM**: on the profile page the learner can drag any skill slider, the level is accepted at face value, confidence resets to 0.4 ("we believe you,
but it's a self-report"), trust_signal rises +0.02, and the edit is logged like
any other update.

## 4. What was built (full file map for this drop)

```
src/learnloop/
├── coevolution.py            # NEW: three models, update rules, persistence, context block
├── costs.py                  # NEW: pricing table + per-call/per-session ledger (JSON + trace)
├── config.py                 # +auth/db/mail settings, +mutual_modelling, +costs/models dirs
├── orchestration/
│   ├── orchestrator.py       # correction detection/recording, belief-update emission,
│   │                         #   cost ledger emission, learner-model injection, recent-message state
│   ├── context.py            # conversation block (learner msg + own recent replies + voice style),
│   │                         #   learner-model block; Motivator untouched
│   └── state.py              # +recent_agent_messages on TurnState
├── agents/
│   ├── personas.py           # Solver: ANALOGOUS-EXAMPLE-ONLY policy; Debugger: 6 rotating voices
│   ├── solver_filter.py      # REFORMED: is_overcomplete (relaxed to 12 lines) +
│   │                         #   echoes_learner_code (same-def / line-overlap rejection)
│   └── bidder.py             # cost recording per call; solver echo guard; context_keys stamped
├── trace/event_types.py      # +llm_cost, +correction, +belief_update (promoted from reserved)
└── web/
    ├── db.py                 # NEW: SQLAlchemy models (User/AuthSession/EmailToken) + PG→SQLite fallback
    ├── security.py           # NEW: scrypt password hashing (stdlib), tokens
    ├── mail.py               # NEW: Resend API mailer + console fallback
    ├── app.py                # auth/profile/skill-edit/beliefs/correct routes; auth-gated session routes
    ├── session.py            # learner-bound CoEvolution per session; cost in snapshot
    └── static/               # auth screen, profile view (OLM sliders), Beliefs tab,
                              #   cost readout, challenge affordance.
                              #   NOTE: the "Neon Night" dark+vibrant theme and the
                              #   gradient logo described here were replaced on
                              #   2026-07-28 by a single light-blue palette with no
                              #   gradients anywhere, and a light/dark toggle was
                              #   added on 2026-07-30. See Phase-UI.md.
data/costs/<session>.json     # NEW: the per-session cost ledger
data/models/<learner>.json    # NEW: the mutual models
tests/ test_costs.py, test_coevolution.py (+ reformed test_solver_filter.py)  -> 71 pass
```

## 5. How to run / verify

> Environment setup (conda env, install, paths) is documented once in
> Phase-0.md. It is not repeated here.


```powershell
conda activate learnloop
cd "C:\Users\dhara\OneDrive\Desktop\Learnloop"
pip install -e ".[web]"           # adds sqlalchemy + psycopg
pytest                            # 71 offline tests, all green

python scripts/web.py             # http://127.0.0.1:8000
```

**Database**: if PostgreSQL is running at `LEARNLOOP_DATABASE_URL` it is used;
otherwise you'll see one warning and the app runs on SQLite (`data/learnloop.db`).
To set up Postgres later: create a `learnloop` database/user matching the URL in
`.env.example`, no migration step needed (tables auto-create).

**Mail**: set `LEARNLOOP_RESEND_API_KEY` (free at resend.com) to really send
verification emails; without it, the email body + link are printed to the server
console.

**Walk-through (all verified live):**
1. Open the app → the **sign-in screen**. Create an account → you're in; the
   verification email arrives (or prints to the console, click the link, the
   badge on *My profile* flips to "email verified ✓").
2. **Group session**: ask "where do I start?" → Planner speaks (turn-0 hard
   trigger). The inspector now shows a 💸 **cost line** (per-call detail + session
   total); the sidebar **spend** badge updates; `data/costs/<session>.json` holds
   the full ledger.
3. Click **⚡ challenge this** under any agent message, say what was wrong, send:
   a "correction recorded" divider + a "🧠 N beliefs updated" pill appear. The
   **Beliefs** tab shows the corrected agent's self-confidence dropped, the blind
   spot verbatim, and your correction count. The raw trace shows
   `correction` → N × `belief_update` with before/after and `caused_by` links.
4. **My profile**: the OLM sliders are live, drag one and the change is applied
   (level accepted, confidence reset) and persisted across sessions.
5. Run failing code 3+ times with the same error → engagement drops to "low",
   debugging skill nudges down, passively, from the trace. Then fix it: the next
   green run credits debugging back.
5a. Run code with one localised bug (e.g. an off-by-one list index) → the
   transcript shows a 🎯 line naming the exception, the line and the concepts,
   and ONLY those concepts lose level. Skills the code exercised correctly keep
   theirs; skills it never touched get no event at all.
6. Flip `LEARNLOOP_MUTUAL_MODELLING=false` and restart → the Beliefs tab reports
   the ablation condition; no model file is written; no `[LEARNER MODEL]` block
   reaches any agent (`context_keys` proves it per bid).

**Acceptance (proposal):** a learner correction produces logged `belief_update`
events with before/after state, causally linked (`caused_by`) to the `correction`
event, verified live and by `test_correction_is_first_class_and_linked`.

## 6. Design choices flagged / threats to validity

1. **Heuristic deltas are arbitrary constants** (+0.08, −0.10, …) for corrections,
   the negotiable edit and the self-report seed; only the passive run-evidence
   step is a tuned config value (`belief_step`, `belief_confidence_damping`,
   section 3). Defensible as "transparent starting rules" (the proposal
   explicitly blesses this), but say so in the write-up; sensitivity analysis or
   a Bayesian upgrade is future work.
2. **Correction detection is keyword-based**, paraphrased corrections are missed
   unless the learner uses the challenge button. The button is therefore the
   *primary* mechanism; keywords are a convenience. (Also: a learner correcting
   an agent *wrongly* still lowers the agent's confidence, the system takes
   corrections at face value. That is faithful to the negotiable-OLM literature,
   but worth a line in threats-to-validity.)
3. **Topic inference is coarse** (7 areas, keyword rules). Fine for the study's
   granularity; don't over-claim precision.
4. **Auth is research-grade**: scrypt-hashed passwords, HttpOnly cookies,
   verified-email flag, a token-based password reset flow (`/api/auth/forgot` +
   `/api/auth/reset`, single-use token, 2-hour expiry). Appropriate for a
   supervised study, not hardened for the open internet (no rate limiting).
5. **Trust signal is monotonically increasing.** Exactly two code paths write to
   it, `apply_correction` and `apply_learner_edit`, both `+0.02`, and nothing
   decreases it, so it reads as a rising engagement counter rather than a
   two-directional trust measure: a learner who engages heavily early and stops
   correcting later shows the same figure as one who engaged throughout. Treat it
   as a probe, not a validated construct; full discussion, including why it is
   named "trust" but measures engagement, is in MyProfile.md section 4.

**Post-drop review fixes (2026-07-02):**
- `bid.py`: the Phase-4 80-word draft cap counted every code token as a word and
  clipped legitimate Solver analogous examples mid-fence. Drafts containing a
  fenced code block now get a 200-word cap, and truncation always closes an open
  fence. (Prose-only drafts keep the 80-word cap.)
- `coevolution.py` + web layer: the profile page and each live session used to
  load their *own* copy of the mutual-model file, so a negotiable-OLM slider
  edit could be silently overwritten by a stale session save (and two
  concurrent sessions of one learner clobbered each other).
  `shared_coevolution()` now hands every writer in the process the same
  instance (`test_shared_instance_prevents_stale_clobber`).

## 7. Not in this phase

Guardrails/HITL pause shipped in Phase 6 (`docs/phases/Phase-6.md`). RQ1/RQ3/RQ4
engagement and equity metrics are now computed from the trace by
`src/learnloop/analysis/metrics.py` (participation entropy, task dumping,
unverified acceptance, grounded/ungrounded claims per role), reading the events
this phase emits rather than being part of this phase's own code. The
faithfulness judge and the LLM-arbitration variant remain seams:
`arbitration_mode` in `config.py` still only implements `"rule"`, not `"llm"`.

---

The full account of the profile page (avatars, the onboarding questionnaire, the
editable narrative, per-learner settings, session memory and session history) is
in MyProfile.md.
