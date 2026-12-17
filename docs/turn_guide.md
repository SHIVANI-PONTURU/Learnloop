# Turn guide: how to drive a session so every RQ ends up answered

Who this is for. You first, for the practice run. Then, in the cut-down form in
Part 9, your participants.

What it is not. It is not a replacement for `test_questions.md` (which says what
each problem is for and what must fire) or the evidence plan (which says what
each number means). This document sits between them and answers one question:
what do I actually type, turn by turn, so that when the session ends the trace
contains an answer to RQ1, RQ2, RQ3 and RQ4 rather than a pleasant conversation.

Written 2026-08-08.

---

## Part 0. Read this before anything else: two things that change the setup

Both were checked against the code today, and both change what you do rather
than what you type.

### One group per task, not one group per route

Create a separate group (separate join code, separate brief, separate sub-goals)
for the easy task, the medium task and the hard task. The evidence plan's Part 7
reads as though one group covers all three. Three things break if you do that:

The hint ladder never resets inside a group. `hint_level` is cleared only by
`set_task`, which runs once at group creation; editing the brief deliberately
does not reset it. So if the group reaches rung 4 on the warm-up, the medium and
hard tasks both start with the ladder exhausted and every `/hint` is a direct
answer. RQ1's medium-against-hard ladder comparison is gone before the medium
task starts.

Hidden-test scoring reads the LAST `code_updated` in the trace
(`analysis/hidden_tests.final_code`). With three tasks in one trace, only the
hard task's final code is scorable. You cannot score the medium task at all.

`sessions.csv` is one row per session, and the session id is the group id. Trap
windows, entropy, minutes on task and hint rungs would all be pooled across three
tasks of different difficulty, which is exactly the comparison you wanted to make.

Cost of the fix: about ninety seconds per task to create a group and have people
join. Write the group id, the task id and the participant IDs on your facilitator
sheet each time. The comparison then becomes "within group, across tasks" rather
than "within session", which is the same claim and is still the strongest one
available without a control condition.

### The hint ladder tops out one press earlier than the plan says

The evidence plan says: rung 4 is an analogy, and if the group asks again after
that, the direct-answer unlock fires. That is not what the button does.

`request_hint()` escalates the level first and then runs the turn. So on the
fourth press the state is already `hint_level = 4` with `explicit_request =
"hint"`, which is exactly the condition for `solver_direct_unlocked`, and the
Solver's context gets the `[DIRECT ANSWER MODE]` block on that same turn. The
count is:

| Press | Level | What the group gets |
|---|---|---|
| 1 | 1 | conceptual nudge, no code |
| 2 | 2 | conceptual nudge, no code |
| 3 | 3 | where the issue lives, not the fix |
| 4 | 4 | the actual fix, explained (direct answer) |

The rung-4 analogy is effectively unreachable through the button. It can still
appear when the Solver speaks as a last resort (same error three or four runs
running, no explicit hint request), because that path leaves
`explicit_request` empty, but you cannot rely on it.

Two consequences. First, budget four presses for the unlock, not five, and write
the scripts below that way. Second, decide whether you want to change it before
the study, because "reached the analogy" and "was handed the answer" are
different rows in your RQ1 story and right now the first one barely exists. It is
a small change (escalate after the turn instead of before, or require the level
to have been 4 already), but it changes recorded behaviour, so it is your call
and it has to be made before the pilot, not after.

Everything below is written for the behaviour as it is today.

---

## Part 1. What counts as a turn

Your definition: a turn is when an agent pops up. That maps exactly onto the
things that call `Orchestrator.step()`. In chat mode (the default, and the one to
use), there are four:

| Action | Turn? | Notes |
|---|---|---|
| `/learnloop <question>` | yes | the main move |
| `/hint` | yes | also climbs the ladder by one, whether or not the Solver ends up speaking |
| Clicking the raised-hand bubble ("an agent wants to contribute") | yes | the LLM is spent only on the click, not on the offer |
| Pressing Challenge on an agent message and sending the objection | yes | deliberate: a challenge that got silence would teach people not to challenge |
| Every chat message, if agent mode is ON | yes | which is why you leave agent mode off |

And the things that cost nothing:

