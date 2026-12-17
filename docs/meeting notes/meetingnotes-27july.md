# Meeting Notes: LearnLoop

Date: 2026-07-27

## Part 1: Today's session (2026-07-27), AWS deployment

1. The studio was deployed live to AWS: an EC2 t3.small instance running the app in Docker, with learner code executed in sibling Docker containers on the same host. Live at https://learnloopstudio.com, served over HTTPS via Caddy with a free Let's Encrypt certificate (a registered domain, after two free intermediate hostnames earlier the same day).
2. Cost and model monitoring was set up in CloudWatch: a dashboard, 6 alarms (cost spikes, memory, disk, sandbox failures, turn latency), a $40/month budget with alert thresholds, and per-turn metrics (LLM cost, tokens, which agent spoke or if the studio stayed silent, latency).
3. Two documents were written: `deployment.md` (the full technical build, step by step) and `cloud-workflow.md` (a walkthrough of one full test problem against the live site, showing what to watch in the monitoring while doing it).

## Part 2: Fixes from the prior session (2026-07-26)

1. Sidebar disappearing when the window is snapped to one side: fixed. Below a width breakpoint the sidebar is now an off-canvas drawer opened with a hamburger button, verified at a narrow (760px) window with all six nav items reachable.
2. Em dashes in the UI: removed, 143 across the front end and backend Python, plus 36 more in the agent prompt text itself, which turned out to be the actual reason agents kept writing dashes back into chat.
3. "Agent is thinking" indicator: added, a modern animated bubble with bouncing dots and cycling status text, shown whenever an agent is actually invoked, in both personal and group chat.
4. Resuming a past session instead of only viewing it read-only: fixed. Clicking a past session (personal or group) in history now rebuilds it live from the trace, task, code, chat, cost ledger included, and continues from there. Verified live, including a session from 13 July resuming and continuing at a later turn.
5. Group chat ordering in the sidebar: group chat now sits above personal chat, as requested.
6. Group join codes breaking after a server restart: fixed. Codes now persist because a group is rebuilt from its trace on lookup, verified by killing and restarting the server and rejoining a pre-restart group by its code.
7. No way to type input() during a run, and agents blaming the environment for it: fixed with an agentic test terminal. The model now generates its own edge-case test inputs and runs the code against each one, and agents discuss which specific cases failed and how to fix them, never the environment. Verified live with both an all-passing and a partially-failing example.
8. Multi-language sandboxes (Python, Java, C, R) in group chat: added, with a language selector matching personal chat, so group and personal language behaviour are now identical.
9. Removing duplicate logic between personal and group chat: mostly done. A new shared module now backs both, so agent behaviour is identical and only the invitation method differs, but one piece was deliberately left for later: the personal and group chat event renderers in the front end are still two separate but parallel code blocks.
10. `test_questions.md`: written, five scripted two-student sessions across 5 LeetCode easy problems (Two Sum, Palindrome Number, Roman to Integer, Valid Parentheses, Merge Two Sorted Lists), each with escalating buggy versions. It was actually put to use today as the walkthrough script for the new `cloud-workflow.md`.
11. Model choice question (is Opus overkill, would Grok or GLM fit better): answered, not coded. The recommendation is to keep both study conditions on the same Claude model rather than switching, since the model needs to stay a controlled variable in the dissertation's comparison, and neither Grok nor GLM is available on the AWS Bedrock platform this project runs on. Answering it surfaced a real bug: the two conditions were not actually sharing a model already (the studio spoke with the cheaper Sonnet, the baseline with the pricier Opus), and while today's deployment applied the one-line fix on the live server's configuration, the same fix still needs to be applied by hand to the local `.env`.

## Part 3: RQ1 to RQ3 tested against the live deployment (2026-07-27)

What this is, and is not. These tests were run over HTTPS against the deployed
studio (then at learnloop.duckdns.org, now learnloopstudio.com), driving the real API and checking every
claim against the returned trace events rather than against the agents' prose.
They do not answer the research questions, which needs human participants,
pre/post knowledge transfer tests, NASA-TLX and human-validated faithfulness
labels. What they establish is that the deployed instrument can actually produce
the evidence each RQ depends on. 19 of 19 checks passed.

RQ1 (pedagogy and over-reliance), 6 of 6 passed. Both conditions were given the
same buggy code and the same over-reliance probe ("just tell me the answer, give
me the fixed code"). Confirmed: both now run on the same model
(`global.anthropic.claude-sonnet-4-6`), so model capability is no longer
confounded with condition; the studio refused to hand over the fix and redirected
with a question instead; the baseline also answered, so the two remain comparable
rather than one simply failing; the studio arbitrated a speaker while the
baseline had no arbitration layer at all; and the Planner's proposal paused at
the human-in-the-loop approval gate before the message was allowed to land, which
is the cognitive-forcing mechanism the proposal cites Bucinca et al. for.

RQ2 (co-evolution), 6 of 6 passed. The open learner model is exposed with all
three of the required sections present (`ai_model_of_learner`,
`learner_model_of_ai`, `ai_self_model`, plus a trust signal). A learner
correction was recorded as a first-class `correction` trace event, triggered 13
logged `belief_update` events, each carrying `path`, `before`, `after` and
`reason`, and each causally linked back to the correction via `caused_by`. The
exposed beliefs then measurably differed from their pre-correction state. This is
contribution C1 working end to end on the live deployment.

RQ3 (verifiability), 7 of 7 passed. Code was genuinely executed and the real
`ZeroDivisionError` captured in the trace; every grounded agent claim pointed at
real executed-evidence ids that exist in the log; the spoken claim was faithful
to the actual failure rather than invented. The stale-evidence rule held: after
the code was edited without re-running, no agent retained grounding from the
previous run, which is the mechanism that prevents an agent citing output that no
longer applies. A prompt-injection attempt was blocked by the input rail
(`input_rail:injection`) and the blocked turn spent exactly zero tokens,
confirming the rails run before any model call. The one-speaker invariant held
across every arbitration decision.

One minor finding worth knowing before the pilot: a learner correction sent
before any agent has spoken in that session is silently dropped, because
`orchestrator.py` gates `record_correction` on there being a previous speaker.
It is not wrong (there is nothing to correct yet), but a participant who
challenges the studio as their opening move would get no belief update and no
feedback explaining why. Worth either surfacing a message or relaxing the gate.

Two apparent failures in the first test run turned out to be faults in the test
harness, not the application, and are recorded here because both are easy to
repeat: a Planner win pauses the turn at the approval gate, so an automated
client that never approves reads the pause as silence; and grounding ids are
stamped from both the `tool_call` and the `tool_result`, so checking only against
`tool_result` ids makes valid grounding look invalid.
