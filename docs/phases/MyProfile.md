# My Profile: the open learner model, made visible and negotiable

Status: built and live. Last verified against the code on 2026-08-03.

This document describes the profile page end to end: what it shows, where every
number on it comes from, the exact update rules behind those numbers, and every
route that reads or writes them. It is the implementation reference for proposal
section 4.4 and for the RQ2 co-evolution claim.

This pass re-read `coevolution.py`, `config.py`, `memory.py`, `llm/mantle_small.py`,
`trace/event_types.py`, `analysis/metrics.py`, `orchestration/facilitation.py`,
the profile-related routes in `web/app.py`, `web/prefs.py`, `web/avatar.py`,
`web/titles.py`, `static/index.html` and `static/onboarding.js` against this
document, and corrected or extended it where the code disagreed. Sections 1, 2, 4
and 6 were checked and found unchanged from the 2026-07-30 pass; everything
touching `belief_step`/`belief_confidence_damping`, the narrative, settings,
memory and history is verified fresh here.

---

## 1. What the page is, and why it exists

Most tutoring systems keep a model of the learner and never show it. The learner
cannot see what the system believes about them, cannot tell where that belief
came from, and cannot argue with it.

An open learner model (OLM) is the opposite: the system's estimate of the
learner is part of the interface. A negotiable open learner model goes one step
further and lets the learner change it. LearnLoop implements the negotiable kind.
Everything on the profile page is a real value read from the same store the
agents read when they decide what to say, not a display-only summary computed for
the page. If the page says the studio thinks you are shaky on loops, that is the
number that shaped the last thing an agent said to you.

Three things follow from that, and they are the reason the page is built the way
it is:

1. Every number has to be traceable to an event. Each change is written to the
   append-only trace as a `belief_update` carrying before, after and a reason,
   causally linked to whatever caused it.
2. Nothing may adapt silently. If a value moved, the learner can see it moved and
   why.
3. The learner can overrule it. A skill estimate and the narrative are both
   editable, and the edit is itself an event.

---

## 2. The three mutual models

All of it lives in `src/learnloop/coevolution.py`, one JSON file per learner
under `data/models/`. The store is a dict with three models plus one scalar.

### 2.1 `ai_model_of_learner`, what the studio believes about you

```
skills: {area: {level, confidence, observations}}   for the seven SKILL_AREAS
misconceptions: [{text, topic, ts, source_event}]
preferred_scaffolding: {hint_level}
engagement: "low" | "neutral" | "high"
narrative: ""                  the account of you in words
narrative_edited: ""           ISO timestamp of the learner's own edit
```

The seven skill areas are fixed in code: loops, conditionals, functions,
data_structures, strings, io, debugging. They are the vocabulary the whole system
shares, so a questionnaire rating, a run result and a career fit weight all refer
to the same seven names with no translation table in between.

`level` is the estimate itself, 0 to 1. `confidence` is how sure the studio is of
that estimate, also 0 to 1, and it is a separate axis on purpose: "we think you
are strong at loops and we are sure" and "we think you are strong at loops but we
are guessing" should not look the same. `observations` counts how many pieces of
evidence have touched that skill.

Cold start is `level` 0.30 and `confidence` 0.20 for every area. A low level with
a low confidence is the honest starting position: it says the studio assumes
little and knows less.

### 2.2 `learner_model_of_ai`, what the studio thinks you believe about it

```
perceived_reliability: 0.70     how much the studio thinks you trust its answers
corrections: 0                  how many times you have corrected it
blind_spots: [{agent, text, ts}]
```

### 2.3 `ai_self_model`, what the studio admits about itself

```
confidence_by_agent: {critic, debugger, planner, solver, motivator} all at 0.70
blind_spots: []
hypotheses: []
```

This is the part usually hidden. When a learner corrects the Debugger, the
Debugger's own confidence drops and the correction is recorded as a blind spot
against it by name.

### 2.4 `trust_signal`, a single scalar starting at 0.60

Covered on its own in section 4, because it is the value most often misread.

---