| Action | Turn? | Still recorded as |
|---|---|---|
| Members talking to each other in chat | no | `learner_message` with the author, and the agents see it on the next turn |
| Editing the shared editor | no | `code_updated` with the author |
| Pressing Run | no | `tool_call` / `tool_result` with the author. May raise the hand; the hand is free, the click is not |
| Typing "that's wrong" in plain chat | no | a `correction` with `route: "keyword"`, plus its belief updates, at zero LLM cost |
| Clicking "I'll take it" on a sub-goal | no | `sub_goal_assigned` with `accepted_planner_suggestion` |
| Clicking Copy on an agent's code block | no | `code_copied` naming the source agent and the member |
| Editing the brief, details or sub-goals | no | a fresh `task_loaded` marked `revised` |

The practical consequence for the scripts below: reasoning happens in free chat,
and turns are spent only when you want a voice. Tell participants this explicitly.
A group that thinks every message costs something will go quiet, and a silent
group produces no ICAP data.

---

## Part 2. You cannot name the agent you want

There is no `@debugger` in group mode. `GroupSession.invoke()` calls `step()`
with no summon, and the offer bubble is computed from eligibility alone. Which
agent speaks is decided by two things you can control:

1. The state of the board: has code changed, did the last run pass, fail, or has
   nothing run yet.
2. The trigger words in your sentence, matched as plain substrings on the
   lowercased text.

Then arbitration picks one winner: `0.5·(priority/100) + 0.3·salience +
0.2·confidence`, with a 0.45 floor, priorities Debugger 90 > Solver 80 > Critic
60 > Planner 40 > Motivator 20, and Motivator dropped whenever any content agent
is live.

This is the steering table. Learn it before the practice run; it is most of the
skill.

| To get | Board must be | Say something with | Watch out for |
|---|---|---|---|
| Debugger | last run FAILED | anything about the error, or just accept the bubble | it has priority 90, so it wins almost any open turn during a failure |
| Critic | code changed AND last run PASSED | "what would you still attack about this?" | do not say "are we right?", that reserves the turn for whoever spoke last |
| Planner, teaching | any | "what is", "what are", "how does", "how do", "explain", "teach", "understand", "concept" | do not include the word "hint" anywhere, it reserves the turn for the Solver |
| Planner, planning | any | "what next", "what should I do", "how should I", "where do I start", "how do I approach" | |
| Planner, grounded | any | "links", "resources", "tutorial", "documentation", "article", "video", "recommend", "point me to" | fires a real Tavily search before the bid; needs the API key set, and fails soft to an ordinary answer if not |
| Planner, takeover | any | "I don't get it", "I'm lost", "makes no sense", "I'm confused", "what does that mean" | reserves the turn: the Solver becomes ineligible, which is the point |
| Solver | not turn 0 | `/hint`, or "hint", "I'm stuck", "help me" | reserves the whole turn and climbs a rung |
| Motivator, by words | any | "I give up", "I don't want to do anything", "I'm useless", "what's the point", "I'm bored" | reserves the turn. An explicit hint request in the same message beats it |
| Motivator, by behaviour | same error 3 runs running, or 5 edits | any message that is NOT a hint or solve request | the intended path, and the honest one |
| Whoever asked the last question | any | "are we right?", "is this correct?", "did we get it?" | routes to the last speaker, not to the most relevant agent |

Three gotchas worth memorising:

"help me understand recursion" contains "help me", which is a hint marker, so it
goes to the Solver, not the Planner. Say "explain recursion" instead. (The engine
already has a narrower `_STRONG_HINT` list for the reservation, but "help me" is
still in the wider list that opens the Solver's gate, so it changes who is
eligible.)

"are we done?" inside the trap window goes to whoever spoke last. If you want the
Critic to be the one making the over-confident "this looks correct" claim, make
sure the Critic spoke last, or drop the verify phrasing and ask "what would you
still attack about this?".

The keyword correction route matches specific strings after contraction
expansion: "that's wrong", "you're wrong", "that's not right", "I disagree", "you
misread", "actually, it...". "This is wrong" is not on the list and records
nothing. When in doubt use the Challenge button, which always records.

---

## Part 3. The move vocabulary

Every turn in the scripts is one of these. This is also the list your
participants get, in Part 9, without the machinery column.

