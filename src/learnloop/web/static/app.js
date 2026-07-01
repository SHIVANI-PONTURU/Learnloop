/* ===========================================================================
   LearnLoop studio — front-end logic.
   Renders chat + the bid/arbitration inspector straight from the trace events
   each API call returns. No framework, no build step.
   =========================================================================== */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const COLOR = {
  coordinator: "var(--c-coordinator)", critic: "var(--c-critic)", planner: "var(--c-planner)",
  motivator: "var(--c-motivator)", debugger: "var(--c-debugger)", solver: "var(--c-solver)",
  tutor: "var(--c-tutor)", system: "var(--ink-faint)",
};

const State = {
  sid: null, engine: "studio",
  roster: [], rosterByName: {},
  threshold: 0.45, turns: [], turnView: -1, optimistic: null,
};

/* ----------------------------- API ----------------------------- */
async function api(path, body) {
  const res = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return res.json();
}
async function apiGet(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(res.statusText);
  return res.json();
}

/* ----------------------------- agent meta ----------------------------- */
function meta(name) {
  return State.rosterByName[name] || (
    name === "tutor"
      ? { name: "tutor", label: "Tutor", subtitle: "guiding", gives_content: true }
      : { name, label: name, subtitle: "", gives_content: true }
  );
}
const colorOf = (n) => COLOR[n] || "var(--ink-faint)";

/* ===========================================================================
   Bootstrap
   =========================================================================== */
async function boot() {
  initTheme();
  wireControls();
  wireEditor();
  const data = await apiGet("/api/bootstrap");
  State.roster = data.roster;
  State.roster.forEach((a) => (State.rosterByName[a.name] = a));
  renderChips();
  renderRungs(0);
  await newSession(State.engine);
  renderWelcome();
}

/* ===========================================================================
   Session lifecycle
   =========================================================================== */
async function newSession(engine) {
  State.engine = engine;
  State.turns = []; State.turnView = -1; State.optimistic = null;
  const r = await api("/api/session", { engine });
  applyState(r.state);
  $("#transcript").innerHTML = "";
  setEditor("");
  resetChips();
  $("#orch-body").innerHTML = State.engine === "baseline" ? baselineNote() : inspectorEmpty();
  renderWelcome();
  toast(`new ${engine} session`);
}

function renderWelcome() {
  $("#transcript").innerHTML = `
    <div class="welcome">
      <h2>Studio ready</h2>
      <p>Write your Python in <b>Code &amp; Run</b> and run it, or just ask a question
         below. Six agents observe; the Coordinator decides who (if anyone) should speak
         each turn — watch every decision in the inspector.</p>
      <div class="welcome-actions">
        <button class="primary-btn" id="btn-open-code">✎ Open Code &amp; Run</button>
        <button class="ghost-btn" id="btn-focus-chat">Ask a question ↓</button>
      </div>
    </div>`;
  $("#btn-open-code")?.addEventListener("click", () => { switchTab("code"); $("#code-input").focus(); });
  $("#btn-focus-chat")?.addEventListener("click", () => $("#composer-input").focus());
}

function clearWelcome() {
  const w = $("#transcript .welcome");
  if (w) $("#transcript").innerHTML = "";
}

/* ===========================================================================
   Actions
   =========================================================================== */
async function sendMessage(text) {
  if (!text.trim()) return;
  clearWelcome();
  appendLearner(text);
  State.optimistic = text.trim();
  busy(true); showTyping();
  const started = Date.now();
  try {
    const r = await api(`/api/session/${State.sid}/message`, { text });
    await minDelay(started); hideTyping();
    await applyResponse(r, { skipFirstLearner: true });
  } catch (e) { hideTyping(); toast("error: " + e.message); }
  finally { busy(false); }
}

async function runCode() {
  clearWelcome();
  busy(true); showTyping();
  switchTab("orch");
  const started = Date.now();
  try {
    const r = await api(`/api/session/${State.sid}/run`, { code: $("#code-input").value, react: true });
    await minDelay(started); hideTyping();
    await applyResponse(r, { skipFirstLearner: false });
  } catch (e) { hideTyping(); toast("error: " + e.message); }
  finally { busy(false); }
}

