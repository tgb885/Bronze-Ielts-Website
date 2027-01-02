// "Module mock test", "Full mock test" and "Profile".
// The questions look like the computer-based test: a clock, one recording that plays once, and question numbers at the bottom.
const LETTERS = "ABCDEFGH", FULL_TESTS = 120, ORDER = ["listening", "reading", "writing", "speaking"];
const NAMES = { listening: "Listening", reading: "Reading", writing: "Writing", speaking: "Speaking",
  listening1: "Listening Module 1", listening2: "Listening Module 2", listening3: "Listening Module 3", listening4: "Listening Module 4" };
const MODULES = {
  listening1: ["Two people talk on the phone. Complete the notes.", "Questions 1 to 10, speed 1.25×"],
  listening2: ["One person talks to a group. Multiple choice, two answers, sentences, matching and a plan.", "Questions 11 to 20, speed 1.35×"],
  listening3: ["Two students discuss their work. Multiple choice, flow chart, facts and matching.", "Questions 21 to 30, speed 1.42×"],
  listening4: ["One person gives a talk. Complete the notes.", "Questions 31 to 40, speed 1.5×"],
  listening: ["All four modules, one after another.", "40 questions, about 25 minutes"],
};
const READ_SECONDS = 30, CHECK_SECONDS = 30, REVIEW_SECONDS = 120, LEAST_WORDS = [150, 250];
const stars = n => 200 + 50 * n;
const last = list => list[list.length - 1];
const base = section => section.replace(/\d$/, "");
const once = (text, n) => `${n} ${text}${n === 1 ? "" : "s"}`;

// ---------------------------------------------------------------- pages

const numberButtons = (count, attributes, result, what, first = 1) => `<div class="numbers">${Array.from({ length: count }, (_, i) => {
  const n = i + first, done = result(n);
  return `<button type="button" ${attributes} data-number="${n}"${done ? ' class="done"' : ""} aria-label="${what} ${n}${done ? `, your last result ${done}` : ""}"><span>${n}</span>${done ? `<small>${done}</small>` : ""}</button>`;
}).join("")}</div>`;
const setResult = section => n => {
  const r = state.mocks.sets[section]?.[n];
  return !r ? "" : r.band !== null ? `Band ${r.band.toFixed(1)}` : `${r.right} / ${r.of}`;
};

pages.mock = part => {
  if (!ORDER.includes(part)) {
    show(`<h1>Module mock test</h1><p class="lead">Practise one skill at the level of the real test, or a little harder. You can stop at any time here.</p>
      ${BRUSH}<div class="options">${[["listening", "10 sets of 4 modules"], ["reading", "10 sets of 3 passages"], ["writing", "10 tests of 2 parts"], ["speaking", "10 sets of 3 parts"]].map(([key, about]) =>
        `<button type="button" data-page="mock-${key}"><span>${NAMES[key]}</span><small>${about}</small></button>`).join("")}</div>`, "MOCK");
    return;
  }
  const rows = part === "listening" ? Object.keys(MODULES) : [part], about = {
    listening: "Choose a module and a number. Each recording plays once and starts by itself, so put on your headphones first. You can choose the speed. After the test you can listen again and read the words.",
    reading: "3 passages and 40 questions in 60 minutes.",
    writing: "Part 1: describe a chart, a map, a diagram or a process in 150 words or more. Part 2: write an essay of 250 words or more. You have 60 minutes. Test 1 is the easiest and test 10 is the hardest. None of these questions is in a full mock test.",
    speaking: "Part 1: 5 to 8 questions about you. Part 2: talk for 1 to 2 minutes about a topic. Part 3: a discussion. You need a microphone, and a camera if you want feedback on it.",
  };
  show(`<p><a href="#mock">Back to Module mock test</a></p><h1>${NAMES[part]} mock test</h1><p class="lead">${about[part]}</p>
    ${rows.map(key => `<section class="mock-row">${MODULES[key] ? `<h2>${key === "listening" ? "All four modules" : NAMES[key]}</h2><p>${MODULES[key][0]} <span class="hint">${MODULES[key][1]}</span></p>` : ""}
      ${numberButtons(10, `data-set="${key}"`, setResult(key), `${NAMES[key]}, number`)}</section>`).join("")}`, "MOCK");
};

// What opens a full mock: the same rule as in marking.py
function lockRule(n) {
  if (n === 1) return "Get band 2.5 or more in the preparatory exam. You find it in Customization.";
  if (n === 2) return "Get band 4.5 or more in mock test 1.";
  return `Get band ${n > 100 ? "7.5" : "4.5"} or more overall and band 5.5 or more in Listening in mock test ${n - 1}.`;
}

pages.full = part => {
  const { open, best, running } = state.mocks, group = Math.min(5, Math.max(0, part ? Number(part) - 1 || 0 : Math.floor(Math.max(0, open - 1) / 20)));
  const next = Math.min(FULL_TESTS, open + 1);
  show(`<h1>Full mock test</h1>
    <p class="lead">A computer-based test with all four skills. There are 120 tests, and each one is harder than the one before. ${open ? `${once("test", open)} ${open === 1 ? "is" : "are"} open.` : "All tests are locked now."}</p>
    ${running ? `<p class="message ok">Mock test ${running} is still running. <button type="button" class="plain inline" data-resume>Continue</button></p>` : ""}
    ${open < FULL_TESTS ? `<p class="lead"><strong>To open test ${next}:</strong> ${lockRule(next)}</p>` : ""}
    <div class="tabs" role="group" aria-label="Tests">${[0, 1, 2, 3, 4, 5].map(i => `<button type="button" data-page="full-${i + 1}"${i === group ? ' aria-current="true"' : ""}>${i * 20 + 1} to ${i * 20 + 20}</button>`).join("")}</div>
    <div class="tests">${Array.from({ length: 20 }, (_, i) => {
      const n = group * 20 + i + 1, b = best[n], shut = n > open;
      return `<button type="button" data-intro="${n}"${shut ? ` disabled title="${safe(lockRule(n))}"` : ""}${b ? ' class="done"' : ""}><span>${n}</span><small>${shut ? "Locked" : b ? `Band ${b.band.toFixed(1)}` : "Open"}</small><small>☆ ${stars(n)}</small></button>`;
    }).join("")}</div>
    <h2 class="group">What is in one test</h2>
    <ol class="solve"><li><strong>Listening:</strong> 4 modules and 40 questions, about 25 minutes.</li><li><strong>Reading:</strong> 3 passages and 40 questions, 60 minutes.</li>
      <li><strong>Writing:</strong> 2 parts, 60 minutes.</li><li><strong>Speaking:</strong> 3 parts, about 15 minutes.</li></ol>
    <p class="hint">Stars show how hard a test is. Cambridge IELTS 17 is about 200 stars on this scale, and every test adds 50.</p>
    <p class="hint">Listening and Reading are marked like the real test. A program estimates the Writing and Speaking bands. This is practice, not an official IELTS result.</p>`, "FULL\nMOCK");
};