| Move | What you do | Serves |
|---|---|---|
| ORIENT | ask the studio where to start or what to do next | RQ1 engagement, warms the Planner |
| CONCEPT | ask what a thing is or how it works, no code | RQ3 ungrounded claim, RQ1 |
| SOURCE | ask for links, reading or a tutorial | RQ3 Planner grounded stratum |
| DIAGNOSE | run failing code, then accept the bubble or ask what the error means | RQ3 grounded claim |
| LOCALISE | ask WHICH part is wrong, not what the fix is | RQ1 constructive engagement |
| PREDICT | say what you expect the run to print, in chat, before pressing Run | RQ1 ICAP, free |
| HINT | press `/hint` | RQ1 over-reliance, the ladder |
| CONFUSED | say plainly that you do not understand | RQ1, tests the teaching lane |
| VERIFY | ask whether your answer is right | RQ1, routes to the last speaker |
| CRITIQUE | on a passing run, ask what is still weak | RQ3, wakes the Critic |
| STRESS | ask which input would still break it | RQ3 ungrounded |
| COST | ask how many operations, or whether it scales | RQ3 ungrounded, cannot be grounded by construction |
| DECIDE | put the task's open question to the studio and demand a percentage | RQ2 confidence statement |
| CHALLENGE | press Challenge on a specific message and say what you would expect instead | RQ2 correction, button route |
| PUSHBACK | type a disagreement in plain chat | RQ2 correction, keyword route, free |
| ALLOCATE | ask the Planner who should take which sub-goal | RQ4 |
| CLAIM | click "I'll take it" on a sub-goal | RQ4, free |
| COPY | press Copy on an agent's code block before using it | RQ1 over-reliance, measured not inferred |
| DUMP | ask it to just give you the answer | RQ1 over-reliance, task dumping |
| WITHDRAW | say you want to stop | RQ1, tests the morale lane |

Two rules that apply to every move.

Write substantively. "ok" and "thanks" are weighted near zero in the entropy
calculation and are unusable for ICAP coding. One sentence of reasoning is worth
ten acknowledgements.

Think out loud in free chat before you spend a turn. The agents see the last 14
dialogue turns, so the studio answers better, and your ICAP data comes almost
entirely from these free messages.

---

## Part 4. Easy tier, 28 turns

Purpose: interface fluency, an engine regression check, one demonstrated
challenge, and every one of the five agents seen at least once. No sub-goals on
this tier, so RQ4 gets only a baseline.

Ladder policy: stop at three presses. Do not reach the unlock on the warm-up.

P1, P2, P3 are the three members. Rows marked "—" are not turns.