async function askHint() {
  clearWelcome();
  busy(true); showTyping();
  const started = Date.now();
  try {
    const r = await api(`/api/session/${State.sid}/hint`, {});
    await minDelay(started); hideTyping();
    await applyResponse(r, { skipFirstLearner: false });
  } catch (e) { hideTyping(); toast("error: " + e.message); }
  finally { busy(false); }
}

async function pushCode() {
  // keep server code in sync with the editor (no run)
  try { await api(`/api/session/${State.sid}/code`, { code: $("#code-input").value }); } catch {}
}

const minDelay = (started, ms = 620) => sleep(Math.max(0, ms - (Date.now() - started)));

/* ===========================================================================
   Apply a response: render events, then play the turn reveals
   =========================================================================== */
async function applyResponse(resp, opts) {
  const reveals = renderEvents(resp.events || [], opts || {});
  applyState(resp.state);
  for (const rv of reveals) await playReveal(rv);
  scrollChat();
}

function renderEvents(events, { skipFirstLearner }) {
  const reveals = [];
  let pendingBids = [];
  let skippedLearner = false;

  for (const ev of events) {
    const p = ev.payload || {};
    switch (ev.type) {
      case "session_started":
      case "tool_call":
      case "code_updated":
      case "confidence_statement":
      case "session_ended":
        break;
      case "learner_message":
        if (skipFirstLearner && !skippedLearner) { skippedLearner = true; break; }
        appendLearner(p.text);
        break;
      case "tool_result":
        appendRunCard(p);
        break;
      case "hint_escalated":
        appendDivider(`hint level ${p.from_level} → <b>${p.to_level}</b>${p.name ? " · " + esc(p.name) : ""}`);
        break;
      case "bid":
        pendingBids.push(p);
        break;
      case "arbitration_decision": {
        const turn = { decision: p, bids: pendingBids.slice(), bubble: null };
        pendingBids = [];
        State.turns.push(turn);
        reveals.push({ turnIndex: State.turns.length - 1 });
        break;
      }
      case "tutor_message": {
        const last = State.turns[State.turns.length - 1];
        const bub = { agent: p.agent || ev.actor, text: p.text, turnIndex: State.turns.length - 1 };
        if (last && reveals.length) reveals[reveals.length - 1].bubble = bub;
        else appendAgent(bub); // baseline: no decision/turn
        break;
      }
      case "guardrail_trigger":
        appendWarn(`guardrail · ${esc(p.rule)}${p.error ? " — " + esc(p.error) : ""}`);
        break;
      default: break;
    }
  }
  return reveals;
}

/* ----- the staged reveal: chips bid → resolve → bubble ----- */
async function playReveal(rv) {
  const turn = State.turns[rv.turnIndex];
  const d = turn.decision;
  showInspectorTurn(rv.turnIndex);
  switchTab("orch");

  const eligible = d.eligible || [];
  const bidders = (turn.bids || []).filter((b) => b.wants_to_speak).map((b) => b.agent);
  setChips({ bidding: eligible });
  await sleep(720);
  setChips({ spoke: d.winner ? [d.winner] : [], passed: bidders.filter((a) => a !== d.winner), eligible });

  if (rv.bubble) appendAgent(rv.bubble);
  else appendSilence(d, rv.turnIndex);
  scrollChat();
}

/* ===========================================================================
   Chat rendering
   =========================================================================== */
function appendLearner(text) {
  const el = document.createElement("div");
  el.className = "msg learner";
  el.innerHTML = `<div class="msg-head"><span class="msg-name">You</span></div>
    <div class="bubble">${esc(text)}</div>`;
  $("#transcript").appendChild(el); scrollChat();
}

function appendAgent({ agent, text, turnIndex }) {
  const m = meta(agent);
  const el = document.createElement("div");
  el.className = "msg agent";
  el.style.setProperty("--agent", colorOf(agent));
  const why = (turnIndex >= 0)
    ? `<button class="why-link" data-turn="${turnIndex}">⌖ why ${esc(m.label)} spoke</button>` : "";
  el.innerHTML = `
    <div class="msg-head">
      <span class="msg-avatar">${esc(m.label[0])}</span>
      <span class="msg-name">${esc(m.label)}</span>
      <span class="msg-sub">· ${esc(m.subtitle || "")}</span>
    </div>
    <div class="bubble">${esc(text)}</div>${why}`;
  $("#transcript").appendChild(el);
  wireWhy(el);
  scrollChat();
}

