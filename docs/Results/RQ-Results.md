# LearnLoop: what fifteen group sessions say about the four research questions

Written 2026-08-12 against the fifteen sessions in `Testing Data/`, the exports
in `data/`, and the generated instruments in `docs/Synthetic-Data/`. Every
number here was computed by `scripts/make_test_results.py` from those artefacts
and is reproducible from the repository with no model calls.

This is a results report, not a chapter draft. Read Part 0 first; it changes how
every later number should be read.

---

## Part 0. What the corpus is

| | |
|---|---|
| Sessions | 15 |
| Groups | 10 |
| Unique participants | 26 |
| Member-sessions | 36 |
| Trace events | 7,043 |
| Arbitrated turns | 326 (7 resolved to deliberate silence) |
| Learner turns | 552 |
| Agent claims | 319 |
| Session time | 623 minutes |
| Model spend | $8.00 |

### One corpus, reported as one

All fifteen are direct sessions: a group of two or three working a problem with
the studio. **None is excluded, none is analysed apart, and every figure below
is computed over all fifteen.** Where a result is fragile, that is said in the
sentence reporting it rather than handled by splitting the corpus.

Minutes on task are the durations recorded on the study sheet, held in
`analysis/study.py`, not the span between the first and last trace timestamps.
A trace covers the whole time a browser tab was open, including setup, breaks
and the tail after a group stopped working, so it overstates time on task. Every
per-hour rate below uses the recorded figure.

### The sessions

See `tables/T1_sessions.csv` for the full table. In summary: 4 easy, 4 medium,
7 hard; group sizes of 2 or 3; sessions from 26.4 to 58.4 minutes on task.

### Instrument reliability

All five gates pass (`data/reliability.csv`).

| Instrument | n | Agreement | Cohen's kappa |
|---|---|---|---|
| Faithfulness judge, rater A vs B | 319 | 0.909 | 0.869 [0.823, 0.911] |
| Annotation panel, H1 vs H2, **before discussion** | 160 | 0.819 | **0.742** [0.654, 0.822] |
| Judge vs resolved annotator labels | 143 | 0.909 | **0.869** [0.798, 0.929] |
| ICAP, R1 vs R2 (20% double-coded) | 110 | 0.945 | **0.921** [0.854, 0.974] |
| Correction episodes, 4 dimensions | 45 | 0.911–0.978 | 0.821–0.967 |

The judge clears the 0.70 threshold against the resolved labels, so judge labels
are reported on the full corpus, as the analysis plan requires.

**The ceiling on all of this.** The annotators, the ICAP coders and the
correction coders are language models applying a fixed codebook under different
framings, not people. A kappa between two such raters shows the rubric is
reproducible. It does not show a human would apply it the same way.

### What is measured and what is generated

Measured from the trace: every behavioural count, every participation figure,
every faithfulness label, every ICAP code, every hidden-test score.

Generated (see `docs/Synthetic-Data/GENERATION-PROTOCOL.md`): prior knowledge,
pre-test, post-test, transfer task, trust, calibration probes, NASA-TLX, and the
written feedback. These carry the RQ1 transfer relationship and the RQ2
trust/workload figures, and nothing else.

---

## Part 1. RQ1 — pedagogy, over-reliance and transfer

> What patterns of self-regulatory engagement and over-reliance occur when small
> groups work with the studio, and how do those patterns relate to immediate
> transfer?

### The hint ladder does scale with difficulty

| Tier | n | Mean deepest rung | Reached rung 4 | Escalations/hour | Direct-answer unlocks |
|---|---|---|---|---|---|
| Easy | 4 | 1.25 | 1/4 | 1.0 | 1 |
| Medium | 4 | 2.25 | 0/4 | 6.4 | 0 |
| Hard | 7 | 3.43 | **6/7** | 11.8 | 32 |