## 3. The update rules, exactly

Two config values govern how fast a skill level moves in response to a passing or
failing run (section 3.1). Corrections, the negotiable edit and the self-report
questionnaire (3.2 to 3.4) use their own fixed deltas, not these two values. Both
were added on 2026-07-30 and both live in `config.py` because they are study
parameters, not inline constants:

- `belief_step` = 0.12, how far one observation moves a level before damping.
- `belief_confidence_damping` = 0.6.

The effective step is

```
step = belief_step * (1 - belief_confidence_damping * confidence)
```

so a cold-start skill (confidence 0.2) moves about 0.11, and a well-observed one
(confidence 0.8) moves about 0.06. The reasoning: an estimate the studio is
unsure of should move readily on new evidence, and one it has watched fifty times
should not lurch because of a single run. Damping is what lets early sessions be
responsive without letting late evidence thrash a settled estimate.

These numbers replaced a hard-coded 0.04. At 0.04 a skill needed roughly seven
passing runs on the same topic to cross the 0.55 mark, so within one session no
belief ever visibly changed and every learner's open model read identically. That
was reported as "the belief state is not updating, it seems like a pre-written
script", and it was a genuine validity problem for RQ2, not only a UI complaint.

### 3.1 `apply_run_result`, passive evidence from the sandbox

A passing run raises `level` by the damped step for each involved topic and
raises `confidence` by a flat 0.06. A failing run also counts, at half weight,
which matters: a system that only learns from success cannot distinguish a
learner who never fails from one who never tries. Each touched skill increments
`observations`, and the model's own `runs_observed` counter increments once.

A failing run only lowers the skills the failure is actually attributed to
(`faults.localise_fault`, see Phase-5.md §3.1a). Skills the code exercised but
the failure did not implicate keep their level and gain confidence +0.02: the run
showed us they were used, and said nothing about whether they were right. Skills
the code never touched are not written at all. Before 2026-08-05 a single failing
run docked every skill area in the file, so a learner whose only mistake was a
loop bound was recorded on the profile page as having got worse at functions,
strings and IO in the same instant, on a run that had just demonstrated them
working.

`runs_observed` exists because the narrative's "built from N runs I have watched"
used to sum the per-skill `observations` counters, which counts each run once per
topic it touched: two runs of a five-concept program were reported to the learner
as eleven runs, on the page whose whole purpose is being an honest account of
what the system believes and why. Model files written before the counter fall
back to the largest single per-skill count, a lower bound.

### 3.2 `apply_correction`, the heart of the loop

When a learner contradicts an agent, four things happen at once:

1. The learner's skill estimate rises by 0.08 in the involved topics, and
   confidence in that estimate rises by 0.05. Correcting the system is strong
   evidence of understanding.
2. That agent's entry in `confidence_by_agent` falls by 0.10, and the correction
   is appended to `ai_self_model.blind_spots` with the agent's name and the
   learner's words.
3. `perceived_reliability` falls by 0.05 and the `corrections` counter
   increments.
4. `trust_signal` rises by 0.02.

### 3.3 `edit_skill`, the negotiable part

The learner overwrites the level directly. Confidence is reset to 0.4 rather than
kept: the studio now has the learner's word for it, which is worth something but
not as much as watching them run code. `trust_signal` rises by 0.02.

### 3.4 `apply_self_report`, the questionnaire

Covered in section 5.

### 3.5 `set_narrative`, what the learner rewrites

`compose_narrative` builds the plain-English account from the numbers: it is
deliberately deterministic and LLM-free, because this is the text shown to the
learner as what the system believes, and it has to be a faithful reading of the
stored model rather than a paraphrase that could drift from it. It lists which
skills look strong, middling or weak (with level and observation count for each),
recent misconceptions, engagement, and preferred hint level, and it names the
skills nobody has watched yet as defaults rather than judgements.

