(function () {
  const $  = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const S = () => (typeof State !== "undefined" ? State : null);
  const G = () => (typeof Group !== "undefined" ? Group : null);

  const meName = () => {
    const u = (S() || {}).user;
    return (u && (u.name || (u.email || "").split("@")[0])) || "you";
  };

  const me = () => {
    const u = (S() || {}).user || {};
    return { name: meName(), learner_id: u.learner_id || null, avatar: u.avatar || null };
  };

  const ROOMS = [
    { v: "group",  ico: "i-group",
      t: "Group chat", d: "Build with friends. The crew waits to be invited, so ordinary chat costs nothing." },
    { v: "studio", ico: "i-chat",
      t: "Personal chat", d: "One on one. Run code, get asked the question you were avoiding." },
    { v: "career", ico: "i-career",
      t: "Career guidance", d: "Where your actual work points, based on what you have built here." },
    { v: "profile", ico: "i-profile",
      t: "My profile", d: "Read what the studio believes about you, and correct it in your own words." },
    { v: "history", ico: "i-history",
      t: "History", d: "Replay any past session, rebuilt read-only from the log with no model calls." },
  ];

  const FLOW = [
    { t: "Screen the message", d: "Deterministic rails run first, so a blocked turn spends nothing." },
    { t: "Run the code", d: "Nothing is claimed about code that has not been executed." },
    { t: "Check who is eligible", d: "Pure Python, before any model call. An ineligible agent costs zero." },
    { t: "Collect the bids", d: "Each eligible agent says how strongly it wants the turn." },
    { t: "One voice, or none", d: "The highest score above the floor speaks. Silence is a real outcome." },
  ];

  const ARROW = {
    prev: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
          'stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>',
    next: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
          'stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg>',
  };

  function updateRail(wrap) {
    const rail = $(".rail", wrap);
    if (!rail) return;

    const SLACK = 10;
    const max = rail.scrollWidth - rail.clientWidth;
    wrap.classList.toggle("can-left", rail.scrollLeft > SLACK);
    wrap.classList.toggle("can-right", rail.scrollLeft < max - SLACK);
  }

  function wireRails() {
    $$(".rail-wrap").forEach((wrap) => {
      const rail = $(".rail", wrap);
      if (!rail) return;
      if (!wrap.dataset.wired) {
        wrap.dataset.wired = "1";
        ["prev", "next"].forEach((dir) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "rail-arrow " + dir;
          b.innerHTML = ARROW[dir];

          b.setAttribute("aria-hidden", "true");
          b.tabIndex = -1;
          b.addEventListener("click", () => {
            const step = Math.max(200, Math.round(rail.clientWidth * 0.8));
            rail.scrollBy({ left: dir === "next" ? step : -step, behavior: "smooth" });
          });
          wrap.appendChild(b);
        });
        rail.addEventListener("scroll", () => updateRail(wrap), { passive: true });
      }
      updateRail(wrap);
    });
  }

  addEventListener("resize", () => $$(".rail-wrap").forEach(updateRail));

  function sizeStages() {
    $$(".main").forEach((main) => {
      if (main.hidden) return;
      const topbar = $(".topbar", main);
      const avail = main.clientHeight - (topbar ? topbar.offsetHeight : 0);
      if (avail > 0) main.style.setProperty("--stage-h", avail + "px");
    });
  }
  addEventListener("resize", sizeStages);
  window.sizeStages = sizeStages;

  function renderHome() {
    const rooms = $("#home-rooms");
    if (rooms) rooms.innerHTML = ROOMS.map((r) => `
      <button class="room-card" data-view="${r.v}">
        <span class="ico"><svg viewBox="0 0 24 24" aria-hidden="true"><use href="#${r.ico}"/></svg></span>
        <h3>${r.t}</h3><p>${r.d}</p><span class="go">Open →</span>
      </button>`).join("");

    const flow = $("#home-flow");
    if (flow) flow.innerHTML = FLOW.map((s, i) => `
      <div class="flow-step"><span class="n">0${i + 1}</span><h4>${s.t}</h4><p>${s.d}</p></div>`).join("");

    const stats = $("#home-stats");
    if (stats) {
      const turns = ((S() || {}).turns || []).length;
      stats.innerHTML = [
        [String(turns), "turns this session"],
        [String((S() || {}).hintLevel || 0) + " / 5", "hint ladder"],
        [((S() || {}).engine === "baseline") ? "Baseline" : "Studio", "engine"],
      ].map(([n, l]) => `<div class="home-stat"><b>${esc(n)}</b><span>${esc(l)}</span></div>`).join("");
    }

    wireRails();
  }

  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-view]");
    if (!t || t.closest(".nav")) return;
    e.preventDefault();
    if (typeof switchView === "function") switchView(t.dataset.view);
  });

  const _switch = window.switchView;
  if (typeof _switch === "function") {
    window.switchView = function (view) {
      _switch(view);

      $$("#top-nav button").forEach((b) =>
        b.classList.toggle("active", b.dataset.view === "home" ? view === "home" : view !== "home"));
      if (view === "home") renderHome();
      if (view === "group") renderUsers();
      if (view === "profile") renderAvatarPicker();

      sizeStages();
    };
  }

  function closeMenu() {
    const pop = $("#me-pop"); if (!pop) return;
    pop.hidden = true;
    $("#btn-me").setAttribute("aria-expanded", "false");
  }
  const btnMe = $("#btn-me");
  if (btnMe) {
    btnMe.addEventListener("click", (e) => {
      e.stopPropagation();
      const pop = $("#me-pop");
      const open = pop.hidden;
      pop.hidden = !open;
      btnMe.setAttribute("aria-expanded", String(open));
      if (open) refreshMe();
    });
    document.addEventListener("click", closeMenu);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });
    $("#me-pop").addEventListener("click", () => closeMenu());
  }
  const signout = $("#me-signout");
  if (signout) {
    signout.addEventListener("click", () => {
      const real = $("#btn-logout");
      if (real) real.click();
    });
  }
  function refreshMe() {
    const p = me();
    const top = $("#me-avatar-top"); if (top) top.innerHTML = avatarFor(p, 34);
    const pav = $("#me-pop-ava");    if (pav) pav.innerHTML = avatarFor(p, 40);
    const pn  = $("#me-pop-name");   if (pn) pn.textContent = p.name;
    const pm  = $("#me-pop-mail");
    if (pm) pm.textContent = ((S() || {}).user || {}).email || "";

    if (typeof renderMe === "function") renderMe();
  }

  window.refreshMeAvatar = refreshMe;

  let usersSig = null;
  function renderUsers() {
    const host = $("#g-users-body");
    if (!host) return;
    const me_ = me();
    const myId = me_.learner_id;

    const raw = (G() || {}).members || [];
    const list = raw.slice();
    if (myId && !list.some((m) => m.learner_id === myId)) list.push(me_);

    const sig = JSON.stringify([list, myId]);

    if (usersSig === sig && host.childElementCount) return;
    usersSig = sig;

    if (!list.length) {
      host.innerHTML = '<p class="muted small-note">Nobody has joined yet. Share the code and they will appear here.</p>';
      return;
    }

    let rows;
    try {
      rows = list.map((m) => {
        const nm = m.name || m.learner_id || "member";

        return `<div class="user-row">
          <span data-avatar-for="${esc(m.learner_id)}" data-avatar-size="40">${avatarFor(m, 40)}</span>
          <div><div class="nm">${esc(nm)}</div>
            <div class="sub">${esc(m.learner_id === myId ? "you" : "member")}</div></div>
          <span class="dot" title="in the room"></span>
        </div>`;
      }).join("");
    } catch (err) {
      rows = list.map((m) => `<div class="user-row"><div><div class="nm">${
        esc(m.name || m.learner_id || "member")}</div><div class="sub">${
        esc(m.learner_id === myId ? "you" : "member")}</div></div></div>`).join("");
    }

    host.innerHTML = rows;
  }

  window.resetGroupUsersCache = function () {
    usersSig = null;
    const host = $("#g-users-body");
    if (host) host.innerHTML = "";
  };

  const _applyGroup = window.applyGroupState;
  if (typeof _applyGroup === "function") {
    window.applyGroupState = function (state) {
      _applyGroup(state);
      renderUsers();
    };
  }

  window.renderGroupUsers = renderUsers;

  const _enter = window.groupEnterView;
  if (typeof _enter === "function") {
    window.groupEnterView = function () {
      const r = _enter.apply(this, arguments);
      renderUsers();
      return r;
    };
  }

  function paintRungs(sel, level) {
    const el = $(sel); if (!el) return;
    el.innerHTML = [0, 1, 2, 3, 4].map((i) => `<i class="${i < level ? "on" : ""}"></i>`).join("");
  }
  function currentHint() { return (S() || {}).hintLevel || 0; }

  const hintComposer = $("#btn-hint-composer");

  if (hintComposer) hintComposer.addEventListener("click", () => {
    const real = $("#btn-hint");
    if (real) real.click();
    setTimeout(() => paintRungs("#hint-rungs", currentHint()), 800);
  });
  const gHint = $("#g-btn-hint");
  if (gHint) gHint.addEventListener("click", () => {
    const real = $("#g-btn-hintold") || null;
    if (typeof groupHint === "function") groupHint();
    else if ((G() || {}).gid && typeof api === "function") {
      api(`/api/group/${G().gid}/hint`, {}).then(() => {
        if (typeof groupPoll === "function") groupPoll();
      }).catch((e) => toast("hint failed: " + e.message));
    }
    setTimeout(() => paintRungs("#g-hint-rungs", currentHint()), 800);
  });

  function renderAvatarPicker() {
    const big = $("#pf-avatar-big");
    if (!big) return;
    const p = me();
    big.innerHTML = avatarFor(p, 104);
    const sw = $("#pf-avatar-swatches");
    if (sw) {
      const chosen = (p.avatar && p.avatar.kind === "animal") ? +p.avatar.style : -1;
      sw.innerHTML = ANIMALS.map((a, i) =>
        `<button class="${i === chosen ? "on" : ""}" data-style="${i}" title="${a.n}" ` +
        `aria-label="${a.n}">${animalSVG(p.name, 34, i)}</button>`).join("");
    }
  }

  function applyMyAvatar(desc) {
    if ((S() || {}).user) State.user.avatar = desc;
    renderAvatarPicker();
    refreshMe();
    renderUsers();

    if (typeof avatarChangedLocally === "function") avatarChangedLocally(desc);
  }

  const swatches = $("#pf-avatar-swatches");
  if (swatches) swatches.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-style]"); if (!b) return;
    try {
      applyMyAvatar(await saveAvatarStyle(+b.dataset.style));
      if (typeof toast === "function") toast("picture updated, everywhere you sign in");
    } catch (err) {
      if (typeof toast === "function") toast(err.message);
    }
  });

  const upload = $("#pf-avatar-upload");
  if (upload) upload.addEventListener("change", async (e) => {
    const f = e.target.files && e.target.files[0];
    if (!f) return;
    e.target.value = "";
    try {
      const dataUrl = await downscaleImage(f, 256);
      applyMyAvatar(await saveAvatarPhoto(dataUrl));
      if (typeof toast === "function") toast("photo saved, it follows your account now");
    } catch (err) {
      if (typeof toast === "function") toast(err.message);
    }
  });

  const themeNow = () =>
    document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";

  function paintThemeButton(t) {
    const b = $("#btn-theme");
    if (!b) return;
    b.setAttribute("aria-pressed", t === "dark" ? "true" : "false");
    b.title = "Switch to the " + (t === "dark" ? "light" : "dark") + " theme";
    b.setAttribute("aria-label", b.title);
  }
  function applyTheme(t) {
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("ll_theme", t); } catch (e) {  }
    paintThemeButton(t);
  }
  const themeBtn = $("#btn-theme");
  if (themeBtn) {
    paintThemeButton(themeNow());
    themeBtn.addEventListener("click", () =>
      applyTheme(themeNow() === "dark" ? "light" : "dark"));
  }

  if (window.matchMedia) {
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const onOS = (e) => {
      let stored = null;
      try { stored = localStorage.getItem("ll_theme"); } catch (err) {  }
      if (stored === "dark" || stored === "light") return;
      const t = e.matches ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", t);
      paintThemeButton(t);
    };
    if (mq.addEventListener) mq.addEventListener("change", onOS);
  }

  const _start = window.startApp;
  if (typeof _start === "function") {
    window.startApp = async function () {
      await _start.apply(this, arguments);
      refreshMe();
      renderHome();
      renderAvatarPicker();
      paintRungs("#hint-rungs", currentHint());
      paintRungs("#g-hint-rungs", currentHint());

    };
  }
})();
