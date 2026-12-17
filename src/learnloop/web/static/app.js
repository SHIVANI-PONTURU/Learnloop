"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function bubbleHtml(text) {
  const fences = [];
  const src = String(text ?? "").replace(/```\w*\n?([\s\S]*?)```/g, (_m, code) => {
    fences.push(code.replace(/\n$/, ""));
    return `\n@@FENCE${fences.length - 1}@@\n`;
  });
  let html = esc(src);
  html = html.replace(/`([^`\n]+)`/g, "<code>$1</code>");
  html = html.replace(/\*\*([^*\n]+)\*\*/g, "<b>$1</b>");
  html = html.replace(/^#{1,4} ?(.+)$/gm, '<b class="bh">$1</b>');
  html = html.replace(/^\s*-{3,}\s*$/gm, '<hr class="bh-hr">');
  html = mdBlocks(html);

  html = html.replace(/@@FENCE(\d+)@@/g, (_m, i) => {
    const code = fences[+i];
    return `<div class="snippet-wrap"><pre class="snippet">${esc(code)}</pre>` +
           `<button type="button" class="snip-copy" data-code="${esc(code)}" ` +
           `title="Copy this code">⧉ Copy</button></div>`;
  });
  return html;
}

function wireSnippetCopy(el, { agent = "", eventId = "" } = {}) {
  $$(".snip-copy", el).forEach((btn) => btn.addEventListener("click", async () => {
    const code = btn.dataset.code || "";
    try {
      await navigator.clipboard.writeText(code);
      btn.textContent = "✓ Copied";
    } catch (e) {
      const pre = $(".snippet", btn.closest(".snippet-wrap"));
      if (pre) {
        const r = document.createRange(); r.selectNodeContents(pre);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      }
      btn.textContent = "press Ctrl+C";
    }
    setTimeout(() => (btn.textContent = "⧉ Copy"), 1600);
    recordCopy({ agent, eventId, code });
  }));
}

function recordCopy({ agent, eventId, code }) {
  const body = { agent, from_event: eventId,
                 lines: code.split("\n").filter((l) => l.trim()).length,
                 chars: code.length };
  const path = Group.gid && !$("#view-group").hidden
    ? `/api/group/${Group.gid}/copied`
    : (State.sid ? `/api/session/${State.sid}/copied` : "");
  if (path) api(path, body).catch(() => {});
}

function copyMsgButton() {
  return `<button type="button" class="copy-msg" title="Copy this message">⧉ copy</button>`;
}

function wireMsgCopy(el, text) {
  $$(".copy-msg", el).forEach((btn) => btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(text || "");
      btn.textContent = "✓ copied";
    } catch (e) {
      const bub = $(".bubble", el);
      if (bub) {
        const r = document.createRange(); r.selectNodeContents(bub);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      }
      btn.textContent = "press Ctrl+C";
    }
    setTimeout(() => (btn.textContent = "⧉ copy"), 1600);
  }));
}

function mdBlocks(html) {
  const lines = html.split("\n");
  const out = [];
  const isRow  = (l) => /^\s*\|.*\|\s*$/.test(l);
  const isRule = (l) => /^\s*\|[\s:|-]+\|\s*$/.test(l);
  const cells  = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
  const BULLET = /^\s*[-*+]\s+(.*)$/;
  const NUMBER = /^\s*\d+[.)]\s+(.*)$/;

  let i = 0;
  while (i < lines.length) {
    const line = lines[i];

    if (isRow(line) && isRule(lines[i + 1] || "")) {
      const head = cells(line);
      i += 2;
      const body = [];
      while (i < lines.length && isRow(lines[i])) { body.push(cells(lines[i])); i += 1; }
      out.push('<div class="md-table-wrap"><table class="md-table"><thead><tr>' +
        head.map((c) => "<th>" + c + "</th>").join("") + "</tr></thead><tbody>" +
        body.map((r) => "<tr>" + r.map((c) => "<td>" + c + "</td>").join("") + "</tr>").join("") +
        "</tbody></table></div>");
      continue;
    }

    const listRe = BULLET.test(line) ? BULLET : (NUMBER.test(line) ? NUMBER : null);
    if (listRe) {
      const tag = listRe === BULLET ? "ul" : "ol";
      const items = [];
      while (i < lines.length && listRe.test(lines[i])) {
        items.push(lines[i].match(listRe)[1]);
        i += 1;
      }
      out.push("<" + tag + ' class="md-list">' +
               items.map((t) => "<li>" + t + "</li>").join("") + "</" + tag + ">");
      continue;
    }

    out.push(line);
    i += 1;
  }
  return out.join("\n");
}
const usd = (x) => "$" + (Number(x) || 0).toFixed(4);

const COLOR = {
  coordinator: "var(--c-coordinator)", critic: "var(--c-critic)", planner: "var(--c-planner)",
  motivator: "var(--c-motivator)", debugger: "var(--c-debugger)", solver: "var(--c-solver)",
  tutor: "var(--c-tutor)", system: "var(--ink-faint)",
};

const State = {
  sid: null, engine: "studio",
  roster: [], rosterByName: {},
  threshold: 0.45, turns: [], turnView: -1,
  user: null, authRequired: true, authTab: "login",
  mutualModelling: true,
  correcting: null,
  sessionCost: 0,
  pendingCost: null,
  beliefsFresh: false,
};

async function request(path, init) {
  const res = await fetch(path, init);
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch {}
    const err = new Error(detail); err.status = res.status; throw err;
  }
  return res.json();
}
async function api(path, body, method = "POST") {
  return request(path, {
    method, headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body || {}),
  });
}
async function apiGet(path) { return request(path); }

function meta(name) {
  return State.rosterByName[name] || (
    name === "tutor"
      ? { name: "tutor", label: "Tutor", subtitle: "guiding", gives_content: true }
      : { name, label: name, subtitle: "", gives_content: true }
  );
}
const colorOf = (n) => COLOR[n] || "var(--ink-faint)";

async function boot() {
  wireAuth();
  const data = await apiGet("/api/bootstrap");
  State.roster = data.roster;
  State.roster.forEach((a) => (State.rosterByName[a.name] = a));
  State.authRequired = !!data.auth_required;
  State.user = data.user;
  State.mutualModelling = !!data.mutual_modelling;
  State.prefs = data.prefs || {};

  const resetToken = new URLSearchParams(location.search).get("reset");
  if (resetToken) {
    State.resetToken = resetToken;
    showAuth(true);
    showAuthPanel("reset");
    return;
  }
  if (State.authRequired && !State.user) {
    showAuth(true);
    return;
  }
  await startApp();
}

async function startApp() {
  showAuth(false);
  $("#app").hidden = false;
  wireControls();
  wireEditor();
  renderMe();
  renderChips();
  renderRungs(0);
  restoreSidebar();
  restoreDrawers();
  await newSession(State.engine);

  const invite = takePendingInvite();
  if (invite) {
    clearPendingInvite();
    try {
      const r = await api("/api/group/invite/accept", { token: invite });
      switchView("group");
      await groupOpenById(r.group_id);
      toast(`you have joined ${r.title || "the project"}`);
      refreshNotifications();
      return;
    } catch (e) {
      toast("that invite link did not work: " + e.message);
    }
  }
  switchView(viewFromHash() || "home");
  refreshNotifications();

  if (!Notif.timer) Notif.timer = setInterval(() => refreshNotifications(), 45000);
}

function showAuth(on) {
  $("#auth-screen").hidden = !on;
  $("#app").hidden = on;
}

function wireAuth() {
  wireReset();
  const pwInput = $("#auth-password"), pwToggle = $("#pw-toggle");
  pwToggle.addEventListener("click", () => {
    const show = pwInput.type === "password";
    pwInput.type = show ? "text" : "password";
    pwToggle.classList.toggle("showing", show);
    const label = show ? "Hide password" : "Show password";
    pwToggle.title = label;
    pwToggle.setAttribute("aria-label", label);
    pwInput.focus();
  });
  $$(".auth-tabs .tab").forEach((t) => t.addEventListener("click", () => {
    State.authTab = t.dataset.authTab;
    $$(".auth-tabs .tab").forEach((x) => x.classList.toggle("active", x === t));
    $("#field-name").hidden = State.authTab !== "register";
    $("#auth-submit").textContent = State.authTab === "register" ? "Create account" : "Sign in";
    $("#auth-error").hidden = true;
  }));
  $("#auth-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = $("#auth-error");
    errBox.hidden = true;
    const email = $("#auth-email").value.trim();
    const password = $("#auth-password").value;
    try {
      let r, isNew = false;
      if (State.authTab === "register") {
        r = await api("/api/auth/register", { name: $("#auth-name").value.trim(), email, password });
        isNew = true;
      } else {
        r = await api("/api/auth/login", { email, password });
      }
      State.user = r.user;

      if (typeof window.openOnboarding === "function" && (isNew || await needsOnboarding())) {
        await window.openOnboarding();
        return;
      }
      await startApp();
    } catch (err) {
      errBox.textContent = err.message;
      errBox.hidden = false;
    }
  });
}

async function needsOnboarding() {
  try {
    const s = await apiGet("/api/onboarding");
    return !s.completed;
  } catch (e) {
    return false;
  }
}

function showAuthPanel(which) {
  $("#auth-form").hidden = which !== "auth";
  $("#forgot-form").hidden = which !== "forgot";
  $("#reset-form").hidden = which !== "reset";
  $(".auth-tabs").hidden = which !== "auth";
  $("#auth-error").hidden = true;
  $("#forgot-error").hidden = true;
  $("#forgot-ok").hidden = true;
  $("#reset-error").hidden = true;
}

function wireReset() {
  $("#btn-forgot").addEventListener("click", () => {
    $("#forgot-email").value = $("#auth-email").value.trim();
    showAuthPanel("forgot");
  });
  $("#btn-forgot-back").addEventListener("click", () => showAuthPanel("auth"));

  $("#forgot-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const ok = $("#forgot-ok"), err = $("#forgot-error");
    ok.hidden = true; err.hidden = true;
    try {
      const r = await api("/api/auth/forgot", { email: $("#forgot-email").value.trim() });

      ok.textContent = r.mail === "resend"
        ? "If that email has an account, a reset link is on its way."
        : "If that email has an account, a reset link was generated. Mail is not configured on this deployment, so it was written to the server log.";
      ok.hidden = false;
    } catch (e2) { err.textContent = e2.message; err.hidden = false; }
  });

  $("#reset-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = $("#reset-error");
    err.hidden = true;
    try {
      const r = await api("/api/auth/reset", {
        token: State.resetToken, password: $("#reset-password").value });
      State.user = r.user;
      history.replaceState({}, "", "/");
      await startApp();
      toast("password updated, you are signed in");
    } catch (e2) { err.textContent = e2.message; err.hidden = false; }
  });
}

function renderMe() {
  const card = $("#me-card");
  if (!State.user) { card.hidden = true; return; }
  card.hidden = false;
  const name = State.user.name || State.user.email;
  $("#me-name").textContent = name;
  const ava = $("#me-avatar");
  if (ava) {
    ava.title = name;
    ava.innerHTML = avatarFor(
      { name, learner_id: State.user.learner_id, avatar: State.user.avatar }, 30);
  }
}

function setNav(open) {
  $("#app").classList.toggle("nav-open", open);
  const btn = $("#btn-nav");
  if (btn) btn.setAttribute("aria-expanded", open ? "true" : "false");
}

const VIEWS = ["home", "studio", "group", "career", "history", "settings", "profile"];
function viewFromHash() {
  const v = decodeURIComponent((location.hash || "").replace(/^#\/?/, ""));
  return VIEWS.includes(v) ? v : "";
}
function rememberView(view) {
  if (viewFromHash() === view) return;
  try { history.replaceState(null, "", "#" + view); } catch (e) {  }
}

function switchView(view) {
  setNav(false);

  $("#app").classList.toggle("home-mode", view === "home");
  $$(".nav [data-view]").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  $("#view-home").hidden = view !== "home";
  $("#view-studio").hidden = view !== "studio";
  $("#view-group").hidden = view !== "group";
  $("#view-career").hidden = view !== "career";
  $("#view-profile").hidden = view !== "profile";
  $("#view-history").hidden = view !== "history";
  $("#view-settings").hidden = view !== "settings";
  if (view === "profile") loadProfile().catch((e) => toast("profile error: " + e.message));
  if (view === "history") historyLoad().catch((e) => toast("history error: " + e.message));
  if (view === "settings") settingsLoad().catch((e) => toast("settings error: " + e.message));
  if (view === "career") careerHistoryLoad().catch(() => {});
  if (view === "group") { groupEnterView(); } else { groupStopPolling(); }
  rememberView(view);
}

async function newSession(engine) {
  State.engine = engine;
  State.turns = []; State.turnView = -1; State.sessionCost = 0; State.pendingCost = null;
  const r = await api("/api/session", { engine });
  applyState(r.state);
  $("#transcript").innerHTML = "";
  setEditor("");
  resetChips();
  cancelCorrection();
  $("#orch-body").innerHTML = State.engine === "baseline" ? baselineNote() : inspectorEmpty();
  renderWelcome();
  refreshBeliefs();
  toast(`new ${engine === "studio" ? "studio" : "baseline"} session`);
}

function renderWelcome() {
  const who = State.user && State.user.name ? `, ${esc(State.user.name.split(" ")[0])}` : "";
  $("#transcript").innerHTML = `
    <div class="welcome">
      <h2>Your studio is ready${who}</h2>
      <p>Write your Python in <b>Code &amp; Run</b> and run it, or just ask a question
         below. Six agents observe; the Facilitator decides who (if anyone) should speak
         each turn, watch every decision in the inspector, and challenge anything you
         think is wrong.</p>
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

async function sendMessage(text) {
  if (!text.trim()) return;
  clearWelcome();
  appendLearner(text);
  const correcting = State.correcting;
  cancelCorrection();
  busy(true); showTyping();
  const started = Date.now();
  try {
    const path = correcting
      ? `/api/session/${State.sid}/correct`
      : `/api/session/${State.sid}/message`;
    const r = await api(path, { text });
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
    const r = await api(`/api/session/${State.sid}/run`,
                        { code: $("#code-input").value, react: true, language: $("#lang-select").value });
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
  try { await api(`/api/session/${State.sid}/code`, { code: $("#code-input").value }); } catch {}
}

const minDelay = (started, ms = 620) => sleep(Math.max(0, ms - (Date.now() - started)));

function startCorrection(agent) {
  State.correcting = agent;
  $("#correction-banner").hidden = false;
  $("#correction-agent").textContent = meta(agent).label;
  const input = $("#composer-input");
  input.placeholder = `Tell ${meta(agent).label} what they got wrong…`;
  input.focus();
}
function cancelCorrection() {
  State.correcting = null;
  $("#correction-banner").hidden = true;
  $("#composer-input").placeholder = "Message the studio…";
}

async function applyResponse(resp, opts) {
  const reveals = renderEvents(resp.events || [], opts || {});
  applyState(resp.state);
  for (const rv of reveals) await playReveal(rv);

  if (resp.state && resp.state.pending_approval) renderApprovalCard(resp.state.pending_approval);
  scrollChat();
}

function renderEvents(events, { skipFirstLearner }) {
  const reveals = [];
  let pendingBids = [];
  let skippedLearner = false;
  let beliefCount = 0;

  let pendingHint = null;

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
        pendingHint = p;
        break;
      case "correction":
        appendDivider(`⚡ correction recorded against <b>${esc(meta(p.corrected_agent || "tutor").label)}</b>`);
        break;
      case "challenge_prompted":
        appendNudge(p.text || "");
        break;
      case "hitl_pause":
        if (reveals.length) reveals[reveals.length - 1].pending = p;
        else renderApprovalCard(p);
        break;
      case "hitl_resume":
        resolveApprovalCards();
        appendDivider(`✋ proposal ${p.accepted ? "<b>accepted</b>" : "<b>set aside</b>"}${p.note ? ", “" + esc(p.note) + "”" : ""}`);
        break;
      case "agent_summoned":
        appendDivider(`🖐 you waved <b>${esc(meta(p.agent).label)}</b> over`);
        break;
      case "agent_dismissed":
        appendDivider(`🔇 <b>${esc(meta(p.agent).label)}</b> muted for ${p.turns} turns`);
        break;
      case "fault_localised": {
        const cs = (p.concepts_involved || []).map((c) => c.replace(/_/g, " "));
        const at = p.line ? ` (line ${p.line})` : "";
        appendDivider(cs.length
          ? `🎯 ${esc(p.error_type || "failure")}${at} read as evidence about <b>${esc(cs.join(", "))}</b>`
          : `🎯 ${esc(p.error_type || "failure")}${at} not attributed to any skill`);
        break;
      }
      case "belief_update":
        beliefCount += 1;
        break;
      case "llm_cost":
        State.pendingCost = p;
        break;
      case "bid":
        pendingBids.push(p);
        break;
      case "arbitration_decision": {
        const turn = { decision: p, bids: pendingBids.slice(), bubble: null,
                       cost: State.pendingCost, hint: pendingHint };
        pendingBids = []; State.pendingCost = null; pendingHint = null;
        State.turns.push(turn);
        reveals.push({ turnIndex: State.turns.length - 1 });
        break;
      }
      case "tutor_message": {
        const last = State.turns[State.turns.length - 1];
        const bub = { agent: p.agent || ev.actor, text: p.text, turnIndex: State.turns.length - 1 };
        if (last && reveals.length) reveals[reveals.length - 1].bubble = bub;
        else appendAgent(bub);
        break;
      }
      case "guardrail_trigger":
        appendWarn(`guardrail · ${esc(p.rule)}${p.error ? ", " + esc(p.error) : ""}`);
        break;
      default: break;
    }
  }
  if (beliefCount > 0) {
    appendBeliefPill(beliefCount);
    refreshBeliefs();
  }
  return reveals;
}

