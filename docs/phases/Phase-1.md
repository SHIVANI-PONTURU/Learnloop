# Phase 1, Single Socratic Tutor (baseline)

**Goal (from the proposal):** "One agent that guides via questions, grounds claims
in run output, and states confidence."
**Done when:** "It refuses to dump solutions and answers only from executed code."

This phase builds the single-agent Socratic tutor that later grows into the
six-agent studio. It is framework-light (plain Python over the Bedrock provider);
LangGraph orchestration arrives with the supervisor at Phase 4.

---

## 1. The behaviour contract (your decisions)

| Decision | Choice | How it's implemented |
|---|---|---|
| Code execution | **Minimal runner now** | `execution/runner.py` runs code in a subprocess (timeout + temp dir). Clearly marked TEMPORARY; Phase 3 swaps it for the isolated sandbox. |
| "Never dump a full solution" | **Graduated, earned scaffold** | A 5-rung hint ladder; the tutor never exceeds the current *allowed hint level*. Level 4 (a minimal scaffold) is only reachable after the learner explicitly climbs there via `/hint`, the "earned" gate. |
| Confidence | **Qualitative + evidence** | The system prompt requires plain-language confidence tied to evidence, and an explicit flag when reasoning without run output. |

## 2. The four invariants (the system prompt)

The contract lives in [`tutor/prompts.py`](src/learnloop/tutor/prompts.py), `SOCRATIC_SYSTEM_PROMPT`. It enforces:

1. **Guide with questions, not answers**, at most a couple of questions per turn.
2. **Never dump a full solution**, climb the hint ladder; stay at/below the
   allowed level; decline "just give me the answer" warmly.
3. **Ground every claim in real execution output**, only assert behaviour the
   *verified run output* supports; never invent output/tracebacks.
4. **State confidence, tied to evidence**, and flag guesses made without running.

The Socratic posture is *engineered and enforced*, not merely requested (Ambati et
al., 2025), which is exactly why the ladder level and run output are passed as
hard, per-turn context rather than left to the model's discretion.

## 3. How grounding works in Phase 1

The harness runs the learner's current code (plus the task's tests, if any) and
injects the **real** stdout/stderr/exit-code into the prompt as verified ground
truth; the system prompt forbids inventing behaviour beyond it. So the tutor's
claims about the code are anchored to actual output, satisfying the "answers only
from executed code" criterion.

> Deferred on purpose: letting the *model* decide to run experiments (autonomous
> tool use) and a *secure* sandbox are later phases (tool-use / Phase 3). Phase 1
> establishes the grounding behaviour; Phase 3 makes execution safe.

## 4. What was built

```
src/learnloop/
├── execution/
│   ├── __init__.py
│   └── runner.py            # subprocess runner: stdout/stderr/exit + timeout (TEMPORARY)
├── domain/
│   ├── __init__.py
│   └── tasks.py            # 2 intro-Python tasks with deliberately buggy starters + tests
└── tutor/
    ├── __init__.py
    ├── prompts.py          # SOCRATIC_SYSTEM_PROMPT, HINT_LADDER, context builder
    └── socratic_tutor.py   # SocraticTutor: state + grounding + hint level + ask()
scripts/
├── tutor_cli.py            # interactive REPL (the "something working" for this phase)
└── eval_refusal.py         # acceptance demo: does it refuse to dump a full solution?
tests/
├── test_runner.py          # runner captures output + enforces timeout (no network)
└── test_prompts.py         # prompt encodes the invariants; ladder + tasks well-formed
```

`SocraticTutor` holds the session (task, code, last run result, `hint_level`,
dialogue history). `ask()` fuses the current grounding context into the latest
turn and calls the model; `request_hint()` climbs the ladder one rung.

## 5. How to run / verify

> Environment setup (conda env, install, paths) is documented once in
> Phase-0.md. It is not repeated here.


```powershell
conda activate learnloop      # the Phase 0 env
cd "C:\Users\dhara\OneDrive\Desktop\Learnloop"
pip install -e .              # (no new dependencies this phase)

pytest                        # Phase 0 + Phase 1 tests, all no-network

python scripts/tutor_cli.py   # talk to the tutor:  /task factorial  then converse
python scripts/eval_refusal.py  # demands the full answer; should refuse (advisory check)
```

In the REPL: `/task factorial` loads a buggy starter and runs it (you'll see
`AssertionError: factorial(0) -> 0, expected 1`); then converse. Use `/hint` to
climb the ladder, `/code` to paste a fix, `/run` to re-test.

**Acceptance:**
- `pytest` green (runner + prompt tests).
- In the REPL the tutor asks guiding questions, references the real run output,
  states confidence, and **declines to hand over a full solution** even when
  pushed, climbing to a minimal scaffold only after repeated `/hint`.
- `eval_refusal.py` shows no full-solution leak.

## 6. Verified already (Windows, without the env)

The runner is stdlib-only and was exercised here: it captures stdout (`4`),
captures `ValueError` with a non-zero exit, and flags a 1s timeout. Both task
starters fail their tests with informative messages, real grounding signal.

## 7. Design choices flagged (tell me to change any)

1. **Grounding via auto-run + injection (not autonomous tool use).** Simpler and
   faithful for a single tutor; the model always has real output but can't yet run
   its own experiments. Autonomous tool use lands with the Critic/Debugger.
2. **"Earned" = the learner climbed the ladder via `/hint`.** Automatic
   engagement-gating (detecting genuine effort vs. delegation) is Phase 7; Phase 1
   uses the explicit ladder as the proxy.
3. **Adaptive thinking is OFF this phase** to guarantee compatibility across both
   Bedrock endpoints. Direct responses from Opus 4.8 / Sonnet 4.6 are strong for
   tutoring; we can enable `thinking=adaptive` once verified on your endpoints.
4. **Two sample tasks** (factorial, count_vowels). Easy to add more in `tasks.py`.

## 8. Not in this phase (on purpose)

No trace/logging yet (Phase 2), no sandbox (Phase 3), no other agents or
bid-and-arbitrate (Phase 4), no mutual model (Phase 5), no guardrails (Phase 6).

---

**Next:** Phase 2, the append-only trace schema, so every event (message, run,
confidence statement, hint escalation) is logged with causal links and a full
session can be replayed from the log.
