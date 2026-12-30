// The pages inside the website: Home, Customization and the exam.
// The page that loads this file gives it USER, API() and AUDIO().
const SECTIONS = {
  listening: ["Listening", "10 questions, one new audio each. They get harder.", "15 minutes"],
  reading: ["Reading", "One Wikipedia text and 10 questions.", "15 minutes"],
  speaking: ["Speaking", "One card with a topic and 3 questions.", "2 minutes"],
  writing: ["Writing", "One topic, 50 words at most.", "10 minutes"],
};
const MINUTES = 15;                   // for Listening and for Reading
const TALK_SECONDS = 120;
const MAX_WORDS = 3;                  // for short answers
const STYLES = {
  answers: ["Just the answers", "Show the right answer next to mine."],
  reasons: ["Show me why", "Also show the sentence or audio text the answer came from."],
  try: ["Let me think first", "Hide each answer until I press a button, so I can try again."],
};
const TOP = 6;                        // the highest band in this exam
const app = document.getElementById("app"), nav = document.getElementById("nav");
const safe = text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const find = selector => app.querySelector(selector);
const wordCount = text => (text.trim().match(/\S+/g) || []).length;
let state = null;
let cleanUp = () => {};               // stops timers and sound when a page closes
let busy = false;                     // true while a test is running
let stopClock = () => {};             // stops the clock of the running test
let queue = null;                     // sections still to come in a full exam
let runBands = [];                    // the bands of this full exam so far

// The open test is also kept in this browser with every letter, so a refresh or a lost connection does not remove answers.
const draftKey = () => `draft-${USER.username}`;
function readDraft() { try { return JSON.parse(localStorage.getItem(draftKey())); } catch (e) { return null; } }
function dropDraft() { try { localStorage.removeItem(draftKey()); } catch (e) { /* no storage */ } }
function writeDraft(d) { try { localStorage.setItem(draftKey(), JSON.stringify({ ...d, at: Date.now() })); } catch (e) { /* no storage */ } }
let homeTest = null;                  // the open Home test: { kind: "home", section, test, task, began, answers }
function remember(answers) { if (homeTest) { homeTest.answers = answers; writeDraft({ ...homeTest, queue, runBands }); } }
const secondsLeft = limit => homeTest ? Math.max(0, limit - Math.round((Date.now() - homeTest.began) / 1000)) : limit;

function show(html, light) {
  cleanUp();
  cleanUp = () => {};
  app.innerHTML = html;
  if (light) led(light);
  const title = find("h1");
  if (title) { title.tabIndex = -1; title.focus({ preventScroll: true }); }
}

function problem(error) {
  app.querySelector(".message")?.remove();
  app.insertAdjacentHTML("afterbegin", `<p class="message error" role="alert">${safe(error.message)}</p>`);
  scrollTo(0, 0);
}

// Runs an action from a button and stops double clicks.
async function run(button, action) {
  const label = button.innerHTML;
  button.disabled = true;
  button.textContent = "Loading…";
  try { await action(); } catch (error) { problem(error); } finally { button.disabled = false; button.innerHTML = label; }
}

const bar = (value, max, goal) => `<div class="bar" aria-hidden="true"><i style="width:${100 * value / max}%"></i>${
  goal ? `<b style="left:calc(${100 * Math.min(goal, max) / max}% - 3px)"></b>` : ""}</div>`;

// ---------------------------------------------------------------- pages

// An SVG filter that gives the yellow options a brush-painted edge.
const BRUSH = `<svg width="0" height="0" aria-hidden="true" style="position:absolute"><filter id="brush" x="-5%" y="-10%" width="110%" height="120%">
      <feTurbulence type="fractalNoise" baseFrequency=".035" numOctaves="3" seed="4"/><feDisplacementMap in="SourceGraphic" scale="9"/></filter></svg>`;

// The four options on the Home page. Reading and Listening open their lessons first.
const HAS_LESSONS = ["reading", "listening"];
function optionButtons() {
  return `${BRUSH}
    <div class="options">${["reading", "writing", "speaking", "listening"].map(key => {
      const done = state.results[key];
      return `<button ${HAS_LESSONS.includes(key) ? "data-page" : "data-start"}="${key}"><span>${SECTIONS[key][0]}</span><small>${HAS_LESSONS.includes(key) ? "Lessons and test" : SECTIONS[key][2]}${done ? `, last band ${done.band.toFixed(1)}` : ""}</small></button>`;
    }).join("")}
    <button data-page="words" class="across"><span>Band Vocabulary</span><small>Words for band 6, 7, 8 and 9</small></button></div>`;
}

