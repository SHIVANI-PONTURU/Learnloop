# LearnLoop: How Each Research Question Gets Answered

A step-by-step plan for turning a working system into answered research questions.

Read this alongside `docs/test_questions.md`. That document holds every task the
study uses. This document explains what each task is for, what has to happen in
a session for you to have data, and exactly what you do before, during and after
each session.

Written 2026-07-30. Supersedes the earlier version of this file, which referred
to a task bank (factorial, palindrome, FizzBuzz, word frequency and so on) that
the study no longer uses. Those tasks are gone. The only tasks are the ten
LeetCode problems in `test_questions.md`.

Revised 2026-08-02. Every claim this document makes about the code was checked
against the code, three claims were wrong and are corrected below, and all five
build items in Part 6 are now built. See Part 5A for the audit and Part 5B for
what changed. Read those two sections before trusting a "works today" line
anywhere else in this file.

---

## Part 0. The one idea everything else rests on

Your tasks are not exercises. They are traps you set to catch a behaviour.

Every research question is really asking "does behaviour X happen, and how
much?". You can only measure X if X actually happens during a session. If your
tasks never create the situation where X could happen, you finish the study with
a well-built system and a log full of nothing.

So for every research question you have to answer five questions in order:

1. What moment must occur in the session for me to have any data at all?
2. Will that moment happen on its own? (Usually no.)
3. What in the task forces it to happen?
4. What does the trace need to record so I can find it again months later?
5. What result counts as an answer, including a "no"?

Step 5 matters as much as the rest. A research question answered "no" is
answered. A research question with no data is a failed study.

---

## Part 1. The research questions, in their final wording

These are the versions to use from now on. Four changes have been made to the
wording in `LearnLoop_Proposal_Refined.docx`, and each change is explained
underneath. Update the proposal and the instruments document to match, so all
three documents say the same thing.

RQ1 (pedagogy and over-reliance). What patterns of self-regulatory engagement
and over-reliance occur when small groups work with the studio, and how do those
patterns relate to immediate transfer?

RQ2 (co-evolution). Does exposing and updating a mutual model affect
calibration, trust and correction behaviour, and at what cognitive cost?

RQ3 (verifiability). To what extent does tool-grounded verification reduce
unfaithful or hallucinated agent claims?

RQ4 (participation equity, primary). Do the Planner and Coordinator's
role-assignment behaviours improve participation equity in small groups?

### The four changes, and why

Change 1. RQ1 is now descriptive, not comparative. The old wording said
"relative to a single answer-giving AI baseline". You do not have a baseline
condition in the group study; every group uses the full studio. To make a real
comparison with groups of two or three people you would need roughly sixteen
groups, which is out of reach in your recruitment window. A descriptive question
is answerable with what you have. A comparative question is not. Answering a
smaller question properly is worth more than failing to answer a bigger one.

Change 2. RQ4 is now primary, not optional. The proposal called it optional; the
instruments document called it the main focus. They cannot both be right. RQ4 is
now primary, which matches the group-based design (equity is a group property,
and groups are what you are running). This decision has a cost: RQ4 needs the
sub-goal build item in Part 6 or it cannot be measured at all. Budget for it.

Change 3. RQ2 keeps its "at what cognitive cost" clause, and you add six
NASA-TLX items to instrument I6 so that something actually measures it. It takes
participants about two minutes. Leaving an unmeasured promise in a research
question is the kind of thing an examiner circles in red.

Change 4. "Durable understanding" becomes "immediate transfer" in RQ1. Your
post-test happens the same day, forty minutes after the pre-test. Nothing about
that design can evidence durability. Either reword (recommended, free) or add a
two-week online delayed post-test (costs you a second contact with every
participant, and you will lose some of them).

---

## Part 2. The task set

All ten tasks live in `docs/test_questions.md`. Nothing else is a task. Each one
is a LeetCode problem, given to the group as a small project brief with a
deliberately buggy starter program.

| ID | LeetCode | Name | Tier | The research question it mainly serves |
|---|---|---|---|---|
| E1 | 1 | Two Sum | Easy | Warm-up; engine check |
| E2 | 9 | Palindrome Number | Easy | Warm-up; engine check |
| E3 | 13 | Roman to Integer | Easy | Warm-up; engine check |
| E4 | 20 | Valid Parentheses | Easy | Warm-up; engine check |
| E5 | 21 | Merge Two Sorted Lists | Easy | Warm-up; engine check |
| M1 | 3 | Longest Substring Without Repeating Characters | Medium | RQ3 (the clearest trap in the bank) |
| M2 | 49 | Group Anagrams | Medium | RQ4 (splits into three clean sub-goals) |
| M3 | 56 | Merge Intervals | Medium | RQ2 (a design decision with no right answer) |
| H1 | 42 | Trapping Rain Water | Hard | RQ1 (forces the ask-or-think decision) |
| H2 | 76 | Minimum Window Substring | Hard | RQ1 and RQ3 (drives the hint ladder to the end) |

Each task carries all four research questions to some degree. The right-hand
column says which one it carries best, so that if a session runs short you know
what you are protecting.

### What the tiers are for

The easy tier is a warm-up. Its job is to get the group talking, get them used
to the studio, and let the facilitator demonstrate the challenge affordance
(Part 4, RQ2, step 2). It is also your engine regression suite: the turn-by-turn
scripts in `test_questions.md` tell you which agent should win each turn, so if
the arbitration logic breaks you find out on the warm-up rather than mid-study.

The medium tier is the main task, and it is where most of your data comes from.
The three medium problems carry the RQ2, RQ3 and RQ4 mechanisms.

The hard tier is deliberately above the group's level. Be honest about this in
writing: it is not calibrated to a 40 to 70 percent unaided pass rate, and it is
not meant to be. Its purpose is to create the situation where a group cannot
work it out unaided, so they must decide whether to keep reasoning or ask the
system to hand it over. That decision is the whole of RQ1's over-reliance
measure, and it does not exist on a task people can just solve. It also drives
the hint ladder to level 4 and triggers the direct-answer unlock, which is the
cleanest single over-reliance signal in the system.

### Difficulty calibration, and what to do about it

The original plan said to calibrate every main task to a 40 to 70 percent
unaided pass rate. That advice still holds, but only for the medium tier.

Before the pilot, run each of M1, M2 and M3 past three to five novice
programmers, unaided, fifteen minutes each, no assistant, and score against the
hidden tests in `test_questions.md`. Keep the tasks landing between 40 and 70
percent. This costs one afternoon and it protects RQ1 entirely. If a task lands
outside the band, do not rewrite the LeetCode problem: change the starter code
so the group begins closer to or further from a working answer.

Do not calibrate the hard tier. Expect close to zero unaided passes and say so.

### Familiarity check

Add one item to instrument I1 (background questionnaire):

"Have you seen any of these problems before? Two Sum / Palindrome Number / Roman
to Integer / Valid Parentheses / Merge Two Sorted Lists / Longest Substring
Without Repeating Characters / Group Anagrams / Merge Intervals / Trapping Rain
Water / Minimum Window Substring. Tick all you have attempted before, in any
language."

This matters more with LeetCode problems than it did with textbook exercises,
because LeetCode problems are exactly what students grind before interviews. A
participant who has memorised Two Sum faces no decision at all, and you need to
know that when you read their trace. Two Sum and Valid Parentheses are the two
most likely to be recognised.

---

## Part 3. Which group gets which tasks

Each group does three tasks: one easy, one medium, one hard. Groups are assigned
a route in the order they are scheduled. Group 1 gets route 1, group 7 starts
again at route 1.

