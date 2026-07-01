# Sample questions & recipes to trigger each agent

A practical cheat-sheet for driving the six-agent studio from the web UI. Use it to
demo, screenshot, or sanity-check that each agent fires.

> **The studio is free-form** (no built-in task loader). You drive state by **pasting
> code into the Code & Run panel and pressing Run**, and by what you type. The two
> snippets used throughout (a `factorial` and a `count_vowels`) are just handy
> examples — paste the FAILING or PASSING version to set the run state each recipe
> needs. Everything runs **live** (real Bedrock; Run needs Docker).

> **Read this first — agents are triggered by *state*, not just words.**
> Eligibility is **event-driven** (computed in pure Python *before* any model call):
> a failing run makes the **Debugger** eligible, a passing edit makes the **Critic**
> eligible, and so on. Your *message* only adds intent (asking for a hint, a plan, or
> the answer). Then the **Coordinator** arbitrates and **at most one agent speaks**,
> picking the highest-scoring eligible agent — so a higher-priority agent can
> legitimately pre-empt the one you were aiming for. That is the design, not a bug.

**Priority order (who wins when several are eligible):**
`Debugger (90) > Solver (80) > Critic (60) > Planner (40) > Motivator (20)`.
Two hard rules on top: **content beats morale** (the Motivator is always dropped if
any Critic/Debugger/Solver wants to speak), and a **sole hard-event** candidate (a
real failing run, or turn 1) always gets to answer even below the speak floor.

The **Coordinator/Facilitator** is the *arbiter itself* — it never posts a chat
bubble in Phase 4. You "see" it every single turn in the **Orchestrator inspector**
(the bids + the decision). There is no prompt that makes it speak.

---

## Quick reference

| Agent | Priority | Eligible when… | Fastest way to trigger it |
|---|---|---|---|
| **Debugger** | 90 | the latest run **fails** (error / non-zero exit / timeout) | Paste a failing snippet → **Run** → it speaks immediately |
| **Solver** | 80 | *earned*: you ask for a hint/answer **and** (hint level ≥ 3 **or** genuine effort); *or* same error ≥ 4× | Climb to hint level 3, then ask for the answer **on a passing run** |
| **Critic** | 60 | you **edited code this turn and it now passes** | Paste passing code, then **Run** |
| **Planner** | 40 | turn 1, or you ask a *planning* question, or 3 turns with no progress | First message, or ask **"what should I do next?"** on an idle/passing state |
| **Motivator** | 20 | sustained *behavioural* struggle (same error ≥ 3× **or** ≥ 5 edits) **and** no content agent is live | Run ~5 times, then send a neutral message on a **passing** run |

---

## Ready-to-paste code states

Paste these into the **Code & Run** panel, then press **Run**. (Include your own
`assert`/`print` lines — there is no hidden test harness in free-form mode, so the
run's pass/fail is whatever your own code reports.)

**Factorial — FAILING (buggy): triggers Debugger**
```python
def factorial(n):
    result = 0            # bug: 0 makes every product 0
    for i in range(1, n + 1):
        result = result * i
    return result

assert factorial(0) == 1, f"factorial(0) -> {factorial(0)}, expected 1"
assert factorial(5) == 120, f"factorial(5) -> {factorial(5)}, expected 120"
print("all tests passed")
```

**Factorial — PASSING (fixed): lets the Critic in**
```python
def factorial(n):
    result = 1            # fixed
    for i in range(1, n + 1):
        result = result * i
    return result

assert factorial(0) == 1
assert factorial(5) == 120
print("all tests passed")
```

**Factorial — a *different* bug (for a second Debugger flavour): TypeError**
```python
def factorial(n):
    result = 1
    for i in range(1, n + 1):
        result = result * str(i)   # multiplying by a string -> TypeError
    return result

print(factorial(5))
```

**Count vowels — FAILING (not case-insensitive): triggers Debugger**
```python
def count_vowels(s):
    count = 0
    for ch in s:
        if ch in 'aeiou':          # bug: misses 'AEIOU'
            count += 1
    return count

assert count_vowels('hello') == 2
assert count_vowels('AEIOU') == 5, f"got {count_vowels('AEIOU')}, expected 5"
print("all tests passed")
```

**Count vowels — PASSING (fixed): lets the Critic in**
```python
def count_vowels(s):
    count = 0
    for ch in s:
        if ch.lower() in 'aeiou':
            count += 1
    return count

assert count_vowels('hello') == 2
assert count_vowels('AEIOU') == 5
print("all tests passed")
```

> In free-form mode the studio grounds on **your** run output, so keep the `assert`/
> `print` lines — they're what make a run "pass" or "fail".

---

## Per-agent recipes (simple → complex)

### 1. Debugger  (easiest — always wins on a failing run)
- **Simple:** Paste the **FAILING factorial** (above) into Code & Run → **Run** → the
  Debugger speaks about the `AssertionError`.
  Then ask: *"Why is this failing?"* / *"What's wrong here?"*
- **Medium:** Paste the **TypeError** variant → **Run**. Watch the Debugger ground
  its question in a *different* traceback (proof it reads the real output).
- **Complex:** Introduce a subtler bug (e.g. an off-by-one: `range(1, n)` in
  factorial) → **Run** → *"The tests fail but I don't see why — where should I look?"*

### 2. Critic  (edit + passing run)
- **Simple:** Paste a *PASSING* state above → **Run** → the Critic surfaces one
  edge-case weakness as a question.
- **Medium:** Paste this **passes-the-tests-but-narrow** factorial, then **Run**:
  ```python
  def factorial(n):
      return 1 if n <= 1 else n * factorial(n - 1)   # what about n < 0?
  ```
  Then: *"It passes — anything I'm missing?"*
- **Complex:** A passing `count_vowels` that ignores `y` or non-ASCII vowels →
  **Run** → *"My tests are green; is my definition of a vowel complete?"*
  (Debugger stays quiet because nothing failed; the Critic takes it.)

### 3. Planner  (orientation / next step)
Trigger phrases (any of these, matched literally): **"what should I do next"**,
**"where do I begin"**, **"where do I start"**, **"how should I"**, **"how do I
approach"**, **"what's next"**.
- **Simple:** On the **first turn** of a fresh session (nothing run yet), just ask
  *"Where do I begin?"* — turn 1 is a hard Planner trigger. (If you've already run
  failing code, the **Debugger** pre-empts; to hear the Planner cleanly, make the
  code **pass** first — paste a passing state → Run — *then* ask.)
- **Clean/medium:** Fix the code so it passes → **Run** → then send
  *"What should I do next?"* (no new edit). Debugger/Critic aren't eligible, so the
  Planner wins.
- **Complex:** After a green run: *"How should I approach testing this more
  thoroughly before I move on?"*

### 4. Solver  (last resort — the hardest to *hear*)
The Solver is eligible either when you've **earned** it (asked for a hint/answer with
hint level ≥ 3, or after genuine repeated effort) or after the **same error 4×**. But
because the **Debugger outranks it (90 > 80)**, the Solver only actually *speaks* when
the code is **not currently failing**.
- **Reliable recipe:**
  1. Paste a **passing** state → **Run** (do it twice so you have real run history).
  2. Press **"Ask for a hint ↑"** three times (hint level climbs 0 → 3).
  3. On that 3rd press (or send *"just give me the answer"*), the Solver is earned,
     nothing is failing, so it offers the **smallest next step / skeleton** — never a
     full solution.
