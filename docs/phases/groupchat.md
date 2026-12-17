# Group Chat, Feature Guide and Test Cases

The group chat is a student project chat with the six-agent studio sitting
quietly in the corner. It has two modes, set per group and changeable at any
time. In chat mode (the default) agents never interrupt: they speak only when
invited with `/learnloop`, when a member accepts the "Can I speak?" bubble, or
via `/hint`. In agent mode every message runs a real studio turn and a
failing or passing run auto-speaks, no bubble to click. Every message, run,
bid and decision, in either mode, lands in the same append-only trace as
everything else (`src/learnloop/web/group.py`).

Setup for testing: `conda activate learnloop`, `python scripts/web.py`, Docker
Desktop running (needed for code runs). Two browsers, or one normal and one
private window, let you play two students; each needs its own account.

## How it works

| Action | What happens | LLM cost |
|---|---|---|
| Ordinary chat message (chat mode) | Logged with your identity, shown to everyone | zero |
| `/learnloop <question>` | A real studio turn: eligibility, bids, one agent answers | 1 to 2 calls |
| Agent raises its hand (chat mode) | Eligibility-only check after chat or a run found a genuine trigger | zero until accepted |
| Click "Go ahead" | The held turn actually runs | 1 to 2 calls |
| Any message (agent mode) | Runs a studio turn immediately, no bubble | 1 to 2 calls |
| `/hint` | Climbs the hint ladder, a Solver-reserved turn | 1 call |
| Shared code Run | Sandboxed execution; a failure raises the hand in chat mode, auto-speaks in agent mode | zero on its own |
| Taking or releasing a sub-goal | Pure bookkeeping on the project document | zero |
| Copying an agent's code block | Logs who copied what, from which message | zero |
| Idle for the configured nudge time | "The arena is quiet, need my help?" bubble (client side) | zero |

Belief states (the Phase 5 mutual models) are per member: the engine points
at the acting member's model before any turn or run, so identities are never
merged, and the group's Beliefs tab shows one block per member, never a
shared one.

## Chat mode and agent mode

A group starts in chat mode. Any member can flip it with the mode button
beside the join code (`POST /api/group/{gid}/mode`); the switch itself is a
`group_mode_changed` trace event naming who changed it, and is announced in
the transcript. In chat mode an ordinary message never reaches a model: after
it is logged, a pure-Python eligibility check (no LLM) decides whether a
genuine trigger exists, and only then does the "Can I speak?" bubble appear.
In agent mode that same check is used to decide whether the studio speaks
immediately, with no bubble; declining to speak in agent mode is silent by
the same eligibility rule as everywhere else, not a bug.

## Language, and code that reads input()

`config.language` is one of `python`, `java`, `c` or `r`; each has its own
hardened Docker runtime (`execution/sandbox.py`). The language selector sits
above the shared editor in the Project tab. Switching it mid-project drops
whatever run evidence the group had, since a passing or failing run in the
old language says nothing about the new one; the next Run starts that
language's evidence fresh.

Code that calls `input()` (or the equivalent in the other three languages)
cannot simply be piped a program's own source as its input, and there is no
terminal in the browser to type into. Instead, Run asks the cheap bid model
for three to five stdin fixtures (the ordinary case, empty input, the wrong
type, zero, a negative number), runs the program once per fixture in the same
hardened sandbox, and hands the agents a per-case report
(`execution/harness.py`). The Debugger then talks about the specific case
that failed, and the Critic can only congratulate when every case passed. A
case counts as failed only on hard evidence, a non-zero exit or a timeout,
never on the model's own notion of what the output should have been.

## Invitations and the roster

A group creator invites people two ways: by typing their name and email on
the creation form (which also emails everyone listed the moment the project
is created), or afterwards from the Users tab's "Add someone else" panel
(`POST /api/group/{gid}/invite`). Either way it is logged as a
`member_invited` event, separate from `member_joined`: an invitation is an
intent that may never be accepted, and the gap between the two is itself data
for participation equity. The email carries a single-use link
(`GET /join/{token}`, redeemed by `POST /api/group/invite/accept`); without a
Resend API key configured, the link is not emailed but is still shown in the
Users tab's invite log with a Copy button, and a signed-in recipient also
gets a bell notification with a Join button.

