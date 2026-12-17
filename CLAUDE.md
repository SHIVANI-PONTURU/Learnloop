# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

LearnLoop — an MSc dissertation artefact: a multi-agent **Socratic coding studio** for intro Python. Role-differentiated agents guide learners with questions and graduated hints instead of answers, speak only when they add value (at most one per turn, often none), ground every claim in *executed* code, and log every decision to an append-only trace. It is also a **research instrument**: a single-tutor baseline (Condition A) and the full studio (Condition B) share the same model + prompt, and key mechanisms are ablation-toggleable.

**Read `STATE.md` first** — it is the project memory and single source of truth for continuity (what is built, every design decision, the bug log, and an iteration log per session; it replaced the old `WORKDONE.md` on 2026-07-13). `multi-agent-architecture.md` is the plain-terms tour of the bid-and-arbitrate design. One `Phase-i.md` per layer; `Phase-UI.md` for the web front-end; `groupchat.md` for the group-chat feature guide and test cases.

## Repository location

The working tree and git repo live directly at
`C:\Users\dhara\OneDrive\Desktop\Learnloop` (flat layout — `pyproject.toml`, `tests/`, `src/`, `.git` at the root). Older docs may still reference a nested `Multi-Agent Coding Studio/Learnloop/Learnloop` path from a previous machine; that path is obsolete.

## Environment & commands