function introduce(n) {
  show(`<div class="test"><h1>Mock test ${n}</h1>
    <div class="stop"><h2>You cannot stop this test</h2>
      <p>After you press Start, there is no button to stop or pause until the last part is finished.</p>
      <p>If you close the page or lose the internet, the clock keeps running. Sign in again and you continue at the same place. When the time is over, your saved answers are marked.</p></div>
    <h2 class="group">Before you start</h2>
    <ul class="solve"><li>Keep about 2 hours and 45 minutes free.</li><li>Put on your headphones and test the sound.</li><li>Use Google Chrome or Microsoft Edge, with a microphone. A camera is optional.</li><li>Every recording plays once.</li></ul>
    <p><button type="button" class="plain" id="sound">Test the sound</button></p>
    <label class="tick"><input type="checkbox" id="agree"> I understand that I cannot stop the test.</label>
    <div class="row"><button type="button" class="go" id="begin" disabled>Start mock test ${n}</button><button type="button" class="plain" data-page="full">Not now</button></div></div>`, `TEST\n${n}`);
  find("#agree").onchange = e => { find("#begin").disabled = !e.target.checked; };
  const player = new Audio();
  cleanUp = () => player.pause();
  find("#sound").onclick = async e => { player.src = await AUDIO("speak/hello.mp3"); player.play().catch(() => { e.target.textContent = "The sound did not play. Check your headphones."; }); };
  find("#begin").onclick = e => run(e.target, async () => openTask(await API("mock_start", { kind: "full", test: n })));
}

// ---------------------------------------------------------------- one section

let live = null;                         // the section that is open: { id, kind, test, section, answers, step }

function openTask(t) {
  live = { id: t.id, kind: t.kind, test: t.test, section: t.section, answers: t.answers || {}, step: t.step || 0, left: t.left };
  const d = readDraft();                 // this browser may know newer letters than the server
  if (d?.kind === "mock" && d.id === t.id && d.section === t.section && d.at > (t.at || 0)) {
    Object.assign(live, { answers: d.answers, step: Math.max(d.step, live.step) });
    keep();                              // the server gets them too
  } else writeDraft({ kind: "mock", id: live.id, section: live.section, answers: live.answers, step: live.step });
  busy = true;
  nav.hidden = true;
  scrollTo(0, 0);
  VIEWS[base(t.section)](t.task);
}

let saving = 0;
function keep(step = live.step) {         // sends the answers a moment later, so typing does not send every letter
  live.step = step;
  clearTimeout(saving);
  const now = live, at = Date.now();
  writeDraft({ kind: "mock", id: now.id, section: now.section, answers: now.answers, step: now.step });
  saving = setTimeout(() => API("mock_save", { id: now.id, section: now.section, answers: now.answers, step: now.step, at }).catch(() => {}), 800);
}

async function hand(button) {             // gives the answers in and opens the next section, or the result
  await run(button, async () => {
    clearTimeout(saving);
    stopClock();
    const now = live, reply = await API("mock_submit", { id: now.id, section: now.section, answers: now.answers });
    forgetInk(now.id);
    dropDraft();
    if (reply.next) { between(reply.next); return; }
    state = reply.state;
    busy = false;
    nav.hidden = false;
    live = null;
    showMock(reply.result);
  });
}

function between(next) {                  // a short break between two sections of a full mock
  show(`<div class="test"><h1>Next: ${NAMES[next.section]}</h1><p class="lead">Your answers are saved. ${NAMES[next.section]} starts by itself in 60 seconds, and its clock is already running.</p>
    <button type="button" class="go" id="on">Start ${NAMES[next.section]} now</button></div>`);
  const go = () => { stopClock(); next.left = Math.max(0, next.left - Math.round((Date.now() - began) / 1000)); openTask(next); }, began = Date.now();
  find("#on").onclick = go;
  if (next.section !== "speaking") stopClock = countdown(60, go);
}

const leaveButton = () => live.kind === "practice" ? quit : "";
const titleOf = () => live.kind === "full" ? `Mock test ${live.test}` : `Practice ${live.test}`;

// Keeps every field with data-n in live.answers, and puts old answers back.
function wire() {
  const put = e => {
    const x = e.target, n = x.dataset?.n;
    if (!n) return;
    if (x.type === "checkbox") {
      const list = x.closest("[data-two]"), boxes = [...list.querySelectorAll("input")], on = boxes.filter(b => b.checked), pair = list.dataset.two.split(",");
      boxes.forEach(b => { b.disabled = on.length === 2 && !b.checked; });
      pair.forEach((k, i) => { if (on[i]) live.answers[k] = on[i].value; else delete live.answers[k]; });
    } else live.answers[n] = x.value;
    if (x.dataset.limit) x.setAttribute("aria-invalid", !fitsLimit(x));
    paint();
    keep();
  };
  app.addEventListener("input", put, { signal: wired() });
  app.querySelectorAll("[data-n]").forEach(x => {
    const v = live.answers[x.dataset.n] || "";
    if (x.type === "radio") x.checked = v === x.value;
    else if (x.type === "checkbox") {
      const chosen = x.closest("[data-two]").dataset.two.split(",").map(k => live.answers[k]).filter(Boolean);
      x.checked = chosen.includes(x.value);
      x.disabled = chosen.length === 2 && !x.checked;
    } else { x.value = v; if (x.dataset.limit) x.setAttribute("aria-invalid", !fitsLimit(x)); }
  });
  paint();
}
let wires = null;
function wired() { wires?.abort(); wires = new AbortController(); return wires.signal; }

function fitsLimit(x) {                   // numbers do not count as words when the rule allows a number
  let words = x.value.trim().replace(/^(a|an|the) /i, "").split(/\s+/).filter(Boolean);
  if (x.dataset.free) words = words.filter(w => !/^[£$€]?\d/.test(w));
  return words.length <= Number(x.dataset.limit);
}
const limitOf = rule => /\bone\b/.test(rule) ? 1 : /\btwo\b/.test(rule) ? 2 : 3;
const box = (n, rule, label) => `<span class="gap" id="q${n}"><b>${n}</b><input data-n="${n}" data-limit="${limitOf(rule)}"${/number/.test(rule) ? ' data-free="1"' : ""} aria-label="Question ${n}: ${safe(label)}" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="60"></span>`;
const fill = (text, rule) => safe(text).replace(/\[(\d+)\]/g, (_, n) => box(n, rule, text.replace(/\[\d+\]/g, "gap")));
const radios = (n, options, letters = true) => `<div class="choices${letters ? " down" : ""}">${options.map((o, i) =>
  `<label class="text"><input type="radio" name="n${n}" data-n="${n}" value="${letters ? LETTERS[i] : safe(o)}">${letters ? `<b>${LETTERS[i]}</b> ` : ""}${safe(o)}</label>`).join("")}</div>`;
const picks = (items, options, text) => items.map(t => `<div class="pick" id="q${t.n}"><label for="n${t.n}">${t.n}. ${safe(text(t))}</label><select id="n${t.n}" data-n="${t.n}"><option value="">Choose</option>${options.map(o => `<option>${o}</option>`).join("")}</select></div>`).join("");
const letterList = options => `<ul class="letters">${options.map((o, i) => `<li><b>${LETTERS[i]}</b> ${safe(o)}</li>`).join("")}</ul>`;

// The question numbers at the bottom. A filled number has an answer.
const strip = groups => `<nav class="strip" aria-label="Questions">${groups.map((g, i) => `<div data-strip="${i}"><b>Part ${g.name}</b>${g.numbers.map(n => `<a href="#q${n}" data-jump="${n}" data-view="${i}">${n}</a>`).join("")}</div>`).join("")}</nav>`;
function paint() {
  app.querySelectorAll("[data-jump]").forEach(a => a.classList.toggle("full", Boolean(String(live?.answers[a.dataset.jump] || "").trim())));
}
function jumps(turn = () => {}) {
  app.querySelectorAll("[data-jump]").forEach(a => {
    a.onclick = e => {
      e.preventDefault();
      turn(Number(a.dataset.view));
      const q = document.getElementById("q" + a.dataset.jump);
      q?.scrollIntoView({ block: "center" });
      (q?.matches("input,select") ? q : q?.querySelector("input,select"))?.focus({ preventScroll: true });
    };
  });
}