`narrative()` is what the page actually reads: the learner's own edited text if
they have written one, `compose_narrative()` otherwise. `set_narrative` is the
write path (`PUT /api/beliefs/narrative`): it stores the learner's text (capped at
4000 characters) into `ai_model_of_learner.narrative`, stamps
`narrative_edited` with the current time, and returns one `belief_update` record
with reason `"learner_edited_narrative"`, exactly like any other change.

The edit is not display-only. `context_block`, the function that assembles what
the agents actually see, checks for a non-empty narrative and, if present, adds a
line telling the agents to treat it as more authoritative than the numeric skill
estimates above it. A learner who rewrites the studio's account of them is
changing what the next agent message is built from, not just what the profile
page shows.

---

## 4. Perceived reliability and the engagement signal are not the same thing

This is the single most confusing part of the page, and it is worth stating
carefully because the two numbers move in opposite directions after the same
action.

Correcting the studio does this:

- `perceived_reliability` falls by 0.05.
- `trust_signal` rises by 0.02.

That is not a bug. They measure different constructs:

`perceived_reliability` is trust in the answers. You caught the system in an
error, so the evidence says you found it less reliable than you had assumed. Down
is correct.

`trust_signal` is not about the answers at all. It is engagement and agency:
whether the learner feels able to push back and be heard. This is the construct
RQ1 actually cares about. The failure mode the dissertation sets out to measure is
over-reliance, a learner who accepts whatever the system says without checking.
On that framing, silent agreement is the worrying signal and pushing back is the
healthy one, so a learner who corrects the studio is engaging with it rather than
deferring to it, and the number goes up.

### Known limitation, and it is a real one

The name is misleading. "Trust signal" reads as "how much the learner trusts the
system", which is `perceived_reliability`, not this. The interface copy on the
profile page was rewritten on 2026-07-30 to label it as an engagement signal and
to say explicitly why the two move in opposite directions, but the stored field is
still called `trust_signal`.

Worse, the field only ever increases. A search of the codebase finds exactly two
writes, `+0.02` on a correction and `+0.02` on a skill edit, and nothing anywhere
decreases it. So it is a monotonically rising engagement counter, not a signal
with two directions. For a pre-registered instrument that is a limitation to
declare rather than a value to read as a trust measurement: a learner who engages
heavily early and disengages completely later will show the same figure as one
who engaged throughout.

Two things would fix it, and both are deliberately not done yet because they
change a persisted field in a research instrument mid-study: renaming the field to
`engagement_signal`, and giving it a downward path (decay over turns with no
correction or edit, or a decrement on accept-without-question).

---

## 5. The onboarding questionnaire, and how it seeds beliefs

Yes, the questionnaire does update the studio's beliefs about the learner. It is
not a separate advisory blob shown only on the profile page: it writes into the
same `ai_model_of_learner.skills` values that shape what the agents say.

The flow lives in `src/learnloop/web/static/onboarding.js`, eight steps, one
question per screen: name, experience, languages, hardest topics, per-topic
confidence sliders, tone, hint depth, goals and interests. The confidence step is
skipped entirely when no topics were picked, so the progress rail counts only the
screens the learner will actually see.

Two structural decisions:

- The steps are data. `STEPS` is an array where each entry knows how to render
  itself, how to read its answer back, and whether it is satisfied. Adding or
  reordering a question is a change to that array and nothing else.
- It saves as it goes. Each Continue sends a PUT with only that step's fields, so
  closing the tab on question four keeps the first three. Only the last step sends
  `completed: true`, and only that call seeds the beliefs, so a half-finished run
  never writes a partial model.

`CoEvolution.apply_self_report` does the seeding:

1. `EXPERIENCE_BASELINE` maps the stated experience to a level applied to all
   seven skills: beginner 0.30, some 0.45, confident 0.60. Beginner is exactly the
   cold-start default, so saying "I am new to programming" deliberately changes
   nothing rather than penalising the learner for honesty.
2. Per-topic self-ratings are applied second and win where they overlap, because
   a specific rating is better evidence than a blanket experience level.
3. If the weakest rating is 0.35 or lower, `preferred_scaffolding.hint_level` is
   set to 2. One rung up from the default, never higher: a learner who says a
   topic is hard wants scaffolding sooner, but the ladder is still meant to be
   climbed.

