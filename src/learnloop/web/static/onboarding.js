(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const TOPICS = [
    ["loops", "Loops", "for, while, repeating things"],
    ["conditionals", "Conditionals", "if, else, making choices"],
    ["functions", "Functions", "defining and calling, arguments, return"],
    ["data_structures", "Lists and dictionaries", "collections, indexing, nesting"],
    ["strings", "Strings", "text, formatting, slicing"],
    ["io", "Input and output", "reading input, printing, files"],
    ["debugging", "Debugging", "reading errors, finding out what went wrong"],
  ];

  const LANGS = [
    ["python", "Python"], ["java", "Java"], ["c", "C"], ["r", "R"],
  ];

  const EXPERIENCE = [
    ["beginner", "Beginner", "New to programming."],
    ["some", "Some experience", "I have written a few things that worked."],
    ["confident", "Confident", "I can build things; I want to get better."],
  ];

  const TONES = [
    ["socratic", "Ask me questions", "The default. You get asked the question you were avoiding."],
    ["simple", "Plain English", "Short sentences, everyday words, one idea at a time."],
    ["step_by_step", "Small steps", "Numbered steps, one step's worth of thinking at a time."],
    ["formal", "Precise and formal", "Correct terminology, complete sentences, no slang."],
  ];

  let A = { name: "", experience: "", languages: [], topics: {},
            tone: "socratic", hint_depth: 5, goals: "", interests: "" };
  let step = 0;
  let saving = false;

  const STEPS = [
    {
      id: "name",
      eyebrow: "First things first",
      title: "What should the crew call you?",
      why: "Six agents will be talking to you, and your teammates see this name in group chats.",
      render: () => `
        <input class="onb-input" id="onb-name" type="text" maxlength="120"
               placeholder="Your name" value="${esc(A.name)}" autocomplete="name" />`,
      wire: () => {
        const i = $("#onb-name");
        i.addEventListener("input", () => { A.name = i.value; refreshNav(); });
        i.focus();
      },
      ok: () => A.name.trim().length > 0,
      patch: () => ({ name: A.name.trim() }),
    },
    {
      id: "experience",
      eyebrow: "Where you are",
      title: "How much programming have you done?",
      why: "This sets where the agents start. Say beginner and nothing is assumed; say confident and they skip the basics.",
      render: () => `<div class="onb-choices">${EXPERIENCE.map(([id, t, d]) => `
        <button type="button" class="onb-choice ${A.experience === id ? "on" : ""}" data-exp="${id}">
          <b>${esc(t)}</b><span>${esc(d)}</span></button>`).join("")}</div>`,
      wire: (card) => card.addEventListener("click", (e) => {
        const b = e.target.closest("[data-exp]"); if (!b) return;
        A.experience = b.dataset.exp; repaint();
      }),
      ok: () => !!A.experience,
      patch: () => ({ experience: A.experience }),
    },
    {
      id: "languages",
      eyebrow: "What you know",
      title: "Which languages have you written something in?",
      why: "Pick as many as apply, or none. The studio opens new editors in the first one, and the agents know not to assume the rest.",
      render: () => `<div class="onb-chips">${LANGS.map(([id, t]) => `
        <button type="button" class="chip-toggle ${A.languages.includes(id) ? "on" : ""}"
                data-lang="${id}" aria-pressed="${A.languages.includes(id)}">${esc(t)}</button>`).join("")}</div>
        <p class="onb-aside muted">Only these four have a sandbox runtime, so they are the only ones
          the studio can actually run your code in.</p>`,
      wire: (card) => card.addEventListener("click", (e) => {
        const b = e.target.closest("[data-lang]"); if (!b) return;
        const id = b.dataset.lang;
        A.languages = A.languages.includes(id)
          ? A.languages.filter((x) => x !== id) : [...A.languages, id];
        repaint();
      }),
      ok: () => true,
      patch: () => ({ languages: A.languages }),
    },
    {
      id: "topics",
      eyebrow: "What is hard right now",
      title: "Which of these do you find hardest?",
      why: "Pick any that apply. This is the one that matters most: it is what the studio's opening picture of your skills is built from.",
      render: () => `<div class="onb-chips">${TOPICS.map(([id, t]) => `
        <button type="button" class="chip-toggle ${id in A.topics ? "on" : ""}"
                data-topic="${id}" aria-pressed="${id in A.topics}">${esc(t)}</button>`).join("")}</div>
        <p class="onb-aside muted">Nothing here is a test, and you can change any of it later on
          your profile. Picking nothing is fine too.</p>`,
      wire: (card) => card.addEventListener("click", (e) => {
        const b = e.target.closest("[data-topic]"); if (!b) return;
        const id = b.dataset.topic;
        if (id in A.topics) delete A.topics[id];
        else A.topics[id] = 0.3;
        repaint();
      }),
      ok: () => true,
      patch: () => ({ topics: A.topics }),
    },
    {
      id: "confidence",
      eyebrow: "How hard, exactly",
      title: "How confident do you feel on each?",
      why: "Drag each one. The studio takes these as its starting belief, and the first time you run code it starts trusting what it sees over what you said here.",

      skip: () => Object.keys(A.topics).length === 0,
      render: () => `<div class="onb-sliders">${Object.keys(A.topics).map((id) => {
        const label = (TOPICS.find((t) => t[0] === id) || [id, id])[1];
        const v = Math.round((A.topics[id] ?? 0.3) * 100);

        return `<div class="onb-slider">
          <span class="onb-slider-name">${esc(label)}</span>
          <input type="range" min="0" max="100" step="5" value="${v}" data-conf="${id}"
                 aria-label="Confidence in ${esc(label)}" />
          <b data-val="${id}">${confWord(v)}</b>
        </div>`;
      }).join("")}</div>`,
      wire: (card) => card.addEventListener("input", (e) => {
        const sl = e.target.closest("[data-conf]"); if (!sl) return;
        const id = sl.dataset.conf;
        A.topics[id] = Number(sl.value) / 100;
        const out = card.querySelector(`[data-val="${id}"]`);
        if (out) out.textContent = confWord(Number(sl.value));
      }),
      ok: () => true,
      patch: () => ({ topics: A.topics }),
    },
    {
      id: "tone",
      eyebrow: "How you like to be taught",
      title: "How should the agents talk to you?",
      why: "This becomes an explicit instruction the agents receive, and it is written into the session log rather than applied invisibly.",
      render: () => `<div class="onb-choices">${TONES.map(([id, t, d]) => `
        <button type="button" class="onb-choice ${A.tone === id ? "on" : ""}" data-tone="${id}">
          <b>${esc(t)}</b><span>${esc(d)}</span></button>`).join("")}</div>`,
      wire: (card) => card.addEventListener("click", (e) => {
        const b = e.target.closest("[data-tone]"); if (!b) return;
        A.tone = b.dataset.tone; repaint();
      }),
      ok: () => !!A.tone,
      patch: () => ({ tone: A.tone }),
    },
    {
      id: "hints",
      eyebrow: "How much help",
      title: "How far should a hint go before you are told the answer?",
      why: "Hints climb a five-rung ladder, from a nudge to nearly the answer. This is the highest rung the studio will offer you.",
      render: () => {
        const rungs = [
          "A nudge. Point at where to look.",
          "A question about the part that is wrong.",
          "Name the concept involved.",
          "Walk through the reasoning.",
          "Show me, near enough the answer.",
        ];
        return `<div class="onb-ladder">${rungs.map((txt, i) => `
          <button type="button" class="onb-rung ${A.hint_depth === i + 1 ? "on" : ""}"
                  data-depth="${i + 1}">
            <span class="onb-rung-n">${i + 1}</span><span>${esc(txt)}</span></button>`).join("")}</div>
        <p class="onb-aside muted">You always climb the ladder one rung at a time by asking again.
          This only sets where it stops.</p>`;
      },
      wire: (card) => card.addEventListener("click", (e) => {
        const b = e.target.closest("[data-depth]"); if (!b) return;
        A.hint_depth = Number(b.dataset.depth); repaint();
      }),
      ok: () => !!A.hint_depth,
      patch: () => ({ hint_depth: A.hint_depth }),
    },
    {
      id: "goals",
      eyebrow: "Last one",
      title: "What are you hoping to get out of this?",
      why: "Both are optional. The career page reads them, and the Planner uses them to decide what is worth suggesting next.",
      render: () => `
        <label class="onb-label" for="onb-goals">Your goal</label>
        <textarea class="onb-input" id="onb-goals" rows="3"
          placeholder="e.g. pass my intro module, stop being scared of errors">${esc(A.goals)}</textarea>
        <label class="onb-label" for="onb-interests">Things you are into</label>
        <textarea class="onb-input" id="onb-interests" rows="2"
          placeholder="e.g. games, football stats, music">${esc(A.interests)}</textarea>`,
      wire: () => {
        $("#onb-goals").addEventListener("input", (e) => { A.goals = e.target.value; });
        $("#onb-interests").addEventListener("input", (e) => { A.interests = e.target.value; });
        $("#onb-goals").focus();
      },
      ok: () => true,
      patch: () => ({ goals: A.goals, interests: A.interests }),
    },
  ];

  function confWord(v) {
    if (v <= 20) return "not at all";
    if (v <= 40) return "shaky";
    if (v <= 60) return "getting there";
    if (v <= 80) return "fairly confident";
    return "solid";
  }

  const live = () => STEPS.filter((s) => !(s.skip && s.skip()));

  function repaint() {
    const steps = live();
    if (step >= steps.length) step = steps.length - 1;
    const s = steps[step];

    const card = document.createElement("div");
    card.className = "onb-card in";
    card.innerHTML = `
      <span class="onb-eyebrow">${esc(s.eyebrow)}</span>
      <h2 class="onb-title">${esc(s.title)}</h2>
      <p class="onb-why">${esc(s.why)}</p>
      <div class="onb-body">${s.render()}</div>`;
    $("#onb-stage").replaceChildren(card);
    if (s.wire) s.wire(card);

    $("#onb-rail").innerHTML = steps.map((_, i) =>
      `<i class="${i < step ? "done" : i === step ? "now" : ""}"></i>`).join("");
    $("#onb-count").textContent = `${step + 1} of ${steps.length}`;
    $("#onb-back").hidden = step === 0;
    refreshNav();
  }

  function refreshNav() {
    const steps = live();
    const s = steps[step];
    const last = step === steps.length - 1;
    const next = $("#onb-next");
    next.disabled = saving || !s.ok();
    next.textContent = saving ? "Saving…" : (last ? "Into the studio" : "Continue");
  }

  async function save(patch) {
    return api("/api/onboarding", patch, "PUT");
  }

  async function advance() {
    const steps = live();
    const s = steps[step];
    if (!s.ok() || saving) return;
    saving = true; refreshNav();
    const last = step === steps.length - 1;
    try {
      await save(last ? { ...s.patch(), completed: true } : s.patch());
    } catch (e) {
      saving = false; refreshNav();
      toast("could not save: " + e.message);
      return;
    }
    saving = false;
    if (last) { await finish(); return; }
    step += 1;
    repaint();
  }

  async function finish() {
    close();

    try {
      const b = await apiGet("/api/bootstrap");
      if (b.user) State.user = b.user;
    } catch (e) {  }
    if (typeof startApp === "function") await startApp();
    if (typeof window.refreshMeAvatar === "function") window.refreshMeAvatar();
    toast("all set, welcome to the studio");
  }

  function close() { $("#onb-screen").hidden = true; }

  async function open() {
    let s = {};
    try { s = await apiGet("/api/onboarding"); } catch (e) {  }
    const p = s.profile || {};
    A = {
      name: p.name || "",
      experience: p.experience || "",
      languages: s.languages || [],
      topics: s.topics || {},
      tone: s.tone || "socratic",
      hint_depth: s.hint_depth || 5,
      goals: p.goals || "",
      interests: p.interests || "",
    };
    step = 0;
    $("#app").hidden = true;
    $("#auth-screen").hidden = true;
    $("#onb-screen").hidden = false;
    repaint();
  }

  window.openOnboarding = open;

  $("#onb-next").addEventListener("click", advance);
  $("#onb-back").addEventListener("click", () => { if (step > 0) { step -= 1; repaint(); } });
  $("#onb-skip").addEventListener("click", async () => {
    close();
    if (typeof startApp === "function") await startApp();
  });

  document.addEventListener("keydown", (e) => {
    if ($("#onb-screen").hidden) return;
    if (e.key === "Enter" && e.target.tagName !== "TEXTAREA") { e.preventDefault(); advance(); }
  });
})();