const goalText = () => !state.goal ? "You have not chosen a goal yet. You can do that in Customization."
  : `Your goal is band ${state.goal.toFixed(1)}.` + (state.goal > TOP ? ` This exam only measures up to ${TOP}.0.` : "");

const pages = {
  home() {
    show(`<h1>Welcome, ${safe(USER.name)}</h1>
      <p class="lead">Choose what you want to practise. ${state.overall ? `Your overall band is <strong>${state.overall.toFixed(1)}</strong>. ` : ""}${goalText()}</p>
      ${optionButtons()}
      <section class="about us"><h2>About us</h2><div id="about"></div></section>`);
    find("#about").append(document.getElementById("about-text").content.cloneNode(true));
    ledUsername(USER.username);
  },

  customization() {
    const goals = Array.from({ length: 11 }, (_, i) => 4 + i / 2);
    show(`<h1>Customization</h1><form>
      <fieldset><legend>What is your goal score?</legend><div class="choices">${goals.map(g =>
        `<label><input type="radio" name="goal" value="${g}" required${g === state.goal ? " checked" : ""}><strong>${g.toFixed(1)}</strong></label>`).join("")}</div>
        <p class="hint">This exam measures band 2.0 to 6.0. For a higher goal, reach 6.0 here first.</p></fieldset>
      <fieldset><legend>How do you like to understand your mistakes?</legend><div class="choices tall">${Object.entries(STYLES).map(([key, [name, about]]) =>
        `<label><input type="radio" name="style" value="${key}"${key === state.style ? " checked" : ""}><strong>${name}</strong><span>${about}</span></label>`).join("")}</div></fieldset>
      <div class="row"><button class="go">Save</button><span id="saved" role="status"></span></div></form>
      <section class="about"><h2>Preparatory exam</h2>
      <p class="lead">Listening, Reading, Speaking and Writing, one after another. It takes about 45 minutes and ends with your overall band.${
        state.overall ? ` Your overall band now is <strong>${state.overall.toFixed(1)}</strong>.` : ""}</p>
      <button type="button" class="go" data-full>Start the full exam</button></section>`, state.goal ? "GOAL\n" + state.goal.toFixed(1) : "GOAL");
    find("form").addEventListener("change", e => {
      find("#saved").textContent = "";
      if (e.target.name === "goal") led("GOAL\n" + Number(e.target.value).toFixed(1));
    });
    find("form").addEventListener("submit", e => {
      e.preventDefault();
      const form = new FormData(e.target);
      run(find("form button"), async () => {
        state = await API("settings", { goal: Number(form.get("goal")), style: form.get("style") });
        find("#saved").textContent = "Saved.";
      });
    });
  },
};

