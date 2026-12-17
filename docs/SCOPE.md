# LearnLoop: Project Scope (Phase 0)

**Status:** Decisions confirmed  •  **Date:** 2026-06-16

This is the one-page scope that Phase 0 ("Scope & setup") is required to produce.
It fixes the domain, modes, provider, conditions, and success criteria so the
build can proceed one verifiable layer at a time. It is kept here as a record
of that original decision, not rewritten into a running status page; the
section below says where the build actually stands.

## Build status (as of 2026-08-03)

Phases 0 through 6 are built, and the system is deployed at
https://learnloopstudio.com (see `docs/phases/deployment.md`). Phases 7
(verification-aware engagement and participation equity), 8 (evaluation
instrumentation) and 9 (pilot, study, analysis) have not started, and no pilot
has been run yet. Small-group collaboration, listed below as a later-phase
item at the time this scope was written, is also built now; see the Modes row
and `docs/phases/groupchat.md`.

---

## Aim (one line)

Design, build, and evaluate a multi-agent Socratic coding studio that improves
learners' **self-regulatory engagement** and reduces **unproductive
over-reliance** relative to a conventional answer-giving assistant, while keeping
agent claims **verifiable** and the system **explainable**.

## Fixed decisions (Phase 0)

| Decision | Choice | Notes |
|---|---|---|
| **Domain** | Introductory Python programming | Clean fit for tool-grounded "run the code/tests" claims; broad supply of authentic tasks. |
| **Modes** | Individual first; dyad / small-group later. Small-group is now built: real group sessions with join codes, email invites, a Planner-maintained project state and sub-goals. | Original Phase 0 decision: build and first study target individual mode, with collaboration features (equity, Planner allocation) layered on after. That layering has happened; see `docs/phases/groupchat.md`. |
| **Provider** | Amazon Bedrock: Opus 4.6 main model on the legacy backend, Sonnet 4.6 automatic fallback | Opus 4.8 is gated behind per-account AWS use-case approval, so the main model is **Opus 4.6** on the legacy `bedrock` endpoint (a strong, accessible Opus-tier model), with Sonnet 4.6 as the automatic fallback (`config.py`: `model`, `primary_backend`, `fallback_model`, `fallback_backend`). Global routing (no price premium). Opus 4.8 is a one-line `.env` swap once AWS grants access. This is the laptop default only: the deployed server pins both the main model and the bid model to Sonnet 4.6 instead (`deploy/deploy.sh`), so the two study conditions speak with the same model on the live instrument. |
| **Stack** | Python 3.12 + LangGraph | LangGraph's checkpoint/`interrupt` gives native human-in-the-loop pause-resume + an audit trail. |

## Conditions (evaluation)

- **Condition A (baseline):** a single conventional answer-giving AI assistant.
- **Condition B (full system):** LearnLoop, the Socratic multi-agent studio plus co-evolution.
- **Ablation, built in from the start:** mutual-modelling **ON/OFF**. Its value is a
  *hypothesis, not an assumption* (Zhang et al., 2024, found theory-of-mind did
  not always help and could raise cognitive load), so the architecture must make
  it toggleable for a clean comparison.

## Primary outcome (pre-registered)

**Knowledge transfer**, a pre/post knowledge test plus a transfer task, mirroring
Fan et al. (2024), to capture durable understanding rather than immediate output
quality. This is the single pre-registered primary outcome.

**Key secondaries:** self-regulatory / metacognitive engagement (trace-mined,
ICAP-coded; Chi & Wylie, 2014); over-reliance (task-dumping, unverified
acceptance, copy-paste); cognitive load (NASA-TLX).

## Success criteria per build phase (from the proposal)

| Phase | Done when… | Status |
|---|---|---|
| 0 Scope & setup | This one-pager exists; the skeleton runs and the provider is reachable. | Done |
| 1 Single Socratic tutor | It refuses to dump solutions and answers only from executed code; states confidence. | Done |
| 2 Trace & observability | A full session can be replayed from the log; turn-by-turn view exists. | Done |
| 3 Tool use & sandbox | Untrusted code runs in an isolated, resource-capped container; containment validated. | Done |
| 4 Supervisor & six agents | Eligible agents bid, Coordinator selects one, every decision logged with scores. | Done |
| 5 Co-evolution | A learner correction produces a logged belief update with before/after, linked to the correction. | Done |
| 6 Guardrails & HITL | Off-task/unsafe inputs blocked; a Planner allocation pauses for learner approval. | Done |
| 7 Engagement & equity | Task-dumping and unverified acceptance flagged; entropy/Gini computed from the trace. | Not started |
| 8 Evaluation instrumentation | Faithfulness judge validated against human labels; metrics export to CSV. | Not started |
| 9 Pilot → study → analysis | Pre-registered primary analysed with effect size; reflexive TA completed. | Not started |

The system is deployed (phases 0 to 6), but phases 7 to 9 are the pilot, study
and analysis proper, and none of that work has started yet: see "Build status"
near the top of this document.

## Minimum viable contribution (de-scope safety net)

Phases **0–5** plus a focused slice of **7–8** already constitute a defensible
MSc artefact: a Socratic multi-agent studio, tool-grounded verification, an
auditable trace, the co-evolution loop, and basic engagement detection. **Phase 9
(full human study)** is the most likely candidate to shrink to a pilot if time
runs short, and this is stated up front so scope can be cut without losing the
core contribution.

## Budget & logging

- Runs on the user's **Amazon Bedrock** account (~$100 budget). Global endpoints
  are used (no regional price premium); **Opus 4.6 is the main model**, Sonnet 4.6
  the automatic fallback. (Opus 4.8 awaits AWS account approval; it's a one-line
  `.env` swap once granted.) The deployed server pins both the main and the bid
  model to Sonnet 4.6 instead; see the Provider row above.
- Each response carries the resolved model string and token usage, which Phase 2's
  trace will persist for cost tracking and the write-up.

## Resolved decisions

- **Primary outcome:** knowledge transfer (above).
- **Provider/model:** Amazon Bedrock, Opus 4.6 main model, Sonnet 4.6 fallback (Opus 4.8 pending AWS account approval). The deployed server pins both the main and bid model to Sonnet 4.6 instead; see the Provider row above.
- **Collaboration group size:** small groups of up to **3** students. This is a
  study recruitment decision, and the software does not enforce it: the group
  creation form accepts a headcount of 1 to 12 (`web/static/index.html`) and the
  create route accepts up to 24 participant rows (`web/app.py::group_create`).
  Nothing caps a session at 3. Decide before the pilot whether to add a cap or
  to keep the limit procedural, since a 6-person session would change what the
  participation-equity metrics in phase 7 are measuring.
