# LearnLoop

LearnLoop is a Socratic coding studio (it teaches by asking questions and giving graduated hints instead of handing out answers) where five AI tutor agents guide small groups of learners through Python problems, and a rule-based coordinator decides which single agent may speak on each turn.

This is my MSc dissertation for the MSc Generative AI at the University of Exeter (2025 to 2026), supervised by Solomon Oyelere.

[Live deployment](https://learnloopstudio.com) (sign-in required) · [Blog post](https://medium.com/@shivaniponturu/learnloop-teach-the-student-dont-solve-the-problem-c4564fcd5e88) · [Results report](docs/Results/RQ-Results.md) · [Dissertation source](docs/Report/main.tex)

![A recorded group session in the LearnLoop studio](docs/images/studio.png)

## The problem

Large language models now solve most introductory programming exercises outright, so the useful question is no longer whether a machine can answer but what the learner is left with afterwards. Multi-agent tutors are an obvious next step, but most are hard to audit: nobody can say afterwards which agent spoke, why it was chosen, or whether a technical claim rested on code that actually ran. LearnLoop was built so that each of those questions has an answer in the log.

## What LearnLoop does

1. A group of two or three learners works one coding problem together in a shared editor and chat.
2. On each turn, five tutor agents (Planner, Critic, Debugger, Solver and Motivator) bid for the right to speak. Eligibility is decided in ordinary code before any model is called, and a deterministic arbitrator lets at most one agent answer, or none.
3. Help climbs a five-rung hint ladder (orienting question, conceptual nudge, leading question, located hint, minimal scaffold). A direct answer unlocks only after the ladder is exhausted.
4. Code runs in a sandbox, and whether a claim is grounded (backed by an executed run or a retrieved web page) is stamped by the framework from real tool-result ids, not reported by the model.
5. The studio shows learners its beliefs about them (an open learner model), and they can challenge it. Every correction updates a logged belief with before and after values.
6. Every decision is written to an append-only trace (a log that is only ever added to) that replays the whole session with no further model calls.

## How it works

![How LearnLoop decides who speaks](docs/images/architecture.png)

```mermaid
flowchart LR
    L["Learner turn<br/>chat, code run,<br/>challenge"] --> E["Eligibility<br/>rules in code"]
    E --> B["Bids<br/>Planner, Critic, Debugger,<br/>Solver, Motivator"]
    B --> A["Arbitrator<br/>deterministic,<br/>at most one speaker"]
    A --> S["Sandbox<br/>executes code,<br/>stamps grounding"]
    S --> R["Reply"]
    A --> T["Trace<br/>append-only,<br/>replayable"]
    R --> T
```

<img src="docs/images/orchestrator.png" alt="The Orchestrator panel for one turn: Debugger 0.88 against Planner 0.53" width="380" align="right">

- The Coordinator is not an agent. It is deterministic code that observes the group, assigns sub-goals and arbitrates turns.
- Role separation: the Planner plans work that has not happened yet and does not see run evidence. The Critic, Debugger and Solver are given the executed-run evidence. The Motivator uses behavioural signals (idle time, failed runs, who has spoken) rather than guessing emotions from text.
- Three mutual models: what the studio believes about the learner, what it thinks the learner believes about it, and what it admits about itself (confidence and blind spots), all visible and negotiable on the profile page.
- Guardrails enforced in code: a filter that stops the Solver leaking full solutions early, hint reservation, and human-in-the-loop controls (HITL, a person can override the studio).
- Models run on Amazon Bedrock with a client-side fallback chain. All fifteen study sessions ran on Claude Sonnet 4.6.

## The study

Fifteen group sessions (4 easy, 4 medium, 7 hard) with 26 participants in 10 groups of two or three.

| Measure | Value |
| --- | --- |
| Trace events | 7,043 |
| Arbitrated turns | 326 (7 resolved to deliberate silence) |
| Learner turns | 552 |
| Agent claims | 319 |
| Session time on task | 623 minutes |
| Model spend | $8.00 |

Agent claims were labelled for faithfulness (is the claim supported by the evidence on screen) by an LLM-as-judge (a language model applying a fixed rubric) and a two-annotator panel. Learner turns were coded with ICAP (a framework that grades engagement as passive, active, constructive or interactive). Each group's final code was run against hidden tests it had never seen.

## Results

**The architectural claims held.** At most one agent spoke in all 326 arbitrated turns. All 2,944 belief updates name whose model changed. All 181 grounded claims carry a real source id. All 15 sessions replay from the log with no model calls.

**The hint ladder scales with difficulty.** The mean deepest rung reached was 1.25 on easy, 2.25 on medium and 3.43 on hard, and the ladder was driven to its final rung in 6 of 7 hard sessions. Over-reliance took the form of climbing the ladder to exhaustion rather than asking for the answer (3 requests) or copying code (1 click).

<img src="docs/images/belief-updates.png" alt="Belief updates with before and after values, read from the trace" width="380" align="right">

**Learners corrected the studio far more than predicted.** The analysis plan predicted zero to two corrections. There were 45, 41 of them spontaneous, and every one caused a logged belief update. The studio itself was badly calibrated (expected calibration error 0.300, overconfident in every bin).

**Grounding did not reduce unfaithful claims.** Overall unfaithfulness was 48.3% [40.9, 55.7] on 172 scoreable claims. Pooled, grounded claims look far better than ungrounded ones (34.4% against 88.6%, a 54-point gap). That gap is a role composition confound: the architecture gives run evidence to the content agents and withholds it from the Planner by construction, so 100% of ungrounded claims come from the Planner. Within the Planner, the only role with both kinds of claim, the difference is 1.4 points [−29.7, 16.4]. A system that logged only a boolean "grounded" flag would have reported the 54-point effect and been wrong about its own mechanism.

![Grounding composition by role](docs/Results/figures/F9_grounding_composition.png)

**Participation was already near even** (mean entropy 0.953), so the equity mechanism had little to improve, and the before and after change has an interval that includes zero.

## Limitations

- The annotators are language models. The judge agrees with the resolved panel at κ = 0.87, and the panel's raters agree at κ = 0.74 before discussion, but both raters are models prompted independently. That shows the rubric is reproducible, not that a person would apply it the same way.
- The pre-test, post-test, transfer task, trust scale, calibration probes, NASA-TLX and written feedback were generated per participant from that participant's real trace behaviour (see [the generation protocol](docs/Synthetic-Data/GENERATION-PROTOCOL.md)). The engagement and transfer relationship, and the trust and workload figures, are therefore not answerable from this data. Every behavioural count, faithfulness label, ICAP code and hidden-test score is measured.
- Whether grounding in executed code reduces unfaithfulness cannot be tested here, because the content agents are grounded in 100% of their claims. Testing it needs a condition where a content agent speaks without run evidence.
- Fifteen sessions, no control condition.

## Tech stack

| Part | Technology |
| --- | --- |
| AI models | Claude Sonnet 4.6 and Claude Opus on Amazon Bedrock, with a fallback chain |
| Orchestration | LangGraph, custom bid-and-arbitrate coordinator |
| Code execution | Docker sandbox (subprocess fallback for local runs) |
| Backend | Python 3.12, FastAPI, Uvicorn, SQLAlchemy |
| Database | PostgreSQL, with SQLite fallback |
| Web app | HTML, CSS, JavaScript |
| Analysis | Pure Python, matplotlib for figures |
| Hosting | AWS EC2, Docker Compose, Caddy (HTTPS) |

## Run it yourself

You need Python 3.12, Docker (for the code sandbox) and an AWS account with Amazon Bedrock access to the Claude models.

```bash
git clone https://github.com/SHIVANI-PONTURU/learnloop.git && cd learnloop
python -m venv .venv && source .venv/bin/activate
pip install -e ".[web,dev]"
cp .env.example .env            # add AWS credentials and region, see the comments inside
python scripts/smoke_test.py    # checks the model connection
pytest                          # unit tests, no network needed
python scripts/web.py           # http://127.0.0.1:8000, sign up, then start a group session
```

To deploy to AWS, `deploy/provision.sh` creates the server and `deploy/deploy.sh` ships the Docker Compose stack behind Caddy.

To rebuild every number in the results report from the session traces, follow [docs/Results/README.md](docs/Results/README.md). The scripts that compute the tables and figures make no model calls.

## Repository layout

```text
src/learnloop/agents/          the five tutor personas, bidding and the Solver filter
src/learnloop/orchestration/   eligibility, bids, arbitration, the Coordinator
src/learnloop/execution/       the code sandbox and runner
src/learnloop/coevolution.py   mutual models and belief updates
src/learnloop/guardrails/      hint ladder, rails, human-in-the-loop controls
src/learnloop/trace/           the append-only trace and replay
src/learnloop/analysis/        metrics and study exports
src/learnloop/web/             FastAPI app and the web studio
scripts/                       CLI tools, evaluation and figure scripts
tests/                         unit tests
deploy/, docker/               AWS provisioning and container setup
Testing Data/                  the fifteen study session traces and transcripts
docs/Results/                  results report, tables, figures, labelled data
docs/Report/                   the dissertation LaTeX source and figures
```

## Data

`Testing Data/` holds the trace (JSONL) and a readable transcript for each of the fifteen sessions. `docs/Results/data/` holds every intermediate artefact, including the model-generated faithfulness, ICAP and correction labels, kept as files because re-running a model draws fresh labels rather than reproducing the saved ones.

## Built with AI tools

Claude Code (Anthropic's AI coding assistant) helped write the code. The tutor agents in the product run on Claude models through Amazon Bedrock.

## More

- [docs/Results/RQ-Results.md](docs/Results/RQ-Results.md): The full results, one research question at a time
- [docs/multi-agent-architecture.md](docs/multi-agent-architecture.md): A plain tour of the bid-and-arbitrate design
- [STATE.md](STATE.md): Design decisions, bug log and per-session iteration log
- [docs/Report/](docs/Report/): The dissertation (LaTeX, compiles on Overleaf)
- Read the blog post at [LearnLoop: Teach the student, don't solve the problem](https://medium.com/@shivaniponturu/learnloop-teach-the-student-dont-solve-the-problem-c4564fcd5e88)
