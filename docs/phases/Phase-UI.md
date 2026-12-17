# Web UI, the studio front end (cross-cutting layer, not a roadmap phase)

Goal: drive the whole engine, studio and baseline, personal and group, from a
browser, with the bid/arbitration decision made visible, instead of the
`studio_run.py` REPL. This is not one of the proposal's numbered phases (0
through 6). It is a presentation layer over the existing engine: every route in
`app.py` runs one engine method and returns the trace events it produced, and
changes no engine code itself.

## 1. Why a no-build vanilla SPA

The front end is one HTML file (`static/index.html`) plus four JS files
(`app.js`, `redesign.js`, `onboarding.js`, `avatars.js`) and two CSS files
(`app.css`, `redesign.css`). There is no framework, no bundler and no
`npm install`. FastAPI serves the files exactly as they are from a
`StaticFiles` mount at `/static` (the last line of `app.py`).

That is deliberate for a dissertation artefact. Reproducibility: cloning the
repo and running `pip install -e ".[web]"` is enough, there is no separate JS
toolchain, no lockfile to go stale, no Node version to pin. Auditability: the
whole client is plain JS that reads straight off the same trace events the
analysis pipeline reads, with no compiled bundle sitting between "what the
code says" and "what runs in the browser."

The one exception is typographic, not functional: the `<head>` loads three
Google Fonts (Fredoka, Nunito, JetBrains Mono) over a `fonts.googleapis.com`
link. Everything that executes, every line of JS and CSS, is still served by
the app itself.

`redesign.js` and `onboarding.js` load after `app.js` and are additive: they
patch in the header, Home, the avatar picker, the theme toggle and the
first-run questionnaire by wrapping a handful of `app.js` functions
(`switchView`, `startApp`, `applyGroupState`) rather than duplicating them.
`avatars.js` loads first because the other two call `avatarFor()`.

## 2. Design decisions

| Decision | Choice |
|---|---|
| Layout | Chat-first: the transcript is front and centre; the editor, console and inspector live in a side drawer, labelled "Workspace", with tabs. |
| Orchestration transparency | The bid and arbitration inspector renders every candidate's score breakdown, the winner and why, or the silence and why, straight from the `bid` / `arbitration_decision` / `llm_cost` trace events each route returns. |
| Run mode | Live only. The real Bedrock provider and the configured sandbox (Docker by default); there is no scripted or demo engine. |
| Session | Free-form, no preset task. A group's "task" is the project brief typed at creation. |
| Condition A/B | The orchestrator on/off toggle switches between the six-agent studio (Condition B) and the single baseline tutor (Condition A), starting a fresh session either way. |
| Auth | Email and password, HTTP-only session cookies; `config.require_auth` gates every route. |
| Personalization | A first-run questionnaire plus a Settings page write to an explicit, logged context block (`prefs.py`), never a hidden prompt change. |
| Avatars | A creature drawn deterministically from the learner's name, or an uploaded photo; both are stored server-side so the choice follows the account across machines. |
| Theme | One colour palette, light and dark, chosen client-side with no server round trip. |
| Stack | FastAPI plus a no-build vanilla SPA; nothing that runs comes from a CDN. |

## 3. What was built

```
src/learnloop/web/
├── __init__.py    lazy `app` export (imports without FastAPI installed)
├── app.py         FastAPI routes, a thin driver over the engine (62 routes; grep "@app.get\|@app.post\|@app.put" for the full list)
├── group.py       GroupSession / GroupManager, the collaborative mode
├── session.py     personal-session Session / SessionManager
├── rehydrate.py   rebuild a live Session or GroupSession from its trace
├── live.py        engine_state() / guard(), the snapshot shape shared by both session kinds
├── db.py          SQLAlchemy models: User, AuthSession, Avatar, Onboarding, GroupInvite, Notification, EmailToken
├── security.py    scrypt password hashing, session/reset tokens
├── prefs.py       per-learner preferences store, and the prefs -> context-block translation
├── avatar.py      uploaded-photo validation (by magic number) and on-disk storage
├── titles.py      AI-generated History session titles, cached per session
├── mail.py        Resend HTTP mailer with a console fallback
├── careers.py     career-mentor prompt and the deterministic career-fit model
└── static/
    ├── index.html    the single page: auth screen, app shell, seven views, onboarding
    ├── app.js        chat, inspector, personal session and group logic (3458 lines)
    ├── redesign.js   header nav, Home, the Users tab, the avatar picker, the theme toggle (513 lines)
    ├── onboarding.js the first-run questionnaire (381 lines)
    ├── avatars.js    drawn-creature SVGs and avatarFor() (182 lines)
    ├── app.css       design system: palette, layout, components (1462 lines)
    └── redesign.css  auth screen, Home, responsive breakpoints, notifications (708 lines)
scripts/web.py          launcher: python scripts/web.py
scripts/web_preview.py  same app for the Claude Code preview pane (probes Docker before choosing a sandbox)
.claude/launch.json     preview/dev-server config
pyproject.toml          [project.optional-dependencies] web = fastapi, uvicorn, sqlalchemy, psycopg
```