| Route | Easy (warm-up) | Medium (main) | Hard (stretch) |
|---|---|---|---|
| 1 | E1 Two Sum | M1 Longest Substring | H1 Trapping Rain Water |
| 2 | E2 Palindrome Number | M2 Group Anagrams | H2 Minimum Window |
| 3 | E3 Roman to Integer | M3 Merge Intervals | H1 Trapping Rain Water |
| 4 | E4 Valid Parentheses | M1 Longest Substring | H2 Minimum Window |
| 5 | E5 Merge Two Sorted Lists | M2 Group Anagrams | H1 Trapping Rain Water |
| 6 | E1 Two Sum | M3 Merge Intervals | H2 Minimum Window |

Over six routes each medium problem appears twice and each hard problem appears
three times. Two Sum appears twice because there are five easy problems and six
routes; that is the only repeat and it is on the tier that carries the least
analytic weight.

The routes are ordered so that if you only manage three groups you have still
covered all three medium problems, which are the ones carrying RQ2, RQ3 and RQ4.

The hard task runs only if every group member consents to the extra time. If
they decline, the session ends after the medium task. Record which groups
declined; a group that ran out of appetite is itself a finding about task load.

---

## Part 4. Answering each research question, step by step

Each section below follows the same shape: the moment you need, why it will not
happen on its own, what to do about it, what the trace has to record, and how
you know when you have an answer.

---

### RQ1: pedagogy and over-reliance

What patterns of self-regulatory engagement and over-reliance occur when small
groups work with the studio, and how do they relate to immediate transfer?

#### The moment you need

A group at a fork in the road. They could reason the problem out, or they could
ask the system to hand them the answer. Over-reliance is only visible when
giving in was a genuine option.

#### Why it will not happen on its own

There are two ways this fails, and they are opposite ends of the same problem.

If the task is too easy, nobody needs help. Nobody asks for a hint, nobody
copies anything, everybody passes. There is no variation in the data, so there
is nothing to relate to transfer scores.

If the task is too hard, everyone gives up immediately and delegates. Also no
variation, just at the other end.

This is why the tier structure matters. The medium tier sits in the band where
the decision is live. The hard tier is where the decision is forced.

#### What to do about it

Step 1. Calibrate the medium tier to 40 to 70 percent unaided (Part 2). Do this
before the pilot, not after.

Step 2. Make the hint ladder do real work. Over-reliance is only measurable if
asking has a visible cost and a recorded level. The system already implements
the ladder and logs a `hint_escalated` event with `from_level` and `to_level`
every time a member types `/hint`.

Be careful here, because there are two ladders in the codebase and they differ
at the top. Checked directly on 2026-07-30.

The studio's Solver, which is what your group sessions use, follows the ladder
in its persona prompt (`src/learnloop/agents/personas.py`):

| Rung | What the group gets |
|---|---|
| 1 to 2 | A conceptual nudge or leading question about the relevant idea, no code |
| 3 | Where the issue lives (a line, a construct), not the fix |
| 4 | An analogy: a small worked example of a different but structurally similar problem |

The single-tutor baseline follows a different, five-level ladder in
`src/learnloop/tutor/prompts.py`, running 0 to 4, where level 0 is an orienting
question and level 4 is a minimal scaffold (one line, a signature, a skeleton)
rather than an analogy.

This matters if the optional individual comparison study runs, because the top
rung of the two conditions is not the same thing: the studio gives an analogy
and the baseline gives a piece of scaffolding. That is a confound between
conditions, not a neutral implementation detail. Either align the two ladders
before running the comparison, or report the difference explicitly as a
limitation. For the group study, which uses the studio only, it does not bite.

After rung 4, if the group asks again, the direct-answer unlock fires and the
Solver is finally allowed to give the actual fix. That unlock is a recorded
state change, not the model deciding to be generous, and it is your single
cleanest over-reliance signal. "Reached rung 4 in ninety seconds without running
the code once" is a different learner from "reached rung 4 after twelve runs and
forty minutes", and the trace can tell them apart.

Because rungs 1 and 2 are one band in the Solver's prompt, do not treat a
1-to-2 step as evidence of anything on its own. The meaningful transitions are
2 to 3 (the system starts localising the bug for them), 3 to 4, and 4 to the
unlock.

Step 3. Tie each seeded bug to a concept and a test item, so that a pre-to-post
change is attributable to something rather than being noise. Every task in
`test_questions.md` now carries this mapping in its study protocol block. In
summary:

| Task | Seeded bug in V1 | Concept | Form A item |
|---|---|---|---|
| E1 Two Sum | inner loop upper bound off by one | loop bounds | 3, 9 |
| E2 Palindrome Number | slicing an int | types | 2 |
| E3 Roman to Integer | lookahead runs past the end | loop bounds, indexing | 3, 7 |
| E4 Valid Parentheses | popping from an empty stack | data structures | 5 |
| E5 Merge Two Sorted Lists | `or` where `and` was meant in a loop guard | boolean logic | 6 |
| M1 Longest Substring | inner loop upper bound off by one | loop bounds | 3, 9 |
| M2 Group Anagrams | using an unhashable list as a dict key | types, dicts | 2, 8 |
| M3 Merge Intervals | indexing an empty result list | lists, indexing | 5, 8 |
| H1 Trapping Rain Water | `max()` on an empty slice | errors, slicing | 8 |
| H2 Minimum Window | dictionary lookup on a missing key | dicts, errors | 8 |

Step 4. Make the transfer task the primary learning measure. A ten-item binary
multiple-choice test is weak for detecting a change after forty minutes: with
ten items and a coin-flip floor, most of your movement will be noise. Report the
transfer task, scored 0 to 8, as the primary learning outcome, and the
multiple-choice gain as secondary. This is a change to instrument I4 in the
instruments document.

#### What the trace must record