function openPage() {
  if (busy || !state) return;
  queue = null;
  const [first, part] = location.hash.slice(1).split("-");      // such as #reading-tfng
  const name = Object.hasOwn(pages, first) ? first : "home";
  nav.querySelectorAll("a").forEach(a => a.hash === "#" + name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  pages[name](part);
}

// ---------------------------------------------------------------- exam

async function start(section, old) {
  const { test, task } = old || await API("start", { section });
  homeTest = old || { kind: "home", section, test, task, began: Date.now(), answers: null };
  if (!old) remember(null);
  busy = true;
  nav.hidden = true;
  scrollTo(0, 0);
  const finish = async answers => {
    stopClock();
    const reply = await API("submit", { test, answers }).catch(error => { if (/already finished/.test(error.message)) dropDraft(); throw error; });
    state = reply.state;
    busy = false;
    nav.hidden = false;
    homeTest = null;
    dropDraft();
    showResult(section, reply.result);
  };
  tests[section](task, finish, homeTest.answers);
}

// After a refresh: opens the Home test again with everything that was written.
async function reopenHome(d) {
  if (Date.now() - d.began > 6 * 3600 * 1000 || !tests[d.section]) { dropDraft(); return false; }
  queue = d.queue || null;
  runBands = d.runBands || [];
  await start(d.section, d);
  return true;
}

function leave() {
  stopClock();
  homeTest = null;
  dropDraft();
  busy = false;
  nav.hidden = false;
  openPage();
}
const quit = `<button type="button" class="plain" data-quit>Leave this test</button>`;

// Counts down on the LED board. Returns a function that stops it.
function countdown(seconds, onEnd) {
  const end = Date.now() + seconds * 1000;
  const tick = () => {
    const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    const text = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`, small = document.getElementById("clock");
    led(text);
    if (small) small.textContent = text;
    if (!left) { clearInterval(timer); onEnd(); }
  };
  const timer = setInterval(tick, 250);
  tick();
  return () => clearInterval(timer);
}

// Turns the box red when an answer has more than three words, and blocks the Finish button.
function checkLength(input) {
  const n = wordCount(input.value), over = n > MAX_WORDS, note = document.getElementById(input.id + "-note");
  input.setAttribute("aria-invalid", over);
  note.textContent = over ? `${n} words. Write no more than ${MAX_WORDS}.` : "";
  find(".go").disabled = Boolean(find("input[aria-invalid=true]"));
}
const answerBox = id => `<input id="${id}" name="${id}" class="answer" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="80" aria-describedby="${id}-note">
  <p class="limit" id="${id}-note" role="status"></p>`;

// The questions of one reading text. first = how many questions came before it.
function readingItems(questions, first = 0) {
  const groups = {
    mcq: ["Choose the right answer", ""], short: ["Short questions", "Write no more than three words from the text."],
    tfng: ["True, False or Not given", "Not given means the text does not say."], gap: ["Fill in the gaps", "Write no more than three words from the text."],
  };
  let last = "";
  return questions.map((q, n) => {
    const i = first + n;
    const [title, about] = groups[q.type], head = q.type === last ? "" : `<h2 class="group">${title}</h2>${about ? `<p class="hint">${about}</p>` : ""}`;
    last = q.type;
    const options = q.type === "tfng" ? ["True", "False", "Not given"] : q.options;
    return head + (options
      ? `<fieldset class="item"><legend>${i + 1}. ${safe(q.question)}</legend><div class="choices">${options.map(o =>
          `<label class="text"><input type="radio" name="q${i}" value="${safe(o)}">${safe(o)}</label>`).join("")}</div></fieldset>`
      : `<div class="item"><label for="q${i}">${i + 1}. ${safe(q.question)}</label>${answerBox("q" + i)}</div>`);
  }).join("");
}
const passage = p => `<article class="passage" tabindex="0" data-ink="text"><h2>${safe(p.title)}</h2>${p.text.split("\n").map(t => `<p>${safe(t)}</p>`).join("")}
  <p class="hint">Text: Wikipedia, CC BY-SA. <a href="${safe(p.url)}" target="_blank" rel="noopener">Source</a></p></article>`;

const tests = {
  listening(questions, finish, old) {
    const answers = old?.answers || [];
    const send = () => run(find(".go"), () => finish(answers));
    const ask = number => {
      const q = questions[number], player = new Audio();
      let plays = old?.number === number ? old.plays : 2;
      const note = () => remember({ answers, number, plays });
      show(`<div class="test"><h1>Listening ${number + 1} of 10</h1>
        <div class="steps" aria-hidden="true">${questions.map((_, i) => `<i${i <= number ? " class=\"on\"" : ""}></i>`).join("")}</div>
        <button type="button" id="play">Play the audio</button><p class="hint" id="left">${plays === 2 ? "You can play it 2 times." : plays ? "You can play it 1 more time." : "Now write your answer."}</p>
        <form><label class="question" for="answer">${safe(q.question)}</label>
        <p class="hint">Write no more than three words.</p>${answerBox("answer")}
        <div class="row"><button class="go">${number < 9 ? "Next question" : "Finish"}</button>${quit}</div></form></div>`);
      cleanUp = () => player.pause();
      const play = find("#play"), left = find("#left");
      if (!plays) { play.disabled = true; play.textContent = "No plays left"; }
      find("#answer").value = answers[number] || "";
      find("#answer").oninput = e => { answers[number] = e.target.value; note(); };
      note();
      const getAudio = () => Promise.resolve(AUDIO(q.audio)).then(url => { player.src = url; });
      let ready = getAudio();
      ready.catch(() => {});
      play.addEventListener("click", async () => {
        play.disabled = true;
        play.textContent = "Loading the audio…";
        try { await (ready ??= getAudio()); await player.play(); plays--; note(); play.textContent = "Playing…"; } catch (e) {
          ready = null;
          play.disabled = false;
          play.textContent = "Play the audio";
          left.textContent = "The audio did not play. Please press the button again.";
        }
      });
      player.addEventListener("ended", () => {
        play.disabled = !plays;
        play.textContent = plays ? "Play again" : "No plays left";
        left.textContent = plays ? "You can play it 1 more time." : "Now write your answer.";
      });
      find("form").addEventListener("submit", e => {
        e.preventDefault();
        answers[number] = find("#answer").value;
        if (number < 9) ask(number + 1); else send();
      });
    };
    ask(Math.min(9, old?.number || 0));
    stopClock = countdown(secondsLeft(MINUTES * 60), () => {
      const box = find("#answer");
      if (box) answers[Number(find("h1").textContent.match(/\d+/)[0]) - 1] = box.value;
      send();
    });
  },

  reading(task, finish, old) {
    show(`<div class="penrow"><h1>Reading</h1>${penButton}</div>${penHint}<div class="reading">
      ${passage(task)}
      <form data-ink="questions">${readingItems(task.questions)}<p class="limit" id="limit" role="status"></p><div class="row"><button class="go">Finish</button>${quit}</div></form></div>`);
    const pen = new AbortController();
    if (!old) forgetInk("exam");
    yellowPen("exam", pen.signal);
    cleanUp = () => pen.abort();
    const collect = () => { const form = new FormData(find("form")); return task.questions.map((_, i) => form.get("q" + i) || ""); };
    const send = () => run(find(".go"), () => finish(collect()));
    (old || []).forEach((a, i) => {
      const boxes = a ? [...app.querySelectorAll(`[name=q${i}]`)] : [];
      boxes.forEach(b => { if (b.type === "radio") b.checked = b.value === a; else b.value = a; });
    });
    find("form").addEventListener("input", () => remember(collect()));
    let warned = false;
    find("form").addEventListener("submit", e => {
      e.preventDefault();
      const empty = collect().filter(a => !a.trim()).length;
      if (empty && !warned) { warned = true; find("#limit").textContent = `${empty} not answered. Press Finish again to end anyway.`; return; }
      send();
    });
    stopClock = countdown(secondsLeft(MINUTES * 60), send);
  },

  writing(task, finish, old) {
    show(`<div class="test"><h1>Writing</h1><p class="question">${safe(task.topic)}</p>
      <form><label for="text">Your text</label><textarea id="text" spellcheck="false" autocomplete="off" maxlength="3000"></textarea>
      <p class="hint"><span class="count" id="count">0 of ${task.max_words} words</span>. Write 40 to 50 words. The clock is on the board.</p>
      <div class="row"><button class="go">Finish</button>${quit}</div></form></div>`);
    const text = find("#text"), count = find("#count"), button = find(".go");
    const send = () => run(button, () => finish(text.value));
    text.value = old || "";
    const recount = () => {
      const n = wordCount(text.value);
      count.textContent = `${n} of ${task.max_words} words`;
      count.classList.toggle("over", n > task.max_words);
      button.disabled = n > task.max_words;
    };
    recount();
    text.addEventListener("input", () => { recount(); remember(text.value); });
    stopClock = countdown(secondsLeft(task.minutes * 60), () => { text.readOnly = true; send(); });
    find("form").addEventListener("submit", e => { e.preventDefault(); send(); });
    text.focus();
  },

  speaking(card, finish, old) {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const typed = window.TYPED_SPEAKING;         // only the demo uses this
    if (!Recognition && !typed) {
      show(`<h1>Speaking</h1><p class="lead">This browser cannot turn speech into text. Please open the website in Google Chrome or Microsoft Edge.</p>${quit}`, "SPEAK");
      return;
    }
    show(`<div class="test"><h1>Speaking</h1>
      <div class="card"><p class="say">${safe(card.topic)}</p><p>You should say:</p><ul>${card.questions.map(q => `<li>${safe(q)}</li>`).join("")}</ul></div>
      ${typed ? `<label for="heard">${typed}</label><textarea id="heard"></textarea>`
        : `<button type="button" id="mic">Start recording</button>
           <p class="hint" id="note" role="status">Read the card first. You have 2 minutes after you press the button. Chrome sends the sound to Google to turn it into text.</p>
           <div id="player"></div><p class="lead" id="heard"></p>`}
      <div class="row"><button type="button" class="go" id="send"${typed ? "" : " disabled"}>Submit</button>${quit}</div></div>`, "2:00");
    const send = find("#send");
    if (typed) {
      send.addEventListener("click", () => {
        const text = find("#heard").value;
        run(send, () => finish({ text, seconds: Math.min(TALK_SECONDS, Math.max(1, wordCount(text) / 2)), pauses: 0 }));
      });
      return;
    }

    const mic = find("#mic"), heard = find("#heard"), note = find("#note"), player = find("#player");
    // Phones cannot record and turn speech into text at the same time, so there we only do the second.
    const canRecord = window.MediaRecorder && navigator.mediaDevices && !/Android|iPhone|iPad/.test(navigator.userAgent);
    let recording = false, saved = "", began = 0, seconds = 0, pauses = 0, lastWord = 0, failed = "", voice = null, recorder = null, url = "";
    const forget = () => { if (url) URL.revokeObjectURL(url); url = ""; player.replaceChildren(); };
    const endRecorder = () => { if (recorder && recorder.state !== "inactive") recorder.stop(); };
    cleanUp = () => { recording = false; stopClock(); voice?.abort(); endRecorder(); if (url) URL.revokeObjectURL(url); };

    const stop = () => {
      if (!recording) return;
      recording = false;
      seconds = (Date.now() - began) / 1000;
      stopClock();
      mic.disabled = true;
      mic.textContent = "Saving…";
      endRecorder();
      voice.stop();
    };
    const done = () => {                         // the browser has given us the last words
      mic.disabled = false;
      mic.textContent = saved || failed ? "Record again" : "Start recording";
      send.disabled = !saved;
      note.textContent = failed || (saved ? "Listen to yourself, then submit or record again." : "We did not hear anything. Please try again.");
      heard.textContent = saved;
      if (saved) remember({ text: saved, seconds, pauses });
    };
    if (old?.text) {
      ({ text: saved, seconds, pauses } = old);
      done();
      note.textContent = "Your last answer is still here. Submit it or record again.";
    }
    const fail = text => { failed = text; if (recording) { recording = false; stopClock(); endRecorder(); } };

    const listen = () => {
      let part = "";
      voice = new Recognition();
      voice.lang = "en-GB";
      voice.continuous = true;
      voice.interimResults = true;
      voice.onresult = e => {
        const now = Date.now();
        if (now - lastWord > 5000) pauses++;     // a silence of more than five seconds
        lastWord = now;
        part = Array.from(e.results, x => x[0].transcript.trim()).join(" ");
        heard.textContent = `${saved} ${part}`.trim();
      };
      voice.onerror = e => {
        if (e.error === "no-speech" || e.error === "aborted") return;
        fail(e.error === "not-allowed" || e.error === "service-not-allowed" ? "The microphone is blocked. Allow it for this website in your browser, then try again."
          : e.error === "audio-capture" ? "No microphone was found. Connect one and try again."
          : "The voice service did not answer. Check your internet and try again.");
      };
      voice.onend = () => {
        saved = `${saved} ${part}`.trim();
        part = "";
        if (recording) setTimeout(() => recording ? listen() : done(), 150);   // the browser stops after a silence
        else done();
      };
      voice.start();
    };

    mic.addEventListener("click", async () => {
      if (recording) { stop(); return; }
      mic.disabled = true;
      send.disabled = true;
      forget();
      saved = failed = heard.textContent = "";
      pauses = 0;
      recorder = null;
      if (canRecord) {
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true }), chunks = [];
          if (!mic.isConnected) { stream.getTracks().forEach(t => t.stop()); return; }
          recorder = new MediaRecorder(stream);
          recorder.ondataavailable = e => chunks.push(e.data);
          recorder.onstop = () => {
            stream.getTracks().forEach(t => t.stop());
            if (!player.isConnected || failed) return;
            url = URL.createObjectURL(new Blob(chunks, { type: recorder.mimeType }));
            const audio = document.createElement("audio");
            audio.controls = true;
            audio.src = url;
            player.replaceChildren(audio);
          };
          recorder.start();
        } catch (e) {
          failed = e.name === "NotFoundError" ? "No microphone was found. Connect one and try again." : "The microphone is blocked. Allow it for this website in your browser, then try again.";
          done();
          return;
        }
      }
      recording = true;
      began = lastWord = Date.now();
      mic.disabled = false;
      mic.textContent = "Stop recording";
      note.textContent = "Recording. Answer all three questions.";
      stopClock = countdown(TALK_SECONDS, stop);
      listen();
    });
    send.addEventListener("click", () => run(send, () => finish({ text: saved, seconds, pauses })));
  },
};

// ---------------------------------------------------------------- results

function showResult(section, result) {
  const { band, score, review } = result, name = key => SECTIONS[key][0], need = state.goal ? Math.min(10, Math.ceil((Math.min(state.goal, TOP) - 2) * 25) / 10) : 0;
  const parts = (list, max) => `<div class="parts">${Object.entries(list).map(([name, v]) =>
    `<div><strong>${name}</strong>${bar(v, max)}<span class="count">${v} / ${max}</span></div>`).join("")}</div>`;
  const notes = list => list.length ? `<h2 class="group">What to improve</h2><ul>${list.map(n => `<li>${safe(n)}</li>`).join("")}</ul>` : "";
  // In the full exam, go on to the next section. After the last one, show the overall band.
  const next = queue?.length ? `<button class="go" data-start="${queue[0]}">Next: ${name(queue[0])}</button>`
    : `<button class="go" data-page="home">Back to home</button>`;
  if (queue) runBands.push(band);
  const average = Math.floor(runBands.reduce((a, b) => a + b, 0) / runBands.length * 2 + 0.5) / 2;     // to the nearest half band
  const total = queue && !queue.length ? `<div><span class="big">${average.toFixed(1)}</span><br>overall band</div>` : "";
  let body;
  if (section === "writing") {
    body = parts(review.parts, 10) + notes(review.notes) + `<h2 class="group">Your text</h2><p class="lead">${safe(review.text) || "Nothing was written."}</p>
      <p class="hint">A program compares your English with thousands of essays that already have a band, and checks the topic. It is careful, so your real band can be a little higher. It cannot judge how good your ideas are.</p>`;
  } else if (section === "speaking") {
    body = parts(review.parts, 10) + notes(review.notes) + `<h2 class="group">What we heard</h2><p class="lead">${safe(review.text) || "Nothing was heard."}</p>
      <p class="hint">A program scores the words your browser heard. It is careful, so your real band can be a little higher. It cannot judge your pronunciation or how good your ideas are.</p>`;
  } else {
    const why = state.style !== "answers";
    body = `<ul class="review">${review.map((r, i) => {
      const answer = `<p>Right answer: <strong>${safe(r.answer)}</strong></p>${why ? `<p class="source">${safe(r.source || "The text does not say this.")}</p>` : ""}`;
      return `<li><span class="mark" aria-label="${r.mark} marks">${r.mark}</span><div><p><strong>${i + 1}. ${safe(r.question)}</strong></p>
        <p>Your answer: ${safe(r.given) || "none"}</p>${r.mark === 1 && !why ? "" : state.style === "try" && r.mark < 1
          ? `<button type="button" class="plain" data-show>Show the answer</button><div hidden>${answer}</div>` : answer}</div></li>`;
    }).join("")}</ul>`;
  }
  show(`<h1>${name(section)}: result</h1>
    <div class="result"><div><span class="big">${band.toFixed(1)}</span><br>band</div><div><span class="big">${score}</span><br>marks out of 10</div>${total}</div>
    ${need ? `<p class="lead">${score >= need ? "You reached your goal in this section." : `You need ${need} marks for band ${Math.min(state.goal, TOP).toFixed(1)}.`}</p>` : ""}
    ${body}<div class="row">${next}</div>`, "BAND\n" + band.toFixed(1));
  scrollTo(0, 0);
}

app.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  if ("full" in b.dataset) { queue = Object.keys(SECTIONS); runBands = []; b.dataset.start = queue[0]; }
  if (b.dataset.start) run(b, async () => { await start(b.dataset.start); if (queue?.[0] === b.dataset.start) queue.shift(); });
  if (b.dataset.page) { if (location.hash === "#" + b.dataset.page) openPage(); else location.hash = b.dataset.page; }
  if ("quit" in b.dataset) leave();
  if ("show" in b.dataset) { b.nextElementSibling.hidden = false; b.remove(); }
});
app.addEventListener("input", e => { if (e.target.matches(".answer")) checkLength(e.target); });
addEventListener("hashchange", openPage);
addEventListener("beforeunload", e => { if (busy) e.preventDefault(); });

async function startMain() {
  try { state = await API("state"); openPage(); badges(state.news); await startMocks(); } catch (error) { problem(error); }
}
