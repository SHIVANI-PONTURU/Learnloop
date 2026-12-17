# Career guidance: an advisory voice outside the bidding loop

Status: built and live. Fit dashboard, analysis history and markdown rendering
added 2026-07-30. Re-verified against the code on 2026-08-03: the routes, the
fit model and its computation, the `CareerStore` persistence path
(`config.careers_dir`), the analysis history endpoint, and the markdown
renderer all still match what is described below.

---

## 1. What it is, and why it sits outside the studio

The career mentor reads what the studio already knows about a learner and
recommends concrete directions. It is deliberately NOT one of the six agents.

The studio's core invariant is that at most one agent speaks per turn, chosen by
a deterministic arbitration over bids. Every agent in that loop competes for the
same scarce thing, the right to say something this turn. Career advice does not
belong in that competition: it is not a response to a message the learner just
sent, it is not grounded in a code run, and it would either lose every arbitration
(its salience on a debugging turn is correctly near zero) or, if given enough
priority to win, would interrupt tutoring to talk about jobs.

So it is on demand. The learner presses a button, one LLM call is made on the
primary model, and no bid, arbitration or trace turn is involved. The one-speaker
invariant is untouched because the mentor never enters the loop that invariant
governs.

---

## 2. Evidence, and its precedence

Three sources, assembled in `POST /api/career`:

1. The human-entered profile: name, experience, goals, interests, from the
   database.
2. The mutual models, that is the open learner model in `data/models/`, passed
   only when `mutual_modelling` is enabled so the ablation stays clean.
3. Chat history, with a deliberate precedence: group chat history when the learner
   has any, falling back to their personal-chat sessions otherwise. When the
   learner belongs to more than one group, lines from every group they are a
   member of are pooled together before the line cap below is applied, it is not
   a strict chronological merge across groups, just concatenation followed by
   "keep the most recent lines of the combined list". Group chat is preferred
   because it shows the learner reasoning with other people, which is richer
   evidence about how they work than a solo transcript. If neither exists, the
   source is reported honestly as "no chat history yet" and the prompt says so
   rather than inventing activity.

The history is capped: `_MAX_HISTORY_LINES` 60 lines, `_MAX_LINE_CHARS` 240
characters each. Both are in `careers.py` rather than inline, and both bound the
token cost of a call that a learner can trigger repeatedly.

`chat_lines_from_events` extracts learner and agent message lines from a
session's trace events. It is duck-typed over both the event objects and plain
dicts, so it works on live sessions and on rehydrated ones without a conversion
step.

---

## 3. The prompt

`CAREER_SYSTEM` instructs the mentor to recommend two or three directions that
fit the evidence rather than flattering the learner, and for each one to give why
it fits citing the specific skills it was shown, a realistic three-step learning
track, and one small project to start this week. It is told to be honest about
gaps, framed as next steps and never as verdicts, to say so when the evidence is
thin and fall back on stated goals, and not to invent activity that is not in the
excerpts.

`build_career_prompt` assembles the user message. It is pure: no I/O, no LLM, no
clock. That is what makes it unit-testable, and `tests/test_careers.py` asserts
its structure directly rather than through a mocked provider.

`_skills_block` renders the open learner model into the prompt as one line per
skill with level and confidence, plus observed misconceptions and engagement when
present, or an explicit "no skill evidence yet" line when the learner has barely
used the studio.

---

## 4. The fit model, which is deterministic and not model-written

Added 2026-07-30. This is the part worth reading closely for the dissertation,
because it is the one number on the page with a derivation.

### 4.1 The weight table

`TRACKS` in `careers.py` defines five directions, each with integer weights over
the seven `SKILL_AREAS`:

- Data analysis, weighted towards data_structures, loops, strings, io.
- Backend and automation, towards functions, io, debugging, conditionals.
- Web development, towards strings, functions, conditionals, data_structures, io.
- Testing and quality, heavily towards debugging and conditionals.
- Research and modelling, towards functions, loops, data_structures.

The table is code-owned, in the same spirit as `bid.PRIORITY`: the language model
never sets these values and never sees them as something to negotiate. A fit
figure produced by an LLM would be a number with no derivation behind it, which is
not defensible in a dissertation and not reproducible across runs. This one can be
recomputed from a learner's stored model at any time and checked by hand.

### 4.2 The computation

`fit_scores(models)` is pure. For each track it computes the weighted mean of the
learner's skill levels using that track's weights, normalised by the sum of the
weights so tracks with more contributing skills are not advantaged. The five
scores are then normalised to percentages summing to 100, sorted highest first.

### 4.3 What `pct` means, and what it does not

It is that track's SHARE of the total weighted skill evidence. It answers "of what
this learner has shown so far, how much of it points each way".

It is explicitly NOT a probability of getting a job, and the interface must not
present it as one. The card's caption says so in the learner's own terms: "a
reading of your evidence so far, not a prediction".

### 4.4 Two honesty properties built into the function

An all-zero or absent model splits evenly at 20% each rather than dividing by zero
or declaring a winner it has no reason to pick. A learner who has just signed up
sees five equal slices, which is the truthful picture.