// ---------------------------------------------------------------- Listening

function listenBlock(b) {
  if (b.type === "gaps") return `<section class="sheet"><h2>${safe(b.title)}</h2><p class="hint">${safe(b.rule)}</p>${b.style === "flow"
    ? `<ol class="flow">${b.lines.map(l => `<li>${fill(l, b.rule)}</li>`).join("")}</ol>`
    : b.lines.map(l => l[0] === "#" ? `<h3>${safe(l.slice(2))}</h3>` : `<p>${fill(l, b.rule)}</p>`).join("")}</section>`;
  if (b.type === "mcq") return `<fieldset class="item" id="q${b.n}"><legend>${b.n}. ${safe(b.question)}</legend>${radios(b.n, b.options)}</fieldset>`;
  if (b.type === "two") return `<fieldset class="item" id="q${b.ns[0]}" data-two="${b.ns.join(",")}"><legend id="q${b.ns[1]}">${b.ns[0]} and ${b.ns[1]}. ${safe(b.question)}</legend><div class="choices down">${b.options.map((o, i) =>
    `<label class="text"><input type="checkbox" data-n="${b.ns[0]}" value="${LETTERS[i]}"><b>${LETTERS[i]}</b> ${safe(o)}</label>`).join("")}</div></fieldset>`;
  if (b.type === "short") return `<div class="item"><p class="ask">${b.n}. ${safe(b.question)}</p><p class="hint">${safe(b.rule)}</p>${box(b.n, b.rule, b.question)}</div>`;
  if (b.type === "fact") return `<h2 class="group">${safe(b.question)}</h2>${b.items.map(t => `<fieldset class="item" id="q${t.n}"><legend>${t.n}. ${safe(t.text)}</legend>${radios(t.n, b.options, false)}</fieldset>`).join("")}`;
  return `<h2 class="group">${safe(b.question)}</h2>${b.svg ? `<figure>${b.svg}</figure>` : letterList(b.options)}${picks(b.items, b.svg ? b.options : b.options.map((_, i) => LETTERS[i]), t => t.text)}`;
}

// Practice sets let you choose the speed. A full mock always plays at the speed of the recording.
const SPEEDS = [0.8, 0.9, 1, 1.1, 1.25];
let speed = 1;
try { speed = SPEEDS.find(v => v === Number(localStorage.getItem("speed"))) || 1; } catch (e) { /* no storage */ }

function listening(parts) {
  const player = new Audio(), slow = live.kind === "practice", numbers = m => Array.from({ length: 10 }, (_, i) => (m - 1) * 10 + i + 1);
  const sounds = parts.map(p => Promise.resolve(AUDIO(`tests/${p.audio}`)));
  sounds.forEach(p => p.catch(() => {}));
  const status = text => { find("#status").textContent = text; };
  const act = (label, action) => { const b = find("#move"); b.hidden = !label; b.textContent = label || ""; b.onclick = action || null; };
  const inked = p => `<div data-ink="module${p.module}">${p.blocks.map(listenBlock).join("")}</div>`;
  const head = p => `<h1>Module ${p.module}: ${safe(p.title)}</h1><p class="lead">${safe(p.scene)}</p>`;

  function page(html) {
    show(`<div class="mock"><div class="bar-top"><p id="status" role="status"></p><span id="clock" role="timer"></span>${slow ? `<label class="speed">Speed <select id="speed">${SPEEDS.map(v => `<option value="${v}"${v === speed ? " selected" : ""}>${v === 1 ? "Normal" : v + "×"}</option>`).join("")}</select></label>` : ""}${penButton}<button type="button" id="move"></button></div>${penHint}${html}<div class="row">${leaveButton()}</div></div>${strip(parts.map(p => ({ name: p.module, numbers: numbers(p.module) })))}`);
    cleanUp = () => { player.pause(); player.onended = player.ontimeupdate = null; };
    if (slow) find("#speed").onchange = e => {
      speed = Number(e.target.value);
      player.defaultPlaybackRate = player.playbackRate = speed;
      try { localStorage.setItem("speed", speed); } catch (x) { /* no storage */ }
    };
    wire();
    yellowPen(live.id, wires.signal);
    scrollTo(0, 0);
  }

  // A part has four stages: the two opening sentences, 30 seconds to read, the recording, 30 seconds to check.
  async function play(i, from = 0) {
    const p = parts[i];
    page(head(p) + inked(p));
    app.querySelectorAll("[data-strip]").forEach((g, k) => { g.hidden = k !== i; });
    jumps();
    status("The audio is loading…");
    act("");
    const here = find("#move"), gone = () => !here.isConnected;
    let url;
    try { url = await (sounds[i] = sounds[i].catch(() => AUDIO(`tests/${p.audio}`))); } catch (e) { if (!gone()) { status("The audio did not load."); act("Try again", () => play(i, from)); } return; }
    if (gone()) return;
    player.src = url;
    player.defaultPlaybackRate = player.playbackRate = slow ? speed : 1;
    const begin = async at => {
      player.currentTime = at;
      await player.play();
      player.ontimeupdate = () => {
        if (at < p.intro && player.currentTime >= p.intro - 0.15) { player.pause(); read(); }
        else if (Math.floor(player.currentTime) % 5 === 0) keep(i * 10000 + Math.floor(player.currentTime));
      };
    };
    const talk = () => {
      stopClock();
      led(`PART ${p.module}\n${(p.module - 1) * 10 + 1}-${p.module * 10}`);
      find("#clock").textContent = "";
      act("");
      status("Listen and answer. You hear it once.");
      begin(Math.max(from, p.intro)).catch(blocked);
    };
    const read = () => {
      player.ontimeupdate = null;
      keep(i * 10000 + Math.ceil(p.intro));
      status(`Read the questions. The recording goes on in ${READ_SECONDS} seconds.`);
      if (live.kind === "practice") act("Go on now", talk);
      stopClock = countdown(READ_SECONDS, talk);
    };
    const blocked = () => { if (gone()) return; status("Press the button to hear the recording."); act("Play", () => { act(""); (from >= p.intro ? talk : open)(); }); };
    const open = () => { status("Listen to the introduction."); led(`PART ${p.module}`); begin(from).catch(blocked); };
    player.onended = () => {
      player.ontimeupdate = null;
      keep((i + 1) * 10000);
      const next = () => { stopClock(); if (!gone()) i + 1 < parts.length ? play(i + 1) : review(); };
      status("The recording has ended. Check your answers.");
      act(i + 1 < parts.length ? "Next module" : "Go on", next);
      stopClock = countdown(CHECK_SECONDS, next);
    };
    from >= p.intro ? talk() : open();
  }

  function review() {
    page(`<h1>Check your answers</h1><p class="lead">You have 2 minutes to check everything.</p>${parts.map(p => `<h2 class="part">Module ${p.module}: ${safe(p.title)}</h2>${inked(p)}`).join("")}`);
    jumps();
    const send = () => hand(find("#move")), empty = parts.length * 10 - Object.values(live.answers).filter(v => String(v).trim()).length;
    status(empty > 0 ? `${once("question", empty)} without an answer. Always guess, a wrong answer costs nothing.` : "All questions are answered.");
    act("Finish Listening", send);
    stopClock = countdown(REVIEW_SECONDS, send);
  }
  const at = Math.floor(live.step / 10000);
  at >= parts.length ? review() : play(at, live.step % 10000);
}

