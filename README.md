# LearnLoop

A collaborative, multi-agent **Socratic coding studio**. Instead of giving
answers, role-differentiated agents guide learners with questions and graduated
hints, intervene only when they add value, ground every technical claim in
*executed* code, and record a complete, inspectable trace. Its central
contribution is a **co-evolutionary mutual-modelling loop**: the system exposes
its own reasoning, confidence, and beliefs about the learner, and updates them
when corrected.

MSc dissertation project, built one verifiable layer at a time. See
[`SCOPE.md`](SCOPE.md) for the project scope and [`Phase-0.md`](Phase-0.md) for
what the current layer implements.

## Quickstart

Prerequisites: **conda** (a stable Python 3.12; the system Python 3.14 is too new
for the libraries used in later phases) and an **AWS account with Amazon Bedrock
model access** enabled for Claude Opus 4.8 and Claude Sonnet 4.6.

```powershell
# 1. Create and activate a Python 3.12 environment
conda create -n learnloop python=3.12 -y
conda activate learnloop

# 2. Install LearnLoop (editable) + dependencies (incl. the Bedrock SDK extra)
cd "C:\Users\dhara\OneDrive\Desktop\Multi-Agent Coding Studio\Learnloop"
pip install -e .

# 3. Add your AWS credentials
copy .env.example .env       # edit .env: AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_REGION

# 4. Verify the setup works
python scripts/smoke_test.py     # should print "LearnLoop Phase 0 OK"
pytest                            # config + fallback-chain tests (no network)
```

## Models

Runs on **Amazon Bedrock** with a client-side fallback chain:
- **Primary:** Claude Opus 4.8 via the "Claude in Amazon Bedrock" (Mantle) endpoint.
- **Fallback:** Claude Sonnet 4.6 via the legacy endpoint, used automatically if the
  primary call errors.

All tunables live in [`src/learnloop/config.py`](src/learnloop/config.py) and are
overridable in `.env` (variables prefixed `LEARNLOOP_`).

## Phase roadmap

`0` Scope & setup ← current  · `1` Single Socratic tutor · `2` Trace & observability ·
`3` Tool use & sandbox · `4` Supervisor & six agents · `5` Co-evolution ·
`6` Guardrails & HITL · `7` Engagement & equity · `8` Evaluation · `9` Study.