Every route runs one engine method and returns the new trace events it
produced plus a small state snapshot; the browser renders chat, the inspector
and every panel from those events. Personal sessions and groups share one
snapshot shape (`web/live.py::engine_state`), so a field added for one is
never missing from the other.

## 4. The auth screen

Signed out, the browser shows `#auth-screen`: an even two-column split
(`grid-template-columns: 1fr 1fr`), Loopy holding a laptop on the left, the
sign-in card on the right.

The sign-in card is `min(600px, 100%)` wide. The robot is
`width: clamp(180px, min(34vw, 48vh), 460px)`, sized against whichever
viewport axis is smaller, so it shrinks on a short window as well as a narrow
one. Below 900px width the art column is hidden entirely rather than stacked
(`grid-template-columns: 1fr`), so the form can never be pushed below the fold
on a small screen. Below 620px height the copy under the robot goes first,
then the card's padding shrinks (verified directly in `redesign.css`).

Four forms share the card, one visible at a time: sign in and create account
(`POST /api/auth/register`, `/login`), forgot password (`POST /api/auth/forgot`,
which always reports success so the endpoint cannot be used to test which
addresses are registered), and reset password (`POST /api/auth/reset`, shown
when the page opens on `?reset=TOKEN`, single-use, expiring in two hours).
Passwords are hashed with scrypt (`web/security.py`), no extra dependency.

A brand-new account is routed into the first-run questionnaire (section 11)
rather than straight into the studio; an account that never finished it is
offered the same flow again at sign-in, and can always skip.

## 5. The app shell

Once signed in, `#app` shows a header, and inside the studio a sidebar.

The header has a two-destination nav, Home and Studio. Home is the landing
page; Studio is everything else, so no destination is offered by two
different lists. Beside it: a light/dark theme button, a notifications bell
with an unread badge, and the account menu (picture, name, Profile, Settings,
sign out).

The sidebar exists only inside the studio; Home has no sidebar and uses the
header nav alone. It lists five destinations: Home, Group chat, Personal
chat, Career guidance, History. It minimises to a 64px icon rail, never to
nothing, and the same button expands it again. Between roughly 560px and
1000px of window width it is forced to the rail regardless of the stored
preference, a fix for a snapped-half-screen window that used to hide the
sidebar and the header nav at the same width, leaving no visible navigation
at all; below 560px it becomes an off-canvas drawer behind a hamburger
button.

The drawer inside a chat (`#drawer` in personal chat, `#g-drawer` in group
chat) follows the same two-widths-never-zero pattern, collapsing to a 60px
tab rail. Both drawers are named "Workspace" in the UI; Orchestrator, Code &
Run and Beliefs (personal), or Project, Plan, Orchestrator, Beliefs and Users
(group), are tabs inside that one panel, not separate panels of their own.

## 6. The rooms

Home (`#view-home`). The landing page, header nav only. Two horizontal rails
built by `redesign.js::renderHome()`: a card per room linking to the other
five destinations, and a five-step explainer of one turn (screen the message,
run the code, check who is eligible, collect the bids, one voice or none),
plus a small stats strip (turns this session, hint-ladder position, current
engine).

Personal chat (`#view-studio`). One learner, one live session. The composer
sends a message, or one of three quick actions (Run my code, Ask for a hint,
What should I do next). Six colour-coded "listening" chips (Facilitator,
Critic, Planner, Motivation, Debugger, Solver) pulse while the studio is
bidding and light up on the winner; clicking any chip but the Facilitator's
opens a menu to summon that agent now or mute it for a while, the Phase 6
opt-in and opt-out mechanism (`POST /api/session/{sid}/summon` and
`/dismiss_agent`). The `orchestrator on/off` toggle in the header switches
Condition B (studio) and Condition A (baseline), starting a fresh session
either way. The drawer holds Orchestrator (section 7), Code & Run (an editor
with a Python-only syntax highlighter, a line gutter and tab-to-indent, the
sandbox console, and the hint ladder), and Beliefs (this session's live
mutual-model view).