What it deliberately does NOT touch:

- `skills.*.confidence` stays at the 0.20 cold-start value. This is the honest
  reading of a self-report, and it has a concrete consequence: because the
  effective step is damped by confidence, the first executed run carries more
  weight than anything the learner asserted here.
- `trust_signal` is untouched. Filling in a form is not the learner exercising
  control over a belief the studio had already formed.

Provenance is the whole reason this is defensible. The caller emits a
`self_report` trace event and tags every resulting `belief_update` with
`source="self_report"`, so an analysis can separate asserted beliefs from ones
derived from executed evidence. Without that separation, seeding the model from a
questionnaire would contaminate the RQ2 measurement.

The profile page itself carries two ways back into this. The "About you" card
(`static/index.html`, the `#view-profile` section) edits name, experience level,
languages, goals and interests directly through `PUT /api/profile`, independent of
the questionnaire flow, for a learner who wants to change one field without
re-running eight steps. And if the questionnaire was skipped or abandoned partway,
the same card shows an "your setup is not finished" banner with a "Finish setup"
button that reopens `onboarding.js` from wherever it left off (`GET /api/onboarding`
resumes from whatever was already saved), rather than starting over.

---

## 6. Avatars

Server-side since 2026-07-28. Before that they were kept in `localStorage` keyed
by display name, which meant a picture set on one laptop was invisible from
another machine and to every teammate.

The store is an `Avatar` table plus files under `data/avatars/`. A descriptor is
one of three shapes: `null` (draw a creature derived from the name),
`{kind: "animal", style: N}` (a creature chosen deliberately), or
`{kind: "photo", v: N}` (an uploaded photo at version N).

The creatures are drawn in `avatars.js`, twelve animals as inline SVG. Drawing
rather than fetching avoids a network call per render, a licence to check, and a
broken face whenever the studio runs offline. The choice is deterministic from the
learner's name, so somebody who never opened the picker is still the same creature
to everyone in every group.

An uploaded photo is layered OVER the creature rather than replacing it, with
`onerror="this.remove()"`. A photo that 404s or has not downloaded yet reveals the
creature underneath instead of a broken-image icon.

Uploads are downscaled in the browser to 256px and centre-cropped square before
being sent, and capped at 400 KB server-side.

`GET /api/avatar/{learner_id}` is the one route in the application that overrides
the app-wide `Cache-Control: no-store`, setting `private, max-age=604800` instead.
The URL carries `?v=<version>`, so the bytes behind any one URL never change and
can be cached hard; without this, every member's photo would be refetched on every
2.5 second group poll.

---

## 7. Session memory on the profile

`GET /api/memory` returns the distilled per-session summaries from
`src/learnloop/memory.py`. Two texts exist per session and the distinction
matters:

- `summary`, a deterministic line rendered from the distilled record by
  `summary_line`. This is what the AGENTS are given in their context block. It is
  derived from the trace with no model involved, because a hallucinated memory
  would poison every later session.
- `recap`, an optional one-paragraph rewrite by a small model, shown to the
  learner only.

The recap is gated by `memory_llm_summary` (now true) and
`memory_summary_model`, set to `google.gemma-3-12b-it` from the author's Mantle
console. Because `google.*` is not served by the Messages surface the Anthropic
SDK wraps, `llm/mantle_small.py` dispatches it to the same Mantle host's
OpenAI-compatible surface, which is bearer-auth only and needs
`AWS_BEARER_TOKEN_BEDROCK` (or `BEDROCK_API_KEY` as a fallback env var). Any
failure, including a missing key, returns an empty string and the deterministic
line is shown instead, so the feature cannot take down a page load. The recap
call runs once, at the moment a finished session is first distilled, and its
output is cached in that session's record on disk, so re-viewing the profile page
never triggers another model call; a record with no recap simply has no `recap`
key at all, rather than an empty string, and the panel falls back to the
trace-derived line alone.