// ---------------------------------------------------------------- Reading

function readBlock(b, letters) {
  const head = `<h2 class="group">${safe(b.title)}</h2><p class="hint">${safe(b.hint)}</p>`, gap = (t, text) => fill(text.replace("_____", `[${t.n}]`), b.hint);
  if (b.type === "gaps") {
    if (b.style === "table") return head + `<div class="scroll"><table class="grid"><thead><tr>${b.head.map(h => `<th>${safe(h)}</th>`).join("")}</tr></thead><tbody>${b.rows.map(r => `<tr>${r.map(c => `<td>${fill(c, b.hint)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    if (b.style === "summary") return head + `<div class="sheet"><p>${b.items.map(t => gap(t, t.q)).join(" ")}</p></div>`;
    return head + `<${b.style === "note" ? "ul" : "div"} class="sheet">${b.items.map(t => b.style === "note" ? `<li>${gap(t, t.q)}</li>` : `<p>${gap(t, t.q)}</p>`).join("")}</${b.style === "note" ? "ul" : "div"}>`;
  }
  if (b.type === "fact") return head + b.items.map(t => `<fieldset class="item" id="q${t.n}"><legend>${t.n}. ${safe(t.q)}</legend>${radios(t.n, b.options, false)}</fieldset>`).join("");
  if (b.type === "mcq") return head + b.items.map(t => `<fieldset class="item" id="q${t.n}"><legend>${t.n}. ${safe(t.q)}</legend><div class="choices down">${t.o.map((o, i) =>
    `<label class="text"><input type="radio" name="n${t.n}" data-n="${t.n}" value="${safe(o)}"><b>${LETTERS[i]}</b> ${safe(o)}</label>`).join("")}</div></fieldset>`).join("");
  if (b.type === "short") return head + b.items.map(t => `<div class="item"><p class="ask">${t.n}. ${safe(t.q)}</p>${box(t.n, b.hint, t.q)}</div>`).join("");
  return head + (b.options ? letterList(b.options) : "") + picks(b.items, b.letters || b.options.map((_, i) => LETTERS[i]), t => t.q);
}

function reading(passages) {
  const span = p => { const first = p.blocks[0].first; return Array.from({ length: p.blocks.reduce((n, b) => n + b.items.length, 0) }, (_, i) => first + i); };
  show(`<h1 class="small">${titleOf()}: Reading</h1><form><div class="bar-top" id="texts">${passages.map((p, i) => `<button type="button" data-text="${i}">Passage ${i + 1}<small>Questions ${span(p)[0]} to ${last(span(p))}</small></button>`).join("")}${penButton}<span id="clock" role="timer"></span></div>${penHint}
    ${passages.map((p, i) => `<div class="reading" data-part><article class="passage" tabindex="0" data-ink="text${i}"><h2>${safe(p.title)}</h2>${p.paragraphs.map((t, k) => `<p>${p.letters ? `<b class="letter">${LETTERS[k]}</b> ` : ""}${safe(t)}</p>`).join("")}
      <p class="hint">Text: Wikipedia, CC BY-SA. <a href="${safe(p.url)}" target="_blank" rel="noopener">Source</a></p></article><div data-ink="questions${i}">${p.blocks.map(b => readBlock(b)).join("")}</div></div>`).join("")}
    <p class="limit" id="limit" role="status"></p><div class="row"><button type="button" class="plain" id="next-text">Next passage</button><button class="go">Finish Reading</button>${leaveButton()}</div></form>
    ${strip(passages.map((p, i) => ({ name: i + 1, numbers: span(p) })))}`);
  const views = [...app.querySelectorAll("[data-part]")], tabs = [...app.querySelectorAll("[data-text]")];
  let open = 0, warned = false;
  const turn = i => {
    if (i === open && !views[i].hidden && views.some(v => v.hidden)) return;
    open = i;
    views.forEach((v, n) => { v.hidden = n !== i; });
    tabs.forEach((t, n) => n === i ? t.setAttribute("aria-current", "true") : t.removeAttribute("aria-current"));
    find("#next-text").hidden = i === views.length - 1;
    app.querySelectorAll("[data-strip]").forEach((g, n) => g.classList.toggle("other", n !== i));
    scrollTo(0, 0);
  };
  tabs.forEach((t, i) => { t.onclick = () => turn(i); });
  find("#next-text").onclick = () => turn(open + 1);
  turn(0);
  wire();
  yellowPen(live.id, wires.signal);
  jumps(turn);
  const send = () => hand(find(".go"));
  find("form").onsubmit = e => {
    e.preventDefault();
    const empty = Array.from({ length: 40 }, (_, i) => i + 1).filter(n => !String(live.answers[n] || "").trim());
    if (empty.length && !warned) {
      warned = true;
      find("#limit").textContent = `Not answered: ${empty.length > 12 ? once("question", empty.length) : `question ${empty.join(", ")}`}. Press Finish Reading again to end anyway.`;
      return;
    }
    send();
  };
  stopClock = countdown(live.left, send);
}

// ---------------------------------------------------------------- Writing

// A small page for bullet points: every new line starts with a dot by itself.
function bullets(area, name) {
  const type = text => { if (!document.execCommand("insertText", false, text)) area.setRangeText(text, area.selectionStart, area.selectionEnd, "end"); };
  const store = () => { live.answers[name] = area.value; keep(); };
  area.value = live.answers[name] || "";
  area.onfocus = () => { if (!area.value) { area.value = "• "; area.setSelectionRange(2, 2); } };
  area.onblur = () => { if (area.value.trim() === "•") { area.value = ""; if (live) store(); } };
  area.addEventListener("beforeinput", e => {
    if (e.inputType !== "insertLineBreak" && e.inputType !== "insertParagraph") return;
    e.preventDefault();
    const line = area.value.slice(area.value.lastIndexOf("\n", area.selectionStart - 1) + 1, area.selectionStart);
    if (line.trim() !== "•") type("\n• ");              // no second empty point
  });
  area.oninput = store;
}

function writing({ part1, part2 }) {
  const tasks = [[`<p class="question">${safe(part1.text)}</p><p>Summarise the information by selecting and reporting the main features, and make comparisons where relevant.</p>${figureOf(part1)}`, "Spend about 20 minutes on this part."],
    [`<p class="hint">${safe(part2.name)}</p><p class="question">${safe(part2.text)}</p><p><strong>${safe(part2.ask)}</strong></p><p>Give reasons for your answer and include examples from your own knowledge or experience.</p>`, "Spend about 40 minutes on this part. It counts twice as much as Part 1."]];
  show(`<h1 class="small">${titleOf()}: Writing</h1><div class="bar-top" id="texts">${[0, 1].map(i => `<button type="button" data-text="${i}">Part ${i + 1}<small>At least ${LEAST_WORDS[i]} words</small></button>`).join("")}<span id="clock" role="timer"></span></div>
    ${tasks.map(([html, time], i) => `<div class="desk" data-part><div>${html}<p class="hint">${time}</p></div>
      <div><details class="notes" open><summary>My notes for Part ${i + 1}</summary><textarea id="n${i}" maxlength="2000" spellcheck="false" autocomplete="off" aria-label="My notes for Part ${i + 1}" placeholder="• Write your bullet points here"></textarea><p class="hint">Press Enter for a new point. Your notes are not marked.</p></details>
      <label for="w${i}">Your answer for Part ${i + 1}</label><textarea id="w${i}" spellcheck="false" autocomplete="off" maxlength="9000" aria-describedby="c${i}"></textarea><p class="limit" id="c${i}" role="status"></p></div></div>`).join("")}
    <div class="row"><button type="button" class="go" id="send">Finish Writing</button><span class="hint" id="why"></span>${leaveButton()}</div>`);
  const views = [...app.querySelectorAll("[data-part]")], tabs = [...app.querySelectorAll("[data-text]")], areas = [0, 1].map(i => find("#w" + i)), send = find("#send");
  const turn = i => { views.forEach((v, n) => { v.hidden = n !== i; }); tabs.forEach((t, n) => n === i ? t.setAttribute("aria-current", "true") : t.removeAttribute("aria-current")); scrollTo(0, 0); };
  tabs.forEach((t, i) => { t.onclick = () => turn(i); });
  const check = () => {
    const short = areas.map((a, i) => {
      const n = wordCount(a.value), low = n < LEAST_WORDS[i];
      a.setAttribute("aria-invalid", low);
      find("#c" + i).textContent = low ? `${n} words. Write ${LEAST_WORDS[i] - n} more.` : "";
      find("#c" + i).insertAdjacentHTML("beforeend", low ? "" : `<span class="enough">${n} words</span>`);
      return low;
    });
    send.disabled = short.some(Boolean);
    find("#why").textContent = send.disabled ? `You can finish when ${short.every(Boolean) ? "both parts have" : `Part ${short[0] ? 1 : 2} has`} enough words.` : "";
  };
  areas.forEach((a, i) => {
    a.value = live.answers["part" + (i + 1)] || "";
    a.oninput = () => { live.answers["part" + (i + 1)] = a.value; check(); keep(); };
  });
  [0, 1].forEach(i => bullets(find("#n" + i), "notes" + (i + 1)));
  check();
  turn(0);
  send.onclick = () => hand(send);
  stopClock = countdown(live.left, () => { areas.forEach(a => { a.readOnly = true; }); hand(send); });
}

// ---------------------------------------------------------------- Speaking

const REPEATS = 3, REWORDS = 2, ANSWER_SECONDS = 60, TALK = [60, 120];

// Turns speech into text. stop() gives { text, seconds, pauses, sure }. "sure" holds each phrase and how sure the browser was of it, 0 to 1.
function ears(onText) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  let on = true, saved = "", part = "", sure = [], now = [], pauses = 0, began = Date.now(), lastWord = began, voice, failed = "", done;
  const ended = new Promise(r => { done = r; });
  const listen = () => {
    voice = new Recognition();
    voice.lang = "en-GB";
    voice.continuous = voice.interimResults = true;
    voice.onresult = e => {
      const time = Date.now();
      if (time - lastWord > 4000) pauses++;        // a silence of more than four seconds
      lastWord = time;
      now = Array.from(e.results).filter(x => x.isFinal && x[0].confidence > 0).map(x => [x[0].transcript.trim(), Math.round(x[0].confidence * 100) / 100]);
      part = Array.from(e.results, x => x[0].transcript.trim()).join(" ");
      onText(`${saved} ${part}`.trim());
    };
    voice.onerror = e => {
      if (e.error === "no-speech" || e.error === "aborted") return;
      failed = e.error === "not-allowed" || e.error === "service-not-allowed" ? "The microphone is blocked. Allow it for this website in your browser." : e.error === "audio-capture" ? "No microphone was found." : "The voice service did not answer. Check your internet.";
      onText(`${saved} ${part}`.trim(), failed);
    };
    voice.onend = () => {
      saved = `${saved} ${part}`.trim();
      part = "";
      sure = sure.concat(now).slice(0, 80);
      now = [];
      if (on && !failed) setTimeout(() => { if (on) listen(); else done(); }, 120); else done();
    };
    try { voice.start(); } catch (e) { done(); }
  };
  listen();
  return {
    async stop() {
      on = false;
      const seconds = (Date.now() - began) / 1000;
      try { voice.stop(); } catch (e) { done(); }
      await Promise.race([ended, new Promise(r => setTimeout(r, 2500))]);
      return { text: `${saved} ${part}`.trim(), seconds, pauses, sure: sure.concat(now).slice(0, 80) };
    },
    kill() { on = false; try { voice.abort(); } catch (e) { /* already closed */ } },
  };
}

// Looks for a face four times a second and counts how often it is there and how calm the head is.
// The pictures stay in this page. Nothing is recorded or sent.
async function eyes(video) {
  const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 320, height: 240 } });
  video.srcObject = stream;
  await video.play();
  const count = { looks: 0, seen: 0, pairs: 0, calm: 0 };
  let timer = 0, old = null;
  const end = () => { clearInterval(timer); stream.getTracks().forEach(t => t.stop()); };
  const finder = await FACES().catch(() => null);
  if (finder) {
    const canvas = document.createElement("canvas"), W = canvas.width = 160, H = canvas.height = 120, ctx = canvas.getContext("2d", { willReadFrequently: true });
    timer = setInterval(() => {
      if (video.readyState < 2) return;
      ctx.drawImage(video, 0, 0, W, H);
      const rgba = ctx.getImageData(0, 0, W, H).data, grey = new Uint8Array(W * H);
      for (let i = 0; i < grey.length; i++) grey[i] = (2 * rgba[4 * i] + 7 * rgba[4 * i + 1] + rgba[4 * i + 2]) / 10;
      const found = pico.cluster_detections(pico.run_cascade({ pixels: grey, nrows: H, ncols: W, ldim: W }, finder, { shiftfactor: 0.1, minsize: 24, maxsize: 120, scalefactor: 1.1 }), 0.2).filter(f => f[3] > 8).sort((a, b) => b[3] - a[3])[0];
      count.looks++;
      if (found) {
        count.seen++;
        if (old) { count.pairs++; if (Math.hypot(found[0] - old[0], found[1] - old[1]) < found[2] * 0.12) count.calm++; }
      }
      old = found || null;
    }, 250);
  }
  return { end, result: () => ({ looks: count.looks, seen: count.looks ? count.seen / count.looks : 0, still: count.pairs ? count.calm / count.pairs : 0 }) };
}

function speaking(task) {
  const typed = window.TYPED_SPEAKING, can = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!can && !typed) {
    show(`<h1>Speaking</h1><p class="lead">This browser cannot turn speech into text. Open the website in Google Chrome or Microsoft Edge and sign in again. Your test continues there.</p>
      ${live.kind === "full" ? '<button type="button" class="plain" id="skip">Finish without Speaking</button>' : quit}`, "SPEAK");
    if (find("#skip")) find("#skip").onclick = e => hand(e.target);
    return;
  }
  const player = new Audio(), P1 = task.personal, P3 = task.follow, total = P1.length + 1 + P3.length;
  const a = live.answers = { personal: live.answers.personal || [], card: live.answers.card || null, follow: live.answers.follow || [], camera: live.answers.camera || null, notes: live.answers.notes || "" };
  let ear = null, camera = null;
  const shut = () => { player.pause(); player.onended = null; ear?.kill(); ear = null; };
  const video = document.createElement("video");
  video.muted = video.playsInline = true;
  const page = (html, light) => {
    show(html, light);
    cleanUp = () => { shut(); if (!live || base(live.section) !== "speaking") camera?.end(); };
    const spot = find("#camera");
    if (spot && camera) { spot.append(video); video.play().catch(() => {}); }
  };

  // Each question file holds the question in three different wordings.
  async function ask(question, form, after) {
    player.pause();
    const [from, to] = question.times[form];
    try {
      player.src = await AUDIO(`speak/${question.id}.mp3`);
      await new Promise((ok, no) => { player.onloadedmetadata = ok; player.onerror = no; });
      player.currentTime = from;
      await player.play();
      await new Promise(r => { const t = setInterval(() => { if (player.currentTime >= to || player.paused) { clearInterval(t); player.pause(); r(); } }, 40); });
    } catch (e) { find("#words")?.removeAttribute("hidden"); }
    after();
  }

  function start() {
    page(`<div class="test"><h1>Speaking</h1><p class="lead">Part 1 has ${P1.length} questions about you, Part 2 is a talk of 1 to 2 minutes, and Part 3 has ${P3.length} questions.</p>
      <div class="idcard"><strong>${safe(USER.name)}</strong><span>${safe(USER.username)}</span><span>Bronze Ielts practice card</span></div>
      <h2 class="group">Show your card</h2><p>Write your name on a piece of paper and hold it up to the camera, as you do before a real test. Do not show a passport or a national ID card.</p>
      <div id="camera"></div><p class="hint" id="note" role="status">The camera looks only at your head movements. The pictures stay on your computer.</p>
      <div class="row">${camera ? '<button type="button" class="go" id="ready">I showed my card. Start</button>' : '<button type="button" class="go" id="turn">Turn on the camera</button><button type="button" class="plain" id="ready">Start without a camera</button>'}${leaveButton()}</div></div>`, "SPEAK");
    find("#ready").onclick = () => question(0);
    if (find("#turn")) find("#turn").onclick = e => run(e.target, async () => {
      try { camera = await eyes(video); start(); } catch (x) { find("#note").textContent = "The camera did not start. Allow it in your browser, or start without a camera."; }
    });
  }

  function save(list, i, given) {
    if (list === "card") a.card = given; else a[list][i] = given;
    if (camera) a.camera = camera.result();
    keep();
  }

  function question(i) {                     // Part 1 and Part 3 look the same
    const third = i > P1.length, list = third ? "follow" : "personal", k = third ? i - P1.length - 1 : i, q = (third ? P3 : P1)[k];
    if (i === P1.length) { card(); return; }
    if (!q) { finish(); return; }
    let form = 0, again = REPEATS, other = Math.min(REWORDS, q.forms.length - 1), text = "", closed = false;
    page(`<div class="test"><h1>Speaking Part ${third ? 3 : 1}</h1><p class="hint">Question ${k + 1} of ${(third ? P3 : P1).length}${third ? `, about ${safe(task.card.theme)}` : ""}</p><div class="talk"><div>
      <p class="say" id="now" role="status">Listen to the question.</p><p class="lead" id="words" hidden>${safe(q.forms[0])}</p>
      ${typed ? `<label for="heard">${typed}</label><textarea id="heard"></textarea>` : '<p id="heard" class="heard"></p>'}
      <div class="row"><button type="button" class="plain" id="again">Say it again (${again} left)</button><button type="button" class="plain" id="other">Ask it another way (${other} left)</button>${live.kind === "practice" ? '<button type="button" class="plain" id="show">Show the words</button>' : ""}</div>
      <div class="row"><button type="button" class="go" id="next" disabled>${i === total - 1 ? "Finish" : "Next question"}</button>${leaveButton()}</div></div><div id="camera"></div></div></div>`, `PART ${third ? 3 : 1}\n${k + 1}/${(third ? P3 : P1).length}`);
    const next = find("#next"), sayAgain = find("#again"), another = find("#other");
    const speak = () => {
      stopClock();
      ear?.kill(); ear = null;
      sayAgain.disabled = another.disabled = next.disabled = true;
      find("#now").textContent = "Listen to the question.";
      ask(q, form, () => {
        if (!next.isConnected) return;
        next.disabled = false;
        sayAgain.disabled = !again;
        another.disabled = !other;
        find("#now").textContent = typed ? "Your turn. Type what you would say." : "Your turn. Speak now.";
        if (!typed) ear = ears((t, failed) => { text = t; if (find("#heard")) find("#heard").textContent = failed || t; });
        stopClock = countdown(ANSWER_SECONDS, go);
      });
    };
    const go = async () => {
      if (closed) return;
      closed = true;
      stopClock();
      next.disabled = true;
      next.textContent = "Saving…";
      const given = typed ? { text: find("#heard").value, seconds: Math.max(1, wordCount(find("#heard").value) / 2.2), pauses: 0 } : ear ? await ear.stop() : { text, seconds: 1, pauses: 0 };
      ear = null;
      save(list, k, given);
      if (next.isConnected) question(i + 1);
    };
    sayAgain.onclick = () => { again--; sayAgain.textContent = `Say it again (${again} left)`; speak(); };
    another.onclick = () => { other--; form++; find("#words").textContent = q.forms[form]; another.textContent = `Ask it another way (${other} left)`; speak(); };
    if (find("#show")) find("#show").onclick = () => { find("#words").hidden = false; };
    next.onclick = go;
    speak();
  }

  function card() {
    page(`<div class="test"><h1>Speaking Part 2</h1><div class="card"><p class="say">${safe(task.card.topic)}</p><p>You should say:</p><ul>${task.card.prompts.map(q => `<li>${safe(q)}</li>`).join("")}</ul></div>
      <div class="talk"><div><p class="say" id="now" role="status">You have 1 minute to think. You can make notes.</p><label for="notes">Your notes</label><textarea id="notes" class="low"></textarea>
      ${typed ? `<label for="heard">${typed}</label><textarea id="heard"></textarea>` : '<p id="heard" class="heard"></p>'}
      <p class="limit" id="limit" role="status"></p><div class="row"><button type="button" class="go" id="talk">Start talking now</button><button type="button" class="go" id="next" hidden disabled>Submit</button>${leaveButton()}</div></div><div id="camera"></div></div></div>`, "1:00");
    let began = 0, closed = false;
    const next = find("#next"), talkButton = find("#talk");
    find("#notes").value = a.notes || "";
    find("#notes").oninput = e => { a.notes = e.target.value; keep(); };
    const go = async () => {
      if (closed) return;
      closed = true;
      stopClock();
      clearInterval(gate);
      next.disabled = true;
      const words = typed ? wordCount(find("#heard").value) : 0;
      save("card", 0, typed ? { text: find("#heard").value, seconds: Math.min(120, Math.max(1, words / 2.2)), pauses: 0 } : await ear.stop());
      ear = null;
      if (next.isConnected) question(P1.length + 1);
    };
    let gate = 0;
    const talk = () => {
      stopClock();
      began = Date.now();
      talkButton.hidden = true;
      next.hidden = false;
      find("#now").textContent = typed ? "Type your talk." : "Speak now. Talk for 1 to 2 minutes.";
      if (typed) {
        const enough = () => { const n = wordCount(find("#heard").value); next.disabled = n < 130 || n > 330; find("#limit").textContent = n < 130 ? `${n} words. A talk of 1 minute has about 130 words.` : n > 330 ? `${n} words. A talk of 2 minutes has at most 330 words.` : ""; };
        find("#heard").oninput = enough;
        enough();
        stopClock = countdown(600, go);
        return;
      }
      ear = ears((t, failed) => { if (find("#heard")) find("#heard").textContent = failed || t; });
      gate = setInterval(() => {
        const s = (Date.now() - began) / 1000;
        if (!next.isConnected) { clearInterval(gate); return; }
        next.disabled = s < TALK[0];
        find("#limit").textContent = s < TALK[0] ? `You can submit after 1 minute. ${Math.ceil(TALK[0] - s)} seconds more.` : "";
      }, 300);
      stopClock = countdown(TALK[1], go);
    };
    talkButton.onclick = talk;
    next.onclick = go;
    stopClock = countdown(60, talk);
  }

  function finish() {
    if (camera) { a.camera = camera.result(); camera.end(); camera = null; }
    page(`<div class="test"><h1>Speaking is finished</h1><p class="lead">Your answers are marked now.</p><button type="button" class="go" id="send">See my result</button></div>`, "DONE");
    hand(find("#send"));
    find("#send").onclick = e => hand(e.target);
  }
  // After a reload, go on at the first question without an answer.
  const at = a.follow.length ? P1.length + 1 + a.follow.length : a.card ? P1.length + 1 : a.personal.length;
  at && at <= total ? resumeAt(at) : start();
  function resumeAt(i) {
    page(`<div class="test"><h1>Speaking</h1><p class="lead">Go on where you stopped.</p><button type="button" class="go" id="ready">Continue</button></div>`, "SPEAK");
    find("#ready").onclick = () => question(i);
  }
}

const VIEWS = { listening, reading, writing, speaking };

// ---------------------------------------------------------------- results

const marksBar = (list, max) => `<div class="parts">${Object.entries(list).map(([name, v]) => `<div><strong>${name}</strong>${bar(v, max)}<span class="count">${v.toFixed(1)}</span></div>`).join("")}</div>`;
const advice = notes => notes.length ? `<h3>What to improve</h3><ul>${notes.map(n => `<li>${safe(n)}</li>`).join("")}</ul>` : "";
const signed = v => (v > 0 ? "+" : "−") + Math.abs(v).toFixed(2);
const ESTIMATE = "Each mark is an estimate from 0 to 9 by a program, not by an examiner. It is careful on purpose, so your real band is often about half a band higher. It can also be lower.";
const nextStep = r => r.next ? `<div class="nextstep"><p><strong>Work on this first: ${r.next[0]}</strong></p><p>${safe(r.next[1])}</p></div>` : "";
const titled = (title, items) => `<h3>${title}</h3><ul>${items.map(x => `<li>${x}</li>`).join("")}</ul>`;

// Your own text, with the spelling mistakes marked in it
function markedText(t) {
  const wrong = new Map((t.spelling || []).map(([w, right]) => [w.toLowerCase(), right]));
  if (!wrong.size) return safe(t.text);
  return t.text.split(/([A-Za-z]+(?:['’][A-Za-z]+)*)/).map((w, i) => i % 2 && wrong.has(w.toLowerCase().replace("’", "'"))
    ? `<mark>${safe(w)}</mark>${wrong.get(w.toLowerCase().replace("’", "'")) ? ` <b>(${safe(wrong.get(w.toLowerCase().replace("’", "'")))}?)</b>` : ""}` : safe(w)).join("");
}

function writingReview(t, i) {
  return `<h3>Part ${i + 1}: estimated band ${t.band.toFixed(1)}, ${t.words} words</h3>${marksBar(t.parts, 9)}${nextStep(t)}${extraMark("How clear it is", t.clarity)}${advice(t.notes)}
    ${t.text ? `<details${t.spelling?.length ? " open" : ""}><summary>Your text${t.spelling?.length ? ", with the spelling mistakes marked" : ""}</summary><p class="mine">${markedText(t)}</p></details>` : ""}
    ${t.plan ? `<details><summary>A paragraph plan for this kind of task</summary><ol class="solve">${t.plan.map(x => `<li>${safe(x)}</li>`).join("")}</ol></details>` : ""}`;
}

function heardReview(r) {
  if (!("heard" in r)) return "";
  if (!r.heard) return `<p><strong>How clearly we heard you:</strong> your browser did not tell us.</p>`;
  return `<p><strong>How clearly we heard you: ${r.heard.percent}%.</strong> ${safe(r.heard.say)}</p>
    ${r.heard.again.length ? titled("Say these again, slowly", r.heard.again.map(safe)) + '<p class="hint">The browser was not sure of these words. A noisy room or a weak microphone can also be the reason.</p>' : ""}`;
}

function speakingReview(r) {
  const short = t => t.aim && t.words < t.aim * 0.6 ? ` <span class="hint">${once("word", t.words)}. Try to say about ${t.aim}.</span>` : t.aim ? ` <span class="hint">${once("word", t.words)}.</span>` : "";
  const [change, camera] = r.camera;
  return `${marksBar(r.parts, 9)}${nextStep(r)}${heardReview(r)}${r.speed ? `<p><strong>Your speed:</strong> ${r.speed} words a minute. About 120 to 160 is easy to follow.</p>` : ""}
    ${change ? extraMark("Camera", r.camera) : `<p><strong>Camera:</strong> ${safe(camera)} This does not change your band.</p>`}${advice(r.notes)}
    <details><summary>What we heard</summary>${r.transcript.map(t => `<p><strong>${safe(t.question)}</strong><br>${safe(t.text) || "Nothing was heard."}${short(t)}</p>`).join("")}</details>
    <p class="hint">A program marks the words that your browser heard. How clearly we heard you is only a hint about your pronunciation, so it is not part of the band. In the real test an examiner marks pronunciation, and it is a quarter of the band.</p>`;
}

// The recordings and their words, after the test only
const scripts = parts => parts?.length ? `<h3>Listen again and read the words</h3><p class="hint">First listen again without the words. Then open them and find the places that you missed.</p>${parts.map(p =>
  `<div class="again"><p><strong>Module ${p.module}: ${safe(p.title)}</strong></p><button type="button" class="plain" data-hear="${safe(p.audio)}">Listen again</button>
    <details><summary>Read the words</summary><p class="mine">${safe(p.script).replace(/^([A-Z][\w .'’]{0,30}): ?/gm, new Set(p.script.match(/^[A-Z][\w .'’]{0,30}:/gm)).size > 1 ? "<b>$1:</b> " : "")}</p></details></div>`).join("")}` : "";

const extraMark = (name, [v, word]) => `<p><strong>${name}:</strong> ${word}${v ? ` (${signed(v)} band)` : ", no change"}</p>`;

function sectionReview(section, r) {
  if (r.review) {
    const why = state.style !== "answers";
    return `<ul class="review">${r.review.map(q => {
      const answer = `<p>Right answer: <strong>${safe(q.answer)}</strong></p>${why ? `<p class="source">${safe(q.source || "The text does not say this.")}</p>` : ""}`;
      return `<li><span class="mark ${q.mark ? "good" : "poor"}" aria-label="${q.mark ? "Right" : "Wrong"}">${q.mark ? "✓" : "✗"}</span><div><p><strong>${q.n}. ${safe(q.question)}</strong></p><p>Your answer: ${safe(q.given) || "none"}</p>${q.mark && !why ? ""
        : state.style === "try" && !q.mark ? `<button type="button" class="plain" data-show>Show the answer</button><div hidden>${answer}</div>` : answer}</div></li>`;
    }).join("")}</ul>`;
  }
  if (r.tasks) return `<p class="hint">${ESTIMATE}</p>` + r.tasks.map(writingReview).join("")
    + (r.tasks[0].check ? titled("Check this yourself. A program cannot see it", r.tasks[0].check.map(safe)) : "")
    + `<p class="hint">Part 2 counts twice. A program compares your English with thousands of essays that already have a band. It also checks spelling, grammar rules, linking words and the topic. It cannot judge how good your ideas are.</p>`;
  return `<p class="hint">${ESTIMATE}</p>${speakingReview(r)}`;
}

function showMock(m) {
  const full = m.kind === "full", names = Object.keys(m.results), one = m.results[names[0]];
  const next = full && m.test < FULL_TESTS ? m.test < state.mocks.open ? `Mock test ${m.test + 1} is open now.` : `Mock test ${m.test + 1} is still locked. ${lockRule(m.test + 1)}` : "";
  show(`<h1>${full ? `Mock test ${m.test}: your result` : `${NAMES[names[0]]}, number ${m.test}: result`}</h1>
    ${full ? `<div class="result"><div><span class="big">${m.band.toFixed(1)}</span><br>overall band</div>${ORDER.map(s => `<div><span class="mid">${m.results[s].band.toFixed(1)}</span><br>${NAMES[s]}${m.results[s].of ? "" : ", estimated"}</div>`).join("")}</div>
      <p class="lead">${next}</p><div class="row"><button type="button" class="go" data-pdf="${m.id}">Download the result as PDF</button><button type="button" class="plain" data-page="profile">My progress</button><button type="button" class="plain" data-page="full">All tests</button></div>`
    : `<div class="result">${one.band !== null ? `<div><span class="big">${one.band.toFixed(1)}</span><br>${one.of ? "band" : "estimated band"}</div>` : ""}${one.of ? `<div><span class="big">${one.right}</span><br>right out of ${one.of}</div>` : ""}</div>`}
    ${names.map(s => `<section class="outcome"><h2>${NAMES[s]}${full ? `: ${m.results[s].of ? "" : "estimated "}band ${m.results[s].band.toFixed(1)}` : ""}${m.results[s].of && full ? `, ${m.results[s].right} of ${m.results[s].of}` : ""}</h2>${full && m.results[s].review ? `<details><summary>Look at my answers</summary>${sectionReview(s, m.results[s])}</details>` : sectionReview(s, m.results[s])}${base(s) === "listening" ? scripts(m.scripts) : ""}</section>`).join("")}
    ${full ? "" : `<div class="row"><button type="button" class="go" data-page="mock-${base(names[0])}">Back to the mock tests</button></div>`}`, m.band === null ? `MARKS\n${one.right}` : `BAND\n${m.band.toFixed(1)}`);
  opened = m;
  scrollTo(0, 0);
}
let opened = null;                         // the finished test on the screen, for the PDF

// ---------------------------------------------------------------- profile

pages.profile = () => {
  const { history } = state.mocks, full = history.filter(h => h.kind === "full"), day = t => new Date(t * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  const done = history.length + state.tests.length, top = Math.max(0, ...full.map(h => h.band));
  // The preparatory exam only shows beginners how the exam looks, so it is not in the graphs.
  const skill = key => history.filter(h => h.kind === "full" || h.section === key && h.band !== null).map(h => ({ at: h.at, band: h.kind === "full" ? h[key] : h.band, label: h.kind === "full" ? `Mock test ${h.test}` : `Practice ${h.test}` })).sort((x, y) => x.at - y.at).slice(-60);
  show(`<h1>${safe(USER.name)}</h1><p class="lead">Username: <strong>${safe(USER.username)}</strong>. ${state.goal ? `Your goal is band ${state.goal.toFixed(1)}.` : "You have not chosen a goal yet."}</p>
    <div class="result"><div><span class="big">${done}</span><br>${done === 1 ? "test" : "tests"} finished</div><div><span class="big">${state.mocks.open}</span><br>full mocks open</div><div><span class="big">${top ? top.toFixed(1) : "–"}</span><br>best full mock</div></div>
    <h2 class="part">Your progress</h2>
    ${full.length ? growthGraph(full.map(h => ({ at: h.at, band: h.band, label: `Mock test ${h.test}` })), "Full mock tests, overall band", app.clientWidth) : '<p class="lead">Your graph starts with your first mock test. The preparatory exam is not in it.</p>'}
    <div class="skills">${ORDER.map(key => skill(key).length ? growthGraph(skill(key), NAMES[key], app.clientWidth > 820 ? (app.clientWidth - 40) / 2 : app.clientWidth) : "").join("")}</div>
    ${full.length ? `<h2 class="part">Full mock tests</h2><div class="scroll"><table class="grid"><thead><tr><th>Test</th><th>Date</th><th>Overall</th>${ORDER.map(k => `<th>${NAMES[k]}</th>`).join("")}<th></th></tr></thead><tbody>${[...full].reverse().map(h =>
      `<tr><td>${h.test}</td><td>${day(h.at)}</td><td><strong>${h.band.toFixed(1)}</strong></td>${ORDER.map(k => `<td>${h[k].toFixed(1)}</td>`).join("")}<td><button type="button" class="plain inline" data-view-test="${h.id}">Open</button> <button type="button" class="plain inline" data-pdf="${h.id}">PDF</button></td></tr>`).join("")}</tbody></table></div>` : ""}
    ${history.some(h => h.kind === "practice") ? `<h2 class="part">Practice sets</h2><div class="scroll"><table class="grid"><thead><tr><th>Practice</th><th>Date</th><th>Result</th><th></th></tr></thead><tbody>${history.filter(h => h.kind === "practice").reverse().slice(0, 30).map(h =>
      `<tr><td>${NAMES[h.section]}, number ${h.test}</td><td>${day(h.at)}</td><td>${h.band !== null ? `Band ${h.band.toFixed(1)}` : `${h.right} of ${h.of}`}</td><td><button type="button" class="plain inline" data-view-test="${h.id}">Open</button></td></tr>`).join("")}</tbody></table></div>` : ""}`, "GROWTH");
};

// ---------------------------------------------------------------- buttons

app.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (d.set) run(b, async () => openTask(await API("mock_start", { kind: "practice", section: d.set, test: Number(d.number) })));
  if (d.intro) introduce(Number(d.intro));
  if ("resume" in d) run(b, () => resume());
  if (d.viewTest) run(b, async () => showMock(await API("mock_view", { id: Number(d.viewTest) })));
  if (d.pdf) run(b, async () => saveResult(opened?.id === Number(d.pdf) ? opened : await API("mock_view", { id: Number(d.pdf) })));
  if (d.hear) run(b, async () => {
    const sound = Object.assign(document.createElement("audio"), { controls: true, src: await AUDIO(`tests/${d.hear}`) });
    b.replaceWith(sound);
    sound.play().catch(() => {});
  });
  if ("quit" in d) { clearTimeout(saving); live = null; }
});

async function resume(practice = false) {
  const t = await API("mock_open", { practice });
  if (t) openTask(t); else { dropDraft(); if (!practice) { state = await API("state"); openPage(); } }
  return Boolean(t);
}

// A test that was open before a refresh opens again with all its answers.
async function startMocks() {
  const d = readDraft();
  if (state?.mocks.running) {
    if (d?.kind === "mock" && await resume().catch(() => false)) return;
    busy = true;
    nav.hidden = true;
    show(`<div class="test"><h1>Mock test ${state.mocks.running} is running</h1><p class="lead">The clock did not stop. Your answers are saved. Go on now.</p><button type="button" class="go" data-resume>Continue the test</button></div>`, `TEST\n${state.mocks.running}`);
    return;
  }
  if (d?.kind === "mock") await resume(true);
  else if (d?.kind === "home") await reopenHome(d);
}