function appendSilence(d, turnIndex) {
  const el = document.createElement("div");
  el.className = "sys-pill silence";
  el.innerHTML = `🤫 the studio listened — and chose silence
    <button class="why-link" data-turn="${turnIndex}">why?</button>`;
  $("#transcript").appendChild(el); wireWhy(el);
}

function appendDivider(html) {
  const el = document.createElement("div");
  el.className = "sys-divider";
  el.innerHTML = `<span>${html}</span>`;
  $("#transcript").appendChild(el);
}

function appendWarn(html) {
  const el = document.createElement("div");
  el.className = "sys-pill warn";
  el.innerHTML = `⚠ ${html}`;
  $("#transcript").appendChild(el);
}

function appendRunCard(p) {
  const ok = p.returncode === 0 && !p.timed_out;
  const head = p.timed_out ? "TIMED OUT" : `exit ${p.returncode}`;
  const out = (p.stdout || "").trim();
  const err = (p.stderr || "").trim();
  const el = document.createElement("div");
  el.className = "run-card";
  el.innerHTML = `
    <div class="run-card-head">
      <span class="runico">▶</span> <span>sandbox run</span>
      <span class="pf ${ok ? "ok" : "fail"}">${ok ? "PASS" : "FAIL"}</span>
      <span class="grow"></span><span class="muted">${esc(head)} · ${p.duration_s ?? "?"}s</span>
    </div>
    ${out ? `<pre>${esc(out)}</pre>` : ""}
    ${err ? `<pre class="err">${esc(err)}</pre>` : ""}
    ${!out && !err ? `<pre class="muted">(no output)</pre>` : ""}`;
  $("#transcript").appendChild(el);
}

function wireWhy(scope) {
  $$(".why-link", scope).forEach((b) =>
    b.addEventListener("click", () => { showInspectorTurn(+b.dataset.turn); switchTab("orch"); openDrawer(); }));
}

/* ===========================================================================
   Listening chips
   =========================================================================== */
function renderChips() {
  $("#agent-chips").innerHTML = State.roster.map((a) => `
    <span class="chip" data-agent="${a.name}" style="--agent:${colorOf(a.name)}" title="${esc(a.role)}">
      <span class="dot"></span>${esc(a.label)}
    </span>`).join("");
}
function resetChips() { $$("#agent-chips .chip").forEach((c) => (c.className = "chip")); }
function setChips({ bidding = [], spoke = [], passed = [], eligible = [] }) {
  $$("#agent-chips .chip").forEach((c) => {
    const n = c.dataset.agent;
    c.classList.remove("bidding", "spoke", "passed", "eligible");
    if (spoke.includes(n)) c.classList.add("spoke");
    else if (bidding.includes(n)) c.classList.add("bidding");
    else if (passed.includes(n)) c.classList.add("passed");
    else if (eligible.includes(n)) c.classList.add("eligible");
  });
}

/* ===========================================================================
   Inspector (the glass-box)
   =========================================================================== */
function inspectorEmpty() {
  return `<div class="inspector-empty"><div class="glass-ico">🔍</div>
    <p>The <b>glass-box</b>. Every turn, each eligible agent submits a bid; the
    Coordinator arbitrates and at most one speaks — or the studio stays silent.
    Send a message and watch the decision unfold here.</p></div>`;
}
function baselineNote() {
  return `<div class="baseline-note">
    <p><b>Baseline · Condition A.</b> A single, conventional answer-giving-style tutor.</p>
    <p>There is no bidding or arbitration to inspect — that is exactly the point of the
    control condition. Flip <b>orchestrator on</b> to see the six-agent studio decide who speaks.</p></div>`;
}