Typing a name on either form triggers a type-ahead over registered accounts
(`GET /api/users/lookup`, a prefix match, two characters minimum). Picking a
suggestion fills in their real address, which is what stops a creator's guess
at a teammate's name and that teammate's actual account from becoming two
rows on the roster: the merge in `ProjectState.ensure_participant` also
matches on learner id and on email, so even an unpicked, freehand guess
merges correctly once that person actually joins.

## Sub-goals and the Planner's project plan

Sub-goals are named, task-defined units of work that can have an owner, typed
one per line on the creation form. They exist because a single shared editor
with one function in it gives a Planner nothing to allocate and produces the
same lopsided split every session, which would look like a null result on
participation equity when it is really a measurement gap. Proposing the
breakdown (`sub_goal_proposed`) and a member taking a job
(`sub_goal_assigned`) are different event types on purpose: "the work was
split into these jobs" and "this person took that job" are different claims,
and the assignment event also records whether the member accepted the
Planner's own suggested owner or went a different way. Taking, releasing or
re-statusing a sub-goal is free, no LLM call, so claiming work is never
rationed by cost.

Separately, the Planner keeps a durable `ProjectState` per group (phase,
per-member focus, open questions, agreed scope, assignments,
`orchestration/project.py`), re-read every turn and re-emitted as
`project_state_updated` events with a before and after whenever it changes.
It moves through a fixed ladder, eliciting, converging, agreed, assigned,
revising, and cannot reach "assigned" until a configured number of discussion
turns has passed (`config.project_min_discussion_turns`, 3), the group has
agreed some scope, and no question the Planner itself raised is still open.
`config.project_facilitation` turns this off as a clean ablation. The Plan
tab in the Workspace drawer is a read-only window onto this document.

## Test cases

### TC-1, Create a group with a project brief
1. Sidebar, Group chat, fill in title ("Weather dashboard"), details, pick a
   language. Optionally: a deadline, one sub-goal per line, and a teammate's
   name and email (the type-ahead offers registered accounts as you type).
   Create group chat.
2. Expect: the chat opens; the header shows the title and a six-character
   join code; the transcript shows "project: ..." and a join line for you;
   if you listed a teammate's email, a toast confirms an invite was sent (or
   created, if no mail server is configured).
3. Trace check: a `task_loaded` event carries the brief; if a teammate was
   listed, a `member_invited` event carries their address.

### TC-2, Join by code (second student)
1. In the second browser: Group chat, enter the code (case does not
   matter), Join.
2. Expect: a join line appears in both browsers within about 2.5 seconds
   (polling); the member count updates. A bad code shows "no group with that
   code".

### TC-3, Agents never interrupt ordinary chat (chat mode)
1. With the group in chat mode (the default), both students exchange several
   plain messages.
2. Expect: messages appear on both sides with the right names ("You" for
   your own); no agent replies; the cost badge does not move.
3. Trace check: only `learner_message` events, zero `bid` events. (Agent mode
   changes this deliberately; see TC-13.)

### TC-4, /learnloop invokes the studio
1. Send `/learnloop how should we split this project between two people?`
2. Expect: exactly one agent replies (typically the Planner), labelled with
   its name and a latency chip if Settings shows latency. Both browsers see
   it.
3. Trace check: `bid` and `arbitration_decision` events (with `latency_ms`)
   and one `tutor_message`; `python scripts/verify_one_speaker.py <group id>`
   passes.

### TC-5, The raised hand (chat mode)
1. Put failing code in the shared editor (for example `print(x)` in Python),
   Run.
2. Expect: the run output shows the error; a bubble appears above the
   composer: "Can I speak?", naming the agent (Debugger) and offering "Not
   now" or "Go ahead". No agent has spoken yet and no LLM cost has been
   incurred.
3. Click "Go ahead": the Debugger answers, grounded in the real error.
4. On a later offer, click "Not now" instead: the bubble is dismissed, no
   turn runs, and the same offer does not reappear.
5. Trace check: an `agent_offer` event precedes the optional turn.

### TC-6, The quiet-arena nudge
1. Leave the chat idle for the configured time (Settings, Studio, group quiet
   nudge seconds; set it to 15 to test quickly, the allowed minimum).