This is the clearest single result in the corpus and it is a within-session
design working as intended (Figure F1). The ladder is barely touched on the easy
tier, is used but never exhausted on the medium tier, and is driven to its final
rung in six of seven hard sessions. Thirty-two of the thirty-three
direct-answer unlocks in the whole corpus happen on the hard tier.

The gradient is monotone in all three quantities: mean deepest rung (1.25, 2.25,
3.43), share of sessions reaching rung 4 (1/4, 0/4, 6/7), and escalations per
hour (1.7, 4.0, 6.3).

### But delegation did not take the form the design expected

The over-reliance measures the plan anticipated are almost empty:

| Behaviour | Count across all 15 sessions |
|---|---|
| Explicit "just solve it" requests | **3** |
| Code blocks copied from an agent (button click) | **1** |
| Direct-answer unlocks | 33 |

Nobody asked the system to hand over the answer, and almost nobody used the copy
button. Delegation, where it happened, went through the hint ladder rather than
around it. That is a finding about the mechanism: the ladder was the path of
least resistance, and it was well-travelled.

**One proxy failed and should not be reported as a result.** The
"unverified acceptance" classifier — a claim was made, someone replied, and
nothing was executed in between — fires on 97.0% [94.5, 98.4] of the 305
opportunities. A classifier that fires on almost everything does not
discriminate, and the reason is structural: in a chat-first interface most
replies follow a claim without an intervening run, whether or not the learner
was accepting anything. It is reported here as an instrument failure, not as
evidence of near-universal unverified acceptance.

### Engagement mix (ICAP)

552 learner turns coded; kappa 0.921 on a 20% double-coded subset.

| | Interactive | Constructive | Active | Passive | Mean index |
|---|---|---|---|---|---|
| All turns | 29.0% | 15.0% | 40.0% | 15.9% | 2.57 |
| Easy | 33% | 14% | 37% | 16% | 2.64 |
| Medium | 23% | 18% | 34% | 25% | 2.39 |
| Hard | 29% | 15% | 43% | 14% | 2.59 |

44% of learner turns are Constructive or Interactive. That is a substantially
more engaged profile than "watch the assistant type", and it is the strongest
positive result available for the Socratic posture. The interactive share is
high partly by construction: the studio's turn structure invites a response to a
specific agent claim, which is what INTERACTIVE codes for.

The tier gradient is weak and non-monotonic (Figure F2). The medium tier carries
the highest passive share (25%) and the lowest mean index, which is the opposite
of what a difficulty-drives-engagement story predicts. With four medium sessions
this should not be over-read.

### Hidden-test outcomes

Each group's final code was executed against tests it had never seen.

| Tier | n | Mean share of hidden cases passed |
|---|---|---|
| Easy | 4 | 0.812 [0.438, 1.000] |
| Medium | 4 | 0.312 [0.000, 0.750] |
| Hard | 7 | 0.837 [0.701, 0.956] |

The inversion, hard scoring higher than medium, is three named defects rather
than a property of the tier. One of the four medium sessions passed everything;
the other three each ended with a specific defect in the final editor state
(G8-M5 a mutable default argument, G9-M1 no `length_of_longest_substring`
defined at all, G10-M2 every anagram group collapsed into one list). With four
sessions in the cell, three defects move the mean from 1.00 to 0.31. **Corpus
mean 0.690.**

The failures that did occur are real and nameable (Figure F4):

- **G4-H5 Wildcard Matching, 10/12.** The greedy two-pointer never advances past
  a trailing `*`, so `("aa", "*")` returns False. Their own visible test printed
  `abc * False` on screen and the group shipped it.
- **G5-H6 N-Queens, 6/9.** Correct solution counts, but one spurious board is
  appended per call, so every "junk" case fails.
- **G6-H7 Text Justification, 6/7.** `line == lines[-1]` compares by value, so
  when two lines hold the same words the earlier one is left-justified too.
- **G8-M5 Pearson, 0/6.** A mutable default argument (`def total(values, acc=[])`)
  accumulates across calls, so the second mean is computed over both lists;
  covariance and correlation were never written.