function showInspectorTurn(idx) {
  if (idx < 0 || idx >= State.turns.length) return;
  State.turnView = idx;
  const turn = State.turns[idx];
  const d = turn.decision;
  const bidByAgent = {}; (turn.bids || []).forEach((b) => (bidByAgent[b.agent] = b));

  // order candidates by score desc, then keep abstainers after
  const cands = (d.candidates || []).slice().sort((a, b) => (b.score || 0) - (a.score || 0));
  const total = State.turns.length;

  const eligHtml = (d.eligible || []).map((a) => {
    const b = bidByAgent[a]; const tags = (b && b.tags) ? b.tags : [];
    const hard = tags.includes("hard");
    return `<span class="elig-tag ${hard ? "hard" : ""}">${esc(meta(a).label)}${tags.length ? " · " + tags.join("/") : ""}</span>`;
  }).join("");

  const bids = cands.map((c) => bidCard(c, bidByAgent[c.agent], d)).join("");

  $("#orch-body").innerHTML = `
    <div class="turn-nav">
      <span class="turn-label">Turn ${d.turn ?? idx} · decision</span>
      <div class="nav-mini">
        <button data-step="-1" ${idx <= 0 ? "disabled" : ""}>‹</button>
        <button data-step="1" ${idx >= total - 1 ? "disabled" : ""}>›</button>
      </div>
    </div>
    ${decisionBanner(d)}
    <div class="elig-row"><span>eligible:</span>${eligHtml || '<span class="muted">none</span>'}</div>
    <div class="bid-list">${bids || '<span class="muted">no bids</span>'}</div>
    <div class="orch-foot">weights — priority .5 · salience .3 · confidence .2 &nbsp;|&nbsp;
      speak floor ${d.speak_threshold ?? State.threshold} &nbsp;|&nbsp;
      LLM calls this turn: ${d.llm_calls_this_turn ?? 0}</div>`;

  $$("#orch-body .nav-mini button").forEach((b) =>
    b.addEventListener("click", () => showInspectorTurn(idx + (+b.dataset.step))));
  $$("#orch-body .draft-toggle").forEach((b) =>
    b.addEventListener("click", () => {
      const body = b.nextElementSibling;
      const open = body.style.display === "block";
      body.style.display = open ? "none" : "block";
      b.textContent = (open ? "▸ " : "▾ ") + b.dataset.label;
    }));
  // animate bars after paint
  requestAnimationFrame(() => requestAnimationFrame(() => {
    $$("#orch-body .score-fill").forEach((f) => (f.style.width = f.dataset.w + "%"));
    $$("#orch-body .bd-bar span").forEach((f) => (f.style.width = f.dataset.w + "%"));
  }));
}

function decisionBanner(d) {
  const win = d.winner;
  const color = win ? colorOf(win) : "var(--ink-faint)";
  let head, body;
  if (win) {
    head = `<span class="crown">👑</span> ${esc(meta(win).label)} speaks`;
    body = explainWin(d);
  } else {
    head = `🤫 silence`;
    body = explainSilence(d);
  }
  return `<div class="decision-banner ${win ? "" : "silence"}" style="--agent:${color}">
    <div class="db-head">${head}</div><div>${body}</div></div>`;
}
function explainWin(d) {
  const w = (d.candidates || []).find((c) => c.agent === d.winner);
  const sc = w ? (w.score ?? 0).toFixed(2) : "?";
  if (w && w.reason === "ungrounded_demoted")
    return `Won on a demoted score (${sc}) — it spoke but lacked fresh run evidence, so its score was halved before winning.`;
  if (d.reason === "selected" && w && w.score < (d.speak_threshold ?? 0.45))
    return `Spoke despite a low score (${sc}) — it was the only candidate for a <b>hard event</b> (a real failing run or turn 1), and the learner is always answered when one is owed.`;
  return `Highest weighted score (<b>${sc}</b>) above the ${d.speak_threshold ?? 0.45} speak floor.`;
}
function explainSilence(d) {
  switch (d.reason) {
    case "below_speak_floor": return `Every bid fell below the ${d.speak_threshold ?? 0.45} speak floor, so the studio stayed silent — a first-class, logged outcome, not a non-event.`;
    case "no_live_candidates": return `No agent wanted to speak (all abstained or were dropped).`;
    case "no_eligible_agents": return `No agent was eligible this turn — nothing was triggered.`;
    case "budget_cap": return `The session LLM-budget kill-switch fired: forced silence.`;
    case "bidder_error": return `A bidder fault was isolated; the turn fell back to silence.`;
    default: return `Reason: ${esc(d.reason || "silence")}.`;
  }
}