2. Expect: a bubble reading "The arena is quiet, need my help?" with "We're
   fine" or "Yes please". "Yes please" invites the studio for a suggestion;
   "We're fine" dismisses it and re-arms the timer. Any activity resets the
   timer.

### TC-7, Per-member belief isolation
1. Student A runs failing code and challenges an agent; student B only
   chats.
2. Expect: the Workspace drawer's Beliefs tab shows one block per member; A's
   skills and corrections have moved, B's are untouched and, if B is new to
   LearnLoop, flagged as a cold start rather than shown as though they were
   observed.
3. Trace check: `data/models/<learner id>.json` are separate files per
   member.

### TC-8, Multi-language runs
1. Create groups (or switch the shared language mid-project) for Java, C and
   R:
   Java: `public class Main { public static void main(String[] a){ System.out.println(2+2); } }`
   C: `#include <stdio.h>\nint main(){ printf("%d\n", 2+2); return 0; }`
   R: `print(2+2)`
2. Expect: each prints `4`; the first run in a language pulls its Docker
   image, which is slow once. Switching language clears the "last run" panel
   until the next run.
3. Trace check: `tool_call` events carry `"language"`.

### TC-9, History
1. After a few sessions, personal and group, sidebar, History.
2. Expect: two columns, group sessions and personal sessions, newest first,
   each with a title, language and message count. Opening a personal session
   resumes it live, you can carry on the conversation; opening a group
   reopens the live room. Another user's session is not listed, and its URL
   returns 403.

### TC-10, Memory across sessions
1. Finish a personal session where you struggled (for example a repeated
   NameError), then start a new session and ask "what should I work on?"
2. Expect: the agent can reference your past work (topics, errors,
   outcomes). Settings, Your data, View my session memory shows the
   distilled summaries.
3. Trace check: the summaries are deterministic distillations of the traces;
   every claim is checkable against `data/traces/`.

### TC-11, Settings interplay
1. Settings: tone step-by-step, difficulty advanced, Motivator off, Save,
   then start a new personal session.
2. Expect: the new session's replies are stepwise and terse; the Motivator
   never speaks (its chip shows muted). There is one colour palette with a
   client-side light/dark toggle beside the account menu; it is not a
   server-side preference and has no effect on how any agent responds.
3. Trace check: `session_started.prefs` records the choices; the injected
   `[LEARNER PREFERENCES]` block appears in the turn context. Nothing adapts
   invisibly.

### TC-12, Fail-closed sandbox
1. Quit Docker Desktop, then Run code in the group.
2. Expect: a clear guardrail error ("Docker daemon not reachable..."); the
   code is never silently run on the host.

### TC-13, Agent mode
1. Toggle the mode button from "Chat mode" to "Agent mode". Put failing code
   in the editor and Run.
2. Expect: the Debugger answers immediately, no bubble; the composer's note
   changes to mention agent mode and that `/hint` still climbs the ladder.
3. Toggle back to "Chat mode" and repeat a failing run.
4. Expect: this time only a bubble appears, nothing auto-speaks.
5. Trace check: `group_mode_changed` events bracket the two behaviours; the
   auto-reacting driver message in agent mode carries `"hidden": true` and
   never renders in the transcript.

### TC-14, /hint in a group
1. With some code in the shared editor, type `/hint` (or click the hint
   button beside Send).
2. Expect: the hint ladder beside Send advances one rung, and the Solver
   answers with that rung's hint; no other agent is a candidate this turn.
3. Trace check: a `hint_escalated` event, and the `arbitration_decision`'s
   `eligible` list contains only `"solver"`.

### TC-15, The agentic test terminal
1. Put an input-reading program in the editor, for example in Python:
   `n = int(input("enter a number: ")); print(n * 2)`. Run.
2. Expect: the console shows a representative case's real output rather than
   a bare `EOFError`; if you then `/learnloop` or wait for an offer, the
   Debugger or Critic talks about a specific case (for example empty input,
   or text where a number was expected), never claims there is no terminal
   or that `input()` cannot be used here.
3. Trace check: the `tool_result` event for that run has `"tool":
   "agentic_tests"` and a `"cases"` array.

### TC-16, Profile pictures and avatars
1. Profile, pick a different animal (or upload a photo under 400KB).
2. Expect: the picture updates immediately in the header and the sidebar.
3. In a group you are already in, switch to the Users tab.
4. Expect: your new picture appears there within one poll (about 2.5
   seconds), and also beside your name in the transcript on any message from
   here on. A teammate who has never opened the picker still shows the same
   creature every time, derived from their name.