async function playReveal(rv) {
  const turn = State.turns[rv.turnIndex];
  const d = turn.decision;
  showInspectorTurn(rv.turnIndex);
  switchTab("orch");

  if ((d.reason || "").startsWith("input_blocked")) return;

  const eligible = d.eligible || [];
  const bidders = (turn.bids || []).filter((b) => b.wants_to_speak).map((b) => b.agent);
  setChips({ bidding: eligible });
  await sleep(720);
  setChips({ spoke: d.winner ? [d.winner] : [], passed: bidders.filter((a) => a !== d.winner), eligible });

  if (rv.bubble) appendAgent(rv.bubble);
  else if (rv.pending) renderApprovalCard(rv.pending);

  scrollChat();
}

function renderApprovalCard(p) {
  if ($(".approval-card:not(.resolved)")) return;
  const m = meta(p.agent || "planner");
  const el = document.createElement("div");
  el.className = "approval-card";
  el.style.setProperty("--agent", colorOf(p.agent || "planner"));
  el.innerHTML = `
    <div class="ap-head">✋ <b>${esc(m.label)}</b> proposes a next step, your call</div>
    <div class="ap-proposal">${bubbleHtml(p.proposal)}</div>
    <div class="ap-actions">
      <button class="primary-btn small" data-ap="1">Sounds good</button>
      <button class="ghost-btn small" data-ap="0">Not now, set it aside</button>
    </div>`;
  $("#transcript").appendChild(el); scrollChat();
  $$("[data-ap]", el).forEach((b) =>
    b.addEventListener("click", () => sendApproval(b.dataset.ap === "1", el)));
}

async function sendApproval(accept, el) {
  el.classList.add("resolved");
  $$("button", el).forEach((b) => (b.disabled = true));
  busy(true); if (accept) showTyping();
  try {
    const r = await api(`/api/session/${State.sid}/approve`, { accept, note: "" });
    hideTyping();
    await applyResponse(r, { skipFirstLearner: false });
  } catch (e) {
    hideTyping(); toast("error: " + e.message);
    el.classList.remove("resolved");
    $$("button", el).forEach((b) => (b.disabled = false));
  } finally { busy(false); }
}

function resolveApprovalCards() {
  $$(".approval-card:not(.resolved)").forEach((el) => {
    el.classList.add("resolved");
    $$("button", el).forEach((b) => (b.disabled = true));
  });
}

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
  const challenge = State.engine === "studio" && State.mutualModelling && agent !== "coordinator"
    ? `<button class="challenge-link" data-agent="${esc(agent)}">⚡ challenge this</button>` : "";
  el.innerHTML = `
    <div class="msg-head">
      <span class="msg-avatar">${esc(m.label[0])}</span>
      <span class="msg-name">${esc(m.label)}</span>
      <span class="msg-sub">· ${esc(m.subtitle || "")}</span>
    </div>
    <div class="bubble">${bubbleHtml(text)}</div>
    <div class="msg-actions">${why}${challenge}${copyMsgButton()}</div>`;
  $("#transcript").appendChild(el);
  wireWhy(el);
  wireSnippetCopy(el, { agent });
  wireMsgCopy(el, text);
  $$(".challenge-link", el).forEach((b) =>
    b.addEventListener("click", () => startCorrection(b.dataset.agent)));
  scrollChat();
}

function appendNudge(text) {
  const el = document.createElement("div");
  el.className = "sys-pill nudge";
  el.innerHTML = `💬 ${esc(text)}`;
  $("#transcript").appendChild(el);
}

function appendDivider(html) { gDividerInto($("#transcript"), html); }

function appendWarn(html) {
  const el = document.createElement("div");
  el.className = "sys-pill warn";
  el.innerHTML = `⚠ ${html}`;
  $("#transcript").appendChild(el);
}

function appendBeliefPill(n) {
  const el = document.createElement("div");
  el.className = "sys-pill belief";
  el.innerHTML = `🧠 ${n} belief${n > 1 ? "s" : ""} updated
    <button class="why-link" id="belief-open">see what changed</button>`;
  $("#transcript").appendChild(el);
  $("#belief-open", el)?.addEventListener("click", () => { switchTab("beliefs"); openDrawer(); });
}

function runVerdict(p) {
  p = p || {};
  if (p.tool === "agentic_tests" || Array.isArray(p.cases)) {
    const cases = p.cases || [];
    const failed = p.failed ?? cases.filter((c) => !c.ok && !c.exhausted_input).length;
    const passed = p.passed ?? cases.filter((c) => c.ok).length;
    const skipped = p.inconclusive ?? cases.filter((c) => c.exhausted_input).length;
    const ok = failed === 0 && passed > 0;
    return {
      suite: true, ok, timed_out: cases.some((c) => c.timed_out),

      head: `${passed}/${cases.length} case${cases.length === 1 ? "" : "s"} passed`
            + (skipped ? `, ${skipped} inconclusive` : ""),
      label: ok ? "passed" : failed ? "failed" : "inconclusive",
      stdout: (cases.find((c) => !c.ok && !c.exhausted_input) || cases[cases.length - 1]
               || {}).stdout || "",
      stderr: (cases.find((c) => !c.ok && !c.exhausted_input) || {}).stderr || "",
    };
  }
  const ok = p.returncode === 0 && !p.timed_out;
  return { suite: false, ok, timed_out: !!p.timed_out,
           head: p.timed_out ? "TIMED OUT" : `exit ${p.returncode}`,
           label: p.timed_out ? "timed out" : ok ? "passed" : "failed",
           stdout: p.stdout || "", stderr: p.stderr || "" };
}

function appendRunCard(p) {
  const v = runVerdict(p);
  const out = (v.stdout || "").trim();
  const err = (v.stderr || "").trim();
  const el = document.createElement("div");
  el.className = "run-card";
  el.innerHTML = `
    <div class="run-card-head">
      <span class="runico">▶</span> <span>${v.suite ? "generated input cases" : "sandbox run"}</span>
      <span class="pf ${v.ok ? "ok" : "fail"}">${v.ok ? "PASS" : "FAIL"}</span>
      <span class="grow"></span><span class="muted">${esc(v.head)}${
        p.duration_s === undefined ? "" : ` · ${p.duration_s}s`}</span>
    </div>
    ${out ? `<pre>${esc(out)}</pre>` : ""}
    ${err ? `<pre class="err">${esc(err)}</pre>` : ""}
    ${!out && !err ? `<pre class="muted">(no output)</pre>` : ""}`;
  $("#transcript").appendChild(el);
}

function wireWhy(scope) {
  $$(".why-link", scope).forEach((b) => {
    if (!b.dataset.turn) return;
    b.addEventListener("click", () => { showInspectorTurn(+b.dataset.turn); switchTab("orch"); openDrawer(); });
  });
}

function renderChips() {
  $("#agent-chips").innerHTML = State.roster.map((a) => `
    <span class="chip" data-agent="${a.name}" style="--agent:${colorOf(a.name)}" title="${esc(a.role)}">
      <span class="dot"></span>${esc(a.label)}
    </span>`).join("");
  $$("#agent-chips .chip").forEach((c) =>
    c.addEventListener("click", (e) => { e.stopPropagation(); openChipMenu(c.dataset.agent, c); }));
}

let chipMenuEl = null;
function closeChipMenu() { if (chipMenuEl) { chipMenuEl.remove(); chipMenuEl = null; } }
document.addEventListener("click", (e) => {
  if (chipMenuEl && !e.target.closest(".chip-menu")) closeChipMenu();
});

function openChipMenu(agent, chip) {
  closeChipMenu();
  if (State.engine !== "studio" || agent === "coordinator") return;
  const m = meta(agent);
  const summonLabel = agent === "solver"
    ? "Request an example (must be earned)" : `Summon ${m.label} now`;
  chipMenuEl = document.createElement("div");
  chipMenuEl.className = "chip-menu";
  chipMenuEl.innerHTML = `
    <button data-act="summon">🖐 ${esc(summonLabel)}</button>
    <button data-act="dismiss">🔇 Mute ${esc(m.label)} for a while</button>`;
  document.body.appendChild(chipMenuEl);
  const r = chip.getBoundingClientRect();
  chipMenuEl.style.left = Math.round(r.left) + "px";
  chipMenuEl.style.top = Math.round(r.bottom + 6) + "px";
  chipMenuEl.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    closeChipMenu();
    if (!btn) return;
    clearWelcome();
    busy(true);
    try {
      if (btn.dataset.act === "summon") {
        showTyping();
        const resp = await api(`/api/session/${State.sid}/summon`, { agent });
        hideTyping();
        await applyResponse(resp, { skipFirstLearner: true });
      } else {
        const resp = await api(`/api/session/${State.sid}/dismiss_agent`, { agent });
        await applyResponse(resp, { skipFirstLearner: false });
      }
    } catch (err) { hideTyping(); toast("error: " + err.message); }
    finally { busy(false); }
  });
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

function inspectorEmpty() {
  return `<div class="inspector-empty"><div class="glass-ico">🔍</div>
    <p>The <b>glass-box</b>. Every turn, each eligible agent submits a bid; the
    Facilitator arbitrates and at most one speaks, or the group stays silent.
    Send a message and watch the decision unfold here.</p></div>`;
}
function baselineNote() {
  return `<div class="baseline-note">
    <p><b>Baseline · Condition A.</b> A single, conventional answer-giving-style tutor.</p>
    <p>There is no bidding or arbitration to inspect, that is exactly the point of the
    control condition. Flip <b>orchestrator on</b> to see the six-agent group decide who speaks.</p></div>`;
}

const PERSONAL_INSPECTOR = {
  body: "#orch-body",
  turns: () => State.turns,
  set: (i) => { State.turnView = i; },
};
const GROUP_INSPECTOR = {
  body: "#g-orch-body",
  turns: () => Group.turns,
  set: (i) => { Group.turnView = i; },
};

function showGroupTurn(idx) { showInspectorTurn(idx, GROUP_INSPECTOR); }

function showInspectorTurn(idx, ctx) {
  ctx = ctx || PERSONAL_INSPECTOR;
  const list = ctx.turns();
  if (idx < 0 || idx >= list.length) return;
  ctx.set(idx);
  const turn = list[idx];
  const d = turn.decision;
  const bidByAgent = {}; (turn.bids || []).forEach((b) => (bidByAgent[b.agent] = b));

  const cands = (d.candidates || []).slice().sort((a, b) => (b.score || 0) - (a.score || 0));
  const total = list.length;

  const eligHtml = (d.eligible || []).map((a) => {
    const b = bidByAgent[a]; const tags = (b && b.tags) ? b.tags : [];
    const hard = tags.includes("hard");
    return `<span class="elig-tag ${hard ? "hard" : ""}">${esc(meta(a).label)}${tags.length ? " · " + tags.join("/") : ""}</span>`;
  }).join("");

  const bids = cands.map((c) => bidCard(c, bidByAgent[c.agent], d)).join("");
  const costHtml = costLine(turn.cost);

  $(ctx.body).innerHTML = `
    <div class="turn-nav">
      <span class="turn-label">Turn ${d.turn ?? idx} · decision</span>
      <div class="nav-mini">
        <button data-step="-1" ${idx <= 0 ? "disabled" : ""}>‹</button>
        <button data-step="1" ${idx >= total - 1 ? "disabled" : ""}>›</button>
      </div>
    </div>
    ${decisionBanner(d)}
    ${hintLine(turn.hint)}
    <div class="elig-row"><span>eligible:</span>${eligHtml || '<span class="muted">none</span>'}</div>
    <div class="bid-list">${bids || '<span class="muted">no bids</span>'}</div>
    ${costHtml}
    ${latencyLine(d.latency_ms)}
    <div class="orch-foot">weights, priority .5 · salience .3 · confidence .2 &nbsp;|&nbsp;
      speak floor ${d.speak_threshold ?? State.threshold} &nbsp;|&nbsp;
      LLM calls this turn: ${d.llm_calls_this_turn ?? 0}</div>`;

  $$(ctx.body + " .nav-mini button").forEach((b) =>
    b.addEventListener("click", () => showInspectorTurn(idx + (+b.dataset.step), ctx)));
  $$(ctx.body + " .draft-toggle").forEach((b) =>
    b.addEventListener("click", () => {
      const body = b.nextElementSibling;
      const open = body.style.display === "block";
      body.style.display = open ? "none" : "block";
      b.textContent = (open ? "▸ " : "▾ ") + b.dataset.label;
    }));
  requestAnimationFrame(() => requestAnimationFrame(() => {
    $$(ctx.body + " .score-fill").forEach((f) => (f.style.width = f.dataset.w + "%"));
    $$(ctx.body + " .bd-bar span").forEach((f) => (f.style.width = f.dataset.w + "%"));
  }));
}

function hintLine(h) {
  if (!h) return "";
  const to = Number(h.to_level) || 0;
  const rung = (RUNGS[to] || [])[1] || "";
  const who = h.learner ? `<b>${esc(h.learner)}</b> asked for a hint` : "hint requested";
  const topped = to >= 4
    ? ` <span class="muted">· top rung, the Solver may give the direct answer</span>` : "";
  return `<div class="hint-line" title="trace event: hint_escalated">
    💡 ${who} · ladder <b>${h.from_level ?? 0} → ${to}</b>
    <span class="muted">(${esc(rung)})</span>${topped}
  </div>`;
}

const secs = (ms) => (Math.max(0, Number(ms) || 0) / 1000).toFixed(ms >= 9950 ? 0 : 1) + "s";

const showLatency = () => !(State.prefs && State.prefs.show_latency === false);
function latencyLine(lat) {
  if (!showLatency()) return "";
  if (!lat || !lat.total) return "";
  return `<div class="latency-line" title="Wall-clock time for this turn's decision (excludes any human-approval wait)">
    ⏱ turn <b>${secs(lat.total)}</b> · model ${secs(lat.bid)} · orchestration ${secs(lat.overhead)}
  </div>`;
}

function costLine(cost) {
  if (State.prefs && State.prefs.show_cost === false) return "";
  if (!cost) return "";
  const calls = (cost.calls || []).map((c) =>
    `${esc(c.purpose)} [${(c.agents || []).map(esc).join(", ")}] · ${c.input_tokens}in/${c.output_tokens}out → ${usd(c.cost_usd)}`
  ).join("<br>");
  const sess = cost.session || {};
  return `<div class="cost-line" title="Priced from real token usage; full ledger in data/costs/<session>.json">
    <span>💸 this turn <b class="c-big">${usd(cost.turn_cost_usd)}</b></span>
    <span>session <b class="c-big">${usd(sess.cost_usd)}</b> (${sess.calls ?? "?"} calls)</span>
    <span class="grow"></span>
    <span class="muted">${calls}</span>
  </div>`;
}