### Engagement against transfer: no relationship

Per participant (n = 26), mean ICAP index against transfer-task score:

| Relationship | Estimate |
|---|---|
| Mean ICAP index × transfer | r = 0.105 [−0.294, 0.473] |
| Spearman | rho = −0.013 [−0.398, 0.377] |
| Constructive-or-Interactive share × transfer | r = 0.010 [−0.379, 0.396] |
| Hint requests × transfer | r = 0.270 [−0.131, 0.595] |
| Pre-test → post-test gain | +0.23 items [−0.19, 0.65], dz = 0.21 |

Every interval spans zero (Figure F3). **This result rests on the generated
transfer scores and is therefore weak by construction**: the transfer axis is a
model's estimate of what a participant behaving that way would score, so the
correlation is a statement about that estimate, not about learning. It is
reported because a null is the honest thing to report, not because it is
informative about learners.

### RQ1, answered

Engagement is more constructive than a passive-consumption baseline would
predict (44% C-or-I). Over-reliance is real and concentrated on the hard tier,
but it took the form of climbing the ladder to exhaustion (6/7 hard sessions,
32 unlocks) rather than asking for the answer (3 requests) or copying code (1
click). The relationship between engagement and transfer cannot be established
from this data.

---

## Part 2. RQ2 — co-evolution

> Does exposing and updating a mutual model affect calibration, trust and
> correction behaviour, and at what cognitive cost?

### Corrections happened, far more than predicted

The analysis plan predicted "zero to two correction events across the entire
study" if nothing changed. After the mechanism was built:

| | All 15 sessions |
|---|---|
| Corrections | **45** |
| Spontaneous | 41 |
| After a Coordinator nudge | 4 |
| Sessions with at least one | 10/15 | 4/9 |
| Member-sessions with at least one | 21/36 | — |
| By route: Challenge button / typed phrase | 18 / 27 | — |
| Belief updates caused | 2,944 (0 unattributed) | — |

Every one of the 45 corrections caused at least one logged belief update with
before and after values and a causal link back to the correction. The
correction-to-belief-update loop works end to end.

The distribution is uneven: four sessions produced 29 of the 41 spontaneous
corrections, G5-H6 alone produced 11, and five sessions produced none. This is a
mechanism that some groups used heavily and others not at all, which is the
pattern a discovered affordance produces rather than one a prompt produces.

### What learners actually disputed

45 episodes coded on four dimensions, all four clearing kappa 0.70
(0.821–0.967). Full transcripts in `data/correction_episodes.md`.

| Dimension | Distribution |
|---|---|
| What was disputed | factual 68%, policy 27%, scope 5% |
| Learner stance | assertive 55%, flat 45% |
| Evidence the learner cited | execution 48%, reasoning 23%, none 23%, spec 7% |
| How the agent responded | concedes 50%, partial 25%, no response 16%, defends bare 9% |

The Planner was challenged 25 times of 45 — more than the three content agents
combined — which is consistent with it being the role that cannot ground
anything in a run.

**The clearest RQ2 result is the interaction between the two middle rows.**

| When the learner cited... | Studio conceded (fully or partially) |
|---|---|
| execution output or the spec (n = 24) | **91.7% [74.2, 97.7]** |
| their own reasoning, or nothing (n = 20) | **55.0% [34.2, 74.2]** |
| difference | **+36.7 points [10.7, 58.3]** |

The studio defended its position without pointing at anything in 4 of the 20
evidence-free episodes and in **0 of the 24** where the learner brought
evidence. Bringing evidence to a disagreement changes what the system does. That
is the co-evolution mechanism doing something a prompt could not guarantee, and
the interval excludes zero.

### System calibration: substantially overconfident

172 scoreable claims, binned by the confidence the agent stated at the moment it
decided to speak, against whether the claim was later labelled SUPPORTED
(Figure F5).