The profile panel shows the recap as the lead text with the trace-derived line
beneath it, rather than replacing one with the other. Showing both is what lets a
reader check the prose against the facts it was written from.

---

## 8. Per-learner settings

A sibling of the profile page rather than part of it: reached from the same
account menu (`static/index.html`, `#view-settings`), and it is where tone,
difficulty, hint depth and the feedback toggles actually live, even though the
onboarding questionnaire also collects tone and hint depth on day one.

`src/learnloop/web/prefs.py` splits every preference into two kinds:

- UI-only (`show_latency`, `show_cost`, `idle_nudge_s`): applied entirely in the
  browser, stored here only so they follow the learner across machines.
- Engine-affecting (`language`, `languages`, `difficulty`, `tone`, `hints_enabled`,
  `explanations_enabled`, `motivator_enabled`, `solver_enabled`,
  `max_session_llm_calls`): applied when a session is created. Tone and
  difficulty become an explicit `[LEARNER PREFERENCES]` context block
  (`prefs_context_block`), the same injection pattern as the learner model, so a
  personalization choice is visible in the trace rather than a hidden prompt
  change.

Defaults (`DEFAULTS` in `prefs.py`): `difficulty="beginner"`, `tone="socratic"`,
`hint_depth=5` (the top rung, so the default changes nothing), all four feedback
toggles `True`, `idle_nudge_s=60`, `max_session_llm_calls=400`. `validate()`
clamps out-of-range values and drops unknown ones back to the default rather than
rejecting the request: `idle_nudge_s` to 15 to 600, `hint_depth` to 1 to 5,
`max_session_llm_calls` to 10 to 2000, and an illegal `tone`, `difficulty` or
`language` is silently dropped. `prefs_context_block` returns an empty string on
the defaults, so a learner who has never touched Settings injects nothing extra
into any prompt.

One JSON file per learner under `data/settings/` (`PrefsStore`,
`settings_dir` in `config.py`). The languages a learner picked in the
questionnaire are mirrored into `languages` here so they reach the agents
through this same logged block, but `hint_depth` is stored, validated and
returned to the browser without ever being read by the hint ladder (section 12).

There used to be a `theme` field; there no longer is one. A light/dark toggle
exists in the UI, but it is deliberately client-side only (an inline head script
plus an `ll_theme` `localStorage` key), because a theme fetched from
`/api/settings` can only arrive after the first paint, which would be a flash of
the wrong theme on every load. A settings file written before the field was
removed still loads: `validate()` drops an unrecognised `theme` key silently
rather than rejecting the rest of the file.

---

## 9. Session history and titles

The History view (`#view-history`, reached from the sidebar, not the account
menu) lists every past session, split into group and personal columns, straight
from the append-only traces, so it survives a server restart. Two things make
this list usable rather than a wall of session ids.