function decisionBanner(d) {
  const win = d.winner;
  const color = win ? colorOf(win) : "var(--ink-faint)";
  let head, body;
  if (win) {
    head = `<span class="crown">👑</span> ${esc(meta(win).label)} speaks`;
    body = explainWin(d);
  } else {
    head = `🤫 no agent cleared the floor`;
    body = explainSilence(d);
  }
  return `<div class="decision-banner ${win ? "" : "silence"}" style="--agent:${color}">
    <div class="db-head">${head}</div><div>${body}</div></div>`;
}
function explainWin(d) {
  const w = (d.candidates || []).find((c) => c.agent === d.winner);
  const sc = w ? (w.score ?? 0).toFixed(2) : "?";
  if (w && w.reason === "ungrounded_demoted")
    return `Won on a demoted score (${sc}), it spoke but lacked fresh run evidence, so its score was halved before winning.`;
  if (d.reason === "selected" && w && w.score < (d.speak_threshold ?? 0.45))
    return `Spoke despite a low score (${sc}), it was the only candidate for a <b>hard event</b> (a real failing run or turn 1), and the learner is always answered when one is owed.`;
  return `Highest weighted score (<b>${sc}</b>) above the ${d.speak_threshold ?? 0.45} speak floor.`;
}
function explainSilence(d) {
  if ((d.reason || "").startsWith("input_blocked"))
    return `An input rail (<b>${esc(d.reason.split(":")[1] || "rail")}</b>) blocked this message before any agent saw it, zero LLM calls this turn; the Facilitator answered with a fixed redirect instead.`;
  switch (d.reason) {
    case "below_speak_floor": return `Every bid fell below the ${d.speak_threshold ?? 0.45} speak floor, so the group stayed silent, a first-class, logged outcome, not a non-event.`;
    case "no_live_candidates": return `No agent wanted to speak (all abstained or were dropped).`;
    case "no_eligible_agents": return `No agent was eligible this turn, nothing was triggered.`;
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
    <div class="bid-reason"><b>${esc(c.reason || "")}</b>${bid && bid.rationale ? ", " + esc(bid.rationale) : ""}</div>
    ${draft}
  </div>`;
}
function bdBar(label, raw, pct, weight) {
  const shown = label === "priority" ? raw : Number(raw).toFixed(2);
  return `<div class="bd"><div class="bd-label"><span>${label} <span class="muted">×${weight}</span></span><span>${shown}</span></div>
    <div class="bd-bar"><span data-w="${pct}"></span></div></div>`;
}

async function refreshBeliefs() {
  if (!State.sid || State.engine !== "studio") {
    $("#beliefs-body").innerHTML = `<div class="inspector-empty"><div class="glass-ico">🧠</div>
      <p>Beliefs live in the studio engine, switch the orchestrator <b>on</b>.</p></div>`;
    return;
  }
  try {
    const r = await apiGet(`/api/session/${State.sid}/beliefs`);
    renderBeliefs($("#beliefs-body"), r, { editable: false });
  } catch (e) {  }
}

function skillRows(skills, { editable }) {
  return Object.entries(skills).map(([k, v]) => {
    const pct = Math.round((v.level || 0) * 100);
    if (editable) {
      return `<div class="skill-row">
        <span class="skill-name">${esc(k.replace(/_/g, " "))}</span>
        <input type="range" min="0" max="100" value="${pct}" data-skill="${esc(k)}" />
        <span class="skill-val">${(v.level || 0).toFixed(2)} · c${(v.confidence || 0).toFixed(1)}</span>
      </div>`;
    }
    return `<div class="skill-row">
      <span class="skill-name">${esc(k.replace(/_/g, " "))}</span>
      <div class="skill-track"><div class="skill-fill" style="width:${pct}%"></div></div>
      <span class="skill-val">${(v.level || 0).toFixed(2)} · c${(v.confidence || 0).toFixed(1)}</span>
    </div>`;
  }).join("");
}

function renderBeliefs(root, data, { editable }) {
  if (!data || !data.models) {
    root.innerHTML = `<div class="inspector-empty"><div class="glass-ico">🧠</div><p>No beliefs yet.</p></div>`;
    return;
  }
  if (data.enabled === false) {
    root.innerHTML = `<div class="inspector-empty"><div class="glass-ico">🧪</div>
      <p><b>Mutual modelling is OFF</b> (ablation condition). The studio keeps no beliefs
      about you this session.</p></div>`;
    return;
  }
  const m = data.models;
  const learner = m.ai_model_of_learner;
  const self = m.ai_self_model;
  const ofAI = m.learner_model_of_ai;
  const trustPct = Math.round((m.trust_signal || 0) * 100);

  root.innerHTML = `
    <div class="belief-card">
      <h4>Its model of you (open learner model)</h4>
      ${skillRows(learner.skills, { editable: false })}
      <div class="muted" style="font-size:11.5px;margin-top:8px">
        prefers hint level ${learner.preferred_scaffolding.hint_level} · engagement: ${esc(learner.engagement)}
      </div>
    </div>
    <div class="belief-card">
      <h4>Its model of itself</h4>
      <div class="conf-grid">
        ${Object.entries(self.confidence_by_agent).map(([a, v]) =>
          `<div class="conf-item"><span class="agent-name-ink" style="--agent:${colorOf(a)}">${esc(meta(a).label)}</span><b>${Number(v).toFixed(2)}</b></div>`).join("")}
      </div>
      ${(self.blind_spots || []).slice(-3).map((b) =>
        `<div class="blind-spot"><b>${esc(meta(b.agent).label)}</b> was corrected: “${esc(b.text)}”</div>`).join("")}
    </div>
    <div class="belief-card">
      <h4>Your model of it</h4>
      <div class="trust-meter">
        <span class="muted" style="font-size:12px">perceived reliability</span>
        <div class="skill-track"><div class="skill-fill" style="width:${Math.round((ofAI.perceived_reliability || 0) * 100)}%"></div></div>
        <span class="skill-val">${Number(ofAI.perceived_reliability || 0).toFixed(2)}</span>
      </div>
      <div class="muted" style="font-size:11.5px;margin-top:6px">${ofAI.corrections || 0} correction(s) made</div>
    </div>
    <div class="belief-card">
      <h4>Trust signal</h4>
      <div class="trust-meter">
        <div class="skill-track"><div class="skill-fill" style="width:${trustPct}%"></div></div>
        <span class="skill-val">${Number(m.trust_signal || 0).toFixed(2)}</span>
      </div>
    </div>`;
}

async function loadNarrative() {
  const box = $("#olm-narrative"), note = $("#olm-narrative-note");
  try {
    const r = await apiGet("/api/beliefs");
    const n = r.narrative || {};
    box.value = n.text || "";
    box.dataset.derived = n.derived || "";
    note.textContent = n.edited
      ? "your version, the agents treat this as authoritative"
      : "the studio's own view, edit it to override";
  } catch (e) { note.textContent = "could not load: " + e.message; }
}

async function saveNarrative(text) {
  const note = $("#olm-narrative-note");
  try {
    const r = await api("/api/beliefs/narrative", { text }, "PUT");
    const n = r.narrative || {};
    $("#olm-narrative").value = n.text || "";
    note.textContent = n.edited
      ? "saved, the agents will use your wording from the next turn"
      : "reset, back to the studio's own view";
    toast("learner model updated");
  } catch (e) { note.textContent = "save failed: " + e.message; }
}

async function loadMemory() {
  const host = $("#olm-memory");
  try {
    const r = await apiGet("/api/memory");
    const rows = (r.sessions || []);
    if (!r.enabled) { host.innerHTML = '<p class="muted small-note">Cross-session memory is switched off.</p>'; return; }
    if (!rows.length) { host.innerHTML = '<p class="muted small-note">No past sessions distilled yet.</p>'; return; }

    host.innerHTML = rows.slice().reverse().map((x) => {
      const when = x.started ? String(x.started).slice(0, 10) : "";
      const mode = x.mode ? `<span class="mem-mode">${esc(x.mode)}</span>` : "";
      const facts = x.summary || "(this session had no activity worth remembering)";
      const body = x.recap
        ? `<span>${esc(x.recap)}</span>
           <span class="mem-facts muted">from the trace: ${esc(facts)}</span>`
        : `<span>${esc(facts)}</span>`;
      return `<div class="mem-row">
        <div class="mem-head">${mode}<code>${esc(x.session_id || "")}</code>
          <span class="muted">${esc(when)}</span></div>
        ${body}
      </div>`;
    }).join("");
  } catch (e) {
    host.innerHTML = `<p class="muted small-note">Could not load memory: ${esc(e.message)}</p>`;
  }
}

const LANG_CHOICES = [["python", "Python"], ["java", "Java"], ["c", "C"], ["r", "R"]];
let pfLanguages = [];

function renderLanguageChips() {
  $("#pf-languages").innerHTML = LANG_CHOICES.map(([id, label]) =>
    `<button type="button" class="chip-toggle ${pfLanguages.includes(id) ? "on" : ""}"
             data-lang="${id}" aria-pressed="${pfLanguages.includes(id)}">${esc(label)}</button>`).join("");
}

async function loadProfile() {
  loadNarrative().catch(() => {});
  loadMemory().catch(() => {});
  const r = await apiGet("/api/profile");
  const u = r.user || {};
  $("#pf-name").value = u.name || "";
  $("#pf-goals").value = u.goals || "";
  $("#pf-interests").value = u.interests || "";
  $("#pf-experience").value = u.experience || "beginner";

  try {
    const onb = await apiGet("/api/onboarding");
    pfLanguages = onb.languages || [];
    renderLanguageChips();
    $("#pf-onb-banner").hidden = !!onb.completed;
  } catch (e) { renderLanguageChips(); }
  const flag = $("#olm-flag");
  flag.textContent = r.mutual_modelling ? "live" : "off (ablation)";
  flag.className = "olm-flag " + (r.mutual_modelling ? "on" : "off");

  const models = r.models;
  $("#olm-skills").innerHTML = skillRows(models.ai_model_of_learner.skills, { editable: r.mutual_modelling });
  $$("#olm-skills input[type=range]").forEach((sl) => {
    sl.addEventListener("change", async () => {
      try {
        const rr = await api("/api/profile/skill", { skill: sl.dataset.skill, level: sl.value / 100 }, "PUT");
        toast(`updated ${sl.dataset.skill.replace(/_/g, " ")}, the studio will adapt`);
        $("#olm-skills").innerHTML = skillRows(rr.models.ai_model_of_learner.skills, { editable: true });
        loadProfile().catch(() => {});
      } catch (e) { toast("error: " + e.message); }
    });
  });

  renderBeliefs2(models);
}

function renderBeliefs2(models) {
  const self = models.ai_self_model;
  $("#olm-self").innerHTML = `
    <div class="conf-grid">
      ${Object.entries(self.confidence_by_agent).map(([a, v]) =>
        `<div class="conf-item"><span class="agent-name-ink" style="--agent:${colorOf(a)}">${esc(meta(a).label)}</span><b>${Number(v).toFixed(2)}</b></div>`).join("")}
    </div>
    ${(self.blind_spots || []).slice(-4).map((b) =>
      `<div class="blind-spot"><b>${esc(meta(b.agent).label)}</b>: “${esc(b.text)}”</div>`).join("") || '<p class="muted small-note" style="margin-top:10px">No blind spots recorded, you haven\'t corrected the studio yet.</p>'}`;
  const ofAI = models.learner_model_of_ai;
  const trustPct = Math.round((models.trust_signal || 0) * 100);
  $("#olm-trust").innerHTML = `
    <div class="trust-meter">
      <span class="muted" style="font-size:12px;width:150px">perceived reliability</span>
      <div class="skill-track"><div class="skill-fill" style="width:${Math.round((ofAI.perceived_reliability || 0) * 100)}%"></div></div>
      <span class="skill-val">${Number(ofAI.perceived_reliability || 0).toFixed(2)}</span>
    </div>
    <div class="trust-meter" style="margin-top:8px">
      <span class="muted" style="font-size:12px;width:150px">trust signal</span>
      <div class="skill-track"><div class="skill-fill" style="width:${trustPct}%"></div></div>
      <span class="skill-val">${Number(models.trust_signal || 0).toFixed(2)}</span>
    </div>
    <div class="muted" style="font-size:11.5px;margin-top:10px">${ofAI.corrections || 0} correction(s) across all your sessions.</div>`;
}

async function saveProfile() {
  try {
    await api("/api/profile", {
      name: $("#pf-name").value, goals: $("#pf-goals").value,
      interests: $("#pf-interests").value, experience: $("#pf-experience").value,
    }, "PUT");

    await api("/api/onboarding", { languages: pfLanguages }, "PUT");
    State.user = { ...State.user, name: $("#pf-name").value };
    renderMe();
    const s = $("#pf-saved"); s.hidden = false; setTimeout(() => (s.hidden = true), 2000);
  } catch (e) { toast("error: " + e.message); }
}

const Group = {
  gid: null, cursor: 0, timer: null, idleTimer: null,

  polling: false,
  pendingLat: null, dismissedOffer: null, quiet: false, agentMode: false,

  project: null,

  turns: [], turnView: -1, pendingBids: [], pendingCost: null, pendingHint: null,

  members: [], avatarSig: {}, rosterSig: null,

  correcting: null,
};
const idleMs = () => Math.max(15, Number(State.prefs?.idle_nudge_s) || 60) * 1000;

const myName = () =>
  ((State.user && (State.user.name || (State.user.email || "").split("@")[0])) || "guest").trim();

const myLearnerId = () => (State.user && State.user.learner_id) || null;

function personFor(learnerId, name) {
  if (learnerId) {
    const m = (Group.members || []).find((x) => x.learner_id === learnerId);
    if (m) return m;
    if (learnerId === myLearnerId() && State.user) {
      return { name: name || myName(), learner_id: learnerId, avatar: State.user.avatar || null };
    }
  }
  return { name: name || "member", learner_id: learnerId || null, avatar: null };
}

function avatarSpan(learnerId, name, size) {
  const attr = learnerId ? ` data-avatar-for="${esc(learnerId)}"` : "";
  return `<span class="msg-avatar user"${attr}>${avatarFor(personFor(learnerId, name), size || 26)}</span>`;
}

function switchGroupTab(tab) {
  $$("#g-drawer [data-gtab]").forEach((b) => b.classList.toggle("active", b.dataset.gtab === tab));

  $("#g-pane-project").classList.toggle("active", tab === "project");
  $("#g-pane-plan").classList.toggle("active", tab === "plan");
  $("#g-pane-orch").classList.toggle("active", tab === "orch");
  $("#g-pane-beliefs").classList.toggle("active", tab === "beliefs");
  $("#g-pane-users").classList.toggle("active", tab === "users");
  if (tab === "beliefs") loadGroupBeliefs().catch(() => {});
  if (tab === "plan") loadGroupPlan().catch(() => {});

  if (tab === "users" && typeof window.renderGroupUsers === "function") window.renderGroupUsers();

  expandDrawerIfMini("#group-stage");
}

async function loadGroupBeliefs() {
  const host = $("#g-beliefs-body");
  if (!Group.gid) {
    host.innerHTML = '<p class="muted small-note">Open a project to see its learner models.</p>';
    return;
  }
  try {
    const r = await apiGet(`/api/group/${Group.gid}/beliefs`);
    if (!r.enabled) {
      host.innerHTML = '<p class="muted small-note">Mutual modelling is switched off for this deployment.</p>';
      return;
    }
    const members = r.members || [];
    if (!members.length) {
      host.innerHTML = '<p class="muted small-note">No members in this project yet.</p>';
      return;
    }
    host.innerHTML = members.map(beliefBlockHtml).join("") + `
      <p class="muted small-note">One model per person, never merged. Each is keyed to the
        learner, not to this project, so it follows them into every future group and
        picks up where it left off.</p>`;
  } catch (e) {
    host.innerHTML = `<p class="muted small-note">Could not load beliefs: ${esc(e.message)}</p>`;
  }
}

function beliefUpdatesHtml(b) {
  const n = b.belief_updates || 0;
  const recent = b.belief_updates_recent || [];
  if (!n) {
    return `<span class="belief-updates none" title="Nothing has moved this session yet.
This counter is the number of belief_update events in this group's trace for this person.">
      <b>0</b> belief updates</span>`;
  }

  const rows = recent.slice().reverse().map((u) => {
    const path = String(u.path || "").replace(/^ai_model_of_learner\.skills\./, "")
      .replace(/^ai_self_model\./, "self.").replace(/^learner_model_of_ai\./, "of the AI: ")
      .replace(/\./g, " · ");
    const fmt = (x) => (typeof x === "number" ? x.toFixed(3).replace(/0+$/, "").replace(/\.$/, "")
                                              : x === null || x === undefined ? "-"
                                              : String(JSON.stringify(x)).slice(0, 40));
    return `<div class="bu-row"><code>${esc(path)}</code>
      <span class="bu-move">${esc(fmt(u.before))} → <b>${esc(fmt(u.after))}</b></span>
      <span class="bu-why">${esc(u.reason || "")}</span></div>`;
  }).join("");
  return `<span class="belief-updates" tabindex="0">
      <b>${n}</b> belief update${n === 1 ? "" : "s"}
      <i class="bu-info" aria-hidden="true">ⓘ</i>
      <span class="bu-pop" role="tooltip">
        <span class="bu-pop-head">What moved, and why</span>
        ${rows}
        ${n > recent.length
          ? `<span class="bu-pop-foot">showing the last ${recent.length} of ${n}. The full
               list, with the event that caused each one, is in ⛓ Trace.</span>`
          : `<span class="bu-pop-foot">Each line is one <code>belief_update</code> event,
               linked by <code>caused_by</code> to the run or correction that caused it.</span>`}
      </span>
    </span>`;
}

function showBeliefPop(counter) {
  const pop = counter.querySelector(".bu-pop");
  if (!pop) return;
  pop.classList.add("open");
  pop.style.maxHeight = "";
  const r = counter.getBoundingClientRect();
  const wanted = pop.getBoundingClientRect().height;
  const gap = 6, margin = 10, floor = 160;

  const left = Math.max(margin, Math.min(r.right - pop.offsetWidth,
                                         window.innerWidth - pop.offsetWidth - margin));

  const below = window.innerHeight - margin - (r.bottom + gap);
  const above = r.top - gap - margin;
  const useBelow = wanted <= below || below >= above;
  const room = Math.max(floor, Math.floor(useBelow ? below : above));
  const height = Math.min(wanted, room);
  if (wanted > room) pop.style.maxHeight = `${room}px`;

  pop.style.left = `${Math.round(left)}px`;
  pop.style.top = `${Math.round(useBelow ? r.bottom + gap
                                         : Math.max(margin, r.top - gap - height))}px`;
}

function hideBeliefPop(counter) {
  counter.querySelector(".bu-pop")?.classList.remove("open");
}

function wireBeliefPops() {
  const pane = $("#g-pane-beliefs");
  if (!pane) return;
  const at = (e) => e.target.closest?.(".belief-updates");
  pane.addEventListener("mouseover", (e) => { const c = at(e); if (c) showBeliefPop(c); });
  pane.addEventListener("mouseout", (e) => {
    const c = at(e);
    if (c && !c.contains(e.relatedTarget)) hideBeliefPop(c);
  });
  pane.addEventListener("focusin", (e) => { const c = at(e); if (c) showBeliefPop(c); });
  pane.addEventListener("focusout", (e) => {
    const c = at(e);
    if (c && !c.contains(e.relatedTarget)) hideBeliefPop(c);
  });

  pane.addEventListener("scroll", () => {
    const open = pane.querySelector(".bu-pop.open");
    if (open) showBeliefPop(open.closest(".belief-updates"));
  }, { passive: true });
}

function beliefBlockHtml(b) {
  const m = (b.models || {}).ai_model_of_learner || {};
  const skills = Object.entries(m.skills || {}).map(([k, v]) => {
    const pct = Math.round((v.level || 0) * 100);
    const obs = v.observations || 0;
    const cor = v.corrections || 0;

    const why = [obs ? `${obs} observed run${obs === 1 ? "" : "s"}` : "",
                 cor ? `${cor} challenge${cor === 1 ? "" : "s"}` : ""]
                .filter(Boolean).join(", ") || "no evidence yet, still the default";
    return `<div class="bd-row"><span>${esc(k.replace(/_/g, " "))}</span>
      <span class="bd-bar" title="${esc(why)}">
        <span data-w="${pct}" style="width:${pct}%"></span></span>
      <b>${(v.level || 0).toFixed(2)}</b></div>`;
  }).join("");
  const nar = b.narrative || {};
  const ev = b.evidence || {};

  const bits = [];
  if (ev.runs) bits.push(`${ev.runs} observed run${ev.runs === 1 ? "" : "s"}`);
  if (ev.corrections) bits.push(`${ev.corrections} challenge${ev.corrections === 1 ? "" : "s"} to an agent`);
  if (ev.narrative_edited) bits.push("their own rewrite of this model");
  const provenance = b.cold_start
    ? `<p class="muted small-note belief-cold">New to LearnLoop. Nothing has been
         observed yet, so every number below is the cold-start default, not a judgement.
         It will start moving once they run code or push back on an agent.</p>`
    : `<p class="muted small-note">Built from ${bits.join(" and ") || "evidence in this session"}${
         b.sessions_seen ? `, across ${b.sessions_seen} remembered session${b.sessions_seen === 1 ? "" : "s"}` : ""
       }${b.sessions_seen > 0 ? ", carried in from their earlier projects." : "."}</p>`;
  return `
    <div class="belief-block${b.is_me ? " is-me" : ""}">
      <div class="belief-who">
        <b>${esc(b.name)}</b>
        ${b.is_me ? '<span class="badge small">you</span>' : ""}
        ${b.cold_start ? '<span class="badge small warn">no data yet</span>' : ""}
        <span class="grow"></span>
        ${beliefUpdatesHtml(b)}
      </div>
      ${provenance}
      <div class="belief-narrative"><p>${esc(nar.text || "No view formed yet.")}</p>
        ${nar.edited ? '<p class="muted small-note">Their own wording, which the agents treat as authoritative.</p>' : ""}
      </div>
      <div class="belief-skills">${skills || '<span class="muted">none yet</span>'}</div>
    </div>`;
}

const PlanEdit = { details: null, subgoals: null };

const PLAN_SECTIONS = {
  details: {
    box: "#g-details-edit", state: "#g-details-state",
    reset: "#g-details-reset", save: "#g-details-save",
    read: (p) => p.brief || "",
    body: (v) => ({ details: v }),
  },
  subgoals: {
    box: "#g-subgoals-edit", state: "#g-subgoals-state",
    reset: "#g-subgoals-reset", save: "#g-subgoals-save",
    read: (p) => (p.sub_goals || []).map((g) => g.title).join("\n"),
    body: (v) => ({ sub_goals: v.split("\n").map((s) => s.trim()).filter(Boolean).slice(0, 8) }),
  },
};

function planSectionChrome(key) {
  const c = PLAN_SECTIONS[key];
  const el = $(c.box);
  if (!el) return;
  const dirty = el.value !== (PlanEdit[key] ?? "");
  $(c.reset).hidden = !dirty;
  const state = $(c.state);
  if (!dirty) { state.textContent = ""; state.className = "muted small-note"; }
  else if (!state.textContent) { state.textContent = "unsaved"; }
}

function syncPlanEditor(project) {
  const host = $("#g-plan-edit");
  if (!host) return;
  host.hidden = !project;
  if (!project) return;
  Object.entries(PLAN_SECTIONS).forEach(([key, c]) => {
    const el = $(c.box);
    if (!el) return;
    const wasServer = PlanEdit[key];
    const value = c.read(project);
    const dirty = wasServer !== null && el.value !== wasServer;
    PlanEdit[key] = value;
    if (!dirty) {
      el.value = value;
    } else if (wasServer !== value) {
      $(c.state).textContent = "a teammate changed this, discard to see theirs";
      $(c.state).className = "muted small-note warn-ink";
    }
    planSectionChrome(key);
  });
}

async function savePlanSection(key) {
  if (!Group.gid) return;
  const c = PLAN_SECTIONS[key];
  const btn = $(c.save);
  const label = btn.textContent;
  btn.disabled = true; btn.textContent = "saving…";
  try {
    const r = await api(`/api/group/${Group.gid}/project`, c.body($(c.box).value));

    PlanEdit.details = null; PlanEdit.subgoals = null;
    syncPlanEditor(r.project);
    applyGroupState(r.state);
    toast(r.changed ? `${r.fields.join(" and ")} updated, the studio has it` : "nothing changed");
  } catch (e) { toast("error: " + e.message); }
  finally { btn.disabled = false; btn.textContent = label; }
}

function resetPlanSection(key) {
  const c = PLAN_SECTIONS[key];
  $(c.box).value = PlanEdit[key] ?? "";
  $(c.state).textContent = ""; $(c.state).className = "muted small-note";
  planSectionChrome(key);
}

async function loadGroupPlan() {
  const host = $("#g-plan-body");
  if (!Group.gid) {
    host.innerHTML = '<p class="muted small-note">Open a project to see its plan.</p>';
    return;
  }
  try {
    const r = await apiGet(`/api/group/${Group.gid}/project`);
    const p = r.project;
    Group.project = p || null;
    syncPlanEditor(p);
    if (!p) {
      host.innerHTML = '<p class="muted small-note">This project predates the planner, so it has no plan document.</p>';
      return;
    }
    const PHASE = {
      eliciting:  ["Working out what this is", "The Planner is still asking questions. It will not hand out tasks yet, on purpose: a breakdown built on guesses is worse than none."],
      converging: ["Settling the scope", "The Planner has a picture of the project and is checking it with you before planning any work."],
      agreed:     ["Ready to plan", "The scope is settled. The next time the Planner speaks it will propose who does what."],
      assigned:   ["Work assigned", "Tasks are allocated. The Planner now tracks progress and speaks up if something drifts."],
      revising:   ["Re-planning", "The project changed after work was assigned. The Planner is working out what survives."],
    };
    const [phaseLabel, phaseNote] = PHASE[p.phase] || [p.phase, ""];
    const list = (items, cls) => items.length
      ? `<ul class="plan-list ${cls}">${items.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
      : "";
    const dl = r.days_left;
    const deadline = !r.deadline
      ? '<span class="muted">no deadline set</span>'
      : dl === null ? esc(r.deadline)
      : dl < 0 ? `<b class="bad-ink">${esc(r.deadline)}, ${Math.abs(dl)} day(s) overdue</b>`
      : `<b>${esc(r.deadline)}</b> <span class="muted">(${dl} day(s) left)</span>`;

    const people = (p.participants || []).map((x) => `
      <div class="plan-person">
        <div class="plan-person-head"><b>${esc(x.name)}</b>
          ${x.stated_focus ? `<span class="muted small-note">wants: ${esc(x.stated_focus)}</span>` : ""}</div>
        ${x.stated_skills
          ? `<p class="muted small-note">Can do: ${esc(x.stated_skills)}</p>`
          : '<p class="muted small-note">The Planner has not been told what they can do yet.</p>'}
        ${x.inferred_focus ? `<p class="muted small-note">Planner's read: ${esc(x.inferred_focus)}</p>` : ""}
        ${(x.assignments || []).length
          ? `<ul class="plan-list assign">${x.assignments.map((a) => `
              <li><b>${esc(a.task)}</b>${a.due ? ` <span class="muted">due ${esc(a.due)}</span>` : ""}
                ${a.why ? `<br/><span class="muted small-note">${esc(a.why)}</span>` : ""}</li>`).join("")}</ul>`
          : '<p class="muted small-note">Nothing assigned yet.</p>'}
      </div>`).join("");

    host.innerHTML = `
      <div class="plan-head">
        <div class="plan-phase" data-phase="${esc(p.phase)}">${esc(phaseLabel)}</div>
        <p class="muted small-note">${esc(phaseNote)}</p>
        <p class="small-note">Deadline: ${deadline}</p>
        <p class="muted small-note">${p.discussion_turns} turn(s) of discussion${
          p.revision ? `, re-planned ${p.revision} time(s)` : ""}.</p>
      </div>
      ${p.open_questions.length ? `<h4>The Planner still needs to know</h4>${list(p.open_questions, "ask")}` : ""}
      ${p.agreed_scope.length ? `<h4>Agreed so far</h4>${list(p.agreed_scope, "ok")}` : ""}
      ${p.concerns.length ? `<h4>Where it thinks you are being unrealistic</h4>${list(p.concerns, "warn")}` : ""}
      <h4>Who is doing what</h4>
      ${people || '<p class="muted small-note">Nobody on the roster yet.</p>'}
      ${p.milestones.length ? `<h4>Milestones</h4><ul class="plan-list">${p.milestones.map((m) =>
        `<li>${esc(m.title)}${m.due ? ` <span class="muted">by ${esc(m.due)}</span>` : ""}${
          m.owner ? ` <span class="muted">(${esc(m.owner)})</span>` : ""}</li>`).join("")}</ul>` : ""}`;
  } catch (e) {
    host.innerHTML = `<p class="muted small-note">Could not load the plan: ${esc(e.message)}</p>`;
  }
}

function groupEnterView() {
  groupRefreshMine().catch(() => {});
  if (Group.gid) { groupStartPolling(); resetIdle(); }
}
function groupStartPolling() {
  if (!Group.timer) Group.timer = setInterval(() => groupPoll().catch(() => {}), 2500);
}
function groupStopPolling() {
  clearInterval(Group.timer); Group.timer = null;
  clearTimeout(Group.idleTimer); Group.idleTimer = null;
}

async function groupRefreshMine() {
  const r = await apiGet("/api/group/mine");
  const groups = r.groups || [];

  $("#g-mine").innerHTML = groups.length
    ? groups.map((g) => `<button class="ghost-btn small g-open" data-gid="${esc(g.group_id)}">
        ${esc(g.title)}
        <span class="muted">· ${g.members} member${g.members === 1 ? "" : "s"}${
          g.join_code ? " · code " + esc(g.join_code) : ""}</span>
        ${g.past ? '<span class="g-past">earlier</span>' : ""}
      </button>`).join("")
    : '<p class="muted small-note">No groups yet.</p>';
  $$("#g-mine .g-open").forEach((b) =>
    b.addEventListener("click", () => groupOpenById(b.dataset.gid)));
}

const Lookup = { cache: new Map(), seq: 0 };

async function lookupUsers(q) {
  const key = q.toLowerCase();
  if (Lookup.cache.has(key)) return Lookup.cache.get(key);
  const r = await apiGet(`/api/users/lookup?q=${encodeURIComponent(q)}`);
  const users = r.users || [];

  if (users.length) Lookup.cache.set(key, users);
  return users;
}

function attachUserLookup(input, onPick) {
  if (!input || input.dataset.lookup === "on") return;
  input.dataset.lookup = "on";
  input.setAttribute("autocomplete", "off");
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-expanded", "false");

  const wrap = document.createElement("div");
  wrap.className = "ac-wrap";
  input.parentNode.insertBefore(wrap, input);
  wrap.appendChild(input);
  const list = document.createElement("div");
  list.className = "ac-list";
  list.hidden = true;
  wrap.appendChild(list);

  let items = [], active = -1, timer = null, mine = 0;

  const close = () => {
    list.hidden = true; list.innerHTML = ""; items = []; active = -1;
    input.setAttribute("aria-expanded", "false");
  };
  const paint = () => {
    list.innerHTML = items.map((u, i) => `
      <button type="button" class="ac-item${i === active ? " on" : ""}" data-i="${i}">
        <span class="ac-mark">${esc((u.name || u.email || "?").trim()[0].toUpperCase())}</span>
        <span class="ac-text"><b>${esc(u.name)}</b><span>${esc(u.email)}</span></span>
      </button>`).join("");
    list.hidden = !items.length;
    input.setAttribute("aria-expanded", String(!!items.length));
    $$(".ac-item", list).forEach((b) =>

      b.addEventListener("mousedown", (e) => { e.preventDefault(); take(+b.dataset.i); }));

    if (!list.hidden) {
      const box = input.getBoundingClientRect();
      list.classList.toggle("ac-up",
        box.bottom + list.offsetHeight + 12 > window.innerHeight && box.top > list.offsetHeight);
    }
  };
  const take = (i) => {
    const u = items[i];
    if (!u) return;
    input.value = u.name || u.email;
    close();
    if (onPick) onPick(u);
  };
  const search = async (q) => {
    const seq = ++mine;
    try {
      const users = await lookupUsers(q);
      if (seq !== mine) return;
      items = users; active = users.length ? 0 : -1;
      paint();
    } catch (e) { close(); }
  };

  input.addEventListener("input", () => {
    const q = input.value.trim();
    clearTimeout(timer);
    if (q.length < 2) { close(); return; }
    timer = setTimeout(() => search(q), 160);
  });
  input.addEventListener("keydown", (e) => {
    if (list.hidden || !items.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); active = (active + 1) % items.length; paint(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); active = (active - 1 + items.length) % items.length; paint(); }
    else if (e.key === "Enter") { e.preventDefault(); take(active); }
    else if (e.key === "Escape") { close(); }
  });
  input.addEventListener("blur", () => setTimeout(close, 120));
}

function readPeopleRows() {
  return $$("#g-people-rows .person-row").map((row) => ({
    name: $(".p-name", row).value.trim(),
    email: $(".p-email", row).value.trim(),
    focus: $(".p-focus", row).value.trim(),
  }));
}

function renderPeopleRows() {
  const host = $("#g-people-rows");
  const want = Math.max(1, Math.min(parseInt($("#g-new-people").value, 10) || 1, 12));
  const existing = readPeopleRows();
  const me = (State.user && (State.user.name || State.user.email)) || "You";
  host.innerHTML = Array.from({ length: want }, (_, i) => {
    const v = existing[i] || {};
    const first = i === 0;
    return `
      <div class="person-row" data-i="${i}">
        <div class="person-row-head">
          <span class="person-n">${i + 1}</span>
          <input class="p-name" type="text" placeholder="${first ? esc(me) + " (you)" : "Name"}"
                 value="${esc(v.name || (first ? me : ""))}" />
          <input class="p-email" type="email" placeholder="${first ? "your account email" : "their email"}"
                 value="${esc(v.email || "")}" ${first ? "disabled" : ""} />
        </div>
        <input class="p-focus" type="text" value="${esc(v.focus || "")}"
               placeholder="What will they work on? (optional, the Planner will ask if you leave it blank)" />
      </div>`;
  }).join("");

  $$("#g-people-rows .person-row").forEach((row, i) => {
    if (i === 0) return;
    attachUserLookup($(".p-name", row), (u) => {
      const mail = $(".p-email", row);

      if (mail && !mail.value.trim()) mail.value = u.email;
      mail?.classList.add("is-autofilled");
      $(".p-focus", row)?.focus();
    });
  });
}

async function sendInvite({ email, name = "", focus = "" }, btn) {
  if (!Group.gid) { toast("create the project first"); return false; }
  if (!email || !email.includes("@")) { toast("add their email address first"); return false; }
  const label = btn ? btn.textContent : "";
  if (btn) { btn.disabled = true; btn.textContent = "sending…"; }

  const pendingRow = noteInvite({ email, name, status: "sending" });
  toast(`sending invite to ${email}…`);
  try {
    const r = await api(`/api/group/${Group.gid}/invite`, { email, name, focus });
    if (btn) btn.textContent = "✓ sent";

    const emailed = r.mailer !== "console" && r.sent;
    noteInvite({ email, name, status: emailed ? "sent" : "link",
                 url: r.invite_url }, pendingRow);
    toast(emailed ? `✓ invite sent to ${email}`
                  : `✓ invite created for ${email}. Email is not set up here, copy the link below.`,
          6000);
    if (!emailed) console.log("LearnLoop invite link for " + email + ":", r.invite_url);
    if (r.state) applyGroupState(r.state);
    return true;
  } catch (e) {
    if (btn) { btn.disabled = false; btn.textContent = label; }
    noteInvite({ email, name, status: "failed", error: e.message }, pendingRow);
    toast("invite failed: " + e.message);
    return false;
  }
}

function noteInvite(entry, replacing) {
  const host = $("#g-invite-sent");
  if (!host) return null;
  const who = entry.name ? `${entry.name} (${entry.email})` : entry.email;
  const row = document.createElement("div");
  row.className = "invite-sent-row is-" + entry.status;
  const body = {
    sending: `<span class="inv-ico">⏳</span><div><b>Sending to ${esc(who)}…</b></div>`,
    sent: `<span class="inv-ico ok">✓</span><div><b>Invite sent to ${esc(who)}</b>
             <span class="muted small-note">Emailed just now. They join by opening the link.</span></div>`,
    link: `<span class="inv-ico ok">✓</span><div><b>Invite created for ${esc(who)}</b>
             <span class="muted small-note">Email is not configured on this server, so send
             them this link yourself:</span>
             <input class="inv-link" type="text" readonly value="${esc(entry.url || "")}" />
             <button type="button" class="ghost-btn small inv-copy">Copy link</button></div>`,
    failed: `<span class="inv-ico bad">✕</span><div><b>Invite to ${esc(who)} failed</b>
             <span class="muted small-note">${esc(entry.error || "unknown error")}</span></div>`,
  }[entry.status] || "";
  row.innerHTML = body;
  const copy = $(".inv-copy", row);
  if (copy) copy.addEventListener("click", () => {
    const f = $(".inv-link", row);
    f.select();
    navigator.clipboard?.writeText(f.value).then(() => toast("link copied"),
                                                 () => toast("press Ctrl+C to copy"));
  });
  if (replacing && replacing.parentNode === host) host.replaceChild(row, replacing);
  else host.prepend(row);
  return row;
}

async function groupCreate() {
  const title = $("#g-new-title").value.trim();
  if (!title) { toast("give the project a title"); return; }
  const people = readPeopleRows().filter((p) => p.name || p.email);
  const btn = $("#g-btn-create");
  const label = btn.textContent;
  btn.disabled = true; btn.textContent = "creating…";
  try {
    const r = await api("/api/group", {
      title,
      details: $("#g-new-details").value.trim(),
      language: $("#g-new-lang").value,
      deadline: $("#g-new-deadline").value || "",
      expected_people: Math.max(1, parseInt($("#g-new-people").value, 10) || 1),
      participants: people,

    });
    groupOpen(r.state);

    const sent = r.invites || [];
    sent.forEach((inv) => noteInvite({
      email: inv.email,
      status: inv.sent ? "sent" : "link",
      url: inv.invite_url,
    }));
    const emailed = sent.filter((i) => i.sent).length;
    toast(sent.length
      ? (emailed === sent.length
         ? `project created and ${emailed} invite${emailed === 1 ? "" : "s"} emailed. Code ${r.state.join_code}.`
         : `project created, code ${r.state.join_code}. Email is not set up here, so copy the links from the Users tab.`)
      : `project created, share code ${r.state.join_code}`, 6000);
  } catch (e) { toast("error: " + e.message); }
  finally { btn.disabled = false; btn.textContent = label; }
}

const Notif = { items: [], timer: null };

async function refreshNotifications() {
  try {
    const r = await apiGet("/api/notifications");
    Notif.items = r.notifications || [];
    const badge = $("#notif-badge");
    const n = r.unread || 0;
    badge.textContent = n > 9 ? "9+" : String(n);
    badge.hidden = n === 0;
    $("#btn-notif").setAttribute("aria-label",
      n ? `Notifications, ${n} unread` : "Notifications");
    renderNotifications();
  } catch (e) {  }
}

function renderNotifications() {
  const host = $("#notif-list");
  if (!Notif.items.length) {
    host.innerHTML = '<p class="muted small-note">Nothing yet. Invitations to group projects show up here.</p>';
    return;
  }
  host.innerHTML = Notif.items.map((n) => `
    <div class="notif-row${n.read ? "" : " unread"}">
      <div class="notif-text"><b>${esc(n.title)}</b>
        ${n.body ? `<span class="muted small-note">${esc(n.body)}</span>` : ""}</div>
      ${n.token && !n.read
        ? `<button class="primary-btn small notif-accept" data-token="${esc(n.token)}">Join</button>`
        : ""}
    </div>`).join("");
  $$("#notif-list .notif-accept").forEach((b) =>
    b.addEventListener("click", () => acceptInvite(b.dataset.token)));
}

async function acceptInvite(token) {
  if (!token) return;
  try {
    const r = await api("/api/group/invite/accept", { token });
    toast(`joined ${r.title || "the project"}`);
    $("#notif-pop").hidden = true;
    switchView("group");
    await groupOpenById(r.group_id);
    await refreshNotifications();
  } catch (e) {
    toast("could not join: " + e.message);
  }
}

const PENDING_INVITE = "ll_pending_invite";

function takePendingInvite() {
  const m = /^#join=([A-Za-z0-9_-]+)$/.exec(location.hash || "");
  let token = m ? m[1] : "";
  if (token) {
    history.replaceState(null, "", location.pathname + location.search);
    try { localStorage.setItem(PENDING_INVITE, token); } catch (e) {  }
  } else {
    try { token = localStorage.getItem(PENDING_INVITE) || ""; } catch (e) { token = ""; }
  }
  return token;
}

function clearPendingInvite() {
  try { localStorage.removeItem(PENDING_INVITE); } catch (e) {  }
}

async function groupJoin() {
  const code = $("#g-join-code").value.trim().toUpperCase();
  if (!code) return;
  try {
    const r = await api("/api/group/join", { code });
    groupOpen(r.state);
  } catch (e) { toast("error: " + e.message); }
}

function groupResetTurns() {
  Group.turns = []; Group.turnView = -1;
  Group.pendingBids = []; Group.pendingCost = null; Group.pendingHint = null;
}

async function groupOpenById(gid) {
  try {
    const r = await apiGet(`/api/group/${gid}/events?after=0`);
    Group.gid = gid; Group.cursor = 0;
    groupResetStage();

    (r.events || []).forEach(renderGroupEvent);
    Group.cursor = r.total || 0;
    groupShowStage(r.state);
    switchView("group");
  } catch (e) { toast("error: " + e.message); }
}

function groupOpen(state) {
  Group.gid = state.group_id; Group.cursor = 0;
  groupResetStage();
  groupShowStage(state);
  groupPoll().catch(() => {});
}

function groupShowStage(state) {
  if (!Group.turns.length) $("#g-orch-body").innerHTML = inspectorEmpty();
  $("#group-setup").hidden = true;
  $("#group-stage").hidden = false;
  $("#g-btn-trace").hidden = false;
  $("#g-export-menu").hidden = false;
  applyGroupState(state);
  groupStartPolling();
  resetIdle();
}

function groupLeaveView() {
  groupStopPolling();
  Group.gid = null;
  $("#group-stage").hidden = true;
  $("#group-setup").hidden = false;
  $("#g-btn-trace").hidden = true;
  $("#g-code-badge").hidden = true;
  $("#g-export-menu").hidden = true;
  $("#g-export-pop").hidden = true;
  $("#trace-modal").hidden = true;
  $("#g-title").textContent = "Group chat";
  $("#g-subtitle").textContent = "A project chat with your teammates, the agents stay quiet unless invited.";
  groupRefreshMine().catch(() => {});
}

function groupResetStage() {
  $("#g-code").value = "";
  $("#g-lang").value = "python";
  $("#g-editor-filename").textContent = "shared.py";
  groupClearConsole();
  $("#g-transcript").innerHTML = "";
  $("#g-bubble-slot").innerHTML = "";
  groupResetTurns();
  $("#g-orch-body").innerHTML = inspectorEmpty();
  Group.members = []; Group.rosterSig = null; Group.avatarSig = {};
  Group.pendingLat = null; Group.agentMode = false;
  Group.dismissedOffer = null; Group.quiet = false;
  cancelGroupCorrection();
  const sg = $("#g-subgoals");
  if (sg) { sg.innerHTML = ""; sg.hidden = true; delete sg.dataset.sig; }

  Group.project = null;
  PlanEdit.details = null; PlanEdit.subgoals = null;
  ["#g-details-edit", "#g-subgoals-edit"].forEach((id) => { const el = $(id); if (el) el.value = ""; });
  ["#g-details-state", "#g-subgoals-state"].forEach((id) => {
    const el = $(id); if (el) { el.textContent = ""; el.className = "muted small-note"; } });
  ["#g-details-reset", "#g-subgoals-reset"].forEach((id) => { const el = $(id); if (el) el.hidden = true; });
  const planEdit = $("#g-plan-edit");
  if (planEdit) planEdit.hidden = true;

  const sentHost = $("#g-invite-sent");
  if (sentHost) sentHost.innerHTML = "";

  if (typeof window.resetGroupUsersCache === "function") window.resetGroupUsersCache();
}

function groupClearConsole() {
  $("#g-console-body").textContent = "-";
  const st = $("#g-console-status");
  st.textContent = "no run yet";
  st.className = "console-status muted";
}

function groupResetCreateForm() {
  $("#g-new-title").value = "";
  $("#g-new-details").value = "";
  $("#g-new-lang").value = "python";
  $("#g-join-code").value = "";

  $("#g-new-deadline").value = "";
  $("#g-new-people").value = "1";
  renderPeopleRows();
}

async function groupPoll() {
  if (!Group.gid || Group.polling) return;
  Group.polling = true;
  const gid = Group.gid;
  const from = Group.cursor;
  try {
    const r = await apiGet(`/api/group/${gid}/events?after=${from}`);

    if (Group.gid !== gid || Group.cursor !== from) return;
    const evs = r.events || [];
    if (evs.length) {
      evs.forEach(renderGroupEvent);
      Group.cursor = Math.max(Group.cursor, r.total);
      resetIdle();
      gScroll();

      if (evs.some((e) => e.type === "belief_update" || e.type === "correction")
          && $("#g-pane-beliefs").classList.contains("active")) {
        loadGroupBeliefs().catch(() => {});
      }
    }
    applyGroupState(r.state);
  } finally {
    Group.polling = false;
  }
}

function gSyncAvatars(members) {
  const people = members.slice();
  const mine = myLearnerId();
  if (mine && State.user && !people.some((m) => m.learner_id === mine)) {
    people.push({ name: myName(), learner_id: mine, avatar: State.user.avatar || null });
  }
  people.forEach((m) => {
    const sig = JSON.stringify(m.avatar || null);
    if (Group.avatarSig[m.learner_id] === sig) return;
    Group.avatarSig[m.learner_id] = sig;
    $$(`[data-avatar-for="${CSS.escape(m.learner_id)}"]`).forEach((el) => {
      el.innerHTML = avatarFor(m, +el.dataset.avatarSize || 26);
    });
  });
}

function avatarChangedLocally(desc) {
  const lid = myLearnerId();
  if (lid) {
    const m = (Group.members || []).find((x) => x.learner_id === lid);
    if (m) m.avatar = desc;
    delete Group.avatarSig[lid];
    Group.rosterSig = null;
    gSyncAvatars(Group.members || []);
  }
  renderMe();
}

function applyGroupState(s) {
  if (!s) return;
  $("#g-title").textContent = s.title || "Group chat";
  const members = s.members || [];
  Group.members = members;
  Group.agentMode = !!s.agent_mode;

  const due = s.days_left === null || s.days_left === undefined ? ""
    : s.days_left < 0 ? ` · ⚠ ${Math.abs(s.days_left)}d overdue`
    : s.days_left === 0 ? " · due today"
    : ` · ${s.days_left}d to deadline`;
  $("#g-subtitle").textContent = (Group.agentMode
    ? `${members.length} member${members.length === 1 ? "" : "s"} · 🤖 agent mode, agents reply to every message`
    : `${members.length} member${members.length === 1 ? "" : "s"} · 6 agents on standby · invite with /learnloop`) + due;

  renderSubGoals(s.sub_goals);
  Group.project = s.project || Group.project;
  syncPlanEditor(s.project);
  if ($("#g-pane-plan").classList.contains("active")) loadGroupPlan().catch(() => {});
  const modeBtn = $("#g-btn-mode");
  if (modeBtn) {
    modeBtn.hidden = false;
    modeBtn.textContent = Group.agentMode ? "🤖 Agent mode" : "💬 Chat mode";
    modeBtn.title = Group.agentMode
      ? "Agents reply to every message, click for chat mode (invite-only)"
      : "Agents wait to be invited, click for agent mode (they reply to every message)";
    modeBtn.classList.toggle("mode-on", Group.agentMode);
  }
  const note = $("#g-note");
  if (note) note.innerHTML = Group.agentMode
    ? "🤖 Agent mode: every message goes to the studio. <code>/hint</code> climbs the hint ladder."
    : "Agents never interrupt. <code>/learnloop &lt;question&gt;</code> invites them, <code>/hint</code> asks for a hint, or click the bubble when one raises its hand.";
  const badge = $("#g-code-badge");
  badge.hidden = false; badge.textContent = `code ${s.join_code}`;

  gSyncAvatars(members);
  const lang = $("#g-lang");
  if (lang && s.language && document.activeElement !== lang) lang.value = s.language;
  const gfile = $("#g-editor-filename");
  if (gfile) gfile.textContent = (LANG_FILE[s.language] || "solution.py").replace(/^solution/, "shared");
  const ta = $("#g-code");
  if (document.activeElement !== ta && typeof s.code === "string") ta.value = s.code;

  if (s.last_run) {
    const v = consoleVerdict(s.last_run, s.test_report);
    $("#g-console-status").textContent = v.label + (v.note ? ` · ${v.note}` : "");
    $("#g-console-status").className = "console-status " + (v.ok ? "ok" : "fail");
    const out = (s.last_run.stdout || "").trim(), err = (s.last_run.stderr || "").trim();
    $("#g-console-body").textContent = [out, err].filter(Boolean).join("\n") || "(no output)";
  } else {
    groupClearConsole();
  }

  renderHintPips("#g-hint-rungs", s.hint_level || 0);
  renderOfferBubble(s.pending_offer);
}

function gScroll() { const t = $("#g-transcript"); t.scrollTop = t.scrollHeight; }

function gDivider(html) { gDividerInto($("#g-transcript"), html); }

function gLearner(name, text, learnerId) {
  const mine = learnerId ? learnerId === myLearnerId() : name === myName();
  const el = document.createElement("div");
  el.className = "msg " + (mine ? "learner" : "peer");
  el.innerHTML = `<div class="msg-head">${avatarSpan(learnerId, name, 26)}
      <span class="msg-name">${mine ? "You" : esc(name)}</span></div>
    <div class="bubble">${esc(text)}</div>`;
  $("#g-transcript").appendChild(el);
}

function gAgent(agent, text) {
  const m = meta(agent);
  const lat = Group.pendingLat; Group.pendingLat = null;
  const el = document.createElement("div");
  el.className = "msg agent";
  el.style.setProperty("--agent", colorOf(agent));

  const challenge = agent !== "coordinator"
    ? `<button class="challenge-link" data-agent="${esc(agent)}">⚡ challenge this</button>` : "";
  el.innerHTML = `
    <div class="msg-head">
      <span class="msg-avatar">${esc(m.label[0])}</span>
      <span class="msg-name">${esc(m.label)}</span>
      <span class="msg-sub">· ${esc(m.subtitle || "")}${lat && showLatency() ? ` · ⏱ ${secs(lat.total)}` : ""}</span>
    </div>
    <div class="bubble">${bubbleHtml(text)}</div>
    <div class="msg-actions">${challenge}${copyMsgButton()}</div>`;
  $("#g-transcript").appendChild(el);
  wireSnippetCopy(el, { agent });
  wireMsgCopy(el, text);
  $$(".challenge-link", el).forEach((b) =>
    b.addEventListener("click", () => startGroupCorrection(b.dataset.agent)));
}

function renderSubGoals(list) {
  const host = $("#g-subgoals");
  if (!host) return;
  const goals = list || [];
  host.hidden = goals.length === 0;
  if (!goals.length) { host.innerHTML = ""; return; }

  const sig = JSON.stringify(goals);
  if (host.dataset.sig === sig) return;
  host.dataset.sig = sig;
  const me = myName();
  const mine = goals.filter((g) => g.owner === me).length;
  const taken = goals.filter((g) => g.owner).length;
  host.innerHTML = `
    <div class="subgoals-head">
      <b>Sub-goals</b>
      <span class="muted small-note">${taken} of ${goals.length} taken${
        mine ? `, ${mine} yours` : ", none yours"}</span>
    </div>
    ${goals.map((g) => {
      const isMine = g.owner === me;
      const suggested = !g.owner && g.proposed_owner;
      return `
      <div class="subgoal ${g.owner ? "is-taken" : ""} ${isMine ? "is-mine" : ""}" data-id="${esc(g.id)}">
        <div class="subgoal-main">
          <b>${esc(g.id)}. ${esc(g.title)}</b>
          ${g.owner
            ? `<span class="subgoal-owner">${isMine ? "yours" : esc(g.owner)}</span>`
            : suggested
              ? `<span class="muted small-note">Planner suggests <b>${esc(g.proposed_owner)}</b>${
                  g.proposed_why ? ": " + esc(g.proposed_why) : ""}</span>`
              : `<span class="muted small-note">nobody has taken this</span>`}
        </div>
        <div class="subgoal-actions">
          ${g.owner
            ? (isMine ? `<select class="subgoal-status">
                  <option value="todo"${g.status === "todo" ? " selected" : ""}>to do</option>
                  <option value="doing"${g.status === "doing" ? " selected" : ""}>doing</option>
                  <option value="done"${g.status === "done" ? " selected" : ""}>done</option>
                </select>
                <button class="ghost-btn small subgoal-release">release</button>`
                     : `<span class="muted small-note">${esc(g.status)}</span>`)
            : `<button class="primary-btn small subgoal-take">I'll take it</button>`}
        </div>
      </div>`;
    }).join("")}`;
  $$(".subgoal", host).forEach((row) => {
    const id = row.dataset.id;
    $(".subgoal-take", row)?.addEventListener("click", () => subGoalPost({ id }));
    $(".subgoal-release", row)?.addEventListener("click", () => subGoalPost({ id, owner: "" }));
    $(".subgoal-status", row)?.addEventListener("change", (e) =>
      subGoalPost({ id, status: e.target.value }));
  });
}

async function subGoalPost(body) {
  if (!Group.gid) return;
  try {
    const r = await api(`/api/group/${Group.gid}/subgoal`, body);
    if (r.state) applyGroupState(r.state);
  } catch (e) { toast("error: " + e.message); }
}

const G_INPUT_PLACEHOLDER = "Message your group, start with /learnloop to call the agents";

function startGroupCorrection(agent) {
  Group.correcting = agent;
  const banner = $("#g-correction-banner");
  if (banner) { banner.hidden = false; $("#g-correction-agent").textContent = meta(agent).label; }
  const input = $("#g-input");
  input.placeholder = `Tell ${meta(agent).label} what they got wrong…`;
  input.focus();
}

function cancelGroupCorrection() {
  Group.correcting = null;
  const banner = $("#g-correction-banner");
  if (banner) banner.hidden = true;
  const input = $("#g-input");
  if (input) input.placeholder = G_INPUT_PLACEHOLDER;
}

function renderGroupEvent(ev) {
  const p = ev.payload || {};
  switch (ev.type) {
    case "learner_message":

      if (!p.hidden) gLearner(p.learner || "learner", p.text || "", p.learner_id || null);
      break;
    case "tutor_message": gAgent(p.agent || ev.actor, p.text || ""); break;
    case "member_joined":
      gDivider(`${avatarSpan(p.learner_id, p.name, 20)} <b>${esc(p.name)}</b> joined the group`);
      break;

    case "task_loaded":
      gDivider(p.revised
        ? `📝 <b>${esc(p.learner || "someone")}</b> updated the project details, every agent has the new brief`
        : `📌 project: <b>${esc(p.title)}</b>`);
      break;
    case "code_updated":
      gDivider(`✎ <b>${esc(p.learner || "someone")}</b> updated the shared code`);
      break;
    case "group_mode_changed":
      gDivider(p.agent_mode
        ? `🤖 <b>${esc(p.learner || "someone")}</b> switched to <b>agent mode</b>, agents reply to every message`
        : `💬 <b>${esc(p.learner || "someone")}</b> switched to <b>chat mode</b>, agents wait to be invited`);
      break;
    case "tool_result": {
      const v = runVerdict(p);
      gDivider(`▶ run finished, <b>${v.label}</b>${
        v.suite ? ` <span class="muted">(${esc(v.head)})</span>` : ""}`);
      break;
    }
    case "agent_offer": gDivider("🖐 an agent raised its hand"); break;

    case "correction":
      gDivider(`⚡ <b>${esc(p.learner || "someone")}</b> challenged the
        <b>${esc(meta(p.corrected_agent || "tutor").label)}</b>${
        p.route === "keyword" ? ' <span class="muted">(detected from what they typed)</span>' : ""}`);
      break;

    case "sub_goal_proposed":
      if (p.source === "planner" && p.owner)
        gDivider(`🧩 the Planner suggests <b>${esc(p.owner)}</b> takes
          <b>${esc(p.sub_goal)}</b>, ${esc(p.title || "")}`);

      else if (p.source === "learner")
        gDivider(`🧩 <b>${esc(p.learner || "someone")}</b> updated the sub-goals
          <span class="muted">(${(p.sub_goals || []).length} now on the board)</span>`);
      break;
    case "sub_goal_assigned":
      gDivider(p.owner
        ? `🧩 <b>${esc(p.owner)}</b> took <b>${esc(p.sub_goal)}</b>, ${esc(p.title || "")}`
        : `🧩 <b>${esc(p.by || "someone")}</b> released <b>${esc(p.sub_goal)}</b>`);
      break;

    case "hint_escalated":
      gDivider(`💡 <b>${esc(p.learner || "someone")}</b> asked for a hint,
        ladder ${p.from_level} → <b>${p.to_level}</b>`);
      Group.pendingHint = p;
      break;
    case "bid":

      Group.pendingBids.push(p);
      break;
    case "llm_cost": Group.pendingCost = p; break;
    case "arbitration_decision":
      Group.turns.push({ decision: p, bids: Group.pendingBids.slice(),
                         cost: Group.pendingCost, hint: Group.pendingHint });
      Group.pendingBids = []; Group.pendingCost = null; Group.pendingHint = null;
      showGroupTurn(Group.turns.length - 1);

      if (p.winner) Group.pendingLat = p.latency_ms || null;
      break;
    case "challenge_prompted": {
      const el = document.createElement("div");
      el.className = "sys-pill nudge";
      el.innerHTML = `💬 ${esc(p.text || "")}`;
      $("#g-transcript").appendChild(el);
      break;
    }
    case "guardrail_trigger": {
      const el = document.createElement("div");
      el.className = "sys-pill warn";
      el.innerHTML = `⚠ guardrail · ${esc(p.rule || "")}${p.error ? ", " + esc(p.error) : ""}`;
      $("#g-transcript").appendChild(el);
      break;
    }
    default: break;
  }
}

function renderOfferBubble(offer) {
  const slot = $("#g-bubble-slot");
  if (!offer || !(offer.agents || []).length) {
    if (!Group.quiet) slot.innerHTML = "";
    Group.dismissedOffer = offer ? Group.dismissedOffer : null;
    return;
  }
  const key = JSON.stringify(offer.agents);
  if (Group.dismissedOffer === key || slot.querySelector(".offer-bubble")) return;
  Group.quiet = false;
  const names = offer.agents.map((a) => meta(a).label).join(", ");

  slot.innerHTML = `
    <div class="offer-bubble ask-bubble">
      <svg class="loopy loopy-float" width="50" height="53" viewBox="0 0 200 210" aria-hidden="true"><use href="#loopy"/></svg>
      <div class="ask-copy">
        <b>Can I speak?</b>
        <p>${esc(names)} ${offer.agents.length > 1 ? "have" : "has"} something to say about that.</p>
      </div>
      <div class="ask-actions">
        <button class="ghost-btn small" id="g-offer-no">Not now</button>
        <button class="primary-btn small" id="g-offer-yes">Go ahead</button>
      </div>
    </div>`;
  $("#g-offer-yes").addEventListener("click", async () => {
    slot.innerHTML = "";
    showThinking("#g-transcript");
    try { await api(`/api/group/${Group.gid}/contribute`, {}); await groupPoll(); }
    catch (e) { toast("error: " + e.message); }
    finally { hideThinking("#g-transcript"); }
  });
  $("#g-offer-no").addEventListener("click", () => {
    Group.dismissedOffer = key; slot.innerHTML = "";
  });
}

function resetIdle() {
  clearTimeout(Group.idleTimer);
  if (Group.quiet) { $("#g-bubble-slot").innerHTML = ""; Group.quiet = false; }
  if (Group.gid && !$("#view-group").hidden)
    Group.idleTimer = setTimeout(showQuietBubble, idleMs());
}

function showQuietBubble() {
  const slot = $("#g-bubble-slot");
  if (slot.querySelector(".offer-bubble")) return;
  Group.quiet = true;

  slot.innerHTML = `
    <div class="offer-bubble ask-bubble quiet">
      <svg class="loopy loopy-float" width="50" height="53" viewBox="0 0 200 210" aria-hidden="true"><use href="#loopy"/></svg>
      <div class="ask-copy">
        <b>The arena is quiet, need my help?</b>
        <p>Nobody has said anything for a while. I can suggest a next step.</p>
      </div>
      <div class="ask-actions">
        <button class="ghost-btn small" id="g-quiet-no">We're fine</button>
        <button class="primary-btn small" id="g-quiet-yes">Yes please</button>
      </div>
    </div>`;
  $("#g-quiet-yes").addEventListener("click", async () => {
    slot.innerHTML = ""; Group.quiet = false;
    await groupInvoke("We've gone quiet, any suggestions for our next step?");
  });
  $("#g-quiet-no").addEventListener("click", () => {
    slot.innerHTML = ""; Group.quiet = false; resetIdle();
  });
}

async function groupSend() {
  const input = $("#g-input");
  const text = input.value.trim();
  if (!text || !Group.gid) return;
  input.value = ""; input.style.height = "auto";
  resetIdle();

  const correcting = Group.correcting;
  if (correcting) {
    cancelGroupCorrection();
    try {
      await groupBusy(() => api(`/api/group/${Group.gid}/correct`,
                                { text, agent: correcting }));
    } catch (e) { toast("error: " + e.message); }
    return;
  }
  const m = text.match(/^\/learnloop\s*(.*)$/is);
  try {
    if (m) {
      const ask = m[1].trim();
      if (!ask) { toast("tell the agents what you need: /learnloop how do we start?"); return; }
      await groupInvoke(ask);
    } else if (/^\/hint\b/i.test(text)) {
      await groupBusy(() => api(`/api/group/${Group.gid}/hint`, {}));
    } else if (text.startsWith("/")) {
      toast("commands: /learnloop <question> · /hint");
    } else {
      await groupBusy(() => api(`/api/group/${Group.gid}/message`, { text }),
                      { thinking: Group.agentMode });
    }
  } catch (e) { toast("error: " + e.message); }
}

async function groupBusy(fn, { thinking = true } = {}) {
  const btn = $("#g-btn-send");
  btn.disabled = true;
  if (thinking) showThinking("#g-transcript");
  try { await fn(); await groupPoll(); }
  finally { hideThinking("#g-transcript"); btn.disabled = false; }
}

async function groupInvoke(text) {
  const btn = $("#g-btn-send");
  btn.disabled = true; btn.innerHTML = '<span class="send-ico">…</span> agents';
  showThinking("#g-transcript");
  try {
    await api(`/api/group/${Group.gid}/invoke`, { text });
    await groupPoll();
  } catch (e) { toast("error: " + e.message); }
  finally {
    hideThinking("#g-transcript");
    btn.disabled = false; btn.innerHTML = '<span class="send-ico">➤</span> Send';
  }
}

async function groupRun() {
  if (!Group.gid) return;
  const btn = $("#g-btn-run");
  btn.disabled = true;
  resetIdle();

  if (Group.agentMode) showThinking("#g-transcript");
  try {
    await api(`/api/group/${Group.gid}/run`,
              { code: $("#g-code").value, language: $("#g-lang")?.value });
    await groupPoll();
  } catch (e) { toast("error: " + e.message); }
  finally { hideThinking("#g-transcript"); btn.disabled = false; }
}

let settingsSaveT;
function settingsSaveSoon() {
  clearTimeout(settingsSaveT);
  settingsSaveT = setTimeout(() => settingsSave(true), 500);
}

async function settingsLoad() {
  const r = await apiGet("/api/settings");
  State.prefs = r.prefs || {};
  const p = State.prefs;
  $("#st-language").value = p.language || "python";
  $("#st-difficulty").value = p.difficulty || "beginner";
  $("#st-tone").value = p.tone || "socratic";
  $("#st-hints").checked = p.hints_enabled !== false;
  $("#st-explanations").checked = p.explanations_enabled !== false;
  $("#st-motivator").checked = p.motivator_enabled !== false;
  $("#st-solver").checked = p.solver_enabled !== false;
  $("#st-latency").checked = p.show_latency !== false;
  $("#st-cost").checked = p.show_cost !== false;
  $("#st-idle").value = p.idle_nudge_s ?? 60;
  $("#st-budget").value = p.max_session_llm_calls ?? 400;
}

function collectSettings() {
  return {
    language: $("#st-language").value,
    difficulty: $("#st-difficulty").value,
    tone: $("#st-tone").value,
    hints_enabled: $("#st-hints").checked,
    explanations_enabled: $("#st-explanations").checked,
    motivator_enabled: $("#st-motivator").checked,
    solver_enabled: $("#st-solver").checked,
    show_latency: $("#st-latency").checked,
    show_cost: $("#st-cost").checked,
    idle_nudge_s: +$("#st-idle").value,
    max_session_llm_calls: +$("#st-budget").value,
  };
}

async function settingsSave(silent) {
  try {
    const r = await api("/api/settings", { prefs: collectSettings() }, "PUT");
    State.prefs = r.prefs;
    const s = $("#st-saved"); s.hidden = false; setTimeout(() => (s.hidden = true), 1800);
    if (!silent) toast("settings saved, engine settings apply to your next session");
  } catch (e) { toast("error: " + e.message); }
}

async function memoryView() {
  try {
    const r = await apiGet("/api/memory");
    const box = $("#st-memory"); box.hidden = false;
    if (!r.enabled) { box.innerHTML = '<p class="muted small-note">Memory is switched off (ablation).</p>'; return; }
    const rows = (r.sessions || []).slice(-10).reverse().map((s) => `
      <div class="mem-row"><b>${esc(s.task)}</b> <span class="muted">(${esc(s.mode)},
        ${esc((s.languages || []).join("/"))} · ${s.runs} runs · ${esc(s.outcome)})</span></div>`);
    box.innerHTML = rows.join("") ||
      '<p class="muted small-note">Nothing remembered yet, finish a session first.</p>';
  } catch (e) { toast("error: " + e.message); }
}

async function historyLoad() {
  $("#history-view-stage").hidden = true;
  $("#history-list-stage").hidden = false;
  $("#h-btn-back").hidden = true;
  const r = await apiGet("/api/history");
  const sessions = r.sessions || [];

  const paint = (host, kind, empty) => {
    const rows = sessions.filter((s) => s.kind === kind);
    $(host).innerHTML = rows.length
      ? rows.map((s) => `
        <button class="h-item" data-sid="${esc(s.session_id)}" data-kind="${esc(s.kind)}">
          <span class="h-main"><b>${esc(s.title)}</b>
            <span class="muted">${esc(s.language)} · ${s.messages} msg</span></span>
          <span class="h-meta muted">${esc((s.started || "").slice(0, 16).replace("T", " "))}</span>
        </button>`).join("")
      : `<p class="muted small-note">${empty}</p>`;
    $$(`${host} .h-item`).forEach((b) =>
      b.addEventListener("click", () => historyOpen(b.dataset.sid, b.dataset.kind)));
  };
  paint("#h-list-group", "group",
        "No group sessions yet. Create one from the Studio, or join with a code.");
  paint("#h-list-personal", "personal",
        "No personal sessions with activity yet, ask a question or run some code first.");
}

async function historyOpen(sid, kind) {
  try {
    if (kind === "group" || sid.startsWith("grp_")) { await groupOpenById(sid); return; }
    const r = await apiGet(`/api/history/${sid}`);
    const events = r.events || [];
    try {
      await resumeSession(sid, events);
      return;
    } catch (e) {
      toast("opening read-only: " + e.message);
    }
    historyReplay(sid, events);
  } catch (e) { toast("error: " + e.message); }
}

function historyReplay(sid, events) {
  $("#history-list-stage").hidden = true;
  $("#history-view-stage").hidden = false;
  $("#h-btn-back").hidden = false;
  const t = $("#h-transcript");
  t.innerHTML = `<div class="sys-divider"><span>📼 read-only replay of <code>${esc(sid)}</code></span></div>`;
  for (const ev of events) renderHistoryEvent(ev, t);
  t.scrollTop = 0;
}

async function resumeSession(sid, events) {
  const r = await apiGet(`/api/session/${sid}`);
  State.engine = r.state.engine || "studio";
  State.turns = []; State.turnView = -1; State.pendingCost = null;
  applyState(r.state);
  const t = $("#transcript");
  t.innerHTML = "";
  for (const ev of events) renderHistoryEvent(ev, t);
  gDividerInto(t, `↩ resumed <code>${esc(sid)}</code>, carry on where you left off`);
  switchView("studio");
  t.scrollTop = t.scrollHeight;
  toast("session resumed");
}

function gDividerInto(host, html) {
  const el = document.createElement("div");
  el.className = "sys-divider"; el.innerHTML = `<span>${html}</span>`;
  host.appendChild(el);
}

function renderHistoryEvent(ev, t) {
  const p = ev.payload || {};
  const div = (html) => gDividerInto(t, html);
  switch (ev.type) {
    case "learner_message": {
      const el = document.createElement("div");
      el.className = "msg learner";
      el.innerHTML = `<div class="msg-head"><span class="msg-name">${esc(p.learner || "You")}</span></div>
        <div class="bubble">${esc(p.text || "")}</div>`;
      t.appendChild(el); break;
    }
    case "tutor_message": {
      const agent = p.agent || ev.actor;
      const m = meta(agent);
      const el = document.createElement("div");
      el.className = "msg agent";
      el.style.setProperty("--agent", colorOf(agent));
      el.innerHTML = `<div class="msg-head"><span class="msg-avatar">${esc(m.label[0])}</span>
        <span class="msg-name">${esc(m.label)}</span></div>
        <div class="bubble">${bubbleHtml(p.text || "")}</div>`;
      t.appendChild(el); break;
    }
    case "task_loaded": div(`📌 ${esc(p.title || "task")}`); break;
    case "member_joined": div(`👋 ${esc(p.name || "someone")} joined`); break;
    case "tool_result": {
      const v = runVerdict(p);
      div(`▶ run, <b>${v.label}</b>${v.suite ? ` <span class="muted">(${esc(v.head)})</span>` : ""}`);
      break;
    }
    case "hint_escalated": div(`💡 hint level ${p.from_level} → ${p.to_level}`); break;
    case "correction": div(`⚡ correction against ${esc(meta(p.corrected_agent || "tutor").label)}`); break;
    default: break;
  }
}

const FIT_COLORS = {
  data: "var(--c-planner)", backend: "var(--c-solver)", web: "var(--c-motivator)",
  qa: "var(--c-critic)", research: "var(--c-debugger)",
};

function fitPie(rows, size) {
  size = size || 168;
  const r = size / 2, cx = r, cy = r;
  const total = rows.reduce((a, b) => a + (b.pct || 0), 0) || 1;

  if (rows.filter((x) => x.pct > 0).length === 1) {
    const only = rows.find((x) => x.pct > 0);
    return `<svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" role="img"
      aria-label="${esc(only.label)}, 100 percent"><circle cx="${cx}" cy="${cy}" r="${r - 1}"
      fill="${FIT_COLORS[only.id] || "var(--brand)"}"/></svg>`;
  }
  let angle = -Math.PI / 2;
  const arcs = rows.map((row) => {
    const sweep = (2 * Math.PI * (row.pct || 0)) / total;
    const x1 = cx + (r - 1) * Math.cos(angle), y1 = cy + (r - 1) * Math.sin(angle);
    angle += sweep;
    const x2 = cx + (r - 1) * Math.cos(angle), y2 = cy + (r - 1) * Math.sin(angle);
    const large = sweep > Math.PI ? 1 : 0;
    return `<path d="M ${cx} ${cy} L ${x1.toFixed(2)} ${y1.toFixed(2)}
      A ${r - 1} ${r - 1} 0 ${large} 1 ${x2.toFixed(2)} ${y2.toFixed(2)} Z"
      fill="${FIT_COLORS[row.id] || "var(--brand)"}"><title>${esc(row.label)}: ${row.pct}%</title></path>`;
  }).join("");

  const top = rows[0] || {};
  return `<svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" role="img"
    aria-label="Career fit split">${arcs}
    <circle cx="${cx}" cy="${cy}" r="${r * 0.56}" fill="var(--panel)"/>
    <text x="${cx}" y="${cy - 2}" text-anchor="middle" class="fit-big">${top.pct || 0}%</text>
    <text x="${cx}" y="${cy + 14}" text-anchor="middle" class="fit-small">${esc((top.label || "").split(" ")[0])}</text>
  </svg>`;
}

function renderFit(rows) {
  rows = (rows || []).filter((r) => r && r.label);
  const chart = $("#career-fit-chart"), legend = $("#career-fit-legend");
  if (!chart || !legend) return;
  if (!rows.length) {
    chart.innerHTML = "";
    legend.innerHTML = '<li class="muted small-note">No skill evidence yet.</li>';
    return;
  }
  chart.innerHTML = fitPie(rows);
  legend.innerHTML = rows.map((r) => `
    <li><span class="fit-dot" style="background:${FIT_COLORS[r.id] || "var(--brand)"}"></span>
      <span class="fit-name"><b>${esc(r.label)}</b><span class="muted">${esc(r.blurb || "")}</span></span>
      <span class="fit-pct">${r.pct}%</span></li>`).join("");
  const ev = rows[0].evidence || 0;
  const strength = ev < 0.25 ? "very thin so far" : ev < 0.5 ? "still early" : "reasonably established";
  $("#career-fit-evidence").textContent =
    `Evidence strength ${ev.toFixed(2)} of 1.00, ${strength}. Run code and answer questions and this split will move.`;
}

function renderCareerAnalysis(entry, isLatest) {
  $("#career-card").hidden = false;
  $("#career-result").innerHTML = bubbleHtml(entry.markdown || "");
  $("#career-when").textContent = isLatest
    ? "Latest analysis" : `Analysis from ${String(entry.ts || "").replace("T", " ")}`;
  $("#career-latest").hidden = !!isLatest;
  if (entry.fit && entry.fit.length) renderFit(entry.fit);
  $("#career-src").textContent = entry.source
    ? `evidence: ${entry.source} (${entry.history_lines} chat lines)` : "";
}

async function careerHistoryLoad() {
  const host = $("#career-history");
  try {
    const r = await apiGet("/api/career/history");
    const rows = r.analyses || [];

    renderFit(r.current_fit || []);
    host.innerHTML = rows.length
      ? rows.map((a, i) => `
        <button class="h-item career-past" data-i="${i}">
          <span class="h-main"><b>${esc(String(a.ts || "").slice(0, 16).replace("T", " "))}</b>
            <span class="muted">${esc(a.source || "")} · ${a.history_lines || 0} lines</span></span>
          <span class="h-meta muted">${a.fit && a.fit[0] ? esc(a.fit[0].label) : ""}</span>
        </button>`).join("")
      : '<p class="muted small-note">Nothing yet. Run your first analysis and it will be kept here.</p>';
    $$("#career-history .career-past").forEach((b) =>
      b.addEventListener("click", () => renderCareerAnalysis(rows[+b.dataset.i], false)));
    if (rows.length && $("#career-card").hidden) renderCareerAnalysis(rows[0], true);
  } catch (e) {
    host.innerHTML = `<p class="muted small-note">Could not load past analyses: ${esc(e.message)}</p>`;
  }
}

async function careerRun() {
  const btn = $("#career-btn");

  const label = btn.dataset.label || (btn.dataset.label = btn.textContent.trim());
  btn.disabled = true; btn.textContent = "Analysing your path…";
  try {
    const r = await api("/api/career", {});
    renderCareerAnalysis(r, true);
    await careerHistoryLoad();
  } catch (e) { toast("error: " + e.message); }
  finally { btn.disabled = false; btn.textContent = label; }
}

const LANG_FILE = { python: "solution.py", java: "Main.java", c: "main.c", r: "main.R" };

function applyState(s) {
  if (!s) return;
  State.sid = s.session_id;
  State.engine = s.engine; State.threshold = s.speak_threshold;
  const sessEl = $("#sess-id");
  if (sessEl) sessEl.textContent = s.session_id || "-";
  if (s.language) {
    $("#lang-select").value = s.language;
    $("#editor-filename").textContent = LANG_FILE[s.language] || "solution.py";
  }
  $("#btn-hint").style.display =
    (State.prefs && State.prefs.hints_enabled === false) ? "none" : "";
  syncToggle("#engine-toggle", "engine", s.engine);
  $("#member-line").textContent = s.engine === "baseline"
    ? "1 learner · 1 tutor (baseline)" : "1 learner · 6 agents observing";
  renderRungs(s.hint_level || 0);
  if (s.last_run) updateConsole(s.last_run, s.test_report);
  if (s.cost) {
    State.sessionCost = s.cost.cost_usd || 0;
    const costEl = $("#cost-badge");
    if (costEl) costEl.textContent = usd(State.sessionCost);
  }
  const dismissed = s.dismissed || {};
  $$("#agent-chips .chip").forEach((c) => c.classList.toggle("muted", c.dataset.agent in dismissed));
}

function consoleVerdict(lr, report) {
  if (report && (report.cases || []).length) {
    const v = runVerdict(report);
    return { label: v.label, ok: v.ok, note: v.head };
  }
  return { label: lr.timed_out ? "timed out" : lr.ok ? "passed" : "failed",
           ok: !!lr.ok, note: "" };
}

function updateConsole(lr, report) {
  const v = consoleVerdict(lr, report);
  $("#console-status").textContent = v.label + (v.note ? ` · ${v.note}` : "");
  $("#console-status").className = "console-status " + (v.ok ? "ok" : "fail");
  const out = (lr.stdout || "").trim(), err = (lr.stderr || "").trim();
  $("#console-body").textContent = [out, err].filter(Boolean).join("\n") || "(no output)";
}

const RUNGS = [
  [0, "Orienting question"], [1, "Conceptual nudge"], [2, "Leading question"],
  [3, "Located hint"], [4, "Minimal scaffold"],
];
function renderRungs(level) {
  $("#rungs").innerHTML = RUNGS.map(([n, name]) => {
    const cls = n === level ? "current" : (n < level ? "reached" : "");
    return `<div class="rung ${cls}"><span class="rnum">${n}</span>${esc(name)}</div>`;
  }).join("");
  renderHintPips("#hint-rungs", level);
}

function renderHintPips(sel, level) {
  const el = $(sel);
  if (!el) return;
  const lit = Math.max(0, Math.min(4, Number(level) || 0));
  el.innerHTML = [1, 2, 3, 4].map((n) => `<i class="${n <= lit ? "on" : ""}"></i>`).join("");
  el.title = lit === 0
    ? "Hint ladder: no hint asked for yet"
    : `Hint ladder: level ${lit} of 4 · ${RUNGS[lit][1]}`;
}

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

let controlsWired = false;
function wireControls() {
  if (controlsWired) return;
  controlsWired = true;

  $$(".nav [data-view]").forEach((b) =>
    b.addEventListener("click", () => switchView(b.dataset.view)));

  $("#engine-toggle").addEventListener("click", (e) => {
    const b = e.target.closest("[data-engine]"); if (!b) return;
    if (b.dataset.engine !== State.engine) newSession(b.dataset.engine);
  });
  $("#btn-new").addEventListener("click", () => newSession(State.engine));
  $("#btn-logout").addEventListener("click", async () => {
    try { await api("/api/auth/logout", {}); } catch {}
    location.reload();
  });
  $("#btn-save-profile").addEventListener("click", saveProfile);

  $("#pf-languages").addEventListener("click", (e) => {
    const b = e.target.closest("[data-lang]"); if (!b) return;
    const id = b.dataset.lang;
    pfLanguages = pfLanguages.includes(id)
      ? pfLanguages.filter((x) => x !== id)
      : [...pfLanguages, id];
    renderLanguageChips();
  });
  $("#pf-onb-resume").addEventListener("click", () => openOnboarding());
  $("#btn-correction-cancel").addEventListener("click", cancelCorrection);
  $("#g-btn-correction-cancel")?.addEventListener("click", cancelGroupCorrection);

  $("#btn-nav").addEventListener("click", () => setNav(!$("#app").classList.contains("nav-open")));
  $("#nav-scrim").addEventListener("click", () => setNav(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") setNav(false); });

  $("#g-btn-create").addEventListener("click", groupCreate);
  $("#g-btn-join").addEventListener("click", groupJoin);

  $("#g-new-people").addEventListener("input", renderPeopleRows);
  $("#g-new-people").addEventListener("change", renderPeopleRows);

  $("#g-new-people").addEventListener("wheel", (e) => e.preventDefault(),
                                      { passive: false });
  renderPeopleRows();

  $("#g-new-deadline").min = new Date().toISOString().slice(0, 10);

  const notifBtn = $("#btn-notif"), notifPop = $("#notif-pop");
  notifBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = notifPop.hidden;
    notifPop.hidden = !open;
    notifBtn.setAttribute("aria-expanded", String(open));
    const mePop = $("#me-pop");
    if (mePop) mePop.hidden = true;
    if (open) refreshNotifications();
  });
  notifPop.addEventListener("click", (e) => e.stopPropagation());
  document.addEventListener("click", () => { notifPop.hidden = true;
    notifBtn.setAttribute("aria-expanded", "false"); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") notifPop.hidden = true; });

  $("#g-btn-invite").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    const name = $("#g-invite-name")?.value.trim() || "";
    const email = $("#g-invite-email").value.trim();
    const focus = $("#g-invite-focus").value.trim();

    if (await sendInvite({ email, name, focus }, btn)) {
      $("#g-invite-name").value = "";
      $("#g-invite-email").value = ""; $("#g-invite-focus").value = "";
      setTimeout(() => { btn.disabled = false;
                         btn.textContent = "✉ Send invite"; }, 900);
    }
  });

  attachUserLookup($("#g-invite-name"), (u) => {
    const mail = $("#g-invite-email");
    if (mail && !mail.value.trim()) mail.value = u.email;
    mail?.classList.add("is-autofilled");
    $("#g-invite-focus")?.focus();
  });
  $("#notif-readall").addEventListener("click", async () => {
    try { await api("/api/notifications/read", { ids: [] }); } catch (e) {  }
    refreshNotifications();
  });

  $("#g-btn-new").addEventListener("click", () => {
    groupLeaveView();
    groupResetStage();
    groupResetCreateForm();
    $("#g-new-title").focus();
  });

  $("#olm-narrative-save").addEventListener("click", () =>
    saveNarrative($("#olm-narrative").value));

  $("#olm-narrative-reset").addEventListener("click", () => saveNarrative(""));
  wireBeliefPops();
  $("#g-btn-drawer").addEventListener("click", toggleGroupDrawer);
  $$("#g-drawer [data-gtab]").forEach((b) =>
    b.addEventListener("click", () => switchGroupTab(b.dataset.gtab)));

  $("#btn-sidebar").addEventListener("click", () =>
    setSidebar($("#app").classList.contains("sidebar-mini")));
  $("#g-btn-send").addEventListener("click", groupSend);
  $("#g-btn-run").addEventListener("click", groupRun);

  $("#g-details-save")?.addEventListener("click", () => savePlanSection("details"));
  $("#g-subgoals-save")?.addEventListener("click", () => savePlanSection("subgoals"));
  $("#g-details-reset")?.addEventListener("click", () => resetPlanSection("details"));
  $("#g-subgoals-reset")?.addEventListener("click", () => resetPlanSection("subgoals"));
  $("#g-details-edit")?.addEventListener("input", () => syncPlanEditor(Group.project));
  $("#g-subgoals-edit")?.addEventListener("input", () => syncPlanEditor(Group.project));
  $("#g-btn-mode").addEventListener("click", async () => {
    if (!Group.gid) return;
    try {
      await api(`/api/group/${Group.gid}/mode`, { agent_mode: !Group.agentMode });
      await groupPoll();
    } catch (e) { toast("error: " + e.message); }
  });
  const gInput = $("#g-input");
  gInput.addEventListener("input", () => {
    gInput.style.height = "auto"; gInput.style.height = Math.min(180, gInput.scrollHeight) + "px";
  });
  gInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); groupSend(); }
  });
  $("#g-join-code").addEventListener("keydown", (e) => { if (e.key === "Enter") groupJoin(); });
  let gCodeT;
  $("#g-code").addEventListener("input", () => {
    clearTimeout(gCodeT);
    gCodeT = setTimeout(() => {
      if (Group.gid) api(`/api/group/${Group.gid}/code`, { code: $("#g-code").value }).catch(() => {});
    }, 700);
  });
  $("#g-lang").addEventListener("change", async () => {
    if (!Group.gid) return;
    try {
      await api(`/api/group/${Group.gid}/code`,
                { code: $("#g-code").value, language: $("#g-lang").value });
      await groupPoll();
    } catch (e) { toast("error: " + e.message); }
  });

  $("#career-btn").addEventListener("click", careerRun);
  $("#career-latest").addEventListener("click", () => careerHistoryLoad());

  $("#st-save").addEventListener("click", () => settingsSave(false));
  $("#st-memory-view").addEventListener("click", memoryView);

  ["st-language", "st-difficulty", "st-tone", "st-hints", "st-explanations",
   "st-motivator", "st-solver", "st-latency", "st-cost", "st-idle", "st-budget"]
    .forEach((id) => {
      const el = $("#" + id);
      if (el) el.addEventListener("change", () => settingsSaveSoon());
    });
  $("#h-btn-back").addEventListener("click", () => historyLoad().catch(() => {}));

  const input = $("#composer-input");
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(180, input.scrollHeight) + "px"; });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); doSend(); }
    if (e.key === "Escape") cancelCorrection();
  });
  $("#btn-send").addEventListener("click", doSend);

  $("#quick-actions").addEventListener("click", (e) => {
    const b = e.target.closest("[data-quick]"); if (!b) return;
    const q = b.dataset.quick;
    if (q === "run") runCode();
    else if (q === "hint") askHint();
    else if (q === "next") sendMessage("What should I do next?");
  });

  $("#btn-run").addEventListener("click", runCode);
  $("#btn-hint").addEventListener("click", askHint);

  $$("#drawer .drawer-tabs .tab").forEach((t) => t.addEventListener("click", () => switchTab(t.dataset.tab)));
  $("#btn-drawer").addEventListener("click", toggleDrawer);

  $("#g-btn-trace").addEventListener("click", () => openTrace("group"));
  $("#btn-trace").addEventListener("click", () => openTrace("session"));
  $("#btn-trace-close").addEventListener("click", () => ($("#trace-modal").hidden = true));
  $("#trace-modal").addEventListener("click", (e) => { if (e.target.id === "trace-modal") $("#trace-modal").hidden = true; });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("#trace-modal").hidden) $("#trace-modal").hidden = true;
  });
  $("#trace-filters").addEventListener("click", (e) => {
    const b = e.target.closest("[data-tfilter]"); if (!b) return;
    Trace.filter = b.dataset.tfilter;
    $$("#trace-filters .trace-chip").forEach((x) => x.classList.toggle("active", x === b));
    renderTrace();
  });

  $("#btn-trace-raw").addEventListener("click", () =>
    exportChat(Trace.scope === "group"
      ? `/api/group/${Trace.id}/export?fmt=jsonl`
      : `/api/session/${Trace.id}/export?fmt=jsonl`));

  wireExport("#btn-export", "#export-pop", "data-export",
             (fmt) => State.sid && exportChat(`/api/session/${State.sid}/export?fmt=${fmt}`));
  wireExport("#g-btn-export", "#g-export-pop", "data-gexport",
             (fmt) => Group.gid && exportChat(`/api/group/${Group.gid}/export?fmt=${fmt}`));
}