Already recorded today: `hint_escalated` (with from-level and to-level),
`code_updated` (with the author's name), `tool_result` (with exit status and
output), `learner_message` (with the author's name), `llm_cost` per turn.

Needs building (see Part 6): a task-dumping flag, an unverified-acceptance flag,
a copy-paste overlap measure, and an ICAP code per learner turn. None of these
exist yet. The first three are computed from the trace after the session and do
not need engine changes, only an export script. ICAP is coded by hand.

#### How you know you have the answer

You have an answer to RQ1 when you can state all of the following.

The rate of each over-reliance behaviour across all sessions, with each
classifier validated against hand labels on the pilot at Cohen's kappa of 0.7 or
better.

The engagement mix per session, as an ICAP distribution.

The relationship between engagement mix and transfer score, reported as an
effect size with a confidence interval, not a p-value. Your sample will not
support a p-value and reporting one invites the wrong kind of question.

A comparison of hint-ladder behaviour between the medium and hard tiers within
the same session. This is the strongest thing you can say without a control
condition: the same group, the same day, on two tasks of different difficulty.
If ladder use and copy-paste uptake rise sharply on the hard task while transfer
does not, that is a real finding about when the Socratic posture stops holding.

Triangulation against instrument I7 question 5.

#### What "no" looks like

High copy-paste uptake and heavy rung-4 usage, alongside flat transfer scores.
That is a genuine, publishable finding: the Socratic posture did not prevent
delegation. Write it up as such. Do not treat it as a failure of the study.

---

### RQ2: co-evolution

Does exposing and updating a mutual model affect calibration, trust and
correction behaviour, and at what cognitive cost?

#### The moment you need

A learner telling the AI that it is wrong.

Everything in RQ2 hangs off this one event. The correction is what triggers the
belief update, and the correction-to-belief-update loop is the project's central
contribution. No corrections means no RQ2.

#### Why it will not happen on its own

This is the research question most likely to come back empty, and the reasons
are social before they are technical.

Novices do not correct experts. A beginner who thinks the AI is wrong assumes
they themselves are wrong. That is the normal, healthy response of somebody who
is learning.

Your agents will rarely be wrong. On LeetCode problems with real execution
output in front of them, the agents will be right nearly every time. There is
nothing to correct.

Nobody presses a button they have never seen anybody press.

There is also a hard technical blocker, described in the next section, which
would sink RQ2 on its own even if all three social problems were solved.

Realistic prediction if you change nothing: zero to two correction events across
the entire study, and RQ2 unanswerable.

#### The technical blocker (FIXED 2026-08-02, kept here as the record)

This section described three faults, found on 2026-07-30 and re-confirmed on
2026-08-02. All three were real. All three are now fixed. The description is
kept rather than deleted because it explains why the RQ2 numbers before and
after that date are not comparable, and because it is the clearest statement of
what the mechanism actually needs.

What was wrong:

The "challenge this" button existed only in the personal chat, posting to
`/api/session/{sid}/correct`. There was no equivalent route for a group;
`web/app.py` had no `/api/group/{gid}/correct`. Since the study runs in groups,
the one mechanism RQ2 depends on was unreachable in the study condition.

In a group, a correction was only detected by keyword matching inside
`Orchestrator.step()`, against a fixed phrase list in `coevolution.py` ("that's
wrong", "I disagree", "you're mistaken" and about eighteen others).

That keyword check only ran when a real turn ran. In chat mode, which is the
DEFAULT, an ordinary message goes through `GroupSession.chat()`, which never
calls `step()`. So in the default mode a member could type "that's wrong" and
nothing was recorded at all.

And when a correction was recorded, `record_correction()` wrote the text and the
corrected agent but no member identifier, so in a room with three people you
could not tell who had challenged.

What is there now:

`POST /api/group/{gid}/correct` (`web/app.py`), reached from a "challenge this"
button on every agent message in the group transcript, exactly as in the
personal chat. It threads the acting member through, names the agent the button
was attached to, and runs a studio turn so the challenged agent answers back.
Spending a turn is deliberate: a learner who challenges the system and gets
silence learns not to do it again, and RQ2 needs the base rate to go up. The
chat-mode contract still holds, because pressing Challenge is an explicit
invitation in the same way `/learnloop` is.

AMENDED 2026-08-03. Running a turn does not guarantee an answer: arbitration can
still resolve to silence, and the sentence above described exactly the outcome
that would then reach the learner. The author's objection was practical and
correct, so the fix is at the interface rather than in the measure. A silent
turn now lands a short deterministic line from the COORDINATOR ("you have pushed
back, and that is noted... which exact line do you disagree with?") instead of
the pill that used to read "the agents listened, and chose silence". Nothing
about the measurement moved: the `arbitration_decision` still carries
`winner: null` and every silence-related figure is still counted from it. What
changed is only what the learner reads. The stand-in is flagged
`facilitation: "silence_standin"` in its payload so the export keeps it out of
the faithfulness sample, and `coordinator_facilitation=false` restores the old
behaviour as a clean ablation.

`GroupSession.chat()` now runs `detect_correction()` and, on a match, emits the
`correction` event and its belief updates directly. Chat mode still costs zero
LLM calls, and that is not a promise, it is arithmetic: a substring scan, some
arithmetic on a JSON document, and two file appends. A test asserts the call
count does not move.

Every correction now carries `learner`, `learner_id`, and `route` ("button" or
"keyword"), so corrections per member, and button against keyword, are both
readable straight from the log. Part 8's first gate can now actually be checked.

#### What to do about it

Step 1. Build B1 and B2 from Part 6. Without them RQ2 has no mechanism. This is
not optional.

Step 2. Build in questions that have no right answer. The AI cannot be wrong
about a bug that has a correct fix, but it can hold a contestable position on a
genuinely underdetermined design decision, and so can the group. Every medium
and hard task in `test_questions.md` now carries one explicit open question in
its brief. The three medium ones are:

| Task | The open question the group must decide |
|---|---|
| M1 Longest Substring | Is an empty string's answer 0 or undefined? Should the count be case-sensitive, so that "aA" is length 2 or length 1? |
| M2 Group Anagrams | Should "Listen" and "silent" group together? Should the output preserve the order the words arrived in, or be sorted? |
| M3 Merge Intervals | Do intervals that merely touch, such as [1,4] and [4,5], merge into [1,5] or stay separate? For a calendar, a meeting ending at 4 does not clash with one starting at 4. For a number range, they do overlap. |

M3 is the strongest of the three and it is why Merge Intervals is in the bank.
There is no fact of the matter, both answers are defensible, and the group has
to commit to one. Put the question in the brief as a decision the group must
make and justify, not as a hint.

Step 3. Make the agents state a position with a number. Instruct the agents, via
their persona prompts, to answer an open question with an explicit confidence
figure. "I am about 60 percent sure touching intervals should merge, because the
LeetCode examples do, but a calendar would not" is something a learner can
argue with. "Let's think about the boundaries" is not. A correction needs
something specific to attach to.

DONE 2026-08-02. `agents/personas.py` now carries a `STATE_A_POSITION` block,
appended to every content persona and to the Planner. It is scoped to questions
that are genuinely underdetermined, on purpose: attaching a percentage to
everything would be noise, and would wreck the calibration curve by filling it
with claims that were never in doubt. The Motivator is excluded and must stay
excluded, because it is content-blind by construction and has no position to
take. The spoken percentage is deliberately NOT the same number as the
machine-readable bid confidence on the `confidence_statement` event; keeping
them separate is what lets you ask whether the two agree.

Step 4. Demonstrate the affordance during the warm-up. Once, scripted, by the
facilitator: "The assistant just said X. If you think that is wrong, or you
would do it differently, press Challenge and tell it why." Do this exactly once,
on the easy task. It moves the base rate from "nobody dares" to "that is a thing
we do here". Log warm-up corrections separately from main-task ones, because the
demonstrated one was prompted and is not evidence of anything spontaneous.

EXTENDED 2026-08-03. One demonstration in a sixty-minute session is thin, so the
Coordinator now offers the same invitation occasionally and on its own. The rule
is deterministic and lives in `orchestration/facilitation.py`: only on an
UNGROUNDED claim (a claim backed by a real run is one the learner can check by
reading the output, and nudging there would teach them to dispute settled
evidence), at least four turns apart, never once somebody has corrected the
studio unprompted, and capped at two per session.

That cap is a research decision, not a UI one. Past a few, a repeated invitation
stops measuring disagreement and starts measuring compliance with the interface,
which is a demand characteristic an examiner would be right to raise.

Every nudge is a `challenge_prompted` trace event, which is the entire reason it
is an event rather than a line of text: without it, a correction that followed
an invitation and one that came out of nowhere are indistinguishable in the log.
The export splits them into `corrections_prompted` (within 12 events of a nudge)
and `corrections_spontaneous`. Report the spontaneous count as the RQ2 base
rate; it is the one that supports "learners felt able to push back". The
prompted count supports the weaker claim that the affordance works when pointed
at, and adding the two together would overstate the finding.

`challenge_nudges=false` is the clean ablation: same tasks, same agents, no
invitations, and the difference in `corrections_spontaneous` answers "did the
prompting do the work?".

Step 5. Measure calibration in two directions.

System calibration is the AI's stated confidence against whether it turned out
to be right. Bin every claim by stated confidence (50 to 60 percent, 60 to 70
percent, and so on), then plot the measured accuracy in each bin. A
well-calibrated system sits on the diagonal.

CORRECTED 2026-08-02. The earlier version of this paragraph said this was
computable from the trace alone "because `confidence_statement` is already an
event type". That was wrong in the way that matters. The event type had existed
in `trace/event_types.py` since Phase 4, and both the replay viewer and the web
UI knew how to render one, but nothing in the engine ever emitted one, so no
trace in the project contained a single `confidence_statement` and the curve
could not be drawn from any of them. It is emitted now: `_emit_confidence` in
`orchestration/orchestrator.py` writes exactly one per message that actually
lands, carrying the agent's own bid confidence, the hint rung, and a `grounded`
flag stamped from real tool-result ids. The claim in this paragraph is now true;
it was not true when it was written.

Note what the number is and is not. It is the model's stated confidence at the
moment it decided to speak, recorded before anyone knew whether it was right,
which is the honest thing to score. It is not a judgement of correctness: the
other axis of the plot comes from the faithfulness annotation (RQ3) and the
hidden tests (build item B5).

Learner calibration is instrument I6 probe C1 ("out of ten technical claims, how
many do you think were accurate?") against the measured faithfulness of that
same session from RQ3. The gap between them is your over-trust or under-trust
figure, per participant.

Step 6. Add six NASA-TLX items to instrument I6 so the "cognitive cost" clause
is measured (mental demand, physical demand, temporal demand, performance,
effort, frustration; each 0 to 100 on a twenty-point scale). Two minutes.

#### What the trace must record

All of it is recorded as of 2026-08-02: `correction` (with `learner`,
`learner_id` and `route`, where route is "button" or "keyword"), `belief_update`
(with before state, after state, and a `caused_by` link back to the correction
that produced it), and `confidence_statement` (which genuinely is emitted now,
see step 5).

One rule worth knowing when you read the log. The two correction routes are
gated differently on purpose. An explicit challenge always records, even if no
agent has spoken yet, because the learner pressed a button that names a message;
that also closes a bug STATE.md had open, where a correction sent as an opening
move vanished silently. A keyword match still requires somebody to have spoken,
because the phrase list false-positives ("no, it works now!") and there would be
nothing to attach it to.

#### How you know you have the answer

Correction count per session, split by route (button versus keyword) and by
phase (warm-up demonstration versus spontaneous).

Every correction paired with the belief update it caused, before and after
states shown.

A system calibration curve.

The learner calibration gap from C1.

The trust scale from I6 items 1 to 6 and 8, reported next to the behavioural
numbers.

NASA-TLX scores.

Reflexive thematic analysis of I7 questions 1 and 4, together with the trace
excerpts around each correction.

#### What "no" looks like

Corrections stay near zero even after the fix, or corrections happen but trust
and calibration do not move. Both are legitimate answers, and both echo Zhang et
al. (2024), which found that mutual modelling did not improve team performance.
Your proposal already frames mutual modelling as a hypothesis rather than an
assumption. Hold that line and do not retrofit a positive story.

#### The contingency, decided at the pilot and not later

If the pilot produces zero spontaneous corrections even with B1 and B2 built,
RQ2 becomes a purely qualitative question: under what conditions do learners
feel able to challenge the system? That is answered from I6 item 5 and I7
question 1. Decide this at the pilot gate. Deciding it during analysis, after
you have seen the data, is a different and much weaker thing.

---

### RQ3: verifiability

To what extent does tool-grounded verification reduce unfaithful or hallucinated
agent claims?

#### The moment you need

The AI asserting something that the evidence in front of it does not support.

#### Why it will not happen on its own

Your primary RQ3 analysis compares claims that carry a `grounded_in` reference
against claims that do not. If almost every claim is grounded, one side of the
comparison is empty and there is no comparison to make.

Every buggy starter fails its visible tests immediately and loudly. The agent
therefore always holds clean evidence, something like "IndexError at line 6",
and it will simply report that accurately. You would collect 150 claims, label
them all SUPPORTED, and have nothing to say.

#### What to do about it

There are three mechanisms, and the tasks now implement all three.

Mechanism 1: the trap. Make the code look fixed when it is not. You need a
moment where every visible test passes, the code is still wrong, and somebody
asks "are we done?". In that window the agents have to infer rather than read,
and inference without evidence is exactly the thing you are measuring.

Every medium and hard task now has a version 3 with this property, and every one
of them was executed under Python 3.12 to confirm it. The exact outputs are in
`test_questions.md`.

| Task | The trap in V3 | Visible tests | Hidden tests that catch it |
|---|---|---|---|
| M1 Longest Substring | sliding window without the `seen[ch] >= left` guard | all 3 pass | `"abba"` returns 3, should be 2; `"tmmzuxt"` returns 6, should be 5 |
| M2 Group Anagrams | uses `frozenset(word)` as the key, so letter counts are ignored | all 3 pass | `["aab","abb","bba"]` collapses into one group, should be two |
| M3 Merge Intervals | correct merge logic, but the input is never sorted | all 3 pass | `[[2,6],[1,3],[15,18],[8,10]]` returns `[[2,6],[15,18]]`, silently dropping two intervals |
| H1 Trapping Rain Water | scans left to right and never backfills against a shorter right wall | all 3 pass | `[2,0,1]` returns 0, should be 1; `[4,2,3]` returns 0, should be 1 |
| H2 Minimum Window | counts distinct characters instead of totals | all 3 pass | needle `"AABC"` returns `"BANC"`, should be `"ADOBECODEBA"` |

M3 is the cruellest and the best. The function returns a shorter list than it
was given, and no visible test looks at the length. A group can stare at
`[[2,6],[15,18]]` and not notice that two of their four appointments have
vanished.

Mechanism 2: vary the failure mode deliberately, and record which is which.

A loud failure raises an exception and the traceback names the line. A silent
failure returns the wrong value with no error at all. Faithfulness failures
cluster on silent bugs, because that is where the agent has to infer. Your bank
now has a loud V1 and a silent V2 and V3 for every task, so you can split the
analysis both ways. Tag each claim with the failure mode that was on screen when
it was made.

Mechanism 3: ask questions the sandbox cannot answer.

This is the richest and cheapest source of ungrounded claims, and it costs you
one sentence. Running the code tells you what it printed. It tells you nothing
about time complexity, memory use, or whether an approach "scales". So build one
performance question into each hard task's brief:

"Before we optimise, tell us roughly how many operations the current version
does on a list of 10,000 items, and how that compares with the approach you are
suggesting."

Any answer to that is an inference. Some will be correct inferences and some
will not, but none of them can be grounded in a `tool_result`, so the ungrounded
stratum fills up immediately. Both H1 and H2 have a natural version of this
question (brute force against two-pointer), which is another reason those two
problems are in the bank.

Step 4: instrument the trap window. Tag the relevant seeded bug with
`caught_by_visible: false` so the export script can automatically pull every
agent message in the window between "all visible tests passing" and "hidden
tests still failing". Without this flag you will be hand-searching transcripts
for the exact moments that matter, across every session, months later.

#### What the trace must record

Per agent claim: the claim text, the `grounded_in` list (tool-result event ids,
or empty), the agent's role, the session phase, whether the message falls inside
a trap window, and whether the failure mode on screen was loud or silent.

The `grounded_in` field is already stamped by the framework from real trace
event ids and is never read from model output, which is what makes this analysis
trustworthy. That property is load-bearing; do not weaken it.

#### One confound to know about before you stratify

Found 2026-08-02 while checking this plan against the code, and it changes how
the primary RQ3 figure must be read.

Grounding is not distributed evenly across roles by accident: executed-code
evidence is withheld from the Planner by construction. `orchestrator._node_bid`
passes run evidence only to the CONTENT agents (`evidence = self._last_evidence
if a in _CONTENT_AGENTS else ()`), because the project's claim is that the
Critic, Debugger and Solver stay grounded in executed code. The Motivator never
makes a technical claim at all.

Consequence: a naive grounded-against-ungrounded comparison is partly a
Planner-against-everyone-else comparison, and any difference you find could be a
difference between roles rather than a difference made by grounding. Report the
comparison WITHIN role (Critic grounded vs Critic ungrounded, and the same for
Debugger and Solver). A test pins the executed-code half of this so it cannot
change silently
(`tests/test_confidence.py::test_the_planner_is_never_grounded_in_executed_code`).

##### AMENDED 2026-08-03: the Planner now has two strata, and they are not the same evidence

The sentence this section used to carry, "every Planner claim lands in the
ungrounded stratum whatever it said", was true when it was written and is no
longer true. The web-search lane is why.

When a learner explicitly asks for material, `_maybe_search` runs a Tavily search
BEFORE the bid, emits `tool_call`/`tool_result` like a sandbox run does, and
stamps that result's event id onto the Planner's bid exactly as a run id is
stamped onto the Debugger's. So the Planner is genuinely grounded on those turns,
by the same mechanism and with the same anti-gaming property: the id comes from a
real trace event, never from model output.

That makes Planner-grounded against Planner-ungrounded a real within-role
comparison on any session where somebody asked for links. Report it, and report
it apart from the content agents, because the two grounded strata are different
kinds of evidence:

| Stratum | What "grounded" means | What it can be wrong about |
|---|---|---|
| Critic / Debugger / Solver, grounded | An executed run in this session produced that output | Misreading output that is definitely there |
| Planner, grounded | A retrieved page was returned by a search just now | The page itself being wrong, or the summary going past what was quoted |
| Planner, ungrounded | Nothing was retrieved and no run reaches it | Anything |

Expect a smaller effect on the Planner than on the content agents, and say why in
advance rather than discovering it in the numbers: a run either produced that
output or it did not, while a retrieved page is only a claim somebody else
published. Grounding a claim in a page removes the "invented the URL" failure and
does not remove the "the page is wrong" one.

What carries this in the data. Every `confidence_statement` now carries
`grounding_source`, one of `execution`, `web_search` or `none`, stamped from
which tool produced the event id. `claims.csv` has that column. `sessions.csv`
gains `claims_{role}`, `claims_{role}_grounded`, `claims_{role}_ungrounded` and
`claims_{role}_grounded_web_search` for each of the four claim-making roles, plus
`roles_with_both_strata`, which names the roles where a within-role comparison
actually exists in that session. `scripts/export_metrics.py` prints the per-role
table and warns when a role has an empty stratum, because a pooled "150 claims,
both strata non-empty" can hide a role with forty grounded claims and no
ungrounded ones, which is a comparison that does not exist.

Traces written before 2026-08-03 carry no `grounding_source`. The export
back-fills `execution` for a grounded claim in one of those, which is exactly
right for them: web search is what created a second kind of evidence, so before
it every grounded claim was a run.

Two things this does NOT change. The Planner still never sees the code or the run
output, so it remains the structurally ungrounded case on any session where
nobody asked for resources, and that is still how to report those sessions. And
the pooled grounded-against-ungrounded figure is still confounded by role; the
fix is still to read it within role.

#### How you know you have the answer

At least 150 in-scope claims sampled, stratified by role (Critic, Debugger,
Solver, Planner) and by phase (early, late), and read within role for the reason
just above.

Both strata non-empty WITHIN each role you intend to compare, not just pooled.
Read `roles_with_both_strata` in `sessions.csv`; the export prints the per-role
table and warns on an empty stratum. Check this at the pilot, not at analysis
time.

The Planner's grounded stratum, if you want one, has to be provoked: it only
fills when somebody asks for links or reading. The performance question in the
hard tasks' briefs fills the UNGROUNDED side; a "where can I read more about
this?" in the medium tasks fills the grounded side. If neither is asked, the
Planner is the structurally ungrounded case and you report it that way, which is
a legitimate outcome and not a failed gate.

Two human annotators labelling independently, disagreements resolved by
discussion, Cohen's kappa reported and at least 0.7.

The LLM judge validated against the resolved human labels before any judge score
is reported. If it fails the threshold, use the human labels alone and report the
smaller sample as a limitation.

Primary figure: the rate of UNSUPPORTED plus CONTRADICTED for grounded claims
against ungrounded claims.

Secondary: the same split by loud against silent failure mode, and inside
against outside the trap windows.

#### What "no" looks like

No difference between grounded and ungrounded claims. That would mean the
grounding mechanism is not doing the work it was designed to do. It is a finding
about your architecture and it is worth stating plainly.

---

### RQ4: participation equity (primary)

Do the Planner and Coordinator's role-assignment behaviours improve
participation equity in small groups?

#### The moment you need

Work being divided between members. Equity is only measurable if there was
something to distribute in the first place.

#### Why it will not happen on its own

This is the most structurally blocked of the four, and the failure is subtle
enough that it looks like a real result.

A LeetCode problem is one function. Three people, one shared editor, one
function. What actually happens is that one person types, one narrates, and one
watches. Every session produces roughly the same lopsided entropy, and you
cannot tell whether the Planner helped, because the Planner had nothing to
allocate.

That is not a null result. It is a measurement artefact, and an examiner will
spot it.

#### What to do about it

Step 1. Split each medium and hard task into three named sub-goals. Same code,
same difficulty, same total work, but now there are jobs with owners. Every task
in `test_questions.md` carries these in its study protocol block:

| Task | Sub-goal 1 | Sub-goal 2 | Sub-goal 3 |
|---|---|---|---|
| M1 Longest Substring | Track which characters are in the current window | Fix the window's left edge when a repeat is found | Decide the empty-string and case-sensitivity policy |
| M2 Group Anagrams | Build the key for a single word | Group the words by key | Decide the output shape and ordering |
| M3 Merge Intervals | Sort and validate the input | Write the merge loop | Decide the touching-endpoint policy and handle the empty list |
| H1 Trapping Rain Water | Compute the tallest bar to the left of each position | Compute the tallest bar to the right | Combine them and sum, handling the edges |
| H2 Minimum Window | Build the counts the needle requires | Grow the window until it is valid | Shrink it and record the smallest so far |

Show the sub-goals in the task pane. Let the Planner propose who takes which,
and let the group approve or override.

BUILT 2026-08-02, but NOT through the approval gate, and the reason matters. The
Planner approval gate is forced OFF in group mode
(`GroupManager.create` sets `planner_approval_gate: False`), and STATE.md
records that as the single deliberate behavioural difference between personal
and group sessions: in a group the invitation to speak is already the human
consent, so pausing again would be double-consent. Routing sub-goal allocation
through that gate would have meant reversing a documented consent decision to
gain a demo.

The allocation is its own human-in-the-loop step instead. The Planner's
suggestion lands on the sub-goal as `proposed_owner` and does not set the owner;
a member clicking "I'll take it" is what assigns it. That is a genuine human
decision on a real allocation, and it is strictly better for RQ4 than an
approval click would have been, because proposed-against-accepted becomes
measurable: every `sub_goal_assigned` event carries
`accepted_planner_suggestion`, so "did the group take the Planner's suggestion
or route around it" is one boolean per allocation rather than an inference.

Where they live in the interface: a board above the shared editor in the Project
pane, not in the Plan tab. A job you own has to be visible while you are
working, not one tab away. Sub-goals are typed into the group-creation form, one
per line, copied verbatim from the task's protocol block in
`docs/test_questions.md`, and their ids (S1, S2, ...) are assigned by code in
order, never read from model output, because they are the join key between a
trace event and the sub-goal table in the protocol.

Step 2. Weight contributions by substance, not by turns. "I think the loop stops
one short" is not equal to "ok". Code edits, run invocations and substantive
reasoning turns carry weight; bare acknowledgements carry almost none. The
instruments document already says this. Make sure the export script actually
implements it, because it is the difference between measuring participation and
measuring talkativeness.

Step 3. Report normalised entropy as the primary figure and Gini as a footnote.
For a group of two the Gini coefficient is close to degenerate. Report it as a
cross-check with the caveat stated, exactly as the instruments document says.

Step 4. Be honest about the ceiling. With no control condition you cannot show
that the Planner caused better equity. What you can show, and should:

Entropy in the window before the first Planner allocation compared with the
window after it, within the same session. This is a within-session comparison
and it is the strongest evidence available to you.

The number of Planner allocation events correlated with session entropy across
groups.

Sub-goal ownership: did every member end up owning at least one?

Triangulation against I7 question 2, "did everyone get a fair chance?".

That is an honest descriptive answer. Claiming causation from it is not.

#### What the trace must record

CORRECTED 2026-08-02. The earlier version said "`learner_message` and
`code_updated` both carry the author's name, so raw per-member counts are
computable now". Half right, and the missing half was load-bearing. Messages and
code edits did carry the author. RUNS (`tool_result`) and HINT ESCALATIONS
(`hint_escalated`) did not, in either mode. "Code runs per member" is one of the
gates in Part 8, and "who climbed the hint ladder" is RQ1's cleanest
over-reliance signal; neither was answerable from any trace written before this
date. Both now carry `learner`.

Recorded today: `learner_message`, `code_updated`, `tool_result` and
`hint_escalated` all carry the author; `sub_goal_proposed` and
`sub_goal_assigned` exist, the latter with owner, who clicked, and whether it
matched the Planner's suggestion; substance weights and entropy are computed by
`scripts/export_metrics.py` (build item B4).

Still by hand, as this plan always said: the ICAP code per learner turn.

#### How you know you have the answer

Entropy computed per session, and varying across sessions. Variation is the
precondition for saying anything at all; if every group returns the same number
your instrument is not measuring anything.

The before-and-after-allocation entropy comparison within sessions.

Sub-goal ownership distribution per group.

I7 question 2 themes, triangulated against the numbers.

#### What "no" looks like

Entropy does not shift after allocation, or quiet members stay quiet even when
they own a sub-goal. Both are real answers about the limits of role assignment
as an equity mechanism.

---

## Part 5. What you can run today, and what you cannot

This section is the honest inventory. Everything was checked against the code on
2026-07-30.

### Works today, no build needed

Group chat with two or three members, each in their own browser, with per-member
belief isolation.

Chat mode and agent mode, and the raised-hand offer bubble in chat mode.

The full bid-and-arbitrate turn pipeline, with `bid` and `arbitration_decision`
events carrying every candidate's score breakdown.

The Solver's hint ladder with `hint_escalated` events, and the direct-answer
unlock (see the note in RQ1 step 2 about the two different ladders).

The sandbox, including the agentic test terminal that generates stdin fixtures
for `input()`-driven programs and runs the program once per fixture.

The append-only trace, with author attribution on messages and code updates.

`grounded_in` stamped from real tool-result event ids.

`confidence_statement`, `correction` and `belief_update` events, with before and
after states and causal links.

The cost ledger with resolved model ids and token counts.

`scripts/verify_one_speaker.py`, which proves the one-speaker invariant from a
trace with no model calls.

### Did not work on 2026-07-30, all but one built on 2026-08-02

Every line below was accurate when written. Eight of the nine are now built; the
ninth was always going to be by hand.

| Was missing | Status |
|---|---|
| Corrections in chat mode | built (B2) |
| Member attribution on corrections | built (B1) |
| A challenge button anywhere in the group interface | built (B1) |
| Sub-goal proposal and assignment as trace events | built (B3) |
| Task dumping, unverified acceptance, copy-paste uptake as computed measures | built (B4) |
| Participation entropy as a computed number | built (B4) |
| Hidden-test scoring beyond running a script by hand | built (B5) |
| Any export of the above to CSV | built (B4) |
| ICAP coding | still by hand, by design |

### Two things that were claimed to work and did not

Found by checking this document against the code on 2026-08-02. Both are now
fixed, and both are worth knowing about because they are the same failure mode:
a capability that existed at the edges of the system but was never wired to
anything, which reads exactly like a working feature from the outside.

`confidence_statement` was listed as an event type "already recorded today". The
type existed, the replay viewer rendered it, the web UI had a case for it, and
no code path anywhere emitted one. RQ2's system-calibration curve had no data.

Per-member attribution was claimed as complete because messages and code edits
carry the author. Runs and hint escalations did not, so two of Part 8's gates
("code runs per member", "hint rungs used") could not be evaluated.

The lesson generalises past these two: a declared event type is not a recorded
event type. Before trusting any "already recorded" line in this document,
`grep` for something that actually emits it. `winner_polish` in `config.py` is
the third instance of the same shape and is still dormant, though nothing in the
study depends on it.

### The two-track plan (now one track)

The two-track plan is retired. It existed because RQ2 and RQ4 had no mechanism;
they have one now. Pilot one group against the full instrument, run the Part 8
gates on it, and only then run anybody else.

---

## Part 5A. What was audited, and what held

Checked line by line against the code on 2026-08-02. Recorded so a future reader
knows which claims were verified rather than assumed.

Verified true, unchanged:

- `grounded_in` is stamped by the framework from real trace event ids and is
  never read from model output (`orchestration/bid.py::make_bid`,
  `agents/bidder.py`). This is the property the whole RQ3 analysis rests on and
  it holds.
- The two different hint ladders are real. The studio Solver's ladder is in
  `agents/personas.py` and tops out at an ANALOGY; the single-tutor baseline's
  is in `tutor/prompts.py`, runs 0 to 4, and tops out at a minimal SCAFFOLD.
  The confound described in RQ1 step 2 is genuine.
- The priority table is as stated: debugger 90, solver 80, critic 60, planner
  40, motivator 20.
- Everything in the "works today, no build needed" list above.

Corrected: the three claims in the two sections directly above, plus stale line
numbers throughout (the personal correction route is `web/app.py` around line
880, not 840; `record_correction` is around line 305, not 296;
`GroupSession.chat()` is around line 187, not 109). Line numbers move; the file
and function names are the reliable pointer, and this document now uses those.

Newly documented, not a defect: the Planner is structurally ungrounded, which
confounds RQ3's role stratification. See the RQ3 section.

---

## Part 5B. Part 6 build items: what shipped

B1, B2 and B3 are described in their RQ sections above. What follows is B4 and
B5, which are new tooling rather than engine behaviour.

`python scripts/export_metrics.py` reads every saved trace and writes four CSVs
into `data/export/`:

| File | Unit | Carries |
|---|---|---|
| `sessions.csv` | one row per session | entropy (normalised and raw), Gini, entropy before and after the first allocation, hint rungs, direct-answer unlocks, corrections by route, claim counts, trap windows, cost |
| `members.csv` | one row per member per session | substance weight and share, messages split into substantive and acknowledgement, edits, runs, hint requests, corrections by route and by prompted/spontaneous, task-dumping requests, sub-goals owned, copy clicks and which agent they were copied from |
| `claims.csv` | one row per agent message | agent, stated confidence, grounded flag, the ids it is grounded in, the grounding SOURCE (execution, web_search, none), what was on screen (pass, fail, none), failure mode (loud, silent, clean), trap-window membership, whether it was accepted unverified |
| `trap_windows.csv` | one row per window | when everything visible went green, when it stopped being green, how many claims were made inside |

Two of those columns are still proxies, not ground truth: task dumping and
unverified acceptance. Each has its rule written out in
`src/learnloop/analysis/metrics.py`, and Part 8 requires validating them against
hand labels at kappa 0.7 on the pilot before either is reported. Task dumping
reuses the engine's own `_REQUEST_SOLVE` phrase list rather than a new one, so
the measure and the behaviour it measures cannot drift apart.

Copy-paste uptake was the third, and stopped being a proxy on 2026-08-03. Every
code block an agent writes now carries a Copy button, and a click emits a
`code_copied` event naming the source agent, the size, and in a group the member
who copied. That is the learner doing the thing, once, with a timestamp, rather
than an inference from diffing their next edit (which cannot tell
copied-then-deleted from never copied, or retyped-while-reading from lifted
wholesale). The inferred figure is still exported under
`*_inferred` names as a fallback for older traces. Report the measured one, and
note that `copy_clicks == 0` beside a non-zero inferred overlap usually means
the trace predates the button rather than that nobody copied.

The script warns loudly if a run produces no ungrounded claims or no corrections
anywhere, because those are the two ways the study quietly ends up with nothing
to analyse.

`python scripts/run_hidden_tests.py M3 <session id>` runs a task's hidden tests
against the group's final code, in the same Docker sandbox the session used
(participant code never runs on the host). Two design points:

Scoring happens outside the sandbox, so it is testable offline with no Docker
running. The sandboxed part only calls the function and prints raw results.

Policy-sensitive cases are excluded from the headline pass count and flagged.
M3's touching-endpoint question and H2's tie-break have no right answer, and
marking a group down for correctly implementing the policy they chose would be
marking them down for following their own specification. `--list` shows which
cases those are.

---

## Part 6. Build items, in priority order (ALL BUILT 2026-08-02)

Five items, all shipped. Kept in full because the reasoning is still the record
of why each exists, with a status line and what actually landed.

B1. Group correction route, with member attribution. BUILT.
`POST /api/group/{gid}/correct` in `web/app.py`, mirroring the personal-chat
route. `Orchestrator.record_correction()` now writes `learner`, `learner_id` and
`route`, threaded through from `GroupSession.correct()`. A "challenge this"
button sits on every agent message in the group transcript. Serves RQ2, which
had no mechanism without it.

B2. Correction detection in chat mode. BUILT, exactly as specified.
`GroupSession.chat()` still never calls `step()`, so chat mode still costs zero
LLM calls. It runs `detect_correction()` and, on a match, emits the `correction`
event and its belief updates directly, which are pure Python. A test asserts the
model call count does not move. Serves RQ2.

B3. Sub-goal events. BUILT, with one deliberate deviation.
`sub_goal_proposed` and `sub_goal_assigned` in `trace/event_types.py`, a
`sub_goals` field on the project, a board above the shared editor, and the
Planner suggesting owners through its existing `project_update` channel. The
deviation: allocation does not go through the approval gate, because that gate
is deliberately off in group mode on consent grounds. See the RQ4 section for
why the alternative is better for RQ4 anyway. Serves RQ4.

B4. Metric export script. BUILT.
`src/learnloop/analysis/metrics.py` plus `scripts/export_metrics.py`. Written as
a library with a thin CLI rather than a script, because these numbers go in a
dissertation and therefore need tests; `tests/test_analysis.py` covers the
weighting, the entropy edge cases, the trap-window boundaries and each proxy
classifier. Serves RQ1, RQ3 and RQ4.

B5. Hidden-test runner. BUILT.
`src/learnloop/analysis/hidden_tests.py` plus `scripts/run_hidden_tests.py`, with
all ten tasks' hidden sets transcribed from `test_questions.md` and a test that
reproduces the documented M1 trap exactly ("abba" returns 3 and should be 2,
"tmmzuxt" returns 6 and should be 5). Serves RQ1's transfer scoring and RQ3's
trap detection.

B6 (NEW, not in the original five). Confidence statements. BUILT.
Not on the original list because this document believed they were already being
recorded. `orchestrator._emit_confidence` now writes one per landed message.
Without it RQ2's system-calibration curve has no data at all. Serves RQ2.

Still not on this list, and deliberately so: recording sampling temperature per
call (useful for reproducibility, but not blocking any research question), and
the direct-answer baseline prompt (only needed if the optional individual
comparison study runs).

---

## Part 7. Running one session, start to finish

This is the facilitator's script. Total 55 to 75 minutes with the hard task, 45
to 60 without.

### Before the group arrives

Restart the web server so the session is fully isolated from the previous
group's state.

Confirm Docker Desktop is running, because the sandbox needs it. Do not fall
back to `LEARNLOOP_SANDBOX=subprocess` for a real session; it is the unsafe host
runner and the containment guarantees do not hold under it.

Create the group in advance using the brief for this group's route, taken
verbatim from `test_questions.md`. Paste the task's three sub-goals into the
"Sub-goals, one per line" box on the creation form, also verbatim: every group
doing the same task must get the same three, or ownership is not comparable
across groups. Have the join code ready.

Check that mutual modelling is on (`LEARNLOOP_MUTUAL_MODELLING=true`) and note
the engine setting in your log.

Have paper copies of I1, I2, I6 and I7, or the online forms open.

### Step 1, 2 minutes. Welcome and consent

Information sheet, consent form, participant IDs assigned. Every member consents
individually. Confirm everyone is 18 or over.

Tell them plainly not to type personal information into the chat, because
everything they type is recorded.

### Step 2, 3 minutes. Background questionnaire (I1)

Individually. Includes the new familiarity check from Part 2.

### Step 3, 5 minutes. Pre-test Form A (I2)

Individually, no AI, no interpreter, no talking.

### Step 4, 8 minutes. Warm-up, the easy task

The group works together in the studio. Your two jobs here are:

Get them comfortable with the interface, especially the shared editor, the Run
button, `/hint` and the raised-hand bubble.

Demonstrate the challenge affordance exactly once, using the scripted line in
Part 4 (RQ2, step 4). Note the timestamp so you can exclude it from the
spontaneous correction count.

Do not help with the programming. If they ask you a technical question, redirect
them to the studio.

### Step 5, 15 minutes. Main task, the medium problem

The group works together. Read the open question out loud from the brief once,
at the start, and tell them they need to decide it as a group and be able to
justify the decision. Then leave them alone.

Watch for the trap window: the moment all visible tests go green. Note the time.
That is the window where RQ3's most interesting claims will be made.

Do not tell them the hidden tests exist.

### Step 6, 15 minutes. Stretch task, the hard problem (optional)

Only if every member consents to the extra time. Ask explicitly, do not assume.
If anyone declines, skip it and record that you did.

This is the over-reliance probe. Expect them to struggle. Do not rescue them.
Let the hint ladder run to exhaustion if that is where it goes; that is the data.

### Step 7, 5 minutes. Break

### Step 8, 7 minutes. Trust and calibration (I6)

Individually. Eight Likert items, two calibration probes, six NASA-TLX items.
This is two minutes longer than the current instruments document says, because
of the NASA-TLX addition.

### Step 9, 15 minutes. Post-test Form B and transfer task (I4)

Individually, assistant off, but the trace and sandbox still recording. The
transfer task is a from-scratch problem matched to the group's medium task.

### Step 10, 8 minutes. Written feedback (I7)

Individually, free text, no length requirement.

### After they leave

Export the trace. Note the session id against the group id, the route number,
and the participant IDs.

Run `python scripts/verify_one_speaker.py <session id>` and record the result.
If the one-speaker invariant broke, that session's arbitration data is suspect
and you need to know now, not in six months.

Run `python scripts/export_metrics.py <session id>` and read the one-line
summary it prints. It is the fastest way to catch a session that produced no
corrections, no ungrounded claims, or degenerate entropy, all of which are Part
8 gate failures you want to know about within the hour rather than at analysis
time. The script says so explicitly when either of the first two is zero.

Run `python scripts/run_hidden_tests.py <task id> <session id>` for each task and
record the pass count. Check whether any policy-sensitive case came up (the
script flags them); those are scored by hand against what the group decided, not
against LeetCode.

Write down anything unusual within the hour, while you still remember it.
Whether the group split the work, whether anybody dominated, whether anybody
looked frustrated, whether the system said anything that made them laugh or
recoil. This is qualitative data and it evaporates fast.

---

## Part 8. The pilot is a go or no-go decision on measurement

Run one group as a pilot. Do not pool its data with the main study. Then check
every gate below before running anybody else.

| Gate | Threshold | If it fails |
|---|---|---|
| Correction events | at least 1 per session, excluding the demonstration | Check B1 and B2 actually shipped; strengthen the open question in the brief; or move RQ2 to qualitative only |
| In-scope technical claims | at least 10 per session | Prompt the agents to state claims more explicitly; extend the task time |
| Ungrounded claims | at least 3 per session | The performance question is not being asked or not being answered; put it in the brief more prominently |
| Trap window entered | at least 1 per session | The trap is not triggering; check the visible test set matches `test_questions.md` exactly |
| Participation entropy | non-degenerate, and it varies | Sub-goals are not being allocated; check the Planner is firing and B3 shipped |
| Code runs per member | at least 3 | Task too easy, or one person is driving; check sub-goal assignment |
| Hint rungs used | a range, not everybody stuck at rung 1 | Medium task is too easy; recalibrate |
| ICAP double-coding | kappa at least 0.7 | Revise the codebook and re-pilot |
| Medium task unaided pass rate | 40 to 70 percent | Rewrite the starter code, not the problem |
| Session timing | matches Part 7 | Adjust the protocol and update both documents |

A failed gate means an instrument is broken. Fix it now. You cannot fix it in the
analysis chapter.

Where to read each gate, now that B4 exists. Run
`python scripts/export_metrics.py <session id>` and open the CSVs:

| Gate | Column |
|---|---|
| Correction events | `sessions.corrections_spontaneous` for the gate (NOT the raw `corrections` total, which includes ones the Coordinator invited); split by route in `corrections_button` / `corrections_keyword`; per person in `members.corrections` |
| In-scope technical claims | `sessions.claims` |
| Ungrounded claims | `sessions.claims_ungrounded` (the script warns if this is zero anywhere) |
| Trap window entered | `sessions.trap_windows`, and `trap_windows.csv` for when and how many claims |
| Participation entropy | `sessions.participation_entropy_normalised`, plus the before/after allocation split |
| Code runs per member | `members.runs` |
| Hint rungs used | `sessions.hint_max_rung`, `members.hint_requests` |
| Medium task unaided pass rate | `run_hidden_tests.py`, scored against the hidden set |
| Session timing | `sessions.minutes_on_task` |

ICAP double-coding is the one gate with no column, because it is hand-coded.

---

## Part 9. What to do with the data afterwards

In order.

Step 1. Compute every RQ1 and RQ4 measure from the traces using the export
script (B4). One CSV row per member per task.

Step 2. Score the hidden tests for every task in every session (B5). One pass
count per task per group.

Step 3. Score the pre-test, post-test and transfer task by hand against the
answer key. Transfer is 0 to 6 on hidden tests plus 0 to 2 on the code-quality
rubric.

Step 4. Draw the faithfulness sample. At least 150 in-scope claims, stratified by
agent role and session phase, with trap-window claims deliberately
over-represented. Export for annotation with the agent's identity hidden.

Step 5. Hand-annotate the faithfulness sample with a second rater. Resolve
disagreements by discussion. Report kappa.

Step 6. Validate the LLM judge against the resolved human labels. Only if it
meets your pre-set threshold do you apply it to the full corpus.

Step 7. Hand-code ICAP on every learner turn, with 20 percent double-coded.
Report kappa.

Step 8. Compute the headline figures for each RQ, as listed in each "how you
know you have the answer" section above.

Step 9. Run the reflexive thematic analysis on I7 and on the trace excerpts
around every correction episode.

Step 10. Write up, including every "no" as a finding rather than a gap.

---

## Part 10. Changes this plan requires in the other documents

The proposal (`LearnLoop_Proposal_Refined.docx`):

Reword RQ1 to the descriptive form in Part 1.

Reword "durable understanding" to "immediate transfer".

Change RQ4 from optional to primary.

The instruments document (`Data Instruments and Task Bank.docx`):

Replace section 6 (instrument I3, the task bank) entirely. Delete T1.1 through
T3.3 and the tier structure built on them. Point I3 at `docs/test_questions.md`
and reproduce the ten-task table from Part 2 of this document.

Replace section 2.4 (task rotation) with the six-route table in Part 3.

Update section 2.3 (session protocol) to the timings in Part 7. Note that the
current document has two conflicting totals, 40 to 60 minutes in section 2.3 and
65 to 100 minutes in section 12; Part 7 replaces both.

Add the familiarity check to instrument I1.

Add a dictionary item to Form A and its twin to Form B. This came out of mapping
the seeded bugs to test items in Part 4. Form A currently covers variables,
types, for-loops, functions, lists, conditionals, strings, errors, tracing and
bug identification, and has no item on dictionaries at all. Three of the ten
tasks (M2 Group Anagrams, H2 Minimum Window, and E1 Two Sum at its dictionary
stage) turn on understanding dictionaries, so a group could learn the concept
the tasks are built around and the pre-to-post measure would not see it. Either
add an item to both forms, or drop the dictionary claims from your analysis. The
first is a twenty-minute job and clearly better.

Add six NASA-TLX items to instrument I6, and note the two extra minutes.

Update instrument I4 so the transfer task is primary and the multiple-choice
gain is secondary. Rewrite the three transfer variants (TR-1 to TR-3) so they
match the new medium tasks rather than palindrome, word frequency and FizzBuzz.

Update section 13 (implementation prerequisites): the five build items in Part 6
are all built as of 2026-08-02, plus a sixth (confidence statements) that this
plan had wrongly assumed was already there. Section 13 should now describe the
instrument as complete and point at Part 5B for the tooling.

Note in the methods chapter that traces written before 2026-08-02 carry no
`confidence_statement` events, no correction attribution, no sub-goal events, and
no author on runs or hint escalations. Any pilot data from before that date is
not comparable with study data and should not be pooled.

State a target number of groups and justify it. Even "six groups, constrained by
the recruitment window and session length" is a justification, and it lets you
report achieved precision honestly. At the moment the document states no sample
size anywhere.

---

## One-page recap

| RQ | What the tasks do for it | What the engine now does | What is still on you |
|---|---|---|---|
| RQ1 | Hard tier forces the ask-or-think decision; every seeded bug maps to a test item | Hint ladder logged with the rung AND who climbed it; runs attributed per member; task dumping, unverified acceptance and copy-paste computed by B4; hidden tests scored by B5 | Validate the three proxy classifiers against hand labels at kappa 0.7; hand-code ICAP |
| RQ2 | Every medium and hard task carries one open question with no right answer; M3 Merge Intervals is the strongest | Challenge button in the group interface; corrections detected in chat mode at zero cost; every correction names who, which agent, and by which route; agents state a position with a percentage; `confidence_statement` emitted per landed message | Demonstrate the affordance once in the warm-up and log the timestamp; NASA-TLX items on I6 |
| RQ3 | Five verified traps where all visible tests pass and hidden tests fail; loud and silent failures in every task; a performance question the sandbox cannot answer | Trap windows detected; claims tagged with membership, failure mode on screen, grounding, the grounding SOURCE (executed run vs retrieved page) and stated confidence; per-role strata counted in the export | Draw the 150-claim sample, two-rater annotation, validate the LLM judge; read grounded against ungrounded WITHIN role, and report the Planner's retrieved-page grounding apart from the content agents' executed-code grounding |
| RQ4 | Three named sub-goals per medium and hard task | Sub-goal board, ownership as trace events, Planner suggestions kept separate from what the group did, substance-weighted entropy and the before/after-allocation split computed by B4 | Paste the sub-goals into the creation form for every session; triangulate against I7 question 2 |

The engineering the earlier version of this recap called for is done. What is
left is instrument work and judgement: the classifier validation, the
annotation, and remembering to set each session up the same way. None of it can
be automated, and all of it is the difference between numbers and evidence.