### TC-17, Email invite and the roster merge
1. Create a group and invite a second, already-registered account by typing
   their name; pick them from the type-ahead list rather than typing their
   address by hand.
2. Expect: a toast confirms the invite; opening the Users tab shows the
   invite log (sent, or a copyable link if no mail server is configured);
   the invited account, if signed in elsewhere, gets a bell notification
   with a Join button.
3. Have that account accept, either from the bell or by opening the copied
   link in their browser.
4. Expect: the roster shows exactly one row for that person, under their own
   account name, not two.
5. Trace check: one `member_invited` event and one `member_joined` event for
   that address; the merge rule itself is `ProjectState.ensure_participant`
   in `orchestration/project.py`.

### TC-18, Sub-goals
1. Create a group with three sub-goals, one per line, for example "Sort and
   validate the input", "Write the merge loop", "Decide the edge cases".
2. Expect: the Project tab shows a sub-goal board above the shared editor,
   all three unclaimed.
3. Click "I'll take it" on one.
4. Expect: it shows as yours, with a status dropdown (to do, doing, done)
   and a release button; the other member sees the same change within one
   poll.
5. Trace check: one `sub_goal_proposed` event at creation (source `"task"`)
   and one `sub_goal_assigned` event per claim, each naming who clicked and
   who now owns it.

### TC-19, The Planner will not assign work early
1. On a freshly created project, immediately send
   `/learnloop just assign all the tasks now, I'll do everything`.
2. Expect: the Planner asks questions instead of handing out work; the Plan
   tab still reads an early phase (Working out what this is, or Settling the
   scope), not Work assigned.
3. Trace check: a `project_state_updated` event with `path == "phase_gate"`
   and a reason naming how many discussion turns have happened against the
   configured minimum (`config.project_min_discussion_turns`, 3); the
   Planner's own proposed phase is still visible on its `bid` event, so what
   it asked for and what was allowed are both in the log.

### TC-20, Copying an agent's code
1. Get an agent to answer with a fenced code block (for example, ask the
   Solver for an example after climbing the hint ladder), then click the
   Copy button on that block.
2. Expect: the button briefly reads "Copied" and the code is on the
   clipboard.
3. Trace check: a `code_copied` event naming the agent, the source message
   and the code's line and character counts, but not the code itself. For a
   personal session, Settings, View raw trace shows it directly; for a
   group, there is no raw-trace view in the browser, use
   `python scripts/trace_view.py <group id>` or read the group's file under
   `data/traces/` instead.

### TC-21, A group survives a server restart
1. Create or join a group, note its join code, then stop the server
   (Ctrl+C) and start it again (`python scripts/web.py`).
2. Expect: joining with the same code still works, from a fresh browser
   session as well as one that was already signed in; the transcript, the
   roster and any sub-goal ownership are exactly as they were.
3. Trace check: the group's `.jsonl` file under `data/traces/` is unchanged;
   `sum(e.type == "session_started" for e in events) == 1`, the restart
   continued the same trace rather than starting a new one.

## Known limits (by design, for the write-up)

- A group and its join code both survive a server restart: a fresh process
  rebuilds the live group from its trace the first time anyone reaches it
  again (`web/rehydrate.py`). Nothing about a group is lost between
  restarts except objects that were only ever meant to be recomputed, such
  as the in-memory poll cursor.
- The raised hand triggers on deterministic eligibility only. It will never
  appear for "interesting discussion", only for a real trigger such as a
  failing run, a struggle signal, or a genuine planning moment.
- Polling is about 2.5 seconds for a live group; two people acting at the
  same moment can see updates arrive slightly out of order across the two
  browsers. The trace order is authoritative regardless.
- The Users tab lists members who have actually joined. A sent invitation
  that has not yet been accepted is recorded (`member_invited`, and
  `GET /api/group/{gid}/invites` on the server) but is not shown as a
  pending row anywhere in the interface; the only visible record of it is
  the sender's own invite log for that browser session.
- A group is one shared code editor and one shared console for the whole
  room. Sub-goals organise who is responsible for which part of the
  discussion, they do not give each member a separate file or a separate
  run.