function wireExport(btnSel, popSel, attr, run) {
  const btn = $(btnSel), pop = $(popSel);
  if (!btn || !pop) return;
  const close = () => { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = pop.hidden;
    pop.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
  });
  pop.querySelectorAll(`[${attr}]`).forEach((b) =>
    b.addEventListener("click", () => { close(); run(b.getAttribute(attr)); }));
  document.addEventListener("click", (e) => { if (!pop.contains(e.target)) close(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
}

async function exportChat(url) {
  try {
    const r = await fetch(url, { credentials: "same-origin" });
    if (!r.ok) throw new Error((await r.text()).slice(0, 120) || r.status);
    const blob = await r.blob();

    const disp = r.headers.get("Content-Disposition") || "";
    const name = (disp.match(/filename="([^"]+)"/) || [])[1] || "learnloop-export";
    const href = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = href; a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(href);
    toast(`exported ${name}`);
  } catch (e) { toast("export failed: " + e.message); }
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
  $$("#drawer .drawer-tabs .tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $("#pane-orch").classList.toggle("active", name === "orch");
  $("#pane-code").classList.toggle("active", name === "code");
  $("#pane-beliefs").classList.toggle("active", name === "beliefs");
  if (name === "beliefs") refreshBeliefs();
  openDrawer();
}

function setSidebar(open) {
  $("#app").classList.toggle("sidebar-mini", !open);
  const btn = $("#btn-sidebar");
  if (btn) {
    btn.title = open ? "Minimise the sidebar to icons" : "Expand the sidebar";
    btn.setAttribute("aria-label", btn.title);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  }
  try { localStorage.setItem("ll_sidebar", open ? "1" : "0"); } catch (e) {}
}

function restoreSidebar() {
  let open = true;
  try { open = localStorage.getItem("ll_sidebar") !== "0"; } catch (e) {}
  setSidebar(open);
}

const DRAWERS = {
  ".stage": { btn: "#btn-drawer", key: "ll_drawer" },
  "#group-stage": { btn: "#g-btn-drawer", key: "ll_gdrawer" },
};

function setDrawer(sel, open) {
  const stage = $(sel);
  if (!stage) return;
  stage.classList.toggle("drawer-mini", !open);
  const btn = $(DRAWERS[sel].btn);
  if (btn) {
    btn.title = open ? "Minimise the panel to icons" : "Expand the panel";
    btn.setAttribute("aria-label", btn.title);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  }
  try { localStorage.setItem(DRAWERS[sel].key, open ? "1" : "0"); } catch (e) {  }
}

function toggleDrawerFor(sel) {
  setDrawer(sel, $(sel).classList.contains("drawer-mini"));
}

function restoreDrawers() {
  for (const sel of Object.keys(DRAWERS)) {
    let open = true;
    try { open = localStorage.getItem(DRAWERS[sel].key) !== "0"; } catch (e) {  }
    setDrawer(sel, open);
  }
}

function expandDrawerIfMini(sel) {
  const stage = $(sel);
  if (!stage || !stage.classList.contains("drawer-mini")) return false;
  setDrawer(sel, true);
  return true;
}

function openDrawer() { setDrawer(".stage", true); }
function openGroupDrawer() { setDrawer("#group-stage", true); }
function toggleDrawer() { toggleDrawerFor(".stage"); }
function toggleGroupDrawer() { toggleDrawerFor("#group-stage"); }

function busy(on) {
  $("#btn-send").disabled = on; $("#btn-run").disabled = on;
  $$(".chip-btn").forEach((b) => (b.disabled = on));
}

const THINK_PHASES = [
  "The studio is reading your code",
  "Agents are deciding who should speak",
  "Weighing up who has something useful to add",
  "Almost there, writing a reply",
];

function showThinking(target = "#transcript") {
  hideThinking(target);
  const host = $(target);
  if (!host) return;
  const el = document.createElement("div");
  el.className = "thinking";
  el.dataset.thinking = "1";
  el.innerHTML = `<span class="thinking-dots"><i></i><i></i><i></i></span>
    <span class="thinking-label">${THINK_PHASES[0]}</span>`;
  host.appendChild(el);
  let i = 0;
  el._timer = setInterval(() => {
    i = (i + 1) % THINK_PHASES.length;
    const label = el.querySelector(".thinking-label");
    if (label) label.textContent = THINK_PHASES[i];
  }, 3200);
  host.scrollTop = host.scrollHeight;
}

function hideThinking(target = "#transcript") {
  const host = $(target);
  if (!host) return;
  host.querySelectorAll('[data-thinking="1"]').forEach((el) => {
    clearInterval(el._timer); el.remove();
  });
}

function showTyping() { showThinking("#transcript"); }
function hideTyping() { hideThinking("#transcript"); }
let toastT;

function toast(msg, ms = 2600) {
  const el = $("#toast"); el.textContent = msg; el.hidden = false;
  clearTimeout(toastT); toastT = setTimeout(() => (el.hidden = true), ms);
}
function scrollChat() { const t = $("#transcript"); t.scrollTop = t.scrollHeight; }

const Trace = { events: [], scope: "group", id: "", title: "", members: {}, filter: "all" };

const TRACE_LANES = {
  learner_message: "dialogue", tutor_message: "dialogue", agent_offer: "dialogue",
  challenge_prompted: "dialogue", member_joined: "dialogue", member_invited: "dialogue",
  group_mode_changed: "dialogue", session_started: "dialogue", task_loaded: "dialogue",
  bid: "decision", arbitration_decision: "decision", confidence_statement: "decision",
  agent_summoned: "decision", agent_dismissed: "decision",
  hitl_pause: "decision", hitl_resume: "decision",
  tool_call: "execution", tool_result: "execution", code_updated: "execution",
  code_copied: "execution", hint_escalated: "execution",
  correction: "belief", belief_update: "belief", self_report: "belief",
  project_state_updated: "belief", sub_goal_proposed: "belief",
  sub_goal_assigned: "belief", tasks_assigned: "belief",
  llm_cost: "cost", guardrail_trigger: "belief",
};
const traceLane = (t) => TRACE_LANES[t] || "dialogue";

async function openTrace(scope) {
  const group = scope === "group";
  if (group && !Group.gid) return toast("open a project first");
  if (!group && !State.sid) return toast("no session open");
  const url = group ? `/api/group/${Group.gid}/trace` : `/api/session/${State.sid}/trace`;
  try {
    const r = await apiGet(url);
    Trace.events = r.events || [];
    Trace.scope = group ? "group" : "session";
    Trace.id = r.session_id || (group ? Group.gid : State.sid);
    Trace.title = r.title || "";
    Trace.members = r.members || {};
    Trace.filter = "all";
    $$("#trace-filters .trace-chip").forEach((b) =>
      b.classList.toggle("active", b.dataset.tfilter === "all"));
    renderTrace();
    $("#trace-modal").hidden = false;
  } catch (e) { toast("trace error: " + e.message); }
}

function traceOneSpeaker(events) {
  const byCause = {};
  for (const e of events) {
    if (e.type === "tutor_message" && e.caused_by && e.actor !== "coordinator") {
      (byCause[e.caused_by] = byCause[e.caused_by] || []).push(e);
    }
  }

  const pauseToDecision = {};
  events.filter((e) => e.type === "hitl_pause" && e.caused_by)
        .forEach((e) => { pauseToDecision[e.id] = e.caused_by; });
  const suppressed = new Set();
  for (const e of events) {
    const p = e.payload || {};
    if (e.type === "hitl_resume" && !p.accepted && pauseToDecision[e.caused_by]) {
      suppressed.add(pauseToDecision[e.caused_by]);
    }
    if (e.type === "guardrail_trigger" && e.caused_by
        && String(p.rule || "").startsWith("output_rail:")) suppressed.add(e.caused_by);
  }
  const problems = [];
  const decisions = events.filter((e) => e.type === "arbitration_decision");
  for (const d of decisions) {
    const winner = (d.payload || {}).winner || null;
    const kids = byCause[d.id] || [];
    if (!winner) {
      if (kids.length) problems.push(`${d.id}: SILENCE but ${kids.length} message(s) attached`);
    } else if (suppressed.has(d.id)) {
      if (kids.length) problems.push(`${d.id}: ${winner} was suppressed but a message landed`);
    } else if (kids.length !== 1) {
      problems.push(`${d.id}: winner=${winner} but ${kids.length} message(s) attached`);
    } else if (((kids[0].payload || {}).agent || kids[0].actor) !== winner) {
      problems.push(`${d.id}: winner=${winner} but the message is by ${kids[0].actor}`);
    }
  }
  return { ok: !problems.length, problems, decisions: decisions.length };
}

function traceSummary(events) {
  const n = (t) => events.filter((e) => e.type === t).length;
  const decisions = events.filter((e) => e.type === "arbitration_decision");
  const silent = decisions.filter((e) => !(e.payload || {}).winner).length;
  const speaker = traceOneSpeaker(events);
  const cost = events.filter((e) => e.type === "llm_cost")
    .reduce((a, e) => Math.max(a, Number(((e.payload || {}).session || {}).cost_usd || 0)), 0);
  const cells = [
    ["events", events.length, "every line in the log"],
    ["turns", decisions.length, "one arbitration_decision = one turn that reached the Coordinator"],
    ["silences", silent,
      "turns where no agent cleared the 0.45 speak-floor, so nobody spoke on purpose"],
    ["one speaker", speaker.ok ? "holds ✓" : `${speaker.problems.length} break`,
      speaker.ok
        ? "every decision has exactly one message by the agent that won it, and every "
          + "silence has none. Same rule as trace/verify.check_one_speaker, recomputed here."
        : speaker.problems.join(" | ")],
    ["runs", n("tool_result"), "real sandbox executions: the only thing a content agent may cite"],
    ["claims", n("confidence_statement"),
      "agent messages carrying a grounded / ungrounded stamp and the evidence ids"],
    ["corrections", n("correction"), "the learner pushed back on an agent (RQ2)"],
    ["belief updates", n("belief_update"),
      "values that moved in a learner model, each with a before and an after"],
    ["cost", `$${cost.toFixed(4)}`, "priced from the real token usage on every LLM call"],
  ];
  return cells.map(([k, v, why]) =>
    `<div class="tsum${k === "one speaker" && !speaker.ok ? " bad" : ""}" title="${esc(why)}">`
    + `<b>${esc(String(v))}</b><span>${esc(k)}</span></div>`).join("");
}

function traceTurns(events) {
  const groups = [];
  let cur = { kind: "setup", title: "Session setup", who: "", events: [], decision: null };
  const push = () => { if (cur.events.length) groups.push(cur); };
  for (const e of events) {
    const p = e.payload || {};
    if (e.type === "learner_message" && !p.hidden) {
      push();
      cur = { kind: "turn", title: (p.text || "").trim(),
              who: p.learner || "Learner", events: [], decision: null };
    }
    cur.events.push(e);
    if (e.type === "arbitration_decision") cur.decision = p;
  }
  push();
  return groups.map((g, i) => ({ ...g, index: i }));
}

function renderTrace() {
  const all = Trace.events;
  $("#trace-count").textContent =
    `· ${Trace.scope === "group" ? "group" : "personal session"} ${Trace.id}` +
    (Trace.title ? ` · ${Trace.title}` : "") + ` · ${all.length} events`;
  $("#trace-summary").innerHTML = traceSummary(all);

  const keep = (e) => Trace.filter === "all" || traceLane(e.type) === Trace.filter;
  const turns = traceTurns(all);
  const html = turns.map((g) => {
    const rows = g.events.filter(keep);
    if (!rows.length) return "";
    const d = g.decision || {};
    const outcome = g.kind === "setup" ? ""
      : d.winner
        ? `<span class="tturn-win" style="--agent:${colorOf(d.winner)}">${esc(meta(d.winner).label)} spoke</span>
           <span class="tturn-why">${esc(d.reason || "")}</span>`
        : g.decision
          ? `<span class="tturn-win silent">silence</span>
             <span class="tturn-why">${esc(d.reason || "no agent cleared the floor")}</span>`
          : `<span class="tturn-why">no arbitration (free turn, no model call)</span>`;
    const head = g.kind === "setup"
      ? `<span class="tturn-who">Setup</span>
         <span class="tturn-msg">before the first message: session, task, roster</span>`
      : `<span class="tturn-who">${esc(g.who)}</span>
         <span class="tturn-msg">${esc(g.title.slice(0, 110))}${g.title.length > 110 ? "…" : ""}</span>`;
    return `<details class="tturn" ${g.kind === "setup" ? "" : "open"}>
      <summary><span class="tturn-n">${g.kind === "setup" ? "-" : "T" + g.index}</span>
        ${head}<span class="grow"></span>${outcome}
        <span class="tturn-count">${rows.length}</span></summary>
      <div class="tturn-body">${rows.map(traceRow).join("")}</div>
    </details>`;
  }).join("");
  $("#trace-view").innerHTML = html ||
    `<p class="muted small-note" style="padding:18px">No events in this view. The log holds
      ${all.length}; the filter is hiding them.</p>`;
}

function traceRow(e) {
  const lane = traceLane(e.type);
  const t = (e.ts || "").slice(11, 19);
  const cause = e.caused_by
    ? `<span class="trow-cause" title="the event that caused this one">← ${esc(e.caused_by)}</span>` : "";
  const refs = (e.refs || []).length
    ? `<span class="trow-cause" title="events this one points at (grounding, corrections)">
         refs ${esc((e.refs || []).join(", "))}</span>` : "";
  return `<details class="trow lane-${lane}">
    <summary>
      <code class="trow-id">${esc(e.id)}</code>
      <span class="trow-time">${esc(t)}</span>
      <span class="trow-actor" style="color:${colorOf(e.actor)}">${esc(e.actor)}</span>
      <code class="trow-type">${esc(e.type)}</code>
      <span class="trow-sum">${esc(summarizeEvent(e))}</span>
      ${cause}${refs}
    </summary>
    <pre class="trow-json">${esc(JSON.stringify(e.payload || {}, null, 2))}</pre>
  </details>`;
}

function summarizeEvent(e) {
  const p = e.payload || {};
  const who = p.learner ? ` [${p.learner}]` : "";
  switch (e.type) {
    case "session_started":
      return `engine ${p.engine || "?"}, ${p.mode || "session"}, model ${p.model || "?"}`
             + (p.join_code ? `, join code ${p.join_code}` : "");
    case "task_loaded":
      return `${p.revised ? "brief revised" : "task"}: ${(p.title || "").slice(0, 60)}`
             + (p.deadline ? ` (due ${p.deadline})` : "");
    case "member_joined": return `${p.name} joined (${p.learner_id})`;
    case "member_invited": return `invited ${p.email || p.name || "someone"}`;
    case "group_mode_changed": return `${p.agent_mode ? "agent" : "chat"} mode${who}`;
    case "learner_message": return `${p.learner ? p.learner + ": " : ""}“${(p.text || "").slice(0, 80)}”`;
    case "tutor_message": return `${p.agent || e.actor}: “${(p.text || "").slice(0, 70)}”`;
    case "agent_offer": return `🖐 ${(p.agents || []).join(", ")} raised a hand (no model call yet)`;
    case "challenge_prompted": return `invited a challenge to ${p.agent || "the last claim"}`;
    case "code_updated": return `code updated${who} (${String(p.code || "").split("\n").length} lines)`;
    case "tool_call": return `${p.tool || "run"} in ${p.sandbox || "?"} (${p.language || "python"})${who}`;
    case "tool_result": return `run: ${runVerdict(p).head}${who}`;
    case "code_copied": return `📋 copied ${p.lines || "?"} line(s) from ${p.agent || "an agent"}${who}`;
    case "bid":
      return `${p.agent}: ${p.wants_to_speak ? "wants to speak" : "passes"}`
             + ` (salience ${p.salience}, confidence ${p.confidence}`
             + (p.priority !== undefined ? `, priority ${p.priority}` : "") + ")";
    case "arbitration_decision":
      return `→ ${p.winner || "SILENCE"} (${p.reason}) · eligible `
             + `${(p.eligible || []).join(", ") || "none"} · floor ${p.speak_threshold ?? "0.45"}`;
    case "confidence_statement":
      return `${p.agent} states ${p.confidence}, ${p.grounded ? "GROUNDED" : "ungrounded"}`
             + (p.grounding_source ? ` in ${p.grounding_source}` : "")
             + ((p.grounded_in || []).length ? ` (${(p.grounded_in || []).join(", ")})` : "");
    case "hint_escalated": return `💡 hint ladder ${p.from_level} → ${p.to_level}${who}`;
    case "guardrail_trigger": return `guardrail: ${p.rule}`;
    case "llm_cost":
      return `${(p.calls || []).length} call(s) → $${p.turn_cost_usd}`
             + ` (session $${(p.session || {}).cost_usd}, ${(p.session || {}).calls} calls)`;
    case "correction":
      return `⚡ ${p.learner || "learner"} corrected ${p.corrected_agent}`
             + ` [${p.route || "button"}]: “${(p.text || "").slice(0, 60)}”`;
    case "belief_update":
      return `${p.path}: ${JSON.stringify(p.before)} → ${JSON.stringify(p.after)}`
             + `, ${p.reason}${p.learner_id ? ` (${p.learner_id})` : ""}`;
    case "self_report": return `questionnaire: ${Object.keys(p.topics || {}).length} topic(s) rated`;
    case "project_state_updated":
      return `plan: ${(p.updates || []).length} field(s) changed, phase ${p.phase} [${p.source || "planner"}]`;
    case "sub_goal_proposed":
      return `${(p.sub_goals || []).length} sub-goal(s) defined by ${p.source || "?"}`;
    case "sub_goal_assigned": return `${p.sub_goal} “${p.title}” → ${p.owner || "unowned"} (${p.status})`;
    case "tasks_assigned": return `Planner allocated ${(p.assignments || []).length} job(s)`;
    case "hitl_pause": return `✋ ${p.gate}: “${(p.proposal || "").slice(0, 60)}”`;
    case "hitl_resume": return `${p.accepted ? "accepted" : "set aside"}${p.note ? ", " + p.note.slice(0, 50) : ""}`;
    case "agent_summoned": return `🖐 summoned ${p.agent}`;
    case "agent_dismissed": return `🔇 dismissed ${p.agent} until turn ${p.until_turn}`;
    default: return e.type;
  }
}

boot().catch((e) => { console.error(e); toast("startup error: " + e.message); });