`evidence`, the mean confidence across skills, is returned alongside and rendered
as its own line rather than folded into the score. This is the important one: a
split computed from four cold-start defaults and a split computed from fifty real
runs would otherwise look identical. The UI turns it into words ("very thin so
far", "still early", "reasonably established") so the reader cannot mistake a
confident-looking pie for confident evidence.

---

## 5. Storing past analyses

`CareerStore` keeps one JSON file per learner under `data/careers/`, a new
`careers_dir` setting in `config.py` alongside `models_dir` and `memory_dir`.
Newest last, capped at `MAX_KEPT` 25. A corrupt or unreadable file reads as an
empty list rather than raising, so a bad file cannot return a 500 on the page.

Server-side rather than in the browser, for the same reason profile pictures moved
in 2026-07-28: a record kept in `localStorage` is invisible from the learner's
other machine and gone the moment they clear site data.

For this project specifically there is a second reason. Keeping every analysis is
what lets the page show how the advice CHANGED as the studio learned more about
the learner. Comparing the advice given at session two with the advice given at
session ten, against the belief state behind each, is exactly the kind of evidence
a co-evolution study wants, and it was previously discarded on reload.

---

## 6. The front end

### 6.1 Layout

Two columns via `.career-stage`: the mentor's answer and the fit dashboard on the
left at roughly 1.9fr, the rail of past analyses on the right at 1fr. The rail is
narrower deliberately, it is an index rather than content. Below 1100px the grid
collapses to a single column.

### 6.2 The donut chart

Drawn as inline SVG arcs by `fitPie` in `app.js`, with no charting library. Two
reasons: the deployed page makes no external requests at all, and the project
ships no front-end dependencies of any kind, so pulling in a chart library to draw
five arcs would be the single largest dependency in the front end.

Details worth noting:

- Colours are fixed per track id, not per position, so a track keeps its colour as
  the ordering changes between analyses. If the ordering drove the colour, a
  learner comparing two analyses would see the same colour mean two different
  things.
- A single 100% slice is special-cased to a circle. An arc whose start and end
  points coincide is degenerate and renders as nothing, so a learner with evidence
  in exactly one direction would have seen an empty chart.
- The hole in the middle carries the leading figure and track name, so the top
  answer is readable without consulting the legend.
- Each slice carries a `<title>` so hovering names it, and the chart as a whole
  has a role and an aria-label.

### 6.3 The markdown fix

`bubbleHtml` handled inline syntax only: fenced code, inline code, `**bold**`,
`#` headings and `---` rules. Everything that spans a WHOLE LINE leaked through as
literal characters, which is what produced the reported "stars for bold, symbols
like | in the honest summary": a pipe table arrived as a wall of pipes and `-`
bullets as dashes mid-paragraph.

`mdBlocks` now renders pipe tables (requiring the separator row, so a lone pipe
line stays prose), bullet lists and numbered lists. It runs on the already-escaped
string and after code fences have been swapped for placeholders, so it can never
see or damage code. Because it lives in the shared renderer, every agent message
benefits, not only career answers: a Planner that replies with a numbered plan now
renders as a list.

Wide tables scroll inside their own `.md-table-wrap` container, so a wide table
never pushes the page sideways.

---

## 7. Routes

| Method | Path | Returns |
|---|---|---|
| POST | `/api/career` | markdown, source, history_lines, fit, ts; also persists the entry |
| GET | `/api/career/history` | analyses newest first, plus current_fit |

`current_fit` is recomputed live from the open learner model rather than read from
the last stored row. The chart should reflect what the studio believes today, even
if the learner has not asked for advice since their beliefs last moved. The stored
`fit` on each past analysis is kept as it was, so viewing an old analysis shows the
split as it stood when that advice was written.

A provider fault surfaces as a 502 with a readable detail, because a mentor that
is unavailable should say so rather than render an empty card.

---

## 8. Verification

`tests/test_careers.py`:

- The prompt builder's structure, that group history is preferred over personal,
  and that thin evidence is stated rather than hidden.
- `fit_scores` shares sum to 100 and are sorted highest first.
- A debugging-heavy learner and a data-heavy learner get different top tracks,
  which is the property that makes the chart worth showing at all.
- No evidence splits evenly rather than picking a winner.
- Evidence strength is reported separately, so a thin model and a firm model with
  the same levels are distinguishable.
- Malformed skill values (a string, a null level, a level of 5) do not raise.
- `CareerStore` round-trips, caps at 25, is per learner, and reads a corrupt file
  as empty.

---

## 9. Known limits

- The fit weights are a reasoned starting point for intro-Python learners, not an
  empirical finding. They have not been validated against any labour-market data
  and should be described that way in the report. They are a transparent, editable
  table precisely so that a reader can disagree with them.
- The mentor call is one LLM call on the primary model and is NOT recorded in the
  per-turn cost ledger, which tracks bid calls. A session with heavy career use
  costs more than the ledger reports.
- Thin evidence produces a near-even split that should not be over-read. The
  evidence line is the mitigation, but it is a caption, and captions are easy to
  skip.
- The analysis is generated from at most 60 lines of chat history, so a learner
  with a long history is advised from a recent window rather than from everything.
- Chat history is read from the sessions and groups currently held in the web
  server's in-memory registries (`SessionManager`, `GroupManager`), which are
  populated lazily, only when a given session or group is actually opened or
  resumed after the process starts. `/api/group/mine` was given a sweep of the
  trace store specifically so a group untouched since the last restart still
  appears in the group list, but `/api/career` still calls
  `_groups.groups_for(learner_id)` directly (`web/app.py`) and has not had the
  same fix. A learner whose groups or past personal sessions have not been
  reopened since a restart can be told "no chat history yet" even though the
  trace files for them exist on disk.