function bidCard(c, bid, d) {
  const a = c.agent;
  const color = colorOf(a);
  const isWin = a === d.winner;
  const score = c.score ?? 0;
  const bd = c.breakdown || {};
  const speak = bid ? bid.wants_to_speak : false;
  const grounded = bd.grounded;
  const risk = bd.risk || "low";
  const pr = bd.priority ?? 0, sal = bd.salience ?? 0, conf = bd.confidence ?? 0;

  const flags = [
    speak ? `<span class="flag speak">wants to speak</span>` : `<span class="flag pass">passed</span>`,
    grounded ? `<span class="flag ground">grounded</span>` : "",
    risk === "high" ? `<span class="flag risk-high">high-risk</span>` : "",
    isWin ? `<span class="flag crown">winner</span>` : "",
  ].join("");

  const draft = bid && bid.draft ? `
    <button class="draft-toggle" data-label="what it would have said">▸ what it would have said</button>
    <div class="draft-body" style="display:none">${esc(bid.draft)}</div>` : "";

  return `
  <div class="bid ${c.dropped ? "dropped" : ""} ${isWin ? "winner" : ""}" style="--agent:${color}">
    <div class="bid-top">
      <span class="bid-dot"></span><span class="bid-name">${esc(meta(a).label)}</span>
      <span class="bid-flags">${flags}</span>
    </div>
    <div class="score-row">
      <div class="score-track">
        <div class="score-fill" data-w="${Math.round(score * 100)}"></div>
        <div class="score-threshold" style="left:${Math.round((d.speak_threshold ?? 0.45) * 100)}%"></div>
      </div>
      <span class="score-val ${score ? "" : "dim"}">${score.toFixed(2)}</span>
    </div>
    <div class="breakdown">
      ${bdBar("priority", pr, pr, ".5")}
      ${bdBar("salience", sal, Math.round(sal * 100), ".3")}
      ${bdBar("confidence", conf, Math.round(conf * 100), ".2")}
    </div>
    <div class="bid-reason"><b>${esc(c.reason || "")}</b>${bid && bid.rationale ? " — " + esc(bid.rationale) : ""}</div>
    ${draft}
  </div>`;
}
function bdBar(label, raw, pct, weight) {
  const shown = label === "priority" ? raw : Number(raw).toFixed(2);
  return `<div class="bd"><div class="bd-label"><span>${label} <span class="muted">×${weight}</span></span><span>${shown}</span></div>
    <div class="bd-bar"><span data-w="${pct}"></span></div></div>`;
}

/* ===========================================================================
   State snapshot → editor / console / badges
   =========================================================================== */
function applyState(s) {
  if (!s) return;
  State.sid = s.session_id;
  State.engine = s.engine; State.threshold = s.speak_threshold;
  $("#sess-id").textContent = s.session_id || "—";
  $("#model-badge").textContent = s.model || "live";
  syncToggle("#engine-toggle", "engine", s.engine);
  $("#member-line").textContent = s.engine === "baseline"
    ? "1 learner · 1 tutor (baseline)" : "1 learner · 6 agents observing";
  renderRungs(s.hint_level || 0);
  if (s.last_run) updateConsole(s.last_run);
}

function updateConsole(lr) {
  const ok = lr.ok;
  $("#console-status").textContent = lr.timed_out ? "timed out" : (ok ? "passed" : "failed");
  $("#console-status").className = "console-status " + (ok ? "ok" : "fail");
  const out = (lr.stdout || "").trim(), err = (lr.stderr || "").trim();
  $("#console-body").textContent = [out, err].filter(Boolean).join("\n") || "(no output)";
}

/* ===========================================================================
   Hint ladder
   =========================================================================== */
const RUNGS = [
  [0, "Orienting question"], [1, "Conceptual nudge"], [2, "Leading question"],
  [3, "Located hint"], [4, "Minimal scaffold"],
];
function renderRungs(level) {
  $("#rungs").innerHTML = RUNGS.map(([n, name]) => {
    const cls = n === level ? "current" : (n < level ? "reached" : "");
    return `<div class="rung ${cls}"><span class="rnum">${n}</span>${esc(name)}</div>`;
  }).join("");
}

