# Phase 0, Scope & Setup

**Goal (from the proposal):** "Fix one domain, the dyad/individual modes, and the
model provider; agree the success criteria."
**Done when:** "A one-page scope with the primary outcome and conditions written
down", plus a clean, runnable project skeleton.

This document records exactly what Phase 0 implements, the design choices made,
and the choices deliberately left open for you.

---

## 1. Decisions locked in this phase

| Decision | Choice | Why |
|---|---|---|
| Domain | **Introductory Python programming** | The Critic/Debugger ground claims by *running code and tests*; Python is the cleanest fit and has a broad supply of authentic tasks. (The proposal's database-design worked example is reasoning-heavy and grounds less directly in execution.) |
| Modes | **Individual first**, dyad/small-group later | Lets the baseline study and the core Socratic loop ship before the collaboration-only machinery (equity metrics, Planner allocation). |
| Provider | **Amazon Bedrock**, Opus 4.6 main, Sonnet 4.6 fallback | Runs on your Bedrock account (~$100). Opus 4.8 turned out to be gated behind per-account AWS use-case approval (403); legacy **Opus 4.6** is accessible and a strong Opus-tier model, so it's the main model, with Sonnet 4.6 as the client-side fallback (Bedrock has no server-side fallback). Opus 4.8 (Mantle endpoint) is a one-line `.env` swap once AWS grants access. |
| Stack | **Python 3.12 + LangGraph** | LangGraph's checkpointing and `interrupt` give native human-in-the-loop pause/resume and an audit trail (Phases 4–6). |
| Default model | **`global.anthropic.claude-opus-4-6-v1`** (Bedrock) | Main model. Fallback `global.anthropic.claude-sonnet-4-6`. Both overridable in `.env`; Opus 4.8 is a drop-in swap once approved. |

The full scope (aim, conditions, success criteria, minimum viable contribution)
is in **[`SCOPE.md`](SCOPE.md)**, that file *is* the Phase 0 "one-page scope"
deliverable.

## 2. What was built (project skeleton)

```
Learnloop/
├── SCOPE.md                  # the one-page scope (Phase 0 deliverable)
├── Phase-0.md                # this file
├── README.md                 # quickstart
├── pyproject.toml            # package metadata, deps, pytest config
├── requirements.txt          # pinned-floor deps + roadmap of later-phase deps
├── .env.example              # API key + optional overrides (copy to .env)
├── .gitignore
├── data/                     # runtime traces/datasets (git-ignored)
├── scripts/
│   └── smoke_test.py         # "is the provider reachable?" check
├── tests/
│   └── test_config.py        # config defaults + sampling-param guard (no network)
└── src/learnloop/
    ├── __init__.py           # package + phase roadmap docstring
    ├── config.py             # central Settings (pydantic-settings, .env-driven)
    └── llm/
        ├── __init__.py       # get_llm() factory
        ├── base.py           # LLMProvider interface + LLMResponse
        └── bedrock_provider.py     # Bedrock impl + Opus 4.8 -> Sonnet 4.6 fallback chain
```

### `config.py`, one place for every tunable
A `pydantic-settings` model. Anything reproducibility-relevant (model string,
`max_tokens`, `temperature`, `thinking`/`effort`) is explicit here and overridable
via `.env` with the `LEARNLOOP_` prefix. The **API key is not stored in config**, the SDK reads `ANTHROPIC_API_KEY` straight from the environment so the secret
never flows through application state.

### `llm/`, the provider-agnostic boundary
- `base.py` defines `LLMProvider.complete(...)` and a normalised `LLMResponse`
  (text, *resolved* model string, stop reason, token usage, raw response). Every
  later phase calls this, never a vendor SDK directly.
- `bedrock_provider.py` implements it on Amazon Bedrock and holds the
  **Opus 4.8 → Sonnet 4.6 fallback chain** (each model on its own Bedrock endpoint;
  the primary is tried first, the fallback on any API error).
- `__init__.py` exposes `get_llm()`, which picks the provider from config.

### `scripts/smoke_test.py`, the Phase 0 acceptance check
Makes one cheap call and prints the resolved model, token usage, and reply.
This is how you *know* the setup works.

## 3. Design choices worth flagging (I made these, tell me to change any)

1. **Two Bedrock endpoints, one fallback chain.**
   Opus 4.8 and Sonnet 4.6 are *not* served by the same Bedrock surface: Opus 4.8
   uses the newer Mantle endpoint (`AnthropicBedrockMantle`,
   `anthropic.claude-opus-4-8`); Sonnet 4.6 uses the legacy endpoint
   (`AnthropicBedrock`, `global.anthropic.claude-sonnet-4-6`). `BedrockProvider`
   wraps each as a backend and tries them in order, primary Opus, then Sonnet on
   any API error. The response's "resolved model" tells you which one answered.
   Every model ID and backend is config-overridable, so a wrong ID is a one-line
   `.env` fix, not a code change.

2. **Adaptive thinking is wired but OFF in Phase 0.**
   The provider supports adaptive thinking + `effort` (Bedrock supports extended
   thinking), but the smoke test uses only basic parameters so it works against any
   recent SDK version. **Phase 1 turns thinking on** for the actual tutor (Socratic
   questioning needs real reasoning).

3. **Python 3.12 via conda, not your system 3.14.**
   Your machine's only Python is 3.14.4, which is too new for stable
   LangGraph/LangChain wheels (needed Phase 1+). The quickstart creates a conda
   `learnloop` env on 3.12.

4. **Dependencies use floor versions; freeze a lockfile after install.**
   `requirements.txt` carries `>=` floors (and the `anthropic[bedrock]` extra) plus
   a commented roadmap of later-phase deps. Run
   `pip freeze > requirements.lock.txt` after installing to capture an exact
   environment.

## 4. Cost & budget note

Runs bill against your Bedrock account (~$100). **Global endpoints** are used (no
regional price premium). **Opus 4.6 is the main model** (Opus 4.8 needs AWS
account approval); Sonnet 4.6 is the automatic fallback. Every response
carries token usage, which Phase 2's trace will persist for cost tracking and the
write-up. (Per your steer, the temperature/top_p/seed reproducibility machinery was
dropped.)

## 5. How to verify this phase

```powershell
conda create -n learnloop python=3.12 -y; conda activate learnloop
pip install -e .
copy .env.example .env        # set AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_REGION
pytest                        # 3 tests pass, no network/credentials needed
python scripts/smoke_test.py  # prints "LearnLoop Phase 0 OK"
```

**Acceptance:** `pytest` is green and `smoke_test.py` prints a successful reply
with a resolved model string and token usage. (Requires Bedrock model access
enabled for Opus 4.8 + Sonnet 4.6 in the AWS console.)

## 6. Not in this phase (on purpose)

No tutor logic, no Socratic prompting, no trace, no agents, those are Phases 1+.
Phase 0 is scope + a provider that answers.

## 7. Status of decisions

- ✅ **Resolved:** primary outcome = **knowledge transfer**; provider = **Amazon
  Bedrock** (Opus 4.8 primary, Sonnet 4.6 fallback); collaboration group size = **3**.
- **Needed from you to unblock the smoke test:** AWS region + confirmation that
  Bedrock *model access* is enabled for Opus 4.8 and Sonnet 4.6 (see the chat
  message). Credentials go in `.env` / `~/.aws/credentials`, don't share them here.
- For **Phase 1**, the first design choice will be the Socratic tutor's behaviour
  contract: how hard the "never dump a full solution" rule is, how hints graduate,
  and how confidence is surfaced. I'll propose options when we start.

---

**Next:** Phase 1, a single Socratic tutor that guides via questions, grounds
claims in run output, states confidence, and refuses to dump solutions.