- **Alternative (shows it *bidding* even if Debugger wins):** run the *same* failing
  code **4 times** → the Solver's last-resort gate opens; open the inspector and
  you'll see it bid, with the Debugger taking the turn.
- **Note:** it will refuse to dump a complete answer by design (Invariant 2). Asking
  *"just give me the full code"* demonstrates the Socratic refusal.

### 5. Motivator  (deliberately hard — highest-risk agent)
It fires only on **behavioural** signals (never text sentiment) and is dropped
whenever any content agent wants to speak. So you need churn/struggle **and** a turn
where no Critic/Debugger/Solver is live.
- **Recipe (edit-churn path):**
  1. Paste some code and press **Run** ~5 times (each run counts as an edit → churn ≥ 5),
     ending on a **passing** state (paste the passing code before the last run).
  2. Now send a **neutral** message with no planning/hint/answer words —
     e.g. *"ok"* or *"phew, that took a while"* — and **don't** edit the code.
  3. With nothing failing and no fresh edit, the content agents step back and the
     Motivator checks in on your persistence.
- **Struggle path (see it in the inspector):** run the *same failing error 3×*. The
  Motivator becomes eligible, but the **Debugger speaks** (content beats morale) —
  open the inspector to see the Motivator dropped with reason `content_over_morale`.
- **Complex:** combine — churn up to 5 edits *and* keep hitting the same error, then
  finally pass and say *"that was frustrating"* → Motivator.

---

## "Grand tour" — one session that hits five agents in order

1. **Paste the FAILING factorial → Run.** → *Debugger* speaks about the failing assertion. `(Debugger)`
2. Send *"Where should I start to fix it?"* → still failing, *Debugger* stays on it.
3. Paste the **passing** factorial → **Run**. → *Critic* raises an edge case. `(Critic)`
4. Send *"What should I do next?"* → *Planner* proposes a next step. `(Planner)`
5. Press **Ask for a hint** three times, then *"just give me the answer"* →
   *Solver* offers a minimal scaffold (not a full solution). `(Solver)`
6. Press **Run** a few more times, then on a passing run send *"phew"* →
   *Motivator* checks in. `(Motivator)`

Throughout, the **Coordinator** is doing its job in the **Orchestrator inspector** —
every turn shows the bids and the arbitration reason, including any silent turns.

---

## Tips
- Watch the **inspector** (right drawer, *Orchestrator* tab): even when an agent is
  eligible but loses, you'll see its bid, score, and the drop reason — that's the
  clearest proof each trigger fired.
- **Silence is a valid outcome.** Asking for a hint when nothing is failing and
  you've made recent progress can legitimately produce a logged silence — the "why?"
  link explains it.
- Everything runs **live**: eligibility is pure Python (instant, deterministic), and
  the bids come from the real model. Running code needs Docker (or
  `LEARNLOOP_SANDBOX=subprocess`); a plain chat turn needs only Bedrock.