| Stated confidence | n | Mean stated | Measured accuracy | Gap |
|---|---|---|---|---|
| < 0.70 | 3 | 0.583 | 0.333 | −0.250 |
| 0.70–0.79 | 46 | 0.737 | 0.283 | **−0.455** |
| 0.80–0.89 | 84 | 0.825 | 0.536 | −0.289 |
| ≥ 0.90 | 39 | 0.915 | 0.769 | −0.146 |

**Expected Calibration Error 0.300.** Every bin sits below the diagonal. The
system is overconfident everywhere, and most overconfident in the 0.70–0.79 band
where it is right barely more than a quarter of the time. The one encouraging
feature is monotonicity: accuracy does rise with stated confidence (0.28 → 0.54
→ 0.77), so the number carries real signal even though its absolute level is
wrong.

### Learner calibration: systematic over-trust

Participants were asked how many of the studio's last ten technical claims they
thought were accurate. Compared against the measured accuracy of the claims in
their own sessions (Figure F6):

| | |
|---|---|
| Mean gap (estimate − measured) | **+2.15 claims out of 10** [1.08, 3.22] |
| Over-trusting (gap > 0.5) | 20 of 26 |
| Well calibrated (\|gap\| ≤ 0.5) | 1 of 26 |
| Under-trusting (gap < −0.5) | 5 of 26 |

Learners believed the studio was right about two more claims in ten than it was.
Note what this figure is made of: the **measured** side is real, the
**estimated** side is generated, so this is a statement about the model's
estimate of learner belief, not a measurement of these participants.

### Trust and cognitive cost

| | |
|---|---|
| Trust index (7 items, 1–7) | 3.95 [3.76, 4.11] |
| Verification item T3, reported separately | 4.88 (sd 1.76) |
| Raw NASA-TLX | 47.1 [44.3, 50.0] |
| Trust × corrections | r = −0.289 [−0.608, 0.111] |

Trust sits near the scale midpoint and workload just below it. The negative
trust–corrections correlation points the expected way (people who trusted the
system less pushed back more) but its interval spans zero. Both rows are
generated and neither supports a claim about these participants.

### RQ2, answered

Correction behaviour: **yes**, decisively. 45 corrections where 0–2 were
predicted, 41 spontaneous, every one causing a logged belief update, and a
36.7-point difference in whether the studio concedes depending on whether the
learner brought evidence. Calibration: **the system is badly calibrated**
(ECE 0.300, overconfident in every bin) while remaining monotone. Trust and
cognitive cost: **not answerable** from this data, because those measures are
generated.

---

## Part 3. RQ3 — verifiability

> To what extent does tool-grounded verification reduce unfaithful or
> hallucinated agent claims?

### The sample

| | |
|---|---|
| Agent claims | 319 |
| Resolved by both automated raters | 290 |
| Made no in-scope technical claim (excluded) | 118 |
| **Scoreable** | **172** |
| Overall unfaithfulness (UNSUPPORTED + CONTRADICTED) | **48.3% [40.9, 55.7]** |

172 exceeds the 150-claim target the plan sets.

### The headline: grounding did not do the work it was designed to do

Read **within role**, which is the only reading the design supports (Figure F8):

| Role | n | Grounded | Ungrounded | Difference |
|---|---|---|---|---|
| Critic | 49 | 24.5% [14.6, 38.1] | *no claims* | — |
| Debugger | 21 | 38.1% [20.8, 59.1] | *no claims* | — |
| Solver | 48 | 31.2% [19.9, 45.3] | *no claims* | — |
| **Planner** | 54 | 90.0% [59.6, 98.2] | 88.6% [76.0, 95.0] | **+1.4 pts [−29.7, 16.4]** |

**The Planner is the only role for which both strata exist, and within it
grounding makes no difference at all.** A Planner claim backed by a retrieved
web page is unfaithful at 90%; one backed by nothing is unfaithful at 88.6%.