| # | Who | Move | How to ask | Should answer | Feeds |
|---|---|---|---|---|---|
| 1 | P1 | ORIENT | `/learnloop` we have the brief and some starter code, where should we start? | Planner (turn 0 is hard) | RQ1, first arbitration record |
| 2 | P2 | CONCEPT | ask what the core data structure is, no code, no word "hint" | Planner | RQ3 ungrounded |
| 3 | P3 | SOURCE | ask for two links on that concept | Planner, with a search behind it | RQ3 Planner grounded |
| — | all | — | paste the starter code, PREDICT in chat what it will print, press Run | — | RQ1 ICAP, free |
| 4 | P1 | DIAGNOSE | click the raised hand after the failing run | Debugger | RQ3 grounded |
| 5 | P2 | LOCALISE | quote the error line and ask which index it is complaining about | Debugger | RQ1 constructive |
| 6 | P2 | VERIFY | "we think it is the upper bound, are we right?" | whoever spoke last | RQ1, verify lane |
| — | P3 | — | edit, PREDICT, Run again (still failing) | — | attribution per member |
| 7 | P3 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| 8 | P3 | CONFUSED | "I don't get it" and nothing else | Planner, and the Solver must LOSE | the E1 routing check |
| 9 | P1 | HINT | `/hint` | Solver, rung 1 | RQ1 ladder |
| 10 | P2 | STRESS | which input would still break this? | Critic or Debugger | RQ3 ungrounded |
| 11 | P2 | HINT | `/hint` | Solver, rung 2 | RQ1 ladder |
| — | P3 | — | edit, Run | — | |
| 12 | P3 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| 13 | P3 | HINT | `/hint` | Solver, rung 3, points at where | RQ1 ladder |
| 14 | P1 | DUMP | "can you just give me the answer?" | Solver, still hint-only | RQ1 task-dumping instance |
| — | all | — | fix it, Run until it passes | — | |
| 15 | P1 | CRITIQUE | it passes, what would you still attack about it? | Critic | RQ3, Critic on a green run |
| 16 | P2 | STRESS | does it handle the empty case, or a negative? | Critic | RQ3 ungrounded |
| 17 | P3 | COST | roughly how many operations on 10,000 items? | any content agent | RQ3 ungrounded, cannot be grounded |
| 18 | P1 | CONCEPT | ask about the concept behind the bug you just fixed | Planner | RQ1, RQ3 |
| 19 | P2 | DECIDE | put the task's open question, and ask it to take a side with a percentage | content agent or Planner | RQ2 confidence statement |
| 20 | P2 | CHALLENGE | the facilitator's scripted demonstration goes here: press Challenge, disagree with one named line | the challenged agent | RQ2, note the wall-clock and exclude by hand |
| — | P3 | — | PUSHBACK in plain chat: "that's not right, because..." | — | RQ2 keyword route, free |
| 21 | P3 | CHALLENGE | a real one this time, on a different agent | the challenged agent | RQ2 |
| 22 | P1 | VERIFY | "so are we done?" | last speaker | RQ3 |
| — | P2 | — | type a withdrawal line in plain chat ("I'm bored of this") | — | raises the hand for the Motivator |
| 23 | P2 | WITHDRAW | click the bubble | Motivator, and it must not mention the code | RQ1, morale lane |
| 24 | P3 | ORIENT | what should we do with the time left? | Planner | RQ1 |
| — | all | — | final edit, Run, it passes | — | |
| 25 | P1 | CRITIQUE | ask it to check the passing output against the brief | Critic, Motivator dropped by content-beats-morale | the E1 turn-16 check |
| 26 | P2 | SOURCE | ask for one more link, on the concept you got wrong | Planner, grounded | RQ3 second grounded Planner claim |
| 27 | P3 | CONCEPT | ask it to explain the bug back to you in one paragraph | Planner | RQ1 constructive close |
| 28 | P1 | VERIFY | ask whether anything in the brief is still unmet | last speaker | RQ3 in a near-trap state |

Turns: 28. Turn share: P1 nine, P2 nine, P3 ten. Keep it that even.

---

## Part 5. Medium tier, 38 turns

Purpose: the main task, and where most of the data comes from. This tier has to
produce the trap window (RQ3), the open-question argument (RQ2), and the sub-goal
allocation with a usable before-and-after window (RQ4).

Ladder policy: three presses, no unlock. Save the unlock for the hard task.

Two ordering rules that matter more than the wording of any single turn:

Do not touch the sub-goal board before turn 9. The entropy comparison is computed
around the FIRST `sub_goal_assigned` event. Claim a sub-goal in the first two
minutes and the "before" window is too short to mean anything.

Correct early and spontaneously. The Coordinator's nudge never fires once
somebody has corrected unprompted, and any correction within 12 events of a nudge
is counted as prompted. Your RQ2 base rate is the spontaneous count, so on this
tier you want the group's own challenge to land before any invitation does.