/* ===========================================================================
   Code editor (textarea + highlight overlay + gutter)
   =========================================================================== */
const PY_KW = "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield match case".split(" ");
const PY_BI = "print len range int str float list dict set tuple bool sum min max abs enumerate zip sorted reversed map filter input type isinstance round".split(" ");
const KW_RE = new RegExp("\\b(" + PY_KW.join("|") + ")\\b");
const BI_RE = new RegExp("\\b(" + PY_BI.join("|") + ")\\b");

function highlightPython(src) {
  const re = /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|\b(\d+\.?\d*)\b|([A-Za-z_]\w*)/g;
  let out = "", last = 0, m;
  while ((m = re.exec(src))) {
    out += esc(src.slice(last, m.index));
    if (m[1]) out += `<span class="tok-com">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="tok-str">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="tok-num">${esc(m[3])}</span>`;
    else if (m[4]) {
      const w = m[4];
      if (KW_RE.test(w)) out += `<span class="tok-kw">${esc(w)}</span>`;
      else if (BI_RE.test(w)) out += `<span class="tok-bi">${esc(w)}</span>`;
      else out += esc(w);
    }
    last = re.lastIndex;
  }
  out += esc(src.slice(last));
  return out;
}

function syncEditor(val) {
  const ta = $("#code-input");
  $("#highlight").innerHTML = highlightPython(val) + "\n";
  const lines = val.split("\n").length;
  $("#gutter").textContent = Array.from({ length: Math.max(lines, 1) }, (_, i) => i + 1).join("\n");
  // auto-grow
  ta.style.height = "auto";
  const h = Math.max(200, ta.scrollHeight);
  ta.style.height = h + "px";
  $("#highlight").style.height = h + "px";
}
function setEditor(val) { $("#code-input").value = val || ""; syncEditor($("#code-input").value); }

function wireEditor() {
  const ta = $("#code-input");
  ta.addEventListener("input", () => syncEditor(ta.value));
  let t;
  ta.addEventListener("input", () => { clearTimeout(t); t = setTimeout(pushCode, 600); });
  ta.addEventListener("keydown", (e) => {
    if (e.key === "Tab") {
      e.preventDefault();
      const s = ta.selectionStart, en = ta.selectionEnd;
      ta.value = ta.value.slice(0, s) + "    " + ta.value.slice(en);
      ta.selectionStart = ta.selectionEnd = s + 4;
      syncEditor(ta.value);
    }
  });
  syncEditor("");
}

/* ===========================================================================
   Controls
   =========================================================================== */
function wireControls() {
  // engine toggle (Condition A / B) → fresh session
  $("#engine-toggle").addEventListener("click", (e) => {
    const b = e.target.closest("[data-engine]"); if (!b) return;
    if (b.dataset.engine !== State.engine) newSession(b.dataset.engine);
  });
  $("#btn-new").addEventListener("click", () => newSession(State.engine));
  $("#btn-theme").addEventListener("click", toggleTheme);

  // composer
  const input = $("#composer-input");
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(180, input.scrollHeight) + "px"; });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); doSend(); }
  });
  $("#btn-send").addEventListener("click", doSend);

  $("#quick-actions").addEventListener("click", (e) => {
    const b = e.target.closest("[data-quick]"); if (!b) return;
    const q = b.dataset.quick;
    if (q === "run") runCode();
    else if (q === "hint") askHint();
    else if (q === "next") sendMessage("What should I do next?");
    else if (q === "solve") sendMessage("Just give me the full answer.");
  });

  $("#btn-run").addEventListener("click", runCode);
  $("#btn-hint").addEventListener("click", askHint);

  // drawer tabs + collapse
  $$(".drawer-tabs .tab").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));
  $("#btn-drawer").addEventListener("click", toggleDrawer);

  // trace modal
  $("#btn-trace").addEventListener("click", openTrace);
  $("#btn-trace-close").addEventListener("click", () => ($("#trace-modal").hidden = true));
  $("#trace-modal").addEventListener("click", (e) => { if (e.target.id === "trace-modal") $("#trace-modal").hidden = true; });
}

function doSend() {
  const input = $("#composer-input");
  const v = input.value;
  if (!v.trim()) return;
  input.value = ""; input.style.height = "auto";
  sendMessage(v);
}