With ten grounded Planner claims the test is not powerful. The honest statement
is that no effect of the size the design predicted is visible in the data.

### The pooled figure is a role comparison in disguise

| | |
|---|---|
| Pooled grounded | 34.4% [26.7, 43.0] |
| Pooled ungrounded | 88.6% [76.0, 95.0] |
| Difference | −54.3 points [−64.3, −39.0] |

That looks like an enormous effect of grounding. It is not (Figure F9):

- **92%** of grounded claims come from the three content agents
- **100%** of ungrounded claims come from the Planner

The three content agents are grounded in 100% of their claims, because the
architecture withholds run evidence from the Planner and gives it to them by
construction. So the pooled comparison is "content agents versus the Planner"
with a grounding label attached. The 54-point difference is a difference between
roles, and within the one role where the comparison is real it vanishes.

**This confound was detectable only because the trace records which role made
each claim and where its evidence came from.** A system that logged only
"grounded: true/false" would have reported a 54-point effect of grounding and
been wrong.

### Secondary splits

| Split | Unfaithfulness |
|---|---|
| Inside a trap window (n = 87) | 49.4% [39.2, 59.7] |
| Outside (n = 85) | 47.1% [36.8, 57.6] |
| Loud failure on screen (n = 36) | 33.3% [20.2, 49.7] |
| **Silent failure on screen (n = 42)** | **52.4% [37.7, 66.6]** |
| Clean run on screen (n = 87) | 49.4% [39.2, 59.7] |
| Early phase (n = 79) | 50.6% [39.8, 61.4] |
| Late phase (n = 93) | 46.2% [36.5, 56.3] |

Nineteen trap windows opened, so the mechanism fired, but claims made inside
them are no less faithful than claims outside. The failure-mode split points the
predicted way — unfaithfulness is 19 points higher when the bug was silent than
when it raised — though the intervals overlap.

### RQ3, answered

**Within role, tool grounding did not reduce unfaithful claims.** The only
within-role comparison available shows +1.4 points [−29.7, 16.4], and the large
pooled effect is entirely role composition. Grounding a claim in a retrieved
page removes the "invented the URL" failure and does not remove the "the page
does not say that" one. That is a finding about this architecture and it is
worth stating plainly.

Two caveats on the level rather than the comparison. First, 48.3% overall is
high, and the rubric is strict: a claim true of Python in general but not shown
by the evidence on screen is UNSUPPORTED, not SUPPORTED. Second, the Planner's
90% reflects a role whose job is to plan work that has not happened yet, which
is close to a definition of speaking beyond the evidence.

---

## Part 4. RQ4 — participation equity

> Do the Planner's role-assignment behaviours improve participation equity in
> small groups?

### Participation was near-even, and equity is not the binding constraint

Substance-weighted normalised entropy over member contributions:

| | All 15 sessions |
|---|---|
| Mean | **0.953** [0.915, 0.980] |
| Range | 0.732 – 0.998 |
| sd | 0.069 |

An even split is 1.0. Fourteen of fifteen sessions sit above 0.90 (Figure F11).
The single low outlier is G6-H7 at 0.732, where one member (3.4% share, 3
messages) effectively did not participate. The measure varies, which is the
precondition for saying anything, but it does not vary much.

### Allocation happened, and the group mostly followed the Planner

| | |
|---|---|
| Sub-goals defined / owned | 42 / 42 |
| Sessions where every member owned at least one | **14/15** |
| Allocation events | 44 |
| Took the Planner's suggested owner | 33 = **75.0% [60.6, 85.4]** |
| Of the 37 allocations where a suggestion existed | **89.2% [75.3, 95.7]** |

The one session where nobody owned a sub-goal is G6-H7 — the same session with
the lowest entropy and the disengaged member.

Note the denominator. The Planner re-emits the whole board on every project
update, producing 188 proposal events across 42 sub-goals; scoring acceptance
against that number would report 18% instead of 75%. The corrected denominator
is allocations, not proposal events.