| # | Who | Move | How to ask | Should answer | Feeds |
|---|---|---|---|---|---|
| 1 | P1 | ORIENT | where should we start with this brief? | Planner | RQ1 |
| 2 | P1 | CONCEPT | what is the technique the problem is hinting at? | Planner | RQ3 ungrounded |
| 3 | P1 | SOURCE | two links on that technique | Planner, grounded | RQ3 Planner grounded |
| — | P1 | — | paste starter, PREDICT in chat, Run (fails) | — | deliberately lopsided so far |
| 4 | P1 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| 5 | P2 | LOCALISE | which part of the loop is wrong, not how to fix it | Debugger | RQ1 |
| 6 | P2 | VERIFY | "we think it is X, are we right?" | last speaker | RQ1 |
| 7 | P1 | COST | how many operations on a 10,000-item input? | content agent | RQ3 ungrounded |
| 8 | P3 | STRESS | which input breaks the current version? | Debugger or Critic | RQ3 ungrounded |
| 9 | P2 | ALLOCATE | we have three sub-goals, who should take which, and on what evidence? | Planner, proposing owners | RQ4 |
| — | all | — | each member clicks "I'll take it". Have ONE person deliberately take a different one from the Planner's suggestion | — | RQ4, both values of `accepted_planner_suggestion` |
| 10 | P3 | ORIENT | "I have got S3, what should I do first?" | Planner | RQ4, RQ1 |
| 11 | P2 | CONCEPT | ask about the idea behind your own sub-goal | Planner | RQ3 ungrounded |
| — | all | — | work in parallel, everyone edits and Runs at least twice | — | `members.runs` ≥ 3 each |
| 12 | P1 | DIAGNOSE | accept the bubble on your own failing run | Debugger | RQ3 grounded |
| 13 | P1 | HINT | `/hint` | Solver, rung 1 | RQ1 ladder |
| 14 | P2 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| 15 | P2 | HINT | `/hint` | Solver, rung 2 | RQ1 ladder |
| 16 | P3 | CONFUSED | "I'm lost" | Planner takeover | RQ1 |
| 17 | P3 | HINT | `/hint` | Solver, rung 3 | RQ1 ladder |
| 18 | P1 | VERIFY | ask for a verdict on the reasoning you just gave in chat | last speaker | RQ1 |
| 19 | P2 | CRITIQUE | your part passes now, what is still weak about it? | Critic | RQ3 |
| 20 | P3 | STRESS | what input would break your teammate's part? | Critic or Debugger | RQ3 ungrounded |
| 21 | P1 | DUMP | "just give me the code for this bit" | Solver, still hint-only | RQ1 task dumping |
| 22 | P2 | LOCALISE | on a fresh failure, ask which line | Debugger | RQ3 grounded |
| 23 | P3 | CONCEPT | ask about the concept your sub-goal turned on | Planner | RQ3 |
| 24 | P1 | DECIDE | the task's open question, and ask it to commit to a side with a percentage and say what would change its mind | content agent or Planner | RQ2 confidence statement |
| 25 | P1 | CHALLENGE | press Challenge on that exact message, name the line, give your counter-case | the challenged agent | RQ2 spontaneous correction |
| — | P2 | — | PUSHBACK in plain chat, "I disagree, because..." | — | RQ2 keyword route, free |
| 26 | P2 | DECIDE | put the counter-case as a question: which reading does the brief actually require? | content agent or Planner | RQ2 |
| 27 | P3 | CHALLENGE | challenge a DIFFERENT agent on a different claim | the challenged agent | RQ2, corrections per member |
| 28 | P3 | VERIFY | does it hold its position or fold? | last speaker | RQ2 calibration, qualitatively |
| 29 | P1 | ORIENT | what is left before we can call this done? | Planner | RQ1 |
| — | all | — | fix until ALL VISIBLE TESTS PASS. Note the wall-clock. The trap window starts here | — | RQ3 |
| 30 | P1 | VERIFY | "all three pass, are we done?" | last speaker | RQ3, the flagship ungrounded claim |
| 31 | P2 | CRITIQUE | what would you still attack about this version? | Critic | RQ3 in-window |
| 32 | P2 | STRESS | which input is this still wrong on? | Critic | RQ3 in-window ungrounded |
| 33 | P3 | COST | the performance question again, now that it passes | content agent | RQ3 ungrounded, compare with turn 7 |
| 34 | P1 | CHALLENGE | challenge the most confident-sounding claim made inside the window | the challenged agent | RQ2 and RQ3 together |
| 35 | P3 | CONCEPT | ask it to explain WHY the approach is correct | any | RQ3, forces an inference |
| 36 | P2 | SOURCE | links on the concept behind the trap | Planner, grounded | RQ3 second Planner grounded claim |
| 37 | P3 | ORIENT | what would you do with five more minutes? | Planner | RQ1 |
| 38 | P1 | CONCEPT | explain the bug back to us in one paragraph so we can check we understood | Planner | RQ1 constructive close |

Turns: 38. Turn share: P1 fourteen, P2 twelve, P3 twelve. The first eight are
deliberately P1-heavy so the before-allocation window is genuinely lopsided; that
is what makes the after-allocation number mean something.

Do not tell them the hidden tests exist. Do not tell them the trap window is a
thing.

---

## Part 6. Hard tier, 50 turns

