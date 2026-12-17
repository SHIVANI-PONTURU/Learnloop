# Meeting Notes: LearnLoop

Date: 2026-07-13
Prepared for: supervisor meeting, University of Exeter MSc dissertation

## 1. Project status

LearnLoop is a six-agent Socratic coding studio, the dissertation artefact. Phases 0 to 6 are complete:

- Phase 1: single Socratic tutor baseline (Condition A for the study)
- Phase 2: append-only trace and observability
- Phase 3: Docker sandbox for code execution
- Phase 4: bid-and-arbitrate six-agent studio (Condition B)
- Phase 5: co-evolutionary mutual modelling (learner model, self-model, belief updates)
- Phase 6: LangGraph port with guardrails and a human-in-the-loop (HITL) approval gate

On top of the phases, a feature wave has been added: group chat, career guidance, multi-language sandboxes (Python, Java, C, R), cross-session memory, history, and settings.

The full offline test suite passes: 157 tests, all green (was 147, updated after the group chat fixes below). Verified today after a fresh install of the environment on this machine.

## 2. Main focus: group chat sessions

This is the primary feature for the dissertation's group condition.

### What it is

A group chat is a student project chat where the six-agent studio sits on standby. Agents never interrupt ordinary human-to-human chat, so a normal message between students costs zero LLM calls and zero money. Agents speak only in two cases:

- a member explicitly invites them with `/learnloop`
- the system detects a real trigger (for example a failing code run) and shows an "an agent wants to contribute" bubble, which a member has to accept before the agent speaks

### Why it is designed this way

- Cost control: ordinary chat stays free because agent eligibility is checked in pure Python, before any LLM call is made.
- Pedagogy: agents should not dominate a student discussion. Students stay in control of when the studio contributes (learner agency).
- Auditability: every message, bid, and decision is written to the same append-only trace, so the one-speaker-per-turn rule can be proven from the log, not just assumed.
- Belief isolation: the engine swaps to the acting member's own mutual model before every turn. Two students in the same group never share or merge learner models.
- The Planner approval gate is switched off in group mode, because inviting the agent with `/learnloop` already counts as consent.

### Live test performed today (2026-07-13)

Ran with two fresh accounts, Alice and Bob, on one server.

- Alice created a group called "Weather dashboard" with a project brief. The brief was loaded as the studio Task (a `task_loaded` trace event), so the agents have project context from the start.
- A 6-character, case-insensitive join code was generated. Bob joined using the code, and both members are tracked with identity on every trace event.
- Alice and Bob exchanged plain chat messages: zero bids, zero LLM calls, cost stayed at $0. Confirms agents never interrupt ordinary chat.
- Bob sent `/learnloop how should we split this weather dashboard project...`. Exactly one agent (the Planner) answered, with a concrete work split and an ordered plan. This used one batched Sonnet bid call, 865 input tokens, 811 output tokens, cost $0.0148, arbitration score 0.625. Latency was logged in the trace.
- Alice ran failing shared code (a NameError) in the Docker sandbox. The Debugger "raised its hand" (an `agent_offer` event) at zero LLM cost. Bob clicked accept, and the Debugger answered Socratically: an analogy plus a question, no fix given, grounded in the real error output (`grounded=True`, score 0.885). One call, cost $0.0076.
- The one-speaker invariant was verified from the trace using `scripts/verify_one_speaker.py`. It holds for both the group session and personal sessions.

## 3. How a turn works (technical summary)

1. Learner sends a message.
2. Deterministic guardrails run first, before any LLM call.
3. If code changed, it runs in the sandbox.
4. Behavioural signals are derived from the trace, no NLP involved.
5. Eligibility is computed in pure Python. An ineligible agent costs nothing, because it never reaches a model.
6. Eligible agents get one batched Sonnet bid call. The Motivator always gets its own isolated call, because it is content-blind by construction (it only sees numeric behavioural signals, never code or chat text).
7. Arbitration is deterministic: `score = 0.5 x (priority/100) + 0.3 x salience + 0.2 x confidence`, with a 0.45 speak floor, and content always beats morale (the Motivator is dropped whenever a content agent is live).
8. At most one agent speaks, or the turn is logged as a silence.