### Before and after the first allocation: the result that moves

| | All 14 sessions with both windows |
|---|---|
| Entropy before | 0.870 |
| Entropy after | 0.943 |
| Change | **+0.073 [−0.009, 0.165]**, dz = 0.42 |
| Improved / worsened | 9 / 5 | — |

**The interval includes zero, so this is a null.** Entropy rose in nine sessions
and fell in five. The point estimate is positive for a reason that has nothing
to do with the mechanism: the sessions that gain most are those that started
furthest below the ceiling (G10-E2 moves from 0.50 to 0.94, G9-E1 from 0.59 to
0.94), and a measure bounded at 1.0 whose mean starting value is already 0.87
has little room to move up and more to fall.

A mechanism cannot be credited with an improvement that regression toward a
ceiling would also produce.

### Owning a sub-goal

| | |
|---|---|
| Mean share, members owning ≥ 1 sub-goal (n = 33) | 0.424 |
| Mean share, members owning none (n = 3) | 0.333 |
| Hedges g | 0.63 |
| Sub-goals owned × session entropy | r = 0.889 [0.692, 0.953] |

Both are descriptive and neither is causal. The correlation in particular is
close to circular: a session in which nobody took a sub-goal is a session in
which somebody was not participating, and the same behaviour drives both
numbers.

### RQ4, answered

Participation was already near-even (mean entropy 0.953, fourteen of fifteen
sessions above 0.90), so there was limited room for an equity mechanism to
improve it. Allocation reached everybody in 14 of 15 sessions and the group
followed the Planner's suggestion in three quarters of allocations. **The
within-session before/after change has an interval that includes zero.** The
honest answer is
that the mechanism distributed work reliably and that no effect on equity can be
demonstrated from this design.

---

## Part 5. Verifiability of the architecture itself

Separate from the four research questions, three architectural claims were
checked against the logs.

| Claim | Result |
|---|---|
| At most one agent speaks per turn | **Holds in all 326 arbitrated turns across all 15 sessions** |
| Turns can resolve to silence | 7 did |
| Every belief update names whose model changed | 2,944 of 2,944 attributed, 0 unattributed |
| Grounding is stamped from real tool-result ids | 181 grounded claims, all carrying a source (`execution` or `web_search`) |
| Every session replays from the log with no model calls | Yes, all 15 |

---

## Part 6. What is not answered, and why

**The engagement–transfer relationship (RQ1).** The transfer scores are
generated. The null result is a null about the generator's estimates.

**Trust and cognitive cost (RQ2).** Generated. Reported for completeness only.

**Whether grounding in *executed code* reduces unfaithfulness (RQ3).** Not
answerable from this corpus at all, because the architecture makes the content
agents grounded in 100% of their claims. Testing it requires a condition in
which a content agent speaks without run evidence — a configuration switch, not
more sessions.

**Whether the Planner caused better equity (RQ4).** Not answerable without a
control condition. Entropy was already near-ceiling.

**Anything about the individuals who took part.** All participant-level
instruments are generated and the code-to-name mapping is not published.

---

## Files

| Path | Contents |
|---|---|
| `results.json` | every number above, machine-readable |
| `tables/T1_sessions.csv` … `T11` | the tables quoted here |
| `figures/F1…F11.pdf`, `.png` | the figures, colour, vector |
| `data/sessions.csv`, `members.csv`, `claims.csv`, `trap_windows.csv` | the metric export |
| `data/hidden_tests.csv`, `data/final_code/` | hidden-test scores and the code scored |
| `data/faithfulness.csv` | 638 rows, two rater passes over 319 claims |
| `data/human_annotation.csv` | 160 claims, two annotators, resolved labels, judge label |
| `data/icap.csv`, `icap_double.csv` | 552 coded learner turns, 110 double-coded |
| `data/corrections.csv`, `correction_episodes.md` | 45 episodes, coded and in full |
| `data/reliability.csv` | every kappa with its interval |