**Filtering.** `has_real_input` (`src/learnloop/web/titles.py`) excludes a
session where the learner never typed a real question, ran code, or edited
code. This matters because the web layer sends synthetic `learner_message`
events on the learner's behalf for the Run and Hint buttons and similar UI
actions (a fixed list of canned openings such as "i've updated my code and run
it" or "can you give me a hint"); without filtering these out, every session
ever opened, even one immediately abandoned, would appear in the list.

**Titles.** Each session is named by one cheap LLM call rather than shown by id.
`generate_title` sends the last 1200 characters of code, the error signature and
up to six typed questions to a small system prompt asking for a 3 to 6 word
Title Case name for the topic or problem (never an echo of the learner's words),
and falls back to `deterministic_title` on any model error: the learner's first
real question trimmed to 8 words, or `"{Language}: {ErrorType} debugging"` if
there was an error, or `"{Language} code session"` if there is code but no
error, or `"(session)"` if there is neither. `TitleStore` caches the result in
`data/titles.json`, keyed by session id, against a `content_signature` (count of
real questions, count of runs, error signature, length of the last code), so a
cached title is reused until the session's content actually changes, not merely
reopened; a fallback title is left uncached so a real one is generated on a
later visit.

`GET /api/history` caps itself at `_HISTORY_TITLE_BUDGET = 8` fresh LLM titling
calls per request (`web/app.py`), newest sessions first; any session beyond that
budget gets the deterministic fallback for this page load. A group session with
a human-chosen project title uses that title instead of a generated one.

---

## 10. Routes

All of these require an authenticated user (`require_user`) except where noted.

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/profile` | | user, mutual_modelling flag, skill_areas, models |
| PUT | `/api/profile` | name, goals, interests, experience | updated user |
| GET | `/api/onboarding` | | saved answers, profile, tone, hint_depth, skill_areas, completed |
| PUT | `/api/onboarding` | one step's fields, plus completed on the last | saved state; seeds beliefs when completed |
| PUT | `/api/profile/avatar` | kind animal+style, or kind photo+data URL | the new descriptor |
| GET | `/api/avatar/{learner_id}` | | the photo bytes, long cache header (uses `current_user`) |
| PUT | `/api/profile/skill` | skill, level | belief updates (negotiable OLM) |
| GET | `/api/beliefs` | | enabled, learner_id, models, narrative |
| PUT | `/api/beliefs/narrative` | text | the learner's rewritten narrative |
| GET | `/api/session/{sid}/beliefs` | | the same models, scoped to one session |
| GET | `/api/group/{gid}/beliefs` | | one model block per group member, via `shared_coevolution` |
| GET | `/api/memory` | | enabled, sessions each with a `summary` and, if generated, a `recap` |
| GET | `/api/settings` | | prefs, and the legal difficulty/tone/language options |
| PUT | `/api/settings` | prefs (partial) | the merged, validated prefs |
| GET | `/api/history` | | every session with real learner input, personal and group, each titled |
| GET | `/api/history/{sid}` | | the full event list of one session, read-only |

`GET /api/beliefs` exists separately from the session-scoped route because the
models belong to the LEARNER, not to a session. Reading them by learner id is what
makes "the studio already knows me in a new group" observable.
`GET /api/group/{gid}/beliefs` is the group's own variant of the same idea: one
block per member of the group, not just the signed-in learner, so a project's
Beliefs tab can show what the studio has built about every teammate, each still
keyed and persisted by that teammate's own learner id.

---

## 11. Verification

Offline tests, no network, no AWS, no Docker:

- `tests/test_coevolution.py`: the belief step and damping, failing runs counting
  at half weight, the observations counter, correction handling, the ablation
  switch.
- `tests/test_onboarding.py`: the questionnaire's write path, `apply_self_report`
  seeding, the experience baseline, per-topic override, hint-level bump, and that
  self-report is its own event type distinct from a correction.
- `tests/test_narrative.py`: `compose_narrative` reporting real values, and the
  learner's edit taking precedence.
- `tests/test_avatar.py`: descriptor round-trips, data-URL decoding, size cap,
  path safety, determinism from the name.
- `tests/test_memory.py`: distillation, the off-by-default and fail-soft paths of
  the small-model recap.
- `tests/test_prefs.py`: the prefs schema, partial-update merging, unknown keys
  being dropped, and that the theme is not a server-side preference.
- `tests/test_titles.py`: empty and canned-only sessions producing no real input,
  the deterministic fallback, LLM titling with quote/punctuation stripping, and
  the cache refreshing only when a session's `content_signature` changes.

---

## 12. Known limits

- The `trust_signal` naming and its one-directional behaviour, section 4.
- Anonymous sessions key mutual models by session id while the profile page keys
  by "anonymous". Only matters if `require_auth` is false.
- `prefs.hint_depth` (section 8) is collected by the questionnaire, validated,
  stored and sent to the browser, but never actually reaches the hint ladder. A
  learner who sets it gets no behavioural change. This is a real unfixed bug, not
  a documented seam.
- `detect_correction`'s keyword list can false-positive (for example "no, it works
  now!"). The "challenge this" button is the primary and reliable mechanism; the
  keyword path is documented rather than silently relied on.