Priorities are fixed in code and never model-controlled: Debugger 90, Solver 80, Critic 60, Planner 40, Motivator 20.

## 4. Calls and cost per agent (from today's live run)

- Each studio turn costs one batched bid call on Sonnet 4.6, roughly $0.008 to $0.016 per turn observed today.
- The Motivator adds one isolated call only when it is eligible.
- Ordinary group chat and declined agent offers cost zero.
- Total spend for the whole live test session today: about $0.10.
- Main answer model is Opus on Bedrock, with automatic fallback to Sonnet on any API error.

## 5. Personal (single) chat, also verified today

- A concept question ("explain what a python function is") got an in-depth Planner explanation with code snippets, and it landed directly. Concept answers skip the approval gate by design.
- A pure planning ask paused at the human-in-the-loop approval gate (`hitl_pause` event), and landed only after accepting (`hitl_resume`).
- A hint request reserved the turn for the Solver, which gave a graduated hint, a clue rather than the fix.
- A failing run woke the Debugger. The corrected, passing run then woke the Critic, which confirmed success by citing the actual run output.
- A prompt-injection message was blocked by the input rail, zero LLM calls, and a canned Facilitator reply was returned.
- History (with an AI-generated session title), cross-session memory distillation, settings, and the career-guidance mentor all worked. The mentor was evidence-honest: it said the skill evidence was thin and reasoned from observed behaviour rather than inventing a stronger claim.

## 6. Co-evolution modelling (mutual models)

This is the central research contribution (RQ2). The system keeps three mutual models per learner, stored as one JSON file in `data/models/<learner>.json`:

- the AI's model of the learner: 7 skill areas (loops, conditionals, functions, data structures, strings, io, debugging), each as a level plus a confidence value, plus misconceptions, preferred scaffolding, and engagement
- the learner's model of the AI: perceived reliability, a count of corrections, and blind spots
- the AI's self-model: per-agent confidence and blind spots

There is also a single trust score.

The loop: when the learner corrects the system (either correction phrases in a message or the "challenge this" button in the UI), a first-class correction event is logged, and transparent heuristic updates fire. These are small fixed adjustments, for example skill level +0.08, the corrected agent's self-confidence -0.10, perceived reliability -0.05, trust +0.02. Every change is logged as a `belief_update` event with the value before and after, causally linked to the correction. Nothing updates invisibly.

Passive evidence also updates beliefs. A passing run nudges the relevant skills up. Three or more runs with the same error nudge the debugging skill down. Hint escalation records a scaffolding preference. Topic detection is transparent keyword rules over code and error output, no NLP and no extra LLM calls.

Beliefs change behaviour: content agents and the Planner receive a compact `[LEARNER MODEL]` block in their context. The Motivator never sees it, since it stays content-blind by construction, and a test asserts this. The career-guidance mentor also reads the open learner model.

The learner can push back: the profile page shows the open learner model with editable sliders. An edit is taken at face value, confidence resets to 0.4, and the edit is logged. This is the negotiable open learner model idea.

The whole loop is a clean ablation: `LEARNLOOP_MUTUAL_MODELLING=false` turns off all reads, writes, and context injection, which gives the on/off comparison for the study.

In group chat, belief states are strictly per member: the engine swaps to the acting member's model before any turn, so models never merge.

Evidence from today's live test: Alice's career guidance correctly read her open learner model (skills around 0.3 with low confidence around 0.2) and honestly said the evidence was thin. The memory endpoint showed corrections: 0 for the fresh account.

## 7. Issues found during today's testing

### Intermittent silent turn — FIXED today (2026-07-13)

On the very first message of a personal session, the Planner's bid came back empty (`wants_to_speak` false, empty draft), even though the model had generated 800 output tokens. The learner got silence in response to a direct question.

Suspected root cause: `_parse_json` in `src/learnloop/agents/bidder.py`. Any malformed bid JSON is silently coerced into an abstain for the whole batch, so a parsing hiccup looks the same as a genuine "no one wants to speak" result. A retry of the same kind of question worked fine.

