# Web UI — the studio front-end (cross-cutting layer, not a roadmap phase)

**Goal (yours):** a polished web page to drive the system directly — write/run code,
ask for hints, and chat — instead of the `studio_run.py` REPL, with the
bid/arbitrate decision made **visible** ("go all out on the UI", styled after the
ASTRA reference image).

This is **not** one of the proposal's numbered phases (0–9). It is a presentation
layer on top of the existing engine and changes **no engine code**. It slots in
before Phase 5 so you can demo and screenshot Phases 1–4 from a browser.

> **Simplified on 2026-07-01:** the studio is now **live-only** and **free-form**.
> The demo/scripted mode and the built-in sample tasks were removed (they were a
> hassle). You bring your own Python in the editor; every turn uses real Bedrock.

---

## 1. Design decisions (yours)

| Decision | Choice |
|---|---|
| Layout | **Chat-first** (image-like): transcript front-and-centre; code editor + console live in a side drawer tab. |
| Orchestration transparency | **Prominent live inspector** — every turn animates the agents "bidding", then reveals each bid (salience/confidence/priority/score), the winner, and *why* — or why the studio stayed silent. This is the dissertation's C2 (auditability) made visual. |
| Run mode | **Live-only.** Real Bedrock provider + the configured sandbox (Docker by default). No scripted/demo engine. |
| Session | **Free-form** — no preset task. Write your own Python; the studio runs it and grounds its claims in the real output. First message on turn 1 orients via the Planner. |
| Condition A/B | The `orchestrator on/off` toggle switches between the six-agent studio (Condition B) and the single baseline tutor (Condition A) — a fresh session each time. |
| Stack | **FastAPI** + a **no-build, no-CDN** vanilla SPA (one HTML/CSS/JS triple). Reproducible for a dissertation; nothing to `npm install`. |

## 2. What was built

```
src/learnloop/web/
├── __init__.py          # lazy `app` export (imports without FastAPI installed)
├── app.py               # FastAPI routes — a thin driver over the engine; no-store headers
├── session.py           # in-memory SessionManager + trace cursor (new-events slicing)
└── static/
    ├── index.html       # the single-page shell
    ├── app.css          # design system: light/dark themes, per-agent colours
    └── app.js           # renders chat + the inspector straight from trace events
scripts/web.py           # launcher (uvicorn)
.claude/launch.json      # preview/dev-server config
pyproject.toml           # +[project.optional-dependencies] web = fastapi, uvicorn
```

**Architecture in one line:** the browser calls a route → the route runs one public
engine method (`set_code`/`run_code`/`request_hint`/`step`/`ask`) → it returns the
**new trace events** produced → the JS renders chat + the inspector from those
events. The UI is therefore a faithful view of the *same append-only log every
metric reads* (proposal §4.10) — not a separate, divergent representation.

### Key features
- **Six colour-coded "listening" chips** (Facilitator=Coordinator, Critic, Planner,
  Motivation=Motivator, Debugger, Solver). They pulse while bidding and the winner
  lights up — the one-speaker guarantee, on screen.
- **Glass-box inspector** per turn: eligibility + tags (`failing_run/hard`, `turn0`…),
  a bid card per candidate (wants-to-speak, grounded, risk, the score bar with the
  0.45 threshold marker, the priority·.5 / salience·.3 / confidence·.2 breakdown, and
  the drop reason: `scored` / `ungrounded_demoted` / `content_over_morale` /
  `abstained` / `error_bid`), a plain-English decision banner, and the weights/
  threshold/LLM-calls footer. Silence is shown as a first-class, explained outcome.
- **Condition A vs B in one click** via the `orchestrator on/off` toggle.
- **Code & Run tab:** a dependency-free editor (line gutter, Python syntax highlight,
  tab-to-indent) for your own code, the sandbox console, and the 0–4 hint ladder.
- **Raw-trace modal** ("View raw trace") — the full causal log for screenshots.
- Light/dark themes; responsive (chat stacks above the inspector on narrow screens).
- **`Cache-Control: no-store`** on every response so the browser never serves a stale
  `app.js`/`app.css` after an edit (avoids the "why didn't my change show up?" trap).

## 3. How to run / verify

```powershell
conda activate learnloop
cd "C:\Users\dhara\OneDrive\Desktop\Multi-Agent Coding Studio\Learnloop"
pip install -e ".[web]"          # one-time: FastAPI + uvicorn
python scripts/web.py            # opens http://127.0.0.1:8000
```

**Requirements for a working turn:** AWS creds resolvable from your `.env` / the AWS
chain (for the Bedrock bidder), and — only when you **Run** code — Docker Desktop
running (or `LEARNLOOP_SANDBOX=subprocess` for the unsafe local runner). A plain chat
turn needs Bedrock only.

**Walk-through:**
1. Open **Code & Run**, paste/write a small Python function (e.g. a buggy one), press
   **Run**. A failing run makes the **Debugger** speak; fix it so tests/asserts pass
   and the **Critic** takes over — eligibility is event-driven, live.
2. Ask *"what should I do next?"* on an idle/passing state → the **Planner** orients.
3. Climb the hint ladder (**Ask for a hint** ×3), then *"just give me the answer"* on
   a non-failing run → the **Solver** offers a minimal scaffold (never a full dump).
4. Flip **orchestrator → off** for the single-tutor **baseline** (Condition A).

The inspector shows every bid and the arbitration reason for each turn, including
silent turns. `Sample-Questions.md` has copy-paste code states and per-agent recipes.

## 4. What to look out for / threats to validity

1. **Content agents ground in code + output, not your message text.** By design
   (proposal §4.3), the Critic/Debugger/Solver curated context is the current code
   and last run — *not* your literal question. So if you send different questions
   without changing/re-running code, they respond from the same evidence (the model
   varies the wording). If you want them to also react to the message text, that's a
   small, documented change to `context.py`.
2. **Sessions are in-memory** (one process, single learner — a local research tool).
   The trace is still written durably to `data/traces/`; a restart loses live session
   objects, not the logs.
3. **The speaker's text is the bidder's draft** (Sonnet), per the Phase 4 design
   (`winner_polish=False`). The model badge shows the primary model string.
4. **No auth / multi-user** yet (as you scoped). The future sidebar items are inert.
5. The bid `rationale` (logged-not-shown to the learner) is intentionally **not**
   surfaced in the chat; it stays internal. The inspector shows scores and drafts.

## 5. Not in this layer

No new pedagogy or engine behaviour — it only *drives and visualises* Phases 1–4.
Phase 5 (co-evolution / belief updates) will add `correction` + `belief_update`
events; when it lands, the inspector gains a "beliefs" view and corrections become a
first-class UI affordance (a natural next extension of this same trace-rendering
approach).
