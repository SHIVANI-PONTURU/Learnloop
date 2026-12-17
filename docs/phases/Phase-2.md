# Phase 2, Trace & Observability

**Goal (from the proposal):** "The append-only trace schema; every event logged
with causal links."
**Done when:** "A full session can be replayed from the log; an observability view
shows the turn-by-turn record."

The trace is the **spine** of LearnLoop (proposal §4.10): one structure for every
event, the single data source for every later metric, and the thing that makes the
system auditable end-to-end.

---

## 1. Decisions (yours)

| Decision | Choice |
|---|---|
| Storage | **JSONL, one file per session** in `data/traces/`, append-only, human-readable, git-diffable, trivially loaded into pandas for Phase 8. |
| Observability | **CLI turn-by-turn viewer + standalone HTML export** (self-contained, no external account/deps). |

## 2. The one event structure

Every event, now and in every later phase, shares this shape
([`trace/event.py`](src/learnloop/trace/event.py)):

| Field | Meaning |
|---|---|
| `id` | sequential event id (`evt_0001`…) |
| `ts` | ISO-8601 UTC timestamp |
| `session_id` | which session |
| `actor` | `learner` · `tutor` · `runner` · `system` (→ later agents) |
| `type` | `session_started`, `task_loaded`, `learner_message`, `code_updated`, `tool_call`, `tool_result`, `hint_escalated`, `tutor_message`, `session_ended` |
| `caused_by` | id of the event that caused this one, the **causal link** |
| `refs` | other event ids this references (for *corrections*, Phase 5) |
| `payload` | type-specific data (text, code, run output, model + token usage, …) |

**Append-only is the rule.** Corrections are never edits, they are new events that
point back at what they correct. The event-type vocabulary, with the slots reserved
for later phases (bids, arbitration, belief updates, guardrails…), lives in
[`trace/event_types.py`](src/learnloop/trace/event_types.py).

## 3. What was built

```
src/learnloop/trace/
├── __init__.py
├── event.py          # TraceEvent + JSON (de)serialisation
├── event_types.py    # actor + event-type constants (current + reserved)
├── store.py          # JsonlTraceStore: append / load / list_sessions
├── tracer.py         # Tracer.emit(...) -> event id; new_session_id()
├── replay.py         # reconstruct(events) -> turn-by-turn transcript (no LLM)
└── view.py           # render_terminal(events) + render_html(events) (inline CSS)
scripts/
└── trace_view.py     # CLI: list sessions / render one / export HTML
tests/
└── test_trace.py     # event roundtrip, store, tracer ids + causal links, replay, render
```

Plus: the Phase 1 tutor is now **trace-instrumented**
([`tutor/socratic_tutor.py`](src/learnloop/tutor/socratic_tutor.py)). It takes an
optional `tracer` and emits an event at every step (task load, code update, tool
call + result, hint escalation, learner/tutor messages) with the causal links
wired (a `tutor_message` is `caused_by` the `learner_message`; a `tool_result` is
`caused_by` its `tool_call`). **When `tracer` is `None` it is a complete no-op**, so
Phase 1 behaviour and tests are unchanged. The CLI creates the tracer, emits
`session_started`/`session_ended`, and prints the trace path on exit.

## 4. Replay & observability

- **Replay** ([`replay.reconstruct`](src/learnloop/trace/replay.py)) rebuilds the
  ordered turn-by-turn transcript *purely from the log*, no model calls. If the log
  is complete, the session can be reconstructed from it alone. That is the
  auditability claim, made concrete.
- **Viewer** (`scripts/trace_view.py`): terminal turn-by-turn (with `(<- evt_id)`
  causal links) and a self-contained HTML export with anchored `caused_by` links you
  can click to jump to the causing event.

## 5. How to run / verify

> Environment setup (conda env, install, paths) is documented once in
> Phase-0.md. It is not repeated here.


```powershell
conda activate learnloop
cd "C:\Users\dhara\OneDrive\Desktop\Learnloop"
pip install -e .

pytest                                  # Phase 0 + 1 + 2 tests, all no-network

python scripts/tutor_cli.py             # have a short session: /task factorial, converse, /hint
#   on exit it prints the session id + trace path

python scripts/trace_view.py            # list sessions
python scripts/trace_view.py <id>       # turn-by-turn in the terminal
python scripts/trace_view.py <id> --html   # writes data/traces/<id>.html
```

**Acceptance:**
- `pytest` green (trace roundtrip, store, tracer causal links, replay, render).
- A real CLI session produces `data/traces/<id>.jsonl`; `trace_view.py <id>` replays
  it turn-by-turn from the log; `--html` opens a readable record with working
  causal links.

## 6. Verified already (Windows, no env)

The trace package is stdlib-only and was exercised here: 6 events appended and
reloaded, the `tutor_message` correctly `caused_by` the `learner_message`, the
transcript reconstructed from the log, and a self-contained HTML produced. Terminal
output was made ASCII-safe and the CLIs force UTF-8 stdout so model output never
crashes the Windows console.

## 7. Design choices flagged (tell me to change any)

1. **Confidence is logged as the tutor's message text, not yet a separate
   `confidence_statement` event.** The tutor states confidence qualitatively in
   prose (Phase 1 decision); structuring it into its own event is better done when
   the self-model arrives (Phase 5) or via a light parser later, over-extracting it
   now would be fragile.
2. **No Langfuse.** The custom JSONL trace is the required source of truth; the
   hosted mirror (proposal §4.10) is optional and deferred to avoid an extra
   dependency/account. Easy to add later.
3. **Replay = reconstruct-from-log, not re-execute.** Re-running the LLM would be
   non-deterministic; the auditable claim is that the *record* rebuilds from the log.

## 8. Not in this phase (on purpose)

No sandbox yet (Phase 3, the runner is still the temporary, non-isolated one), no
other agents / bids / arbitration (Phase 4), no mutual model or corrections
(Phase 5).

---

**Next:** Phase 3, tool use & sandbox: replace the temporary subprocess runner
with isolated, resource-capped code execution, and validate containment.