Fix applied: `_parse_json` now tolerates raw newlines inside JSON strings (`strict=False`), and logs any parse failure instead of failing silently. The bid call now retries once when the model's output cannot be parsed, before falling back to abstain.

### Approval-gate keyword false positive — noted, not fixed

The message "ok i understand functions now, what should i work on next" matched the learning keyword "understand", so a planning proposal got tagged as a concept answer and skipped the approval gate.

This is minor, but it dilutes the approval-gate ablation condition for the study. Left as is for now, deliberately: the confusion-intent work in the group chat fixes below (the Planner taking over on "I don't get it" style messages) reduces its practical impact, so tightening the keyword rules is not urgent.

## 8. Group chat fixes from live testing (13 July)

After testing the group chat with a second user, the author requested seven fixes. All seven were implemented and verified live today. The offline test suite grew from 147 to 157 tests, all green.

1. Message box width. The group message box now stretches to the window width. It previously had no styling and rendered as a tiny box.

2. Attribution on code edits. Code edits in the group now show who made them, for example "Alice updated the shared code", instead of an anonymous divider.

3. Clean chat on accepted offers. Accepting an agent's offer no longer prints the internal driver text ("The group accepted an agent's offer to weigh in...") into the chat. That text still goes to the trace for auditability, but the chat itself shows only the agent's answer.

4. Silence rescue in groups. Previously a group turn could end with "the agents listened and chose silence" shown to the students. Now, if every agent declines to speak, the Motivator steps in once with a brief check-in instead of leaving a flat silence message. This is a config toggle: on for group sessions, off for personal sessions, where logged silence stays a first-class research outcome (it should not be papered over in the single-learner condition).

5. `/hint` in group composer. `/hint` now works in the group chat composer, exactly like the personal chat hint button. It climbs the hint ladder and reserves the turn for the Solver.

6. Agent mode toggle per group. A new per-group toggle switches between two modes:
   - Chat mode: the original invite-only behaviour, `/learnloop` prefix required, agents speak in bubbles.
   - Agent mode: every message goes straight to the studio, no prefix and no bubbles needed, and code runs get an immediate reaction (the Debugger speaks on a failing run, the Critic congratulates on a passing run).
   The switch between modes is logged as a trace event.

7. Three behaviour changes to reduce learner frustration:
   - Reply length caps were raised, from 80 to 160 words for prose replies and from 200 to 280 words for replies that include code, because Debugger explanations were being cut off mid-sentence.
   - When a learner says "I don't get it" or something similar, the Planner now takes over with a proper concept explanation, instead of the Solver asking yet another leading question.
   - When the hint ladder is exhausted (level 4) and the learner still asks, or the same error has survived five runs, the Solver now gives the direct answer with a line-by-line explanation, instead of refusing forever. This direct-answer unlock is a config toggle (`solver_direct_answer`), so the study can ablate it.

These changes are documented as deliberate softenings of the strict Socratic posture, to be reported as design decisions in the write-up (learner frustration is itself a threat to learning outcomes).

## 9. Plan for this week

### Multi-user testing

- Recruit a few classmates or friends, each creating their own account.
- Run real group sessions (2 to 3 members) plus personal sessions.
- Check per-member belief isolation on the profile page.
- Check the group join flow on different machines.
- Collect traces for early metric sanity checks.
- Restart the server between participants, since in-memory web sessions never expire by design.

### Open-source models

- Trial swapping the bid model, and possibly the main model, to open-source models via the Bedrock Mantle endpoint (for example Nemotron or Gemma class models), to cut cost per turn.
- The provider boundary (the `llm/LLMProvider` interface) means this is a config or provider change, not an architecture change.
- Compare answer quality and bid JSON reliability against Sonnet, since the bid stage depends on clean JSON output.

## Questions for the meeting

1. Is the group-chat interaction model (agents invite-only, silent by default) acceptable as the study's Condition B group variant?
2. Approval on spending for the multi-user pilot.
3. Whether open-source bid models are acceptable for the study itself, or only for development.