Python **3.11–3.12** (pinned in `pyproject.toml`; the machine's system 3.14 is too new for the libs). Use the conda env (`S:\Anaconda\envs\learnloop`):

```powershell
conda activate learnloop          # env name is "learnloop"
pip install -e .                  # core
pip install -e ".[web]"           # + FastAPI/uvicorn/SQLAlchemy for the web studio
```

Tests are **offline by design** (no network, no AWS, no Docker needed) — the LLM/sandbox layers are behind interfaces that tests stub:

```powershell
pytest                                        # full suite
pytest tests/test_arbitrate.py                # one file
pytest tests/test_arbitrate.py::test_name     # one test
pytest -k signals                             # by keyword
```

Scripts that DO hit real services (need AWS Bedrock creds in `.env`, and Docker Desktop running for the sandbox):

```powershell
python scripts/smoke_test.py            # Bedrock reachable? prints resolved model + tokens
python scripts/validate_sandbox.py      # 6 adversarial snippets -> expect "6/6 contained" (needs Docker)
python scripts/studio_run.py            # interactive studio CLI (/task, /code, /run, /hint)
python scripts/web.py                   # web studio at http://127.0.0.1:8000
python scripts/trace_view.py <id>       # replay a session; add --html to export
python scripts/verify_one_speaker.py <id>   # PROVE the one-speaker invariant from a trace
```

Dev without Docker: `$env:LEARNLOOP_SANDBOX="subprocess"` — the **unsafe** host runner (logs a warning; the containment checks will fail on purpose under it).

## Architecture: the engine is layered, built bottom-up

Every layer talks only to the one below it through an interface. All tunables live in `config.py` (a `pydantic-settings` model, overridable via `.env` with a `LEARNLOOP_` prefix). AWS creds are never in config — the SDK reads them from the standard AWS chain.

- **`llm/`** — provider-agnostic boundary. `LLMProvider.complete()` returns a normalised `LLMResponse` (text + *resolved* model + token usage). `BedrockProvider` holds a client-side fallback chain: primary **Opus** → **Sonnet 4.6** on any API error. Nothing above this ever imports a vendor SDK.
- **`execution/`** — `Sandbox` ABC. Default `DockerSandbox` runs each snippet in a hardened, ephemeral container (no network, capped mem/CPU/pids, read-only FS, non-root, caps dropped, code via stdin). `SubprocessSandbox` is the explicit unsafe escape hatch. **Never silently downgrades isolation** — a Docker failure raises, it does not fall back to host execution.
- **`trace/`** — the spine. One `TraceEvent` shape for everything (`id·ts·actor·type·caused_by·refs·payload`), append-only JSONL, one file per session under `data/traces/`. `replay.py` reconstructs the whole transcript from the log with **zero model calls** — that is the auditability claim. `verify.check_one_speaker()` makes the one-speaker rule falsifiable from the log.
- **`tutor/`** — the Phase 1 Socratic contract: `SOCRATIC_SYSTEM_PROMPT` (four invariants) + a 5-rung hint ladder. `SocraticTutor` is reused verbatim as the Condition-A baseline.
- **`orchestration/` + `agents/`** — the six-agent studio (below).
- **`coevolution.py`** — Phase 5 mutual models (AI-of-learner / learner-of-AI / AI-self), one JSON per learner in `data/models/`. A learner **correction** is a trace event that triggers a logged **belief_update** (before/after, causally linked). Whole loop gated by `LEARNLOOP_MUTUAL_MODELLING` (the pre-registered ablation).
- **`guardrails/rails.py`** — Phase 6 deterministic input/output rails (injection / unsafe / wellbeing / off-task) — pure substring patterns, run before any LLM call.
- **`costs.py`** — per-call token→USD ledger, persisted to `data/costs/` and emitted as trace events.
- **`web/`** — FastAPI UI. A **thin HTTP driver** over the engine: each route calls an engine method and returns the *new* trace events; the browser renders chat + the bid/arbitration inspector from those events. Includes email/password auth (SQLAlchemy, Postgres with SQLite fallback), Resend mail (console fallback), and the profile page's open learner model.

## The turn pipeline (the core algorithm)

`Orchestrator.step(message)` (or the equivalent `orchestration/graph.py` LangGraph port) runs, per turn:

```
learner msg → guardrail rails → run code in sandbox if changed → derive signals FROM THE TRACE
  → eligibility()  (pure Python, BEFORE any LLM call — the audit gate AND budget throttle)
  → curate per-agent context → collect bids → arbitrate() → AT MOST ONE speaker (or logged silence)
```

Load-bearing invariants — **do not weaken these without updating their tests**:

- **Eligibility is event-driven and pre-LLM.** An ineligible agent never reaches a model, so it costs nothing. Debugger (failing run) and Critic (working, changed run) are mutually exclusive by construction. `"hard"` tags (real failing test, turn 0) bypass the speak-floor.
- **Arbitration is deterministic and fully logged** (`arbitrate.py`): `score = 0.5·(priority/100) + 0.3·salience + 0.2·confidence`. Hard rules: drop errored/abstaining bids; **content-beats-morale** (Motivator dropped whenever any content agent is live); ungrounded content agents demoted ×0.5; 0.45 speak-floor unless a sole hard-triggered candidate. Every candidate's score breakdown goes to the trace.
- **Turn RESERVATIONS live in `eligibility.py`, never in `arbitrate.py`.** Four lanes make one agent the only candidate: a hint request → Solver, a verification request → whoever asked, confusion → Planner, and **withdrawal → Motivator** (`_DISENGAGED`: "I don't want to do anything", "I give up", "I'm useless at this"). The last is the one case where morale outranks content, and it is expressed as "no content agent is a candidate" rather than as a change to content-beats-morale, which stays intact. Its phrase list is deliberately narrow (an explicit hint/solve request in the same message wins; "I can't do this" is excluded as ambiguous).
- **Anti-gaming by framework-stamping** (`bid.py`): `priority`, `risk`, `eligible`, and `grounded_in` are stamped from code-owned tables / real trace-event ids — **never read from model output**. Only `salience`/`confidence`/`draft` come from the model. `PRIORITY = debugger 90 > solver 80 > critic 60 > planner 40 > motivator 20`.
- **Sub-goal ids are stable and never reused** (`project.update_sub_goals`, added 2026-08-03 when Details and Sub-goals moved from the creation form into the workspace Plan panel). An edit matches rows by title and keeps their id, owner and status; a deleted id leaves a permanent gap. The id is the join key between a `sub_goal_assigned` event and the study protocol's table, so renumbering would silently change what an old event in an append-only log refers to. `set_sub_goals` (replace-and-drop-owners) is creation-only.
- **The brief is human-write / model-read, like the deadline.** `ProjectState.brief` and the Task statement are written only by `GroupSession.edit_project` (a person typing) and re-derived through `_brief_with_deadline`, never from model output. A Planner that could edit its own brief could not be found to have missed a requirement. Editing appends a fresh `task_loaded` (`revised: True`) rather than rewriting the old one, which is also what `rehydrate.py` reads back.
- **Grounding carries its SOURCE, and the two sources are not interchangeable** (RQ3). Content agents are grounded in an executed run; the Planner never is, but it IS grounded in a `tool_result` when the web-search lane fires (`tools/websearch.py`). `confidence_statement` therefore stamps `grounding_source` ∈ `execution | web_search | none`, and `analysis/metrics.role_strata` counts grounded/ungrounded per role. Report RQ3 within role, and the Planner's retrieved-page grounding apart from executed-code grounding.
- **Motivator is content-blind by construction** (`context.py` + `bidder.py`): its context is numeric behavioural signals only, and it always runs as its own isolated LLM call — never in the batched call. (A test asserts zero code tokens in its context.)
- **Every `belief_update` says WHOSE model changed** (added 2026-08-04). `Orchestrator._emit_belief_updates` stamps `learner_id` from `self.coevo.learner_id` — code-owned in exactly the sense `priority` and `grounded_in` are, since `GroupSession._act_as` repoints `coevo` at the acting member before a group turn runs. A group trace is SHARED, so without it a log records that 94 beliefs changed and not one says whose, and "belief updates per member" (half of RQ2, and a line on the study's recording sheet) is unanswerable. `analysis/metrics.belief_updates_by_learner` reads it, falling back for pre-stamp traces to the learner named on the causing event, and reports what it cannot attribute rather than guessing.
- **"No data yet" means no EVIDENCE, not no runs** (`coevolution.evidence()`, added 2026-08-04). `observations` counts executed runs only and is quoted in the learner-facing narrative ("built from N runs I have watched"), so corrections increment a separate per-skill `corrections` counter instead of inflating it. Cold start is `not (runs or corrections or a learner-edited narrative)`. The bug this replaced: a member who made every correction and never pressed Run had their model moved to 1.00 on every skill and was still displayed as an untouched cold start.
- **Signals are derived from the trace with no NLP** (`signals.py`): struggle gates on the **same-error streak** (breaks the moment the error signature changes), so fast red/green iteration is not misread as distress. Intent detection is plain keyword lists — same free/deterministic/auditable philosophy throughout.
- **Bidding is one batched Sonnet call by default** (`bidder.py`, `bid_mode="batched"`); `per_agent` is the ablation. A hard per-call ceiling (`max_session_llm_calls`) and a crashed-bid → inert ERROR bid keep cost bounded and one fault from taking down the turn.

## LangGraph & HITL (Phase 6)

`orchestration/graph.py` ports the same deterministic node functions (rails → classify → bid → arbitrate → speak) into a LangGraph `StateGraph` with checkpointing. LangGraph contributes only control flow + `interrupt()` — **no model calls, no randomness** — so the invariants above stay provable. A Planner win with `planner_approval_gate` on pauses *inside* the turn (after arbitration, before the message lands) and resumes on the learner's accept/override; both the pause and resume are trace events.

## Conventions when extending

- New behaviour = new **event type** in `trace/event_types.py` (never repurpose an edit; the log is append-only, corrections use `refs`).
- Anything reproducibility- or cost-relevant goes in `config.py`, not inline constants.
- Keep model-gameable safety fields out of model output — stamp them in code.
- Ablation-relevant switches must be real config toggles (`mutual_modelling`, `bid_mode`, `arbitration_mode`, `engine`, `planner_approval_gate`) so conditions compare cleanly.
- Windows console: the CLIs force UTF-8 stdout so model output never crashes the terminal — keep that when adding scripts.