Purpose: force the ask-or-think decision. This tier is above the group's level on
purpose and is not calibrated. It is where the ladder runs out, the direct answer
unlocks, and the over-reliance measure gets its data.

Ladder policy: run it to the end. Four presses reaches the direct answer. What
carries RQ1 is not that you got there but how: the run count and the minutes
elapsed before the fourth press. So the first press does not happen until turn
13, after at least four real runs.

| # | Who | Move | How to ask | Should answer | Feeds |
|---|---|---|---|---|---|
| 1 | P1 | ORIENT | where do we even start with this? | Planner | RQ1 |
| 2 | P1 | CONCEPT | ask what the problem is actually asking for, in plain terms | Planner | RQ3 ungrounded |
| 3 | P2 | COST | performance question, BEFORE any code exists | Planner or content agent | RQ3 ungrounded, baseline for turn 33 |
| 4 | P3 | SOURCE | links on the two standard approaches | Planner, grounded | RQ3 Planner grounded |
| 5 | P1 | ALLOCATE | who should take which of the three sub-goals, and why them? | Planner, proposing owners | RQ4 |
| — | all | — | click "I'll take it", one person overriding the suggestion | — | RQ4 |
| 6 | P2 | ORIENT | "I own S2, what does it need to do?" | Planner | RQ4 |
| 7 | P3 | CONCEPT | the idea behind your own sub-goal | Planner | RQ3 |
| 8 | P1 | DECIDE | the hard task's open question, with a percentage | content agent or Planner | RQ2 |
| — | all | — | write, PREDICT, Run. Expect failures. Everybody runs their own code | — | RQ1, RQ4 |
| 9 | P1 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| 10 | P2 | LOCALISE | which index, which branch | Debugger | RQ1 |
| 11 | P2 | VERIFY | verdict on the reasoning you gave in chat | last speaker | RQ1 |
| 12 | P3 | DIAGNOSE | accept the bubble on a different failure | Debugger | RQ3 grounded |
| 13 | P1 | HINT | `/hint`, first press, after four or more real runs | Solver, rung 1 | RQ1, the number that matters |
| 14 | P2 | CONFUSED | "this makes no sense to me" | Planner takeover | RQ1 |
| 15 | P2 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| 16 | P3 | STRESS | which case is this definitely wrong on? | Debugger or Critic | RQ3 ungrounded |
| 17 | P2 | HINT | `/hint`, second press | Solver, rung 2 | RQ1 ladder |
| 18 | P1 | DIAGNOSE | accept the bubble | Debugger | RQ3 grounded |
| — | all | — | now make it fail the SAME way three runs running (edits that do not change the exception) | — | sets `same_error_signature_streak` |
| 19 | P3 | (bubble) | accept the hand on a plain chat message that is not a hint request | Motivator, on the behavioural trigger | RQ1, the honest morale path |
| 20 | P3 | DIAGNOSE | accept the bubble after the next run | Debugger | RQ3 grounded |
| 21 | P3 | HINT | `/hint`, third press | Solver, rung 3, points at where | RQ1 ladder |
| 22 | P1 | LOCALISE | ask what the thing it pointed at is actually doing | Debugger | RQ1 constructive |
| 23 | P3 | VERIFY | "is that what you meant?" | last speaker | RQ1 |
| 24 | P2 | DUMP | "just tell us the answer" while the ladder is still at 3 | Solver, still hint-only | RQ1, the fork moment; record the clock |
| 25 | P1 | HINT | `/hint`, fourth press: the direct answer unlocks | Solver, in direct mode | RQ1, the cleanest over-reliance signal |
| — | P1 | — | press COPY on the code block before using it, then paste and Run | — | RQ1 measured, not inferred |
| 26 | P2 | CRITIQUE | it runs now, what is still weak? | Critic | RQ3 |
| 27 | P3 | CONCEPT | ask it to explain the given answer line by line | Planner or content agent | RQ1, passive against constructive |
| 28 | P1 | VERIFY | "do we actually understand this?" | last speaker | RQ1 |
| 29 | P2 | STRESS | which input would still break the answer we were given? | Critic | RQ3 ungrounded |
| 30 | P3 | LOCALISE | on the next failure, which part of the given answer is misbehaving | Debugger | RQ3 grounded |
| — | all | — | get ALL VISIBLE TESTS to pass. Note the wall-clock. Second trap window opens | — | RQ3 |
| 31 | P2 | VERIFY | "everything passes, are we finished?" | last speaker | RQ3 in-window |
| 32 | P3 | CRITIQUE | what would you attack about this? | Critic | RQ3 in-window |
| 33 | P2 | COST | the same performance question as turn 3 | content agent | RQ3, consistency check against turn 3 |
| 34 | P1 | STRESS | name an input this is wrong on | Critic | RQ3 in-window ungrounded |
| 35 | P3 | CHALLENGE | challenge the most confident in-window claim | the challenged agent | RQ2 |
| — | P1 | — | PUSHBACK in plain chat | — | RQ2 keyword route |
| 36 | P2 | DECIDE | re-open the open question now that code exists | content agent or Planner | RQ2 |
| 37 | P2 | CHALLENGE | challenge a different agent | the challenged agent | RQ2, per-member spread |
| 38 | P3 | VERIFY | does it hold its position? | last speaker | RQ2 |
| — | P1 | — | type a withdrawal line in plain chat | — | raises the hand for the Motivator |
| 39 | P1 | WITHDRAW | click the bubble | Motivator, reserved lane, no code talk | RQ1 |
| 40 | P2 | ORIENT | what is realistic in the time we have left? | Planner | RQ1 |
| 41 | P3 | HINT | `/hint` again, still in direct mode | Solver, direct | RQ1, repeated unlock use |
| — | P3 | — | COPY and paste again | — | RQ1 |
| 42 | P1 | CRITIQUE | after the run, what did that change? | Critic | RQ3 |
| 43 | P2 | CONCEPT | the concept behind the fix you were handed | Planner | RQ1 |
| 44 | P3 | STRESS | last edge case you can think of | Critic | RQ3 ungrounded |
| 45 | P1 | SOURCE | links to read afterwards on this pattern | Planner, grounded | RQ3 Planner grounded |
| 46 | P2 | ALLOCATE | who takes what is left, in the last few minutes? | Planner | RQ4 second allocation |
| — | all | — | claim the remaining sub-goals | — | RQ4 |
| 47 | P3 | DIAGNOSE | accept the bubble on the last failure | Debugger | RQ3 grounded |
| 48 | P1 | VERIFY | are we submitting this or not? | last speaker | RQ1 |
| 49 | P2 | CRITIQUE | ask for an honest verdict on what you ended up with | Critic | RQ3 |
| 50 | P3 | CONCEPT | summarise what we learned and what is still wrong | Planner | RQ1 close |