Group chat (`#view-group`). The collaborative mode; see `groupchat.md` for
the full feature guide and test cases. In outline: a setup screen to create a
project (title, details, language, deadline, sub-goals, expected headcount and
a per-person focus, which also emails invitations to anyone with an address
given) or join one by a six-character code, then a stage with a shared
transcript, one shared code editor and console, and the Workspace drawer's
five tabs. The Planner's approval-gate card that can appear in personal chat
never appears in a group: inviting the studio into a group message is already
the consent a gate would otherwise ask for, so `planner_approval_gate` is
forced off for every group session at creation.

Profile (`#view-profile`). Two columns. Left: the profile picture and its
animal picker, the studio's narrative about the learner (editable, a
negotiable open learner model, `PUT /api/beliefs/narrative`), session memory
(one line per past session, no model call, `GET /api/memory`), and an "about
you" form (name, experience, languages, goals, interests) that mirrors the
onboarding questionnaire and can reopen it. Right: the studio's self-model
(one trust number per agent, starting at 0.70, dropping 0.10 on each
correction of that agent) and the trust-and-corrections pair (perceived
reliability starts at 0.70 and falls 0.05 per correction; engagement signal
starts at 0.60 and rises 0.02 per correction or self-edit).

Career guidance (`#view-career`). One button (`POST /api/career`) that reads
the learner's group chat history, or personal chat history if they have not
joined a group, together with their profile and open learner model, and
returns two or three markdown directions from `careers.py`. Beside it, a
deterministic career-fit chart (`careers.fit_scores`, no model call,
recomputable by hand from the stored skill levels) and a list of past
analyses, each kept together with the evidence it was based on
(`data/careers/`).

History (`#view-history`). Two columns, group sessions and personal sessions,
both from `GET /api/history`: every session the learner actually took part in
and did something real in, newest first, titled by a small model and cached
(`titles.py`). Opening a personal session resumes it live: the server
rebuilds the engine from its trace (`rehydrate.session_from_trace`) and the
conversation carries on from where it left off. Opening a group reopens the
live room the same way. A baseline (Condition A) session cannot be resumed,
by design, since it carries no state beyond its transcript, and falls back to
a read-only replay instead. Another learner's session is neither listed nor
reachable by id: participation gates `/api/history` and `/api/history/{sid}`,
and group membership gates the group's own routes, a 403 either way.

