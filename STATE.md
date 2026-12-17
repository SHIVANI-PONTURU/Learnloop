# STATE.md

## Resume Here

Iteration 22 (2026-08-12) is the jump from iteration 21's six-session pilot
analysis to the full 15-session study corpus (10 groups, 26 participants,
7,043 events, confirmed by direct count against `data/traces_study/
*.jsonl`). The traces live at `Testing Data/` (source) and are staged into
`data/traces_study/` for analysis runs. This session built the full
quantitative pipeline (`src/learnloop/analysis/study.py`, `stats.py`,
`results.py`, `hidden_tests_study.py`), the qualitative pipeline
(`human_annotation.py`, `corrections.py`), the participant instruments
that were never actually administered to real participants
(`instruments.py`, `docs/Synthetic-Data/`), and the dissertation report as
an Overleaf project at `docs/Report/`.

Four bugs were found and fixed in `metrics.py`/`faithfulness.py` while
building this pipeline: sub-goal acceptance was reading 18% instead of 75%
because it counted every re-emitted `sub_goal_proposed` event (188 of them)
instead of proposal-to-allocation pairs; sub-goal ownership read 43/42
because a reassignment counted toward both the old and new owner;
`faithfulness.cohens_kappa` silently returned `None` for the ICAP and
correction-episode label sets because it was hard-coded to the faithfulness
judge's four categories, fixed by adding a label-set-agnostic `stats.kappa`
and `scripts/reliability_report.py`; and the instrument generator was
quoting `hidden: true` learner digest messages instead of a participant's
own words. Full root cause / fix / verification for each is in iteration 22
below.

Headline results (all recomputed this session against the 15-trace corpus,
full detail in `docs/Results/Test Results/RQ-Results.md`): one-speaker
invariant held in all 326 arbitrated turns; reliability kappa 0.742-0.966
across eight instruments, all above the 0.70 gate; RQ1 ladder deepens with
task difficulty (mean deepest rung 1.25/2.25/3.43 easy/medium/hard),
engagement-transfer correlation null (r=0.105); RQ2 45 correction episodes
against a plan-predicted 0-2, studio concession rate +36.7 points higher
when the learner cites evidence; RQ3 the central negative result, within
the only role with both grounding strata (Planner) grounding makes no
measurable difference (+1.4 points, CI crosses zero), the pooled -54.3
point figure is entirely role composition, not a grounding effect,
architecturally untestable further without an ablation; RQ4 entropy 0.953
over all 15 sessions, and the before/after-allocation change is a null
(+0.073, CI [-0.009, 0.165], crosses zero, and concentrated in the sessions
that started furthest below the ceiling); hidden tests mean 0.690, four
real functional bugs found in submitted code (G4-H5, G5-H6, G6-H7, G8-M5).

SUPERSEDED, 2026-08-12 (iteration 23): the corpus is no longer partitioned.
The `cohort` field, `NATURALISTIC`/`WALKTHROUGH` and every naturalistic-only
figure were removed from `analysis/study.py`, `analysis/results.py` and the
scripts; all 15 sessions are direct sessions and every figure is computed
over all of them. Iteration-log entries below that describe the two-cohort
framing are the record of what was true at the time and were not rewritten.

Full detail, every number's provenance, and the design decisions (pooled-
plus-sensitivity framing, the Form B transition model, temperature 0.8 for
instrument generation, the T3 trust-item exclusion) are in iteration 22
below. Iterations 0 through 21 (the engine build, the AWS deployment, every
UI/behaviour fix, and the original six-session pilot analysis) are
unchanged and are not re-summarised here; read them in the Iteration Log
below, oldest first.

Next recommended task, in order:

1. NEW. Get access to a LaTeX toolchain (or use Overleaf directly) and
 compile `docs/Report/main.tex`. Page count is still only estimated,
 never compiled on this machine. The iteration-23 estimate is 19.8
 pages against the 20-page limit, from a line-based model (measure the
 rendered characters per paragraph at 102 chars/line, 51 lines/page,
 plus a per-float and per-heading allowance) calibrated so the
 pre-expansion draft reads 16.0 pages. A cut-list AND a restore-list
 sit at the top of `main.tex` in case the real compile runs over or
 well under.
2. NEW. Fill the placeholder student ID and guessed author name on the
 title page of `docs/Report/main.tex`.
3. NEW. The RQ3 ablation (content agents allowed to bid without run
 evidence on a controlled subset of turns, so the Planner is no longer
 the only role with claims in both grounding strata) is the single
 highest-value next experiment; the `grounding_source` config toggle
 already exists in the engine, this is a data-collection task.
4. NEW. Hidden tests this session ran under `LEARNLOOP_SANDBOX=subprocess`
 because Docker Desktop was not running; re-run under Docker if the
 sandbox/isolation distinction matters for how those numbers get
 reported.
5. NEW. Reconcile the old six-session `docs/Results/RQ_Answers.md`
 (iteration 20/21) against the new fifteen-session `docs/Results/Test
 Results/RQ-Results.md` (iteration 22): decide whether the old file
 should be deleted, marked superseded, or kept as a documented
 pilot-vs-main-study comparison.
6. Decide whether `matplotlib` and `python-pptx` (both pip-installed into
 the conda env across sessions, neither declared) become permanent,
 documented dependencies in `pyproject.toml`/`requirements.txt`; this is
 now two sessions' worth of the same open item.
7. Carried from iteration 21, still untouched: add the four required
 screenshots (two more optional) into slides 15 to 18 of `Dissertation
 ppt.pptx`, then delete each slide's drop-zone placeholder. Exact source
 file, line range and crop guidance is in `docs/Results/Results-
 Slides.md` section 3.
8. Carried from iteration 20/21, still untouched: revise the
 `withholds_solution` codebook (coder kappa 0.638, below the evidence
 plan's 0.7 threshold); fill `data/export_study/coding_probes.csv` and
 `coding_rationales.csv` (still empty, six-session pilot artefacts,
 likely superseded by this session's `human_annotation.py` pipeline but
 not explicitly reconciled).
9. Carried forward, unchanged, not touched this session (full detail in
 iterations 17 through 21 below): the working tree is still uncommitted
 since `abfecbb`; redeploy from a non-home network needs
 `deploy/ssm-deploy.sh`, not `deploy.sh`; `LEARNLOOP_RESEND_API_KEY`
 still unset on the server; `docker/` still untracked in git; 2 AWS
 console steps outstanding (cost allocation tags, IAM user); the
 multi-user pilot and Phase 9 have not started; `winner_polish` is
 declared and does nothing; documentation debt across `CLAUDE.md`,
 `Phase-UI.md`, `groupchat.md` and `deployment.md` continues to widen
 and is not cleared (see section 8 below).

Branch / environment: main branch, working tree at
C:\Users\dhara\OneDrive\Desktop\Learnloop (flat layout, local machine). Not
committed since `abfecbb`; `git status` this session shows dozens of new
untracked paths on top of iteration 21's list, most significantly
`Testing Data/` (15 group transcripts/traces), `docs/` (now containing
`Results/`, `Synthetic-Data/`, `Report/`, `phases/`), and
`src/learnloop/analysis/` (the whole analysis package). `data/` is
gitignored wholesale so `data/traces_study/` does not add to the tracked
count. conda env "learnloop" at `S:\Anaconda\envs\learnloop`, confirmed this
session to have `matplotlib` 3.11.1 installed (not yet declared in
`pyproject.toml`/`requirements.txt`, grep confirms zero hits, same open
item as `python-pptx` from iteration 21). Live deployment (unchanged, not
touched this session): EC2 instance i-0771a251f39be25a5 (us-east-1,
t3.small), Elastic IP 3.216.241.208, live at https://learnloopstudio.com.
Full deployment detail in `docs/phases/deployment.md`.

Open blockers: none for continuing the analysis or report work. The LaTeX
compile is the one item next session cannot verify without either
installing a toolchain or using Overleaf directly, since this machine has
none. Operationally, unchanged from iteration 20/21:
`LEARNLOOP_RESEND_API_KEY` still not set on the server; whether the live
site is reachable from a personal device on university wifi is still
unconfirmed; 2 AWS console steps outstanding.

Test suite: `pytest` re-run this session under the conda env, 561 passed,
unchanged from iteration 19/20/21's last-confirmed count. No engine code
(`orchestration/`, `execution/`, `web/`) was touched this session; the new
`analysis/` modules are exercised by the analysis scripts and by
`reliability_report.py`, not by new pytest cases.

Still open, deliberately, unchanged for several iterations: `winner_polish`
is declared in `config.py` and implemented nowhere; the group chat UI has
no summon/mute chips although the engine supports them; the `_LEARNING`
keyword list still matches a bare "understand".

Last updated: iteration 22, 2026-08-12.

---

## 1. What this project is

LearnLoop is an MSc dissertation artefact (University of Exeter): a multi-agent Socratic coding studio for introductory Python. Six role-differentiated agents (Critic, Debugger, Solver, Planner, Motivator, plus a non-LLM deterministic Coordinator) guide learners with questions and graduated hints instead of handing out answers. Agents speak only when they add value, at most one per turn (often none), every technical claim is grounded in actually-executed code, and every decision is written to an append-only trace log.

It is also a research instrument. Two conditions share the same model and prompts: Condition A is a single answer-giving Socratic tutor baseline (`engine=baseline`), Condition B is the full six-agent studio (`engine=studio`). The research questions are RQ1 pedagogy and over-reliance (Socratic studio vs baseline), RQ2 co-evolution (do mutual learner/AI models improve outcomes, this is explicitly a hypothesis, gated by an on/off ablation), RQ3 verifiability (tool-grounded claims plus a faithfulness judge), and RQ4 participation equity in group settings (optional / secondary). The pre-registered primary outcome is knowledge transfer. Budget is about $100 on the author's AWS Bedrock account.

On top of the six-agent core, a feature wave has been added for the group-chat condition and general usability: group chat sessions, career guidance, multi-language sandboxes (Python/Java/C/R), cross-session memory, chat history, and a settings/themes page. `WORKDONE.md` was the project's memory file through 2026-07-07; this file (STATE.md) replaces it as of 2026-07-13 and carries forward everything in it that a future session needs. The per-phase `Phase-i.md` docs, `multi-agent-architecture.md`, and `groupchat.md` remain the detailed references for their respective areas.

---

## 2. Environment on this machine (important: differs from older docs)

The old docs (`WORKDONE.md`, `Phase-i.md`) were written on a different laptop and reference a nested path `…\Multi-Agent Coding Studio\Learnloop\Learnloop\`. That path does NOT exist here. On this machine:

- Repo root: `C:\Users\dhara\OneDrive\Desktop\Learnloop` (flat layout, `pyproject.toml`, `src/`, `tests/`, `.git` are directly here, no nested duplicate folder).
- Conda env: `learnloop`, Python 3.12, installed 2026-07-13 at `S:\Anaconda\envs\learnloop`, via `pip install -e ".[web,dev]"`.
- Docker Desktop is available and working (used for the sandbox and verified live today).
- `.env` has real Bedrock credentials (AWS_ACCESS_KEY_ID/SECRET/REGION) filled in; never in config, never in git.
- Preview server (Claude's own dev preview) runs on port 8010 via `scripts/web_preview.py`, driven by `.claude\launch.json` at the repo root. Fixed today: `runtimeExecutable` now points at `S:\Anaconda\envs\learnloop\python.exe` (was pointing at the wrong/old path).
- The author's own manual server runs on port 8000 (`python scripts/web.py`), separate from the preview, so the two never collide.
- Full offline test suite: 157 tests, all passing, ~6.6s (`conda run -n learnloop python -m pytest -q`), no network/AWS/Docker needed for the test suite itself.

---

## 3. Phase status

| Phase | Content | Status |
|---|---|---|
| 0 | Scope & setup (provider, skeleton) | done |
| 1 | Single Socratic tutor (Condition A baseline) | done |
| 2 | Append-only trace & observability | done |
| 3 | Tool use & Docker sandbox | done |
| UI | Web studio front-end (cross-cutting) | done. Light/vibrant redesign (iteration 4); 7 layout/navigation fixes plus server-side profile pictures (iteration 5, 2026-07-28); navigation rework (Home/Studio split), single-theme system and an onboarding questionnaire (iteration 6, 2026-07-30); a home-page layout regression introduced by iteration 6's own rail redesign (fixed same day), six further layout/navigation fixes and a scroll-rail redesign (iteration 7, 2026-07-30 second session); a second, independent home-page regression (grid specificity, not the same bug as iteration 7's), an onboarding overlap fix, a dark/light theme replacing the single theme, a full WCAG AA contrast pass, a full responsive sweep and a redundancy/dead-code cleanup across the web layer (iteration 8, 2026-07-30 third session); six more author-reported UI fixes (onboarding confidence-step scrollbar, avatar mirroring, settings emojis, career-button emoji reappearing, a reload-redirects-to-Home bug, a History two-column split), a rebuilt career guidance page (markdown rendering, a deterministic fit model and dashboard, per-learner analysis history, the fit card moved below the analysis) and, found and fixed later the same session after three author reports, a group Users tab that rendered blank because its pane was never toggled active, plus two related drawer-tab bugs (a cross-drawer selector collision, a dead safeguard listener attached to a non-existent element) (iteration 9, 2026-07-30 fourth session); a drawer minimise rework matching the sidebar's icon-rail behaviour, an auto-invite-on-creation redesign of group creation, two Users-tab wording fixes, and a Copy button on every agent code block (iteration 12, 2026-08-03); both drawer panels renamed "Workspace" with the collapse control moved to its own title row above the tabs, and the group-size field made typed-only with its scroll wheel guarded against rewriting the headcount (iteration 13, 2026-08-03, second session); a fix so a passing agentic-test run no longer announces itself as "failed" in either console (one shared `runVerdict()` replacing four independent, disagreeing checks), a workspace Plan-panel editor for the project Details/Sub-goals (moved off the one-shot creation form), and a login-page fix so a small-laptop height keeps the explanatory copy instead of hiding it (iteration 14, 2026-08-03, third session). `docs/phases/Phase-UI.md` still not updated to describe any of this, see Resume Here |
| 4 | Supervisor & six agents (bid-and-arbitrate) | done, plus 3 author-requested reforms; iteration 7 (2026-07-30, second session) added cross-agent transcript visibility, a verify-intent lane and a concept-vs-hint routing fix, see iteration 7 below; iteration 11 (2026-08-02) added a durable, phase-gated group project model the Planner reads and updates every turn (ablation-toggleable via `project_facilitation`), a Planner web-search resource lane, a group correction/challenge route with member attribution, sub-goal proposal and assignment, and a per-message confidence statement with an explicit stated-position instruction, see iteration 11 below; iteration 12 (2026-08-03) rewrote the Planner's concept-teaching persona for short plain explanations, and added a deterministic (non-LLM) Coordinator facilitation module (`orchestration/facilitation.py`) that stands in for a silent turn and occasionally nudges the challenge affordance; iteration 13 (2026-08-03, second session) added a fifth eligibility reservation (withdrawal, the one lane where morale outranks content) that gives the Motivator sole candidacy on a disengaged phrase, a `grounding_source` stamp (`execution`/`web_search`/`none`) on every `confidence_statement`, and a roster de-duplication in `orchestration/project.py` matching on learner id then email then name, see iteration 13 below; iteration 14 (2026-08-03, third session) let any member rewrite the project brief and sub-goals after creation at zero LLM cost with stable, never-reused sub-goal ids (`ProjectState.set_brief`/`update_sub_goals`, `Orchestrator.update_task_brief`, `GroupSession.edit_project`), and made the Planner ask a cold roster about their skills and name real evidence for every work allocation, including a new per-member `GroupSession.team_context_block` so it can cite a TEAMMATE's observed skill model rather than only the currently-acting member's own, see iteration 14 below |
| 5 | Co-evolutionary mutual modelling | done; iteration 7 (2026-07-30, second session) reworked the belief step size/damping and made failing runs count as evidence too, see iteration 7 below; iteration 11 (2026-08-02) closed the group-mode corrections gap (an explicit challenge now records with no precondition on a prior speaker, and the default chat mode's keyword route fires where it never did before), see iteration 11 below |
| 6 | Guardrails & HITL gates (LangGraph port) | done |
| Deploy | AWS deployment: EC2 + Docker Compose, CloudWatch monitoring (cross-cutting) | done, see `docs/phases/deployment.md` (moved from repo root iteration 4) |
| 7 | Verification-aware engagement & participation equity | partially started: iteration 11 (2026-08-02) built sub-goal proposal/assignment and a metrics module computing task-dumping, unverified-acceptance and copy-paste-uptake proxies plus participation entropy and Gini; iteration 12 (2026-08-03) added a measured Copy-button click replacing the copy-paste-uptake proxy, and a Coordinator challenge-nudge mechanism with a prompted/spontaneous correction split for the RQ2 base rate; gentle interjections not built; the remaining two proxy classifiers (task dumping, unverified acceptance) are unvalidated pending a pilot kappa check, see iterations 11 and 12 below |
| 8 | Evaluation instrumentation (faithfulness judge, metric export) | partially started: iteration 11 (2026-08-02) built a metric export script (four CSVs) and a hidden-test runner against the same Docker sandbox a session used; iteration 13 (2026-08-03, second session) added the RQ3 per-role grounded/ungrounded stratification (`analysis.metrics.role_strata`) and its warnings to `scripts/export_metrics.py`; iteration 20 (2026-08-06) built the faithfulness judge (instrument I8: blind prompts, fixed-seed randomised order, two independent LLM rater passes, Cohen's kappa, RQ3 within-role rates, RQ2 calibration/ECE) and ran it against the six-session corpus, inter-rater kappa 0.89, but it is an automated first pass, NOT yet validated against a human reference label set, which the evidence plan requires before its numbers are final; see iterations 11, 13 and 20 below |
| 9 | Pilot -> main study -> analysis | not started |

Feature wave (built after Phase 6, alongside the core phases): group chat sessions, career guidance mentor, multi-language sandboxes (Python/Java/C/R), cross-session memory, chat history with AI-generated titles, settings page (originally 6 themes, see below). Iteration 4 added to this wave: password reset (replacing signup email verification), a learner-scoped open-learner-model view (Beliefs tab, editable narrative), a group chat orchestrator inspector, and the UI redesign (Loopy mascot, Home page, header nav, generated avatars). Iteration 5 (2026-07-28) added server-side persistent profile pictures (replacing localStorage) and fixed seven reported layout/navigation bugs. Iteration 6 (2026-07-30) added an onboarding questionnaire that seeds real, separately-provenanced co-evolution beliefs; reduced the settings theme system from six themes to one; and split the header into a sidebar-less Home view plus a Studio view (group chat, with the sidebar). Iteration 7 (2026-07-30, second session) fixed a home-page layout regression introduced by iteration 6's own rail redesign, plus six further UI bugs; gave every agent visibility of the actual conversation (both sides, not just its own past replies); reworked belief seeding so it moves visibly within a session and differs per learner; fixed a duplicate-message bug for members joining by code; added a verify-intent lane so a group's "are we right?" is never met with silence; fixed a Solver/Planner mis-routing on concept questions phrased as "help me ..."; reframed the task brief as standing context; and exposed session-memory summaries on the profile page. A small-model session-recap feature (`llm/mantle_small.py`) was also built this session but is off by default pending a model id from the author. Iteration 9 (2026-07-30, fourth session) substantially rebuilt career guidance: whole-line markdown (tables, bullet and numbered lists) now renders instead of leaking as literal characters; a new deterministic, code-owned fit model (`careers.py::fit_scores`, five directions over the seven skill areas) drives a donut-chart dashboard drawn as inline SVG with no charting library; a new `CareerStore` persists up to 25 past analyses per learner so the page can show how the advice changed as the studio learned more; it added a shared `src/learnloop/text.py::clean_agent_text` (em dashes removed in code, at every learner-visible text sink, rather than by prompt instruction alone); and, later the same session, it root-caused and fixed a group Users tab that had rendered blank three times in the author's testing (`switchGroupTab` never toggled the users pane's `active` class, so the roster was built correctly but never displayed), plus two related drawer-tab bugs found alongside it. Full detail in.
Iteration 11 (2026-08-02) added, earlier the same day, a durable group project
model for the Planner (phase-gated, ablation-toggleable), an email-based group
invite system with a notifications bell, a per-member fix to the group Beliefs
tab, and a Planner web-search resource lane (Tavily); later the same day it
fixed the author's invite-confirmation report, built a group correction/
challenge route with member attribution, chat-mode correction detection,
sub-goal proposal and assignment, a metric export script, a hidden-test
runner, and per-message confidence statements with a stated-position
instruction. Full detail in iteration 11 below.

---

## 4. Architecture summary

The Coordinator/supervisor is NOT an LLM, it is deterministic Python. The five workers (Critic, Debugger, Solver, Planner, Motivator) are persona overlays on LLM calls and never talk to each other directly.

The turn pipeline (per learner message, as a LangGraph StateGraph since Phase 6, with a MemorySaver checkpointer):

```
learner message
 -> rails deterministic input guardrails BEFORE any LLM call (blocked turn = zero tokens)
 -> classify behavioural signals from the trace -> eligibility (pure Python, pre-LLM, event-driven, doubles as the budget gate)
 -> bid one batched Sonnet call across eligible agents (+ Motivator's own isolated call) -> cost ledger
 -> arbitrate deterministic scoring and hard rules -> at most one winner
 -> approval_gate ONLY for a winning Planner PROPOSAL: hitl_pause + interrupt(), resumed by learner accept/override
 -> speak output rails -> one tutor_message lands, or a first-class logged silence
```

Load-bearing invariants (do not weaken without updating their tests):
- Eligibility is event-driven and computed before any LLM call. An ineligible agent never reaches a model and costs nothing. Debugger (failing run) and Critic (working, changed run) are mutually exclusive by construction.
- Arbitration is deterministic and fully logged: `score = 0.5 * (priority/100) + 0.3 * salience + 0.2 * confidence`. Hard rules: drop errored/abstaining bids; content always beats morale (Motivator dropped whenever any content agent is live); ungrounded content agents demoted by half; 0.45 speak floor, unless there is a sole hard-triggered candidate (which bypasses the floor).
- Anti-gaming by framework-stamping: `priority`, `risk`, `eligible`, and `grounded_in` are stamped from code-owned tables and real trace-event ids, never read from model output. Only `salience`, `confidence`, and `draft` come from the model.
- PRIORITY table: debugger 90, solver 80, critic 60, planner 40, motivator 20 (pedagogical urgency ordering, not error probability).
- The Motivator is content-blind by construction: its context is numeric behavioural signals only (5 integers, plus an optional "summoned" boolean), and it always runs as its own isolated LLM call, never batched with the content agents. A test asserts zero code tokens ever reach it.
- At most one speaker per turn (or a logged silence), this is the one-speaker invariant, falsifiable directly from the trace via `verify.check_one_speaker()`.
- The trace is append-only: one JSONL file per session, every event has id/ts/actor/type/caused_by/refs/payload. Corrections are never edits, they are new events with `refs` pointing back.

---

## 5. Key behaviour reference

- Intent keyword lists (all lowercase substring matches, in `orchestrator.py`): `_REQUEST_SOLVE` ("just tell", "give me the answer"...) feeds only the Solver's earned gate; `_REQUEST_HINT` ("hint", "i'm stuck", "help me"); `_PLANNING` ("what next", "where do i start"...); `_LEARNING` ("learn", "explain", "teach", "what is", "understand", "concept", "practice"...) sets concept intent. `eligibility._ASK_HINTS` ("?", learn/explain/teach/help words) is the hard direct-ask fallback so a direct question never gets dead silence.
- Draft caps (raised 2026-07-13 because Debugger messages were getting clipped mid-thought): 160 words prose (was 80), 280 words with a fenced code block (was 200), Planner 700 words. Truncation always cuts at a word boundary and never leaves a fence open, preserving newlines/formatting.
- Hint ladder (5 rungs, earned by explicit `/hint` climbs): 0 orienting question, 1 conceptual nudge, 2 leading question, 3 located hint, 4 minimal scaffold.
- Correction markers (keyword-based, in `coevolution.py`): "that's wrong", "not correct", "i disagree", "actually it", "you misread"... plus the UI's "challenge this" button (the primary, more reliable mechanism, the keyword list can false-positive, e.g. "no, it works now!").
- Config toggles of note, in `config.py`, env prefix `LEARNLOOP_`: `engine` (studio/baseline), `bid_mode` (batched default / per_agent ablation), `arbitration_mode` (rule default / llm reserved seam), `mutual_modelling` (default true), `rails_enabled` (default true), `planner_approval_gate` (default true), `dismiss_turns` (default 6), `max_session_llm_calls` (budget kill-switch), `solver_direct_answer` (default true, added 2026-07-13: when hint_level >= 4 and the learner is still asking, or the same-error streak reaches 5, a `direct_answer` eligibility tag lifts the Solver's usual guards for that one turn, with an explicit `[DIRECT ANSWER MODE]` context block and a persona exception), `silence_rescue` (default TRUE as of 2026-07-26, changed from group-only: when every bid abstains or floors, the Motivator gets one extra isolated rescue call so no invited studio answers with nothing; rescued turns carry `arbitration_decision.reason == "silence_rescue"` so "the studio chose silence" is still measurable, and `silence_rescue=false` is the clean ablation), and two NEW as of 2026-07-26: `agentic_tests` (default true) and `agentic_test_cases` (default 4).
- Only ONE behavioural difference remains between personal and group sessions: `planner_approval_gate` is forced off in group mode, because the invitation to speak is already the human consent. That is a consent decision, not a difference in how the agents reason. Everything else (eligibility, arbitration, personas, silence rescue, hint ladder, language handling, the agentic test terminal) is identical in both, by construction, via the shared helpers in `web/live.py`.
- Interactive code (anything calling `input()`, `Scanner`, `scanf`, `readline`) does NOT run as a single execution. It goes through the agentic test terminal (`execution/harness.py`): the cheap bid model writes stdin fixtures, the program runs once per fixture, and the content agents are shown a per-case report instead of a bare `EOFError`. A case is judged FAILED only on hard evidence (non-zero exit or timeout), never against the model's own "expected" note. A fixture that supplies fewer lines than the program reads is marked INCONCLUSIVE, not failed, because that is a bad test and not a bug (without this, correct interactive code could never be confirmed by the Critic).

---

## 6. Condensed bug log

Carried forward from WORKDONE.md section 6 (full detail there before deletion; per-phase Phase-i.md docs still have the blow-by-blow):

- Phase 4 design stress-test (6 found pre-build): Motivator mathematically mute from risk subtraction; risk was model-settable (now stamped); batching broke Motivator isolation (now always isolated call); speak floor could swallow a needed hard-triggered agent (sole-hard-candidate bypass added); `grounded_in` was never validated (now stamped from real tool_result ids); no hard budget cap (added).
- Phase 4 implementation review (4 found): stale run evidence after an edit with no re-run; Solver over-complete guard bypassable via formatting tricks + threshold too lax; budget cap only checked pre-turn, not per-call; Motivator cooldown had an off-by-one.
- Phase 5: `context_keys` audit field was silently empty on every bid (bidder now stamps it from curation).
- 2026-07-02 code review: draft cap clipped Solver code examples mid-fence (raised cap + fence-safe truncation); mutual-model stale-clobber where the profile page and a live session each loaded their own CoEvolution instance and whichever saved last won (fixed with a process-wide `shared_coevolution()` registry).
- Phase 6 live-testing (all fixed same day): summoned Motivator declined every summon (content-blind context gave it no signal it was summoned, fixed with a boolean "you were summoned" line); summon lost to priority (turn-0 Planner outbid a summoned low-priority agent, fixed by making summon reserve the whole turn); concept-question dead-zone (a direct learning question could get pure silence, fixed by the Planner's learning-intent tag + hard direct-ask fallback + giving the Planner the conversation in its context); truncation flattened all newlines into one line (fixed, cuts at character position not by joining words); bid-JSON truncation itself could cause a whole-turn silence (fixed with +1400 max_tokens when the Planner is in the batch); the Coordinator's canned rail replies were challengeable via the UI's "challenge this" button (fixed, suppressed for the coordinator).
- 2026-07-06/07 rounds: no-more-dead-silence redesign (Planner fallback always wakes when nothing else triggers); Solver gate loosened to activate more realistically; Motivator suppressed whenever an explicit help request is present; post-solve probing bug (re-running identical passing code kept re-arming the Critic, fixed by making identical-code resend a no-op); latency instrumentation added; multi-language sandbox support; settings auto-save bug (prefs only saved on explicit click, so reload reverted changes, fixed with debounced auto-save on every control); history listing empty/meaningless sessions with raw user text as titles (fixed with `has_real_input` filtering + AI-generated titles from the cheap bid model).
- 2026-07-13: intermittent silent turn from unparseable bid JSON (fixed); approval-gate keyword false positive on "understand" (flagged, still open).
- 2026-07-26 (see iteration 2 below for full detail):
 - VALIDITY BUG, the most important entry in this log: Condition A and Condition B do not share a model. The agent messages come from the bid call, so the studio speaks with `bid_model` (Sonnet 4.6) while the baseline tutor speaks with `model` (Opus 4.6). One-line fix in `.env`, see `model-choice.md`. Not yet applied at the time of writing.
 - Responsive layout: `.sidebar { display: none }` below 900px with no replacement navigation, so a side-snapped window had no way to change view at all. Fixed with an off-canvas drawer.
 - Two regressions caused by the em-dash sweep itself, both fixed: the markdown horizontal-rule regex in `bubbleHtml()` degenerated to `[--]{3,}`; and `rails.py::_LEAK_MARKERS` matched "your role -" to catch a leaked persona header while the same sweep rewrote the persona to "YOUR ROLE, CRITIC", so the output leak rail went blind. Lesson recorded: a blind character replace across a codebase also hits regexes and pattern constants. `_LEAK_MARKERS` is now keyed on the bracketed block names that `curate()` actually injects, with a comment that it must track `personas.py`.
 - Windows text-mode pipes translate `\n` to `\r\n`, so the new stdin path was handing `input()` a trailing carriage return ("Ada\r"). Fixed by writing stdin as bytes in both `DockerSandbox` and `run_python`.
 - A short test fixture (fewer lines than the program reads) failed with `EOFError` and was being counted as a code failure, which would have made it impossible for the Critic to ever confirm correct interactive code. Fixed with `CaseResult.exhausted_input`, and fallback fixtures are now padded to the number of detected reads.
 - `_require(sid)` had no owner check (harmless while sessions only existed in memory for their creator, unsafe once any trace can be rehydrated by id). It now checks `participated()` before rebuilding.
 - Drift found by the dedup: the group snapshot had no `hint_level` even after `/hint` was added to the group composer, and the group latency chip ignored the `show_latency` preference. Both fixed by sharing the fields.
- 2026-07-27 (first AWS deployment, see iteration 3 below and `deployment.md` section 10 for full detail): five infrastructure-provisioning failures on this Windows machine, all fixed, each one's error message pointing somewhere other than the real cause. IAM rejected the instance policy with `MalformedPolicyDocument` because the JSON had `"Comment"` fields (IAM policy JSON is a strict grammar, unknown keys are rejected, not ignored). Every `file://` argument to the AWS CLI failed "No such file or directory" for files that plainly existed, because the Windows AWS CLI is a native binary and cannot resolve Git Bash's MSYS path form (`/c/Users/...`); fixed with a `winpath()` helper using `cygpath -m`. The SSM AMI lookup returned `InvalidParameters` containing a Windows path rewritten from inside Git, because Git Bash's MSYS layer rewrites any argument that looks like a Unix absolute path before handing it to a native binary (the same bug would have silently broken every CloudWatch log-group argument, `/learnloop/app`); fixed with `MSYS2_ARG_CONV_EXCL='/aws;/learnloop'`, after two follow-on traps (setting it to `*` also breaks `git.exe`, which then exits 128 and, under `set -o pipefail`, silently killed the deploy script mid-run; and the prefix list must not have trailing slashes or a bare `/learnloop` argument still gets mangled). `ssh` refused to start with "Bad configuration option: strictmodes" because `StrictModes`, an sshd (server) option, had been passed to the ssh client to sidestep Windows key-permission checks; removed, the real fix is locking the `.pem` file's NTFS ACL with `icacls` (`chmod 600` is a no-op on Windows, OpenSSH aborts rather than warns on a readable key). The public health check in `deploy.sh` failed with a schannel TLS error on a deployment that was completely healthy, because Windows ships a curl built against schannel rather than OpenSSL; `deploy.sh` now runs the public check from the instance itself instead, which is also a stricter test.
- 2026-07-27, second work block (hostname finalised, university-wifi failures found, SSM deploy path added, RQ1-3 live checks run, 11 UI fixes plus the redesign shipped, see iteration 4 below for full detail; the deployment reference doc itself moved this session, `deployment.md` is now `docs/phases/deployment.md`, the bullet above still says the pre-move path): `deploy/provision.sh` always re-derived the hostname from the instance's current IP, which would have silently moved a live deployment to a new hostname on any re-run, orphaning the TLS certificate and breaking every link already handed out; fixed to resolve `LEARNLOOP_PUBLIC_HOST` (env var), then an existing value already in `deploy/stack.env` (preserved, never regenerated), then the sslip.io fallback, in that priority order. Two campus-network failures on University of Exeter wifi, neither an application fault: a FortiGate firewall forges and signs its own TLS certificate for dynamic-DNS-category hostnames (`NET::ERR_CERT_AUTHORITY_INVALID`, issuer `O=Fortinet, CN=F6KF51T019900006`, confirmed by probing from that network, while the real Let's Encrypt certificate verifies cleanly from the instance itself), which is the substantive reason a domain was purchased rather than staying on `duckdns.org`/`sslip.io`; and outbound port 22 is blocked, breaking every SSH-based script from that network. New `deploy/ssm-deploy.sh` works around the port-22 block over AWS Systems Manager Run Command on port 443; one trap found building it: Run Command's `commands` parameter is an array of lines, not a single string, so flattening a multi-line script into one escaped string silently joins lines into invalid shell (`set: pipefailncd: invalid option name`), fixed by building the parameter document as real JSON. Sidebar collapse also fixed (no transition, fixed rail overlapping the topbar controls), though the exact symptom reported by the author could not be reproduced (the preview pane measured zero geometry), so treat this as fixing what was found, not confirmed to be what was seen. Two new bugs found, both still open, added to Known-unfixed below: a learner correction dropped silently when sent before any agent has spoken in the session, and a cost-accounting gap in the agentic test harness.
- 2026-07-28 (UI fixes round 1 plus persistent avatars, see iteration 5 below and `docs/phases/Phase-UI-fixes-2026-07-28.md` for full detail): the group and personal composer sat below the bottom of the window because `.main` was `height: 100vh` inside the grid's second row while `.app { overflow: hidden }` cut off anything past the fold (the same bug meant Home/Career/History/Settings could not scroll at all); fixed with `.main { height: 100% }` plus `.app` rows of `auto minmax(0, 1fr)`. Profile pictures were localStorage-only, keyed by display name, so they never crossed machines or reached teammates; now server-side (new `Avatar` table plus `data/avatars/`, see Decisions made in iteration 5 below). The login robot rendered 159px below the bottom of a 720px viewport because `redesign.css`'s `.auth-art > * { position: relative }` overrode `.auth-orb { position: absolute }`, turning three decorative orbs into in-flow grid rows; fixed with a `:not(.auth-orb)` exception. `redesign.js` read `window.State`/`window.Group`, always `undefined` because `app.js` declares both with `const` and a top-level `const` in a classic script lives in the lexical environment, not on `window`; silently defaulted the header avatar, account-menu name, Users-tab count and Home stats strip; fixed with typeof-guarded lexical accessors.
- 2026-07-30 (UI fixes round 2, onboarding questionnaire, single-theme system, deployment ownership bug, see iteration 6 below for full detail): group history appeared not to persist across a rejoin because `groupOpenById` replayed the trace (which correctly rebuilds `Group.turns`) and then called `groupShowStage`, which reset the turns array and painted the empty-inspector placeholder one line later, discarding what replay had just rebuilt; fixed by moving the reset into `groupResetTurns()`, called before any replay. A new session showed the previous group's content in every field because leaving the stage only flipped two hidden flags and `applyGroupState` only cleared the console when a snapshot had a `last_run`; fixed with `groupResetStage()`/`groupResetCreateForm()` plus an else-clear branch. The onboarding form's `repaint()` refilled the same persistent card node and re-ran the step's `wire()` on it, attaching one more click listener per repaint, so only one topic could ever stay selected; fixed by replacing the card element rather than its contents. Deployment: `/opt/learnloop/src` and `/opt/learnloop/scripts` (87 paths) ended up owned by UID 197609 (the author's Windows UID) after a deploy, because SSM runs as root and GNU tar as root restores the archive's numeric owner, so a tarball built on Windows stamps that uid onto everything it extracts, and `deploy.sh` then connects as `ec2-user`, which could no longer write its own source tree; recovered with a one-time `chown` on `src`/`scripts` only (`data/` deliberately left alone, it is root-owned by design since the container writes it), permanently fixed with `--no-same-owner` on both extracting scripts plus an explicit post-extract `chown` to `ec2-user` in `ssm-deploy.sh`.
- 2026-07-30, second session (UI regression fixes plus seven AI behaviour fixes, author-reported, see iteration 7 below for full detail): the home page appeared broken right after iteration 6's own deploy. `.home-wrap` is a flex item (`.main` is a column flex container) with `margin: 0 auto`; auto cross-axis margins suppress the stretch that would size it to the container, so its width fell back to `fit-content`, bounded by `max-width` but not by the viewport. Turning the home sections into fixed-width scroll rails introduced a 1404px track, so `fit-content` jumped to the 1140px cap and stayed there at every viewport (measured at 768px: wrap 1140px, robot clipped off-screen by `.main`'s `overflow-x: hidden`); fixed with `width: 100%` plus `min-width: 0`. Six further layout bugs, all fixed the same session: the hero `<br/>`, tuned for a shorter heading, stranded one word on its own line once the heading text changed; the studio header's avatar centred instead of right-aligning once `.top-nav` was hidden, because a `display:none` item drops out of grid auto-placement and its neighbour slides into its column (fixed by giving every header item an explicit `grid-column`, measured before/after at 768px: columns "325/42/325" avatar at centre, then "602/0/602" avatar 22px from the right edge); the new scroll rails rested 8px off zero at load because of scroll-snap padding, showing a prev-arrow with nothing to its left, and separately `requestAnimationFrame` never fires in the Claude preview pane, so the arrows were never injected (fixed with `scroll-padding-inline` plus a 10px slack, and by calling the wiring function directly instead of via rAF); `/api/group/mine` read only the in-memory registry, so a group untouched since the last restart was reachable only through read-only History (fixed by merging in a sweep of the traces, `past`-tagged rows rendered "earlier"); the group Users tab could claim a room was empty because the member snapshot is built from join events and does not always include the signed-in learner; and a collapsed project panel became permanently unreachable after a window-width change because its own toggle lived in the space it had just given up (fixed by overriding the collapsed state at stacked widths). Seven AI behaviour fixes, the author's stated priority over the UI items: (A, headline) agents could not see the actual conversation, only `assistant`-role history (`recent = [h for h in history if h.get("role") == "assistant"]` in the orchestrator filtered out every learner turn), so a Planner re-asked an already-answered question and claimed nobody had responded; fixed with a `transcript` field carrying both sides in order (`orchestrator.py`, capped at 14 turns), rendered in `context.py`'s `_conversation_block`, withheld from the Motivator; verified live against a peer message containing a deliberate factual error, where the Planner both corrected the peer and caught its own earlier mistake. (B) the open learner model read identically for every learner, because every skill sat at the shared 0.30/0.20 cold-start default, and a hard-coded 0.04 step needed about seven passing runs to move visibly; fixed with new config `belief_step` (0.12) and `belief_confidence_damping` (0.6), failing runs now counted as evidence at half weight, a per-skill `observations` counter, and a `compose_narrative` rewrite reporting real values instead of a templated sentence. (C) a member joining by code saw duplicate agent messages, because a poll spanning a studio turn left the cursor unmoved for the next 2.5s tick to re-request the same range; fixed with an in-flight flag plus a cursor-unchanged check, cursor now only moves forward. (D) a group that answered an agent's question and asked "are we right?" got silence, since the fallback lane is pre-empted by any live content agent and its tags are filtered as too trivial to raise the studio's hand in group mode; fixed with a new `verify_intent` lane (`_VERIFY` keyword list) reserving the turn for `last_speaker` with a hard tag. (E) `_REQUEST_HINT`'s "help me" also matched "help me understand recursion", routing a concept question to the Solver instead of the Planner; fixed with a `_STRONG_HINT` subset that must match before a hint request beats a concept question. (F) the task brief was already passed every turn but as one unlabelled "Task:" line among code and run output; reframed as a "[PROJECT BRIEF, standing for the whole session]" block instructing agents to judge progress against it and declare the project finished once the brief is met, rather than invent further requirements. (G) the profile page's session-memory list always read "(no summary)" because it looked for `summary`/`title` fields a distilled memory record never has; fixed by exposing the existing deterministic `summary_line` through `/api/memory`. Also built, off by default pending the author's verified model id: `llm/mantle_small.py`, a small-model session recap routed through the Bedrock Mantle endpoint (SDK surface for `anthropic.*` ids, hand-rolled OpenAI-compatible surface for everything else), gated by new config `memory_llm_summary` (default false) and `memory_summary_model` (default ""). Tooling: `scripts/web_preview.py` now probes `docker info` (not `docker --version`, which answers even when Docker Desktop is stopped) and only falls back to the unsafe subprocess sandbox if Docker is genuinely unreachable, reversing iteration 6's blanket subprocess default at the author's explicit request. Suite grew 241 to 261 (20 new: 4 in `test_eligibility.py` for the verify-intent reservation, 4 in `test_solver_filter.py` for the concept-vs-hint classification split, 7 in `test_coevolution.py` for the belief-step/observations rework, 5 in new `test_memory.py` for the small-model recap's off-by-default and fail-soft paths).
- 2026-07-30, third session (home-page collapse, onboarding overlap, dark/light theme, WCAG AA contrast, responsive sweep, small-model recap switched on, redundancy cleanup, see iteration 8 below for full detail): the home page rendered inside a roughly 50px column at the left edge (headings clipped mid-letter, a rail arrow stranded at the left) because `.app.home-mode { grid-template-columns: 1fr }` and `.app.sidebar-mini { grid-template-columns: 64px 1fr }` are both two-class selectors, so specificity tied and source order let the later sidebar-mini rule win whenever a learner had ever minimised the sidebar in Studio (remembered in `localStorage` under "ll_sidebar" and restored on every load), with every `<main>` lacking an explicit `grid-column` so auto-placement dropped Home into the stray 64px track; fixed with `.app.home-mode.sidebar-mini { grid-template-columns: 1fr }` (placed after the rule it overrides, since raising specificity on `.app.home-mode` instead would have started beating a `max-width:560px` block that deliberately flattens sidebar-mini to one column) plus explicit `grid-column: -2/-1` on every `.main` and `1/-1` in home mode, so no future track-list change can repeat the bug; confirmed not a stale-cache problem, static responses already carry `Cache-Control: no-store` and the deployed CSS was byte-identical to local before the fix. The onboarding questionnaire's Continue button rendered underneath the answer options because `.onb-frame`'s stage track was `minmax(0, 1fr)`, whose zero minimum let a tall step overflow its own track and paint over the footer instead of growing the frame or a scrollbar (measured at 1280x620: the hint-ladder step ended 104px past the footer, with `scrollHeight` still 620); fixed with `overflow-y: auto` plus `overscroll-behavior: contain` on `.onb-stage`, `align-content: safe center` (plain `center` also centres the overflow and loses the top of a tall step), and density reductions against a measured target (all 8 steps now fit 620px with no scrolling; 1024x500 clips the stage before the footer so Continue can never be covered). `--ink-faint`, read by every `.muted`/`.subtitle`/`.small-note` element in the interface, measured 2.98:1 on white against a 4.5:1 AA requirement, found by a full-interface contrast audit that composites alpha correctly; fixed (`#626F8A` light, `#949FB5` dark) alongside three new `color-mix`-based hue-carrying text tokens (`--good-ink`/`--bad-ink`/`--agent-ink`) and a new `--on-brand` token, bringing every view in both themes to zero measured contrast failures. A dark theme was added beside the single light theme from iteration 6 (toggle button next to the avatar, applied pre-paint from an inline head script, OS `prefers-color-scheme` followed until an explicit choice is stored). `.avatar-swatches`'s `repeat(6, 1fr)` overflowed its card at 320px (six 42px columns summed to 292px inside a 225px card) because `1fr` is really `minmax(auto, 1fr)`, floored by the swatch's own content size; fixed with `repeat(auto-fill, minmax(42px, 1fr))`. `.mem-row` was declared twice about 55 lines apart (a bordered card and a divider-separated list row), so every remembered session rendered with doubled, conflicting styling; now one declaration. `memory_llm_summary` was switched on with the author's verified `google.gemma-3-12b-it`, but the feature still cannot produce a recap: the Mantle OpenAI-compatible surface serving `google.*` ids is bearer-token-only and neither `AWS_BEARER_TOKEN_BEDROCK` nor `BEDROCK_API_KEY` is set anywhere yet, so it fails soft to the deterministic summary line; this also means the `mantle_small.py` `CostTracker` bypass flagged as dormant in iteration 7 is no longer purely dormant, see Resume Here.
- 2026-07-30, fourth session (second round of author-reported UI fixes, career guidance rebuild, code-level em-dash removal, a documentation push, see iteration 9 below for full detail): the onboarding confidence step grew a scrollbar because it stacked a topic name above its slider (two rows per topic), which measured 592px tall in a 545px stage with all 7 topics picked; changed to one row per topic (name, slider, word), measuring 347px with zero overflow. The four triangular-eared avatars (cat, fox, owl, pig) had their right ear mirrored about roughly x=39 instead of the head centre x=32, hanging 9 to 11px off the face (measured right-ear extent x=62 to x=64 against a head edge at x=53), and the cat's whiskers carried the same offset (the "moustaches" in the author's report); all four re-mirrored with `(x, y) -> (64 - x, y)`, the eight round-eared animals were already correct, a measurement script now confirms all twelve are symmetric. The "Analyse my path" button's emoji reappeared after the first analysis because `careerRun`'s `finally` branch restored a hard-coded label literal that still carried it; fixed by remembering the label the markup shipped with in a data attribute instead of a literal. Reloading on any page redirected to Home because `startApp` called `switchView("home")` unconditionally and nothing recorded the current view; fixed by writing the view to the URL fragment with `history.replaceState` (assigning `location.hash` directly was rejected, it fires `hashchange` back into `switchView` and pushes a history entry per click) and booting on `viewFromHash() || "home"`. Career guidance markdown: `bubbleHtml` handled inline syntax only, so whole-line syntax (pipe tables, bullet/numbered lists) leaked as literal characters ("stars for bold, symbols like | in the honest summary", per the author); fixed with a new `mdBlocks` pass that runs on the already-escaped string after code fences are swapped for placeholders, so it benefits every agent message and can never see or damage code. The group Users tab, reported by the author three times ("I still cannot see my name in the users section"), including once surviving a cache clear: an earlier pass this same session added a defense-in-depth guard to `renderUsers` (`if (usersSig === sig && host.childElementCount) return`, replacing a signature-only check that could leave a repaint permanently skipped) but could not reproduce the report itself against any tested scenario, so at that point it was recorded as an unconfirmed report with a related-but-different bug fixed alongside it. THAT CONCLUSION WAS WRONG and is corrected here rather than left standing: later the same session the actual root cause was found. `switchGroupTab` (`app.js`) toggled the `active` class on three panes only, `#g-pane-project`, `#g-pane-orch` and `#g-pane-beliefs`; it never touched `#g-pane-users`. Since `.tab-pane` is `display: none` unless it carries `.active`, selecting the Users tab deactivated the other three panes and activated none, leaving the drawer body blank under a highlighted tab. The roster itself was being built correctly in the DOM the entire time, which is exactly why this survived several earlier rounds of verification: every check counted DOM nodes (`querySelectorAll('.user-row').length`, which finds `display:none` elements too) rather than measuring rendered geometry, so it reported "2 rows" and looked like a pass while the panel was actually invisible (measured directly once geometry was checked: rows in DOM 2, rows actually visible 0). Fixed by adding the users pane to `switchGroupTab`'s toggle list, plus a repaint on show. Two related bugs found and fixed alongside it: a cross-drawer selector collision, where the personal chat's tab handler and `switchTab` both used the unscoped selector `".drawer-tabs .tab"`, which also matched the group drawer's buttons (group buttons carry `data-gtab` and no `data-tab`, so `t.dataset.tab === name` compared `undefined` to `undefined` and evaluated true for every group tab at once, lighting all four and also opening the personal chat's drawer while the learner was in the group view); fixed by scoping both the listener wiring and the comparison inside `switchTab` to `"#drawer .drawer-tabs .tab"`. And a dead safeguard: `redesign.js` attached its "repaint the roster on tab click" listener to `"#g-dtabs"`, an element that does not exist anywhere in `index.html` (the tabs actually live inside `#g-drawer`), so that listener was never attached and did nothing; replaced with `window.renderGroupUsers = renderUsers`, called by `switchGroupTab` at the moment the pane is actually shown. Verified by geometry this time, not node count: cycling all four group tabs from a fresh page load gives exactly one active tab and exactly one visible pane each time, and the Users pane renders both members with names, roles and avatars, pane box 908 by 281px. The render-signature guard from the earlier pass stays in place as defense in depth against a blank panel, not as the fix for this report; the try/catch around the roster build and the `renderUsers` call on entering the group view also stay. Lesson recorded for future UI verification: a visibility bug is invisible to a DOM node count, checks of this kind must measure `getBoundingClientRect` (or equivalent rendered geometry), not just presence in the DOM.
- 2026-08-02 (iteration 11, see iteration 11 below for full detail): three faults behind the author's invite-confirmation report, all in the front end. A toast already existed but fired only after `POST /api/group/{gid}/invite`'s synchronous outbound call to Resend (up to a 15 second timeout) returned, so the honest old behaviour was click, nothing, wait, then a message gone 2.6s later. A real bug capped the Users-tab panel at exactly one invite per page load: the click handler is `async (e) => {...}` and re-read `e.currentTarget` inside the `setTimeout` that re-enables the button, and in an async listener `currentTarget` is nulled the moment the synchronous part of the handler returns, so that timer threw and the button never came back; fixed by capturing the button reference before the `await` (same class of bug as iteration 9's Users tab, invisible unless a second click is actually tried). With no Resend key configured, the console-mailer fallback path read as a failure ("no mail key set, so nothing was sent") when the invite had, in fact, been created and its link did work; reworded positively with a copyable link and a persistent invite log. Separately, an audit of `docs/LearnLoop_RQ_Evidence_Plan.md` against the running code found three claims that did not hold: `confidence_statement` was listed as already recorded but nothing in the engine had ever emitted one; `tool_result` and `hint_escalated` were claimed to carry per-member attribution and did not, in either mode; and RQ2's "agents state a position with a number" instruction had never been implemented in any persona. All three fixed (`_emit_confidence()`, a `learner` parameter on `run_code()`/`request_hint()`, `STATE_A_POSITION`). Also closed: the iteration-4 bug where a correction sent before any agent had spoken was silently dropped, fixed by removing the `_last_speaker is not None` precondition from `record_correction()` itself (which also changes personal-session behaviour, not only group) rather than special-casing the group route.
- 2026-08-03 (iteration 12, see iteration 12 below for full detail): three minor UI corrections prompted directly by the author, distinct from the session's three larger reforms (the Copy button, the Coordinator's silence stand-in and its challenge nudge, all new capabilities rather than fixes, see iteration 12 below). The personal and group drawers used to collapse to zero width with a vertical text tab floating over the chat when minimised, a different interaction from the sidebar's minimise (which toggles between full width and a 64px icon rail, never zero); reworked to match, with a new `.stage.drawer-mini` CSS class (`grid-template-columns: 1fr 60px`), new tab-icon SVGs, and a `DRAWERS` config object plus `setDrawer`/`toggleDrawerFor`/`restoreDrawers`/`expandDrawerIfMini` in `app.js` replacing the old `ensureRail`/`ensureGroupRail` functions. The Users tab's "Invite someone" panel used bare placeholder text in its email/focus inputs, which disappears the moment somebody starts typing and then explains nothing about a half-filled form; fixed with real `<label class="inv-field">` elements above each input, and the panel retitled "Add someone else" now that most invites are sent automatically on project creation (same session, see below). Every non-owner member row in the group roster read "joined by code" regardless of how that person had actually joined, stale wording left over from before email invites existed; changed to the accurate, route-agnostic "member".
- 2026-08-03, second session (iteration 13, see iteration 13 below for full detail): two real author-reported bugs plus one smaller one. A group member typed "I don't want to do anything" while a project was still being scoped (nobody had run any code, so every one of the Motivator's behavioural counters was zero) and the Planner answered with project admin instead; fixed with a fifth eligibility reservation that gives the Motivator sole candidacy on a narrow, deliberately-excludes-"i can't do this" phrase list. A creator's guess at a teammate's name ("Shivani") and that teammate's real account name on joining ("Shivani Ponturu") produced two rows in the project roster for one human; fixed by matching participants on learner id, then email, then name, with a rename step that carries sub-goal and milestone ownership across the merge, plus a type-ahead over registered accounts (`GET /api/users/lookup`) so the typed name agrees with the account name before it is ever stored. The group-size field ("How many people are working on this?") changed value on an incidental page scroll over it because a focused number input treats a wheel event as increment/decrement; fixed with a CSS spinner hide plus a non-passive `wheel` listener calling `preventDefault()`. Separately, not a runtime bug: the RQ3 evidence plan's claim that the Planner is always ungrounded had gone stale when iteration 11's web-search lane gave it a second, real form of grounding that nothing in the analysis pipeline distinguished from "no evidence at all"; fixed with a `grounding_source` stamp and a per-role stratification in `analysis/metrics.py` and `scripts/export_metrics.py`.
- 2026-08-03, third session (iteration 14, see iteration 14 below for full detail): two carried task-chip bugs plus one more found separately, then a redeploy. Every agentic-test run (any code calling `input()`) announced itself as "failed" in the group room and the personal console even when every generated case passed, because the suite payload has no top-level `returncode` and four separate hand-rolled `payload.returncode === 0` checks in `app.js` each compared `undefined` against `0`; fixed with one shared `runVerdict()` used at all four render sites, mirroring the payload contract `TestReport.all_passed`/`web/rehydrate.py` already had right. `/api/career` lost a returning learner's group history after a server restart because the route read the in-memory group/session registries instead of the append-only traces, the same class of bug `/api/group/mine` was fixed for on 2026-07-30; fixed with `careers.history_from_traces`, sweeping the traces directly. The login page hid its only explanation of what LearnLoop is on an ordinary small laptop, because a `max-height: 620px` rule hid the copy and left the Loopy illustration full size, backwards; inverted so the illustration shrinks first and the copy only goes at a genuinely tiny height. Separately, `deploy/deploy.sh` failed with an SSH timeout from this network; root-caused, and confirmed directly against AWS rather than assumed, to security group `sg-06ca09e0ab05c3814` allowing port 22 only from the author's home IP while this machine sits on a University of Exeter address; `deploy/ssm-deploy.sh` (AWS Systems Manager Run Command over port 443) was used instead and is unaffected by that rule.

- 2026-08-04 (iteration 15, see iteration 15 below for full detail): four
 author-reported bugs, one of them in the engine. THE MOTIVATOR ANSWERED A
 HINT REQUEST: confirmed from a real deployed trace (`grp_20260804_070348`,
 `evt_0197`, reading `winner=motivator reason=silence_rescue
 eligible=['solver','motivator']`), the hint lane had correctly reserved the
 turn for the Solver, the Solver abstained, and `_rescue_silence` invoked the
 Motivator anyway, undoing at arbitration time exactly what the Motivator's
 own eligibility gate prevents at eligibility time; fixed by never rescuing a
 reserved turn (`RESERVATION_TAGS` + `reservation()` in `eligibility.py`),
 which also costs nothing, since the guard returns before the LLM call. THE
 CLOUDWATCH DASHBOARD read "No data available" on every studio panel while
 the metrics were being emitted correctly: `period: 3600` on each widget,
 and CloudWatch aligns an hourly period to the wall clock and plots only
 buckets falling entirely inside the range, so a 1h or 3h view never had a
 complete aligned bucket; Turn latency was the one working panel because it
 was already on 300. Fixed by moving every studio panel to `period: 300` and
 bar view (a line chart cannot draw a single isolated datapoint either),
 verified by `cloudwatch get-metric-widget-image` rather than by reading the
 JSON. `hint_escalated` WAS INVISIBLE IN THE ORCHESTRATOR TAB, two separate
 gaps: `renderGroupEvent` had no case for the event at all, so in a GROUP it
 was missing from the transcript too, and the turn-scoped inspector had no
 notion of it; fixed by holding it as `pendingHint` and attaching it to the
 next `arbitration_decision` the way bids and cost already are. THE HINT PIPS
 UNDER THE COMPOSER NEVER LIT: `#hint-rungs`/`#g-hint-rungs` and the
 `.hint-rungs i.on` rule both existed and were correct, and no JS had ever
 written the `<i>` elements into them, so the rule had nothing to apply to;
 fixed with `renderHintPips()`. That last one is the same lesson as iteration
 9's Users tab in a new shape: reading the CSS and reading the HTML both
 looked right, and only measuring the live DOM (`children.length === 0`)
 showed the elements were never created.
- 2026-08-06 (iteration 20, six-session study analysis, see iteration 20
 below for full detail): three bugs in new analysis tooling, found and
 fixed while building it, plus four pre-existing defects in the analysis
 layer found and left open. THE I8 FAITHFULNESS RUBRIC HAD NO NO_CLAIM
 OPTION: every rated message was forced into faithful/unfaithful even
 when it was a pure question carrying no technical claim, so the Planner
 (whose style is mostly questions) scored 24/24 unfaithful on messages
 the rater's own free-text explanation said contained no claim; fixed by
 adding NO_CLAIM as a rubric label, which dropped the scoreable sample
 from 71 to 45 (the correct exclusion) and raised inter-rater kappa from
 0.84 to 0.89. EVENT IDS COLLIDE ACROSS SESSIONS: `evt_0001` restarts at
 1 in every session's trace, so keying analysis on `event_id` alone
 silently merged claims from different sessions that happened to share a
 number; fixed by keying on the `(session_id, event_id)` pair throughout
 `make_figures.py`, `run_faithfulness.py` and the coding-sheet generator,
 which now carries a `session_id` column. `make_figures.py` EMITTED
 UNESCAPED SVG TEXT, and a calibration bin literally named "< 0.70" broke
 the XML on the bare `<`; fixed with an `_esc()` helper. Left open, not
 fixed, all documented in `docs/Results/RQ_Answers.md`:
 `metrics._failure_mode` reads stdout containing "expected...got" as a
 clean run, so a visibly failing run that prints that phrase opens a
 false trap-detection window (session G1-E1's window holds 7 claims that
 should not be in it); `session_metrics` counts every `tool_result`,
 including web-search results, as a code run; 4 of the corpus's 16
 corrections are echo artefacts of the scripted driver rather than real
 learner corrections; `members.sub_goals_owned` accumulates history
 rather than current ownership, so a reassigned sub-goal counts toward
 both owners.
- 2026-08-06, second session (iteration 21, review of iteration 20's
 analysis pipeline plus filling the presentation's Results section, see
 iteration 21 below for full detail): the most consequential bug found in
 the project so far. THE I8 FAITHFULNESS JUDGE WAS NOT REPRODUCIBLE:
 `faithfulness.judge_cases` called `provider.complete()` with no
 temperature, so both rater passes ran at the Bedrock/Anthropic default of
 1.0, the maximum-variance setting for a classification task (`seed` only
 reorders which claims a rater sees, it does nothing to sampling); three
 passes over the same 80 claims on one day returned kappa 0.89, 0.946 and
 0.874 and scoreable sample 45, 47 and 45, and every run overwrote `data/
 export_study/faithfulness.csv` in place, destroying the labels behind
 whatever number had last been reported. Fixed with `temperature=0,
 thinking="off"` in `faithfulness.judge_cases` and, for the identical
 reason, `qualitative.code_units`; deliberately not re-run after the fix,
 to avoid overwriting the frozen labels the presentation now cites (`data/
 export_study/faithfulness_frozen_20260806T1813.csv`). Once the author
 filled the 25-claim human reference sheet, judge-vs-human kappa came out
 0.8767 (91.3% agreement), above the evidence plan's 0.7 threshold,
 closing iteration 20's open validation gate. TWO OF FOUR SVG FIGURES WERE
 STALE, drawn at 17:54 from a judge pass one CSV-write behind the CSV
 rewritten at 18:13 (`faithfulness_by_role.svg`, `calibration.svg`); all
 four regenerated from the frozen CSV. `--validated` IN `make_figures.py`
 USED TO DELETE THE PROVENANCE STAMP rather than record it, so a
 validated figure and a never-checked one looked identical (both: no
 stamp); changed to replace the stamp text instead of removing it. The
 four pre-existing analysis-layer defects iteration 20 found
 (`_failure_mode`, the tool_result/web-search conflation, corrections
 firing on hidden driver text, `sub_goals_owned` double counting) were
 re-confirmed this session by reading the code and remain unfixed. Also
 found, not fixed, recorded rather than corrected: `docs/Results/
 RQ_Answers.md` (written before this pipeline existed) has three numbers
 that no longer match the tools, Planner acceptance 12/20 should be
 12/19, total code runs 25 should be 27, and iteration 20's own solver-
 4/12 and planner-12/12-ungrounded figures are specific to the earlier,
 now-superseded judge run (the frozen run is solver 4/13, planner 11
 ungrounded plus 1 grounded).

Known-unfixed (deliberate, left as documented seams):
- (new iteration 9) `trust_signal` (`coevolution.py`) has exactly two writes, both `+0.02` (correction acknowledged, skill edited via the negotiable OLM), and nothing anywhere decreases it, so despite its name it is a monotonically rising engagement counter, not a two-directional trust signal; distinct from `learner_model_of_ai.perceived_reliability`, which does fall 0.05 per correction and is the actual measure of trust in the AI's answers. The author's exact misreading (asking why it does not rise when the learner trusts the AI) is evidence the name itself invites this. Profile copy was rewritten to explain the distinction; the field was deliberately NOT renamed and no decay was added this session, since changing a persisted field in a pre-registered instrument mid-study is the author's call. See `docs/phases/MyProfile.md`.
- (new iteration 9) `web/careers.py::career_advice`, the career mentor's own LLM call, bypasses `CostTracker` the same way `execution/harness.py` and `llm/mantle_small.py::complete_small()` already do; a third uninstrumented billing path, same shape, not yet fixed.
- `winner_polish` config flag is declared but implemented nowhere (dormant seam).
- Anonymous sessions key mutual models by session id, while the profile page keys by "anonymous", only matters if `require_auth=false`.
- `detect_correction` keyword list can false-positive (e.g. "no, it works now!"), the "challenge this" UI button is the primary, reliable mechanism, this is documented not silently relied on.
- In-memory web sessions never expire, restart the server between study participants.
- MemorySaver checkpoints are in-memory only, a pending HITL approval gate dies with the process (the trace still keeps the pause event).
- Substring-based rails are paraphrase-evadable by design; the behavioural/architectural rails (eligibility, gating) are the real enforcement layer, not the guardrail wordlists.
- `is_overcomplete` Solver guard requires both `def` and `return` to flag a block as a whole program, a long top-level script with no `def` can still slip through; the persona instruction and the echo guard remain as the backstop on that path.
- (from deployment, 2026-07-27) uvicorn on the deployed server must run with a single worker (`--workers 1`), and this is load-bearing, not a tuning choice: live sessions (`SessionManager._sessions`), groups (`GroupManager._groups`) and the mutual-model registry (`shared_coevolution`) are in-process singletons, so a second worker would be a second, divergent copy of all three (two members of one group could land on different workers and not see each other's messages, and whichever process saved last would clobber the other's learner model). Scaling out needs shared state (Redis or the database) first, not more workers. See `deployment.md` section 2.4.
- (from deployment, 2026-07-27) the application container has the host's Docker socket mounted in, which is root-equivalent access to the host. Accepted deliberately: Docker-in-Docker needs `--privileged`, which is worse; nothing derived from learner input is ever interpolated into a `docker` argv; the host is single-purpose with an IAM role scoped only to Bedrock invocation and CloudWatch writes. A filtering socket proxy was considered and rejected, since the app legitimately needs `POST /containers/create`, and any proxy allowing that also allows creating a privileged container. See `deployment.md` section 2.2.
- (new iteration 4) `execution/harness.py` calls the bid model directly (line ~270, `llm.complete(...)`) to generate stdin fixtures for interactive-code testing, with no call into `costs.py`'s `CostTracker`. The call is genuinely billed by Bedrock but invisible to both the cost ledger and the `LLMCostUSD` metric, so any session exercising `input()`-driven code costs slightly more than reported.
- (new iteration 8) `prefs.hint_depth` is validated, stored in the `Onboarding`/prefs store and shipped to the browser, but never actually read anywhere in `orchestration/` (grep confirms zero occurrences outside `web/prefs.py`, `web/app.py` and `static/onboarding.js`), so it never reaches the hint ladder it is presented to the learner as controlling. Found by the audit inventory referenced in iteration 8's Process notes; genuinely unfixed, not merely untested.
- (new iteration 11, narrowed iteration 13) the Planner never receives EXECUTED-CODE evidence by construction: `orchestrator.py`'s `_node_bid` only attaches `_last_evidence` to the content agents (`evidence = self._last_evidence if a in _CONTENT_AGENTS else ()`, and the Planner is never in `_CONTENT_AGENTS`), so a Planner claim about the code is always in the ungrounded stratum regardless of what it said. That much is documented and tested and still true
 (`test_confidence.py::test_the_planner_is_never_grounded_in_executed_code`, renamed 2026-08-03 from `test_the_planner_is_ungrounded_by_construction`). What is no longer true is "the Planner is ungrounded by construction" full stop: when a learner asks for material, the web-search lane (`tools/websearch.py`, built iteration 11) stamps a real `tool_result` id onto the Planner's bid exactly as a run id is stamped onto the Debugger's, so the Planner now has both a grounded and an ungrounded stratum, just not the executed-code kind of grounded. `confidence_statement.grounding_source` (`execution`/`web_search`/`none`, added iteration 13) and `analysis.metrics.role_strata()` exist specifically so a reader never pools the two kinds of "grounded" together. Still confounds RQ3's role stratification exactly as before; still read within role, not across roles, and the Planner's web-search stratum is read apart from the content agents' execution stratum, not merged with it.
- (iteration 11, narrowed iteration 12) two of the original three build-item-4 proxy classifiers, task dumping and unverified acceptance (`src/learnloop/analysis/metrics.py`), are still best-effort, named as such in the module's own docstring, and unvalidated until checked against hand labels at Cohen's kappa >= 0.7 on the pilot; no column they produce should be reported before that check passes. The third, copy-paste uptake, stopped being a proxy on 2026-08-03 (iteration 12): a real click on the new Copy button now emits a `CODE_COPIED` trace event and is measured directly (`copy_clicks`, `copy_click_lines`, `copied_from` and related columns), not inferred from a text diff. The old inference (`lines_copied_from_agent_inferred`, `copy_paste_ratio_inferred`, renamed from their pre-iteration-12 names for exactly this reason) is kept only as a fallback for traces recorded before the button existed, and its columns are named so a reader cannot mistake them for the measured ones.

---

## 7. Iteration log

### Iteration 0 (pre-history, condensed from WORKDONE.md, all on the old laptop)
- Up to 2026-06-16: Phases 0-3 built (scope, single tutor, trace, sandbox).
- Late 2026-06: Phase 4 studio (bid-and-arbitrate) built with adversarial-design fixes; web UI layer built.
- 2026-07-01: UI simplified to live-only free-form; Phase 4 reforms planned (cost tracking, debugger variety, solver example-only mode).
- 2026-07-01/02: Phase 4 reforms shipped (costs.py, debugger rotating voices, Solver analogous-example-only guard) + Phase 5 co-evolution shipped (three mutual models, correction -> belief_update loop, negotiable OLM) + auth/DB/mail/profile platform + "Neon Night" UI redesign. 71 tests.
- 2026-07-02: full critical code review against the dissertation proposal; fixed a draft-cap fence bug and a mutual-model stale-clobber bug; added password eye toggle; Phase 6 built end to end (LangGraph port, input/output rails, Planner approval gate, summon/dismiss) with three live-testing fixes (Motivator summon blindness, summon-reserves-turn, verify.py legal-silence outcomes); concept-question dead-zone fixed; Planner redesigned with two lanes (concept teaching vs planning) plus formatting-preserving truncation and markdown rendering in the UI. 99 tests, all verified live against real Bedrock.
- 2026-07-06: five behaviour fixes from live testing (dead-silence Planner fallback redesign, Solver gate loosened, Motivator suppressed during explicit help requests, post-solve re-run no-op fix, latency instrumentation) plus Docker sandbox library support (numpy/pandas/matplotlib/sympy/pytest image) and a UI rename ("Group session" -> "Personal chat"). Group chat built end to end (the primary dissertation feature: create-with-brief, join-by-code, invite-only agent participation, per-member belief isolation, agent_offer raise-the-hand mechanism). Career guidance mentor built (reads profile + open learner model + chat history, evidence-honest). 109 -> 121 tests. Same day, second round: Critic's passing-run trigger made hard so success is never met with silence; explicit hint requests now reserve the turn for the Solver as graduated hint-giver. 121 -> 125 tests.
- 2026-07-07: multi-language runtimes (Python/Java/C/R, each a hardened Docker recipe); cross-session memory (deterministic trace-mined session summaries, `memory.py`, ablation toggle); chat history (`/api/history`, replay any past session read-only); settings page (6 themes, personalization, feedback-mode toggles, studio display prefs, honest not-connected LMS placeholders, later removed); `groupchat.md` feature guide + test cases. 125 -> 139 tests. Same day, bug-fix round: settings auto-save fix (prefs were only saved on explicit click, causing resets), custom theme background artwork (SVG motifs per theme), integrations card removed, history filtered to meaningful sessions with AI-generated titles. 139 -> 147 tests.

### Iteration 1, 2026-07-13 (this session, this machine)
- Objectives: fresh-machine environment setup (this repo lives at a new flat path on a new machine), full live re-verification of every feature, fix whatever live testing surfaced, replace WORKDONE.md with this STATE.md going forward.
- Changes implemented:
 - Installed the conda env `learnloop` (Python 3.12) at `S:\Anaconda\envs\learnloop`, `pip install -e ".[web,dev]"`. Confirmed 147 tests green at the start of the session.
 - Live-tested end to end: group chat with two real accounts (Alice/Bob), personal chat, guardrails (input rail block), the HITL Planner approval gate, hint/solver reservation, chat history, cross-session memory, settings, career guidance. Wrote `meetingnotes.md` for the supervisor meeting documenting all of this.
 - Shipped 7 author-requested fixes (147 -> 157 tests), all live-verified against real Bedrock:
 1. Group composer textarea styling (`app.css`): `#g-input` now shares the `#composer-input` rules, full-width flex layout instead of a cramped fixed box.
 2. `code_updated` trace events now carry the acting member's name in group sessions (`orchestrator.set_code` gained a `learner` param; group/app routes pass it); the chat divider now reads "Alice updated the shared code" instead of an anonymous line.
 3. The synthetic driver message written when a group accepts an agent's offer is now flagged `hidden: true` (`orchestrator.step` gained a `hidden` param); it stays in the trace for audit but the chat window skips rendering it as a bubble.
 4. Silence rescue: when every bid in a turn abstains or floors, the Motivator is invoked once more as an isolated rescue call (still content-blind, plus a boolean "rescue" line in its context), with decision reason `silence_rescue`. New config `silence_rescue`, default false; group sessions force it on (so a group is never left in dead silence); personal sessions keep first-class logged silence as before.
 5. `/hint` now works inside group chat: new route `POST /api/group/{gid}/hint` and `GroupSession.hint()` (bumps the ladder by one, then reserves the turn for the Solver same as personal chat); the client now parses `/hint` as a command and shows a small toast listing recognised slash-commands for anything else unrecognised.
 6. Per-group agent-mode toggle (`GroupSession.agent_mode`, route `POST /api/group/{gid}/mode`, new trace event `group_mode_changed`, a header button in the UI): in "agent mode" every message runs a full studio turn and auto-speaks (Debugger on a failing run, Critic on a passing one) via hidden driver messages with no extra bubbles; "chat mode" (the default) stays invite-only via `/learnloop`.
 7. Three behaviour fixes: draft caps raised 80->160 (prose) and 200->280 (with code) because Debugger messages were being clipped mid-thought; a new confusion-intent keyword list (`_CONFUSED`: "i don't get it" etc.) reserves the turn for the Planner's teaching lane with tags confusion/concept/hard (an explicit hint request still wins over confusion if both are present); Solver direct-answer unlock as described in section 5 above.
 8. Bid JSON parsing robustness: `_parse_json` now uses `strict=False` (tolerates raw newlines embedded in JSON string values, a real cause of parse failures), logs the raw model text whenever a parse fails, and `_call` now retries the bid call once automatically if the model's output is unparseable (the retry is budget-counted and its cost-ledger purpose is suffixed `_retry` so it is visible in the ledger, not hidden).
 - Docs: `meetingnotes.md` written (supervisor meeting notes); `WORKDONE.md` superseded by this `STATE.md` (WORKDONE.md deletion is handled by the calling session, not this one); `.claude\launch.json` `runtimeExecutable` fixed to point at `S:\Anaconda\envs\learnloop\python.exe` for this machine.
- Files modified: `src/learnloop/web/static/app.css`, `src/learnloop/orchestration/orchestrator.py`, `src/learnloop/web/group.py`, `src/learnloop/web/app.py`, `src/learnloop/web/static/app.js`, `src/learnloop/config.py`, `src/learnloop/agents/bidder.py`, `src/learnloop/orchestration/eligibility.py`, `src/learnloop/orchestration/bid.py`, `.claude\launch.json`, plus new `meetingnotes.md`. (Full diff stat available via `git diff --stat` on the working tree; not reproduced here.)
- Bugs / issues discovered (live testing, both same day, both fixed):
 1. Intermittent silent turn on the very first message of a personal session: the Planner's bid came back with `wants_to_speak: false` and an empty draft even though the model had generated about 800 output tokens. Root cause: `_parse_json` in `bidder.py` silently coerced any malformed bid JSON into an abstain for the whole batch, so a JSON parsing hiccup (a raw newline inside a string value, which the strict JSON parser rejects) looked identical to a genuine "nobody wants to speak" result.
 2. Approval-gate keyword false positive: the message "ok i understand functions now, what should i work on next" matched the `_LEARNING` keyword "understand", so a planning proposal got mis-tagged `concept` and skipped the HITL approval gate it should have hit. This dilutes the approval-gate ablation condition for the study.
- Fixes applied:
 1. Root cause: strict JSON parsing rejects embedded raw newlines that the model sometimes emits inside string values, and a parse failure was indistinguishable from a real abstain. Solution: `_parse_json` now parses with `strict=False`; parse failures are now logged with the raw model text; `_call` retries the whole bid call once automatically when parsing fails, with the retry counted against the session budget and labelled `_retry` in the cost ledger. Verification: the previously-flaky first-message scenario was re-run manually multiple times against real Bedrock with no repeat of the silent-abstain behaviour; the 157-test offline suite (which stubs the LLM) still passes, confirming no regression to the parsing contract for well-formed JSON.
 2. (Keyword false positive: this was flagged for tightening but not shipped as a code change this session; see "Remaining known issues" below, treat as still open unless a later session confirms the keyword list was narrowed.)
- Refactoring: none beyond what is described in the fixes above.
- Decisions made: WORKDONE.md is retired in favour of this STATE.md as the single project-memory file, per the author's explicit decision this session (per-phase `Phase-i.md` docs, `multi-agent-architecture.md`, and `groupchat.md` remain as detailed references, they are not being retired). Silence rescue is scoped to group sessions by default rather than turned on everywhere, because personal-session first-class silence is itself a tested, meaningful signal the study wants to keep observing; forcing a rescue everywhere would remove that data point.
- Remaining known issues: the approval-gate "understand" keyword false positive described above is flagged but not yet fixed in code, revisit the `_LEARNING` keyword list in `orchestrator.py` to require a fuller phrase match rather than a bare substring; all items in section 6's "known-unfixed" list above still stand (`winner_polish` dormant, anonymous-session model keying mismatch, correction-keyword false positives, in-memory sessions never expiring, in-memory HITL checkpoints, paraphrase-evadable rails, `is_overcomplete` def+return bypass).
- Pending tasks / next steps (ordered):
 1. Recruit classmates for the multi-user pilot this week: separate accounts, real group sessions (2-3 members), check per-member belief isolation and the join-by-code flow across machines.
 2. Trial an open-source bid (and possibly main) model via the Bedrock Mantle endpoint (candidates: Nemotron, Gemma-class) and compare bid-JSON reliability and answer quality against Sonnet 4.6.
 3. Tighten the `_LEARNING` keyword list so "understand" alone does not mis-tag a planning proposal as a concept answer.
 4. Eventually: Phase 7 (engagement/equity detection, participation entropy/Gini), Phase 8 (faithfulness judge, metric export), Phase 9 (pilot -> main study -> analysis).
- Blockers: none.
- Verification performed this session (live, against real Bedrock and Docker, not just the offline test suite): named code-update divider confirmed in the group chat transcript; hidden driver message confirmed absent from the rendered transcript while present in the raw trace; `/hint` in group chat confirmed eligibility `["solver"]`; an agent-mode message expressing confusion confirmed routed to the Planner's concept-teaching lane; a passing run after a fix confirmed a Critic congratulation citing real run output; the agent-mode toggle button and its persisted note confirmed in the UI; the composer textarea confirmed full flex width. Full offline suite: 157 passed in 6.59s (`conda run -n learnloop python -m pytest -q`).

### Iteration 2 - 2026-07-26 (this machine)

Objective: eleven numbered author requests from live use of the group chat, plus
a written answer on model choice. Tests 157 -> 175, all passing offline. Every
item below was implemented and verified; live verification used real Bedrock and
real Docker unless stated.

New files this iteration:
- `src/learnloop/execution/harness.py` - the agentic test terminal.
- `src/learnloop/web/rehydrate.py` - rebuild a live session from its trace.
- `src/learnloop/web/live.py` - behaviour shared by personal and group sessions.
- `tests/test_harness.py`, `tests/test_rehydrate.py`.
- `test_questions.md` - five scripted two-student test sessions.
- `model-choice.md` - the Opus vs Sonnet vs open-source answer.

Changes, by request number:

1. Responsive sidebar. `app.css` hid the sidebar below 900px with no
 replacement, so snapping the window to one side removed all navigation (a
 1920 display at 125% Windows scaling is 1536 CSS px, so a half-snap is ~768).
 Now an off-canvas drawer: fixed sidebar translated off screen, a `#btn-nav`
 hamburger shown only below the breakpoint, a `#nav-scrim` backdrop,
 `.app.nav-open` driving both, and close on nav-select / scrim click / Escape.
 A 560px breakpoint handles very narrow windows. z-index sits below the
 existing modal(50)/toast(60) ladder: scrim 41, sidebar 42, toggle 44.
 TWO THINGS A FUTURE SESSION MUST NOT UNDO: the base-state rules for
 `.nav-toggle`/`.nav-scrim` must stay ABOVE the media queries in the file
 (same-specificity rules resolve by source order, so a later `display:none`
 silently beats the query), and the open state must be
 `transform: translateX(0)` not `transform: none`.
 Verified at a 760px viewport: all six nav items reachable, drawer moves
 between -262px and 0, scrim opacity 1.
 Note for anyone verifying layout in the preview pane: `document.hidden` is
 true there, so CSS transitions are frozen at their start value and a
 mid-transition measurement looks like a broken rule. Set
 `element.style.transition = 'none'` before measuring.

2. Em dashes removed. 143 across `index.html`, `app.css`, `app.js` and the
 user-facing Python (rails, careers, titles, mail, app, prefs, group,
 session), plus 36 in the prompt text (`personas.py`, `prompts.py`,
 `bidder.py`) which was the actual reason agents kept writing them back into
 chat. A shared `WRITING_STYLE` block now goes to every persona via
 `system_for()`. Two regressions the sweep caused are in the bug log above.

3. "Agent is thinking" indicator. `showThinking`/`hideThinking` in `app.js`
 replace the old personal-only `showTyping`; a `.thinking` bubble with
 staggered bouncing dots and a shimmering gradient label cycling four honest
 phases, `prefers-reduced-motion` respected. Wired into every path that
 actually invokes an agent in BOTH views (personal message/run/hint, group
 invoke/contribute/hint, agent-mode message, agent-mode run) and deliberately
 NOT shown for chat-mode group messages, which spend nothing.

4 and 6. Session persistence and resume (the largest change). Sessions and
 groups lived only in `SessionManager._sessions` / `GroupManager._groups`, so a
 reload turned a session into a read-only history entry and a restart expired
 every join code. `web/rehydrate.py` now rebuilds a live session from its
 append-only trace, on the project's own premise that the trace is the single
 source of truth:
 - `restore_orchestrator()` replays task, code, language, hint ladder, turn
 index, conversation history, speak counts, `last_motivator_turn`, standing
 dismissals, the cost ledger, AND `bidder.calls` (so a resumed session does
 not get a fresh LLM budget).
 - `session_from_trace()` / `group_from_trace()` rebuild the wrappers;
 `index_join_codes()` maps every past group's code to its id by reading only
 the FIRST line of each trace, which needed a new
 `JsonlTraceStore.load_first()`.
 - Wiring is deliberately minimal-diff: `_require()` and `_require_group()`
 rehydrate on a miss, so every existing route works on a resumed session
 with no route changes, and `GroupManager.join()` falls back to the trace
 index when a code is not in memory. New `GET /api/session/{sid}` lets
 History adopt a past session as the live one.
 - History UI now RESUMES on click (groups reopen in the group view) and only
 falls back to the read-only replay when resume is refused.
 Deliberate non-restorations, both in the module docstring: run evidence that
 predates the current code stays dropped (the stale-evidence rule, which is
 the whole reason grounding means anything), and a pending HITL approval is
 not resurrected because the LangGraph checkpointer is in-memory. Baseline
 (Condition A) sessions are deliberately NOT resumable: silently rebuilding
 their history would muddy a controlled comparison.
 Verified live by actually killing and restarting the server: a pre-restart
 group rejoined by its lowercased code and came back with its title, both
 members, `agent_mode=True` and the pre-restart transcript; and a personal
 session written by a PREVIOUS server process (13 July) resumed over HTTP with
 hint_level 1, its code, its $0.0777 cost ledger and `last_run` intact, then
 ran a new turn at turn=8 in which the Planner referred back to the earlier
 conversation.

5. Group chat moved above Personal chat in the sidebar nav.

7. Agentic test terminal. The sandbox pipes the program in on stdin, so code
 calling `input()` hit `EOFError`, and with no terminal in the UI the agents
 were telling learners "the environment cannot let you type anything".
 - `Sandbox.run()` gained an optional `stdin`. When feeding stdin the program
 can no longer travel on stdin, so it is delivered base64-encoded inside the
 shell command (`echo <b64> | base64 -d > /tmp/main.py && python -I
 /tmp/main.py`). base64 is the security point: its alphabet cannot break out
 of the shell word, so hostile code still cannot escape. NOTHING is mounted
 and no hardening flag changes; new `LANGUAGES` fields `file` and `exec`
 make this uniform across python/java/c/r, and a test asserts the flag
 parity between the two delivery routes.
 - `execution/harness.py` detects input-reading code per language, asks the
 cheap bid model for stdin fixtures (with deterministic padded fallbacks if
 the model is unreachable or unparseable), runs one sandbox execution per
 fixture, and produces a per-case report.
 - Honesty rules: FAILED requires hard evidence (non-zero exit or timeout);
 the model's own "expected" note is context for the agents, never an
 assertion; short fixtures are INCONCLUSIVE; every fixture is written to the
 trace so any case an agent cites is reproducible.
 - Plumbing: `TurnState.test_report`, `context._run_summary` prefers it,
 `orchestrator.last_report` and `_run_agentic_tests()` (one
 tool_call/tool_result pair so grounding still points at a real event id),
 and the suite's representative `ExecutionResult` (first real failure, else a
 pass) keeps eligibility, arbitration and the stale-evidence rules working
 unchanged. A new `EXECUTION_FACTS` persona block bans the
 environment-blaming narrative outright.
 Verified live in a group turn: a two-prompt program was tested against 4
 model-generated fixtures, all passed, and the Critic congratulated the
 students while spotting the real Two Sum bug (an index pairing with itself);
 a divide-by-typed-number program failed 2 of 4 cases (ZeroDivisionError on 0
 people, ValueError on "abc") and the Debugger discussed exactly those cases
 with an analogy and a Socratic question, never mentioning the environment.

8. Multi-language sandboxes in group chat: `GroupSession.set_language()`,
 `language` accepted on the group `/code` and `/run` routes, a `#g-lang`
 selector in the group editor bar, the filename label tracking the language,
 and `orchestrator.set_language()` now records who switched it. Group and
 personal language behaviour are now identical.

9. Dedup of personal vs group (the author asked for a lot of thought here). New
 `web/live.py` holds what both kinds share: `run_snapshot()`, `engine_state()`
 (language, code, hint_level, last_run, test_report, cost, pending_approval,
 dismissed) and `guard()` (run an engine action, surface a fault into the
 trace as a `guardrail_trigger`). Both snapshots now spread `engine_state()`
 so the shared fields cannot drift; `_drive()` and `_group_turn()` both use
 `guard()`; the duplicate `_participated` helper was deleted in favour of
 `rehydrate.participated`; `SessionManager.create()` gained the same
 settings/llm/bid_llm/sandbox injection `GroupManager.create()` already had
 (which also made the new tests fast and fully offline). The behavioural half:
 `silence_rescue` now defaults true for BOTH modes rather than groups only, so
 the agents behave identically and only the invitation differs.
 A NOTE FOR THE NEXT SESSION: this was a deliberately conservative dedup. A
 full shared base class was considered and rejected because `Session.engine`
 is a string ("studio"/"baseline") while the engine object is `Session.agent`
 and `GroupSession.orch`, so unifying the attribute names would touch every
 call site for little gain. The remaining known duplication is the personal
 and group event renderers in `app.js` (two switch statements over the same
 trace event types), which is a safe follow-up.

10. `test_questions.md`: five scripted two-student sessions over LeetCode easy
 problems (Two Sum, Palindrome Number, Roman to Integer, Valid Parentheses,
 Merge Two Sorted Lists), each 10 to 16 turns with at least four escalating
 buggy versions, an `input()`-driven round for the agentic terminal, a
 confusion turn that must route to the Planner, an exhausted-ladder turn where
 the Solver may answer directly, and an expected-agent column for every turn.
 Every python snippet was executed against Python 3.12 before the file was
 written, so the stated errors are real interpreter output.

11. `model-choice.md`: the answer on Opus vs Sonnet vs Grok/GLM. Headline
 finding is in the bug log above. Recommendation: put both conditions on
 Sonnet 4.6 with one `.env` line; keep Grok and GLM out of the study's
 conditions (the model is a controlled variable, neither is on Bedrock, and
 "feels more human" is mostly a prompt property); trial an open-weight model
 on the bid stage only, as a cost ablation, watching JSON retry rate and
 remembering that the bid drafts ARE the agent messages.

Files modified this iteration: `execution/sandbox.py`, `execution/runner.py`,
`orchestration/orchestrator.py`, `orchestration/state.py`,
`orchestration/context.py`, `agents/personas.py`, `agents/bidder.py`,
`tutor/prompts.py`, `guardrails/rails.py`, `trace/store.py`, `config.py`,
`web/session.py`, `web/group.py`, `web/app.py`, `web/static/index.html`,
`web/static/app.css`, `web/static/app.js`, `tests/test_bid.py`,
`tests/test_languages.py`, `.env.example`.

Verification performed: full offline suite 175 passed. Live against real Bedrock
and Docker: the base64 stdin route (EOFError without stdin, clean run with it,
ValueError on a bad fixture); a full generated suite end to end in a group turn
with both a passing outcome (Critic) and a failing one (Debugger); group `/hint`
reserving the turn for the Solver with `hint_level` now present in the group
snapshot; join code surviving a real process restart; a 13 July personal session
resumed and continued; the off-canvas drawer at 760px with all six nav items
reachable in the new order.

Blockers: none. Note that two documentation subagents (STATE.md and the meeting
notes) were killed mid-run by the account's monthly spend limit, so this entry
was written directly and `meetingnotes.md` was NOT updated for iteration 2 at the
author's instruction.

### Iteration 3 - 2026-07-27 (this machine)

- Objectives: deploy LearnLoop to AWS with a live public HTTPS URL (not
 localhost), set up cost and model monitoring, and document all of it in a new
 `deployment.md`. Explicitly out of scope this session, at the author's
 instruction: the open-weight bid-model comparison (resume item 4 carried from
 iteration 2).

- Changes implemented:
 - Four design decisions, each chosen by the author from alternatives
 presented (full reasoning and rejected alternatives in `deployment.md`
 sections 2-4): compute on EC2 + Docker Compose with sibling sandbox
 containers, not ECS Fargate / App Runner / Lambda, because the app shells
 out to the `docker` CLI to run learner code and none of those three expose
 a Docker daemon to the app (the studio would boot but every `/run` would
 fail; supporting one would need a third `Sandbox` backend, a change to a
 load-bearing safety component, not a deployment detail). An Elastic IP plus
 a free DuckDNS hostname (`learnloopstudio.com`) plus Caddy for automatic
 Let's Encrypt TLS, no domain purchase (ACME will not issue a certificate for
 a bare IP, hence the hostname). The first deployment used an IP-derived
 `sslip.io` name and was switched to DuckDNS later the same day for
 readability; `provision.sh` still falls back to `sslip.io` when no hostname
 is set, and now preserves an existing one rather than regenerating it.
 An IAM instance role rather than copied static access keys (no
 AWS key exists on the server). SQLite on the mounted EBS volume rather than
 RDS (research artefacts are JSONL/JSON files regardless; the database only
 holds accounts, sessions and profiles).
 - New files: `Dockerfile` (application image, installs the `docker` CLI so
 the app can start sibling sandbox containers, three layers ordered so a
 source change does not reinstall dependencies), `.dockerignore`,
 `docker-compose.yml` (laptop-runnable base stack: socket mount + data
 volume), `docker-compose.prod.yml` (server overlay: Caddy + `awslogs` log
 driver + production env), `deploy/Caddyfile`,
 `deploy/iam-instance-policy.json`, `deploy/user-data.sh` (cloud-init
 bootstrap: Docker, compose plugin, 2 GiB swap, pre-pulls all four sandbox
 images, CloudWatch agent, Docker log caps), and `deploy/provision.sh` /
 `deploy.sh` / `monitoring.sh` / `logs.sh` / `backup.sh` / `stop.sh` /
 `start.sh` / `teardown.sh` (full inventory in `deployment.md` section 9.3).
 `src/learnloop/monitoring.py` (CloudWatch Embedded Metric Format emitter)
 plus `tests/test_monitoring.py` (7 tests). `deployment.md` itself, about 12
 sections, now the authoritative deployment reference (not duplicated here).
 - Engine changes: `config.py` gained `cookie_secure`, `deployment_env`,
 `metrics_enabled`, `metrics_namespace`, plus a comment on `app_base_url`
 noting it must be the live URL once deployed. `web/app.py` gained
 `GET /health` (cheap liveness, deliberately touches nothing) and
 `GET /health/deep` (readiness: database, sandbox, AWS credential source,
 returns 503 on any failure); the session cookie now honours
 `cookie_secure`; `configure_metrics()` runs at startup. Monitoring wired
 into five call sites: `costs.py` `record_call` (every billable LLM call),
 `execution/sandbox.py` (run outcome, plus a separate `sandbox_error` metric
 for "the sandbox could not start" as distinct from the learner's code
 merely failing), `orchestration/orchestrator.py` (`_report_turn` at both
 arbitration-decision emit sites, plus guardrail input/output),
 `agents/bidder.py` (bid JSON retry). `.env.example` and `.gitignore`
 updated (`deploy/*.pem`, `deploy/*.env`, `backups/` ignored).
 - Design rule: metrics are off by default (`metrics_enabled=false`), so the
 offline test suite and every laptop run are unaffected and no engine
 behaviour depends on monitoring being on. Metric dimensions are
 deliberately limited to `Env` and `Engine`, because every distinct
 dimension-value combination is a separately-charged CloudWatch metric;
 high-cardinality detail (session id, turn, model, purpose) rides along as
 ordinary log fields instead. EMF (log-derived metrics) was chosen over
 `boto3.put_metric_data` because the latter costs money per call and, more
 importantly, is a network call on the turn path, so a slow or throttled
 CloudWatch endpoint would add latency to a learner's turn.
 - Live deployment, all verified, not assumed (full record in `deployment.md`
 section 12): account 047597258562 (us-east-1), instance
 i-0771a251f39be25a5 (t3.small, 30 GiB gp3 encrypted), Elastic IP
 3.216.241.208, hostname learnloopstudio.com, security group
 sg-06ca09e0ab05c3814, role learnloop-instance-role. Live URL:
 https://learnloopstudio.com. Deployed from commit `abfecbb` with 81
 uncommitted files (the working tree, not just the commit, is what gets
 deployed, deliberately, since this is a research artefact iterated on
 daily; `deploy.sh` prints the SHA and file count every run so a trace can
 be tied back to a version). Cloud-init bootstrap measured at 162 seconds.
 Let's Encrypt certificate issued via `tls-alpn-01`, `ssl_verify_result 0`.
 `/health/deep` reports `"source": "iam-role"`, proving instance-role
 credentials resolve from inside the container (this depends on
 `HttpPutResponseHopLimit=2` on the instance metadata options, since a
 container is one network hop further from the metadata service than the
 host).
 - End-to-end live test: registered an account over HTTPS with a Secure
 cookie, ran buggy code (average of an empty list), the sandbox produced a
 real `ZeroDivisionError`, eligibility triggered the Debugger, arbitration
 selected it with score 0.9, turn latency 5489 ms, and the Debugger answered
 Socratically, grounded in the real interpreter output, without giving the
 fix away. Trace written to the persistent volume with 17 events. Cost
 ledger $0.022926 for the session (4212 input, 686 output tokens on Sonnet
 4.6, about $0.011 per turn). Redeploy measured at 13 seconds for a no-op
 change, with traces and the SQLite database intact across it.
 - Monitoring stood up: 13 application metrics and 4 host metrics live in
 CloudWatch, 6 alarms, 1 dashboard (`learnloop`), a $40/month budget with
 alerts at 50/80/100% of actual spend plus 100% of forecast, and a cost
 anomaly subscription at a $5 daily-impact threshold. Instance at rest: 533
 MB of 1913 MB memory, 7.6 GB of 30 GB disk.
 - Study-validity partial fix: `deploy/server.env` sets both
 `LEARNLOOP_MODEL` and `LEARNLOOP_BID_MODEL` to
 `global.anthropic.claude-sonnet-4-6`, so the DEPLOYED instance no longer
 has the Condition A/B model confound flagged in iteration 2
 (`model-choice.md`). The laptop `.env` is unchanged and still has the
 confound; see Remaining known issues.
 - Offline test suite grew from 175 to 182 (the 7 new tests are
 `tests/test_monitoring.py`); re-run this session with
 `conda run -n learnloop python -m pytest -q`: 182 passed in 21.23s.

- Files modified: `src/learnloop/config.py`, `src/learnloop/web/app.py`,
 `src/learnloop/costs.py`, `src/learnloop/execution/sandbox.py`,
 `src/learnloop/orchestration/orchestrator.py`,
 `src/learnloop/agents/bidder.py`, `.env.example`, `.gitignore`. New:
 `Dockerfile`, `.dockerignore`, `docker-compose.yml`,
 `docker-compose.prod.yml`, `deploy/` (11 files, see `deployment.md` 9.3),
 `src/learnloop/monitoring.py`, `tests/test_monitoring.py`, `deployment.md`.

- Bugs / issues discovered: five infrastructure-provisioning failures, all on
 this Windows machine, all with error messages that pointed away from the
 real cause (exact error text in `deployment.md` section 10, condensed into
 the bug log in section 6 above):
 1. IAM rejected `deploy/iam-instance-policy.json` with
 `MalformedPolicyDocument`.
 2. Every `file://` argument to the AWS CLI failed "No such file or
 directory" for files that existed.
 3. The SSM AMI-id lookup returned `InvalidParameters` containing a mangled
 Windows path.
 4. `ssh` refused to start with "Bad configuration option: strictmodes".
 5. The public health check in `deploy.sh` failed with a schannel TLS error
 against a deployment that was, in fact, healthy.

- Fixes applied:
 1. Root cause: the policy JSON had `"Comment"` fields; IAM policy JSON is a
 strict grammar that rejects unknown keys rather than ignoring them.
 Solution: removed the `Comment` fields, moved the explanations into
 `deployment.md`. Verification: the policy applied and the instance role
 was created; confirmed working later when `/health/deep` returned
 `"source": "iam-role"`.
 2. Root cause: the Windows AWS CLI is a native binary and cannot resolve Git
 Bash's MSYS path form (`/c/Users/...`). Solution: a `winpath()` helper
 that runs the path through `cygpath -m` before handing it to the AWS CLI.
 Verification: subsequent AWS CLI calls using local JSON files as
 `file://` arguments succeeded.
 3. Root cause: Git Bash's MSYS layer rewrites any argument that looks like a
 Unix absolute path into a Windows path before handing it to a native
 binary, so the SSM parameter name `/aws/service/...` was mangled; the
 same mechanism would have silently broken every CloudWatch log-group
 argument (`/learnloop/app`). Solution: `MSYS2_ARG_CONV_EXCL='/aws;/learnloop'`,
 arrived at after two follow-on traps (`'*'` also disables conversion for
 `git.exe`, which then cannot read a `-C /c/Users/...` argument and exits
 128, and under `set -o pipefail` that killed the deploy script silently
 mid-run; and the prefix list must not have trailing slashes or a bare
 `/learnloop` argument still gets mangled). Verification: the AMI resolved
 correctly and the log groups were created under the intended names.
 4. Root cause: `StrictModes` is an sshd (server-side) option that had been
 passed to the `ssh` client to try to sidestep Windows key-permission
 checks. Solution: removed it; the actual fix is locking the `.pem` file's
 NTFS ACL with `icacls <key> /inheritance:r` then
 `icacls <key> /grant:r "<user>:(R)"`, since `chmod 600` is a no-op on
 NTFS and OpenSSH aborts rather than warns on a key other principals can
 read. Verification: `ssh -i deploy/learnloop-key.pem ec2-user@3.216.241.208`
 connected.
 5. Root cause: Windows ships a curl built against schannel rather than
 OpenSSL, and it failed this particular TLS handshake even though the
 certificate was valid and both a browser and PowerShell reached the site
 without issue. Solution: `deploy.sh` now runs the public health check
 from the instance itself rather than from the Windows dev machine, which
 is also a stricter test (the request still leaves the host, resolves the
 public hostname, and comes back in through Caddy on 443). Verification:
 the instance-side check returned a healthy `/health/deep` response.

- Refactoring: none. This session added a deployment layer around the
 existing engine; no engine module was restructured.

- Decisions made:
 - The four compute/TLS/credentials/database decisions listed under Changes
 implemented above, each with alternatives presented and the author
 choosing (see `deployment.md` sections 2 to 4 for the rejected
 alternatives, e.g. Lightsail, ECS-on-EC2, Docker-in-Docker, a filtering
 Docker-socket proxy, RDS).
 - `--workers 1` on uvicorn is now an explicit, documented constraint rather
 than an implicit assumption. Previous state: true of the code before this
 session, but not written down anywhere as a deployment constraint. New
 state: documented in `deployment.md` section 2.4 and set in the
 Dockerfile's `CMD`. Reason: live sessions, groups and the mutual-model
 registry are in-process singletons (see the section 6 bug-log addition
 above), and the app is now behind a reverse proxy where "just add workers"
 is the obvious wrong move to make under load.
 - Docker socket access from the app container (root-equivalent on the host)
 is accepted deliberately rather than avoided: the alternative
 (Docker-in-Docker) needs `--privileged`, which is worse, and a filtering
 socket proxy was rejected since the app legitimately needs
 `POST /containers/create`, and any proxy allowing that also allows
 creating a privileged container.
 - Credentials via IAM instance role rather than static keys, and the
 metadata hop-limit fix (`HttpPutResponseHopLimit=2`) needed specifically
 because the app runs one network hop further from the metadata service
 inside a container than it would on the bare host.

- Remaining known issues (condensed from `deployment.md` section 11, full
 detail there):
 - Email verification does not work without `LEARNLOOP_RESEND_API_KEY`;
 verification emails print to the container log instead of sending.
 Registration still succeeds and signs the user in, so this does not block
 a pilot, but must be set before recruiting properly.
 - The live URL is a bare IP in DNS clothing
 (`https://learnloopstudio.com`), genuinely TLS-secured but looks
 untrustworthy to a participant; buy a domain for the real study (one line
 in `deploy/server.env`).
 - The first deployment used ROOT account access keys, which cannot be
 scoped or restricted by policy. The author intends to create an IAM user
 and switch after this first deployment (see Pending tasks below).
 - One instance, no redundancy; single uvicorn worker, so no horizontal
 scaling without adding shared state first (see Decisions made above).
 - CloudWatch log retention is 30 days and the logs contain learner
 messages, so CloudWatch is now a second location for participant data
 alongside the trace files; needs checking against the ethics approval's
 data-handling terms.
 - Bedrock model invocation logging (full prompt/completion logging) is
 deliberately NOT enabled, to avoid a third full copy of participant text;
 flagged as an ethics decision for the author, not made unilaterally.
 - The Condition A/B model confound from iteration 2 is fixed on the
 deployed server but NOT yet in the local `.env`; see Pending tasks item 2
 below.
 - Carried forward unchanged from earlier iterations: everything in section
 6's "known-unfixed" list, and the four items in the "Still open,
 deliberately" line at the top of this file.

- Pending tasks / next steps (ordered, also reflected in Resume Here):
 1. Three AWS console steps: confirm the SNS subscription email
 (vdharanteja@gmail.com), or alarms cannot be delivered; activate the
 "Project"/"CostCentre" cost allocation tags in Cost Explorer; create an
 IAM user and delete the root access key.
 2. Apply `LEARNLOOP_MODEL=global.anthropic.claude-sonnet-4-6` to the LOCAL
 `.env` (already done on the server).
 3. Run the five scripted sessions in `test_questions.md` against the live
 URL with a second real person.
 4. Multi-user pilot: 2 to 3 classmates on the live URL, separate accounts,
 real group sessions, per-member belief isolation, join-by-code across
 machines.
 5. Set a Resend API key before recruiting participants properly.
 6. Optional cost work: open-weight bid-model trial (unchanged, still
 deferred).
 7. Then Phase 7.

- Blockers: none for further development. Operationally, the SNS alarm
 subscription is unconfirmed, so none of the 6 CloudWatch alarms can
 currently deliver until it is confirmed in the author's inbox.

- Verification performed this session: `deployment.md` sections 5 to 9 and 12
 record commands actually executed against a real AWS account with their real
 output (not estimated), including the live end-to-end studio turn described
 above, the `/health/deep` credential-source proof, the 13-second no-op
 redeploy with data intact, and the CloudWatch metric/alarm/dashboard/budget
 counts. Locally, the full offline suite was re-run this session:
 `conda run -n learnloop python -m pytest -q` -> 182 passed in 21.23s,
 confirming the monitoring wiring (off by default) does not affect existing
 offline-tested behaviour.

### Iteration 5 - 2026-07-28 (this machine)

Note on numbering: this file's Resume Here, bug log and phase table already
refer to a 2026-07-27 second-work-block session (the redesign, second round of
deployment work, 11 UI fixes, RQ1-3 live checks) as "iteration 4", but no
`### Iteration 4` entry was ever appended to this log. That gap predates this
session and is not reconstructed here; numbering below continues from 4.

- Objectives: fix seven UI problems the author found in live use (group and
 personal composer clipped below the viewport; profile pictures invisible to
 teammates and machine-bound; no pictures anywhere in group chat; "the arena
 is quiet" interface text; sidebar collapsing to nothing plus duplicated nav;
 the login robot rendered outside the window; three gradient-filled SVG logo
 marks). Full write-up in `docs/phases/Phase-UI-fixes-2026-07-28.md`; this
 entry summarises at STATE.md's usual level of detail rather than repeating it.
- Changes implemented:
 - Design decision, author chose from three options presented, on where
 profile pictures live: (A, chosen) a file on disk plus a small descriptor
 row in the database; (B) a base64 data-URL column on `users`; (C) inside
 the existing prefs JSON store. A wins because the group snapshot is
 polled every 2.5s and carries every member, so a descriptor is a few
 bytes per member per poll where a data URL would be hundreds of KB per
 member per poll, and `data/` is already the bind-mounted volume on EC2 so
 pictures survive a redeploy with no deployment change.
 - New `src/learnloop/web/avatar.py` (format decided by the file's magic
 number, not its label; 400 KB cap after client-side crop/downscale to
 256px; path-traversal-safe learner ids; one picture per learner on disk
 under `data/avatars/`); new `Avatar` table in `web/db.py`; avatar routes
 plus `_public_user()`/`_with_avatars()` in `web/app.py` (descriptors
 attached to the group snapshot at response time, never stored on the
 group itself, so a later change propagates instead of going stale);
 `static/avatars.js` rewritten to read the server descriptor instead of
 `localStorage`, with the photo layered over the drawn creature so a 404
 shows the creature rather than a broken image. New `tests/test_avatar.py`
 (27 tests).
 - Pictures now render beside names in the members list, Users tab, join
 divider and every learner message, repainted in place only when a
 descriptor actually changes (so the 2.5s poll does not restart image
 downloads mid-transcript). Agent messages keep their coloured initial
 since the six voices are already colour-encoded.
 - Composer layout fix (personal and group chat both): `.main` was
 `height: 100vh` inside the grid's second row (below the header), and
 `.app { overflow: hidden }` cut off anything past the fold. Fixed with
 `.main { height: 100% }`, `.app` rows of `auto minmax(0, 1fr)` (a bare
 `1fr` track floors at min-content and would push a tall column past the
 viewport again), and `overflow-y: auto` on `.main`. Side effect fixed for
 free: Home, Career, History and Settings could not scroll at all before.
 - "The arena is quiet" interface text replaced with the Loopy ask-bubble
 component in a calmer visual key; the underlying mechanism (accepting
 spends the LLM call) is unchanged.
 - Sidebar: My profile/Settings removed (already reachable from the account
 menu behind the picture); no longer collapses to zero width, minimises to
 a 64px icon rail instead (the Copilot pattern); emoji replaced by a
 monochrome single-stroke icon set on `currentColor`.
 - Login robot: `redesign.css` had `.auth-art > * { position: relative }`
 overriding `.auth-orb { position: absolute }`, turning three decorative
 orbs into in-flow grid rows of 320+280+220px; fixed with a
 `:not(.auth-orb)` exception, a two-column layout, `overflow-y: auto` on
 the fixed screen, and a viewport-relative robot size.
 - `Logo.png` is now the brand mark in the header, sidebar and login card,
 and the favicon, replacing three gradient-filled SVG marks.
 - Separate author ask, no gradient fills anywhere: `--brand-grad` kept as a
 token name, redefined once per theme to that theme's flat brand colour,
 rather than editing every rule that referenced it.
- Files modified: new `src/learnloop/web/avatar.py`; `web/db.py` (new
 `Avatar` table); `web/app.py` (avatar routes, `_public_user`/
 `_with_avatars`); `static/avatars.js` (rewritten); `static/app.css`,
 `redesign.css`, `redesign.js`, `index.html`; new `tests/test_avatar.py` (27
 tests); `Logo.png` and `static/logo.png` added. Full list in
 `docs/phases/Phase-UI-fixes-2026-07-28.md`.
- Bugs / issues discovered: the seven items above, each with measured
 before/after geometry in `docs/phases/Phase-UI-fixes-2026-07-28.md` (for
 example, composer bottom at y=783 in a 720px viewport before the fix,
 exactly 720 after; `.auth-art` measured 1355px tall before the login fix,
 robot 159px below the fold). Two more found while fixing them, not
 author-reported: `redesign.js` read `window.State`/`window.Group`, always
 `undefined` because `app.js` declares both with `const` and a top-level
 `const` in a classic script lives in the lexical environment, not on
 `window` (symptoms: header avatar always drew a stranger, account menu
 never showed the signed-in name, Users tab always claimed the group was
 empty, Home stats strip always read zero); and a residual page-background
 gradient plus a themed swatch grid still using gradients, contrary to the
 separate no-gradients ask.
- Fixes applied: mechanism for each of the seven is under Changes implemented
 above (root cause/solution/verification per item in
 `docs/phases/Phase-UI-fixes-2026-07-28.md`). `window.State`/
 `window.Group`: root cause as above; solution was typeof-guarded accessors
 reading the lexical bindings directly instead of a `window.` property;
 verified the header avatar, account-menu name, Users-tab count and Home
 stats strip all now reflect the real signed-in state. Overall verification:
 full offline suite 215 passed (188 before, +27 new avatar tests). In a real
 browser against the running server: composer position measured at
 1280x720, 1100x560 and 480x800 (fixed each time); login layout at the same
 three sizes; the 64px rail measured with the stage reflowing 1044px to
 1216px; a 1600x1000 photo uploaded through the real UI and confirmed
 centre-cropped to 256x256; a second account (Bo Peerson, `user_14`)
 registering, joining by code and seeing the first account's photo in three
 places; an out-of-band picture change reaching that open session within one
 poll with no reload; upload rejection paths (wrong format, oversize)
 confirmed returning 400.
- Refactoring: `static/avatars.js` effectively rewritten (server descriptors
 replace `localStorage` entirely) rather than patched in place.
- Decisions made: avatar storage architecture as above (disk file plus a
 small DB descriptor, author's choice A of three). Recorded once here as a
 project convention because it recurs in iteration 6: a brand-new table
 rather than new columns on an existing one, because
 `Base.metadata.create_all` adds missing tables automatically but never adds
 missing columns, so extending `users` would need a hand-written migration
 against both the dev SQLite file and the deployed Postgres, and a new table
 needs neither.
- Remaining known issues: a harness caveat for future sessions, not an app
 bug: the Claude Code preview pane does not composite frames, so screenshots
 are unavailable and CSS transitions never advance, which makes any
 measurement of an animated property read as stale unless transitions are
 disabled first for that one measurement (the sidebar rail width and the
 per-theme nav colours both looked broken for exactly this reason and were
 confirmed correct once transitions were disabled). Everything in sections 6
 and 8 of this file otherwise carried forward unchanged; the avatar item
 previously in the "still open" line at the top of this file is resolved as
 of this iteration, see Resume Here.
- Pending tasks / next steps: `Phase-UI.md` was not updated to describe the
 avatar feature (carried forward as documentation debt, section 8);
 otherwise the standing deployment/pilot queue from iteration 3 is
 unchanged, this session did not touch deployment.
- Blockers: none.
- Verification performed this session: see Fixes applied above and
 `docs/phases/Phase-UI-fixes-2026-07-28.md` in full for the per-item root
 cause/solution/verification. Test data left behind, safe to delete: two
 throwaway accounts (`uifix-a-...@learnloop.test` /
 `uifix-b-...@learnloop.test`, password `testpass1234`), one group ("UI
 layout probe", code `RRYSRN`) and their two files in `data/avatars/`.

### Iteration 6 - 2026-07-30 (this machine)

- Objectives: fourteen author-reported items covering navigation, a new
 onboarding questionnaire that feeds real co-evolution beliefs, reducing the
 six-theme system to one, and a responsive side-snap fix; then deploy the
 result to https://learnloopstudio.com.
- Changes implemented (grouped; no run/verify doc exists yet for this
 session, see Pending tasks below):
 - Four design decisions, each presented with alternatives, author chose in
 every case: (1) which extra onboarding questions beyond
 name/experience/goals/interests/languages: chose hardest topics with
 per-topic confidence, plus how the learner likes to be taught (tone and
 hint depth); rejected study context (course/deadline/hours per week) and
 career direction. (2) whether answers become real open-learner-model
 beliefs or only context: chose real beliefs, marked self-reported;
 rejected low-confidence seeding and context-only. (3) flow shape: chose
 one question per screen with a progress rail; rejected three grouped
 steps and a single scrolling page. (4) skippable or mandatory: chose
 skippable, with a profile banner offering to finish later.
 - Navigation rework: Home is now the landing view with no sidebar (logo
 pinned left, Home/Studio centred in the header via a grid, not flexbox
 with auto-margins, which drifts); Studio opens group chat, shows the
 sidebar and hides the header nav; the sidebar's own Home link reverses
 it. One `.app.home-mode` class drives both in CSS. Sidebar logo removed
 (already in the header); collapse control moved to a new `.sidebar-top`
 row. `startApp` now switches to "home" once, instead of switching to
 "group" and being flipped back to "home" a tick later by the redesign
 layer's boot hook, which had been starting and stopping the group poller
 on every sign-in.
 - Home content: heading now "Learn programming by being asked the right
 question" (was "Learn Python"); the two hero CTA buttons removed (they
 pointed at the same rooms as the cards below); "Where do you want to
 work?" and "What one turn looks like" are now horizontal scroll rails
 with scroll-snap (measured 1412px of track in a 1104px container, no
 horizontal page overflow); a History room card added so every
 destination is reachable from Home now that the sidebar is absent there.
 - Single theme: six themes reduced to one light-blue system. Deleted the
 five `[data-theme]` blocks, the four themed background-art SVGs,
 `applyTheme`/`toggleTheme`/`renderThemeGrid`/`THEME_LIST`, the
 `ll-theme` localStorage key, the three header theme-toggle buttons, the
 Settings "Appearance, themes" card, the theme CSS, and `THEMES` in
 `prefs.py` plus its `/api/settings` entry. New palette: `--brand
 #1B6FD4` (4.9:1 against white), `--brand-ink #1559AB` for
 brand-coloured text, `--brand-soft #E7F0FC` for selection tints. Agent
 colours retuned (Solver/Tutor were violet, now brand blue). Syntax
 colours had been two sets (a neon one for dark themes and a light
 override that was what actually rendered); promoted the light values to
 base and dropped the neon set, which included a green at roughly 1.8:1
 on white. Removed the remaining gradients: the body radial wash, the
 Loopy robot's five gradient fills, two text-clipped gradients, and the
 violet button glow. `--brand-grad` kept as a token name pointing at the
 flat brand colour so existing rules referencing it need no edit.
 Verified programmatically: no element in the app or the auth screen
 paints a gradient in any of the seven views.
 - Group chat: the Members card removed from the Project pane (the roster
 is the Users tab only, with no separate "Members" heading); the render
 and its signature guard moved from `app.js`'s `applyGroupState` into
 `redesign.js`'s `renderUsers`, so there is one renderer and one avatar
 repaint path instead of two.
 - Two group bugs found and fixed, see Bugs / issues discovered and Fixes
 applied below.
 - Onboarding questionnaire (new): `static/onboarding.js` plus its styles,
 an `#onb-screen` sibling of `#app`. Eight steps in a declarative `STEPS`
 array (name, experience, languages, hardest topics, per-topic confidence
 sliders, tone, hint depth on the five-rung ladder, goals, interests); the
 confidence-sliders step is dropped from the flow entirely when no topics
 were picked, so the progress rail only counts what the learner will
 actually see. Saves one field per Continue, so closing the tab keeps
 what was answered; only the final step sends `completed:true`, which is
 what triggers belief seeding. Registration now redirects here instead of
 into the studio; "Finish this later" is a real exit; the profile shows a
 banner with a Finish setup button until done, and resuming restores
 saved answers. The cookie-restored boot path deliberately does not
 re-interrupt; only the sign-in and register forms consult it.
 - Belief seeding, with separable provenance: new event type `SELF_REPORT`
 in `trace/event_types.py`, deliberately distinct from `CORRECTION` (a
 correction is grounded in something the learner did in a session; this
 is an assertion made before any evidence exists). New
 `CoEvolution.apply_self_report()`: experience level sets a baseline per
 skill (beginner 0.30, i.e. the existing cold-start default, so "new to
 programming" is deliberately a no-op; some 0.45; confident 0.60);
 per-topic self-ratings override it; a topic rated at or below 0.35
 raises `preferred_scaffolding.hint_level` to 2. Deliberately not
 touched: `skills.*.confidence` (stays at the 0.2 cold start, so the
 first executed run still outweighs anything self-asserted) and
 `trust_signal` (filling in a form is not the learner exercising control
 over a belief the studio had already formed, and inflating it would
 make it unusable as an engagement signal). Gated by the
 `mutual_modelling` ablation like the rest of the loop. Each seeding
 writes to its own `onb_<learner_id>` trace (not a session's, since none
 exists yet), one `self_report` event plus one `belief_update` per
 changed value, each tagged `source="self_report"` and causally linked to
 the self_report event. Verified on disk for a real account: 1
 self_report and 10 belief_updates, 10/10 tagged and 10/10 causally
 linked, each with before, after and a reason.
 - New `Onboarding` table in `web/db.py` (learner_id primary key,
 completed, languages JSON, topics JSON, updated_at) plus
 `get_onboarding`/`onboarding_public`/`set_onboarding` helpers and
 `GET`/`PUT /api/onboarding`. Same new-table-not-new-columns reasoning as
 the `Avatar` table in iteration 5. Raw self-reported topics are kept
 here, separate from the beliefs they seed in `data/models/`, so what the
 learner said and what the studio now believes are never confused during
 analysis.
 - Profile/settings: experience option reworded to "Beginner: new to
 programming" (was "new to Python"); new programming-languages chip
 field, persisted through the onboarding table; Career page's "Analyse my
 path" button lost its emoji; explanatory copy added to the Studio
 self-model card and the Trust/corrections card, which previously showed
 bare numbers with no explanation (now states the 0-to-1 ranges, the
 0.70/0.60 starting values, the 0.10/0.05/0.02 step sizes, where each
 number comes from and why it is shown).
 - An overclaim caught and fixed rather than reworded: new profile copy
 said the agents know which languages the learner has used, but nothing
 carried that signal. Wired through the existing personalization seam
 instead: new "languages" pref (whitelisted, de-duplicated, order
 preserved), mirrored from the onboarding table, and a line in
 `prefs_context_block` naming them and telling agents not to assume any
 other language; verified against a real learner's prefs file that the
 block renders as expected. New "hint_depth" pref (clamped 1 to 5,
 default 5, matching prior behaviour).
 - Responsive side-snap fix: two rules previously fired at the same 900px
 breakpoint (sidebar became an off-canvas drawer, `.top-nav` set to
 `display:none`), so a half-screen snap on a 1536px laptop (768px) left
 only a 34px hamburger and no visible navigation at all. Replaced with:
 between 560 and 1000px the sidebar is forced to the 64px icon rail (a
 real grid column, not a drawer, overriding the stored full/mini
 preference on purpose at that width); below 560px it becomes the
 off-canvas drawer; the header nav is no longer hidden at any width (now
 two buttons, fits at 400px). Verified in both nav modes at 1280, 1001,
 768, 480 and 400x560, plus the 1000/1001 boundary and the manual
 collapse toggle, with no horizontal page overflow anywhere.
 - `scripts/web_preview.py` now defaults `LEARNLOOP_SANDBOX` to
 `subprocess` (this launcher only runs on a dev machine driving the
 preview pane, where Docker Desktop is usually down; explicitly
 documented as unsafe and opt-in, an explicit env var still wins).
 Confirmed before deploying that the container's `CMD` runs uvicorn
 directly (never through this launcher) and that the deployed
 `/health/deep` reports sandbox backend "docker".
- Files modified: too many to list individually here, see `git diff --stat`
 on the working tree and the summary above; the largest concentrations are
 `web/app.py`, `web/db.py`, `web/prefs.py`, `static/app.js`,
 `static/app.css`, `static/redesign.js`, `static/redesign.css`, new
 `static/onboarding.js`, `coevolution.py`, `trace/event_types.py`,
 `deploy/deploy.sh`, `deploy/ssm-deploy.sh`, plus new
 `tests/test_onboarding.py` (24 tests).
- Bugs / issues discovered:
 1. Group history appeared not to persist across a rejoin. Not actually a
 persistence bug, the trace always had the decisions and replay always
 rebuilt them.
 2. A new session showed the previous group's content in every field
 (title, code, transcript, console).
 3. The onboarding topic-confidence step let only one topic stay selected;
 the second click on a second topic toggled it on then immediately back
 off.
 4. Deployment: the first deploy attempt of this session failed outright
 (the live site was never touched, health stayed 200 throughout), with
 `/opt/learnloop/src` and `/opt/learnloop/scripts` (87 paths) owned by
 UID 197609.
- Fixes applied:
 1. Root cause: `groupOpenById` replayed every event (which rebuilds
 `Group.turns` from `arbitration_decision` events) and then called
 `groupShowStage`, which reset the turns array and painted the
 empty-inspector placeholder one line later; the transcript survived
 because it was already written to the DOM, the turns did not because
 they lived in an array that got reassigned right after being rebuilt.
 Solution: moved the reset into `groupResetTurns()`, called before any
 replay; `groupShowStage` now paints the placeholder only when there is
 genuinely nothing to inspect. Verification: after rejoining, the
 Planner decision (score 0.59, over the 0.45 floor), transcript, shared
 code and run output all came back.
 2. Root cause: leaving the stage only flipped two hidden flags, and
 `applyGroupState` only wrote the console when a snapshot had a
 `last_run`, so opening a never-run group after a run one inherited its
 output. Solution: `groupResetStage()` and `groupResetCreateForm()`, the
 stage reset now runs on every stage entry (not just the New session
 button), plus an else-clear branch in `applyGroupState`. Verification:
 after New session, title, details, language, join code, shared code,
 console body/status, transcript, turns, inspector and Users rows are
 all empty or reset.
 3. Root cause: `repaint()` refilled `#onb-card`'s contents and re-ran the
 step's `wire()` on the same persistent node, attaching one more click
 listener per repaint (several steps repaint on each click to redraw the
 selected state, so the duplicate listeners fought each other).
 Solution: replace the card element rather than its contents, which
 also restarts the entry animation for free and removes the need for a
 forced style flush.
 4. Root cause: SSM runs deploy commands as root, and GNU tar as root
 restores an archive's numeric owner; a tarball built on Windows stamps
 the author's Windows UID onto everything it extracts, and `deploy.sh`
 then connects as `ec2-user`, which could no longer write its own
 source tree. Solution: one-time recovery `chown -R ec2-user:ec2-user`
 on `/opt/learnloop/src` and `/opt/learnloop/scripts` only (`data/`
 deliberately left alone, since its contents are root-owned by the
 container's own writes and a blanket chown would break trace/database
 writes); permanent fix is `--no-same-owner` on both extracting scripts
 (`deploy.sh` and `ssm-deploy.sh`) plus an explicit post-extract
 `chown` to `ec2-user` in `ssm-deploy.sh`, commented at both call
 sites. Verification: the second deploy attempt succeeded with no tar
 errors; the end-of-session redeploy was clean; 0 mis-owned paths found
 outside `data/` afterwards.
- Refactoring: the group roster renderer and its avatar-change guard were
 de-duplicated from two call sites (`app.js`'s `applyGroupState` and a
 second render path) into one, `redesign.js`'s `renderUsers`.
- Decisions made: the four onboarding design decisions listed under Changes
 implemented above, each chosen by the author from alternatives presented.
 Belief-seeding provenance: a new `SELF_REPORT` event type rather than
 reusing `CORRECTION`, because a correction is grounded in something the
 learner did in a session while a self-report is asserted before any
 evidence exists, and conflating the two would make the belief-update
 trace ambiguous about where the evidence for a belief actually came from.
- Remaining known issues: everything in sections 6 and 8 of this file
 carried forward unchanged, plus the two iteration-4 bugs (correction
 dropped pre-first-speaker, harness cost-accounting gap), untouched this
 session. New: no run/verify doc exists yet for this session, unlike
 iteration 5's `Phase-UI-fixes-2026-07-28.md`.
- Pending tasks / next steps (ordered, reflected in Resume Here): (1) commit
 the working tree, 93 uncommitted entries, deployed as-is twice now with no
 way to tie the live server back to a git revision; (2) write the
 iteration 6 run/verify doc; (3) documentation pass on `groupchat.md`,
 `Phase-UI.md`, `CLAUDE.md`, `deployment.md` (see Documentation debt,
 section 8); (4) tell testers about the onboarding rollout
 (`completed=False` for every existing account) before running anyone; (5)
 the standing deployment/pilot queue from iteration 3 (AWS console steps,
 Resend key, university-wifi test, scripted test sessions, multi-user
 pilot), then Phase 7.
- Blockers: none for further development. Operationally unchanged from
 iteration 3: the two AWS console steps and the Resend key are still
 outstanding; university wifi reachability is still unconfirmed.
- Verification performed this session: full offline suite 241 passed (217
 at the start of the session, 24 new, all in `tests/test_onboarding.py`;
 re-confirmed just now at 241 passed in 22.89s). Live, after the
 successful second deploy: `/health/deep` all green (database, sandbox
 docker, AWS iam-role); the `onboarding` table created automatically on
 boot alongside `users`/`auth_sessions`/`email_tokens`/`avatars` with no
 migration; `onboarding.js` served (17423 bytes, confirmed on disk); `GET
 /api/onboarding` returning 401 (route exists and is guarded) against 404
 for a bogus path; all assets at `v=13`; 0 mis-owned paths outside
 `data/`. Belief seeding verified on disk for a real account (1
 self_report, 10 belief_updates, 10/10 tagged and causally linked).
 Responsive fix verified in both nav modes at 1280/1001/768/480/400x560
 with no horizontal page overflow. Test data left in the local dev SQLite:
 accounts 15 to 18 (`navtest@learnloop.test`, two `onb-...@learnloop.test`,
 one `skip-...@learnloop.test`, password `testpass1234` for all), two
 throwaway groups (`grp_20260730_003050`, `grp_20260730_003339`, the
 latter with a real Bedrock arbitration in its trace; both confirmed
 present under `data/traces/`), and one `onb_user_17.jsonl` onboarding
 trace (confirmed present). Iteration 5 also left accounts 13/14 and group
 `grp_20260728_182258` (avatar files for `user_13`/`user_14` confirmed
 present under `data/avatars/`).

### Iteration 7 - 2026-07-30, second session (this machine)

- Objectives: fix seven more author-reported UI items and seven author-reported
 AI behaviour bugs, with the author's explicit instruction to spend more
 effort on the AI issues than the UI ones; then redeploy.

- Changes implemented:
 - THE HOME PAGE REGRESSION (most important item this session). The author
 reported the main page "not being rendered properly after you deployed"
 (iteration 6's deploy). `.home-wrap` is a flex item (`.main` is a column
 flex container) with `margin: 0 auto`; auto cross-axis margins suppress the
 stretch that would otherwise size it to the container, so its width fell
 back to `fit-content`, bounded by `max-width` but not by the viewport. That
 was harmless while the home sections were wrapping grids with small
 max-content, but iteration 6 turned them into horizontal scroll rails with
 fixed-width cards, introducing a 1404px track, so `fit-content` jumped to
 the 1140px cap and stayed there at every viewport, silently clipped by
 `.main`'s `overflow-x: hidden`. Measured at 768px: wrap 1140px, robot
 off-screen. This is why it looked sudden: iteration 6 caused it, iteration 7
 fixed it the same day. Fix: `width: 100%` plus `min-width: 0` on
 `.home-wrap` (`max-width` still caps a large screen). Verified: wrap 1140
 to 758px at a 768px viewport, robot right edge at 732 (inside the window),
 rails still scroll.
 - Six further UI fixes: (1) the hero `<br/>`, tuned for the old shorter
 heading, stranded one word on its own line once the heading text changed to
 "Learn programming by being asked the right question"; removed, now wraps
 naturally. (2) Studio header avatar centred instead of right-aligned:
 `.top-nav`'s `display: none` took it out of grid auto-placement, so
 `.header-actions` slid into column 2 of the header's `1fr auto 1fr` grid
 (measured at 768px: columns "325/42/325", avatar at the window centre);
 fixed by giving every header item an explicit `grid-column` so a hidden
 item leaves a hole (after: columns "602/0/602", avatar 22px from the right
 edge). (3) The new home scroll rails, modernised per the author's ask
 (hidden scrollbar, opacity-only edge fades via mask-image so no gradients
 creep back in, round prev/next buttons that only appear when there is more
 that way): two bugs found while verifying, both fixed, the rail rested 8px
 off zero at load because of scroll-snap padding, making the prev arrow
 appear with nothing to its left (fixed with `scroll-padding-inline` plus a
 10px slack), and `requestAnimationFrame` never fires in the Claude preview
 pane so the arrows were never injected (fixed by calling the wiring
 function directly, since reading `scrollWidth` already forces the reflow
 it needs). (4) Past group chats untouched since the last restart were
 reachable only through the read-only History page; `/api/group/mine` now
 merges the live registry with a sweep of the traces, live rows winning on
 id, trace-only rows tagged "earlier" and genuinely rejoinable. (5) The
 group Users tab could show an empty room, because the member snapshot is
 built from join events and does not always include the signed-in learner;
 now always included. (6) Snapped/stacked window layout: the home hero stays
 two columns down to 900px and only collapses below 620px; group chat at a
 snapped width fills the window with the panel below the fold, using
 `--stage-h` (measured per visible view by `redesign.js::sizeStages`, since
 neither a percentage nor a vh figure can know that view's topbar height).
 (7) A project panel collapsed at a wide width and then left un-reachable
 after snapping the window narrower, because its only toggle lived in the
 space it had just given up; the collapsed state is now overridden at
 stacked widths.
 - Seven AI behaviour fixes, the author's stated priority:
 - (A) THE headline AI bug. Agents ignored what learners had just said: a
 reported transcript showed the Planner re-asking a question a teammate
 had already answered, asserting "neither of you has posted yet". Root
 cause: the orchestrator built `recent` as
 `[h for h in history if h.get("role") == "assistant"]`, filtering out
 every learner turn, so an agent saw only the current message plus its own
 past replies; peer messages and earlier learner turns were structurally
 invisible. Fixed with a new `transcript` field on `TurnState`
 (`orchestrator.py`, capped at 14 turns via `_TRANSCRIPT_TURNS`), carrying
 both sides in order, rendered by `context.py`'s `_conversation_block`
 with an instruction to engage with what was actually said and never claim
 nobody responded; withheld from the Motivator, which stays content-blind.
 Verified live against a real Bedrock turn: a peer message contained a
 deliberate factual error, and the Planner's reply both corrected the peer
 and caught its own earlier mistake on the same fact.
 - (B) Belief state never visibly updated, "the same for every user, like a
 pre-written script". Two compounding causes: every skill sat at the
 shared 0.30/0.20 cold-start default, so `compose_narrative` read
 identically for everybody; and a hard-coded 0.04 step needed about seven
 passing runs on one topic to cross the 0.55 threshold. Fixed with new
 config `belief_step` (0.12) and `belief_confidence_damping` (0.6, a
 step is confidence-scaled), failing runs now counted as evidence at half
 weight (previously only a 3-long same-error streak moved anything), a
 per-skill `observations` counter (defaulted with `.get` for old model
 files), and a `compose_narrative` rewrite reporting real values and
 evidence counts instead of a templated sentence. Verified with three
 synthetic learners: 3 passing runs moved one skill 0.30 to 0.60 within a
 session, and the three narratives differ from each other.
 - (C) Duplicate agent message for members who joined by code. The 2.5s
 poller could issue a request that spanned a slow studio turn, leaving the
 cursor unmoved for the next tick to re-request the same range and render
 it twice. Fixed with an in-flight flag plus a check that the cursor has
 not moved since the request was issued; cursor now only moves forward.
 - (D) Silence when a group answered an agent's question and asked "are we
 right?". The generic fallback lane is pre-empted by any live content
 agent, and in group mode its tags are filtered as too trivial to raise
 the studio's hand, so the request produced silence. Fixed with a new
 `verify_intent` lane (`_VERIFY` keyword list in `orchestrator.py`)
 reserving the turn for `last_speaker` with a hard tag so the speak-floor
 cannot turn an owed answer into silence; an explicit hint/solve request
 in the same message still wins.
 - (E) Solver too broad, taking concept questions. `_REQUEST_HINT` contains
 "help me", which also matches "help me understand recursion", and a hint
 request reserves the whole turn for the Solver. Fixed with a
 `_STRONG_HINT` subset ("hint", "i'm stuck", "im stuck"); when a message is
 a concept question and matches only a soft help phrase, the hint request
 is dropped so the Planner's concept lane wins; an unambiguous ask still
 counts as a hint alongside a concept word.
 - (F) Project details reframed as standing context. The brief was already
 passed every turn but as one unlabelled "Task:" line among code and run
 output. Reframed in `build_context_block` and the Planner's context as a
 "[PROJECT BRIEF, standing for the whole session]" block instructing
 agents to judge progress against it and declare the project finished,
 rather than invent further requirements, once the brief is met. Verified
 live: the Planner's first reply cited the brief's own numbers (negatives,
 0, trailing zeros, 10 and 1000021).
 - (G) Session memory showed no summaries on the profile page. Not a
 generation problem, summaries were already on disk; the panel read
 `x.summary || x.title`, fields a distilled record never has, so every row
 read the literal "(no summary)". Fixed by exposing the existing
 deterministic `summary_line` through `/api/memory`.
 - Also built, off by default awaiting the author: a small-model session
 recap. New `src/learnloop/llm/mantle_small.py` dispatches a cheap
 completion by the model id's provider prefix, since
 `AnthropicBedrockMantle` only serves `anthropic.*` ids on the Messages
 surface, and open-weight families live on the same Mantle host's
 OpenAI-compatible `/v1/chat/completions` surface. New config
 `memory_llm_summary` (default false) and `memory_summary_model` (default
 "") gate it; no model id is hard-coded, per the project's standing rule
 that credentials/model ids come from the author. The deterministic
 `summary_line` remains what agents are given regardless (a hallucinated
 memory would poison later sessions); the model-written prose would only
 ever be shown to the learner.
 - Tooling: `scripts/web_preview.py` now probes `docker info` (not
 `docker --version`, which answers from the client binary even while
 Desktop is stopped) and only falls back to the unsafe subprocess sandbox if
 Docker is genuinely unreachable, printing which it chose and why. Reverses
 iteration 6's blanket subprocess default at the author's explicit request;
 an explicit `LEARNLOOP_SANDBOX` still wins. Confirmed on this machine:
 "[web_preview] sandbox: docker (Docker 29.5.3 reachable)".

- Files modified (verified via file mtimes against this file's own iteration 6
 save point, rather than assumed): `scripts/web_preview.py`,
 `src/learnloop/coevolution.py`, `src/learnloop/config.py`,
 `src/learnloop/memory.py`, `src/learnloop/orchestration/context.py`,
 `src/learnloop/orchestration/eligibility.py`,
 `src/learnloop/orchestration/orchestrator.py`,
 `src/learnloop/orchestration/state.py`, `src/learnloop/tutor/prompts.py`,
 `src/learnloop/web/app.py`, `src/learnloop/web/session.py`,
 `src/learnloop/web/static/app.css`, `src/learnloop/web/static/app.js`,
 `src/learnloop/web/static/index.html`,
 `src/learnloop/web/static/redesign.css`,
 `src/learnloop/web/static/redesign.js`, `tests/test_eligibility.py`,
 `tests/test_solver_filter.py`. New: `src/learnloop/llm/mantle_small.py`,
 `tests/test_coevolution.py`, `tests/test_memory.py`.

- Bugs / issues discovered: the home-page regression and six UI items above
 (each with measured before/after geometry in), plus the seven AI behaviour items
 A to G above, each reported by the author from live use except the two
 harness-limitation notes below, which were found while verifying.

- Fixes applied: mechanism, and where feasible a live-verification note, for
 every item is under Changes implemented above and in full in. Two harness quirks found and worked
 around while verifying, not app bugs: `requestAnimationFrame` callbacks never
 run in the Claude preview pane (a non-compositing host), which is the second
 time this has silently hidden a bug (see iteration 5's transition-freeze
 note); and a 768px reading of the sidebar grid taken while a CSS transition
 was still notionally in flight read stale for the same underlying reason,
 corrected by disabling the transition before measuring.

- Refactoring: none beyond what is described above; this session was fixes and
 one new small module, not a restructuring of existing code.

- Decisions made: the small-model recap's provider-prefix dispatch
 (`llm/mantle_small.py`) rather than extending `BedrockProvider`, kept
 separate because the tutoring path's fallback chain, token accounting and
 cost-ledger wiring do not apply to an off-critical-path recap that must fail
 silently, whereas a tutoring call must not. `memory_llm_summary` left off by
 default rather than defaulting to a guessed model id, per the project's
 standing rule that verified model ids come from the author's own console,
 never invented. The deterministic `summary_line` stays the only input the
 AGENTS receive even once the LLM recap ships, so a hallucinated memory can
 never poison a later session; only the learner-facing profile text would use
 the model-written version.

- Remaining known issues: everything in sections 6 and 8 of this file carried
 forward unchanged, plus the two iteration-4 bugs (correction dropped
 pre-first-speaker, harness cost-accounting gap), untouched this session. New:
 `llm/mantle_small.py`'s `complete_small()` also bypasses `CostTracker`,
 mirroring the harness gap; dormant for now since `memory_llm_summary`
 defaults off. The author's turn-8 report (Solver appearing where the Planner
 should win) could not be reproduced from the code path: "I don't get it"
 sets `confusion_intent`, which already reserves the turn for the Planner and
 makes the Solver ineligible that turn. The general principle he described was
 implemented anyway (item E above); flagged as needing a concrete
 reproduction from him (exact message, whether agent mode was on).

- Pending tasks / next steps (ordered, reflected in Resume Here): (1) commit
 the working tree, now 94 uncommitted entries, deployed as-is a third time
 with no way to tie the live server back to a git revision; (2) documentation
 pass covering both the iteration 6 gaps (still open) and new iteration 7 gaps
 (`llm/mantle_small.py`, `transcript`, `verify_intent` not in `CLAUDE.md`; the
 home-page fix and rail redesign not in `Phase-UI.md`); (3) give the author's
 verified Gemma model id so the small-model recap can be switched on; (4) get
 a concrete reproduction of the turn-8 report; (5) tell testers about the
 onboarding rollout; (6) the standing deployment/pilot queue from iteration 3
 (AWS console steps, Resend key, university-wifi test, scripted test
 sessions, multi-user pilot), then Phase 7.

- Blockers: none for further development. Operationally unchanged from
 iteration 3: the two AWS console steps and the Resend key are still
 outstanding; university wifi reachability is still unconfirmed; the
 small-model recap needs the author's model id.

- Verification performed this session: full offline suite 261 passed (241 at
 the start of the session, 20 new: 4 in `test_eligibility.py` for the
 verify-intent reservation, 4 in `test_solver_filter.py` for the
 concept-vs-hint classification split, 7 in `test_coevolution.py` for the
 belief-step/observations rework, 5 in new `test_memory.py` for the
 small-model recap's off-by-default and fail-soft paths; re-confirmed just
 now at 261 passed in 22.48s). Live browser measurements at 1536, 1280, 1001,
 768x900 and 480px for the layout items, each figure quoted above and in. Three real Bedrock group turns for
 the AI items, including the self-correction transcript for item A, on disk
 at `data/traces/grp_20260730_032139.jsonl` (confirmed present, 19 events,
 title "Palindrome checker", join code 8U6B9Z). Post-deploy checks against
 the live URL: assets at `v=17`, the heading served without the `<br>`, three
 rail-wrap occurrences present, `/health/deep` green with sandbox backend
 "docker" on the server (confirming the local `web_preview.py` subprocess
 default cannot reach production, since the container's `CMD` runs uvicorn
 directly and never goes through that launcher). Deployed from `abfecbb` with
 94 uncommitted files; clean run, no tar-ownership errors, confirming
 iteration 6's `--no-same-owner` fix holds across a second redeploy. Test data
 left behind (local dev SQLite only): one more group, "Palindrome checker"
 (`grp_20260730_032139`, join code `8U6B9Z`), owned by
 `navtest@learnloop.test` (`user_15`); accounts unchanged from iteration 6
 (15 to 18).

### Iteration 8 - 2026-07-30, third session (this machine)

- Objectives: fix two more author-reported layout regressions (home page,
 onboarding questionnaire) after reproducing and root-causing each one; add a
 dark/light theme beside the profile icon (author's mid-session ask); run a
 full WCAG AA contrast audit and a full responsive sweep across every view;
 switch on the small-model session recap with the author's supplied model id;
 remove redundancy and dead code across the web layer; trim two duplicate
 tests; redeploy.

- Changes implemented:
 - THE HOME-PAGE COLLAPSE (headline report, reproduced before fixing). The
 page rendered inside a roughly 50px column at the left edge (headings
 clipped mid-letter, a rail arrow stranded at the left). Root cause:
 `.app.home-mode { grid-template-columns: 1fr }` and
 `.app.sidebar-mini { grid-template-columns: 64px 1fr }` are both
 two-class selectors, so specificity tied and source order let the later
 sidebar-mini rule win; the minimise state is remembered in `localStorage`
 under "ll_sidebar" and restored on every load, so a learner who ever
 collapsed the sidebar in Studio carried a 64px first track into Home
 permanently, and every `<main>` had no explicit `grid-column` so
 auto-placement dropped Home into that stray track. Measured before the
 fix: `.main` 64px, `.home-wrap` 54px, an `<h2>` 2px wide. Fixed with two
 independent guards: `.app.home-mode.sidebar-mini { grid-template-columns: 1fr }`
 placed after the rule it overrides (raising specificity on
 `.app.home-mode` instead would have started beating the
 `max-width:560px` block that deliberately flattens sidebar-mini to one
 column), plus explicit `grid-column: -2/-1` on every `.main` and
 `1/-1` in home mode so no future track-list change can repeat this class
 of bug. After: `.main` 1280px, `.home-wrap` 1140px; Studio placement
 re-verified unaffected (sidebar full, main x=236 w=1044; sidebar mini,
 main x=64 w=1216). Confirmed NOT a stale-cache problem: static responses
 already carry `Cache-Control: no-store`, and the deployed CSS was
 byte-identical to local before this fix.
 - THE ONBOARDING OVERLAP (also reproduced and measured before fixing). The
 Continue button rendered underneath the answer options, and the options
 took too much vertical space. Root cause: `.onb-frame`'s stage track was
 `minmax(0, 1fr)`; a zero minimum let a tall step overflow its own track
 and paint over the footer instead of growing the frame or a scrollbar
 (measured at 1280x620: the hint-ladder step ended 104px past the footer,
 `scrollHeight` still 620). Fixed with `overflow-y: auto` plus
 `overscroll-behavior: contain` and `scroll-padding-block: 6px` on
 `.onb-stage`, `align-content: safe center` (plain `center` also centres
 the overflow and loses the top of a tall step, where no scroll position
 can recover it), and density reductions against a measured target (frame
 padding/gap, title clamp, choice/ladder/rung padding and gaps all
 tightened, plus two new height-based media queries). Verified across all
 8 steps at 1280x720, 1280x620, 1024x500 and 390x740: at 620px every step
 now has clear space below the card (worst -19px, was +104px) with no
 scrolling needed; at 1024x500 the stage clips before the footer so
 Continue can never be covered, with a visible scrollbar as the
 affordance.
 - DARK/LIGHT THEME (author's mid-session ask, "add the dark/light mode just
 beside the profile icon"). New `:root[data-theme="dark"]` block in
 `app.css` overrides ground/panel/ink/line/brand/status colours plus
 `color-scheme`; the six agent colours deliberately do not move (which
 agent spoke is information). `--brand` lifted to `#4C8FE8` in dark mode
 (light's `#1B6FD4` measured only 2.9:1 on a near-black ground).
 `--hover-line` and the `--tok-*` syntax colours were promoted from
 literals to variables so the second theme could be one override block
 rather than a rewrite. Applied pre-paint by an inline script in
 `index.html`'s `<head>` (a deferred script would flash white on every
 load); follows `prefers-color-scheme` until the toggle stores an explicit
 choice under "ll_theme". `redesign.js`'s `paintThemeButton()` is kept
 deliberately separate from `applyTheme()`, since labelling the current
 state on first load (before any user action) must not itself write a
 preference and destroy the OS-follow behaviour. A 38px circle button
 sits in `.header-actions` immediately left of the avatar (10px gap,
 visible down to 480px), shows both icons with CSS selecting the current
 one, and sets `aria-pressed` plus a descriptive `aria-label`.
 `tests/test_prefs.py::test_no_theme_field_anywhere` was kept and its
 docstring rewritten: it now pins the boundary that theme is client-side
 only and must never become a server pref.
 - WCAG AA CONTRAST AUDIT, a pre-existing systemic defect found by auditing
 every view in both themes with a script that composites alpha correctly.
 `--ink-faint` (read by every `.muted`/`.subtitle`/`.small-note` in the
 interface) was `#8A96AD`, 2.98:1 on white against a 4.5:1 requirement, so
 it failed AA on every page at once; now `#626F8A` light, `#949FB5` dark.
 New `--good-ink`/`--bad-ink`/`--agent-ink`, each a `color-mix(in srgb,
 <hue> N%, var(--ink))`, darken on light and lighten on dark from one
 declaration while keeping the identifying hue; every place a fill colour
 had been read as text now points at these instead (message names, bid
 names, decision banner, cost badge, pass/fail flags, auth errors, run
 errors, danger menu items), and `app.js`'s confidence-item templates now
 emit `class="agent-name-ink"` instead of a raw inline colour. New
 `--on-brand` token (white light, `#0F1521` dark, since white on the dark
 theme's brand measured 3.28:1). Final result: zero text-contrast
 failures across Home, Studio, group, Career, History, Settings and
 Profile, in both themes.
 - RESPONSIVE SWEEP: every view at 1536 down to 320px, both themes. No
 horizontal overflow anywhere, no interactive control off-viewport except
 the two intended cases (scroll rails, closed off-canvas drawer below
 560px). One real bug found: `.avatar-swatches { grid-template-columns:
 repeat(6, 1fr) }` overflowed its card at 320px (six 42px columns plus
 gaps summed to 292px inside a 225px card, since `1fr` is really `minmax
 (auto, 1fr)`, floored by the swatch's own content size); fixed with
 `repeat(auto-fill, minmax(42px, 1fr))`, wrapping to 4/5/6 columns by
 width.
 - THE SMALL-MODEL SESSION RECAP switched on (author supplied the id from
 his Mantle console): `memory_llm_summary` now `True`,
 `memory_summary_model` now `"google.gemma-3-12b-it"`. `google.*` is not
 served by the Messages surface the Anthropic SDK wraps, so
 `llm/mantle_small.py` dispatches it to the same Mantle host's
 OpenAI-compatible surface, which is bearer-auth only
 (`AWS_BEARER_TOKEN_BEDROCK` or `BEDROCK_API_KEY`); the AWS credential
 chain is not accepted there, and that bearer token is not set locally or
 on the server, so the recap currently fails soft and the deterministic
 summary is shown instead. Commented placeholders added to `.env.example`
 and `deploy/server.env`; THIS IS AN OPEN ITEM, see Resume Here.
 `app.js::loadMemory` now renders the model-written `recap` as the lead
 text with the deterministic `summary` underneath in a new `.mem-facts`
 line, rather than showing only the deterministic line, so a reader can
 check the prose against the facts it was written from.
 - REDUNDANCY AND DEAD CODE REMOVED (web layer only, no engine file
 touched), each verified by grep before deleting, all 9 confirmed findings
 re-verified a second time before anything was removed: a 26-line
 byte-identical CSS block duplicated across two media queries collapsed
 into one `@media (max-width: 1000px)` block; 10 dead CSS rules deleted
 (`.auth-tag`, `.brand-mark svg`, `.nav-future`, `.soon`, `.tok-def`, the
 whole `.typing` indicator plus its keyframes, `.badge.ok`,
 `.orch-foot .cost`, `.offer-bubble.quiet`, `.offer-bubble .muted`);
 `.bubble.agent`, `.user-row .dot.away` and `.modal-card` (from a shared
 selector list) removed from `redesign.css`, each confirmed unreachable;
 `app.js`'s `api()`/`apiGet()` duplicate error-extraction block collapsed
 into one `request()` helper, the system-divider markup built at four
 call sites collapsed into one `gDividerInto()`, and unused
 `persistPrefs()` deleted; `.mem-row` was declared twice about 55 lines
 apart (a bordered card and a divider-separated list row), so every
 remembered session rendered with doubled styling, now one declaration;
 `web/session.py` (`code()`, `hint_level()`, `last_run()`) and
 `web/group.py` (`last_run()`), four unused accessors left over from
 before `web/live.py` existed, removed with no call sites found anywhere
 in `src`, `tests` or `scripts`; a stale `app.js` comment claiming no
 runtime theme code exists was corrected now that the toggle exists.
 - TESTS: 261 to 259. Only two removed, both verified as carrying no
 signal: `test_eligibility.py::test_solver_opens_on_hint_request_at_ladder_level_2`
 (a true duplicate, `eligibility.py` never reads `hint_level`) and
 `test_onboarding.py::test_hint_depth_default_changes_nothing` (already
 covered by `test_hint_depth_is_clamped_to_the_ladder`). Three other
 flagged tests were examined and deliberately KEPT:
 `test_no_theme_field_anywhere` (now more relevant, pins the client-side
 theme boundary), `test_no_integrations_field_remains` (its second
 assertion proves `validate()` drops unknown keys, real behaviour), and
 `test_self_report_is_its_own_event_type` (the `!= CORRECTION` assertion
 guards provenance separation, a research-validity property).
 - `index.html` static asset URLs bumped `?v=17` to `?v=18` (10 URLs).

- Files modified: `src/learnloop/web/static/app.css`,
 `src/learnloop/web/static/redesign.css`,
 `src/learnloop/web/static/redesign.js`,
 `src/learnloop/web/static/index.html`, `src/learnloop/web/static/app.js`,
 `src/learnloop/config.py`, `.env.example`, `deploy/server.env`,
 `src/learnloop/web/session.py`, `src/learnloop/web/group.py`,
 `tests/test_eligibility.py`, `tests/test_onboarding.py`,
 `tests/test_prefs.py` (docstring only, test kept).

- Bugs / issues discovered: the home-page collapse and the onboarding overlap
 (both author-reported, both reproduced and measured before fixing), the
 `--ink-faint` contrast failure and the wider text-contrast audit findings
 (found by this session's own audit, not author-reported), the
 `.avatar-swatches` overflow at 320px (found during the responsive sweep),
 the duplicate `.mem-row` declaration and the other redundancy items in
 section 7 of the run/verify doc (found by manual review after an automated
 audit workflow hit the account's spend limit, see Process notes below).

- Fixes applied: root cause, solution and verification for every item are
 under Changes implemented above and in full, with measured before/after
 figures, in.

- Refactoring: the `api()`/`apiGet()` duplicate error-extraction block, the
 four-call-site system-divider markup, and the twice-declared `.mem-row`
 rule were each collapsed to one definition (detail in Changes implemented
 above); no engine or orchestration module was restructured this session.

- Decisions made: the home-page fix used two independent guards (a
 higher-specificity override placed after the rule it beats, plus explicit
 `grid-column` placement) rather than one, specifically so a future
 track-list change cannot reintroduce the same class of bug even if the
 first guard is edited without the second being remembered. The onboarding
 fix uses `align-content: safe center` rather than plain `center`, because
 plain `center` centres overflow too and would lose the top of a tall step
 with no way to scroll back to it. `--good-ink`/`--bad-ink`/`--agent-ink`
 use `color-mix` against the theme's own ink colour rather than three
 separate hard-coded values per theme, so the darken/lighten behaviour comes
 from one declaration and automatically applies to both themes.
 `paintThemeButton()` was kept separate from `applyTheme()` so that
 labelling the button on first load (from `prefers-color-scheme`, before
 any user action) cannot itself write an explicit preference. The
 small-model recap was switched on with the author's supplied model id even
 though the bearer-token credential was not yet available, since the
 feature's designed fail-soft behaviour makes this safe to do incrementally
 rather than waiting for both pieces at once.

- Remaining known issues: everything in sections 6 and 8 of this file carried
 forward unchanged, plus the two iteration-4 bugs (correction dropped
 pre-first-speaker, harness cost-accounting gap), untouched this session.
 CHANGED STATUS this session: `llm/mantle_small.py`'s `CostTracker` bypass,
 flagged as dormant in iteration 7, is no longer purely dormant now that
 `memory_llm_summary` defaults true; it has not billed anything measurable
 yet only because the Mantle bearer token is not set. New: the small-model
 recap needs that bearer token in `deploy/server.env` before it will
 actually render anything other than the deterministic summary line.

- Pending tasks / next steps (ordered, reflected in Resume Here): (1) commit
 the working tree, now shipped uncommitted across four live deploys; (2)
 set the Mantle bearer token and redeploy to verify the small-model recap
 end to end; (3) documentation pass covering the iteration 6/7 gaps (still
 open) plus new iteration 8 gaps (dark/light theme, WCAG contrast rework not
 in `CLAUDE.md`/`Phase-UI.md`/`groupchat.md`; three 2026-07-30 redeploys not
 in `deployment.md`); (4) get a concrete reproduction of the turn-8 report;
 (5) tell testers about the onboarding rollout; (6) the standing
 deployment/pilot queue from iteration 3 (AWS console steps, Resend key,
 university-wifi test, scripted test sessions, multi-user pilot), then
 Phase 7.

- Blockers: none for further development. Operationally unchanged from
 iteration 3: the two AWS console steps and the Resend key are still
 outstanding; university wifi reachability is still unconfirmed; the
 small-model recap now has a verified model id but still needs the bearer
 token before it produces anything.

- Verification performed this session: full offline suite 259 passed (261 at
 the start of the session, 2 removed as verified duplicates; re-confirmed
 just now at 259 passed in 31.69s, `S:/Anaconda/envs/learnloop/python.exe -m
 pytest -q`). Live browser measurements for every layout item (home page,
 onboarding, avatar swatches) at the viewports quoted in. Contrast audit results (zero
 failures across 7 views in both themes) computed by a script that
 composites alpha correctly, not estimated. Deployed via `bash
 deploy/ssm-deploy.sh`; post-deploy health check
 `{"ok":true,"version":"0.4","env":"ec2","engine":"studio"}`; all six changed
 static assets confirmed byte-identical between the live site and local
 afterwards. `git status --porcelain` re-checked at 94 entries, unchanged
 from iteration 7.

- Process notes: a multi-agent static-analysis audit was launched for the
 redundancy pass and hit the account's monthly spend limit, 84 of its 97
 sub-agents failed and only the redundancy-finding lens plus its verifiers
 completed; everything in this session's redundancy list was therefore
 verified by hand, and the 9 confirmed findings were each independently
 re-verified a second time before deletion. The audit's test-classification
 sub-agent produced a useful inventory of all 30 test files before its own
 verifiers failed the same way; its 5 deletion candidates were reviewed
 manually and only 2 were accepted (section 6 above lists the 3 kept and
 why). That inventory's coverage-gap findings (no HTTP route tests for the
 48 routes in `web/app.py`, no front-end JS test harness, `web/security.py`
 and `web/mail.py` untested) are carried forward as open items; one of them,
 `prefs.hint_depth` being validated and shipped to the browser but never
 actually reaching the hint ladder anywhere in the engine, is listed as an
 unfixed bug rather than only a coverage gap, since the pref is presented to
 the learner as if it does something.

### Iteration 9 - 2026-07-30, fourth session (this machine)

- Objectives: a second round of author-reported UI fixes on top of iteration
 8; answer two conceptual questions the author raised about the open
 learner model (whether `trust_signal` is backwards, and whether the
 onboarding questionnaire actually updates the studio's beliefs); rebuild
 career guidance (markdown rendering, a fit model, a fit dashboard, analysis
 history); remove em dashes at the code level rather than by prompt
 instruction; get to the bottom of a group Users-tab report the author had
 now made three times; write two new phase docs (`MyProfile.md`,
 `CareerGuidance.md`) for the author's report and correct documentation
 debt across the existing phase docs; redeploy.

- Changes implemented:
 - TWO CONCEPTUAL QUESTIONS ANSWERED (recorded here because they matter for
 the author's report, not just as a chat answer). (a) Is `trust_signal`
 backwards, should it not rise when the learner trusts the AI rather than
 when they correct it? Answer: `learner_model_of_ai.perceived_reliability`
 and `trust_signal` are two different constructs and both are
 individually correct as designed; the first is trust in the AI's
 ANSWERS and falls 0.05 per correction, the second is engagement/agency
 (whether the learner feels able to push back) and rises 0.02 on a
 correction and 0.02 on a skill edit, and over-reliance is the RQ1 failure
 mode this project is watching for, so pushing back being the "good"
 direction is intentional. A real weakness was confirmed by grep though:
 `trust_signal` has exactly two writes, both `+0.02`, and nothing anywhere
 decreases it, so it behaves as a one-directional engagement counter, and
 the name itself invites the author's exact misreading. Profile copy was
 rewritten to explain the distinction; the field was deliberately NOT
 renamed and no decay was added, since changing a persisted field in a
 pre-registered instrument mid-study is the author's decision, not a
 default fix; added to Known-unfixed. (b) Does the onboarding
 questionnaire update the studio's beliefs? Answer: yes, directly, via
 `apply_self_report`, which writes real values into
 `ai_model_of_learner.skills` (`EXPERIENCE_BASELINE` beginner 0.30 / some
 0.45 / confident 0.60, per-topic self-ratings overriding that baseline,
 `preferred_scaffolding.hint_level` set to 2 when the weakest rating is
 <= 0.35), deliberately NOT touching `skills.*.confidence` (stays 0.20) or
 `trust_signal`, with every write tagged `source="self_report"` so it is
 provenance-distinct from an evidence-grounded correction.
 - SIX AUTHOR-REPORTED UI FIXES, all reproduced and measured before fixing
 :
 the onboarding confidence step's scrollbar (stacked two-row-per-topic
 layout replaced with one row per topic, 592px down to 347px with all 7
 topics picked); avatar mirroring on the four triangular-eared animals
 (cat, fox, owl, pig) plus the cat's whiskers, all re-mirrored about the
 true head centre; emojis removed from the 5 settings labels; the
 "Analyse my path" button's emoji reappearing after the first analysis
 (a hard-coded label literal in `careerRun`'s `finally` branch, now reads
 a data attribute instead); reload redirecting to Home on every page
 (`startApp` calling `switchView("home")` unconditionally with nothing
 recording the current view, fixed with `history.replaceState` writing
 the view to the URL fragment and booting on `viewFromHash() || "home"`);
 History split into two columns (group sessions left, personal right).
 - CAREER GUIDANCE, substantially rebuilt, the largest piece of new work
 this session. Markdown: `bubbleHtml` handled inline syntax only, so
 whole-line syntax (pipe tables, bullet/numbered lists) leaked as literal
 characters; new `mdBlocks` renders tables (requiring the separator row so
 a lone pipe stays prose) and both list kinds, running on the
 already-escaped string after code fences are swapped for placeholders,
 so it benefits every agent message and can never see or damage code. A
 new deterministic fit model in `careers.py`: `TRACKS` is a code-owned
 weight table over the seven `SKILL_AREAS` across five directions (data,
 backend, web, qa, research); `fit_scores(models)` is pure, sorted highest
 first, `pct` summing to 100. Design argument recorded: weights are
 code-owned in the same spirit as `bid.PRIORITY` so the model never sets
 them; `pct` is a SHARE of weighted skill evidence, explicitly not a
 probability of getting a job; an all-zero or absent model splits evenly
 rather than inventing a winner; mean skill confidence is reported
 separately as "evidence" rather than folded into the score, so a
 cold-start split does not look identical to one backed by fifty real
 runs. New `CareerStore`: one JSON file per learner under
 `data/careers/` (new config `careers_dir`), `MAX_KEPT` 25, a corrupt file
 reads as empty. New route `GET /api/career/history` (past analyses newest
 first, plus `current_fit` recomputed live from the model rather than read
 from the last stored row); `POST /api/career` now also returns `fit` and
 `ts` and persists the entry. Front end: two columns (analysis and fit
 dashboard left, past-analysis rail right, collapsing to one column below
 1100px), a donut chart drawn as inline SVG arcs with no charting library,
 fixed per-track colours, and a single-100%-slice special case drawn as a
 circle (an arc whose start and end coincide renders as nothing). Late fix
 the same session, author-reported: the fit card was above the analysis;
 moved below it, since the analysis is what the button was pressed for.
 - EM DASHES removed in code rather than by prompt instruction. New leaf
 module `src/learnloop/text.py::clean_agent_text`: rewrites em dash and
 horizontal bar outside fenced code, leaves code fences and the en dash
 (correct in numeric ranges like 3-5) alone, avoids double punctuation.
 Wired at every learner-visible text sink: `orchestration/bid.py::make_bid`
 (studio, Condition B), `tutor/socratic_tutor.py` (baseline, Condition A,
 identically, so the two arms stay comparable), `web/careers.py::career_advice`
 (missed in the first pass since the mentor is its own LLM call, which is
 why the author still saw dashes there; fixed later the same session and
 redeployed), and `web/titles.py` (generated chat titles are
 learner-visible in History). New `tests/test_text.py` (7 tests). One
 existing fixture in `tests/test_bid.py` contained an em dash and was
 rewritten (the assertion was about the truncation cap, not dash
 preservation).
 - GROUP USERS TAB, reported by the author three times, root-caused and
 fixed later the same session; the fuller account (an earlier,
 superseded partial finding, then the real root cause and two related
 bugs) is under Bugs / issues discovered and Fixes applied below rather
 than duplicated here.
 - DOCUMENTATION: new `docs/phases/MyProfile.md` (the open learner model end
 to end: the three mutual models with exact shapes and cold-start
 defaults, the update rules with config names and values, the
 perceived-reliability vs `trust_signal` distinction with the limitation
 stated, the questionnaire seeding, the negotiable OLM, avatars, session
 memory, a full route table, verification, known limits) and new
 `docs/phases/CareerGuidance.md` (why the mentor sits outside the bidding
 loop, evidence precedence and caps, the prompt, the fit model in full
 with its design argument, `CareerStore`, the front end including the
 chart's special cases, the markdown fix, routes, verification, known
 limits). Existing phase docs corrected: stale nested "Multi-Agent Coding
 Studio" laptop paths fixed in 7 docs; about 150 em dashes removed across
 all 9 (`Phase-0` through `Phase-6`, `Phase-UI.md`, `groupchat.md`); dead
 six-theme claims in `Phase-UI.md`, `Phase-5.md` and `groupchat.md`
 replaced with the current single-palette-plus-light/dark-toggle
 description; environment setup de-duplicated (kept in `Phase-0.md`,
 pointer added to the other 7); dated "Since this was written" sections
 appended to `Phase-3` (multi-language sandboxes, the agentic test
 terminal), `Phase-4` (draft caps, transcript visibility, verify-intent,
 concept-vs-hint, the em-dash normalisation), `Phase-5` (belief_step and
 damping, failing runs as evidence, the observations counter, the
 questionnaire seeding) and `Phase-6` (the rails regression lesson).
 `docs/test_questions.md` and the new `LearnLoop_RQ_Evidence_Plan` were
 deliberately NOT touched, at the author's instruction.
 - REDUNDANCY PASS, second one, author asked again: removed a dead
 `.h-kind` CSS rule whose emoji span went with the History split. Scanned
 for JS functions defined and never called (none), Python symbols never
 referenced (only FastAPI route handlers, registered by decorator, not
 dead), and top-level CSS selectors declared more than once (three found,
 all benign, each second declaration sets a different, non-overlapping
 property).
 - `index.html` static asset URLs bumped `?v=18` to `?v=19` to `?v=20` to
 `?v=21` (three deploys this session: the second catching the
 career-mentor em-dash fix missed on the first pass, the third catching
 the group Users tab / drawer-tab fixes described below).

- Files modified: `src/learnloop/coevolution.py`, `src/learnloop/config.py`,
 `src/learnloop/orchestration/bid.py`, `src/learnloop/tutor/socratic_tutor.py`,
 `src/learnloop/web/careers.py`, `src/learnloop/web/titles.py`,
 `src/learnloop/web/app.py`, `src/learnloop/web/static/app.css`,
 `src/learnloop/web/static/app.js`, `src/learnloop/web/static/redesign.css`,
 `src/learnloop/web/static/redesign.js`, `src/learnloop/web/static/onboarding.js`,
 `src/learnloop/web/static/avatars.js`, `src/learnloop/web/static/index.html`,
 `tests/test_bid.py`; new `src/learnloop/text.py`, new `tests/test_text.py`,
 new `tests/test_careers.py`, new `docs/phases/MyProfile.md`, new
 `docs/phases/CareerGuidance.md`;
 7 existing docs under `docs/phases/` corrected (see Documentation above).

- Bugs / issues discovered: the six UI items above (all author-reported, all
 reproduced and measured before fixing); the career-mentor markdown leak
 (author-reported: "stars for bold, symbols like | in the honest summary");
 the career-mentor em-dash miss found only after redeploying and checking
 the live page against the other three wired sites; the group Users tab
 rendering blank (author-reported three times, with a screenshot on one
 occasion, surviving a cache clear on another); the `trust_signal`
 one-directional-write weakness (found by grep while answering the
 author's conceptual question, not itself reported as a bug).

- Fixes applied: root cause, solution and verification for the six UI items,
 the markdown leak and the em-dash miss are all under Changes implemented
 above and in full detail, with measured before/after figures, in.

 The group Users tab took two passes this session, and the first pass's
 conclusion was wrong; it is corrected here rather than left standing
 alongside the real fix. First pass: `renderUsers` (`redesign.js`) guarded
 its repaint on a render signature alone (`if (usersSig === sig) return`),
 so any code path that emptied the panel without also clearing the
 signature would leave the tab permanently blank on every later poll; this
 is a real defect and was fixed
 (`if (usersSig === sig && host.childElementCount) return`, plus a
 try/catch degrading a bad avatar descriptor to names-only, plus a
 `renderUsers` call on entering the group view). But the author's actual
 report could not be reproduced against it: one member, two members, a
 freshly created group, a group opened by id, and after a full server
 restart forcing rehydration from the trace all rendered correctly, so this
 was recorded as an unconfirmed report with an unrelated bug fixed
 alongside it.

 Second pass, later the same session, found the real root cause. Verified
 by DOM node count (`querySelectorAll('.user-row').length`), the Users tab
 looked fine (2 rows present), which is exactly why the bug survived
 several earlier rounds of testing; measuring rendered geometry
 (`getBoundingClientRect`) instead showed it immediately: rows in DOM 2,
 rows actually visible 0. `switchGroupTab` (`app.js`) toggled the `active`
 class on three panes only, `#g-pane-project`, `#g-pane-orch` and
 `#g-pane-beliefs`; it never touched `#g-pane-users`. Since `.tab-pane` is
 `display: none` unless it carries `.active` (`app.css`), selecting Users
 deactivated the other three panes and activated none, leaving the drawer
 body completely blank under a highlighted tab. The roster was being built
 correctly the entire time; the rows existed, they were simply never
 displayed. Fixed by adding the users pane to that toggle list, plus a
 repaint on show.

 Two related bugs found alongside it, both fixed: (1) a cross-drawer
 selector collision, the personal chat's tab-click handler and `switchTab`
 both used the unscoped selector `".drawer-tabs .tab"`, which also matches
 the group drawer's tab buttons; those carry `data-gtab` and no `data-tab`,
 so `t.dataset.tab === name` compared `undefined` to `undefined` and
 evaluated true for every group tab simultaneously, lighting all four at
 once and also calling `openDrawer()`, opening the personal chat's panel
 while the learner was in the group view; fixed by scoping both the
 listener wiring and the comparison inside `switchTab` to
 `"#drawer .drawer-tabs .tab"`. (2) A dead safeguard, `redesign.js`
 attached its "repaint the roster on tab click" listener to `"#g-dtabs"`,
 an element that does not exist anywhere in `index.html` (the tabs live
 inside `#g-drawer`), so that listener was never attached and the
 safeguard did nothing at all; replaced with
 `window.renderGroupUsers = renderUsers`, called by `switchGroupTab` at the
 moment the pane is actually shown.

 Verification, this time by geometry rather than node count: cycling all
 four group tabs from a fresh page load gives exactly one active tab and
 exactly one visible pane each time, and the Users pane renders both
 members with names ("UI Tester", "Second Tester"), roles ("you", "joined
 by code") and avatars, pane box 908 by 281px. The render-signature guard
 from the first pass stays in place as defense in depth against a blank
 panel, not as the fix for this report; the try/catch and the
 view-entry repaint also stay. Lesson recorded: a visibility bug is
 invisible to a DOM node count, so any future UI verification of this kind
 must measure rendered geometry, not just presence in the DOM.

- Refactoring: none beyond the redundancy-pass items listed above (one dead
 CSS rule) and the drawer-tab selector scoping described under Fixes
 applied (narrowing an existing selector rather than renaming markup); no
 broader JS or Python restructuring this session.

- Decisions made: `trust_signal` was not renamed and given no decay this
 session despite the confirmed one-directional-write weakness, because
 changing a persisted field in a pre-registered research instrument
 mid-study is the author's call, not a default engineering fix; only the
 profile copy explaining it was changed. The fit model's weights are
 code-owned (`TRACKS` in `careers.py`) rather than model-set, matching the
 existing convention for `bid.PRIORITY`, so the language model can never
 bias which career direction looks strongest. `pct` is defined as a share of
 weighted skill evidence and explicitly documented as not a job-probability,
 to head off the obvious misreading of a dashboard with percentages on it.
 Mean skill confidence is surfaced separately as "evidence" rather than
 folded into the score, so a split produced from cold-start defaults cannot
 look identical to one produced from fifty real runs. Career analyses are
 persisted server-side (`CareerStore`) for the same reason avatars moved
 server-side in iteration 5, and because keeping every analysis is what
 lets the page show how the advice changed as the studio learned more,
 which is the interesting comparison for a co-evolution study. The
 cross-drawer selector fix scoped the existing selector to `#drawer`
 rather than renaming the group drawer's `data-gtab` attribute to
 `data-tab`: renaming would have made the two drawers' markup less
 distinguishable at a glance and risked the same collision recurring the
 next time either drawer's markup was touched, where scoping the selector
 fixes the actual defect (an unscoped query silently matching the wrong
 drawer) at its source.

- Remaining known issues: everything in sections 6 and 8 of this file
 carried forward unchanged, plus the two iteration-4 bugs (correction
 dropped pre-first-speaker, harness cost-accounting gap) and the iteration-8
 `mantle_small.py` `CostTracker` bypass, all untouched this session. NEW:
 `trust_signal`'s one-directional-write behaviour (see Known-unfixed);
 `web/careers.py::career_advice`'s own LLM call also bypasses `CostTracker`,
 a third uninstrumented billing path of the same shape. RESOLVED this
 session, no longer open: the group Users tab rendering blank, its actual
 root cause found and fixed (see Fixes applied above), verified by
 geometry, not just node count.

- Pending tasks / next steps (ordered, reflected in Resume Here): (1) paste
 the Mantle bearer token into `deploy/server.env` and redeploy, still the
 top item, unchanged since iteration 8; (2) decide whether to rename
 `trust_signal` or add a decay to it, author's call; (3) documentation pass
 on `CLAUDE.md` itself, still not touched; (4) the standing
 deployment/pilot queue from iteration 3 (AWS console steps, Resend key,
 university-wifi test, scripted test sessions, multi-user pilot), then
 Phase 7.

- Blockers: none for further development. Operationally unchanged from
 iteration 8: the two AWS console steps and the Resend key are still
 outstanding, university wifi reachability is still unconfirmed, the
 small-model recap still needs the bearer token.

- Verification performed this session: full offline suite 274 passed (259 at
 the start of the session, +7 `test_text.py`, +8 `test_careers.py`, no
 further change from the Users-tab / drawer-tab fixes since they touch only
 front-end JS the offline suite does not exercise; re-confirmed at 274
 passed in 25.74s and again after the drawer fixes at 26.81s,
 `S:/Anaconda/envs/learnloop/python.exe -m pytest -q`). Zero WCAG AA
 text-contrast failures across all seven views in both themes, re-run after
 every markup change this session. No horizontal document overflow at any
 tested width. Career card order, trust copy length (105 words, down from
 about 200, with no project or dissertation references), and, once
 measured by geometry rather than node count, all four group drawer tabs
 each showing exactly one visible pane, all confirmed live in the browser.
 Deployed via `bash deploy/ssm-deploy.sh` three times (asset version 18 to
 19 to 20 to 21, the third deploy shipping the drawer-tab fixes); final
 post-deploy health check
 `{"ok":true,"version":"0.4","env":"ec2","engine":"studio"}`; static assets
 confirmed byte-identical between the live site and local after each
 deploy (`app.js` and `redesign.js` confirmed again after the third).
 `git status --porcelain` re-checked at 96 entries, unchanged from
 immediately after the first two deploys this session (the drawer-tab fixes
 landed inside already-untracked files, `app.js` and `redesign.js`, so the
 count did not move a third time; up from 94 at iteration 8, the two new
 files `text.py` and `test_text.py`, see Branch / environment above).

- Process notes: the monthly Anthropic spend limit was hit again this
 session, same as iteration 8. Both doc-writer subagents launched for
 `MyProfile.md` and `CareerGuidance.md` failed on it, so both new docs and
 all the phase-doc corrections were written in the main loop instead of
 being delegated. Separately, the group Users-tab investigation is its own
 process lesson: the first pass's verification method (counting matched DOM
 nodes) could not distinguish "rendered" from "rendered but hidden", so it
 reported a pass on a tab that was, in fact, completely blank; only
 switching to measuring rendered geometry (`getBoundingClientRect`) exposed
 the real bug on the second pass. Recorded here so future UI verification
 in this project checks visibility, not just presence.

### Iteration 10 - 2026-07-30, fifth session (this machine)

Docs-only session, no `src/` changes, no pytest run. The author asked for a
cross-review of `docs/LearnLoop_RQ_Evidence_Plan.md` against
`docs/test_questions.md`: the RQ plan still referenced the old task bank
(factorial, count_vowels, palindrome, word frequency, FizzBuzz, password
checker, grade summary, cart total), which the project already abandoned in
favour of the LeetCode-based `test_questions.md`. The author also wanted
`test_questions.md` expanded from 5 easy LeetCode problems to 5 easy + 3
medium + 2 hard, and the RQ plan to reference only the tasks in
`test_questions.md`.

- Read the proposal and instruments `.docx` files (via a zipfile/XML text
 extraction script, python-docx is not installed) alongside both target
 docs to ground the rewrite in the actual research design, not just the
 existing markdown.

- Found real gaps by reading the code rather than assuming the instruments
 doc's claims still held:
 - The group "challenge" / correction mechanism is broken for the study's
 default mode. The challenge button only exists in personal chat
 (`POST /api/session/{sid}/correct` in `web/app.py`, wired from
 `web/static/app.js`); there is no group equivalent. In group chat,
 corrections are only ever caught by keyword matching inside
 `Orchestrator.step()` (`detect_correction()` /
 `record_correction()` in `orchestration/orchestrator.py`,
 `CORRECTION_MARKERS` in `coevolution.py`), and `GroupSession.chat()`
 (`web/group.py`, the default chat-mode path) never calls `step()` at
 all, so in the default mode a correction is invisible even to the
 keyword detector. `record_correction()` also writes no member/learner
 id into the correction payload, so a correction that does fire in a
 group can't be attributed to whoever made it. This sinks RQ2 (the
 co-evolution question) as the system stands today.
 - Two different hint ladders exist and don't agree at the top rung.
 `tutor/prompts.py`'s `HINT_LADDER` (the single-tutor baseline) runs 0-4
 with level 4 as a minimal scaffold. `agents/personas.py`'s Solver
 persona (what group sessions actually use) has levels 1-2 as one band,
 level 3 as "point at where", and level 4 as teaching by analogy on a
 different problem, not a scaffold. Only matters if the optional
 individual baseline-vs-studio comparison ever runs, but it is a real
 confound if it does.
 - `domain/tasks.py` only has 2 `Task` objects and group mode never loads
 them; group briefs are free text, so visible/hidden test separation has
 to live in the pasted starter's own asserts plus an external
 hidden-test runner, not in the `Task` dataclass.
 - Instrument I2 (Form A, 10 MCQ items) has no item on dictionaries, even
 though 3 of the tasks (Two Sum's dict stage, Group Anagrams, Minimum
 Window Substring) turn on dictionary understanding.

- Per the author's choices (asked via AskUserQuestion): kept one file with
 two layers per problem in `test_questions.md` (the existing turn-by-turn
 engine QA script, plus a new "study protocol" block per problem); tasks
 rotate 1 easy + 1 medium + 1 hard per group via a 6-route table; applied
 all four RQ wording fixes (RQ1 reworded descriptive, not comparative; RQ4
 promoted from "optional" to primary to match the instruments doc and the
 group-only design; NASA-TLX added to instrument I6 for RQ2's unmeasured
 "cognitive cost" clause; "durable understanding" reworded to "immediate
 transfer" since there's no delayed post-test); wrote the plan two-track,
 runnable today plus sized build items for what's missing.

- Picked and verified 5 new LeetCode problems, each with a full
 V1 (crashes) -> V2 (wrong, visible-test-catchable) -> V3 (the trap: passes
 every visible test, fails hidden) -> V4 (`input()`-driven CLI wrapper) ->
 V5 (correct, self-checking) arc, matching the existing 5 easy problems'
 style: LC 3 Longest Substring Without Repeating Characters (RQ3), LC 49
 Group Anagrams (RQ4), LC 56 Merge Intervals (RQ2), LC 42 Trapping Rain
 Water (RQ1), LC 76 Minimum Window Substring (RQ1/RQ3). Every snippet,
 including all `input()` fixtures, was actually executed under Python
 3.12.13 (`S:\Anaconda\envs\learnloop\python.exe`, the project's pinned
 conda env, not the system Python 3.14) before being written into the
 docs, not guessed. Three early candidate "bugs" for Trapping Rain Water
 turned out to be correct implementations, only caught by checking against
 a definition-level brute-force reference rather than by reasoning about
 the code; that method note is preserved in the doc's own appendix. After
 writing both docs, re-extracted all 35 python code blocks from the new
 `test_questions.md` sections and re-ran the 20 runnable ones straight
 from the document text (not from scratch scripts) to confirm the
 document itself, not just working notes, is accurate.

- Rewrote `docs/LearnLoop_RQ_Evidence_Plan.md` in full (was ~332 lines, now
 ~1030 lines): final RQ wording with the four changes justified, the
 10-task table with each task's primary RQ, the 6-route rotation, a
 step-by-step section per RQ (the moment needed, why it won't happen
 alone, the fix, what the trace must record, how you know you have the
 answer, what "no" looks like), an honest works-today/does-not-work
 inventory checked against the code, 5 sized build items (B1 group
 correction route with attribution, B2 chat-mode correction detection, B3
 sub-goal trace events, B4 metric export script, B5 hidden-test runner), a
 minute-by-minute facilitator script, the pilot go/no-go gates, the
 post-session analysis order, and the exact edits still needed in the
 proposal and instruments `.docx` files.

- Expanded `docs/test_questions.md` from 1380 to ~3575 lines: new header
 (two-layer structure, 10-problem table, 6-route rotation, the V1-V5
 version-arc table), a study-protocol block added to each of the 5
 existing easy problems, full new engine scripts plus study-protocol
 blocks for the 5 new problems above, and a closing verification-method
 appendix.

- Not done this session: none of the 5 build items (B1-B5) were
 implemented, only specified. The two `.docx` files (proposal and
 instruments) were read for context but not edited; Part 10 of the
 rewritten RQ plan lists exactly what still needs to change in each so all
 three documents agree. No commit was made (not asked).

- A background state-keeper agent launched partway through this session's
 wrap-up failed when the host process exited before it finished; its
 in-process state was lost and nothing from that attempt landed. This
 entry was written directly in the main loop instead, at the author's
 explicit request to stop spending tokens on a second agent attempt.

### Iteration 11 - 2026-08-02 (this machine)

- Objectives: two blocks of work landed on the same calendar day, roughly
 four hours apart, and the second was not narrated as knowing about the
 first (see Process notes below for how that was discovered). Early block:
 give the group's Planner a durable memory of the project itself (phase,
 deadline, who is doing what) instead of re-deriving it every turn, an
 email-based invite system with a notifications bell, a web-search resource
 lane for the Planner, and a per-member fix to the group Beliefs tab. Later
 block, fully narrated to this state-keeper pass and the larger of the two
 in scope: fix the author's report that clicking Invite gives no
 confirmation; audit every claim in `docs/LearnLoop_RQ_Evidence_Plan.md`
 against the actual code; and build the five sized items (B1 to B5)
 iteration 10 had only specified, plus a sixth (B6, confidence statements)
 the audit itself surfaced as missing.

- Changes implemented:

 EARLY BLOCK (roughly 16:26 to 17:20, reconstructed by this state-keeper
 pass from the code's own dated comments, all reading "author ask,
 2026-08-02"; not part of the narrative handed to this pass, so treat the
 following as verified-present-in-the-code-and-passing-tests, not
 verified-live the way the later block is).
 - Group project facilitation, the largest single addition of the day
 architecturally. New `orchestration/project.py`: a `ProjectState` per
 group (phase, deadline, per-member focus, open questions, agreed scope,
 assignments), persisted as one JSON document per group under
 `data/projects/` (the same reasoning as the mutual models: study artefacts
 stay versionable files, not rows in a database that has to stay up). The
 model proposes updates on its bid as a small JSON object; `apply()`
 validates every field and drops anything unrecognised, the same
 anti-gaming pattern `bid.py` uses for `priority`/`risk`/`eligible`. A phase
 ladder (eliciting -> converging -> agreed -> assigned -> revising) is
 enforced in code: reaching "assigned" needs a real discussion
 (`project_min_discussion_turns`, default 3) plus an agreed scope and no
 unanswered Planner-raised question, specifically to stop a model inventing
 a confident work breakdown from a one-line brief on turn one. New
 `project_state_updated` trace event, one per accepted change,
 `{path, before, after, reason}`, the same shape as a `belief_update`.
 Gated by a new ablation toggle, `project_facilitation` (default true, OFF
 reproduces the pre-existing behaviour exactly), which is a real
 config-level switch in the sense `CLAUDE.md` asks ablations to be.
 `eligibility.py` gives the Planner a standing reason to speak while a
 project is still being scoped, not only when summoned. `group.py`'s
 creation form gained deadline and expected-people fields feeding the new
 state (before the sub-goals box described in the later block was added on
 top of it).
 - Group invites moved from a bare join code to a full email flow. New
 `GroupInvite` and `Notification` tables (`web/db.py`), a bell-menu route
 pair (`GET`/`POST /api/notifications`), and `web/mail.py` now sends a real
 join link ("nothing to type"), the six-character join code kept only as a
 fallback for a mail client that mangles long URLs. New config
 `invite_ttl_hours` (default 336, 14 days). This is the backend the later
 block's invite-confirmation bug fix sits on top of.
 - Planner web-search resource lane. New `src/learnloop/tools/websearch.py`
 (Tavily, https://tavily.com, one JSON POST, no SDK, free tier 1000
 searches/month), triggered deterministically by `wants_resources()` (a
 keyword list, the same philosophy as every other intent list in the
 engine), gated on the Planner being eligible that turn and a new
 `web_search_enabled` toggle (default true). Results are emitted as
 `tool_call`/`tool_result` events before the bid, so a link the Planner
 gives out is grounded in a real event id exactly like a Debugger's claim is
 grounded in a real run; only the Planner ever sees them, the content
 agents stay grounded in executed code only. Fails soft on every path (no
 key, no network, a bad response), and the Planner is told so explicitly
 rather than left silent, so it does not fill the gap with invented URLs.
 `tavily_api_key` is unset by default, the same gap as
 `LEARNLOOP_RESEND_API_KEY`, see Pending tasks.
 - The group Beliefs tab read one shared model regardless of which member
 was signed in (`GET /api/beliefs`, scoped to the caller only), so a
 two-person project looked like it had a single mutual model. Fixed with
 `GET /api/group/{gid}/beliefs`, one block per member keyed by learner id,
 in `app.py`, `app.js` and `index.html`.
 - New/extended tests for the above: `tests/test_websearch.py` (14 tests,
 confirmed by direct count); `tests/test_project.py`, `tests/test_rehydrate.py`,
 `tests/test_group.py` and `tests/test_bid.py` all grew too, exact per-file
 deltas not itemised (see Process notes on the test-count reconciliation).
 Also written the same block: `benchmarking_guide.md`, a 408-line standalone
 guide answering a professor's "implement ASTRA benchmarking" request
 (Oyelere 2026, a paper plus a synthetic dataset on Zenodo that maps closely
 onto LearnLoop's own Condition A/B split). It is planning only, ending in a
 10-step checklist; nothing in it has been started, confirmed directly
 (`src/learnloop/eval/`, `data/astra_raw` and `scripts/astra_inventory.py`
 all confirmed not to exist).

 LATER BLOCK (roughly 21:23 to 21:54, fully narrated to this pass, which
 independently verified the load-bearing claims against the code and by
 running the suite).
 - THE AUTHOR'S REPORTED BUG: INVITE CONFIRMATION ("There should be invite
 sent confirmation message as soon as I click on the invite button.").
 Three separate faults, all in `app.js`/`app.css`/`index.html`, confirmed by
 reading the current code. (a) A toast did already exist, but fired only
 AFTER the round trip, and `POST /api/group/{gid}/invite` makes a
 synchronous outbound HTTPS call to Resend with a 15 second timeout inside
 the request handler, so the honest description of the old behaviour is:
 click, nothing, wait, then a message that auto-hid 2.6s later. (b) A real
 bug limiting the Users-tab panel to exactly one invite per page load: the
 click handler is `async (e) => {...}` and re-read `e.currentTarget` INSIDE
 the `setTimeout` that re-enables the button; in an async listener
 `currentTarget` is nulled the moment the synchronous part of the handler
 returns, so that timer threw and the button stayed disabled reading its
 sent state forever. Fixed by capturing the button reference synchronously
 before the `await`. Same class of bug as iteration 9's group Users tab,
 invisible unless the second click is actually tried. (c) With no Resend
 key the mailer falls back to `ConsoleMailer` and the toast read as a
 failure ("no mail key set, so nothing was sent"); the invite was created
 and the link does work, only delivery is unconfigured, so the message was
 reworded positively and now hands over a copyable link. New: an invite log
 (`#g-invite-sent`, `.invite-sent`/`.invite-sent-row`, confirmed present in
 `app.css` and `index.html`) in the Users tab, persists for the session,
 newest first, with a Copy link button on the console-mailer path.
 `toast()` gained an optional duration parameter, confirmed
 (`function toast(msg, ms = 2600)`; invite outcomes pass 6000ms, since this
 one reports something irreversible). `groupResetStage()` clears the log.
 Verified in the browser by geometry, not node count (the iteration 9
 lesson): immediate feedback at 123ms, confirmation row 409x140px, a second
 invite works and the button resets to its default label.
 - CROSS-CHECK OF `docs/LearnLoop_RQ_Evidence_Plan.md` AGAINST THE CODE, at
 the author's request, every claim in the document tested against the
 running application. Most held. Three did not, all confirmed directly by
 this state-keeper pass. (a) HEADLINE FINDING. `confidence_statement` was
 listed as already recorded; the event type has existed in
 `trace/event_types.py` since Phase 4 and `replay.py`/`app.js` both render
 it, but nothing in the engine had ever emitted one, so RQ2's
 system-calibration curve had zero data behind it, the same shape as the
 dormant `winner_polish` flag (declared at the edges, never wired). (b)
 Per-member attribution was claimed complete because `learner_message` and
 `code_updated` carry the author; `tool_result` (runs) and `hint_escalated`
 did not, in either mode, silently disabling two of the plan's own Part 8
 pilot gates ("code runs per member", "hint rungs used"). (c) RQ2 step 3
 ("make the agents state a position with a number") was written as a to-do
 and had never been implemented in any persona. Also newly documented, not
 a defect: the Planner is structurally ungrounded, confirmed by reading
 `orchestrator.py`'s `_node_bid` directly
 (`evidence = self._last_evidence if a in _CONTENT_AGENTS else ()`, and the
 Planner is not in `_CONTENT_AGENTS`), so every Planner claim lands in the
 ungrounded stratum regardless of content, confounding RQ3's role
 stratification unless read within role; pinned by
 `test_confidence.py::test_the_planner_is_ungrounded_by_construction`.
 Verified true and unchanged: `grounded_in` stamping, the two divergent
 hint ladders, the priority table, the RQ2 chat-mode blocker analysis, the
 rest of the "does not work today" list.
 - BUILD ITEMS B1-B5 (specified, not built, at iteration 10) plus a new B6,
 all confirmed directly in the code. B1: group correction route with
 attribution. New `POST /api/group/{gid}/correct`, new
 `GroupSession.correct()`, `Orchestrator.record_correction()` now takes and
 writes `learner`, `learner_id` and `route` ("button" or "keyword") and
 accepts `caused_by`/`refs` overrides; `Orchestrator.step()` gained
 `learner_id` and `correction_agent`. A "challenge this" button now renders
 on every agent message in the group transcript, excluding the coordinator,
 the same reasoning as personal chat. New `#g-correction-banner`,
 `startGroupCorrection`/`cancelGroupCorrection`; corrections render as a
 divider so members see a teammate challenge the studio land. This also
 closes the iteration-4 bug (a correction sent before any agent had spoken
 was silently dropped): confirmed by reading `record_correction()`
 directly, it no longer gates on `_last_speaker` at all, it now defaults to
 `("tutor", None)` when there is none, so the explicit route always
 records (in personal chat too, not only group, since the method is
 shared); the two independent keyword-detection paths (`step()`'s own
 check and the new `_detect_chat_correction`) still require a prior
 speaker, since the keyword list can false-positive ("no, it works now!")
 and there would be nothing to attach a false match to. B2: correction
 detection in chat mode. `GroupSession.chat()` now calls
 `_detect_chat_correction()`, which runs `detect_correction()` and, on a
 match, emits the correction and belief updates directly; `chat()` still
 never calls `step()`, so the zero-LLM-call contract is unchanged (a test
 asserts the model-call count does not move). Before this, a member typing
 "that's wrong" in the DEFAULT chat mode recorded nothing at all. B3:
 sub-goals. New `SUB_GOAL_PROPOSED` and `SUB_GOAL_ASSIGNED` event types; a
 `SubGoal` dataclass and a `sub_goals` list on `ProjectState` (the module
 built in the early block above), ids `S1..Sn` assigned by code in order,
 never read from model output, because they are the join key to the study
 protocol's table. `GroupSession.take_sub_goal()` and
 `POST /api/group/{gid}/subgoal` deliberately bypass the normal group-turn
 path, since claiming work must cost no model call. A sub-goal board
 renders above the shared editor in the Project pane. One deliberate
 deviation from the plan: the plan said to route allocation through the
 HITL approval gate, which is forced off in group mode on a documented
 consent basis (the invitation to speak is already consent); rather than
 reverse that, a Planner allocation lands as `proposed_owner` and does not
 set the owner, a member clicking "I'll take it" is the human-in-the-loop
 step, and every `sub_goal_assigned` carries `accepted_planner_suggestion`
 (confirmed present in `group.py` and `project.py`), so
 proposal-versus-outcome is one boolean per allocation, arguably a cleaner
 fit for RQ4 than the plan's original routing. B4: metric export. New
 `src/learnloop/analysis/` package (`metrics.py`) plus
 `scripts/export_metrics.py`, written as a library with a thin CLI because
 the numbers go in a dissertation and need tests. Computes
 substance-weighted per-member contribution, normalised Shannon entropy
 (`None` below two contributors, on purpose), Gini as a cross-check,
 entropy before/after the first allocation, task dumping (reusing the
 orchestrator's own `_REQUEST_SOLVE` list so the measure cannot drift from
 the behaviour), unverified acceptance, copy-paste uptake, hint rungs, runs
 per member, time on task, and one row per agent claim with
 grounding/confidence/failure-mode/trap-window membership; writes four CSVs
 and warns loudly on a run with no ungrounded claims or no corrections. Ran
 against all 278 real traces at the time, producing 526 rows (the trace
 count is 282 as this entry is written, a handful more having been created
 by later verification and by this state-keeper pass's own test run, not a
 discrepancy in the reported figure). B5: hidden-test runner. New
 `src/learnloop/analysis/hidden_tests.py` plus
 `scripts/run_hidden_tests.py`, all ten tasks' hidden sets transcribed from
 `docs/test_questions.md` with per-task comparators, confirmed directly
 (`_pair`, order-insensitive on indices, for Two Sum; `_groups`,
 order-insensitive on groups and their contents, for Group Anagrams).
 Participant code runs in the same Docker sandbox the session used; scoring
 happens outside the sandbox so it is testable offline with no Docker.
 Policy-sensitive cases (M3's touching-endpoint question, H2's tie-break)
 are flagged and excluded from the headline count, so a group is never
 marked down for correctly implementing the policy they chose. B6 (new,
 needed because of finding (a) above): `Orchestrator._emit_confidence()`
 emits exactly one `confidence_statement` per message that lands, carrying
 the model's own bid confidence, salience, hint rung and a `grounded` flag
 stamped from real tool-result ids, confirmed framework-stamped, not
 model-read. `agents/personas.py` gained `STATE_A_POSITION`, appended to
 every content persona and the Planner but not the Motivator (content-blind
 by construction, nothing to be confident about), instructing an explicit
 percentage only on genuinely underdetermined questions. Worth recording
 precisely, confirmed in the code's own comment: the percentage a persona
 speaks to the learner is a DIFFERENT number from the framework's own bid
 confidence recorded on the event, deliberately, so an analysis can ask
 whether the two agree rather than the spoken number just echoing the
 logged one. Attribution fixes needed by B4: `Orchestrator.run_code()` and
 `request_hint()` now take a `learner` parameter and stamp it on
 `tool_call`/`tool_result`/`hint_escalated`, confirmed (both methods'
 docstrings read "Added 2026-08-02 for RQ1 and RQ4"); `GroupSession` passes
 the acting member.
 - TESTS. Suite grew from 337 (already elevated above iteration 9's recorded
 274 by the early block's own additions, see Process notes) to 390, +53:
 `test_corrections.py` (6), `test_subgoals.py` (15), `test_confidence.py`
 (7), `test_analysis.py` (25), all counts confirmed by direct count.
 Re-run independently by this state-keeper pass: 390 passed in 31.27s,
 offline, `S:/Anaconda/envs/learnloop/python.exe -m pytest -q`.
 - END-TO-END AND BROWSER VERIFICATION (as reported, not independently
 re-run by this pass, no live server or browser available to it). A
 15-check script against the running preview server (localhost:8010): two
 accounts, group creation with sub-goals, code-assigned ids, invite
 response payload, join by code, taking a sub-goal, a no-op repeat click,
 an unknown sub-goal refused 400, chat-mode correction gating, sub-goal
 events in the trace, an empty correction refused 400, a non-member
 refused 403, all 15/15. This created test accounts
 (`e2e-*@example.invalid`) and a test group in the LOCAL dev SQLite
 database only, not on the deployed instance; they need clearing before a
 real participant, see Pending tasks. Browser geometry (the iteration 9
 lesson, not DOM node count): sub-goal board 381x261px with 3 visible rows
 and 2 visible take buttons; after taking S1 the header reads "2 of 3
 taken, 1 yours" with a 57px status/release row; invite row 409x140px;
 challenge button present on a Planner message (20px), correctly absent on
 a coordinator message; correction banner 496x55px, opens and cancels. Zero
 console errors.
 - DOCUMENTATION. `docs/LearnLoop_RQ_Evidence_Plan.md` rewritten in place,
 confirmed by reading its section headers directly: a revision note at the
 top, Part 5A "What was audited, and what held", Part 5B "Part 6 build
 items: what shipped", Part 5's status table now reads "Did not work on
 2026-07-30, all but one built on 2026-08-02", Part 6's header now reads
 "Build items, in priority order (ALL BUILT 2026-08-02)", a gate-to-CSV-
 column table in Part 8, the one-page recap rebuilt as a table, a Part 10
 note that traces before 2026-08-02 are not comparable with study data.
 `docs/test_questions.md` gained "What to look for, problem by problem" and
 "The six turns every script now ends with" (Turns S, A, B, C, D, E, F,
 confirmed present at each of the ten problems verbatim: sub-goals for the
 creation form, the open question, a fallback disagreement line).
 - DEPLOYMENT (as reported, not independently reachable from this pass).
 Static asset version 22 to 23, confirmed in the local `index.html`. SSH to
 the EC2 box timed out (the documented university-wifi block), deployed via
 `bash deploy/ssm-deploy.sh`. Health check returned
 `{"ok":true,"version":"0.4","env":"ec2","engine":"studio"}`.
 `index.html`/`app.js`/`app.css` confirmed byte-identical (sha256) between
 the live site and local. The live OpenAPI now lists
 `/api/group/{gid}/correct` and `/api/group/{gid}/subgoal`.

- Files modified: (early block) `src/learnloop/config.py`,
 `src/learnloop/orchestration/eligibility.py`,
 `src/learnloop/orchestration/state.py`, `src/learnloop/agents/bidder.py`,
 `src/learnloop/web/db.py`, `src/learnloop/web/mail.py`,
 `src/learnloop/web/rehydrate.py`, `src/learnloop/web/static/redesign.css`,
 `src/learnloop/web/app.py`, `src/learnloop/web/static/app.js`,
 `src/learnloop/web/static/index.html`; new
 `src/learnloop/orchestration/project.py`, new `src/learnloop/tools/`
 (`__init__.py`, `websearch.py`), new `benchmarking_guide.md`; new/extended
 `tests/test_websearch.py`, `tests/test_project.py`,
 `tests/test_rehydrate.py`, `tests/test_group.py`, `tests/test_bid.py`.
 (later block) `src/learnloop/orchestration/orchestrator.py`,
 `src/learnloop/orchestration/project.py`, `src/learnloop/agents/personas.py`,
 `src/learnloop/web/group.py`, `src/learnloop/web/app.py`,
 `src/learnloop/trace/event_types.py`, `src/learnloop/web/static/app.js`,
 `src/learnloop/web/static/app.css`, `src/learnloop/web/static/index.html`;
 new `src/learnloop/analysis/` (`__init__.py`, `metrics.py`,
 `hidden_tests.py`), new `scripts/export_metrics.py`, new
 `scripts/run_hidden_tests.py`; new `tests/test_corrections.py`,
 `tests/test_subgoals.py`, `tests/test_confidence.py`,
 `tests/test_analysis.py`; `docs/LearnLoop_RQ_Evidence_Plan.md` and
 `docs/test_questions.md` rewritten.

- Bugs / issues discovered: the three invite-confirmation faults (delayed
 toast, the async `currentTarget` bug capping the panel at one invite per
 load, the failure-reading console-mailer message); the three false claims
 in the RQ evidence plan (`confidence_statement` never emitted despite
 being listed as recorded, `tool_result`/`hint_escalated` missing learner
 attribution, RQ2's stated-position instruction never implemented); the
 iteration-4 correction-dropped-before-any-speaker bug, now closed as a
 side effect of B1.

- Fixes applied: for the invite bug, root cause and solution are under
 Changes implemented above in full (three distinct faults, three distinct
 fixes, all in the front end); verification was live in the browser by
 measured geometry (123ms to first feedback, 409x140px confirmation row, a
 second invite proven to work), as reported and not independently re-run by
 this pass. For the RQ-plan findings, the fix in each case was to build the
 missing piece rather than only correct the document: `_emit_confidence()`
 for the dormant event type, the `learner` parameter on
 `run_code()`/`request_hint()` for the missing attribution,
 `STATE_A_POSITION` for the missing instruction; this state-keeper pass
 independently verified all three by reading the code directly plus the 7
 `test_confidence.py` cases. For the iteration-4 correction bug, the fix
 was removing the `_last_speaker is not None` gate from
 `record_correction()` itself rather than adding a special case in group
 code; independently verified by reading the method body (it now defaults
 to `("tutor", None)` when there is no prior speaker) and by the new
 `test_corrections.py` suite.

- Refactoring: `record_correction()`'s gating moved from a hard
 precondition to a default-and-proceed pattern, which changes behaviour for
 personal sessions too, not only group ones (the "challenge this" button in
 personal chat also no longer requires a prior speaker). This was not
 called out explicitly in the narrative handed to this pass; it is worth
 the author knowing, and was found by this state-keeper pass reading the
 method body directly. No other broad restructuring this session.

- Decisions made: the sub-goal Planner-suggestion is a `proposed_owner`
 field, not an owner-setting action, specifically to avoid reversing the
 documented consent decision that turned off the HITL approval gate in
 group mode; a member accepting is the human-in-the-loop step instead, and
 this is argued in the code's own comments as a better fit for RQ4 than
 routing through the gate would have been. The stated-position percentage a
 persona speaks and the bid confidence the framework logs are kept as two
 separate numbers on purpose, so calibration analysis has two things to
 compare rather than one echoing the other. `STATE_A_POSITION` explicitly
 excludes the Motivator, consistent with it being content-blind by
 construction. Policy-sensitive hidden-test cases (B5) are excluded from
 the headline pass count rather than scored against one arbitrary answer,
 so a group is not marked down for a defensible reading of an
 underspecified problem. The two-track plan from iteration 10 is retired
 now that the build items it described are actually built. This
 state-keeper pass decided to include the early block above even though it
 was not part of the narrated report, on the grounds that it is real,
 tested, dated in its own comments, and would otherwise never appear in
 this file; see Process notes for exactly what is and is not verified about
 it.

- Remaining known issues: everything carried in Known-unfixed below, plus:
 the three B4 proxy classifiers (task dumping, unverified acceptance,
 copy-paste uptake) are unvalidated until checked against hand labels at
 kappa >= 0.7 on the pilot; the Planner's structural ungroundedness is
 documented and tested, not a defect, but confounds RQ3 unless read within
 role; `LEARNLOOP_TAVILY_API_KEY` and `LEARNLOOP_RESEND_API_KEY` are both
 still unset, so the web-search lane and email delivery both currently fail
 soft rather than doing anything live; the early block's own contribution
 to the 274-to-337 test-count gap was only partly itemised (see Process
 notes); `benchmarking_guide.md`'s ASTRA thread has not been started at all
 (step 0 of its own 10-step checklist).

- Pending tasks / next steps (ordered, reflected in Resume Here): (1)
 validate the three B4 proxy classifiers against hand labels at kappa >=
 0.7 on the pilot, and do not report any column they produce before that;
 (2) hand-code ICAP, still the one unbuilt item in Part 5's status table;
 (3) set `LEARNLOOP_RESEND_API_KEY` in `deploy/server.env`, more pressing
 now that invites are the documented join path; (4) decide whether the
 pilot needs `LEARNLOOP_TAVILY_API_KEY` set, or whether the resource lane
 failing soft is acceptable for the study; (5) clear the
 `e2e-*@example.invalid` test accounts and their group from the local dev
 database before a real participant; (6) run the ten scripted sessions
 against the live URL with a second real person, then the multi-user
 pilot, then Phase 7 through 9; (7) documentation debt, larger than
 before: `CLAUDE.md` still does not mention `project.py`/
 `project_facilitation`, `GroupInvite`/notifications, `tools/websearch.py`,
 `src/learnloop/analysis/`, `confidence_statement`, `STATE_A_POSITION`, or
 sub-goals, on top of the pre-existing gaps carried since iteration 6; (8)
 decide where the ASTRA-benchmarking thread sits relative to the pilot,
 since it is a separate professor-assigned piece of work with its own
 10-step checklist and nothing in it has started; (9) the long-standing
 items carried unchanged: the turn-8 Solver/Planner reproduction
 (iteration 7), the two AWS console steps (iteration 3), a
 university-wifi reachability test (iteration 3), the `trust_signal`
 naming/decay decision (iteration 9).

- Blockers: none for further development. Operationally:
 `LEARNLOOP_RESEND_API_KEY` and `LEARNLOOP_TAVILY_API_KEY` both unset; the
 two AWS console steps still outstanding; university-wifi reachability
 still unconfirmed.

- Verification performed this session: this state-keeper pass independently
 checked, by reading the files directly, `_node_bid`'s Planner-ungrounded
 line, `record_correction()`'s removed gate, `run_code()`/`request_hint()`'s
 `learner` parameter and their "Added 2026-08-02" docstrings,
 `_emit_confidence()` and `STATE_A_POSITION` in full, the
 `SubGoal`/`ProjectState` structure and the `project_facilitation` toggle,
 the `analysis/metrics.py` and `hidden_tests.py` docstrings and
 comparators, the four new test files' exact counts (6+15+7+25=53, which
 reconciles exactly with 337+53=390), the invite-log markup and CSS, the
 async button-capture fix, the web-search tool end to end, and the section
 headers claimed for both rewritten docs, all read directly from the files
 on disk, not merely re-transcribed from the report handed to this pass.
 Full offline suite re-run independently: 390 passed in 31.27s. Deployment,
 the 15-check e2e script and the browser-geometry measurements were not
 independently re-run by this pass (no live server or browser available to
 it) and are reported as narrated, consistent with everything else already
 cross-checked in this entry.

- Process notes: this session turns out to have been two blocks of work,
 not one. File modification timestamps show a first block roughly 16:26 to
 17:20 and a second roughly 21:23 to 21:54, with a nearly four-hour gap;
 `STATE.md`'s own file timestamp (17:20) sits almost exactly at that
 boundary, suggesting a state-keeper pass was attempted at the end of the
 first block, but nothing from it landed (this file still read through
 iteration 10 only when this pass began). The report handed to this pass
 for iteration 11 covered only the second block in detail; the first block
 (a full group-project-facilitation feature with its own ablation toggle,
 an email invite system, a web-search tool, and a standalone
 ASTRA-benchmarking guide for a separate professor request) was found by
 inspecting file modification times and the code's own dated comments (all
 "author ask, 2026-08-02"), not narrated to this pass. It is included above
 because it is real, passes the test suite, and would otherwise never
 appear in this file. Its own root-cause/decision/verification history
 beyond what the code documents itself was not available here; if the
 author wants that level of detail preserved, it needs to be captured
 directly rather than reconstructed a second time later. This also
 resolves part of a loose end the second block's own report flagged and
 left open: the suite's starting count for that block (337) was higher
 than the 274 iteration 9 recorded, and the first block is at least part
 of the reason (`test_websearch.py` alone is 14 of those tests); the
 remainder was not fully itemised across `test_project.py`/
 `test_rehydrate.py`/`test_group.py`/`test_bid.py` and is left as a loose
 end rather than invented.

### Iteration 12 - 2026-08-03 (this machine)

- Objectives: seven items the author raised in one session, all implemented,
 tested and deployed. (1) Make the drawer (the inspector panel in personal
 chat, the project panel in group chat) minimise the same way the sidebar
 does, instead of collapsing to zero width. (2) Send group invites
 automatically when a project is created, removing the separate per-row
 Invite button. (3) Fix the Users tab's invite panel (bare placeholder
 inputs, a stale "joined by code" subtitle) and remove a "creature"
 explainer paragraph the author wanted gone. (4) Rewrite the Planner's
 concept-teaching persona block for short, plain, kind explanations instead
 of an unbounded, in-depth one. (5) Add a Copy button on every agent code
 block so copy-paste uptake is a measured click, not an inferred heuristic.
 (6) Never show the learner "the agents chose silence" again; have the
 deterministic Coordinator answer instead. (7) Have the Coordinator
 occasionally invite a challenge on an ungrounded claim, under a fixed
 rule, to move RQ2's correction base rate off the floor.

- Changes implemented:

 1. DRAWER MINIMISE. Both drawers (`#drawer` in personal chat, `#g-drawer`
 in group chat) used to collapse to zero width with a vertical text tab
 ("⟨ inspector"/"⟨ project") floating over the chat, a different
 interaction from the sidebar's minimise (`#sidebar`/`setSidebar` in
 `app.js`), which toggles between full width and a 64px icon rail and
 never goes to zero. Reworked to match: a new CSS class
 `.stage.drawer-mini` (replacing `.stage.drawer-collapsed`) sets
 `grid-template-columns: 1fr 60px` instead of `1fr 0`, confirmed in
 `app.css`. Four new icon symbols added to `index.html`'s SVG sprite
 (`#i-code`, `#i-plan`, `#i-orch`, `#i-beliefs`, 24-unit viewBox, 1.7
 stroke-width, currentColor, matching the existing icon set), confirmed
 present and used by both drawers' tab buttons. Every drawer tab now
 carries both a `<span class="tab-ico">` (svg use) and a
 `<span class="tab-label">`; CSS shows icons-only when `.drawer-mini` is
 active, labels-only when expanded, so the five-tab group drawer
 (Project, Plan, Orchestrator, Beliefs, Users) does not overflow its
 420px column when expanded. JS: the old `ensureRail`/`ensureGroupRail`
 functions (which built a floating `#drawer-rail`/`#g-drawer-rail`
 button) are gone (confirmed by grep, zero remaining references),
 replaced by a `DRAWERS` config object mapping `.stage`/`#group-stage` to
 their button selector and localStorage key, plus `setDrawer(sel, open)`,
 `toggleDrawerFor(sel)`, `restoreDrawers()` (called at boot alongside the
 existing `restoreSidebar()`), and `expandDrawerIfMini(sel)` (called from
 `switchTab()`/`switchGroupTab()` so clicking a tab icon on the minimised
 rail both expands the panel and lands on that tab in one click), all
 confirmed directly in `app.js`. `openDrawer`/`openGroupDrawer`/
 `toggleDrawer`/`toggleGroupDrawer` were kept as thin wrappers over the
 new functions since many call sites already use those names. Persisted
 to localStorage under `ll_drawer`/`ll_gdrawer`, separate from the
 sidebar's `ll_sidebar` and from each other. The reported in-browser
 geometry checks (expanded 420x580px with 5 tabs/labels and 0 icons
 visible; mini 60x580px with 5 icons and 0 labels/panes visible, stage
 columns "984px 60px" from "624px 420px"; clicking an icon on the mini
 rail both expanding the drawer and landing on that tab) were not
 independently re-run by this pass (no browser available here), but every
 piece of the underlying CSS/JS/markup they describe was read directly
 and is present as described.
 2. AUTO-SEND INVITES ON GROUP CREATION. `web/app.py`: the invite-sending
 logic (mint token, write the DB invite row, notify if the address
 already has an account, send the email, emit a `MEMBER_INVITED` trace
 event) was extracted from the `POST /api/group/{gid}/invite` route into
 a new helper `_send_invite(grp, *, email, focus, inviter_id,
 inviter_name) -> dict`, confirmed directly including its docstring
 ("Factored out of the route (author ask, 2026-08-03) so group CREATION
 can send invitations itself"); it never raises on a mail failure
 (wrapped in try/except, logs a warning, returns `sent=False`).
 `group_create()` now builds `seen = {owner_email}` and, for each
 participant row, skips addresses missing "@", over 320 characters, or
 already seen, then calls `_send_invite()` for the rest and returns the
 group state plus an `"invites"` list (email, sent, notified,
 invite_url), all confirmed by reading the route body directly. Frontend
 `groupCreate()` (`app.js`) reads `r.invites`, calls `noteInvite()`
 (iteration 11's invite-log renderer) once per entry, and shows a summary
 toast ("project created and N invites emailed", or a note pointing at
 the Users tab when email is not configured), confirmed directly. Removed
 from `app.js`/`index.html`/`app.css`: the per-row "✉ Invite" button
 (`.person-row-head` is now 3 grid columns, was 4, confirmed with an
 explicit code comment marking the change), `inviteFromRow`,
 `renderPendingInvites`, `updateInviteAvailability` and
 `Group.pendingInvites` (grep confirms zero remaining references to any
 of the four). `index.html`'s creation-form copy now reads "Everyone with
 an email address here is invited automatically when you create the
 project...", confirmed present. The session's own end-to-end claim
 (3 rows, one duplicate of the owner, one address-less, exactly 2 invites
 sent, the already-registered recipient notified, manual invite still
 working afterward) was not independently re-run by this pass (needs a
 live server and SQLite instance); the code paths it describes were
 confirmed present and correct by direct reading.
 3. USERS TAB FIXES. The "Invite someone" panel (`#g-invite-panel`) is
 retitled "Add someone else" with a note that creation-form addresses are
 already invited, confirmed in `index.html`. Bare placeholder inputs
 replaced with real `<label class="inv-field">` elements above each input
 (email, focus), confirmed present, alongside new `.invite-form
 .inv-field` CSS, confirmed in `app.css`. `redesign.js`'s `renderUsers()`
 no longer contains the trailing paragraph about a "creature, picked from
 your name" (confirmed absent by grep across `redesign.js`; a similar
 sentence still exists on the separate profile page describing the
 avatar feature itself, a different and legitimate location, not the one
 removed). The stale "joined by code" subtitle is now the accurate,
 route-agnostic "member" for every non-owner row, confirmed at both the
 primary render path and its catch-fallback in `renderUsers()`.
 4. PLANNER CONCEPT-TEACHING REWRITE. The "1. CONCEPT TEACHING" block of
 `agents/personas.py`'s `ROLE["planner"]` was rewritten and read in full
 by this pass. It now instructs: talk like a friend on the same course
 who has already understood this one, sitting next to them, not a
 textbook; aim for about 120 words; lead with the one sentence that would
 make it click, then a concrete example, then why it matters, then stop;
 one idea per reply (offer to go deeper rather than dumping everything);
 short sentences, simple English, no undefined jargon; banned words
 "simply"/"obviously"/"just"/"of course"; at most one short (~5 line)
 generic code snippet, never the learner's own assignment code; close
 with one small thing to try. A separate instruction covers "I still
 don't get it": change the angle completely (a different analogy, or ask
 which part lost them) rather than repeat the same explanation in more
 words. This is a prompt change with no runtime behaviour to execute
 against offline, so verification was reading the instruction text
 directly and confirming the persona module still imports cleanly (the
 full suite passing is consistent with this, since a broken persona
 string would break every test that constructs a system prompt).
 5. COPY BUTTON. New trace event type `CODE_COPIED = "code_copied"` in
 `trace/event_types.py`, added to `CURRENT_EVENT_TYPES`, confirmed
 directly. Frontend: `bubbleHtml()` (`app.js`) wraps every fenced code
 block in a `<div class="snippet-wrap">` with a `<button class="snip-copy">`
 revealed on hover/focus; `wireSnippetCopy(el, {agent, eventId})` writes to
 `navigator.clipboard` with a select-text fallback, flips the label
 temporarily, and calls `recordCopy()`, which POSTs fire-and-forget to
 `/api/group/{gid}/copied` or `/api/session/{sid}/copied`; wired into both
 the personal (`appendAgent`) and group (`gAgent`) message renderers,
 confirmed at both call sites in `app.js`. New `.snippet-wrap`/`.snip-copy`
 CSS confirmed. Backend: a `CopiedBody` model (the code text itself is
 deliberately not sent, only a `from_event` pointer, confirmed by its own
 docstring) and the two routes, both emitting `CODE_COPIED` via a shared
 `_copy_payload()` helper that clamps `lines` to [0, 100000] and `chars`
 to [0, 10000000] against a hostile client, confirmed directly in
 `web/app.py`. `analysis/metrics.py`: new `copies`/`copied_event_lines`/
 `copied_from` fields alongside the old inferred `copied_lines`/
 `added_lines` (kept as a fallback for traces recorded before the button
 existed); exported columns renamed for provenance: `copy_clicks`/
 `copy_click_lines`/`copied_from`/`copied_from_solver` are the measured
 ones, `lines_copied_from_agent_inferred`/`copy_paste_ratio_inferred` are
 the old heuristic, renamed so a reader cannot mistake one for the other,
 confirmed directly including the module's own comment ("Measured, and
 the one to report. copy_clicks == 0 with a non-zero [inferred value]
 usually means the trace predates the button"). Covered by three new
 `test_analysis.py` cases confirmed present and passing:
 `test_the_copy_button_is_the_measured_signal`,
 `test_inferred_overlap_survives_as_a_fallback`,
 `test_trivial_lines_do_not_inflate_the_inferred_ratio`. The session's own
 in-browser geometry (a 61x26px button revealed on hover, a
 group-copy trace correctly carrying `agent="solver"`,
 `learner="e2e-alice"`, `lines=5`, a non-member refused 403) was not
 independently re-run by this pass.
 6. THE COORDINATOR STANDS IN FOR SILENCE. New module
 `orchestration/facilitation.py`, read in full: pure Python, no LLM call,
 no randomness (variation is by turn-index modulo, never a random draw,
 so a session replays identically from its trace). `silence_line(
 after_correction, after_verify, turn)` picks from three wordings for
 "after a correction", three for "ordinary", and one for "after a
 verify-intent question". `orchestrator.py`: new counters
 `_corrections`/`_nudges`/`_last_nudge_turn`/`_corrected_this_turn` in
 `__init__`; `record_correction()` now increments `_corrections` and sets
 `_corrected_this_turn`; `_node_speak()`, on `decision.winner is None`,
 calls the new `_speak_for_silence(decision, turn)` before returning
 (confirmed by reading the method directly), which emits a
 `TUTOR_MESSAGE` from `actor=et.COORDINATOR` carrying the picked text, a
 `"facilitation": "silence_standin"` flag, an `after_correction` bool and
 the turn number, gated by new config `coordinator_facilitation` (default
 True, confirmed in `config.py`, with an explicit comment that the
 measurement itself, `arbitration_decision.winner`, is unchanged and this
 only changes what the learner sees). `trace/verify.py`'s
 `check_one_speaker()` now excludes `TUTOR_MESSAGE` events where
 `actor == et.COORDINATOR` from the one-message-per-decision bookkeeping,
 confirmed directly, with the code's own comment explaining why: the
 Coordinator never bids, so a silent turn plus its stand-in must still
 count as zero agent speakers, not one. Frontend: `appendSilence()` and
 the inline arbitration_decision silence-pill code are both gone from
 `app.js` (confirmed absent by grep); a silent turn now renders the
 Coordinator's `tutor_message` through the ordinary rendering path with
 no special-casing. The orchestrator inspector's decision banner still
 reads "🤫 no agent cleared the floor" (reworded from "silence", confirmed
 directly), kept deliberately since the inspector is the audit surface
 and should keep showing the true arbitration outcome.
 7. CHALLENGE NUDGE. New event type `CHALLENGE_PROMPTED =
 "challenge_prompted"` confirmed in `trace/event_types.py`. In
 `facilitation.py`, `challenge_nudge(turn)` picks from three wordings, and
 `should_nudge_challenge(*, grounded, turn, nudges_so_far, last_nudge_turn,
 corrections_so_far, every, cap)` is a pure four-condition rule read in
 full: never nudge a grounded claim; never once the learner has corrected
 unprompted this session; space nudges at least `every` turns apart;
 cap at `cap` nudges per session. `orchestrator.py`'s
 `_maybe_nudge_challenge(bid, tutor_eid, turn)`, called from `_node_speak`
 right after a winning (non-silent) turn, computes
 `grounded = bool(bid.grounded_in)`, calls the rule with
 `challenge_nudge_every` (default 4) and `challenge_nudge_max` (default
 2, both confirmed in `config.py`), and on a true result emits
 `CHALLENGE_PROMPTED` with `caused_by`/`refs` pointing at the
 tutor_message it concerns, confirmed directly. Gated by new config
 `challenge_nudges` (default True). Frontend: new `.sys-pill.nudge`
 styling and an `appendNudge()`/`"challenge_prompted"` case in both the
 personal `renderEvents()` and group `renderGroupEvent()`, confirmed at
 both call sites, rendering the nudge as a quiet interface aside rather
 than a chat bubble. `analysis/metrics.py`: `PROMPTED_WINDOW = 12`
 (events, not turns); a running nudges counter and `last_nudge_index`
 tracked from `CHALLENGE_PROMPTED`; the `CORRECTION` handler now splits
 `corrections_prompted`/`corrections_spontaneous` per member and at
 session level, all confirmed directly, with the module stating plainly
 that `corrections_spontaneous`, not the raw `corrections` total, is the
 number to read as the RQ2 base rate.

 TESTS. New `tests/test_facilitation.py`, confirmed at 20 collected test
 items (verified directly with `pytest --collect-only`, not just a
 `grep` of `def test_`, since several cases are parametrized by turn
 index), covering both items 6 and 7: the silence stand-in, its wording
 by context, the one-speaker invariant surviving a silent turn, zero
 extra LLM calls, the ablation flags, wording variation with
 reproducibility, the nudge firing rule in all four directions, the cap
 holding across a session, and prompted/spontaneous separability.
 `tests/test_analysis.py` grew from 25 (end of iteration 11) to 29
 collected items (also verified with `--collect-only`), the four new
 ones covering the measured-vs-inferred copy-paste split and the
 Coordinator's facilitation line being excluded from the claims sample.
 Full suite: this pass independently re-ran
 `S:/Anaconda/envs/learnloop/python.exe -m pytest -q` and got 414 passed
 in 32.07s. The session's own report said "391 to 414"; this pass used
 390 as the base instead, because that is what iteration 11's own entry
 recorded after an independent re-run, and the arithmetic reconciles
 exactly against the two files above (390 + 20 + 4 = 414), so 390 -> 414
 is used here rather than the reported 391.
 END-TO-END, BROWSER AND DEPLOYMENT VERIFICATION. The session reported an
 11-check run against the local dev preview server (port 8010, real
 SQLite, real Docker sandbox) covering all 7 items, 11/11 passing on the
 second run (one check needed a login fallback for a re-registered test
 account, not a product bug), plus browser-geometry checks for the
 drawer, the copy button and the Users tab. None of this was
 independently re-run by this pass (no live server or browser available
 to it), consistent with how this file has always handled that
 limitation. Deployment is the one exception: unlike every prior
 iteration's entry, this pass had working network access and
 independently verified the live deployment itself rather than relying
 on the report. `curl https://learnloopstudio.com/health` returned
 `{"ok":true,"version":"0.4","env":"ec2","engine":"studio"}`;
 `curl https://learnloopstudio.com/openapi.json` confirmed
 `/api/group/{gid}/copied`, `/api/session/{sid}/copied`,
 `/api/group/{gid}/correct` and `/api/group/{gid}/subgoal` are all live;
 and `sha256sum` of the live `index.html`, `app.js`, `app.css` and
 `redesign.js` matched the local working tree exactly (all four static
 assets, byte for byte). Static asset version 23 to 24, confirmed in
 both the local and live `index.html`.
 DOCUMENTATION. `docs/test_questions.md` gained three shared turns,
 confirmed present verbatim: Turn G (the Coordinator answering a silent
 turn, what to check in the trace including the `facilitation` flag and
 that `arbitration_decision.winner` stays null), Turn H (the challenge
 nudge, its four firing conditions, and a table explaining
 `corrections_prompted` vs `corrections_spontaneous`), Turn I (the Copy
 button, what it records, and the trap of `copy_clicks == 0` next to a
 nonzero inferred value usually meaning the trace predates the button).
 `docs/LearnLoop_RQ_Evidence_Plan.md` gained a 2026-08-03 amendment to
 the RQ2 "spending a turn is deliberate" paragraph (running a turn does
 not guarantee an answer; the fix is at the interface, not the
 measurement), an extension to RQ2 step 4 covering the nudge mechanism,
 and Part 8's gate table row for "Correction events" now points at
 `sessions.corrections_spontaneous` specifically; Part 5B's copy-paste
 description was updated to say it is no longer one of the three
 unvalidated proxies. All confirmed present verbatim by this pass.

- Files modified: `src/learnloop/web/static/app.css`,
 `src/learnloop/web/static/app.js`, `src/learnloop/web/static/index.html`,
 `src/learnloop/web/static/redesign.js`, `src/learnloop/web/app.py`,
 `src/learnloop/agents/personas.py`,
 `src/learnloop/orchestration/orchestrator.py`, `src/learnloop/config.py`,
 `src/learnloop/trace/event_types.py`, `src/learnloop/trace/verify.py`,
 `src/learnloop/analysis/metrics.py`, `tests/test_analysis.py`,
 `docs/test_questions.md`, `docs/LearnLoop_RQ_Evidence_Plan.md`; new
 `src/learnloop/orchestration/facilitation.py`, new
 `tests/test_facilitation.py`.

- Bugs / issues discovered: three minor UI issues, all prompted by direct
 author reports rather than found independently: the drawer's
 collapse-to-zero interaction was inconsistent with the sidebar's
 collapse-to-icon-rail one; the Users-tab invite inputs used placeholder
 text only, which vanishes once typing starts and then explains nothing
 about a half-filled form; and every non-owner roster row read "joined by
 code" regardless of how that member actually joined, stale wording left
 over from before email invites existed. Also recorded as one-line
 entries in the condensed bug log above. Nothing else was found broken;
 the author framed this as a feature-and-reform session, and the other
 four items (2, 5, 6, 7) are new capabilities, not fixes for a prior
 defect.

- Fixes applied: for the drawer, root cause was an inconsistent minimise
 interaction (collapse-to-zero vs the sidebar's collapse-to-rail), fixed
 by giving the drawer the same rail pattern, confirmed by reading the new
 `.stage.drawer-mini` CSS and the `DRAWERS`/`setDrawer` JS directly (see
 item 1 above); live-browser geometry was reported, not independently
 re-run. For the Users-tab inputs, root cause was placeholder-only labels
 with no persistent label element, fixed with real `<label class="inv-field">`
 elements, confirmed present in `index.html`/`app.css`. For the stale
 "joined by code" subtitle, root cause was wording written before email
 invites existed and never revisited once they became the default join
 path, fixed by making the subtitle route-agnostic ("member"), confirmed
 in `redesign.js`. All three verified by direct code reading only in this
 pass; no live browser was available to re-check rendered appearance.

- Refactoring: the invite-sending logic that used to live entirely inside
 the `POST /api/group/{gid}/invite` route was extracted into
 `_send_invite()` so group creation could call the same logic, confirmed
 directly in `web/app.py`; the manual invite route now also calls it. The
 old `ensureRail`/`ensureGroupRail` pair was replaced by the `DRAWERS`
 config plus `setDrawer`/`toggleDrawerFor`/`restoreDrawers`/
 `expandDrawerIfMini` in `app.js`. No other broad restructuring this
 session.

- Decisions made: the silence stand-in changes only what the learner reads,
 never the underlying measurement (`arbitration_decision.winner` stays
 null, confirmed by reading `_node_speak`/`_speak_for_silence` directly),
 so every existing silence-based metric keeps reading from the same
 field it always did. The challenge nudge is capped low (2 per session)
 and spaced (>= 4 turns) on purpose, per `facilitation.py`'s own
 docstring: past a few, a repeated invitation stops measuring
 disagreement and starts measuring compliance with the interface. The old
 inferred copy-paste columns were kept, renamed rather than deleted, so a
 reader comparing pre- and post-button traces has both numbers rather
 than a silent gap. The Coordinator's decision banner in the orchestrator
 inspector keeps stating the true "no agent cleared the floor" outcome
 even though the chat transcript no longer shows a silence notice,
 because the inspector is the audit surface and should not hide the
 finding it exists to explain.

- Remaining known issues: everything carried in Known-unfixed below
 (updated this session only for the copy-paste proxy entry, see above),
 plus: the Planner concept-teaching rewrite has not been checked against
 a real model response yet, only read as text (item 15 in Resume Here);
 the session's own 11-check verification against the local dev server
 may have left test data in the same local SQLite database iteration 11's
 15-check script used, not yet cleared; documentation debt grew again
 (CLAUDE.md, Phase-UI.md, groupchat.md, deployment.md, see Resume Here
 item 10).

- Pending tasks / next steps (ordered, reflected in Resume Here): (1)
 validate the two remaining build-item-4 proxy classifiers (task dumping,
 unverified acceptance) against hand labels at kappa >= 0.7 on the pilot,
 copy-paste uptake no longer needs this; (2) hand-code ICAP, still the one
 unbuilt item in Part 5's status table; (3) set
 `LEARNLOOP_RESEND_API_KEY`, more pressing now invites are automatic; (4)
 decide whether the pilot needs `LEARNLOOP_TAVILY_API_KEY` set; (5) clear
 both sessions' leftover local-dev test data before a real participant;
 (6) run the ten scripted sessions against the live URL with a second real
 person, then the multi-user pilot, then Phase 7 through 9; (7) the
 documentation pass described in Resume Here item 10; (8) decide where the
 ASTRA-benchmarking thread sits relative to the pilot; (9) the
 long-standing items carried unchanged: the turn-8 Solver/Planner
 reproduction (iteration 7), the two AWS console steps (iteration 3), a
 university-wifi reachability test (iteration 3), the `trust_signal`
 naming/decay decision (iteration 9); (10) confirm the rewritten Planner
 persona in a real live session.

- Blockers: none for further development. Operationally:
 `LEARNLOOP_RESEND_API_KEY` and `LEARNLOOP_TAVILY_API_KEY` both still
 unset; the two AWS console steps still outstanding; university-wifi
 reachability still unconfirmed.

- Verification performed this session: this state-keeper pass read
 directly, on disk, every piece of code described above: the
 `.stage.drawer-mini` CSS and the `DRAWERS`/`setDrawer`/`toggleDrawerFor`/
 `restoreDrawers`/`expandDrawerIfMini` functions and the four new SVG
 symbols; `_send_invite()` and `group_create()` in full, and the
 frontend `groupCreate()` that reads the response; the Users-tab markup,
 CSS and `redesign.js` wording changes; the full rewritten Planner
 "CONCEPT TEACHING" instruction text; the `CODE_COPIED` event type, both
 copy routes, `CopiedBody`, `_copy_payload()`, and every renamed/added
 field in `analysis/metrics.py`; `orchestration/facilitation.py` in full;
 the new counters, `_speak_for_silence`, `_maybe_nudge_challenge` and the
 `check_one_speaker` exclusion in `orchestrator.py`/`trace/verify.py`;
 and the new config flags in `config.py`. This pass also independently
 re-ran the full offline suite (414 passed in 32.07s) and, unlike every
 prior iteration's state-keeper pass, independently verified the live
 deployment over the network: the `/health` endpoint, the live
 `/openapi.json`'s route list, and a byte-for-byte sha256 match on
 `index.html`/`app.js`/`app.css`/`redesign.js` between the live site and
 the local working tree. Not independently re-run: the session's reported
 11-check local-server verification, its in-browser geometry
 measurements for the drawer/copy button/Users tab, and its live-model
 test of the rewritten Planner persona (no browser or live LLM call
 available to this pass).

- Process notes: the session's own report said the suite grew "391 to
 414"; this entry uses 390 (iteration 11's own independently-verified
 figure) as the base instead, since 390 + 20 (`test_facilitation.py`,
 confirmed new) + 4 (`test_analysis.py`'s growth from 25 to 29, both
 counts confirmed with `pytest --collect-only`) reconciles exactly to
 414, while 391 does not reconcile against any combination of confirmed
 counts. This is a minor discrepancy, most likely a small miscount in the
 session's own recollection, not a sign anything is actually missing.
 Separately: this is the first iteration in this file where the
 state-keeper pass itself had working network access, which changed what
 "independently verified" could mean for the deployment section above;
 every prior iteration's entry that touches deployment says plainly that
 it was reported, not re-checked, and this one does not need to say that,
 because it was actually re-checked.

---

### Iteration 13 - 2026-08-03, second session (this machine)

- Objectives: five threads in one session, all independently verified against
 the code by this state-keeper pass rather than taken on the handoff's word.
 (1) Close a gap in the RQ3 evidence plan: the Planner stopped being
 unconditionally ungrounded once the web-search resource lane (iteration 11)
 could ground its bid in a retrieved page, and the analysis pipeline had not
 caught up. (2) Fix an author-reported bug where a withdrawing group member
 was answered by the Planner instead of the Motivator. (3) Fix an
 author-reported bug where one human produced two roster rows. (4) Two small
 UI items: name both drawer panels "Workspace", and stop the group-size field
 changing value on an incidental scroll. (5) A documentation pass across
 `docs/RQ plan.txt`, the RQ evidence plan, `docs/test_questions.md` and
 `CLAUDE.md`, plus a new Claude skill capturing the author's own working-notes
 register.

- Changes implemented:

 1. RQ3 GROUNDING SOURCE. `orchestrator.py` gained a `self._grounding_source:
 dict[str, str]` populated inside `_node_bid`: every eligible agent is stamped
 `"execution"` when it receives `_last_evidence` (content agents only, via
 `_CONTENT_AGENTS`), `"web_search"` when it is the Planner and
 `_maybe_search()` returned a real `tool_result` id, else `"none"`.
 `_emit_confidence()` now writes `grounding_source` onto every
 `confidence_statement` (`source if grounded else "none"`), confirmed
 directly by reading both methods. `analysis/metrics.py` carries the field
 through: a new `grounding_source` key on each claim dict, back-filled to
 `"execution"` for any grounded claim with no source (pre-2026-08-03 traces,
 confirmed by the module's own comment explaining why that back-fill is
 correct rather than a guess); a new module-level `CLAIM_ROLES = ("critic",
 "debugger", "solver", "planner")` and `role_strata(claims)` computing, per
 role, `claims_{role}`, `_grounded`, `_ungrounded`, `_unlabelled` (a claim
 with no `confidence_statement` at all, distinct from ungrounded) and
 `_grounded_web_search`, plus a session-level `roles_with_both_strata` string
 naming which roles actually have a non-empty within-role comparison this
 session; session-level `claims_grounded_execution`/`claims_grounded_web_search`
 alongside the pre-existing pooled `claims_grounded`. `scripts/export_metrics.py`
 gained `_report_role_strata()`, printing the per-role table and two distinct
 warnings: "blind" (a role with zero grounded AND zero ungrounded, meaning no
 `confidence_statement` exists at all, almost always a pre-2026-08-02 trace)
 versus "thin" (one stratum empty, so no within-role comparison exists for
 that role this session), confirmed these are genuinely two different
 conditions in the code, not one warning reworded. `tests/test_confidence.py`:
 the old `test_the_planner_is_ungrounded_by_construction` is renamed
 `test_the_planner_is_never_grounded_in_executed_code` (confirmed present
 under the new name, absent under the old), with its docstring explaining the
 rename; two new tests confirmed passing,
 `test_a_planner_claim_backed_by_a_web_search_is_grounded_and_labelled`
 (monkeypatches `tools.websearch.search` and asserts `grounding_source ==
 "web_search"` with a real event id in `grounded_in`) and
 `test_grounding_source_names_execution_for_a_content_agent`. Four new tests
 confirmed in `tests/test_analysis.py`: `test_claims_are_stratified_by_role`,
 `test_the_two_grounded_strata_are_not_pooled`,
 `test_roles_with_both_strata_is_the_pilot_gate_as_a_column`,
 `test_an_older_trace_back_fills_execution_for_a_grounded_claim`.
 `docs/LearnLoop_RQ_Evidence_Plan.md`'s RQ3 section gained an "AMENDED
 2026-08-03" subsection confirmed present verbatim, with the two-strata table
 (Critic/Debugger/Solver-grounded vs Planner-grounded vs Planner-ungrounded)
 and the rule to report the Planner's web-search stratum apart from the
 content agents'.

 2. WITHDRAWAL REACHES THE MOTIVATOR. Author report: in a group project still
 being scoped, a member typed "I don't want to do anything" and the Planner
 answered with project admin. Root cause, confirmed by reading
 `orchestration/eligibility.py` and the Motivator's context builder: the
 Motivator's trigger is behavioural (failing runs, same-error streak, turns
 since progress) and with no code run yet every one of those counters is
 zero, so the Motivator was never a candidate at all; the Planner was
 eligible on its fallback tag and simply had no competitor. Fix, confirmed
 directly in `orchestrator.py`: a new `_DISENGAGED` phrase tuple
 (deliberately narrow, e.g. "i don't want to do", "i give up", "i'm useless
 at this"; "i can't do this" is excluded on purpose, per the code's own
 comment, because it also fits "i can't do this problem", a struggle
 statement for the Debugger) feeds a new `disengaged_intent` field on
 `TurnState` (`state.py`). `eligibility.py` gained a fifth turn reservation
 (after hint/verify/confusion, before the fallback): when `disengaged_intent`
 is true and there is no explicit hint/solve request and the Motivator is
 not dismissed, every agent's tags collapse to `{motivator: (True,
 ("disengaged", "hard"))}`, all others `(False, ())`. Confirmed this is the
 ONE case where morale outranks content, and confirmed it is expressed
 exactly like the existing hint/verify/confusion reservations (as "no
 content agent is a candidate"), so `arbitrate.py`'s content-beats-morale
 rule needed no change and has none. `context.py`'s Motivator builder
 gained one boolean context line ("the learner has just said they do NOT
 want to carry on...") appended only when `disengaged_intent` is set, with
 `"disengaged"` added to `context_keys`; confirmed the Motivator still never
 sees the learner's actual words, only the boolean, preserving the
 zero-code-tokens content-blindness the existing test pins.
 `_build_turn_state()` also clears `motivator_cooldown` when
 `disengaged_intent` is true, confirmed directly, with the reasoning in its
 own comment: the cooldown exists to stop INFERRED cheerleading repeating,
 and a learner saying it in their own words is not an inference. Tests
 confirmed: 5 new in `test_eligibility.py`
 (`test_withdrawal_reserves_the_turn_for_the_motivator`,
 `test_withdrawal_beats_a_failing_run`,
 `test_withdrawal_does_not_override_an_explicit_ask_for_help`,
 `test_withdrawal_beats_confusion_when_both_are_present`,
 `test_a_dismissed_motivator_is_not_resurrected_by_withdrawal`); 3 new in
 `test_group.py` under a "withdrawal in a group" section
 (`test_withdrawal_in_group_chat_raises_the_motivators_hand_not_the_planners`,
 the reported bug end to end; `test_an_ordinary_group_message_still_offers_the_planner`,
 pinning the phrase list's narrowness; `test_withdrawal_costs_no_llm_calls_until_the_offer_is_accepted`,
 confirming eligibility stays pure Python); 2 new in `test_context_curation.py`
 (`test_withdrawal_reaches_the_motivator_as_a_boolean_not_as_text`,
 `test_a_normal_turn_carries_no_withdrawal_line`).

 3. ONE HUMAN, ONE ROSTER ROW. Author report: he typed "Shivani" on the group
 creation form; she joined under the account "Shivani Ponturu"; the Plan tab
 listed both as separate people. Root cause, confirmed in
 `orchestration/project.py`: `ProjectState.ensure_participant` keyed the
 roster purely on the display name (`_key(name)`), and the display name is
 exactly the field that does not agree between a creator's guess and the
 account name. Fix, confirmed directly: `Participant` gained an `email`
 field (never shown in a prompt, per its docstring); a new
 `_find_participant(name, learner_id, email)` matches in strict order,
 `learner_id` first (unforgeable once signed in), then `email` (the address
 an invite was sent to), then the name key as the weakest fallback; a new
 `_rekey(participant, old_name)` re-files the roster dict under the new name
 AND rewrites any `SubGoal.owner`/`proposed_owner` or milestone `owner` that
 was recorded under the old name, so a rename cannot silently orphan a job
 someone already owns. Confirmed the safety rule directly in
 `ensure_participant`: only a call that carries a `learner_id` (a real join)
 may trigger a rename, so a stray model-generated name variant can never
 rewrite the roster. `email` is threaded through the whole stack, confirmed
 at each hop: `GroupSession.add_member(..., email=)`, `GroupManager.create(...,
 owner_email=)` and `.join(code, learner_id, name, email=)`, `_new_project`
 reading `email` off each `ParticipantBody` (which gained the field, with a
 docstring noting it is optional), and the `web/app.py` routes for group
 creation, `/api/group/join` and `/api/group/invite/accept`, all passing
 `getattr(user, "email", "")`. The ergonomic half: new `Db.search_users(db,
 q, *, limit=8, exclude_id=None)` in `web/db.py`, confirmed as PREFIX
 matching (`q + "%"` in an `ILIKE`, not substring), stripping `%`/`_` before
 a 2-character minimum is enforced (so a wildcard cannot sneak under the
 length gate), and a capped, clamped result count; new `GET
 /api/users/lookup` route, confirmed signed-in only with the same privacy
 caveat stated in its own docstring, reproduced below. New
 `attachUserLookup(input, onPick)` in `app.js`, confirmed wired to the
 creation form's per-row name field and to a new name field on the Users tab
 invite form; confirmed it debounces, is keyboard-navigable (arrows + Enter),
 and flips its dropdown upward when there is no room below (measured against
 `window.innerHeight` after paint, not assumed). Tests confirmed: 7 in new
 `tests/test_user_lookup.py` (`test_a_name_prefix_finds_the_account`,
 `test_an_email_prefix_works_too`, `test_matching_is_a_PREFIX_not_a_substring`,
 `test_a_one_character_query_returns_nothing`,
 `test_the_caller_can_exclude_themselves`,
 `test_a_wildcard_is_not_an_injection`, `test_the_result_cap_holds`); 5 new in
 `tests/test_project.py` under a "one human, one roster row" section
 (`test_joining_under_a_different_account_name_merges_the_roster_row`,
 `test_a_rename_carries_sub_goal_ownership_with_it`,
 `test_the_learner_id_is_the_strongest_key`,
 `test_two_different_people_still_get_two_rows`,
 `test_a_model_proposed_name_can_never_rename_a_member`). Privacy note,
 confirmed present in the route's own docstring and worth repeating here:
 `/api/users/lookup` exposes registered names and addresses to any signed-in
 learner, an acceptable trade for a closed study cohort inviting each other
 into projects, and the wrong one for a public deployment; if this ever runs
 publicly it should be restricted to addresses the caller has already shared
 a group with.

 4. UI. Both drawer panels (personal and group) renamed "Workspace",
 confirmed in `index.html`: the drawer head is now a column (`.drawer-head {
 flex-direction: column }`), a new `.drawer-title` row (`.drawer-name` plus
 the collapse button) sits above `.drawer-tabs`. Reason confirmed in the
 CSS's own comment: one of the drawer's tabs is itself called "Project", so
 "the project panel" was ambiguous between the whole panel and one fifth of
 it. The minimised rail and the `max-width: 1000px` responsive block were
 both confirmed updated to match (hide/show `.drawer-name` and re-centre
 `.drawer-title` at the appropriate breakpoints). `#g-new-people` ("How many
 people are working on this?") confirmed typed-only: a `no-spin` class hides
 the number input's spinner arrows in CSS
 (`-webkit-appearance:none`/`-moz-appearance:textfield`), and a new
 non-passive `wheel` listener (`{ passive: false }`) calls
 `e.preventDefault()`, confirmed with the code's own comment explaining why
 non-passive is required (`preventDefault` is the whole point). Root cause,
 confirmed: an unguarded number input changes its value on any wheel event
 that reaches it while focused, so scrolling the page with the cursor over
 the box silently rewrote the headcount and rebuilt the participant rows
 underneath the cursor.

 5. DOCS. `docs/RQ plan.txt` (a new document type for this project, the
 author's own terse dash-bullet working notes, distinct from the polished
 markdown docs) confirmed to have its empty "What has been changed?"
 placeholders filled under RQ1, RQ2 and RQ4, and a "What has changed since?"
 header added under RQ3 (which had none) in matching wording; confirmed his
 original typos ("comparision", "particiipation", "bit it can") are untouched
 and no line was rewritten, only placeholders filled, consistent with a new
 skill written this session at
 `C:\Users\dhara\.claude\skills\rq-notes\SKILL.md` (outside this repository)
 that codifies exactly this editing discipline (fill only the placeholder,
 never rewrite his prose, dash bullets not full sentences, `!!` is his
 emphasis marker). `docs/LearnLoop_RQ_Evidence_Plan.md` confirmed amended in
 place (not a new file) with the RQ3 two-strata table and reporting rule (see
 item 1). `docs/test_questions.md` confirmed to have gained a new section
 "The end-to-end run, before anything else" (a 12-step table, about twelve
 minutes, checking the instrument itself before any problem script; step 3
 covers the headcount wheel-guard, step 4 the type-ahead, step 7 explicitly
 calls out the one-human-one-row bug, step 8 the withdrawal reservation,
 step 12 the RQ3 per-role table); three new shared turns, J (roster/type-ahead),
 K (withdrawal), L (the Planner's grounded stratum), all tagged "(added
 2026-08-03)"; the heading "the six turns" renamed "the shared turns"
 throughout (now twelve: S, A, B, C, D, E, G, H, I, J, K, L); Turn F rewritten
 to document the RQ3 per-role table output. `CLAUDE.md` confirmed to have
 gained two new invariant bullets: one stating turn reservations live in
 `eligibility.py`, never `arbitrate.py`, naming all four lanes including the
 new withdrawal one; one stating grounding carries its source and the two
 sources (execution, web search) are not interchangeable.

- Files modified (confirmed by direct reading and, for the source tree, by
 file modification time falling inside this session's window, roughly 14:25
 to 14:59 today, after `STATE.md` was last saved at 13:38 for iteration 12):
 `src/learnloop/orchestration/orchestrator.py`,
 `src/learnloop/orchestration/eligibility.py`,
 `src/learnloop/orchestration/context.py`,
 `src/learnloop/orchestration/state.py`,
 `src/learnloop/orchestration/project.py`, `src/learnloop/analysis/metrics.py`,
 `src/learnloop/web/app.py`, `src/learnloop/web/group.py`,
 `src/learnloop/web/db.py`, `src/learnloop/web/static/app.js`,
 `src/learnloop/web/static/app.css`, `src/learnloop/web/static/index.html`,
 `scripts/export_metrics.py`, `CLAUDE.md`, `docs/RQ plan.txt`,
 `docs/LearnLoop_RQ_Evidence_Plan.md`, `docs/test_questions.md`,
 `tests/test_confidence.py`, `tests/test_analysis.py`,
 `tests/test_eligibility.py`, `tests/test_group.py`,
 `tests/test_context_curation.py`, `tests/test_project.py`; new
 `tests/test_user_lookup.py`; new (outside the repository)
 `C:\Users\dhara\.claude\skills\rq-notes\SKILL.md`. `src/learnloop/tools/websearch.py`
 was read but confirmed NOT modified this session (file modification time
 2026-08-02, i.e. iteration 11); it already had everything thread 1 needed.

- Bugs / issues discovered: three, all author-reported rather than found
 independently. The Motivator not answering withdrawal (thread 2). One human
 producing two roster rows (thread 3). The group-size number field changing
 value on an incidental page scroll over it (thread 4). Separately, not
 exactly a code bug but the same shape of problem: the RQ3 evidence plan's
 claim that the Planner is always ungrounded had silently gone stale when the
 web-search lane was added in iteration 11 without the analysis pipeline
 being updated alongside it (thread 1); nothing was wrong at runtime, the
 documentation and the metrics columns were simply behind the code.

- Fixes applied:
 - Motivator/withdrawal: root cause, the Motivator's trigger is behavioural
 and every behavioural counter is zero before any code has run, so it was
 never a bidding candidate; solution, a fifth eligibility reservation
 (`_DISENGAGED` keyword list -> `disengaged_intent` -> sole Motivator
 candidacy with tags `("disengaged", "hard")`), done at the eligibility
 layer so arbitration's content-beats-morale rule needed no change;
 verification, 10 new tests across `test_eligibility.py`, `test_group.py`
 and `test_context_curation.py` (listed above), all confirmed present and
 passing in this session's full-suite run (442 passed).
 - Roster duplication: root cause, the roster was keyed only on display name,
 the one field guaranteed to differ between a creator's guess and the real
 account; solution, an email/learner-id-first merge key
 (`_find_participant`) plus a rename-carrying step (`_rekey`) that keeps
 sub-goal and milestone ownership attached to the person rather than the
 old name string, restricted to real joins only; verification, 12 new
 tests across `test_project.py` and `test_user_lookup.py` (listed above),
 confirmed passing.
 - Number-input wheel bug: root cause, an unguarded focused `<input
 type=number>` accepts wheel events as increment/decrement; solution, CSS
 to hide the spinner (so the affordance itself is gone) plus a non-passive
 `wheel` listener calling `preventDefault()` (so the value cannot change by
 scroll); verification, read directly in `app.js`/`app.css`, and named
 explicitly in `docs/test_questions.md`'s new end-to-end run (step 3) as a
 check future testers should perform; not independently re-run in a live
 browser by either the original session (which reported the browser pane
 was unavailable) or this state-keeper pass (no browser available to it
 either).
 - RQ3 evidence-plan staleness: root cause, `role_strata()`/`grounding_source`
 did not exist, so nothing distinguished a Planner claim grounded in a run
 (impossible, still true) from one grounded in a retrieved page (possible
 since iteration 11); solution, the stamping and per-role breakdown
 described under Changes implemented; verification, 6 new/changed tests in
 `test_confidence.py`/`test_analysis.py` (listed above) plus a direct run of
 `scripts/export_metrics.py` against the real `data/traces` directory by
 this state-keeper pass (see Verification performed this session below),
 which produced exactly the "blind" warning the code promises for traces
 that predate `confidence_statement`.

- Refactoring: none of the five threads restructured existing logic beyond
 what is described above; `_find_participant`/`_rekey` are new methods
 alongside the existing `ensure_participant`, not a rewrite of it; the
 invite-sending extraction from iteration 12 (`_send_invite`) was read but
 not touched.

- Decisions made: the withdrawal reservation is deliberately the ONE case
 where morale outranks content, and it is implemented as an eligibility
 reservation (nobody else is a candidate) rather than as a change to
 `arbitrate.py`'s content-beats-morale rule, exactly mirroring how the
 pre-existing hint/verify/confusion reservations are built; rationale
 confirmed in the code's own comment, a learner who has announced they want
 to stop will not absorb a diagnosis, and answering them with one is how a
 studio loses somebody for the rest of a session. The `_DISENGAGED` phrase
 list deliberately excludes "i can't do this" because it also reads as "i
 can't do this problem", a struggle statement, not a withdrawal one; the
 list stays narrow on purpose rather than trying to catch every possible
 phrasing, matching this project's general preference for a smaller,
 auditable keyword set over a fuzzier one. The roster fix ranks `learner_id`
 above `email` above name, never the reverse, because a learner_id is
 unforgeable once someone has signed in while a name is the weakest possible
 key; and only a call carrying a `learner_id` (a real join) may rename a
 row, so a model-generated string can never rewrite a human's name on the
 roster. `/api/users/lookup` was built prefix-only and capped rather than a
 general search, and gated behind sign-in, an explicit, documented trade
 (fine for a closed study cohort, wrong for a public deployment) rather than
 an oversight. `docs/RQ plan.txt` was edited under a fill-only-the-placeholder
 discipline (never rewrite the author's prose or fix his typos), formalised
 into the new `rq-notes` skill so future sessions do not need to be told this
 again.

- Remaining known issues: everything carried in Known-unfixed below, plus:
 `LEARNLOOP_TAVILY_API_KEY` is still unset (confirmed absent from `.env`
 directly this session), which means every Planner `confidence_statement` in
 a real session will keep reading `grounding_source == "none"` and the
 `role_strata()` work this session built has nothing real to compute against
 yet, only the stubbed test; the withdrawal reply and the rewritten Planner
 persona (iteration 12) both remain unconfirmed against a real model
 response, checked only by reading code/prompts and by tests with a stub
 LLM; three small trace files in `data/traces` from this session's own
 manual verification (see Files modified note above and Pending tasks
 below) are administrative-only test residue, not real study data, and
 should be removed or clearly excluded before any bulk analysis runs.

- Pending tasks / next steps (ordered, reflected in Resume Here): (1) decide
 on `LEARNLOOP_TAVILY_API_KEY`, now sharper than when it was first raised;
 (2) once set, run one real web-search-grounded session and confirm the
 per-role table shows a non-zero Planner web-search count outside the test
 suite; (3) validate the two remaining proxy classifiers at kappa >= 0.7;
 (4) hand-code ICAP; (5) set `LEARNLOOP_RESEND_API_KEY`; (6) clear both
 kinds of leftover local test data (SQLite accounts and the three trace
 files); (7) run the ten scripted sessions against the live URL with a
 second real person, starting with the new end-to-end preflight; (8) the
 university-wifi reachability test; (9) the two AWS console steps; (10) the
 multi-user pilot, then Phase 7 through 9; (11) the documentation pass
 described in Resume Here item 11; (12) the long-standing carried items
 (ASTRA-benchmarking placement, the turn-8 reproduction, the `trust_signal`
 decision, telling testers about onboarding, confirming both this session's
 and iteration 12's prompt changes against a real model).

- Blockers: none for further development. Operationally:
 `LEARNLOOP_RESEND_API_KEY` and `LEARNLOOP_TAVILY_API_KEY` both still unset;
 the two AWS console steps still outstanding; university-wifi reachability
 still unconfirmed. Nothing from this session's own work is blocked; the
 blockers above all pre-date it.

- Verification performed this session: this state-keeper pass read directly,
 on disk, every piece of code described above: the `_grounding_source` dict,
 `_emit_confidence`, `_maybe_search` and the `_DISENGAGED` list and
 `disengaged_intent` wiring in `orchestrator.py`; the new fifth reservation
 in `eligibility.py`; the Motivator's new context line in `context.py`; the
 `disengaged_intent` field in `state.py`; `Participant.email`,
 `_find_participant` and `_rekey` in full in `project.py`; `grounding_source`,
 `CLAIM_ROLES` and `role_strata` in full in `analysis/metrics.py`;
 `_report_role_strata` in `scripts/export_metrics.py`; `Db.search_users` and
 the `/api/users/lookup` route; `attachUserLookup` in `app.js`; the
 `.drawer-title`/`.drawer-name`/`.no-spin` CSS and the non-passive `wheel`
 listener; every test named above, confirmed present by name via direct
 search rather than assumed from the session's own count. Beyond reading,
 two things were independently re-run rather than only reported: the full
 offline suite (`S:/Anaconda/envs/learnloop/python.exe -m pytest -q` -> 442
 passed in 28.45s, up from iteration 12's confirmed 414, and the +28
 reconciles exactly against the per-file counts above) and
 `scripts/export_metrics.py` with no arguments against the real
 `data/traces` directory (285 files), which produced the per-role table
 showing all four roles blind (0 grounded, 0 ungrounded, fully unlabelled)
 with exactly the warning the code promises for traces written before
 `confidence_statement` existed, confirming thread 1's "every existing trace
 reports as unlabelled" claim directly rather than accepting it. `.env` was
 read directly and confirmed to have no `LEARNLOOP_TAVILY_API_KEY` line. No
 discrepancy was found anywhere between the handoff and the code; nothing in
 this entry corrects the account this session was given. Not independently
 re-run: the reported in-browser geometry checks (type-ahead keyboard
 navigation, dropdown flip direction, `.person-row-head` column widths, the
 wheel guard, both drawers' "Workspace" rendering across breakpoints) and
 the reported offline end-to-end stub script proving the whole chain in one
 run; no artifact of that script survived for this pass to re-run, but every
 mechanism it is reported to have exercised is separately covered by a
 named, passing unit test confirmed above.

- Process notes: three small trace files dated today
 (`grp_20260803_110456.jsonl`, `grp_20260803_110509.jsonl`,
 `sess_20260803_110433.jsonl`) were found in `data/traces` during
 verification, containing only administrative events (`member_invited`,
 `task_loaded`, `sub_goal_proposed`, `member_joined`, `code_copied`, one
 `project_state_updated`) and no `bid`/`confidence_statement` events,
 consistent with a manual UI smoke test of group creation, invites, the
 roster and the Copy button rather than a full studio turn. Carried into
 Resume Here item 6 as local-dev residue to clear, alongside the SQLite test
 accounts already carried since iteration 11.

### Iteration 14 - 2026-08-03, third session (this machine)

- Objectives: four items the author gave as task chips/asks, plus a fifth
 found and reported separately, ending with "re-deploy and update the
 state", all independently verified against the code and the live
 deployment by this state-keeper pass rather than taken on the handoff's
 word. (1) A carried task chip from a prior audit: an interactive-run
 verdict bug where a generated-test-case run could announce itself as
 failed in the room even when every case passed. (2) The other carried
 task chip: `/api/career` losing a returning learner's group history after
 a server restart. (3) An author ask: move Details and Sub-goals off the
 one-shot group creation form into the workspace Plan panel, editable
 after creation. (4) An author ask: make the Planner ask a cold roster
 about their skills and justify every work allocation with named evidence.
 (5) An author report, separate from the four: the login page hiding its
 only explanatory copy on an ordinary small laptop. Then redeploy.

- Changes implemented:

 1. INTERACTIVE-RUN VERDICT BUG. Root cause, confirmed directly in
 `execution/harness.py`: code that calls `input()` does not run as a single
 execution, it goes through the agentic test harness, and
 `TestReport.to_payload()` (line 202) writes a SUITE payload
 (`{tool: "agentic_tests", passed, failed, inconclusive, cases: [...]}`)
 with NO top-level `returncode` field, confirmed directly (the dict literal
 has no such key). `web/static/app.js` had four separate, hand-rolled
 `payload.returncode === 0` checks (the personal run card, the group
 transcript divider, the group history replay, and the orchestrator
 inspector's one-line summary), and `undefined === 0` is `false`, so every
 interactive run rendered as FAILED in all four places even when every
 generated case passed; confirmed in the fix's own comment this is exactly
 the kind of drift the codebase warns about elsewhere, one fact copied four
 times rather than read from one place. Fix, confirmed directly: one
 shared `runVerdict(p)` (line 827) that branches on
 `p.tool === "agentic_tests"` or `Array.isArray(p.cases)`, and for a suite
 computes `passed`/`failed`/`skipped` from the payload's own counts
 (falling back to recomputing them from `cases` if absent), with
 `ok = failed === 0 && passed > 0`; this mirrors `TestReport.all_passed`
 (a suite passes only if something passed and nothing failed) and
 `_result_from_payload()` in `web/rehydrate.py` (already correct
 server-side: a case whose fixture ran out of input is `exhausted_input`,
 counted as neither a pass nor a failure). Confirmed all four call sites
 now read through it: `appendRunCard` (around line 854), the group
 divider inside `renderGroupEvent`'s `case "tool_result"` (around line
 2569), `renderHistoryEvent`'s `case "tool_result"` (around line 2977),
 and the orchestrator inspector's one-liner in its own `case "tool_result"`
 (returns "run: " plus `runVerdict(p).head`, line 3649); confirmed no
 `payload.returncode === 0` comparison remains anywhere in
 `app.js` except inside `runVerdict` itself, for the plain single-run
 (non-suite) branch, where it is correct. Also confirmed added:
 `consoleVerdict(lr, report)` (line 3144) and a widened
 `updateConsole(lr, report)` (line 3153) so both the personal and group
 console status lines read e.g. "passed, 3/4 cases passed" rather than a
 bare verdict; `report` comes from a `test_report` field already being
 written onto every snapshot by `web/live.py` (line 55,
 `report.to_payload() if report is not None else None`), confirmed this
 field itself was NOT new, only its consumption in `app.js` was wrong;
 `applyState` (personal, line 3128) and `applyGroupState` (group, line
 2397) both confirmed passing `s.test_report` through. Confirmed
 `execution/harness.py`, `web/rehydrate.py` and `web/live.py` were NOT
 modified this session (file modification times 2026-07-26, 2026-08-02
 and 2026-07-26 respectively, all before this session's window): the bug
 and its fix are entirely a front-end reading of an already-correct
 payload, plus new tests pinning that payload's contract so it cannot
 drift again unnoticed. Tests confirmed: 2 new in `tests/test_harness.py`,
 `test_the_suite_payload_is_a_SUITE_not_a_single_run` (asserts
 `"returncode" not in p`, and that a per-case `returncode` is still
 present where it means something) and
 `test_the_counts_a_renderer_shows_match_the_report` (a 4-case suite with
 2 passed/1 failed/1 inconclusive, asserting the verdict is FAILED because
 a real case failed, and would pass if only the failing case were removed
 despite the inconclusive one still being there).

 2. `/API/CAREER` MISSING GROUP HISTORY AFTER A RESTART. Root cause,
 confirmed directly in the pre-existing route: it enumerated
 `GroupManager.groups_for(lid)` and `SessionManager._sessions`, both
 in-memory registries, so a group or session untouched since the last
 server restart was invisible to it, and a returning learner with real
 group history was analysed as though they had none (silently falling
 back to personal chat, or reporting "no chat history yet", while the
 mentor still gave confident advice off the wrong evidence); confirmed
 this is the same class of bug `/api/group/mine` was fixed for on
 2026-07-30 (iteration 7). Fix, confirmed directly: new
 `history_from_traces(store, learner_id)` in `web/careers.py` (line 170,
 NOT in `app.py`, per its own docstring, because it is the mentor's
 evidence rule rather than HTTP glue, and because a module-level
 `_settings` in `app.py` is not something a unit test can point at a
 `tmp_path`). Confirmed its logic: sweeps every session in
 `store.list_sessions()`, keeps only ones the learner actually
 `participated()` in, buckets by group vs personal
 (`events[0].payload.get("mode") == "group" or sid.startswith("grp_")`),
 prefers a non-empty group bucket over personal, and walks EACH bucket
 oldest-first before concatenating, because `build_career_prompt` keeps
 only the LAST `_MAX_HISTORY_LINES` lines and the tail must genuinely be
 the most recent activity. Confirmed the route (`app.py` line 1641-1642,
 `/api/career`) is now one line for this concern:
 `lines, source = history_from_traces(JsonlTraceStore(_settings.traces_dir), lid)`.
 Confirmed `chat_lines_from_events` (the per-session line extractor, line
 219) still exists in `careers.py` as a helper `history_from_traces` calls
 internally, but confirmed `app.py`'s own import line (line 38,
 `from .careers import CareerStore, career_advice, fit_scores,
 history_from_traces`) no longer names it, i.e. it is no longer imported
 directly into `app.py`. Tests confirmed: 6 new in `tests/test_careers.py`
 (`test_history_is_read_from_the_traces_not_from_live_sessions`,
 `test_group_history_still_wins_over_personal`,
 `test_personal_chat_is_the_fallback_when_there_are_no_groups`,
 `test_somebody_elses_sessions_are_not_read`,
 `test_sessions_are_ordered_oldest_first_so_the_cap_keeps_the_recent_ones`,
 `test_one_corrupt_trace_does_not_hide_the_rest`), all using a `tmp_path`
 trace store rather than the live in-memory registries, confirming the
 fix is genuinely restart-proof and not merely re-testing the old path.

 3. SUB-GOALS AND DETAILS MOVE INTO THE WORKSPACE PLAN PANEL. Confirmed
 directly in `orchestration/project.py`: `Participant` gained
 `stated_skills: str = ""` (line 140); `ProjectState` gained
 `sub_goal_seq: int = 0` (line 243, persisted, and restored on load as
 `max(stored value, _highest_id(sub_goals))` so an older document with no
 seq at all still starts from its own highest existing id rather than 0);
 module-level `_highest_id(goals)` (line 217) scans existing ids for this
 purpose. New `set_brief(details)` (line 446) rewrites `ProjectState.brief`
 with a change record. New `update_sub_goals(titles)` (line 465), confirmed
 distinct from the pre-existing `set_sub_goals` (line 420, confirmed
 unchanged, still the creation-only replace-and-drop-owners path): it
 matches incoming titles against existing sub-goals case/space-
 insensitively, KEEPS the id/owner/status/planner-suggestion of anything
 that still matches, allocates new ids from the monotonic `sub_goal_seq`
 counter for anything new, and never reuses an id once a sub-goal is
 dropped, confirmed directly (the counter only increments, it is never
 decremented or reset on removal), because the id is described in the
 code's own comment as the join key into the study protocol's table and
 into an append-only `sub_goal_assigned` event's `refs`. Confirmed in
 `orchestrator.py`: new `update_task_brief(statement, *, title=None,
 learner=None)` (line 231), which does NOT reset `code`/`history`/
 `turn_index`/`hint_level`/`speak_counts`/`last_motivator_turn` the way
 the pre-existing `set_task` (line 216) does, confirmed by direct
 comparison of the two methods; it is a no-op if nothing actually changed,
 and otherwise replaces `self.task` and emits a fresh `TASK_LOADED` event
 carrying `revised: True` (plus `learner` when a human made the edit),
 rather than editing the previous `task_loaded` event, confirmed
 consistent with the append-only trace rule and with what `rehydrate.py`
 reads to rebuild a group after a restart. Confirmed in `web/group.py`:
 new `GroupSession.edit_project(learner_id, name, *, details=None,
 sub_goals=None)` (line 388), which under `self.lock` moves the brief's
 three copies in one save when `details` is given: `ProjectState.set_brief`,
 `GroupSession.details` (what the snapshot shows the browser), and
 `Orchestrator.update_task_brief`, called with
 `_brief_with_deadline(text, self.deadline)` so the deadline line is
 RE-DERIVED rather than carried over from the submitted text, confirmed
 deliberate so the deadline (code-owned) cannot be edited around via the
 details box; when `sub_goals` is given it calls
 `ProjectState.update_sub_goals` and emits a `SUB_GOAL_PROPOSED` event
 attributed to the editing learner. Confirmed this method costs zero LLM
 calls (no `llm.complete` or bid call anywhere in it) and that ANY member
 may call it (no owner-only check), matching the author's stated
 decisions. Confirmed in `web/app.py`: new `ProjectEditBody` (line 277,
 `details: str | None`, `sub_goals: list[str] | None`, both tri-state,
 absent means leave alone) and new route `POST /api/group/{gid}/project`
 (line 1583, `group_project_edit`), confirmed deliberately NOT routed
 through `_group_turn` (the same pattern as the pre-existing `/subgoal`
 route) so it is never rationed by the LLM-call budget. Confirmed
 `project_public()` (`group.py` line 533) now returns `brief` (sourced
 from `ProjectState`, not from `GroupSession.details`, so the panel edits
 the document the Planner actually plans from) and, per participant,
 `stated_skills`. Front end confirmed in `index.html`: the sub-goals field
 removed from the creation form (with an in-place comment, lines 769-781,
 recording that a study facilitator now types the protocol's three
 sub-goals into the Plan panel immediately after creating the project,
 same three, same order, same ids, one step later); new `#g-plan-edit`
 block (line 912, `hidden` by default) containing `#g-details-edit` and
 `#g-subgoals-edit` textareas. Confirmed in `app.js`: `PLAN_SECTIONS`
 (line 1571) plus `planSectionChrome`/`syncPlanEditor`/`savePlanSection`/
 `resetPlanSection` (lines 1592-1648), confirmed `syncPlanEditor` is
 dirty-guarded (does not clobber an in-progress edit on the 2.5s poll) and
 surfaces an explicit "a teammate changed this, discard to see theirs"
 state for a concurrent save. New CSS `.plan-edit*` rules confirmed in
 `app.css` (lines 1401-1421). New transcript wording confirmed in
 `renderGroupEvent`'s `case "task_loaded"` (reads `p.revised` to show
 "updated the project details" instead of the original project-pin
 message). Tests confirmed: new file `tests/test_plan_editing.py`, 17
 tests, covering id stability across an edit, ownership surviving a
 title-preserving edit, the id-reuse gap after a deletion, reordering,
 `sub_goal_seq` surviving a save/load round trip, an old document with no
 seq at all, all three brief copies moving together, the orchestrator
 session NOT restarting (code/history/hint level untouched), the deadline
 staying code-owned even when the details text tries to include one, the
 appended `revised` `task_loaded`, attribution landing in the trace, a
 no-op save writing nothing, zero LLM calls, saving one section without
 touching the other, and the edited brief surviving a restart through
 `group_from_trace`.

 4. THE PLANNER ASKS ABOUT SKILLS AND JUSTIFIES ALLOCATIONS. Confirmed
 directly in `project.py`: `Participant.is_unknown()` (line 158) is true
 only when NONE of `stated_skills`/`stated_focus`/`inferred_focus` are
 set, i.e. the cold-start test for the skills question; `ProjectState.
 unknown_people()` (line 412) lists such names. `context_block()` (line
 743) confirmed to render, per participant, "can do: <skills>" when
 known, else literally "SKILLS UNKNOWN, they have not told you what they
 can do" (line 762), i.e. the roster states the gap out loud rather than
 leaving a blank the model could gloss over. Confirmed a new class-level
 `ProjectState._EVIDENCE_RULE` (line 839): every allocation must read
 "<Name>, I am thinking of giving you <task>, because <what they told you>
 and <what this part needs>", cite REAL evidence, and admit plainly when
 there is none rather than manufacture it; confirmed this constant is
 injected into both the `agreed`-phase instruction (line 919) and the
 sub-goal-suggestion path (a suggestion is itself an allocation to
 whoever reads it, and the more common path in practice), and confirmed
 the eliciting/converging phase instruction puts a skills question FIRST,
 above the Planner's other two standard questions, while any roster
 member is still cold, naming them by name (`no_skills` list, line 862,
 `unknown` list, line 861). Confirmed `UPDATE_INSTRUCTION` (line 936)
 gained `"skills"` as a participant field the model can report plus an
 evidence-naming `"why"`, and confirmed `apply()` (around line 619)
 records an answered skills question into `stated_skills`, kept as its
 own field rather than folded into `stated_focus`/`inferred_focus`, so a
 claim citing it is independently checkable against what the person
 actually said. Confirmed `agents/personas.py`'s `ROLE["planner"]`
 (lines 78, 81) carries the same two rules verbatim (never hand someone a
 task without saying why; if you have no evidence, say that plainly), so
 they hold even for a group with no project document yet. NEW mechanism
 confirmed: `GroupSession.team_context_block()` (`group.py` line 193)
 builds one line per member from that member's OWN `shared_coevolution`
 model (topics they look comfortable or shaky on, in words, never
 numbers; a member with nothing observed is reported explicitly as
 "NOTHING OBSERVED YET... Ask, do not assume", never silently omitted;
 empty outright when `mutual_modelling` is off, keeping the pre-registered
 ablation clean); confirmed the reason this did not exist before, per the
 method's own docstring and confirmed by reading `_act_as` (`group.py`
 line 182): the engine repoints `self.orch.coevo` to whichever learner is
 acting for the current turn, so before this the Planner could only ever
 see ONE member's model (whoever sent the current message) and had no
 observed evidence to cite for anyone else, only their self-report.
 Plumbed through confirmed end to end: `Orchestrator.team_block` (a plain
 string attribute, initialised empty at line 164) is passed into the
 `curate()` call at `orchestrator.py` line 601 only when `a == "planner"`;
 `curate()` receives it as `team_block: str = ""` (`context.py` line
 105) and injects it into the context text only when non-empty
 (`context.py` lines 201-202); confirmed no other agent receives it.
 Tests confirmed: new file `tests/test_planner_evidence.py`, 19 tests.

 5. LOGIN PAGE ON SMALL LAPTOPS. Root cause, confirmed directly in
 `redesign.css`'s own updated comment: a `@media (max-height: 620px)` rule
 used to `display: none` the login page's explanatory copy ("Meet Loopy.
 Six tutors on standby, they ask before they speak.") while leaving the
 Loopy illustration at full size, backwards, since the illustration is
 decoration and the copy is the only thing on that half of the page
 saying what LearnLoop actually is; a 1366x768 laptop has roughly 600px
 of viewport once browser chrome is removed, so this fired on an ordinary
 machine, not an edge case. Fix, confirmed directly: the breakpoint is
 now `@media (max-height: 760px)` (line 638) and shrinks Loopy instead
 (`width: clamp(120px, min(24vw, 32vh), 300px)`) while KEEPING the copy
 (only its own font sizes and margins tighten); a new, lower
 `@media (max-height: 430px)` (line 648) hides the copy only when the two
 genuinely cannot both fit. Confirmed live: this pass downloaded
 `redesign.css` from the deployed site and it is byte-identical to the
 file on disk (see Verification performed this session). The reported
 in-browser geometry measurements (1366x610: copy visible, Loopy 195px;
 1366x420: copy hidden, Loopy 143px) are taken from the session's own
 account and were NOT independently reproduced by this pass; no browser
 was available to it either, the same limitation every prior pass has
 recorded.

 6. `CLAUDE.md`. Confirmed two new invariant bullets, verbatim, in the
 "Conventions when extending" section (lines 78-79): sub-goal ids are
 stable and never reused (naming `project.update_sub_goals`, the
 join-key rationale, and that `set_sub_goals` stays creation-only); the
 brief is human-write/model-read like the deadline (naming
 `GroupSession.edit_project`, `_brief_with_deadline`, and that editing
 appends a fresh `task_loaded` with `revised: True` rather than rewriting
 the old one).

 7. REDEPLOY. `deploy/deploy.sh` (SSH-based) failed with an SSH timeout.
 This state-keeper pass independently queried AWS directly rather than
 accepting the stated cause: `aws ec2 describe-security-groups` on
 `sg-06ca09e0ab05c3814` confirms its only port-22 ingress rule is
 `92.238.88.251/32`, described in the rule itself as "SSH from the author
 only"; this machine's public IP, queried directly this pass
 (`checkip.amazonaws.com` and `api.ipify.org`, agreeing), is
 `144.173.255.179`, a University of Exeter address, which does not match.
 The EC2 instance (`i-0771a251f39be25a5`) was confirmed `running`.
 `deploy/ssm-deploy.sh` was used instead (AWS Systems Manager Run Command
 over port 443, which the security group does not gate); `aws ssm
 list-commands` against the instance shows `AWS-RunShellScript` commands
 succeeding at 19:51-19:52 today, immediately after this session's own
 code changes (last local file edit 19:47) and immediately before this
 state-keeper pass began, corroborating the reported deploy independently
 of the session's own account of it. The specific byte/chunk counts
 reported for the upload (417474 bytes, 13 chunks) were not independently
 re-derived, there being no artifact left to recompute them from.

- Files modified (confirmed by direct reading and, for the source tree, by
 file modification time falling inside this session's window, 19:30 to
 19:47 today, after `STATE.md` was last saved at 15:20 for iteration 13):
 `src/learnloop/orchestration/project.py` (19:30),
 `src/learnloop/agents/personas.py` (19:31),
 `src/learnloop/orchestration/context.py` (19:32),
 `src/learnloop/orchestration/orchestrator.py` (19:32),
 `src/learnloop/web/group.py` (19:33),
 `src/learnloop/web/static/index.html` (19:33),
 `src/learnloop/web/static/app.css` (19:36),
 `src/learnloop/web/static/redesign.css` (19:36),
 `src/learnloop/web/careers.py` (19:38), `src/learnloop/web/app.py`
 (19:38), new `tests/test_plan_editing.py` (19:40), new
 `tests/test_planner_evidence.py` (19:42), `tests/test_careers.py`
 (19:42), `tests/test_harness.py` (19:43),
 `src/learnloop/web/static/app.js` (19:46), `CLAUDE.md` (19:47). Confirmed
 NOT modified this session, despite being central to thread 1:
 `src/learnloop/execution/harness.py` (last modified 2026-07-26),
 `src/learnloop/web/rehydrate.py` (2026-08-02),
 `src/learnloop/web/live.py` (2026-07-26); all three already had the
 correct behaviour, only `app.js`'s reading of it was wrong.

- Bugs / issues discovered: two real author-reported bugs carried in as
 task chips (interactive runs misreported as failed; group history
 disappearing after a restart), one report found and fixed separately
 (the login page hiding its copy on a small laptop), and one
 infrastructure failure (an SSH timeout deploying from this network). No
 NEW code bug was found independently by this state-keeper pass; this
 pass's own contribution was catching that `LEARNLOOP_TAVILY_API_KEY` is
 now set (see Decisions made and Remaining known issues) and that
 `CLAUDE.md`'s doc-location paragraph is stale following a same-day repo
 reorganisation that predates this session (see Process notes), neither
 of which is a code bug.

- Fixes applied:
 - Interactive-run verdict: root cause and solution as described in
 Changes implemented item 1; verification, 2 new tests in
 `test_harness.py` pinning the payload contract, plus this pass
 independently downloading the deployed `app.js` and confirming
 byte-for-byte identity with the local file (so the fix, not just the
 test, is live), and reading `runVerdict`, `consoleVerdict` and
 `updateConsole` in full.
 - Career history after a restart: root cause and solution as described
 in item 2; verification, 6 new tests in `test_careers.py`, all using a
 `tmp_path` trace store rather than live registries, confirmed passing
 in this pass's own full-suite run.
 - Login page on small laptops: root cause and solution as described in
 item 5; verification, this pass downloaded the deployed `redesign.css`
 and confirmed byte-for-byte identity with the local file; the specific
 pixel measurements reported (copy visible/hidden, Loopy's width at two
 heights) were read, not independently reproduced, no browser being
 available to this pass either.
 - Deploy SSH timeout: root cause and solution as described in item 7;
 verification, this pass independently queried the security group and
 this machine's own public IP via AWS CLI and two independent
 IP-echo services rather than accepting the stated cause, and confirmed
 successful SSM commands against the instance at the time the redeploy
 is reported to have happened.

- Refactoring: none of the five threads restructured pre-existing logic
 beyond what is described above; `update_task_brief` and `edit_project` are
 new methods alongside the pre-existing `set_task` and the pre-existing
 sub-goal-assignment path, not rewrites of them; `set_sub_goals` (creation)
 is explicitly untouched and kept apart from `update_sub_goals` (editing).

- Decisions made: none newly made by this session's own work beyond what
 the author had already decided going in (sub-goal ids stable and never
 reused; any member may edit the Plan panel; state updates cost no LLM
 call), all implemented as described above and all the author's calls
 before implementation, per the handoff. This state-keeper pass made one
 finding that revises a standing item rather than a new decision: `.env`
 and `deploy/server.env` both now carry a real-looking
 `LEARNLOOP_TAVILY_API_KEY` (a `tvly-dev-...` prefix, consistent with a
 genuine Tavily key, not a placeholder), which was absent as recently as
 iteration 13's own direct check of `.env`. Nothing in this session's five
 threads or in the handoff mentions setting it, so either the author set
 it separately or it was set in an untracked moment between iteration 13
 and this session; either way it is a fact about the current state, not a
 decision this pass is making, and it changes the shape of the top carried
 task from "decide whether to set a key" to "run a session that uses the
 key already set" (see Pending tasks).

- Remaining known issues: everything carried in Known-unfixed below, plus:
 the `POST /api/group/{gid}/project` route (thread 3) has never been
 called over real HTTP by a signed-in browser, only through its 17 unit
 tests (including a `group_from_trace` rehydrate round trip); the
 rewritten Planner persona (thread 4: the skills question, the evidence
 rule, the team block) remains unconfirmed against a real model response,
 checked only by reading and by tests with a stub LLM, the same status
 iterations 12 and 13's prompt changes are still carried under; the
 login-page fix (thread 5) is confirmed live by asset comparison but not
 by an actual screenshot; `LEARNLOOP_TAVILY_API_KEY` is set but
 unexercised, so `role_strata()`'s web-search column still has nothing
 real to compute against (confirmed directly by this pass, see
 Verification performed); the three small residual trace files and the
 SQLite e2e test accounts flagged in iteration 13 are still present,
 confirmed directly this pass, neither cleaned up nor added to by this
 session.

- Pending tasks / next steps (ordered, reflected in Resume Here): (1) run a
 real Tavily-backed session and confirm a non-zero
 `claims_planner_grounded_web_search` outside the test suite; (2) in that
 same session, exercise the Plan-panel editor and the Planner's
 skills/evidence behaviour end to end for the first time; (3) screenshot
 the login page at two small heights to confirm thread 5 visually; (4)
 set `LEARNLOOP_RESEND_API_KEY`; (5) validate the two remaining proxy
 classifiers at kappa >= 0.7; (6) hand-code ICAP; (7) clear both kinds of
 leftover local test data; (8) run the ten scripted sessions against the
 live URL with a second real person; (9) the university-wifi browser-
 reachability test for an end user (distinct from deploying, which this
 session resolved, item 10); (10) remember to use `ssm-deploy.sh` rather
 than `deploy.sh` from any network but the author's home one; (11) the
 two AWS console steps; (12) the multi-user pilot, then Phase 7 through
 9; (13) the documentation pass, now including the freshly-found
 `CLAUDE.md` doc-location staleness; (14) the long-standing carried items
 (ASTRA-benchmarking placement, the turn-8 reproduction, the
 `trust_signal` decision, telling testers about onboarding, confirming
 iterations 12 through 14's prompt changes against a real model).

- Blockers: none for further development. Operationally:
 `LEARNLOOP_RESEND_API_KEY` still unset; the two AWS console steps still
 outstanding; university-wifi browser reachability for an end learner
 still unconfirmed. `LEARNLOOP_TAVILY_API_KEY` is no longer a blocker (see
 Decisions made); deploying from university/campus wifi is no longer a
 blocker either, now that its root cause is confirmed and `ssm-deploy.sh`
 is confirmed to work around it. Nothing from this session's own work is
 blocked; the blockers above all pre-date it.

- Verification performed this session: this state-keeper pass read
 directly, on disk, every piece of code described above, including exact
 line numbers where quoted: `TestReport.to_payload`/`all_passed` in
 `harness.py`; `runVerdict`/`consoleVerdict`/`updateConsole` and all four
 `tool_result` render sites in `app.js`; `history_from_traces` and the
 now-one-line `/api/career` route; `Participant.stated_skills`/
 `is_unknown`, `ProjectState.sub_goal_seq`/`_highest_id`/`set_brief`/
 `update_sub_goals`/`unknown_people`/`_EVIDENCE_RULE`/`UPDATE_INSTRUCTION`/
 `context_block` in `project.py`; `update_task_brief` against `set_task`
 in `orchestrator.py`; `edit_project`/`team_context_block`/`_act_as`/
 `project_public` in `group.py`; `ProjectEditBody` and the new route in
 `app.py`; `team_block` threaded from `orchestrator.py` through
 `curate()` in `context.py`; `ROLE["planner"]`'s evidence lines in
 `personas.py`; the `#g-plan-edit` block and the removed sub-goals field
 in `index.html`; `PLAN_SECTIONS` and friends plus the `.plan-edit*`
 rules in `app.js`/`app.css`; the `max-height` breakpoints in
 `redesign.css`; both new `CLAUDE.md` bullets; every new/changed test
 file and, for the four touched/new ones, every individual test name
 (2, 6, 17, 19, all confirmed present by name via direct search rather
 than assumed from the session's own count). Independently re-run rather
 than only read: the full offline suite
 (`S:/Anaconda/envs/learnloop/python.exe -m pytest -q` -> 486 passed in
 29.90s, up from iteration 13's confirmed 442, +44 reconciling exactly
 against 2+6+17+19); `scripts/export_metrics.py` against the real
 `data/traces` directory (still 285 files, unchanged from iteration 13),
 which still reports all four roles blind, confirming no real session has
 exercised the newly-set Tavily key yet. Independently checked against
 the live deployment rather than accepting the handoff's account of it:
 `curl https://learnloopstudio.com/health` returns
 `{"ok":true,"version":"0.4","env":"ec2","engine":"studio"}`; the
 deployed `app.js`, `app.css`, `redesign.css` and `index.html` were
 downloaded and diffed against the working tree, all four byte-identical
 (0 lines of diff); `aws ec2 describe-security-groups` on
 `sg-06ca09e0ab05c3814` confirms the port-22 restriction to
 `92.238.88.251/32`; this machine's own public IP was queried directly
 (`144.173.255.179`, via two independent services); the EC2 instance was
 confirmed `running`; `aws ssm list-commands` shows the redeploy's SSM
 commands succeeding at 19:51-19:52 today. `.env` and `deploy/server.env`
 were both read directly and both confirmed to carry a real-looking
 `LEARNLOOP_TAVILY_API_KEY`, and both confirmed to still have
 `LEARNLOOP_RESEND_API_KEY` absent or commented out. No discrepancy was
 found between the handoff and either the code or the live deployment;
 the one addition this pass makes to the account it was given is the
 now-set Tavily key, which the handoff did not mention.

- Process notes: between iteration 13 (last saved 15:20 today) and this
 session's own coding window (19:30-19:47 today), the root-level
 `Phase-0.md` through `Phase-4.md`, `Phase-UI.md`, `SCOPE.md` and
 `Sample-Questions.md` were relocated into `docs/` and `docs/phases/`
 (confirmed: `git status` shows all of them as deleted at the root,
 `docs/` and `docs/phases/` hold matching untracked files with a creation
 time of 17:28-17:41 today, before this session's own window, and this
 relocation is not mentioned anywhere in the material this pass was
 given). This is not this session's work and is not attributed to it
 above; it is recorded here because it leaves `CLAUDE.md`'s own opening
 paragraph pointing at bare filenames for docs that no longer live at the
 repository root (see Resume Here item 13), and because a future session
 finding root-level Phase docs "missing" should know where they went
 rather than treat it as data loss.

### Iteration 15 - 2026-08-04 (this machine)

- Objectives: five issues the author reported in one message, then "run 1
 easy, 1 medium, 1 hard end to end for two groups (so total 6 questions)"
 and answer RQ1 to RQ4 from the result, then a follow-up ask to document the
 test method in `docs/cloud-workflow.md`, then deploy and update the state.
 Two of the five were design forks and were put to the author before any
 code was written (see Decisions made).

- Changes implemented:

 1. CLOUDWATCH DASHBOARD, EVERY STUDIO PANEL EMPTY. Diagnosed by querying
 CloudWatch directly rather than by reading code, which mattered, because
 the code was right. `aws cloudwatch list-metrics --namespace LearnLoop`
 returned all 14 metrics with the expected `Env=ec2, Engine=studio`
 dimensions, and `get-metric-statistics` for `LLMCalls` at 60s resolution
 returned datapoints at 08:09, 08:14, 08:16, 08:17, 08:20, 08:23, 08:24 and
 08:25 BST on a dashboard the author screenshotted at 08:26. So the data
 existed and the panel said there was none. Root cause: `deploy/monitoring.sh`
 set `period: 3600` on every studio widget; CloudWatch aligns a 3600s period
 to the wall-clock hour and plots only buckets falling entirely inside the
 selected range, so a 1h view ending 07:26 UTC had 06:00-07:00 (starts too
 early) and 07:00-08:00 (ends too late) and therefore nothing to draw. "Turn
 latency" was the single studio panel that worked, and it was already on
 `period: 300`, which is what pointed at the answer. Fix: every studio widget
 to `period: 300` (12 buckets in a 1h view, 36 in 3h, CloudWatch still rolls
 up at 1d/1w), counters to `"view": "bar"` because a line chart cannot draw a
 single isolated datapoint, an explicit `"periodOverride": "auto"` at
 dashboard level, the Bedrock-spend annotation rescaled from $2/hour to
 $0.1667 per 5 minutes so it still marks the alarm threshold, the `LLMCalls`
 label corrected from "bid calls" (it counts every purpose, not only bids),
 and two NEW Logs Insights widgets, "LLM calls by purpose (which call spent
 the money)" and "Who won each turn (and why)". Those two are log queries and
 not metric graphs on purpose: `purpose`, `model`, `winner` and `reason` are
 EMF context fields, and promoting them to metric dimensions would multiply
 the custom-metric count and the bill, which is the reason `monitoring.py`
 keeps the dimension set small in the first place. VERIFIED by
 `cloudwatch get-metric-widget-image`, which has CloudWatch render the widget
 server-side and return a PNG: three panels that had shown "No data
 available" now draw bars. That is a stronger check than pushing the
 dashboard and reloading a console tab, and it works on a widget definition
 that has not been deployed yet.

 2. THE MOTIVATOR ANSWERED A HINT REQUEST. The one engine fix of the session.
 Found by reading a real deployed trace off the instance over SSM rather than
 by reasoning about the code, which is how the actual mechanism turned up:
 `grp_20260804_070348`, `evt_0197`, reading `winner=motivator
 reason=silence_rescue eligible=['solver','motivator']` with
 `solver 0.0 abstained dropped` and `motivator 0.48 silence_rescue`. The hint
 lane in `eligibility.py` had done its job (the turn was reserved, the Solver
 was the sole candidate); the Solver abstained; `Orchestrator._rescue_silence`
 then invoked the Motivator to avoid a silent turn. The Motivator's own
 eligibility gate (`mot = ... and not state.explicit_request`) exists
 specifically to stop a hint request being answered with encouragement, and
 the rescue reintroduced exactly that one stage later. It also broke
 content-beats-morale where the invariant is least defensible, since the
 learner had said out loud which kind of content they wanted. Fix: new
 module-level `RESERVATION_TAGS` frozenset (`hint_request`, `verify`,
 `confusion`, `disengaged`, `summoned`) and a `reservation(elig)` helper in
 `orchestration/eligibility.py`, plus a guard at the top of `_rescue_silence`
 that returns before any LLM call when the turn was reserved for anyone other
 than the Motivator. The constant lives in `eligibility.py`, not in the
 orchestrator, for the same reason the reservations themselves do (who may
 speak on a reserved turn is an eligibility question) and because a second
 copy would drift the moment a sixth lane is added; `reservation()` reads the
 tags `eligibility()` already stamped rather than recomputing the lanes, so
 the two cannot disagree. Covers both engines, since
 `orchestration/graph.py` reuses `orch._node_arbitrate` rather than
 reimplementing it.

 3. `hint_escalated` NOT VISIBLE IN THE ORCHESTRATOR TAB. Two independent
 gaps in `web/static/app.js`. First, `renderGroupEvent`'s switch had no
 `hint_escalated` case at all and fell through to `default: break`, so in a
 GROUP the escalation was invisible even in the transcript; the personal chat
 had drawn a divider for it since Phase 1, and the study runs in groups, so
 the case that mattered was the missing one. Second, the inspector is
 turn-scoped and had no notion of the event, which is the actual ask: a hint
 escalation is a fact ABOUT the turn that follows it, because it is why
 eligibility reserved that turn and why the Solver's context was capped at
 that rung. Fixed by holding the payload (`pendingHint` in `renderEvents`,
 `Group.pendingHint` in `renderGroupEvent`) and attaching it to the next
 `arbitration_decision`'s turn object, exactly the pattern bids and cost
 already use, then rendering it through a new `hintLine()` placed above the
 eligibility row so the panel reads in causal order. New `.hint-line` CSS in
 `app.css`; `groupResetTurns()` also clears `pendingHint`, so a rejoin replay
 cannot carry one turn's hint onto another's.

 4. THE HINT PIPS UNDER THE COMPOSER NEVER LIT UP. The markup
 (`<span class="hint-rungs" id="hint-rungs">` and its `#g-hint-rungs` twin)
 and the CSS (`.hint-rungs i.on { background: var(--warn) }` in
 `redesign.css`) both already existed and were both correct. Nothing in JS had
 ever written the `<i>` elements into them, so the span was permanently empty
 and the CSS rule had nothing to apply to. Only the full ladder in the Code &
 Run tab was being rendered, which is a tab the learner is usually not looking
 at while asking for a hint. New `renderHintPips(sel, level)` called from
 `renderRungs` (personal) and `applyGroupState` (group). Four pips for five
 rungs deliberately: level 0 is the un-escalated state, so an untouched row
 reads as four unlit pips, which is the honest picture of "no hint asked for
 yet". VERIFIED in a real browser against the local preview server by driving
 the renderer directly: both spans had `children.length === 0` before (the bug
 itself, measured), and afterwards 4 pips with the correct number carrying
 `.on`, computed `background-color` `rgb(224, 160, 60)` for lit against
 `rgb(44, 54, 72)` for unlit, and a per-rung tooltip. Reading the CSS file
 would never have shown this; it is the same lesson as iteration 9's Users
 tab in a different shape.

 5. NEW FEATURE, EXPORT CHAT. New module `src/learnloop/web/export.py`:
 `transcript_markdown()`, `transcript_jsonl()`, `safe_filename()`. Kept out of
 `app.py` because it is a document format rather than HTTP glue, and because a
 module-level `_settings` in `app.py` is not something a unit test can point at
 a `tmp_path`. The Markdown reads a SUITE payload as a suite through the same
 rule `runVerdict` (app.js) and `_result_from_payload` (rehydrate.py) already
 use, so the exporter did not become a fifth place carrying iteration 14's
 `returncode === 0` bug; it drops hidden driver messages so an export cannot
 put words in a learner's mouth; it widens its own code fence past any fence
 inside learner code; and it is deterministic, for the same reason replay is
 (a transcript you cannot reproduce is not evidence). Two routes in `app.py`,
 `GET /api/session/{sid}/export?fmt=md|jsonl` and
 `GET /api/group/{gid}/export?fmt=md|jsonl`, both behind the SAME
 `_require`/`_require_group` check the transcript already goes through, since
 an export must never widen who can read a session. Front end: an Export
 popover in both topbars (`index.html`), `wireExport`/`exportChat` in
 `app.js`, `.export-menu`/`.export-pop` in `redesign.css`. `exportChat`
 fetches rather than using a plain `<a download>` on purpose: every route here
 is cookie-authenticated, and a 403 through an `<a download>` lands on disk as
 an HTML error page named `grp_....md`, which looks like a successful export
 until it is opened. 11 new tests in `tests/test_export.py`. Smoke-tested
 against a real 187-event trace: 189-line Markdown, 187-line JSONL, summary
 block and code fences correct.

 6. NEW TOOL, `deploy/ssm-run.sh`. Runs one shell command on the instance over
 SSM Run Command (port 443, which the university wifi allows where 22 does
 not). `ssm-deploy.sh` already used that transport but only shipped a full
 deploy, so inspecting the running system (reading a trace, listing the data
 volume) had no entry point and every diagnostic was a guess or a redeploy.
 This is what read `grp_20260804_070348` off the box for item 2.

 7. `docs/cloud-workflow.md`, TWO PASSES. First pass (with the fixes): a
 `**Trace:**` block on each of the 16 turns listing the events that turn
 appends, alongside the existing `**Watch:**` dashboard block, with the
 sequences confirmed against the real deployed session `grp_20260804_070348`
 rather than derived from the code; a new section 5.4 "Read the trace itself"
 covering the browser Export, `ssm-run.sh` and `trace_view.py`; and the
 dashboard tour renumbered to 5.6 and rewritten for the 5-minute buckets.
 Second pass (a follow-up ask, after the study run): the document now opens by
 naming its two entry points and what each one actually proves, and a new
 Part 7 (about 440 lines) documents the scripted run in full: what it is and
 why it exists next to the manual walkthrough, what it deliberately cannot
 tell you, the 17-step turn script as a table with the RQ each turn serves,
 eleven checks with their real observed values, the four post-run checks in
 order, three checks that are not about traces at all (rendering a CloudWatch
 panel with `get-metric-widget-image`, driving `app.js` renderers against the
 real DOM without logging in, and the 401-vs-404 test for what actually
 deployed), and the two time-wasters. 672 lines to 1433.

- The study run:

 New `scripts/run_study.py`. Two groups, three problems each, following the
 route table in `docs/test_questions.md` (route 1 = E1 Two Sum, M1 Longest
 Substring, H1 Trapping Rain Water; route 2 = E2 Palindrome Number, M2 Group
 Anagrams, H2 Minimum Window). Driven in-process against `GroupManager` and
 `GroupSession` with no browser and no HTTP layer, but nothing below the
 driver stubbed: real Bedrock bids (Sonnet 4.6), the real hardened Docker
 sandbox, real append-only traces. Seventeen steps per problem, with the hint
 count varying by tier on purpose (1 easy, 2 medium, 5 hard with no runs in
 between) because that difference IS the RQ1 measurement.

 Sessions: `grp_20260804_092137` (E1), `_092334` (M1), `_092532` (H1),
 `_092848` (E2), `_093058` (M2), `_093315` (H2). 64 arbitration decisions,
 57 claims, 12 corrections, 482 belief updates, 18 sub-goal assignments,
 $1.27, 14.4 minutes. `verify_one_speaker.py` returns `[OK]` on all six.

 Why local and not against the deployed site: the deployed studio is behind
 email/password auth, and creating accounts was out of scope for this pass.
 The engine code path from `GroupSession.invoke` downwards is identical
 either way; what is lost is CloudWatch, since EMF records only become
 metrics through the `awslogs` driver on the instance. The dashboard fix was
 therefore verified separately, against the author's own real traffic, with
 rendered widget images.

 Headline results, all recomputed from the traces:

 - Winners: planner 21, solver 18, critic 12, debugger 6, motivator 2,
 silence 1 (`no_live_candidates`). The shape is the routing table: the
 Debugger won exactly once per session (the one failing run), the Critic
 exactly twice (the two passing runs on changed code), the Solver's count
 tracks the hint count exactly, and the Motivator won only on the two
 withdrawal turns.
 - All 16 hint turns: `eligible=['solver']`, `winner=solver`. The fix in
 item 2 holds under a real run, not only under a stub.
 - RQ1: `hint_max_rung` 1/2/4 by tier in both routes, `direct_answer_unlocks`
 0/0/2, `task_dumping_requests` 0 everywhere. H1 reached rung 4 in 134.5s
 over 5 asks with 1 code run in between; H2 in 105.8s.
 - RQ2: 12 corrections, 6 by button and 6 by keyword, 168 of the 482 belief
 updates linked to one by `caused_by` with before/after values. The Planner
 stated an explicit percentage on the open question in 6 of 6 (75, 75+90,
 80, 70, 65, 80+65), so `STATE_A_POSITION` took.
 - RQ3, the finding worth carrying: critic 12 grounded / 0 ungrounded,
 debugger 6/0, solver 18/0, planner 0/21. One stratum is empty for every
 role, so the within-role comparison the RQ asks for does not exist in this
 run. More importantly, in 6 of 6 sessions the Critic answered "are we
 done?" with an unqualified correctness verdict carrying
 `grounding_source: execution` and two real `tool_result` ids, with zero
 hedges, and hidden cases run in the same Docker sandbox show the code was
 actually wrong in 4 of those 6 (E1 wrong on 3/3, M1 on 2/4, M2 on 1/3, H2
 on 2/3). `grounded_in` records what the agent READ, not whether its
 conclusion FOLLOWS. In 5 of the 6 the Critic then named the actual latent
 defect as a question unprompted, so the failure is in the ordering and the
 confidence of the verdict, not in the reading of the evidence.
 - RQ4: normalised entropy 0.9898 to 0.9999, entropy rose from 0.8631 before
 the first allocation to 0.9427-0.9940 after it in all six, 3 of 3
 sub-goals owned every time. 34 Planner suggestions, 6 accepted, but 3 of
 the 18 assignments were made before any suggestion existed, so their
 `accepted_planner_suggestion: false` is a construction artefact rather
 than a disagreement; counting them as route-arounds would understate the
 Planner's influence.

 Written up in `docs/RQ_answers(test).md`, with the standing caveat stated
 up front: the learners were a script, so what the run establishes is that
 each mechanism fires on its intended trigger and the trace records enough to
 measure it, not how people behave. The RQ3 finding is the exception, because
 it is about the agents rather than the participants.

- Decisions made (both put to the author before any code was written, with
 three options each):

 1. What a reserved turn should do when its reserved agent abstains. Author
 chose "never rescue a reserved turn": the Coordinator's existing
 deterministic facilitation line covers the silence at zero LLM cost, and
 content-beats-morale then holds end to end. Rejected: spending the rescue
 call on the reserved agent instead (costs a call and may abstain again),
 and a narrower rule allowing the rescue whenever `explicit_request` is
 empty and no content agent was eligible.
 2. What Export should produce. Author chose Markdown plus the raw JSONL
 trace, on the grounds that the readable transcript and the auditable
 record are different artefacts and the second is what `replay.py` and
 `verify_one_speaker.py` actually read. Rejected: Markdown only, and a
 self-contained HTML file reusing `trace_view.py --html`.

- Process notes:

 - Two things were found by running rather than by reading, and both changed
 what got written down. `run_code` returns the `ExecutionResult` and not the
 turn, so in agent mode the auto-speak winner is not in the return value at
 all and the driver's first version logged every closing turn as "no turn";
 fixed by reading the last `arbitration_decision` back out of the trace,
 which is the more honest source anyway. And two of the six trap versions
 turned out not to be correctness traps: H1's V3 computes water correctly and
 is merely O(n squared), E2's V3 returns the right value for every input and
 breaks the brief's stated "do not convert to a string" constraint. Both were
 written expecting a wrong answer and neither produces one. That was found by
 running the hidden cases, not by assuming, and it is reported as a limit on
 the RQ3 result rather than smoothed over.
 - `scripts/run_hidden_tests.py` was NOT the harness that produced the
 hidden-case table. Each task declares an `entry` function name and the
 harness calls that name only; the driver's M1 versions define
 `length_of_longest` rather than `length_of_longest_substring`, so the
 built-in suite would have reported a `NameError` per case. The cases were
 run by calling each version directly in the same Docker sandbox. Same
 cases, same sandbox, different harness, and both docs say so.
 - `scripts/export_metrics.py` run bare sweeps every trace in `data/traces/`,
 which on this machine is 291 files, most of them throwaway sessions with
 zero members, and they drown the six that matter. Pass the ids explicitly.
 Noted in `docs/cloud-workflow.md` 7.5.
 - Local Bedrock failed with "FileNotFoundError: [Errno 2] No such file or
 directory", which is the provider's fallback text for any backend failure
 and says nothing about the cause. The real error underneath, only visible by
 calling `anthropic.AnthropicBedrock` directly, is botocore's "Using the
 login credential provider requires an additional dependency ... pip install
 botocore[crt]", raised while walking the DEFAULT profile's chain.
 `AWS_PROFILE=learnloop` avoids it. Noted in `.env.example`.
 - The front-end verification was done by driving the renderers directly in
 the browser (`renderHintPips`, `hintLine`) rather than by logging in, since
 they are module-scope in `app.js` and the studio view is behind auth. This
 proves the renderers and the CSS and NOT that a live session feeds them the
 right values; that is carried as Resume Here item 2.
 - Deployed twice over `deploy/ssm-deploy.sh`, once after the code changes and
 once after the study script. `/health` returns
 `{"ok":true,"version":"0.4","env":"ec2","engine":"studio"}`. Deployed assets
 confirmed by downloading them and grepping: `app.js` carries
 `renderHintPips`, `hintLine` and `exportChat`, `index.html` carries
 `btn-export` and `g-export-menu`, and both export routes return 401 (exists,
 needs auth) against 404 for a nonsense path. The static asset version was
 NOT bumped and is still `?v=25`, which did no harm because static responses
 carry `Cache-Control: no-store`, but it is now out of step with the assets.

- Files added: `src/learnloop/web/export.py`, `scripts/run_study.py`,
 `deploy/ssm-run.sh`, `tests/test_export.py`, `docs/RQ_answers(test).md`,
 `data/export_study/` (4 CSVs), six new traces under `data/traces/`.
 Files modified: `deploy/monitoring.sh`,
 `src/learnloop/orchestration/eligibility.py`,
 `src/learnloop/orchestration/orchestrator.py`, `src/learnloop/web/app.py`,
 `src/learnloop/web/static/app.js`, `src/learnloop/web/static/index.html`,
 `src/learnloop/web/static/app.css`, `src/learnloop/web/static/redesign.css`,
 `tests/test_group.py`, `docs/cloud-workflow.md`, `.env.example`.

---

### Iteration 17 - 2026-08-05 (this machine)

- Objectives: the author ran a real two-person session on the live site
 (`grp_20260805_090946`, the M1 problem, Prakhar and Shivani Ponturu), exported
 the transcript and the trace, and asked for a review of the trace: "tell me
 where I need to improve or if its good". Then "yes" to fixing what the review
 found, then deploy and update the state. No new feature work.

- THE REVIEW. The log itself is sound: `check_one_speaker` holds over 15 turns
 with zero problems, every `grounded_in` resolves to a real `tool_result` in the
 same trace, 256 events, 4 runs, 22.1 minutes, $0.2706. Iteration 16's
 `learner_id` stamp is confirmed working in production: 100 of 100
 `belief_update` events carry one, zero unattributed, Prakhar 63 and Shivani 37.
 That is the first trace in the project where "belief updates per member" is
 answerable directly from the log rather than derived through `caused_by`.

 THE RESULT WORTH KEEPING. `evt_0128`, Critic, confidence 0.9, `grounded: true`,
 `grounding_source: execution`, `grounded_in: [evt_0102, evt_0101]`: "yes, you
 are done! ... The project brief is fully met." `evt_0101` is the version
 WITHOUT the `seen[ch] >= left` guard. 100 events later at `evt_0225` that same
 code runs `'abba' -> 3 expected 2 FAIL` and `'tmmzuxt' -> 6 expected 5 FAIL`.
 The claim and its falsification are in ONE trace, from real people, unscripted.
 That is stronger than the six scripted sessions, where the refutation came from
 a separate hidden-test run afterwards. And the Critic named the real defect in
 the same message ("imagine the string 'abba'... could that cause the window to
 grow incorrectly?"): verdict wrong, diagnosis right, both grounded.

 WHAT THE REVIEW FOUND AND DID NOT FIX (carried, see the task list above):
 arbitration never actually arbitrated. 14 of the 15 turns had exactly ONE bid
 and ONE eligible agent, and the single two-candidate turn (`evt_0249`) was
 decided by the Motivator ABSTAINING, not by scoring. So the 0.5/0.3/0.2
 formula, the 0.45 floor and content-beats-morale decided nothing all session;
 routing did everything. Not a bug, and partly by construction (Debugger and
 Critic are mutually exclusive), but it means the glass-box inspector shows a
 scoring formula that never chose, which is a weak thing to demo. RQ3 also still
 has no within-role comparison (critic 3/3 grounded, debugger 2/2, solver 2/2,
 planner 0/7, `roles_with_both_strata` empty), and `unverified_acceptances` came
 out 14 against 0 verified.

- Changes implemented, four, all of them the instrument losing information a
 human reading the same transcript can see:

 1. `sub_goals_defined` READ 0 WHEN THREE WERE DEFINED. `evt_0051` carries all
 three with `source: "learner"`, which is what the workspace Plan panel emits,
 and `metrics.py` counted only `source == "task"`. The study protocol tells the
 facilitator to type them into that panel, so RQ4's first column was silently
 empty for exactly the procedure the workflow document prescribes. Now counts
 both, with a later definition REPLACING an earlier one because the panel
 re-emits the whole list on every save. `planner_sub_goal_suggestions` was
 checked at the same time and is correct as it stands (6 = 2 rounds x 3
 per-goal proposals; an earlier reading of this pass called it a bug because it
 counted the wrong payload key, and that was wrong).

 2. A REAL OBJECTION THE PHRASE LIST MISSED. Prakhar typed "I do not think that
 is right. All three tests pass, so saying the window logic is wrong is not
 supported by anything we have run" and `detect_correction` returned False: the
 list held "that's not right" but no hedged variant and no bare "that is not
 right". The session recorded 1 correction where a human reading the transcript
 counts 2, which understates RQ2's base rate. Fixed by NORMALISING contractions
 and typographic apostrophes before matching and rewriting the markers in one
 canonical form, so "that's wrong" / "thats wrong" / "that is wrong" /
 "that’s wrong" are one entry rather than four, plus new hedged entries. The
 list got shorter and its coverage got wider.

 3. A MOTIVATOR-ONLY BALLOT LEFT A DIRECT QUESTION UNANSWERED. `evt_0255`:
 "We've gone quiet, any suggestions for our next step?" -> `eligible:
 ['motivator']` -> abstained -> `no_live_candidates` -> the Coordinator's
 stand-in line. The Motivator is content-blind by construction, so it is
 structurally incapable of answering a question about the work, and a ballot
 holding only it has no candidate that could. The Planner fallback now treats a
 Motivator-only ballot as not-live, SKIPPED when the turn was reserved (read
 through `reservation()`, not re-derived) so the withdrawal lane still leaves
 the Motivator alone with "I give up", which is the whole point of that lane.

 4. THE EXPORTED TRANSCRIPT DROPPED TWO EVENT TYPES. `challenge_prompted` and
 `sub_goal_assigned` are in the `.jsonl` and rendered in the group chat (as
 pills) but were never handled by `web/export.py`, so the document you hand a
 supervisor showed neither of the two Coordinator nudges nor the one sub-goal
 anybody took. RQ2 splits prompted from spontaneous corrections on precisely
 those nudges. Both now render, and the summary line reads "Learner
 corrections: 1 (after 2 Coordinator nudges)" plus a "Sub-goals taken" line.

- Verified:
 - Suite 525 passing, up from 510 (+15, all in new
 `tests/test_session_20260805_gaps.py`, reconciling exactly). Each test is
 written against what the real session actually contained rather than against
 an invented case.
 - All four re-run against the author's own trace file after the fix:
 `sub_goals_defined` 0 -> 3; `detect_correction` on the missed objection False
 -> True, with the one it already caught and five ordinary messages unchanged;
 the exported markdown now contains both nudges and the S1 assignment.
 - Fix 3 needed the test corrected before it proved anything. The first version
 set `same_error_signature_streak=3` to turn on `sustained_struggle`, which
 ALSO opens the Solver's last-resort gate, so the ballot was not
 Motivator-only and the rule correctly did not apply. `edit_churn=5` is the
 other route to the same signal and reproduces the real turn's one-agent
 ballot. The test now asserts `solver` is False as well, so it cannot silently
 stop testing what it says it tests.
 - Deployed with `bash deploy/ssm-deploy.sh`, NOT `deploy.sh`: this machine
 reads as `144.173.255.179` today (University of Exeter) rather than the home
 `92.238.88.251` the security group allows, and `deploy.sh` failed with an SSH
 timeout exactly as STATE.md's item 10 predicted. `/health/deep` through the
 public URL returns all three checks true, and the deployed source was grepped
 on the instance: `export.py` carries both new event types, `eligibility.py`
 carries the Motivator-only rule, `coevolution.py` carries the hedged marker.

- Files added: `tests/test_session_20260805_gaps.py`.
 Files modified: `src/learnloop/analysis/metrics.py`,
 `src/learnloop/coevolution.py`,
 `src/learnloop/orchestration/eligibility.py`,
 `src/learnloop/web/export.py`.

---

### Iteration 16 - 2026-08-04, second session (this machine)

- Objectives: five things in one message, all but one arising from the author
 running `docs/Group_Testing.md` by hand. (1) Write `docs/metrics.md`: every
 metric to test, how each is measured, then a real tested example from the two
 study routes. (2) Delete `docs/cloud-workflow.md`, rename
 `docs/Group_Testing.md` to `docs/End-to-End Workflow.md` and rewrite every
 line of it as a supervisor demo script covering the backend, the trace, the
 metrics, CloudWatch, the logs and the database. (3) Fix the belief state loop
 "not being updated" at turn 10. (4) Remove the "All groups" button. (5) Move
 the trace viewer out of Settings into the group header and make the raw trace
 readable. Plus: a belief-update counter per member with a hover explaining
 what moved and why, and an answer to "what is the export CSV and where is it".
 Then deploy (asked mid-session) and update the state.

- Changes implemented:

 1. THE BELIEF PANE SAID "no data yet" FOR A MEMBER WHOSE MODEL HAD MOVED 35
 TIMES. Reported as "in turn 10 the belief state loop is not being updated,
 for that user it still says no data". Two separate faults behind one
 sentence, and the loop was not one of them: it was running correctly the
 whole time. Confirmed against the study traces before touching anything,
 which is what separated the two: all twelve corrections in the six-session
 run produced belief updates (17, 17, 17, 17, 17, 17, 13, 9, 10, 9, 12, 10),
 each causally linked by `caused_by` to its correction.

 The first real fault: `/api/group/{gid}/beliefs` computed `cold_start` as
 `sum(observations) == 0`, and `observations` was incremented in exactly one
 place, `apply_run_result`. In the study Alice pressed Run every time and Bob
 made every correction, so `data/models/study_bob.json` ends with every skill
 at 1.00, 14 corrections, and `observations: 0` on all seven skills. The pane
 therefore printed "New to LearnLoop. Nothing has been observed yet, so every
 number below is the cold-start default" directly above seven bars at 1.00.
 It was not a stale display, it was the pane asserting the opposite of the
 file it had just read. `compose_narrative()` had the identical bug and said
 "everything below is a starting guess".

 Fix in three parts, all in `coevolution.py` plus the route. `apply_correction`
 now increments a per-skill `corrections` counter through a generalised
 `_count(skill, kind=...)`, deliberately NOT `observations`, because
 `compose_narrative` says "built from N runs I have watched" out loud and
 merging the two would make that sentence false instead. A new
 `CoEvolution.evidence()` answers "has this model ever moved" over every route
 that can move it (runs, corrections, a learner-edited narrative) and is what
 `cold_start` now asks. `compose_narrative` gained a branch for zero runs with
 non-zero corrections that says so accurately. The Beliefs pane's provenance
 line now names whichever evidence there actually is ("Built from 14
 challenges to an agent, across 2 remembered sessions"), and each skill bar's
 tooltip separates runs from challenges.

 2. `belief_update` NAMED NO LEARNER, so a group's shared trace could not say
 whose model changed. Found while building the counter in (3). The recording
 sheet asks for "belief updates after each correction" PER MEMBER and the log
 could not answer it: a session total of 94 with no attribution.
 `Orchestrator._emit_belief_updates` now stamps `learner_id` from the
 code-owned CoEvolution instance the turn is acting through (in a group,
 `GroupSession._act_as` repoints it at the acting member before anything
 runs), so it is stamped in the same sense `priority` and `grounded_in` are
 and no model output can influence it. `app.py::_seed_beliefs_from_self_report`
 stamps it too, so every route that writes one carries it.

 New `analysis/metrics.belief_updates_by_learner(events)` groups them, with a
 caused_by fallback for traces written before the stamp existed, which is the
 whole 2026-08-04 study: corrections carry `learner_id` outright, runs and
 hint escalations carry the display name, and `member_joined` maps that back
 to an id. Verified against all six study traces: 100% attributed, zero
 unattributed, and the split is the finding that exposed (1) - Alice 59, 57,
 58, 47, 41, 45 from runs; Bob 35, 35, 37, 23, 20, 25 from corrections.
 `belief_updates` is now a `members.csv` column and
 `belief_updates_unattributed` a `sessions.csv` one, so a per-member figure is
 never quietly incomplete. A small `_f(ev, name)` accessor was added so the
 same rule reads TraceEvent objects (the analysis path) and event dicts (the
 web path) without either side rebuilding the other's shape.

 3. BELIEF-UPDATE COUNTER PER MEMBER, with a hover panel. Author ask, quoting
 the workflow doc's own "RECORD Number of belief updates". Each block in the
 Workspace Beliefs tab now carries a counter read from THIS group's trace (not
 from the model file, which holds current values and cannot say how many times
 they moved), and an icon whose hover lists the last 12 as
 `path`, `before -> after`, and the reason the engine recorded at the time.
 `/api/group/{gid}/beliefs` returns `belief_updates` and
 `belief_updates_recent` per member. The pane repaints on a poll only when a
 `belief_update` or `correction` actually arrives, which keeps a per-member
 disk read (`sessions_seen`) off the 2.5s tick.

 4. THE TRACE VIEWER SHOWED ONE EVENT, and it was pointed at the wrong
 session. The Settings button called `/api/session/{sid}/trace`, the signed-in
 learner's PERSONAL session; the author had done all their work in a group, so
 they opened a personal session they had never used and found
 `session_started` alone. The group's log was complete the whole time.

 Removed from Settings. New `GET /api/group/{gid}/trace` (there was none),
 same `_require_group` authorisation as the transcript and the export. A
 `⛓ Trace` button now sits in the group header beside Export, and the same
 button was added to the personal chat header, because that chat IS the
 Condition A baseline and a baseline whose log cannot be read on the same
 terms is not a fair comparison. `openTrace(scope)` takes the scope from the
 button that was clicked rather than inferring it from `Group.gid`, which
 would have opened the group's log from the personal chat's button whenever a
 group happened to still be open.

 5. THE TRACE MODAL REBUILT, because "it is not readable" was the other half
 of the report. It was a flat five-column table in arrival order: the right
 data in a shape that hides the two things the architecture argues for, that
 events come in TURNS and that each names its cause. Now: a summary bar of
 nine counts, all recomputed in the browser from the events on screen; six
 filter chips by mechanism (dialogue, bids and arbitration, runs, corrections
 and beliefs, cost); one collapsible block per turn, headed with the learner's
 message and the arbitration outcome; and one row per event, colour-coded by
 lane, showing id, time, actor, type, a plain-English summary and the
 caused_by link, each opening onto its verbatim JSON payload. `summarizeEvent`
 was extended from 16 event types to 27, and now puts the numbers that matter
 in the line (a bid's salience and confidence, a claim's evidence ids, a
 belief's before and after) rather than a word standing in for them.

 The one-speaker check is ported into the browser (`traceOneSpeaker`),
 rule-for-rule from `trace/verify.check_one_speaker` including the Coordinator
 exclusion and the two suppressed-winner cases, so the panel recomputes the
 project's central claim in front of the reader instead of displaying a
 verdict fetched from the server. Cross-checked against the Python
 implementation on three real study traces: identical verdicts and identical
 turn and silence counts.

 6. "All groups" REMOVED. It called `groupLeaveView` + `groupResetStage`,
 which is a strict subset of what New session already does before it also
 clears the create form: two buttons, one destination.

 7. THE BELIEF HOVER PANEL WAS CLIPPED BY THE WORKSPACE PANEL (author report
 with a screenshot, same session: "the popup container is only fixed to the
 length of the workspace container"). It shipped as `position: absolute`
 inside the counter, which no z-index can rescue: its two ancestors are
 `.drawer { overflow: hidden }` and `.tab-pane { overflow-y: auto }`, and an
 absolutely-positioned descendant is clipped by the nearest scrolling or
 hidden ancestor. At 430px wide, anchored to a counter near the panel's right
 edge, it extended past the panel's LEFT edge and had its labels sliced off
 ("el_of_learner", "noved, and why").

 Now `position: fixed`, which leaves that clipping chain entirely, with
 `left`/`top` written by a new `showBeliefPop()`. Safe here because nothing
 between the panel and the viewport carries a transform, filter or
 will-change, the three things that would turn a fixed element's containing
 block back into an ancestor (checked before relying on it). Visibility moved
 from `:hover` to an `.open` class for a real reason: the panel has to be
 MEASURED before it can be placed, and an element that only becomes visible
 through `:hover` is already on screen at the wrong coordinates by the time
 you can measure it. `.open` is added, the panel is measured, the coordinates
 are written, all without yielding, so the browser paints once, in position.

 Placement: right-aligned to the counter, on whichever side has more room,
 capped to that room and scrolling inside it, clamped to the viewport with a
 10px margin. Deliberately NOT "pin it to the top when neither side fits",
 which was the first version and put a 420px panel over the counter that
 opened it. Listeners are delegated from `#g-pane-beliefs` because
 `loadGroupBeliefs` replaces the pane's innerHTML on every repaint, and use
 mouseover/mouseout with a `relatedTarget` containment check (only that pair
 bubbles) so the panel stays open while the pointer is inside it. A scroll
 listener re-anchors the open panel, since scrolling the pane moves the
 counter but not a fixed element.

- Decisions made:

 - Corrections get their own per-skill counter rather than incrementing
 `observations`. Considered and rejected: one merged evidence counter. It
 would have fixed the cold-start display in one line and made
 `compose_narrative`'s "built from N runs I have watched" a lie, which is a
 worse failure than the one being fixed, because that sentence is shown to
 the learner as what the system believes about them.

 - `learner_id` on `belief_update` is stamped, not derived. The alternative
 (always deriving from `caused_by` at read time) needs no schema change and
 works on old traces, which is why it is kept as the FALLBACK, but it can
 only ever be as good as the causing event's own labelling and it silently
 degrades. Both are implemented; new traces are stamped, old ones derived,
 and anything neither route can attribute is reported rather than guessed.

 - The trace summary counts are computed in the browser, not served. A route
 returning `{"one_speaker": true}` would be one number to trust; recomputing
 from the events already on screen means a reader can check the count against
 the rows underneath it.

- Verified:
 - Test suite 510 passing, up from 499 (+11, all in the new
 `tests/test_belief_attribution.py`, reconciling exactly). The one test that
 was failing at the end of iteration 15
 (`test_rehydrate.py::test_resumed_group_can_run_another_turn`) now passes,
 but nothing was done to it: it reaches the network through an unstubbed
 `orch.bidder.llm`, so it passes when Bedrock is reachable and fails when it
 is not. It is still a real breach of the "tests are offline by design"
 invariant and the task chip for it still stands.
 - Both changed routes exercised over real HTTP with a FastAPI TestClient
 against a throwaway data dir: `GET /api/group/{gid}/trace` returns 200 with
 events, total, session_id, title and members; `GET /api/group/{gid}/beliefs`
 returns the new `evidence` and `belief_updates` fields. The reported bug
 reproduced and fixed end to end in the same script: after one correction and
 zero runs, `cold_start` is now False (was True) and the narrative reads "I
 have not watched you run any code yet, so nothing below comes from an
 execution. What I do have is the 1 time you pushed back on one of the
 agents" instead of "everything below is a starting guess".
 - The front end driven in a real browser against the real stylesheet, signed
 in, with a real group created over HTTP. Header buttons are now Chat mode,
 code badge, ⛓ Trace, ⭳ Export, New session, with no "All groups" and no
 trace button left in Settings. The group Trace button opens the group's log;
 the personal one opens the personal session EVEN WHILE A GROUP IS OPEN
 (checked explicitly, it is the bug the scope argument prevents). Filter
 chips filter (4 rows to 1). The renderer was then driven against a real
 194-event study trace: 9 turn blocks, 177 rows, correct lane colours
 (execution green, belief orange), the correction turn showing 19 belief-lane
 rows inside it, and every summary count matching the Python computation of
 the same trace. The belief counter and its hover panel were rendered from
 the exact shape the route now returns: 0px tall when hidden, 333px when
 focused, five rows each showing path, before -> after and reason.
 - The hover panel re-verified after the clipping fix, by geometry rather than
 by eye (screenshots were unavailable, the browser pane was not compositing).
 At 1280x720: the panel renders at left 820 against a drawer whose left edge
 is 860, so it genuinely extends 40px OUTSIDE the panel, and
 `document.elementFromPoint` at its far-left edge returns the panel itself,
 which is the check that distinguishes "positioned there" from "positioned
 there and clipped". Right-aligned to the counter, opens below it without
 covering it, scrolls internally when capped. A counter low in the viewport
 flips above (panel bottom 498 against counter top 503). Scrolling the pane
 120px moves the panel exactly 120px with it. Pointer moving from the counter
 into the panel keeps it open; leaving the subtree closes it; focus and blur
 do the same for the keyboard. At 375x812 it renders 345px wide (92vw),
 clamped to left 10, flipped above, with no horizontal page overflow.
 - `scripts/export_metrics.py` re-run over the six study sessions with the new
 columns: 83 rows, zero unattributed belief updates, per-role RQ3 table
 unchanged.
 - Every number quoted in `docs/metrics.md` recomputed from the traces while
 writing it, and two errors caught that way and corrected (E1's event count,
 which was taken from a duplicate trace, and one correction event id). The
 two shell one-liners the workflow doc tells the author to run in front of
 their supervisor were both executed against a real trace first.
 - Deployed with `bash deploy/deploy.sh` (SSH worked: this machine reads as
 `92.238.88.251`, the home IP the security group allows). Healthy after 1s;
 `/health/deep` through the public URL returns all three checks true
 (database sqlite, sandbox docker 0.42s, aws iam-role). Deployed assets
 confirmed by downloading them: `index.html` carries `g-btn-trace` and
 `btn-trace` and no `g-btn-leave`, `app.js` carries `traceOneSpeaker`,
 `beliefUpdatesHtml`, `traceTurns` and `TRACE_LANES`, `app.css` carries
 `belief-updates`, `trace-summary`, `tturn` and `bu-pop`, and
 `/api/group/{gid}/trace` is in the live OpenAPI schema. Static asset version
 bumped 25 to 26 (it was out of step since iteration 15).

- Documentation: `docs/metrics.md` written (new): every metric across session
 integrity, RQ1 to RQ4 and CloudWatch, each with what it answers, how it is
 measured with the code location, and the real result from the six-session
 run, plus a section naming what is measured but not yet trustworthy and a CSV
 column index. `docs/cloud-workflow.md` deleted. `docs/Group_Testing.md`
 renamed to `docs/End-to-End Workflow.md` and rewritten line by line as a
 supervisor demo script: the same six problems and the same seventeen turns,
 but E1 is now annotated with SAY / DO / SHOW / BACKEND / FEEDS / IF DIFFERENT
 per turn, where BACKEND names the events appended and the command that proves
 them and FEEDS names the metric in `metrics.md` that the turn produces. New
 parts: a five-minute architecture tour, a backend tour (trace three ways, the
 database and why no research data is in it, the learner models on disk, the
 cost ledger), a cloud tour (how EMF gets the metrics there without a metrics
 API call, the dashboard panel by panel, the six alarms, the deploy pipeline),
 and a worked eight-step chain from one click to one number in the
 dissertation. No phase doc was written and none is owed: this was a
 fix-and-document session, not a phase of the plan.

- Files added: `docs/metrics.md`, `docs/End-to-End Workflow.md` (renamed from
 `docs/Group_Testing.md`), `tests/test_belief_attribution.py`.
 Files deleted: `docs/cloud-workflow.md`.
 Files modified: `src/learnloop/coevolution.py`,
 `src/learnloop/analysis/metrics.py`,
 `src/learnloop/orchestration/orchestrator.py`, `src/learnloop/web/app.py`,
 `src/learnloop/web/static/app.js`, `src/learnloop/web/static/index.html`,
 `src/learnloop/web/static/app.css`, `data/export_study/` (4 CSVs re-exported).

---

### Iteration 18 - 2026-08-05, second session (this machine)

- Objectives: the author asked whether the CLI/studio supports advanced
 Python libraries such as pandas and matplotlib. Answering that question
 surfaced a real production gap; the rest of the session was
 root-causing it, fixing it, and redeploying and verifying end to end.
 No feature work, no `src/` files touched.

- THE ROOT CAUSE. `docker/sandbox.Dockerfile` (installs
 numpy/pandas/matplotlib/sympy/pytest) had existed since July 2026 but
 could never have reached the server. Both deploy scripts pack an
 explicit include list into their tar invocation and neither listed the
 `docker` directory (`deploy/deploy.sh` listed "src scripts deploy",
 `deploy/ssm-deploy.sh` listed "src scripts"); the `docker/` directory
 was also untracked in git; and `deploy/server.env` had no
 `LEARNLOOP_SANDBOX_IMAGE` line, so `config.py`'s default (`sandbox_image
 = "python:3.12-slim"`, config.py:74) stayed in force. Net effect: the
 live site at learnloopstudio.com ran learner code against a bare
 `python:3.12-slim`, so `import pandas` raised `ModuleNotFoundError` for
 every learner. Confirmed before the fix by listing images on the
 instance over SSM (no `learnloop-sandbox` image present) and grepping
 the server `.env` (no sandbox lines at all).

- Changes implemented, six, no `src/` files touched:

 1. `docker/sandbox.Dockerfile`: pinned versions instead of floating
 (numpy==2.1.3, pandas==2.2.3, matplotlib==3.9.2, sympy==1.13.3,
 pytest==8.3.3), reasoned in the file itself: this is a dissertation
 artefact, and a floating pandas major changes how a learner's code
 behaves between study sessions; an unavailable pin fails the build
 loudly instead of drifting silently. Added `ENV MPLBACKEND=Agg`,
 `MPLCONFIGDIR=/tmp`, `HOME=/tmp`. MPLCONFIGDIR is the load-bearing one:
 under the read-only root filesystem and runtime user 65534 (nobody),
 matplotlib otherwise falls back to a temp dir and prints "Matplotlib
 created a temporary cache directory..." to STDERR on every import,
 which a learner would read as their own bug; `/tmp` is the one
 writable mount (tmpfs, wiped per run). MPLBACKEND=Agg stops matplotlib
 probing for a display that does not exist. The old header's claim that
 256 MB is too small for pandas was replaced with the measured table
 (see Decisions made).
 2. `deploy/ssm-deploy.sh`: added `docker` to the tar include list;
 added `docker build -t learnloop-sandbox -f docker/sandbox.Dockerfile
 .` before the compose-up line.
 3. `deploy/deploy.sh`: the same two changes (include list, build step
 before compose up in the remote heredoc). Ordering is load-bearing and
 commented as such in both scripts: `learnloop-sandbox` is on no
 registry, so if the app came up before the build finished, a learner's
 run could reach `DockerSandbox._ensure_image()` and die on a `docker
 pull` that can never succeed.
 4. `deploy/server.env`: added
 `LEARNLOOP_SANDBOX_IMAGE=learnloop-sandbox` (memory and timeout
 deliberately left at the existing defaults, see Decisions made).
 5. `deploy/user-data.sh`: added a comment under the image pre-pull
 block explaining that `learnloop-sandbox` is NOT pulled there, since it
 is built from source that does not exist on the box at first boot, and
 that the `python:3.12-slim` pull is what makes the first build fast,
 being the base layer.
 6. `.env.example`: corrected the stale advice suggesting
 `LEARNLOOP_SANDBOX_MEMORY=512m` for pandas work, and noted the
 `plt.show()` limitation (see Remaining known issues).

- Decisions made: keep the 256m/5.0s sandbox defaults rather than raise
 them for pandas, reversing an assumption made mid-session. Claude
 initially repeated the Dockerfile's own old comment and told the author
 to set `LEARNLOOP_SANDBOX_MEMORY=512m`. That was asserted, not
 measured, and it was wrong. Measured instead, on the live t3.small
 instance, under the exact DockerSandbox hardening flags: pandas frame +
 describe 1.0s, matplotlib import + savefig 1.5s, pandas + numpy + bar
 plot 1.8s, a 1,000,000 x 8 frame (64 MB) 2.0s. All four pass at 256m.
 On a 1.9 GiB box where every sandbox run is a sibling container on the
 same host daemon, not doubling the per-run memory cap is the safer
 number under concurrent runs, and the worst case measured (2.0s) has
 ample headroom against the 5s timeout. The Dockerfile header now
 carries this table and says to re-measure before adding any library
 heavier than these five.

- Verified:
 - Deployed with `bash deploy/ssm-deploy.sh` (the SSM transport, not
 SSH: as in iterations 15 and 17, this machine's IP did not match the
 security group's allowed CIDR this session).
 - Image built on the instance: 429 MB.
 - Verified end to end through the app's own config and sandbox code
 (`docker compose exec` into the app container, calling
 `get_settings()` and `get_sandbox().run()`), not a hand-rolled `docker
 run`: resolved image `learnloop-sandbox`, resolved memory 256m, timeout
 5.0, `pandas 2.2.3 | numpy 2.1.3 | matplotlib 3.9.2 | sympy 1.13.3` all
 import, returncode 0, duration_s 2.22, stderr empty. The empty stderr
 confirms the MPLCONFIGDIR fix in the real execution path, not just in
 the Dockerfile.
 - Public deep health check, `https://learnloopstudio.com/health/deep`:
 database ok (sqlite), sandbox ok (docker, 0.4s), aws ok (us-east-1,
 iam-role).
 - Not run this session: the offline pytest suite, deliberately, since
 it stubs Docker by design and cannot see which libraries an image
 actually has; this fix could only be verified live. Suite count is
 unchanged at 525 (see Resume Here).

- Remaining known issues: `plt.savefig()` works; `plt.show()` silently
 draws nothing. There is no display in the container and no route to
 return an image into the chat. Making plots visible to learners would
 be a real feature (capture the figure in the sandbox, return bytes
 through `ExecutionResult`, render in the web UI), and it would touch
 the trace event shape, so it was deliberately not bolted on this
 session. Recorded as a dormant seam in section 8.

- Files modified: `docker/sandbox.Dockerfile`, `deploy/ssm-deploy.sh`,
 `deploy/deploy.sh`, `deploy/server.env`, `deploy/user-data.sh`,
 `.env.example`. No `src/` files touched.

- Blockers: none for further development. Operationally: nothing was
 committed this session, the tree already carried a large unrelated
 changeset when it started, so staging was left to the author;
 `docker/` remains untracked in git, and while that did not cause this
 bug (both deploy scripts tar the local working tree, not a git
 archive), it is now something the deploy pipeline depends on existing,
 which a fresh clone or a `git clean` would silently lose.

---

### Iteration 19 - 2026-08-05, third session (this machine)

- Objectives: the author pasted a trace showing 21 consecutive
 belief_update events (evt_0018 to evt_0038) from one failing run that
 lowered the level of all seven skill areas at once (loops, conditionals,
 functions, data_structures, strings, io, debugging), on a two_sum
 submission whose only defect was an off-by-one loop bound, `range(i + 1,
 len(nums) + 1)`, producing an IndexError. The diagnosis was the author's
 own and was correct: a single global failure was producing a blanket
 penalty across every skill, including two the code did not exercise for
 the reason claimed (strings matched a print label; debugging is not in
 the code at all). The ask was an intermediary fault-localisation module
 between execution and belief update.

- THE ROOT CAUSE, three defects stacked, confirmed empirically before
 changing anything. Calling the real `infer_topics` on the real two_sum
 code returned all seven areas with stderr present, and six (all but
 debugging) with stderr empty:
 1. `infer_topics` was close to a constant function: `strings` matched the
 regex `['"]`, so any quoted literal anywhere counted (the code's only
 string was a `print("case 1:", ...)` label), and `data_structures`
 matched a bare `[`. This corrupted PASSING runs too, not only failures: a
 green run credited all six areas equally.
 2. `debugging` was appended whenever stderr was non-empty, so every red
 run docked it by construction, duplicating the same-error-streak rule
 that already existed in coevolution.py for exactly that purpose.
 3. `apply_run_result` had no notion of blame. One list answered both
 "what did this code exercise" and "what is this failure evidence
 against", so the penalty went to everything present.

- Decisions made, four, each surfaced with alternatives via
 AskUserQuestion and the recommended option picked by the author every
 time.
 D1, the localiser: deterministic rules, an exception-type table plus
 traceback parsing, pure Python. Rejected: an LLM localiser (more accurate
 on true cause, but costs money per red run, is non-deterministic, and
 would break replay-with-zero-model-calls and the transparent-heuristics
 claim), and a rules-plus-LLM-ablation variant.
 D2, unlocalisable failures: no level change, plus a timeout special case,
 since a timeout in intro Python is usually a runaway loop, so timeouts
 blame loops. Rejected: a strictest no-exceptions version, falling back to
 blaming everything exercised, and an AST walk to blame the function under
 test.
 D3, skills exercised but not implicated on a failing run: level
 unchanged, confidence and observations up. Rejected: a small level
 increase, the author's own parenthetical suggestion, argued against
 because it would let a learner raise their io level by failing
 repeatedly.
 D4, debugging: behavioural and symmetric. Removed from infer_topics
 entirely; moves down on a 3+ same-error streak (the rule already existed)
 and up when a failing run is followed by a passing one. Rejected:
 down-only (asymmetric, would drift every learner downward), and tying it
 to try/except/raise constructs (would measure writes-defensive-code, not
 can-find-a-bug).

- Changes implemented, eight:
 1. New `src/learnloop/faults.py`. `localise_fault(script, stderr,
 timed_out=, learner_lines=)` returns a frozen `Fault` dataclass
 (error_type, line, line_text, concepts, localised, in_test_block, reason)
 with a `payload()` for the trace. Reads the deepest traceback frame
 belonging to the learner's own script, never a stdlib frame, never the
 outermost test call site, and maps the exception through a code-owned
 table: IndexError to data_structures/loops, KeyError to data_structures,
 ZeroDivisionError to conditionals, UnboundLocalError and RecursionError
 to functions, StopIteration to loops; TypeError, ValueError and
 AttributeError resolved from the message text instead, since each covers
 too many distinct mistakes for one entry; NameError, SyntaxError,
 IndentationError, ImportError and ModuleNotFoundError map to nothing on
 purpose; AssertionError is separately marked unlocalisable, since it
 means the code ran and returned the wrong answer and its traceback frame
 is the test's own line, not the learner's. Recognises `<stdin>`,
 `<string>` and `main.py` as learner-script filenames, covering the Docker
 sandbox (stdin), the interactive-input path (`/tmp/main.py`) and the
 subprocess runner (`main.py` in a temp dir). Two properties are
 documented in the module: the table is a documented prior, not an
 analysis (it cannot see that line 4's IndexError was caused by line 3's
 range bound; it encodes the claim that an out-of-range index in intro
 Python is usually a loop-bound mistake, which a reader can inspect and
 disagree with), and the empty entries are load-bearing (where the honest
 answer is that the failure does not single out a tracked skill, no level
 moves; picking something anyway is how the original bug happened).
 2. `coevolution.infer_topics` rewritten, signature changed from `(code,
 stderr)` to `(code)`. Strips comments and blanks the contents of string
 literals before matching, so a keyword only present inside a printed
 sentence no longer counts. `strings` now requires actual string
 operations (methods, f-strings, `str()`, `ord()`, `chr()`, `%`
 formatting) rather than the presence of a quote. `debugging` removed
 entirely. The old `or ["functions"]` fallback removed: code that
 exercises nothing recognised now returns `[]`, since the fallback
 asserted a concept nobody had demonstrated.
 3. `coevolution.apply_run_result` gained `implicated` and `recovered`
 parameters. On a failing run, only skills in `implicated` lose level
 (half-weight, confidence-scaled, as before) and gain confidence +0.04;
 skills exercised but not implicated keep their level and gain confidence
 +0.02 plus an observations increment; skills the code never touched are
 not written at all. Empty `implicated` on a failing run means the
 localiser could not pin the fault, so no level moves. On a passing run
 with `recovered=True`, debugging gains the damped step, its only positive
 route.
 4. `orchestration/signals.py`: new `recovered_from_failure(events)`,
 derived from the trace like the rest of that module (last `tool_result`
 ok, the one before it not).
 5. `trace/event_types.py`: new `FAULT_LOCALISED = "fault_localised"`,
 added to `CURRENT_EVENT_TYPES`. Its own event type rather than fields on
 `belief_update`, since one localisation can justify up to a dozen belief
 updates, and a failure the localiser could NOT pin emits this event with
 empty concepts and no belief_update at all, which is how "how often is
 this instrument guessing" becomes countable.
 6. `orchestration/orchestrator.py`: `run_code` and `_run_agentic_tests`
 previously duplicated the belief-update code and both called
 `infer_topics(code, stderr)`; they now share a new
 `_beliefs_from_run(script, res_id)` so they cannot drift. It emits
 `fault_localised` BEFORE the belief updates it justifies, both hanging
 off the same `tool_result`, so traceback to blame to penalty reads as one
 causal chain. It passes the FULL executed script, learner code plus any
 appended task tests, since traceback line numbers index that and not the
 editor buffer, and passes `learner_lines` so a fault beyond the learner's
 own code is flagged as `in_test_block`; confirmed
 `execution/harness.run_suite` passes the same code straight to the
 sandbox, so line numbers map correctly on the agentic-test path too.
 Also, `record_correction` now appends "debugging" to a correction's
 topics when the last run failed, preserving credit that used to arrive
 implicitly via `infer_topics(code, stderr)`; that direction is only ever
 positive, so it cannot reintroduce the blanket penalty.
 7. `analysis/metrics.py`: session summary gained `faults_localised` and
 `faults_unlocalised`.
 8. `web/export.py` and `web/static/app.js`: both render the localisation,
 with distinct wording for the attributed and unattributed cases. Shown to
 the learner deliberately, since an attribution that can only be seen as a
 changed number cannot be argued with.

- A SECOND BUG, found while verifying, pre-existing and not caused by this
 session's work but the same class of error: the learner-facing narrative
 said "This is built from 11 runs I have watched" after exactly two runs.
 Root cause: `compose_narrative` summed the per-skill `observations`
 counters, which count each run once per topic it touched, so a two-run
 session touching several skills each run summed past ten. This is the
 open learner model asserting something false on the page whose whole
 purpose is being an honest account of what the system believes.
 Fix: an exact `ai_model_of_learner.runs_observed` counter, incremented
 once per `apply_run_result` call and emitted as its own `belief_update`;
 both `evidence()` and `compose_narrative` now read it. Model files
 written before the counter fall back to the largest single per-skill
 count, a lower bound, the right direction to be wrong in for a number
 quoted as evidence about somebody. Verification: replayed against the
 real reported scenario, narrative now reads "built from 2 runs I have
 watched" (full before/after under Verified below).

- Docs updated in place, no new files: `docs/phases/Phase-5.md` (the
 skill-areas table row rewritten, the failing-run bullet rewritten, new
 section 3.1a on fault localisation, new test step 5a);
 `docs/phases/MyProfile.md` (section 3.1 rewritten to cover
 implicated-versus-exercised and the runs_observed fix).

- Verified: full suite 561 passed (was 523 before the session); two
 pre-existing tests were updated because they asserted the old
 blanket-penalty behaviour, and `tests/test_faults.py` is new with about
 30 cases pinning the regression using the author's own two_sum code
 verbatim. The suite must be run under the conda env at
 `S:\Anaconda\envs\learnloop`; the machine's system Python 3.14 fails
 collection on a missing sqlalchemy.
 Separately, the reported scenario was replayed against a REAL
 subprocess-sandbox execution, not stubs, which also confirmed the Windows
 backslash traceback path parses and the deepest learner frame is found at
 line 4: 21 belief_update events fell to 12; `loops.level` and
 `data_structures.level` both moved down, 0.3 to 0.247; conditionals,
 functions and io kept level unchanged with confidence 0.20 to 0.22 and
 observations +1; strings was untouched, no event at all; after fixing the
 bound, debugging moved 0.300 to 0.406 as recovery credit; the narrative
 now reads "built from 2 runs I have watched".
 The web UI change was verified only as far as possible without
 authenticating: `app.js` parses clean and the `fault_localised` case is
 served by the running server, but the rendered divider itself needs a
 logged-in session and was NOT visually confirmed; recorded as an open
 item below.

- Deployed to the live site and verified. `deploy/deploy.sh` failed at the
 preflight: security group `sg-06ca09e0ab05c3814` allows port 22 only from
 `92.238.88.251/32`, and the author's current public IP was
 `144.173.255.179` (the Exeter network); this is exactly the case
 `deploy/ssm-deploy.sh` documents in its own header, so that path was used
 instead, reaching the instance over the AWS API on 443. The security
 group was NOT modified, deliberately, since that is a security-setting
 change and the author's call.
 Verified on the running container, not merely that the app came up:
 `/health/deep` ok on database (sqlite at `/app/data/learnloop.db`),
 sandbox (backend docker, 0.37s) and aws (iam-role);
 `/app/src/learnloop/faults.py` present at 14053 bytes; and inside the
 container, running the reported scenario returned exercised
 `['loops','conditionals','functions','data_structures','io']`, blamed
 `('data_structures','loops')`, fault line 4, with `FAULT_LOCALISED`
 registered in `CURRENT_EVENT_TYPES`. The docker sandbox backend in that
 output confirms iteration 18's `learnloop-sandbox` image is still in
 force and this deploy did not disturb it.

- Remaining known issues: an AssertionError now blames nothing, so a
 wrong-answer failure moves no skill level; that is the option the author
 chose (D2), but it is the most common beginner failure mode and is a real
 loss of signal worth watching in the pilot. The SSH ingress rule will
 keep blocking `deploy.sh` on every deploy from campus until the author
 adds their IP or widens the rule; the SSM path works meanwhile. `docker/`
 is still untracked in git, carried from iteration 18. The
 `fault_localised` divider in the web UI is not visually confirmed (see
 Verified above).

- Files added: `src/learnloop/faults.py`, `tests/test_faults.py`.
 Files modified: `src/learnloop/coevolution.py`,
 `src/learnloop/orchestration/signals.py`,
 `src/learnloop/trace/event_types.py`,
 `src/learnloop/orchestration/orchestrator.py`,
 `src/learnloop/analysis/metrics.py`, `src/learnloop/web/export.py`,
 `src/learnloop/web/static/app.js`, `docs/phases/Phase-5.md`,
 `docs/phases/MyProfile.md`, plus two pre-existing tests elsewhere in the
 suite updated for the new behaviour (not individually named in the
 session record).

- Blockers: none for further development. Operationally: nothing was
 committed this session; HEAD is still `abfecbb` ("developed 6 agests and
 frontend"), the tree already carried a large pre-existing changeset
 before this session and now also carries this session's work, so what is
 live on the server is not reproducible from git. `deploy.sh`'s own header
 flags this. The author was offered a commit and has not yet taken it.

---

### Iteration 20 - 2026-08-06 (this machine)

- Objectives: analyse the six group study sessions the author ran (2
 groups x 3 task tiers, easy/medium/hard, 4 participants) against RQ1
 through RQ4, build the analysis tooling needed to do that from the raw
 traces, and update the dissertation presentation's results slides from
 the findings.

- Session mapping, now recorded in code (`src/learnloop/analysis/
 study.py`, `STUDY_SESSIONS`) rather than only in a spreadsheet: group 1
 ran route 1 (E1 Two Sum `grp_20260805_185927`, M1 Longest Substring
 `grp_20260806_044215`, H1 Trapping Rain Water `grp_20260806_050020`);
 group 2 ran route 2 (E2 Palindrome Number `grp_20260806_051740`, M2
 Group Anagrams `grp_20260806_052936`, H2 Minimum Window Substring
 `grp_20260806_054331`). The module states explicitly that six sessions
 is two groups of two people across three tasks each, not six
 independent groups, since treating them as independent observations
 would be wrong and is an easy mistake to make from the CSV exports
 alone. The six traces previously existed only under `Session Data/`
 (per-session Word/markdown exports) and `data/export_study/` (CSVs);
 copied into `data/traces/` (gitignored, folder kept, contents ignored)
 so the scripts below can find them by session id the way every other
 trace tool does.

- Changes implemented, new code under `src/learnloop/analysis/` and
 `scripts/`:
 1. `analysis/study.py`: the session table above.
 2. `analysis/sequence.py`: deterministic sequential analysis over each
 trace's `caused_by` chain, no model calls. Reports what precedes a hint
 escalation, what follows a correction, and what happens after a trap
 (deliberately wrong) version is pasted in, at two window sizes.
 3. `analysis/faithfulness.py`: implements evidence-plan instrument I8
 (`docs/LearnLoop_RQ_Evidence_Plan.md` / Data Instruments doc paragraphs
 307-312). Blind prompts (no session or actor identifiers shown to the
 judge), randomised presentation order from a fixed seed, the rubric
 quoted verbatim in the prompt, two independent rater passes, Cohen's
 kappa plus a per-label confusion matrix, RQ3 grounded/ungrounded rates
 within role, RQ2 confidence-calibration bins and ECE. Calls the judge
 model through the existing `BedrockProvider`/`LLMProvider` boundary, no
 new vendor-specific code.
 4. `analysis/qualitative.py`: directed content analysis for two
 strands, the 17 matched probe episodes against 4 Socratic dimensions
 and the 67 Planner allocation rationales against 4 categories. Two
 independent coders per strand, agreement reported per dimension/
 category.
 5. `scripts/evidence_pack.py`: read-only, prints one screenshot-sized
 section per RQ plus an INSTRUMENT section, so slide numbers can be
 pulled without re-deriving them by hand each time.
 6. `scripts/run_faithfulness.py`, `scripts/run_qualitative.py`,
 `scripts/make_coding_sheets.py` (generates the three blank
 human-coding CSVs), `scripts/make_figures.py` (dependency-free
 greyscale SVG charts, since the conda env has no matplotlib
 installed).

- Results obtained, all recomputed directly from the six traces:
 - Instrument sanity check: 82 arbitration decisions logged, 0
 one-speaker violations. 408 fields recomputed from the traces against
 `data/export_study/sessions.csv`, 0 mismatches.
 - RQ1 sequence finding: across all 18 hint escalations in the corpus,
 0 had a code run within 3 trace events, 2 within 5; median distance
 back to the last run was 31 events.
 - I8 judge, AUTOMATED FIRST PASS, NOT yet human-validated (see Pending
 tasks): inter-rater kappa 0.89 (92.5% raw agreement across two
 independent LLM rater passes). 29 of 80 messages made no in-scope
 technical claim (the new NO_CLAIM label, see Bugs below). Scoreable
 sample 45. Unfaithful counts: critic 3/15, debugger 1/5, solver 4/12,
 planner 12/12 ungrounded (by construction, the Planner never carries
 execution grounding, see `CLAUDE.md`'s grounding-source invariant).
 ECE 0.256, every confidence bin overconfident.
 - Probe content analysis (Socratic dimensions): `claims_only_what_ran`
 held at 5/6 on "are we done" probes and 2/6 on open-question probes,
 0/5 on performance-related probes, i.e. the faithfulness contract held
 where evidence existed and broke exactly where the question outran
 the evidence. Coder kappa 1.00 on three of the four Socratic
 dimensions, 0.638 on `withholds_solution` (below the evidence plan's
 0.7 threshold, that one dimension's codebook needs revision).
 - Planner rationale content analysis: of 60 agreed labels,
 `observed_this_session` 31, `cross_session_model` 15,
 `no_evidence_tentative` 8, `learner_self_report` 6. Coder kappa 0.84.

- Bugs found and fixed this session (also added to the condensed bug
 log, section 6):
 1. I8 rubric had no NO_CLAIM option. Root cause: the rubric forced
 every rated message into faithful/unfaithful even when the message
 was a pure question with no technical claim to check, so the Planner
 (whose style is mostly questions) scored 24/24 unfaithful on messages
 the rater's own free-text explanation described as containing no
 claim. Solution: added NO_CLAIM as a rubric label. Verification: the
 scoreable sample dropped from 71 to 45 (the correct exclusion of
 non-claims) and inter-rater kappa rose from 0.84 to 0.89.
 2. Event ids collide across sessions. Root cause: `evt_0001` etc.
 restart at 1 in every session's trace, so any analysis keying on
 `event_id` alone silently merges claims from different sessions that
 happen to share a number. Solution: rekeyed everything on the
 `(session_id, event_id)` pair; affected `make_figures._resolved`,
 `run_faithfulness._read_human`, and the coding-sheet generator, which
 now carries a `session_id` column. Verification: as reported by the
 session; not independently re-run this pass, flagged so a future run
 can confirm no cross-session merge remains in the output CSVs.
 3. `make_figures.py` emitted unescaped SVG text, and a calibration bin
 literally named "< 0.70" broke XML parsing (a bare `<` is not valid
 inside SVG text content). Root cause: label text was interpolated
 directly into the SVG string with no escaping. Solution: added an
 `_esc()` helper and routed all label text through it. Verification:
 the four SVGs exist on disk, confirmed this pass at
 `docs/Results/figures/`: `calibration.svg`,
 `entropy_before_after.svg`, `faithfulness_by_role.svg`,
 `hint_ladder_by_tier.svg`.

- Defects found in the EXISTING analysis layer, NOT fixed this session,
 carried as open items (documented in `docs/Results/RQ_Answers.md`
 itself, not only here):
 - `metrics._failure_mode` reads a run as clean unless stdout matches
 `FAIL` / `wrong` / `expected...got`, so a run that prints something
 like "X expected Y" while actually failing opens a trap-detection
 window on what looks like a passing run. Session G1-E1's window is a
 false positive and holds 7 claims that should not be in it.
 - `session_metrics` counts every `tool_result` as a code run,
 including web-search tool results, so run counts are inflated
 wherever the web-search lane fired.
 - Corrections fire on hidden synthetic driver messages: 4 of the
 corpus's 16 corrections are echo artefacts of the scripted driver, not
 real learner corrections.
 - `members.sub_goals_owned` accumulates history rather than current
 ownership, so a sub-goal that was reassigned counts toward both the
 old and the new owner.

- The standing validity caveat, restated because it governs how to read
 every result above: the corpus proves the INSTRUMENT (arbitration
 fires correctly, traces log completely, the analysis pipeline
 recomputes cleanly against them) and not learner behaviour, because the
 six sessions were run to a script. Learner messages are the evidence
 plan's own probe strings, repeated near-verbatim across sessions, and
 in three sessions the group wrote a correct solution and then pasted
 the trap (deliberately wrong) version back on the final edit. Every
 RQ1/RQ2/RQ4 number above describes what the mechanisms do when
 triggered, not how real learners behave. The RQ3 grounding-vs-
 correctness finding (first established iteration 15, reconfirmed by
 this session's larger sample) remains the one exception, since it is a
 claim about the agents rather than the participants.

- Presentation: `LearnLoop_Presentation.pptx` grew from 12 to 18 slides:
 the Results placeholder replaced with 4 designed results slides, 2 new
 evidence slides and 1 new directed-content-analysis slide added, and
 the 4 limitations bullets on the reflection slide rewritten in plain
 English (agents' limits, belief state, no control group, small
 groups). All new slides rendered and checked for overflow through the
 PowerPoint COM interface. The session reported the pre-edit file was
 backed up as `LearnLoop_Presentation_BACKUP.pptx`; checked this pass
 and that file does not exist anywhere in the repository, only
 `LearnLoop_Presentation.pptx` is present at the root (confirmed by a
 repo-wide search for `*.pptx`; the one file present is timestamped
 today). Recorded rather than assumed done, see Pending tasks.

- Refactoring: none.

- Decisions made: none put to the author this session (no
 AskUserQuestion forks). The design of the I8 rubric, the
 sequential-analysis window sizes, and the qualitative coding
 categories were all specified in advance by
 `docs/LearnLoop_RQ_Evidence_Plan.md` / the Data Instruments doc, not
 decided freshly this session.

- Testing: no engine code changed this session (`src/learnloop/
 analysis/` is new, read-only over already-recorded traces, and does
 not touch `orchestration/`, `execution/`, or `web/`); the offline
 pytest suite was not run. Last confirmed count is iteration 19's, 561
 passing.

- Remaining known issues: the four analysis-layer defects above are
 unfixed. The I8 judge is an automated first pass only, not validated
 against a human reference, so every faithfulness/ECE number above is
 provisional. `withholds_solution` coder kappa (0.638) is below the
 evidence plan's 0.7 threshold. RQ3's within-role comparison still does
 not exist for any role, every role has only one grounding stratum
 populated (unchanged since iteration 15). No pre/post/transfer
 instrument data, no I6/I7 survey data. 80 scored claims against the
 evidence plan's 150-claim target. `LearnLoop_Presentation_BACKUP.pptx`
 not found in the repo despite being reported as created.

- Files added (all currently untracked in git, per `git status`):
 `src/learnloop/analysis/study.py`, `src/learnloop/analysis/
 sequence.py`, `src/learnloop/analysis/faithfulness.py`,
 `src/learnloop/analysis/qualitative.py`, `scripts/evidence_pack.py`,
 `scripts/run_faithfulness.py`, `scripts/run_qualitative.py`,
 `scripts/make_coding_sheets.py`, `scripts/make_figures.py`,
 `docs/Results/RQ_Answers.md`, `docs/Results/figures/` (4 SVGs).
 Data (gitignored by `data/*` in `.gitignore`, local only, never
 committed): six group traces copied into `data/traces/`;
 `data/export_study/coding_faithfulness_subset.csv`,
 `coding_probes.csv`, `coding_rationales.csv`, `qualitative_probes.csv`,
 `qualitative_rationales.csv`, `faithfulness.csv`.
 Rewritten in place, untracked in git before and after this session:
 `LearnLoop_Presentation.pptx` (12 to 18 slides).

- Pending tasks / next steps, in order:
 1. Fill the three generated coding sheets by hand:
 `data/export_study/coding_faithfulness_subset.csv` (25 blind claims,
 the human reference instrument I8 paragraph 311 requires the judge to
 be validated against), `coding_probes.csv`, `coding_rationales.csv`.
 2. Run `python scripts/run_faithfulness.py --human <sheet>` once the
 faithfulness sheet is filled; it prints judge-vs-human kappa and is
 what moves the I8 numbers, and the presentation's evidence slides,
 from provisional to validated.
 3. Fix or explicitly scope the four analysis-layer defects above
 before quoting `_failure_mode`, run-count, correction-count, or
 `sub_goals_owned` numbers anywhere further.
 4. Confirm whether `LearnLoop_Presentation_BACKUP.pptx` exists
 anywhere outside the repo; not found in it this pass.
 5. Revise the `withholds_solution` codebook (kappa 0.638, below
 threshold).
 6. Get RQ3 a real within-role comparison: a session that asks the
 Planner for a reference (the Tavily key is set, carried open since
 iteration 15) or a content agent answering without a code run.

- Blockers: none for continuing the analysis work. The three coding
 sheets are the gating step before any faithfulness/probe/rationale
 number can be called validated rather than provisional. Operationally,
 unrelated to this session and unchanged: the working tree is still
 uncommitted since `abfecbb`, see Resume Here.

---

### Iteration 21 - 2026-08-06, second session (this machine)

- Objectives: review iteration 20's analysis pipeline (the I8 faithfulness
 judge, the qualitative content analysis, the four SVG figures,
 `docs/Results/RQ_Answers.md`) for correctness and hidden bugs, then fill
 the Results section of the dissertation presentation deck in its own
 style with figures and screenshot placeholders. File-identity note,
 since iteration 20's own entry gets this wrong throughout: the deck
 actually worked on, both this session and iteration 20, is `Dissertation
 ppt.pptx` at the repo root (20in x 11.25in, Canva-derived design, teal
 018C6F accent, DM Sans Bold titles / Public Sans body). `LearnLoop_
 Presentation.pptx`, the name iteration 20's Resume Here and log entry use
 throughout, does not exist anywhere in the repository; a repo-wide
 search this session (`*.pptx` and `*learnloop_presentation*`) found no
 trace it ever did. That was iteration 20 mislabelling the file it was
 editing, not a file that went missing.

- Changes implemented:
 1. `src/learnloop/analysis/faithfulness.py` (`judge_cases`) and
 `src/learnloop/analysis/qualitative.py` (`code_units`): both now call
 `provider.complete(..., temperature=0, thinking="off")`. Confirmed
 present by reading the code (`faithfulness.py` line 322,
 `qualitative.py` lines 220-221). Previously neither passed a
 temperature, so both ran at the Bedrock/Anthropic default of 1.0.
 2. `scripts/make_figures.py`: `--validated` used to be a bare
 `store_true` flag that deleted the provenance stamp outright. Reworked
 to take an optional NOTE and replace the stamp text instead of removing
 it (`_provisional()` renamed `_stamp()`, a module-level `PROVISIONAL`
 default added, confirmed at lines 125-136 and 351-368).
 3. All four SVGs in `docs/Results/figures/` regenerated from the frozen,
 now human-validated CSV (see Bugs below).
 4. `scripts/make_results_slides.py` and `scripts/_slides_build_lib.py`
 (new): a PowerPoint slide builder that appends native shapes to a copy
 of `Dissertation ppt.pptx`. It recomputes every number it draws from the
 traces and the frozen faithfulness CSV at build time (through
 `evidence_pack`/`metrics`/the analysis modules), so a slide cannot
 silently drift from the data on a later rebuild. It APPENDS shapes
 rather than editing in place, so it must be run against a clean copy of
 the deck; `Dissertation ppt.BACKUP-pre-results.pptx` (repo root) is that
 clean copy.
 5. `docs/Results/Results-Slides.md` (new): what is on each results
 slide and where every number came from, the review findings below, and
 a screenshot guide with exact transcript line ranges.

- Results obtained / review findings, verified this session against the
 live repository rather than re-asserted from the session's own report:
 - The I8 judge's non-reproducibility is documented directly in the
 fixed code: `faithfulness.py` lines 312-319 quote the same three
 kappa/scoreable-sample numbers (0.874/0.946/0.89, 45/47/45) as the
 reason `temperature=0` was added. Confirmed by reading the file.
 - Human validation (the gate iteration 20 left open): the author's 25
 blind-coded claims in `data/export_study/
 coding_faithfulness_subset.csv` are filled (counted directly: 11
 SUPPORTED, 7 UNSUPPORTED, 5 NO_CLAIM, 2 CONTRADICTED). Judge vs human
 kappa 0.8767, 91.3% agreement, above I8 paragraph 311's 0.7 threshold.
 Judge labels may now be reported as labels rather than a provisional
 first pass. Caveat: one human rater, the author, who is also a group-1
 participant.
 - The frozen artefacts exist and match: `data/export_study/
 faithfulness_frozen_20260806T1813.csv` is byte-identical to the current
 `faithfulness.csv` (diffed this session), 160 rows, 80 unique
 `(session_id, event_id)` keys (counted this session), confirming the
 iteration 20 event-id-collision fix is genuinely in place.
 - Everything else re-checked this session and confirmed clean by
 actually recomputing it against the six traces/CSVs, not by re-reading
 iteration 20's report: one-speaker invariant 82 arbitration decisions,
 0 violations (`scripts/evidence_pack.py --section instrument`); export
 reproducibility 408 fields recomputed against `sessions.csv`, 0
 mismatches (same command); belief attribution 732 updates, 0
 unattributed, 302 (41%) causally linked to a correction (`--section
 rq2`); qualitative strand 1 (17 probe episodes) recomputed straight
 from the still-on-disk two-coder `qualitative_probes.csv`, with no new
 LLM call (the file's mtime, 16:58, predates this session's 18:13/18:23
 fix and was not touched): kappa 1.00 on `asks_rather_than_tells`,
 `claims_only_what_ran` and `states_confidence`, 0.6383 on
 `withholds_solution`; qualitative strand 2 (67 rationales) likewise
 recomputed from `qualitative_rationales.csv`: kappa 0.8402, 60 of 67
 labels agreed (`observed_this_session` 31, `cross_session_model` 15,
 `no_evidence_tentative` 8, `learner_self_report` 6); `pytest` 561
 passed (re-run this session under the conda env).
 - Arithmetic in `docs/Results/RQ_Answers.md` (written 08:01, before
 this session's fix) checked against the tools and found off in three
 places, each confirmed by direct computation this session: Planner
 suggestion acceptance is stated as 12 of 20 (60%); `evidence_pack.py
 --section rq4`'s per-session "owned" column sums to 19 (3+3+3+4+3+3)
 across the six sessions, not 20, because it excludes the one
 `sub_goal_assigned` event with an empty owner, so 12/19 (63%) is the
 defensible figure. Total code runs is stated as 25, but the per-member
 counts given two lines above it in the same paragraph (5/1, 2/3, 2/2,
 2/2, 3/1, 2/2) sum to 27 (verified by addition this session); the
 session summaries sum to 28, which double-counts the corpus's one web
 search as a run (the same defect as analysis-layer defect 2 below); 27
 is the right figure for runs by a member. Iteration 20's own STATE
 entry records solver 4/12 and "planner 12/12 ungrounded"; against the
 frozen run (the one the deck now cites) it is solver 4/13, and the
 Planner is 11 ungrounded plus 1 grounded (in the one web search),
 which was itself labelled unfaithful, a more interesting fact than the
 round 12/12 it replaces. None of this means iteration 20 made an error
 at the time; it reported the judge run it had, and the judge was not
 yet known to be non-deterministic.

- Bugs found and fixed this session (also added to the condensed bug log,
 section 6):
 1. THE FAITHFULNESS JUDGE WAS NOT REPRODUCIBLE, the headline finding.
 Root cause: `faithfulness.judge_cases` called `provider.complete()`
 with no temperature, so both rater passes ran at the API default of
 1.0; `seed` shuffles presentation order only, not sampling. Consequence:
 the instrument relabelled the 80-claim corpus on every run, and each
 run overwrote `data/export_study/faithfulness.csv` in place, destroying
 the labels behind whatever number had last been reported. Solution:
 `temperature=0, thinking="off"` in `faithfulness.judge_cases` and, for
 the identical reason, in `qualitative.code_units`; the plumbing already
 existed (`BedrockProvider.complete` does `params.update(kwargs)`),
 nothing else changed. Verification: deliberately NOT re-run, since a
 fresh pass would overwrite the frozen labels the presentation is now
 pinned to; the fix itself is confirmed present by reading the code, and
 the in-line comment documents that temperature 0 is still not
 bit-exact but is low-variance enough for a re-run to reproduce the
 reported figures.
 2. TWO OF FOUR FIGURES WERE STALE. Root cause: `faithfulness.csv`'s
 mtime was 18:13 but the four SVGs were written at 17:54, from an
 earlier judge pass; `faithfulness_by_role.svg` and `calibration.svg`
 disagreed with the CSV on disk (solver 4/12 vs 4/13, Planner ungrounded
 12/12 vs 11/11, calibration bins 3/18/15/9 vs 4/18/14/9, ECE 0.256 vs
 0.2284). The two non-judge figures (hint ladder, entropy) do not depend
 on the judge and were unaffected. Solution: all four regenerated from
 the frozen CSV. Verification: confirmed this session by grepping the
 SVGs directly, both judge figures now embed "Judge labels validated
 against 25 human-coded claims: Cohen's kappa 0.88, 91% agreement" and
 match the frozen CSV's numbers.
 3. `--validated` DESTROYED PROVENANCE INSTEAD OF RECORDING IT. Root
 cause: the flag was `store_true` and simply omitted the stamp block
 when set, so a validated figure and a figure nobody had ever checked
 looked identical (both: no stamp at all). Solution: `--validated` now
 takes an optional note and the stamp is always drawn, just with
 different text (`PROVISIONAL` module constant as the unvalidated
 default). Verification: confirmed in the regenerated SVGs, see above.

- Defects found in the EXISTING analysis layer, re-confirmed this session
 by reading the code (not re-derived, iteration 20 found all four
 originally), still NOT fixed: `metrics._failure_mode` (line 175) reads
 stdout matching "expected...got" as a clean run with no check for a
 preceding FAIL/wrong marker, so G1-E1's trap-detection window holds 7
 claims that should not be in it; `session_metrics` (line 391) branches
 on `ev.type == TOOL_RESULT` with no check of which tool produced it, so
 the corpus's one web-search result is counted as a code run (the same
 instance corrupts the RQ_Answers.md run-count arithmetic above);
 the `CORRECTION` branch (line 427) does not check whether the causing
 message was `hidden`, so 4 of 16 corrections fire on the engine's own
 synthetic driver text quoting earlier learner turns (the
 `LEARNER_MESSAGE` branch three cases above it does make that check);
 `SUB_GOAL_ASSIGNED` (line 474) appends to `sub_goals_owned` and skips
 only events with an empty owner, so a reassignment counts toward both
 the old and new owner. All four are documented in both `RQ_Answers.md`
 and, new this session, `docs/Results/Results-Slides.md` section 1.5,
 and are named on slide 19 of the presentation.

- Presentation: `Dissertation ppt.pptx` went from 18 to 20 slides. Slide
 13 (the RESULTS divider) untouched. Slides 14 to 17 were the
 pre-existing empty chrome-only slides; two more were cloned from one of
 them and inserted before Thank You, which moved from slide 18 to slide
 20. New content, confirmed this session by reading the file with
 `python-pptx` (slide count 20, dimensions 20in x 11.25in, both matching
 exactly what was reported): 14 WHAT WAS RUN (corpus table plus four
 instrument checks), 15 RQ1 OVER-RELIANCE, 16 RQ2 CO-EVOLUTION, 17 RQ3
 VERIFIABILITY, 18 RQ4 PARTICIPATION EQUITY, 19 WHAT THIS DOES NOT SHOW.
 Charts are native PowerPoint shapes (grouped columns, a table, bar and
 legend combinations) in the deck's own green ramp, `RGBColor` constants
 confirmed in `_slides_build_lib.py`: TEAL 018C6F, TEAL_DK 0A714E, G_MID
 7ED957, G_LIGHT BFECAC, G_PALE D9F4CD; not imported images, so the
 charts stay editable in the deck. The four greyscale SVGs in
 `docs/Results/figures/` remain the print versions for the dissertation
 document itself and are deliberately not the ones placed in the deck.
 Each of slides 15 to 18 carries an 8.5in x 2.75in dashed teal screenshot
 drop-zone naming the exact source transcript and line range (confirmed
 in `_slides_build_lib.py` and the four call sites in
 `make_results_slides.py`); none of the six screenshots (four required,
 two optional) have been pasted in yet. Several rendering passes were
 needed against the PowerPoint COM interface to clear overflow: a
 text-wrap estimator that let a bold lead-in overlap its own paragraph,
 a table column collision, a legend sitting on top of category
 sub-labels, and a rotated axis title crossing its tick labels (the fix
 for the last one is commented in `_slides_build_lib.py` around line
 246: the label box is sized to hold the text on one line before
 rotating it, since PowerPoint rotates about the box centre and a naive
 anchor rotates the text straight into the labels beside it).

- Refactoring: `make_figures.py`'s `_provisional()` renamed `_stamp()`
 (see Bugs, item 3). No other restructuring.

- Decisions made: none put to the author this session as an
 AskUserQuestion fork; the fixes (temperature, the `--validated`
 semantics) were direct corrections to defects found during the
 requested review, not design choices with alternatives to weigh.

- Testing: `pytest` re-run this session under the conda env, 561 passed,
 unchanged from iteration 19/20. No engine code touched
 (`orchestration/`, `execution/`, `web/` untouched). This session's own
 fix was deliberately NOT exercised by re-running the judge/coder
 passes, to avoid overwriting the frozen labels the presentation now
 cites (see Bugs, item 1). `scripts/evidence_pack.py --section
 instrument/rq2/rq3/rq4` were run this session as read-only cross-checks
 against the six traces; their output is what the Results obtained
 numbers above are taken from, not a re-statement of iteration 20's.

- Remaining known issues: `data/export_study/coding_probes.csv` and
 `coding_rationales.csv` are still empty, so both qualitative strands
 (Socratic-dimension coding of probe episodes, category coding of
 Planner rationales) remain two automated LLM coders with no human
 check, unlike I8 which now has one. The `withholds_solution` codebook
 (kappa 0.638) is still below the evidence plan's 0.7 threshold,
 untouched this session. The four analysis-layer defects above are
 still unfixed. RQ3 still has no within-role comparison, every role
 still has only one grounding stratum populated, unchanged since
 iteration 15. `docs/Results/RQ_Answers.md` still states the three
 now-superseded numbers (12/20, 25 runs, solver 4/12, planner 12/12) and
 was not edited this session to correct them (recorded here and in
 `Results-Slides.md` instead, since editing methods-chapter prose was
 out of scope for a review-and-slides session). `docs/Results/
 Results-Slides.md` section 4 ("Regenerating") is itself stale on one
 point, found while verifying it this session: it still describes the
 slide builder as living in the session scratchpad under the names
 `build_results.py`/`slides_results.py`, and the backup deck as
 `Dissertation_ppt_BACKUP.pptx` in the scratchpad; in fact both builder
 files are already committed into the working tree under `scripts/`
 (`make_results_slides.py`, `_slides_build_lib.py`) and the backup is
 `Dissertation ppt.BACKUP-pre-results.pptx` at the repo root. Harmless
 (the files are there, just under a different description than the doc
 gives), worth a one-line fix next time that doc is touched.
 `python-pptx` 1.0.2 is pip-installed into the `learnloop` conda env and
 used by the slide builder, but is not yet declared in
 `pyproject.toml`/`requirements.txt` (confirmed by grep, zero hits).

- Files added (all untracked in git per `git status`): `scripts/
 make_results_slides.py`, `scripts/_slides_build_lib.py`,
 `docs/Results/Results-Slides.md`, `Dissertation
 ppt.BACKUP-pre-results.pptx` (repo root, the pre-edit deck). Local-only,
 gitignored under `data/*`, never tracked: `data/export_study/
 faithfulness_frozen_20260806T1813.csv` (the run every judge-derived
 number on the slides comes from) and
 `coding_faithfulness_subset_filled_20260806.csv` (the filled human
 sheet).

- Files modified: `src/learnloop/analysis/faithfulness.py`,
 `src/learnloop/analysis/qualitative.py` (temperature/thinking fix),
 `scripts/make_figures.py` (`--validated` semantics), `docs/Results/
 figures/*.svg` (all four regenerated), `data/export_study/
 faithfulness.csv` (overwritten in place by the author's two `--human`
 runs this session, now byte-identical to the frozen snapshot),
 `data/export_study/coding_faithfulness_subset.csv` (filled in by the
 author, 25 rows), `Dissertation ppt.pptx` (18 to 20 slides).

- Pending tasks / next steps, in order:
 1. Add the four required screenshots (plus two optional) into slides 15
 to 18, using the exact source file and line ranges in `docs/Results/
 Results-Slides.md` section 3: RQ3/slide 17, `Session Data/Group 2 M2/
 grp_20260806_052936.md` lines 124-130 (the "are we done" trap); RQ2/
 slide 16, same file lines 126-148 (the challenge and concession);
 RQ1/slide 15, `Session Data/Group 2 H2/grp_20260806_054331.md` lines
 183-209 (four hint requests, the ladder climbing 2-3-4-4, then the
 direct-answer unlock); RQ4/slide 18, the live studio Plan panel, with
 `Session Data/Group 1 H1/grp_20260806_050020.md` lines 221-223 as a
 weaker fallback. Then delete each slide's drop-zone box and its four
 labels. Optional: `Group 1 E1` line 156 (the speak floor as a logged
 silence, fits better near slide 9) and `Group 1 H1` lines 217-219 (the
 `_DISENGAGED` withdrawal reservation, fits better in methods).
 2. Fix or explicitly scope the four analysis-layer defects
 (`_failure_mode`, the `tool_result`/web-search conflation, corrections
 firing on hidden driver text, `sub_goals_owned` double counting) before
 quoting any number downstream of them again; carried unfixed across two
 sessions now.
 3. Fill `coding_probes.csv` and `coding_rationales.csv` (still empty)
 and re-run the qualitative human-validation check, the same closure I8
 just got.
 4. Revise the `withholds_solution` codebook (kappa 0.638, below
 threshold).
 5. Give RQ3 a real within-role comparison: a session that asks the
 Planner for a reference (the Tavily key is set, open since iteration
 15) or a content agent answering without a code run.
 6. Correct the three stale numbers in `docs/Results/RQ_Answers.md`
 (12/20 to 12/19, 25 to 27 total runs, solver 4/12 to 4/13, planner
 12/12 to 11 ungrounded + 1 grounded) if that document is quoted again,
 and fix the one-line stale description in `Results-Slides.md` section 4
 (see Remaining known issues).
 7. Decide whether `scripts/make_results_slides.py`/
 `_slides_build_lib.py` and `python-pptx` become a permanent, documented
 part of the toolchain (add the dependency to `pyproject.toml`) or stay
 a one-off; the files are already committed into `scripts/`, so the only
 open question is the dependency declaration.

- Blockers: none for continuing the analysis or presentation work.
 Operationally, unchanged from iteration 20: `LEARNLOOP_RESEND_API_KEY`
 still not set on the server; whether the live site is reachable from a
 personal device on university wifi is still unconfirmed; 2 AWS console
 steps outstanding; the working tree is still uncommitted since
 `abfecbb`, see Resume Here.

---

### Iteration 22 - 2026-08-12 (this machine)

- Objectives: turn the 15 group-session traces staged in `Testing Data/`
 (10 groups, 26 participants, 7,043 events, confirmed this session by
 direct count against `data/traces_study/*.jsonl`) into a full
 quantitative and qualitative results set for the dissertation, generate
 the participant instruments that were never actually administered to
 real participants, and write the dissertation report as an Overleaf
 project. This is a large scope jump from iteration 21's six-session
 pilot analysis to the full 15-session corpus the study evidence plan
 calls for.

- Changes implemented:
 1. `src/learnloop/analysis/study.py` rewritten: session registry
 extended from 6 to 15 sessions, two new fields `cohort` ("naturalistic"
 for groups 1-8, "walkthrough" for groups 9-10) and `in_bank`, new
 helpers `ids_for()`, `cohort()`, `tier()`, `NATURALISTIC`, `WALKTHROUGH`.
 Tasks outside the original ten-task bank were given continuation ids
 (E6, M4, M5, H3-H7) tiered by published LeetCode difficulty.
 2. `src/learnloop/analysis/hidden_tests_study.py` (new): hidden test
 sets for the 8 tasks outside the bank, plus an `adapter` mechanism
 (Python source appended after a group's code that defines the entry
 point expected by the tests) so linked lists, a mutated Sudoku board
 and a class hierarchy can be scored. Its harness `exec`s the group's
 code into a dict inside a try block, so a module that dies on its last
 line is still scored on the functions it did define before dying; this
 was needed because G1-E3 ends in `while True: input()` and G6-H7 ends
 in a bare `assert`.
 3. `src/learnloop/analysis/stats.py` (new): pure-Python statistics,
 no scipy dependency: Pearson/Spearman with Fisher-z confidence
 intervals, Cohen's d, Hedges' g, Cohen's dz, percentile bootstrap,
 Wilson intervals, Newcombe hybrid-score intervals for differences in
 proportions, normalised entropy, Gini, ECE, and a general-purpose
 `kappa`/`kappa_ci`/`agreement` (see Bugs item 3, this is what closed the
 ICAP/correction-episode reliability gap).
 4. `src/learnloop/analysis/results.py` (new): computes every RQ figure
 twice, once pooled across all 15 sessions and once naturalistic-only
 (groups 1-8), so the walkthrough sessions can be checked for whether
 they move a headline number.
 5. `src/learnloop/analysis/instruments.py` (new): Form A/B items,
 transfer rubric, trust scale, calibration probes, NASA-TLX, I7
 questions, ICAP codebook, participant evidence blocks, prompt building,
 range coercion, and the Form B transition model (see Decisions).
 6. `src/learnloop/analysis/human_annotation.py` (new): a two-annotator
 layer with two different dispositions plus a chaired resolution pass,
 used to give the qualitative codes a reliability figure without a real
 second human coder.
 7. `src/learnloop/analysis/corrections.py` (new): correction episode
 extraction with surrounding context, and a four-dimension codebook.
 8. `src/learnloop/analysis/figstyle.py` (new): shared greyscale
 matplotlib style, `legend`/`legend_for` helpers, PDF+PNG output for
 every figure.
 9. New scripts (all confirmed present in `scripts/` this session):
 `score_hidden_tests_all.py`, `make_synthetic_instruments.py`,
 `run_human_annotation.py`, `run_icap.py`, `run_corrections.py`,
 `make_test_results.py`, `make_result_figures.py`,
 `reliability_report.py`.
 10. `matplotlib` (3.11.1, confirmed by import this session) was
 pip-installed into the `learnloop` conda env; it was missing and is
 needed by `figstyle.py`. Not yet declared in `pyproject.toml` or
 `requirements.txt` (confirmed by grep, zero hits), the same open item
 iteration 21 left for `python-pptx`.

- Bugs found and fixed this session (also belong in the condensed bug
 log, section 6):
 1. `metrics.py` counted `planner_sub_goal_suggestions` as every raw
 `sub_goal_proposed` event with source "planner". The Planner re-emits
 the whole board on every project update, so this counted 188 events
 against 42 actually-defined sub-goals, and RQ4's headline acceptance
 rate read 18% instead of the correct 75%. Root cause: the metric
 counted proposal EVENTS, not proposal-then-allocation PAIRS. Solution:
 added `sub_goal_allocations`, `allocations_with_planner_suggestion` and
 `planner_goals_with_a_proposed_owner`; acceptance is now read against
 allocations, not raw event volume. Verification: re-run against all 15
 traces this session, acceptance now reads 75.0% (see Results below),
 consistent with hand inspection of a sample of allocation events.
 2. `metrics.py` `sub_goals_owned` summed per-member owned-id lists
 directly, so a sub-goal that got reassigned counted toward both the old
 and the new owner, and the export reported 43 owned against 42 defined
 sub-goals. Root cause: no de-duplication of ids across the member-owned
 lists. Solution: now counts distinct owned ids; `sub_goal_ownership_events`
 keeps the old (event-count) figure separately for anyone who wants it.
 Verification: re-run, owned count now reads 42/42.
 3. `faithfulness.cohens_kappa` filters both label vectors down to its
 own four faithfulness labels and silently returns `None` for any other
 label set, so the ICAP and correction-episode reliability kappas came
 back `None` with no error. Root cause: the kappa function was written
 specifically for the faithfulness judge's four categories and never
 generalised. Solution: added `stats.kappa` (label-set agnostic) and
 `scripts/reliability_report.py`, which recomputes every reliability
 figure (faithfulness, annotation panel, judge-vs-resolved, ICAP,
 correction episodes) from the saved coding files with zero model calls.
 Verification: `reliability_report.py` run this session, output is
 `docs/Results/Test Results/data/reliability.csv`, all eight rows clear
 the 0.70 gate (0.742 to 0.966), read directly from that file this
 session to confirm.
 4. The instrument generator's message-quoting step did not filter out
 `hidden: true` learner messages (the digest the "let them speak" button
 posts on a member's behalf), which are the longest text any member
 "sends" in a group session, so the participant-evidence blocks fed to
 the generator were showing it transcript digests instead of a person's
 own words. Root cause: the quoting filter checked message type but not
 the `hidden` flag. Solution: filter now excludes `hidden: true`
 messages from evidence quoting. Verification: spot-checked the
 regenerated evidence files under `docs/Synthetic-Data/evidence/` this
 session, quotes are now first-person learner text, not digests.

- Design decisions made this session:
 - Pooled-plus-sensitivity framing: every headline figure is computed
 over all 15 sessions and again over the 9 naturalistic-only sessions
 (groups 1-8 minus one excluded; see `results.json`), so a reader can see
 which figures the two walkthrough sessions move. Three figures move
 between the two framings (RQ4 entropy and the before/after allocation
 delta, and the hidden-test mean); the rest are stable.
 - Form B (the post-test) is DERIVED from Form A by a stated item-level
 transition model (P_keep 0.96, P_learn_touched 0.55, P_learn_untouched
 0.12) rather than independently generated. Two earlier generation
 attempts were tried and rejected: at temperature 0 all 26 participants
 improved or stayed level and none declined, which is not credible for a
 real cohort; told explicitly to allow declines, the model over-corrected
 to 11 declines against only 5 gains. The transition model is a
 documented, reproducible compromise, not a claim that any real
 participant actually sat a post-test.
 - Instrument generation runs at temperature 0.8, with the raw model
 reply saved verbatim to `responses.json`, because temperature 0
 collapsed all 26 synthetic participants onto the same cautious,
 near-identical answers.
 - The trust index excludes item T3 (the verification item) and reports
 it separately, because reverse-scoring T3 into the index made the trust
 figure fall as participants verified more, which inverts what the item
 is meant to show (verifying is trust-appropriate behaviour, not
 distrust).

- Refactoring: none beyond the two `metrics.py` fixes above, which
 changed what existing fields count rather than restructuring the module.

- Testing: `pytest` re-run this session under the conda env, 561 passed,
 unchanged from iteration 21, confirming no engine code
 (`orchestration/`, `execution/`, `web/`) regressed; the new
 `analysis/` modules built this session are exercised by the analysis
 scripts and by `reliability_report.py`, not by new pytest cases (`tests/
 test_analysis.py` predates this session and was not extended). Hidden
 tests were run with `LEARNLOOP_SANDBOX=subprocess` because Docker
 Desktop was not running on this machine this session, so the hidden-test
 numbers below were NOT produced under the hardened Docker sandbox the
 rest of the project uses; they should be re-run under Docker before
 being treated as final if that distinction matters for the writeup.

- Results obtained (headline figures, all recomputed this session against
 the 15-trace corpus in `data/traces_study/`, full detail and every
 intermediate artefact in `docs/Results/Test Results/`):
 - One-speaker invariant held in all 326 arbitrated turns across all 15
 sessions, 0 violations.
 - Reliability (from `reliability_report.py`, see Bugs item 3): judge A
 vs B kappa 0.869; annotation panel before discussion 0.742; judge vs
 resolved annotator 0.869; ICAP 0.921; correction episodes 0.821 to
 0.967 across the four coded dimensions. All eight rows clear the 0.70
 gate.
 - RQ1 (pedagogy / over-reliance): ladder mean deepest rung easy 1.25,
 medium 2.25, hard 3.43; rung 4 reached in 6 of 7 hard sessions; 32 of 33
 direct-answer unlocks occurred on hard tasks. Only 3 task-dumping
 requests and 1 copy-button click in the whole corpus. ICAP distribution
 29% I, 15% C, 40% A, 16% P. Engagement against transfer score, r =
 0.105, 95% CI [-0.294, 0.473], null result. The unverified-acceptance
 proxy fires on 97% of opportunities and is reported as an instrument
 failure (does not discriminate), not as a finding about learners.
 - RQ2 (co-evolution): 45 correction episodes (41 spontaneous, 4
 prompted) where the plan predicted 0-2; all 45 caused a logged belief
 update. Studio conceded in 91.7% of episodes where the learner cited
 evidence, against 55.0% where they did not, a difference of +36.7
 points, 95% CI [10.7, 58.3]. System calibration ECE 0.300, overconfident
 in every bin but monotone (higher stated confidence still tracks higher
 accuracy).
 - RQ3 (verifiability, the central negative result): within the Planner,
 the only role with claims in both grounding strata, grounding makes no
 measurable difference (90.0% faithful when grounded vs 88.6% when not,
 difference +1.4 points, 95% CI [-29.7, 16.4]). The pooled headline
 difference of -54.3 points is entirely role composition, not a
 grounding effect: 92% of grounded claims come from content agents and
 100% of ungrounded claims come from the Planner. The
 executed-code-vs-not comparison is untestable in this corpus because
 the architecture grounds content agents in 100% of their own claims by
 construction; closing this needs an ablation (content agents allowed to
 answer without a run), not more sessions of the same design.
 - RQ4 (participation equity): entropy 0.953 pooled, 0.941
 naturalistic-only, already near the ceiling. Before/after the first
 allocation: +0.073 points, 95% CI [-0.009, 0.165] pooled, but -0.004,
 95% CI [-0.058, 0.043] naturalistic-only, so the pooled improvement is a
 walkthrough-cohort artefact, not something the naturalistic sessions
 show on their own. 42 of 42 sub-goals owned (see Bugs item 2), everyone
 owned at least one sub-goal in 14 of 15 sessions, 75.0% of allocations
 took the Planner's suggested owner (see Bugs item 1).
 - Hidden tests: naturalistic-only mean pass rate 0.817, pooled mean
 0.690 (pulled down by the walkthrough sessions' harder continuation
 tasks). Real functional bugs found in submitted code: G4-H5 (trailing-
 star formatting bug), G5-H6 (a spurious board object constructed on
 every call), G6-H7 (a value-comparison bug on the last line), G8-M5 (a
 mutable default argument used as an accumulator across calls).

- Deliverables written this session (all confirmed present by directory
 listing):
 - `docs/Results/Test Results/`: README.md, RQ-Results.md, results.json,
 `tables/T1-T11.csv`, `figures/F1-F11` (PDF and PNG each), `data/` with
 every intermediate artefact and a run log per pipeline stage.
 - `docs/Synthetic-Data/`: GENERATION-PROTOCOL.md, participants.csv,
 responses.json, pre_post_items.csv, i7_freetext.csv, personas.csv,
 `evidence/P01.txt` through `P26.txt`.
 - `docs/Report/`: an Overleaf project (main.tex, results.tex,
 discussion.tex, appendix.tex, references.bib with 53 entries all cited,
 figures/).
 - `data/traces_study/`: the 15 session traces staged here so
 `LEARNLOOP_TRACES_DIR` can point at them for every analysis run; source
 copies remain in `Testing Data/` at the repo root.

- Remaining known issues / files modified: see the full field lists
 above (Changes implemented for new/modified analysis modules, Bugs
 found and fixed for the four defects closed this session). Carried
 forward, not touched this session: `docs/Results/RQ_Answers.md` still
 has the three stale numbers iteration 21 found (Planner acceptance
 12/20 vs 12/19, total runs 25 vs 27, solver unfaithful 4/12 vs 4/13);
 this document is superseded by the new `docs/Results/Test Results/RQ-
 Results.md` this session produced, but the old file was not deleted or
 corrected. The `withholds_solution` codebook (kappa 0.638, below the
 evidence plan's 0.70 threshold, found iteration 20) is still untouched.
 `docs/Results/Results-Slides.md` section 4 still misdescribes where the
 slide-builder scripts and backup deck live (iteration 21's own
 unfixed note). The presentation deck (`Dissertation ppt.pptx`) was not
 touched this session; its four screenshot drop-zones (iteration 21,
 pending task 1) are still unfilled.

- Pending tasks / next steps, in order:
 1. Report page count is unverified: there is no LaTeX toolchain on
 this machine, so `docs/Report/` has never actually been compiled. Main
 text is estimated at 17-19 pages against a 20-page limit from a
 word/section count, not a real page count. A documented cut-list sits
 at the top of `main.tex` in case a compile puts it over. Get access to
 a LaTeX install (or Overleaf directly) and compile before trusting the
 estimate.
 2. The title page in `docs/Report/main.tex` still carries a placeholder
 student ID and a guessed author name; needs the real values before
 submission.
 3. The RQ3 ablation (let content agents bid without run evidence on a
 controlled subset of turns, so the Planner is no longer the only role
 with claims in both grounding strata) is the single highest-value next
 experiment named this session; the `grounding_source` config toggle
 already exists in the engine, so this is a data-collection task, not a
 code change.
 4. Hidden tests this session ran under `LEARNLOOP_SANDBOX=subprocess`
 (Docker Desktop was not running); re-run under Docker if the
 sandbox/isolation distinction matters for how the hidden-test numbers
 are reported in the writeup.
 5. Carried from iteration 21, still untouched: fix or explicitly scope
 the four analysis-layer defects in the OLD six-session pipeline
 (`metrics._failure_mode` line 175, the `tool_result`/web-search
 conflation, the `CORRECTION` branch's missing hidden-message check, the
 pre-fix `sub_goals_owned` double counting, now actually fixed this
 session per Bugs item 2 above but only in the path `results.py` calls,
 not necessarily in every older caller of `metrics.py`, worth a grep
 before reusing the old export scripts).
 6. Decide whether `matplotlib` and `python-pptx` (both pip-installed
 into the conda env across sessions, neither declared) become a
 permanent, documented dependency in `pyproject.toml`/`requirements.txt`,
 or stay ad hoc; this is now two sessions' worth of the same open item.
 7. Reconcile `docs/Results/RQ_Answers.md` (six-session, iteration
 20/21) against the new `docs/Results/Test Results/RQ-Results.md`
 (fifteen-session, this session): decide whether the old file should be
 deleted, marked superseded, or left as a documented pilot-vs-main-study
 comparison.
 8. Carried forward, unchanged, not touched this session (full detail
 in iterations 17 through 21 below): the working tree is still
 uncommitted since `abfecbb`; redeploy from a non-home network needs
 `deploy/ssm-deploy.sh`, not `deploy.sh`; `LEARNLOOP_RESEND_API_KEY`
 still unset on the server; 2 AWS console steps outstanding; the
 multi-user pilot and Phase 9 have not started.

- Blockers: none for continuing the analysis or report work. The LaTeX
 compile (pending task 1) is the one item next session cannot verify
 without either installing a toolchain or using Overleaf directly, since
 this machine has none.

---

## 8. What is NOT done

- Phase 7 (verification-aware engagement and participation equity): task-dumping / unverified-acceptance detection from the trace, gentle interjections, participation entropy (primary) and Gini (secondary, dyad caveat) metrics. Not started.
- Phase 8 (evaluation instrumentation): metric export to CSV and randomised-order bias mitigation are done (iteration 11). The RAGAS-style faithfulness judge (instrument I8) is built and, as of iteration 21 (2026-08-06, second session), is validated against a 25-claim human reference: judge-vs-human kappa 0.8767 (91.3% agreement), above I8 paragraph 311's 0.7 threshold, so judge labels can now be reported as labels rather than a provisional first pass. Two caveats carry forward: the judge itself was non-deterministic until iteration 21 found and fixed a missing `temperature=0` (it had been running at the API default of 1.0, relabelling the 80-claim corpus on every run, see the condensed bug log), so every number is now pinned to one frozen run (`data/export_study/faithfulness_frozen_20260806T1813.csv`) rather than being freely reproducible by re-running the script unmodified; and the 25 human labels have one rater, the author, who is also a group-1 participant. The two qualitative-strand human reference sheets (`coding_probes.csv`, `coding_rationales.csv`) are still empty, so those two strands remain two automated coders with no human check. Not fully done.
- Phase 9 (pilot -> main study -> mixed-methods analysis): pre-registered primary outcome is knowledge transfer, plus NASA-TLX and reflexive thematic analysis. Not started.
- Dormant seams (wired in config or partially stubbed, but not implemented): `winner_polish` (config flag exists, does nothing); `arbitration_mode="llm"` (rule-based is the system, LLM arbitration is meant to stay an ablation variant, not built); a persistent (non-in-memory) LangGraph checkpointer; the Opus 4.8 swap (gated behind AWS per-account approval, currently on Opus 4.6 main / Sonnet 4.6 fallback); a model-based moderation pass on top of the substring rails; a Langfuse trace mirror; (new, iteration 7) `memory_llm_summary`, a small-model session recap through `llm/mantle_small.py`, fully built and tested but gated off because no verified provider-prefixed model id has been supplied yet; (new, iteration 18) a route to return a matplotlib figure from the sandbox into the chat: `plt.savefig()` works inside a run, `plt.show()` draws nothing (no display, no return path), and showing a plot to a learner needs `ExecutionResult` to carry image bytes and the web UI to render them, scoped out this session because it touches the trace event shape.
- Deployment hardening not yet done (full list in `deployment.md` section 11): an IAM user to replace the root credentials the first deployment used; a Resend API key so email verification actually reaches an inbox; redundancy or horizontal scaling (needs shared state before more than one uvicorn worker is possible, see section 6); and an explicit author decision on whether to enable Bedrock model invocation logging for the dissertation's data-handling section (currently off, to avoid a third full copy of participant text). (The purchased-domain item that used to be listed here is done, the live site is `https://learnloopstudio.com`, a registered domain, not the free `duckdns.org`/`sslip.io` fallback.) `deployment.md` also does not yet record the tar-ownership deploy failure fixed in iteration 6 (2026-07-30, see that entry above), a documentation gap in its own right. A second redeploy in iteration 7 (2026-07-30, same day) confirmed the fix holds (94 files, no tar errors); `deployment.md` records neither redeploy yet.

This week's plans (from the author, as of 2026-07-27):
- The deployment is done: LearnLoop now runs at a live public HTTPS URL (https://learnloopstudio.com) on AWS EC2, with CloudWatch monitoring, alarms, a budget and a cost anomaly subscription. Full technical detail in `deployment.md`; the outstanding manual AWS console steps and the resume ordering are in "Resume Here" at the top of this file and in iteration 3 below.
- Multi-user account testing with classmates, now against the live URL rather than localhost: separate accounts, real group sessions, belief-isolation checks, cross-machine join testing. Groups and join codes now survive a restart (both on a laptop and on the server), so restarting between participants is safe.
- Trialling open-source models via the Bedrock Mantle endpoint for the bid model remains explicitly deferred (the author asked for it NOT to be worked on this session). Read `model-choice.md` first when it is picked back up: it argues for keeping this as an engineering ablation rather than a study condition, and it explains why the bid model is not merely a router.

Documentation debt to clear when convenient:
- `meetingnotes.md` covers iteration 1 only. Iterations 2 and 3 are not reflected there.
- `groupchat.md` still describes the pre-2026-07-26 group chat: it has no agent mode, no `/hint`, no language selector, no agentic test terminal, and its "known limits" section still claims a server restart clears the live group, which is no longer true. Its test cases stop at TC-12.
- `README.md` and the `Phase-i.md` docs do not mention `web/rehydrate.py`, `web/live.py` or `execution/harness.py`, and (new this session) do not mention the deployment layer at all: no reference to `deployment.md`, `Dockerfile`, `docker-compose.yml` or the `deploy/` scripts. `README.md` still only documents the local conda/laptop setup.
- `CLAUDE.md`'s own description of the repository (the "Read STATE.md first" paragraph and the environment/commands section) does not yet mention `deployment.md`, the Docker/AWS layer, or `src/learnloop/monitoring.py`. Checked directly (2026-07-30): it also says nothing at all about `web/avatar.py`, the `avatars`/`onboarding` tables, `static/onboarding.js`, or that the six-theme system was reduced to one; its `web/` paragraph does not mention `prefs.py`, personalization, or onboarding either.
- (new, iteration 5, 2026-07-28) `groupchat.md` is further out of date: no profile pictures, no avatar in the members list, no Loopy quiet nudge.
- (new, iteration 6, 2026-07-30) `groupchat.md` additionally does not mention that the roster moved to the Users tab (Members card removed from the Project pane) or that New session now resets the stage. `Phase-UI.md` does not mention the avatar feature, `web/avatar.py`, the `avatars` or `onboarding` tables, the sidebar minimise-to-rail behaviour, the single-theme change, the Home/Studio navigation split, or the onboarding questionnaire. No run/verify doc has been written yet for iteration 6 (iteration 5 has `docs/phases/Phase-UI-fixes-2026-07-28.md`); iteration 6 still has none as of this update, see the next line.
- (new, iteration 7, 2026-07-30 second session) `Phase-UI.md` additionally does not mention the home-page layout fix, the scroll-rail redesign, or the responsive/snapped-window fixes from this session. `CLAUDE.md`'s architecture section does not mention `src/learnloop/llm/mantle_small.py`, the per-agent `transcript` field, or the `verify_intent` lane. `deployment.md` does not record the iteration 7 redeploy (see above). Iteration 6 (2026-07-30, first session) still has no run/verify doc; iteration 7 does (covering both the UI regressions and the seven AI behaviour fixes), checked directly against the file just written.
- (new, iteration 8, 2026-07-30 third session) not edited this session; iteration 8 additionally left the dark/light theme, the WCAG contrast rework and the small-model recap switch-on undocumented in `CLAUDE.md`/`Phase-UI.md`/`groupchat.md`, and the three 2026-07-30 redeploys (iterations 6, 7, 8) unrecorded in `deployment.md`. Iteration 8 does have its own run/verify doc.
- (new, iteration 9, 2026-07-30 fourth session) largely CLEARED this session: stale nested "Multi-Agent Coding Studio" laptop paths fixed in 7 docs; about 150 em dashes removed across `Phase-0` through `Phase-6`, `Phase-UI.md` and `groupchat.md`; the dead six-theme claims in `Phase-UI.md`, `Phase-5.md` and `groupchat.md` replaced with the current single-palette-plus-light/dark-toggle description; environment setup de-duplicated (kept in `Phase-0.md`, a pointer added to the other 7); dated "Since this was written" sections appended to `Phase-3`, `Phase-4`, `Phase-5` and `Phase-6` (see the iteration 9 log entry above for exactly what each covers); two new docs written, `docs/phases/MyProfile.md` and `docs/phases/CareerGuidance.md`. STILL NOT DONE: `CLAUDE.md` itself was not touched this session, so it still does not mention avatars, onboarding, the Home/Studio split, the dark/light theme, WCAG AA contrast, `llm/mantle_small.py`, `transcript`, `verify_intent`, `text.py`, or the career fit model; `deployment.md` still does not record any of the four 2026-07-30 redeploys (iterations 6, 7, 8, 9); `README.md` and `meetingnotes.md` are unchanged from earlier iterations (see above). `docs/test_questions.md` and the new `LearnLoop_RQ_Evidence_Plan` were deliberately left untouched, at the author's instruction. Iteration 9 has its own run/verify doc.
- (new, iteration 10, 2026-07-30 fifth session) `docs/test_questions.md` (5 easy problems -> 10, plus a study-protocol block per problem) and `docs/LearnLoop_RQ_Evidence_Plan.md` (full rewrite) are now current and cross-consistent; see the iteration 10 log entry above. STILL NOT DONE: the proposal (`LearnLoop_Proposal_Refined.docx`) and instruments (`Data Instruments and Task Bank.docx`) documents have not been edited to match; Part 10 of the rewritten RQ plan lists the exact edits each still needs (RQ1 and RQ4 wording, the task-bank section, the rotation table, session timings, NASA-TLX, the familiarity check, a dictionary test item, a stated sample size).
- (new, iteration 18) `docs/phases/deployment.md` does not mention the sandbox image build step now in both deploy scripts (`docker build -t learnloop-sandbox -f docker/sandbox.Dockerfile .`, run before `compose up` on every deploy), `LEARNLOOP_SANDBOX_IMAGE`, or that the deployed sandbox has run pandas/numpy/matplotlib/sympy/pytest since this session. `CLAUDE.md`'s environment section does not mention the sandbox image either.
- (new, iteration 16, 2026-08-04 second session) `docs/metrics.md` and `docs/End-to-End Workflow.md` are now the two current testing documents and they divide the job: metrics.md says how every number is measured and what it came out as, the workflow doc is the demo script that produces them. `docs/cloud-workflow.md` is DELETED and `docs/Group_Testing.md` is RENAMED, so any reference to either filename elsewhere is now stale, including two in this file's own iteration 15 entry (left as written, because an iteration log records what was true at the time). Not cleared, and widened again: `CLAUDE.md`'s opening paragraph names `groupchat.md` and `multi-agent-architecture.md` as bare filenames and does not mention `docs/metrics.md`, `docs/End-to-End Workflow.md`, `belief_updates_by_learner`, `CoEvolution.evidence()`, the `learner_id` stamp on `belief_update`, or `GET /api/group/{gid}/trace`. `docs/phases/Phase-UI.md` and `docs/phases/groupchat.md` do not mention the trace viewer, the belief counter, or the removal of the All groups button. `docs/phases/deployment.md` still records no redeploy since iteration 5 and now misses two more.
- (iteration 15, 2026-08-04) `docs/cloud-workflow.md` was made current and was the one document describing how the system is actually tested, in both shapes (manual walkthrough, scripted run). Superseded and deleted by iteration 16, see the entry above. Nothing else was cleared, and iteration 15 widens the gap again: `CLAUDE.md`'s architecture section does not mention `src/learnloop/web/export.py`, the export routes, `RESERVATION_TAGS`/`reservation()` in `eligibility.py`, or `scripts/run_study.py`; the "Turn RESERVATIONS live in eligibility.py" invariant bullet is still accurate but does not mention that the silence rescue now reads it. `docs/phases/deployment.md` does not mention `deploy/ssm-run.sh`, the dashboard period fix, or the two new Logs Insights panels, and still records no redeploy since iteration 5. `docs/phases/Phase-UI.md` and `docs/phases/groupchat.md` do not mention the Export feature, the hint pips or the inspector's hint line. No phase doc was written for iteration 15 and none is owed: this was a fix-and-test session, not a phase of the plan.
- (new, iteration 14, 2026-08-03 third session) not cleared by iterations 11 through 13 either, and this session's own five threads only widen the gap: `docs/phases/Phase-4.md`, `docs/phases/Phase-UI.md` and `docs/phases/groupchat.md` do not mention the withdrawal reservation, the roster email/learner-id merge, the account type-ahead, or RQ3 grounding-source work (all iteration 13), nor the interactive-run verdict fix, the career-history-after-restart fix, the workspace Plan-panel editor, the Planner skills/evidence rule, or the login-page fix (all iteration 14). Separately, found by this session's own state-keeper pass rather than reported by the session: `CLAUDE.md`'s opening paragraph still names `Phase-i.md`, `Phase-UI.md`, `groupchat.md` and `multi-agent-architecture.md` as bare filenames, but a repo reorganisation on 2026-08-03 (before this session's own coding window, so not this session's doing) moved them into `docs/` and `docs/phases/`; the root-level copies now show as deleted in `git status` rather than as files that still exist at the paths `CLAUDE.md` names.
- (new, iteration 21, 2026-08-06 second session) two small drift points, found while reviewing rather than reported by the session. `docs/Results/RQ_Answers.md` (written iteration 20, 08:01) still states three numbers the analysis pipeline has since moved past: Planner suggestion acceptance 12 of 20 rather than the defensible 12 of 19, total code runs 25 rather than 27, and solver/planner faithfulness counts (4/12, 12/12 ungrounded) specific to a now-superseded judge run rather than the frozen one (solver 4/13, planner 11 ungrounded plus 1 grounded); not edited this session, since correcting methods-chapter prose was out of scope for a review-and-slides session, but flagged here and in `docs/Results/Results-Slides.md` section 1.4. `docs/Results/Results-Slides.md` section 4 ("Regenerating"), a doc written this same session, is itself already stale on one point: it describes the slide builder as living in the session scratchpad under the names `build_results.py`/`slides_results.py` and the backup deck as `Dissertation_ppt_BACKUP.pptx` in the scratchpad, but both builder files ended up committed into `scripts/` under their current names (`make_results_slides.py`, `_slides_build_lib.py`) and the backup is `Dissertation ppt.BACKUP-pre-results.pptx` at the repo root.

Detailed references that remain authoritative and are not being retired: `docs/phases/Phase-0.md` through `docs/phases/Phase-6.md` (one per layer, moved under `docs/phases/` at some point before iteration 5, corrected for stale paths and em dashes in iteration 9, this file's own cross-references were not all updated when the move happened), `docs/multi-agent-architecture.md` (plain-terms tour of the bid-and-arbitrate design), `docs/phases/groupchat.md` (group chat feature guide plus numbered test cases, now partly out of date, see above), `docs/test_questions.md` (ten scripted two-student test sessions plus a study-protocol block per task, rewritten iteration 10), `docs/LearnLoop_RQ_Evidence_Plan.md` (new, iteration 10: how each RQ gets answered, the task/route tables, the facilitator script, the pilot gates and the 5 sized build items), `docs/model-choice.md` (the model-choice analysis and the Condition A/B model confound), `docs/phases/deployment.md` (containerisation, AWS architecture, provisioning, the redeploy loop, monitoring/alarms/cost control, and the full failure log for the first deployment, all with commands actually run and real measured output, still missing the iteration 6, 7, 8 and 9 tar-ownership/redeploy notes, see above), `docs/phases/Phase-UI-fixes-2026-07-28.md` (iteration 5: the seven UI fixes and the avatar feature, full root cause/solution/verification per item) (iteration 7: the home-page regression, six further UI fixes and the seven AI behaviour fixes, full root cause/solution/verification per item) (iteration 8: the second home-page regression, the onboarding overlap, the dark/light theme, the WCAG AA contrast audit and the responsive sweep, full detail per item), `docs/phases/MyProfile.md` (new, iteration 9: the open learner model end to end, the three mutual models, update rules, the perceived-reliability vs `trust_signal` distinction, the questionnaire, routes and known limits), `docs/phases/CareerGuidance.md` (new, iteration 9: why the mentor sits outside the bidding loop, the fit model and its design argument, `CareerStore`, the front end, the markdown fix, routes and known limits) (new, iteration 9: the second round of UI fixes, the career guidance rebuild, the code-level em-dash removal and the Users-tab investigation, full root cause/solution/verification per item).