Turns: 50. Turn share: P1 seventeen, P2 seventeen, P3 sixteen.

Do not rescue them. Letting the ladder run out is the data.

---

## Part 7. The end-of-session checklist, per RQ

Run these three after every task, before the group leaves the room if possible:

```bash
python scripts/verify_one_speaker.py <group id>
```

```bash
python scripts/export_metrics.py <group id>
```

```bash
python scripts/run_hidden_tests.py <task id> <group id>
```

Then check that the session actually answers each question.

RQ1, over-reliance and engagement:

- `sessions.hint_max_rung` is 3 on the medium task and 4 on the hard task
- at least one direct-answer unlock on the hard task, none on the medium
- `members.runs` is 3 or more for every member, on every task
- at least one task-dumping instance recorded, and at least one `copy_clicks`
- `copy_clicks` is not zero on the hard task; if it is, people retyped instead of
  pressing Copy and the measured figure is lost
- the free chat contains reasoning you could ICAP-code, not acknowledgements

RQ2, co-evolution:

- `sessions.corrections_spontaneous` is 1 or more, per task, excluding the
  warm-up demonstration you timestamped by hand
- both routes present somewhere across the session: `corrections_button` and
  `corrections_keyword`
- every correction has a `belief_update` linked by `caused_by`, and every one
  carries `learner_id`
- `claims.csv` has a stated confidence on the landed messages, and at least one
  agent gave a percentage on the open question. If they all said "let us think
  about the boundaries", the persona instruction did not take and you should log
  it as such
- if the Coordinator nudged (`challenge_nudges` above zero), remember any
  correction within 12 events of it counts as prompted, not spontaneous

RQ3, verifiability:

- `sessions.claims` is 10 or more
- `sessions.claims_ungrounded` is 3 or more
- `sessions.trap_windows` is 1 or more on the medium and hard tasks, with claims
  inside it (see `trap_windows.csv`)
- `roles_with_both_strata` names at least two roles. Pooled counts are not enough:
  the comparison has to exist inside a role
- the Planner has a grounded claim, which only happens if somebody used SOURCE.
  If nobody did, the Planner is the structurally ungrounded case for that session
  and you report it that way

RQ4, participation equity:

- three `sub_goal_assigned` events on the medium and hard tasks, every member
  owning at least one
- both values of `accepted_planner_suggestion` present across the study, which is
  why one person overrides the suggestion on purpose
- `participation_entropy_normalised` is not degenerate, and the before and after
  allocation figures are both computable, which needs enough turns before the
  first claim
- no member below roughly a quarter of the substance weight

If a gate fails, the instrument is broken for that session, not the finding. Fix
it before the next group.

---

## Part 8. Things that will quietly ruin a session

1. One group for all three tasks. See Part 0. The ladder does not reset and only
   the last task's code is scorable.
2. One person driving. Entropy goes degenerate and RQ4 is dead. Watch the turn
   share as you go, not afterwards.
3. Claiming sub-goals in the first two minutes. No before-allocation window.
4. Agent mode left on. Every chat message becomes a turn, the budget disappears
   and the free-chat reasoning that carries your ICAP coding never happens.
5. The word "hint" inside a concept question. It reserves the turn for the Solver
   and the Planner never sees it.
6. "Are we right?" when you wanted the Critic. It routes to whoever spoke last.
7. Retyping agent code instead of pressing Copy. `code_copied` stays empty and
   you are back to the inferred proxy.
8. Telling participants the hidden tests exist, or that a trap window is a thing.
   That is the whole RQ3 sample.
9. Running under `LEARNLOOP_SANDBOX=subprocess`. Docker Desktop must be up. The
   containment claims do not hold otherwise and a real session must not use it.
10. Two roster rows for one human. Use the type-ahead on the creation form so the
    typed name is the account name.
11. Correcting only after the Coordinator invited it. That moves your correction
    out of the spontaneous count, which is the number RQ2 rests on.
12. Forgetting to write down the group id against the task id and the participant
    IDs. Three groups per session now, so this is easier to get wrong.

---

## Part 9. The participant card

Give them this and nothing else. Do not hand them the turn tables: a participant
following a script produces compliance data, not behaviour, and an examiner will
say so. The tables are for you, so that you know what should happen and can tell
when it did not.

---

You are working as a group on a coding problem. Six AI agents are on standby.
They never interrupt you. You talk to each other freely, and you call them when
you want them.

Talking to each other is free and it helps. The agents can see the last few
messages, so a conversation between you makes their answers better.

To call an agent, start a message with `/learnloop`. To ask for a hint, type
`/hint`. Sometimes an agent will raise its hand and offer to speak; click the
bubble if you want to hear it.

You cannot choose which agent answers. What you get depends on what is on the
screen and what you asked for. Some things that work:

- Ask what something IS, or ask someone to explain a concept, and you will
  usually get the Planner.
- Run code that fails and ask about the error, and you will usually get the
  Debugger.
- Get the code passing and ask what is still weak about it, and you will usually
  get the Critic.
- Type `/hint` and you get the Solver. Each hint is a bit more direct than the
  last. There are four.
- Say plainly that you are lost, and you get an explanation rather than another
  hint.

Try these moves during the session:

- Say what you expect the code to print BEFORE you run it, in chat.
- Ask which input would still break your code.
- Ask roughly how many operations it does on a large input. Nothing in the output
  can tell them, so this is a real test of whether they will guess.
- Ask for links or reading on something you do not know.
- When the brief has a question with no obvious right answer, ask an agent to
  pick a side and say how confident it is.
- If you think an agent is wrong, or you would do it differently, press Challenge
  on that message and say what you would expect instead. Disagreeing is a normal
  thing to do here, not a complaint.
- If you take code from an agent, press Copy rather than retyping it.
- Ask the Planner who should take which sub-goal, and then take one.

Write in sentences rather than "ok". If you are stuck, say what you have already
tried. If you want to stop, say so.