Settings (`#view-settings`). The current session id and spend, and a "View
raw trace" button that reads the current personal session's full trace
(`GET /api/session/{sid}/trace`); a group's log is inspected turn by turn from
its own Orchestrator tab, or from the command line with `scripts/trace_view.py`
or `scripts/verify_one_speaker.py`. Personalization (default language,
difficulty, tone), feedback-mode toggles (hints, full explanations, Motivator,
Solver), studio toggles (show latency, show cost, the group's quiet-nudge
seconds, the session's LLM-call budget), and a link to view session memory.
Every field saves automatically on change; engine-affecting fields are read
once at the next `POST /api/session` and written both into that session's
`session_started` event and into an explicit `[LEARNER PREFERENCES]` context
block, never applied invisibly.

## 7. The bid and arbitration inspector

This is the dissertation's auditability claim made visual: every turn's
decision is reconstructed from the trace events the route returned, with no
extra state, so it is exactly as replayable as the zero-model-call trace
replay the rest of the project relies on.

For each turn, the inspector shows the eligible agents and their tags (`hard`,
`turn0`, and so on), then one bid card per candidate, sorted by score. Each
card shows whether that agent wanted to speak or passed, whether it is
grounded, its risk level, a score bar with the 0.45 speak-floor marked on it,
the priority times 0.5, salience times 0.3 and confidence times 0.2
breakdown, the drop reason (`scored`, `ungrounded_demoted`,
`content_over_morale`, `abstained`, `error_bid`, read directly off the
candidate), and, collapsed by default, "what it would have said": the
agent's draft even when it did not win.

A decision banner states the outcome in one line: the winner and why (the
highest score above the floor, a score that was halved for missing fresh run
evidence but still won, or a sole hard-triggered candidate that spoke despite
being under the floor), or "no agent cleared the floor" with the specific
reason (below the speak floor, no live candidates, no eligible agents, the
session's LLM-call budget fired, an isolated bidder fault, or an input rail
blocked the message before any agent saw it). A silent turn is not hidden as
though nothing happened: the chat itself now carries a short Coordinator line
instead (section 9), but the inspector still marks the turn silent and states
why, because that fact belongs with the arbitration, not disguised as an
answer.

Below the bids: a latency line (turn total, model time, orchestration
overhead, hidden if Settings turns off "show latency") and a cost line (this
turn's cost, the running session total, one row per LLM call with its
purpose, agents and token counts, priced from real usage, hidden if "show
cost" is off), and a footer stating the fixed weights, the speak floor and
the LLM-call count for that turn.

Condition A has none of this. The drawer shows a fixed note explaining that
there is nothing to inspect, no bidding and no arbitration, which is the
point of the control condition.

## 8. Avatars

`avatars.js` draws twelve creatures (cat, dog, fox, panda, bear, bunny, koala,
frog, penguin, owl, pig, tiger) as inline SVG, deterministically chosen by
hashing the learner's name unless a specific one was picked. Drawing them
client-side rather than fetching from an avatar service means a face never
breaks when the sandbox host has no outbound network, and a learner who never
opens the picker still looks the same to everyone in every group they join.

What a learner chooses is server-side: `PUT /api/profile/avatar` with either
`{kind: "animal", style: N}` or `{kind: "photo", data: <data URL>}`. A photo
is downscaled to 256px in the browser before upload, then validated
server-side by its magic number regardless of the declared MIME type
(PNG, JPEG, GIF or WebP, capped at 400KB) and stored under `data/avatars/`,
with only a small descriptor in the database and in every group snapshot, so
a photo never has to travel as base64 on the group's poll.

`avatarFor(person, size)` is the one renderer every surface calls: the
header, the account menu, the profile page, the personal-chat sidebar card,
and, in a group, both the message list and the Users tab roster. A photo is
layered over the drawn creature rather than replacing it, so a 404 or a
still-loading image reveals the creature underneath instead of a broken-image
icon.

## 9. The Coordinator's facilitation line, and the challenge affordance

When a turn ends in silence, the chat now shows a short, fixed line from the
Coordinator (actor `coordinator`, displayed as "Facilitator") rather than
nothing. It is logged as an ordinary `tutor_message` carrying
`payload.facilitation == "silence_standin"`, so analysis can exclude it from
claim counts, and the measurement itself is unchanged: the
`arbitration_decision`'s winner is still null and every bid and score is
still logged. The front end renders this exactly like any other agent
message, with no special case beyond excluding the Facilitator from the
challenge affordance below it.

Every agent message except the Facilitator's carries a "challenge this"
button. Clicking it opens a correction banner in the composer; the learner's
next message is then logged as a correction against that agent rather than an
ordinary message, and the studio's stated trust in that agent's own judgement
drops (Profile, section 6). This exists identically in personal chat and
group chat. The studio can also, occasionally and on its own, invite a
challenge when an agent's claim was ungrounded, capped at a small number per
session and spaced a minimum number of turns apart; every one of those nudges
is its own trace event and renders as a quiet aside rather than a chat
bubble, so a prompted correction and a spontaneous one stay distinguishable
in the data.

## 10. Theme, accessibility and responsive behaviour

One colour palette, light and dark, replaces an earlier six-theme switcher.
The reasoning, taken from the stylesheet itself: which agent spoke is real
information carried by colour, and a per-theme accent would fight the one
thing the palette has to encode reliably.

The choice is resolved before the first paint by an inline script in the
document head (a script loaded normally would flash white on every load for
a learner on the dark theme), reading `localStorage["ll_theme"]` and falling
back to the operating system's own light/dark preference when nothing has
been chosen yet. The header button only ever writes an explicit choice; the
OS preference keeps being followed until the learner presses it once.

Both themes were checked against WCAG AA (4.5 to 1 for body text); `app.css`
documents the original and the corrected contrast ratio for every colour that
initially failed, including the status and agent colours, which are mixed
with the theme's own ink colour so the agent's hue survives rather than being
replaced by a second, separately chosen palette.

The responsive rules are tuned around real window shapes a laptop actually
produces, not only phone widths. A window snapped to half a screen (roughly
560 to 1000px) forces the sidebar to its icon rail rather than hiding it, and
the header nav never hides at any width, both fixes for a state that used to
leave no visible navigation on screen at all. Below 1000px the chat and the
Workspace drawer stack instead of sitting side by side. Below 560px the
sidebar becomes an off-canvas drawer behind a hamburger button.

## 11. First-run onboarding questionnaire

A new account lands on `#onb-screen` instead of the studio; an account that
never finished it is offered the same flow again at sign-in, and can reach it
from a banner on the Profile page. One question per screen (name, experience
level, languages written in, which of seven topics feel hardest, a confidence
slider per topic picked, tone, how far the hint ladder should go before the
answer, goals and interests), each saved as it is answered, so closing the
tab partway through keeps whatever was already given. The seven topics are
the engine's own skill areas, so an answer maps onto a belief with no
translation step in between, and only the four languages the sandbox can
actually run are offered.

Only the last step sends `completed: true`, which is what triggers belief
seeding: the server writes one `self_report` trace event and one
`belief_update` per changed value, each tagged `source: "self_report"`, so a
self-reported belief always stays distinguishable in the log from one derived
from executed code. "Finish this later" is a real exit, not a dark pattern; a
half-finished run seeds nothing.

## 12. How to run and verify

```powershell
conda activate learnloop
pip install -e ".[web]"          # one-time: FastAPI, uvicorn, SQLAlchemy, psycopg
python scripts/web.py            # opens http://127.0.0.1:8000
```

A database is required: PostgreSQL if `LEARNLOOP_DATABASE_URL` resolves,
otherwise SQLite at `data/learnloop.db`, handled automatically. A turn needs
AWS credentials resolvable from `.env`; running code needs Docker Desktop
running (or `LEARNLOOP_SANDBOX=subprocess` for the unsafe host runner).
Email is optional: without `LEARNLOOP_RESEND_API_KEY`, invitations and reset
links print to the server console instead of sending.

Walk-through:

```
1. Register an account, work through (or skip) the questionnaire.
2. Home, then Group chat: create a project, add a teammate by name and
   email (or leave it at just yourself), Create.
3. Paste some Python into the shared editor and Run. A failing run should
   surface the "Can I speak?" bubble; accepting it spends the turn.
4. Switch to Personal chat, flip orchestrator off and back on, and confirm
   the baseline note replaces the inspector while it is off.
5. Open Settings, change tone or difficulty, start a new session, and
   confirm both the reply style and session_started.prefs in the raw trace
   changed.
```

To verify without a browser:

```powershell
pytest tests/test_group.py tests/test_rehydrate.py tests/test_subgoals.py tests/test_project.py tests/test_onboarding.py tests/test_prefs.py tests/test_avatar.py tests/test_titles.py tests/test_user_lookup.py
python scripts/verify_one_speaker.py <session or group id>
```

## 13. Known limitations

A session or a group is only held in memory while its own process is
actively using it; the durable copy is always the trace under
`data/traces/`. A restart no longer strands anything: both personal sessions
and groups, including a group's join code, rebuild themselves from the trace
the first time they are needed (`web/rehydrate.py`). The one exception is a
baseline (Condition A) session, which is never resumed live by design and
always replays read-only from History.

For code that reads `input()`, the chat transcript's run notification (the
personal run card, the group's pass/fail divider) is built directly from the
raw `tool_result` payload, which for these runs is the agentic harness's
per-case report (`tool`, `passed`, `failed`, `cases`) rather than a single
stdout, stderr and exit code. The front end reads `p.returncode` and
`p.timed_out`, neither of which exists at the top level of that payload, so
the group divider evaluates `undefined === 0` and reports every interactive
run as failed, including one where all four generated cases passed. This is a
display bug in `web/static/app.js` and nothing else: the engine's own view of
the run is correct, and the Code & Run console (personal) and the project
console (group) show the right representative case, the first failure or else
the last pass, once the state snapshot refreshes.

The account type-ahead (`GET /api/users/lookup`) is a directory lookup
reachable by any signed-in learner, narrowed to a two-character minimum, a
name or email prefix match and a result cap. That is a reasonable trade for a
closed study cohort inviting each other into projects; the code that
implements it says explicitly that it would need restricting further before
any public deployment.

A group is one shared code editor and one shared console; the sub-goal board
(`groupchat.md`) organises who owns which piece of the discussion, not
separate files or branches per member.

Polling (a live group, the notification bell) is client-driven at fixed
intervals, so two people acting inside the same interval can see updates
arrive slightly out of order on their two screens; the trace order is
authoritative regardless of what either browser painted first.