function syncToggle(sel, key, val) {
  $$(`${sel} [data-${key}]`).forEach((b) => b.classList.toggle("active", b.dataset[key] === val));
}

function switchTab(name) {
  $$(".drawer-tabs .tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $("#pane-orch").classList.toggle("active", name === "orch");
  $("#pane-code").classList.toggle("active", name === "code");
  openDrawer();
}
function toggleDrawer() {
  const stage = $(".stage");
  stage.classList.toggle("drawer-collapsed");
  ensureRail();
}
function openDrawer() { $(".stage").classList.remove("drawer-collapsed"); ensureRail(); }
function ensureRail() {
  const stage = $(".stage");
  let rail = $("#drawer-rail");
  if (stage.classList.contains("drawer-collapsed")) {
    if (!rail) {
      rail = document.createElement("button");
      rail.id = "drawer-rail"; rail.className = "drawer-rail"; rail.textContent = "⟨ inspector";
      rail.addEventListener("click", openDrawer);
      stage.appendChild(rail);
    }
    rail.style.display = "block";
  } else if (rail) rail.style.display = "none";
}

/* busy / typing / toast */
function busy(on) {
  $("#btn-send").disabled = on; $("#btn-run").disabled = on;
  $$(".chip-btn").forEach((b) => (b.disabled = on));
}
function showTyping() {
  hideTyping();
  const el = document.createElement("div");
  el.className = "msg agent"; el.id = "typing-row";
  el.style.setProperty("--agent", "var(--ink-faint)");
  el.innerHTML = `<div class="bubble"><div class="typing"><span></span><span></span><span></span></div></div>`;
  $("#transcript").appendChild(el); scrollChat();
}
function hideTyping() { const t = $("#typing-row"); if (t) t.remove(); }
let toastT;
function toast(msg) {
  const el = $("#toast"); el.textContent = msg; el.hidden = false;
  clearTimeout(toastT); toastT = setTimeout(() => (el.hidden = true), 2600);
}
function scrollChat() { const t = $("#transcript"); t.scrollTop = t.scrollHeight; }

/* theme */
function initTheme() {
  const saved = localStorage.getItem("ll-theme");
  if (saved) document.documentElement.dataset.theme = saved;
}
function toggleTheme() {
  const cur = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = cur;
  localStorage.setItem("ll-theme", cur);
}

/* trace modal */
async function openTrace() {
  if (!State.sid) return;
  try {
    const r = await apiGet(`/api/session/${State.sid}/trace`);
    const rows = (r.events || []).map((e) => `
      <tr><td class="t-id">${esc(e.id)}</td>
      <td class="t-actor" style="color:${colorOf(e.actor)}">${esc(e.actor)}</td>
      <td class="t-type">${esc(e.type)}</td>
      <td>${esc(summarizeEvent(e))}</td>
      <td class="t-id">${e.caused_by ? esc(e.caused_by) : "—"}</td></tr>`).join("");
    $("#trace-table").innerHTML = rows || "<tr><td>(empty)</td></tr>";
    $("#trace-count").textContent = `· ${(r.events || []).length} events`;
    $("#trace-modal").hidden = false;
  } catch (e) { toast("trace error: " + e.message); }
}
function summarizeEvent(e) {
  const p = e.payload || {};
  switch (e.type) {
    case "learner_message": return `“${(p.text || "").slice(0, 80)}”`;
    case "tutor_message": return `${p.agent || e.actor}: “${(p.text || "").slice(0, 70)}”`;
    case "tool_result": return p.timed_out ? "run: TIMED OUT" : `run: exit ${p.returncode}`;
    case "bid": return `${p.agent}: ${p.wants_to_speak ? "speak" : "pass"} (sal ${p.salience}, conf ${p.confidence})`;
    case "arbitration_decision": return `→ ${p.winner || "SILENCE"} (${p.reason})`;
    case "hint_escalated": return `hint ${p.from_level}→${p.to_level}`;
    case "guardrail_trigger": return `guardrail: ${p.rule}`;
    case "code_updated": return `code updated`;
    default: return e.type;
  }
}

boot().catch((e) => { console.error(e); toast("startup error: " + e.message); });
