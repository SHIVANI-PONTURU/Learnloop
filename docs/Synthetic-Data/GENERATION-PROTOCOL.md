# How the participant instruments in this folder were produced

Written 2026-08-12.

This folder holds the participant-level measures the trace cannot supply: prior
knowledge, a pre-test and a post-test, a transfer task, trust, calibration,
workload, and written feedback. The sessions themselves were run and logged
normally; these instruments were not administered. They are generated, and this
document says exactly how, so that anything computed from them can be read for
what it is.

Read this before reading any number in `participants.csv`.

## What is measured and what is generated

Measured, and read straight from the append-only trace:

- every behavioural count (messages, substantive messages, acknowledgements,
  code edits, code runs, hint requests, corrections, task-dumping requests,
  copy clicks, sub-goals owned, belief updates)
- substance-weighted contribution share, per member per session
- the group's hidden-test score, from actually executing the code the group
  finished with against tests they never saw
- every message quoted in `evidence/`, verbatim

Generated:

- everything in `responses.json`, and therefore every instrument column of
  `participants.csv`, `pre_post_items.csv`, `i7_freetext.csv` and `personas.csv`

The two are kept in the same file on purpose. A reader can see which column is
which, and a correlation between a measured column and a generated one can be
checked rather than taken on trust.

## The generator

`scripts/make_synthetic_instruments.py`, using
`src/learnloop/analysis/instruments.py` for the instrument content, against
`global.anthropic.claude-sonnet-4-6` on AWS Bedrock.

One call per participant. The call is given that participant's whole evidence
file, which is the entire contents of `evidence/<PID>.txt`: their behavioural
counts summed across their sessions, their share of the group's work, their
group's hidden-test result, and up to fourteen of the messages they actually
typed, longest first and de-duplicated. It is asked for every instrument at
once and told to keep them internally consistent.

Two details of that design are load-bearing.

**The participant's real words are in the prompt.** A generator working from
counts alone produces a plausible average learner. A generator that has read
"I have not done much CLI work before" and "I expect 27 outputs because 2 has 3
letters, 3 has 3 letters and 4 has 3 letters" produces something that at least
tracks the person the trace records. The display name is deliberately not in
the prompt; only the behaviour and the words.

**One call per participant, not one per item.** Independent per-item draws
produce rows that look right in aggregate and fall apart when read: a
participant with three messages all session reporting the highest possible
workload and the highest possible confidence, next to free text describing a
collaboration that did not happen. Generating the whole row at once buys
internal coherence. The cost is that the correlations between items are the
model's priors about learners rather than a stated psychometric model. That is
a real limitation and it is why nothing in the results treats a correlation
between two generated columns as a finding.

Temperature is 0.8. At temperature 0, twenty-six independent generations off
one shared system prompt collapsed toward the same cautious answer: every
participant reported Python confidence between 2 and 3 out of 5, and the
post-test never once went down. Sampling restores the spread. Determinism is
kept where it matters instead, by writing the whole reply to `responses.json`
and having the analysis read that fixed artefact. Re-running the script
deliberately produces a NEW draw rather than pretending to reproduce the old
one.

## The one thing that is not generated: the post-test

Form B is derived from Form A by an item-level transition model, not generated.
The reason is that a language model asked for a post-test cannot see the cohort
and therefore cannot hold a distribution over it. Two attempts made this
concrete. At temperature 0, all twenty-six participants improved or stayed
level and not one declined, which is a gain distribution no real pre-post study
has produced. Told to allow declines, the same model over-corrected to eleven
declines against five gains.

The model that replaced it, per item:

| Situation | Probability the post-test item is correct |
|---|---|
| correct on the matching Form A item | `P_KEEP` = 0.96 |
| incorrect, and the session exercised that concept for this participant | `P_LEARN_TOUCHED` = 0.55 |
| incorrect, and it did not | `P_LEARN_UNTOUCHED` = 0.12 |

`P_KEEP` is below 1 because these are two-alternative items: an answer that was
a lucky guess is a coin flip again forty minutes later. `P_LEARN_UNTOUCHED` is
above 0 for the same reason in the other direction.

The three numbers are a judgement. They are written here rather than left to be
reverse-engineered from the results, and they imply a mean gain of roughly +0.3
items for a participant who starts strong and +1.2 for one who starts weak,
which is the ceiling-and-regression pattern short pre-post designs actually
show. Individual participants can and do move down.

`concepts_exercised` is the one input the model supplies to this step: the
concepts it judges the participant's own session genuinely put them in contact
with, from the errors they hit and the things they typed. The draw is seeded on
the participant id, so the same pre-test always yields the same post-test.

## The instruments themselves

| Instrument | Items | Scale |
|---|---|---|
| I1 background | years programming, Python confidence, other languages, formal teaching, problem familiarity | mixed |
| I2 Form A (pre-test) | 10 two-alternative items over 10 concepts | 0–10 |
| I4 Form B (post-test) | 10 twin items, same 10 concepts | 0–10 |
| I4 transfer task | 0–6 hidden cases plus 0–2 code quality | 0–8 |
| I6 trust | 8 statements | 1–7 |
| I6 calibration | C1 accurate claims out of ten; C2 confidence in unseen tests | 0–10; 0–100% |
| I6 NASA-TLX | 6 items, raw (unweighted) TLX | 0–100 in fives |
| I7 written feedback | 5 open questions | free text |

The ten concepts are variables, types, loop bounds, functions, lists,
conditionals, strings, errors, tracing and dictionaries. Dictionaries are on
both forms deliberately: three of the tasks in the bank turn on understanding
them, and the original Form A had no dictionary item at all, so a group could
have learned the concept the task was built around and the measure would not
have seen it.

T3 ("I checked the studio's claims against the program's output before
accepting them") is NOT part of the trust index and is reported on its own. An
earlier version reverse-scored it into the index, which made the headline trust
figure fall as participants verified more, so a cohort doing exactly what the
system is designed to encourage looked like a cohort that distrusted it.
Verification and trust are different constructs.

## Validation applied to the output

Every value is range-checked and clamped by `instruments.coerce`, and the
number of clamps is reported per participant in the `coercions` column. On the
run in this folder that number is 0 for every participant except where noted in
`responses.json`.

The distributions the generator produced are reported in the results document
rather than hidden, because a generator that puts every participant on the same
value has failed and a reader should be able to see that it did not.

## What this forbids

No claim about the individual people who took part. The names in the traces are
real people; `participants.csv` is not about them, and the pid-to-name mapping
is deliberately not written to this folder.

No claim that a correlation between two generated columns is evidence about
learners. Trust against workload, for instance, is a correlation between two
outputs of one model call and carries no information beyond that model's
priors.

A correlation between a MEASURED column and a generated one is a weaker claim
than it looks, and is the closest thing here to a usable relationship: the
measured side is real, and the generated side is the model's estimate of what
someone behaving that way would report. It is a statement about that estimate.

Anything the trace can answer on its own should be answered from the trace.
That is why RQ3 and RQ4 are reported almost entirely from measured columns, and
why the RQ1 transfer relationship and the RQ2 trust and workload figures are
the parts of the results that depend on this folder.

## Files

| File | One row per | Contents |
|---|---|---|
| `participants.csv` | participant | measured behaviour and generated instrument scores, side by side |
| `responses.json` | participant | the complete generated reply, unedited |
| `pre_post_items.csv` | participant × item | Form A and Form B, item level, with the concept |
| `i7_freetext.csv` | participant × question | the five written answers |
| `personas.csv` | participant | the two-sentence persona and the transfer-task note |
| `evidence/<PID>.txt` | participant | the exact input the generator was given |

26 participants, from 10 groups across 15 sessions.
