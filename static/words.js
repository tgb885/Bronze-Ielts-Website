// Band Vocabulary: the lists, one page for each word with five exercises, and words that the candidate adds.
// Addresses: #words, #words-7 (Band 7), #words-w7 (its Writing topics), #words-w7.3 (topic 3), #words-w7.3.5 (word 5), #words-add
const wordLists = {};                          // the lists that are already loaded
const FULL = 5;                                // exercises in each word
const SPEAKER = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 9h4l5-5v16l-5-5H3z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18 5.5a9 9 0 0 1 0 13" fill="none"/></svg>';
const kindOf = w => ({ adj: "adjective" })[w.pos] || w.pos;
const doneIn = (list, w) => [1, 2, 3, 4, 5].filter(n => list.work[w.id]?.[n] !== undefined).length;
const wordHash = (list, i) => `words-${list.key}.${Math.floor(i / 10) + 1}.${i % 10 + 1}`;
const trail = links => `<p class="trail">${links.map(([hash, name]) => `<a href="#${hash}">${safe(name)}</a>`).join(" / ")}</p>`;
const countText = (done, total) => done ? `${done} of ${total} words done` : `${total} ${total === 1 ? "word" : "words"}`;

// Writes a sentence with the word in blue ink.
function blue(text, ...patterns) {
  let marks = [];
  for (const p of patterns.filter(Boolean)) for (const m of text.matchAll(new RegExp(p, "gi"))) if (!marks.some(([a, b]) => m.index < b && m.index + m[0].length > a)) marks.push([m.index, m.index + m[0].length]);
  marks = marks.sort((a, b) => a[0] - b[0]);
  let out = "", at = 0;
  for (const [a, b] of marks) { out += safe(text.slice(at, a)) + `<b class="ink">${safe(text.slice(a, b))}</b>`; at = b; }
  return out + safe(text.slice(at));
}

// A button that reads something out. Our words have recordings. The browser itself reads the words that a candidate adds.
const sayButton = (label, file, text, lang = "en-GB") => `<button type="button" class="plain say-it" ${file ? `data-file="${file}" ` : ""}data-read="${safe(text)}" data-lang="${lang}">${SPEAKER}<span>${label}</span></button>`;
function sayButtons() {
  const player = new Audio();
  const quiet = () => { player.pause(); window.speechSynthesis?.cancel(); app.querySelectorAll(".say-it.on").forEach(b => b.classList.remove("on")); };
  player.addEventListener("ended", quiet);
  app.querySelectorAll(".say-it").forEach(b => b.addEventListener("click", async () => {
    const again = b.classList.contains("on");
    quiet();
    if (again) return;
    b.classList.add("on");
    if (b.dataset.file) {
      try {
        const url = await AUDIO("words/" + b.dataset.file + ".mp3");
        if (!b.classList.contains("on")) return;
        player.src = url;
        await player.play();
        return;
      } catch (e) { if (e.name === "AbortError" || !b.classList.contains("on")) return; }      // no recording: the browser reads it
    }
    if (!window.speechSynthesis) { b.classList.remove("on"); b.querySelector("span").textContent = "No sound. Try again"; return; }
    const speech = new SpeechSynthesisUtterance(b.dataset.read), voices = speechSynthesis.getVoices();
    speech.lang = b.dataset.lang;
    speech.voice = voices.find(v => v.lang.replace("_", "-") === b.dataset.lang) || null;
    speech.rate = 0.9;
    speech.onend = speech.onerror = () => b.classList.remove("on");
    speechSynthesis.speak(speech);
  }));
  return quiet;
}

async function wordPage(draw) {
  const asked = location.hash;
  try {
    await draw(() => location.hash === asked && !busy);
    if (location.hash === asked) scrollTo(0, 0);
  } catch (error) { if (location.hash === asked) { if (!find("h1")) show("<h1>Band Vocabulary</h1>", "WORDS"); problem(error); } }
}
const getList = async key => wordLists[key] ??= await API("words_list", { key });

pages.words = part => wordPage(async here => {
  if (!part) return wordMenu(here);
  if (part === "add") return addPage();
  if (/^[6-9]$/.test(part)) return bandPage(Number(part), here);
  const [key, topic, number] = part.split(".");
  if (!/^([ws][6-9]|r|a|own)$/.test(key)) return wordMenu(here);
  const list = await getList(key);
  if (!here()) return;
  if (key === "own") return topic && list.words[topic - 1] ? wordCard(list, topic - 1) : ownPage(list);
  const i = (topic - 1) * 10 + (number - 1);
  if (number && list.words[i]) wordCard(list, i);
  else if (topic && list.words[(topic - 1) * 10]) topicPage(list, Number(topic));
  else listPage(list);
});

const tile = (hash, title, small) => `<button data-page="${hash}"><span>${safe(title)}</span><small>${safe(small)}</small></button>`;
async function wordMenu(here) {
  const menu = await API("words_menu");
  if (!here()) return;
  const sum = (sets, name) => sets.reduce((n, s) => n + s[name], 0), of = band => menu.sets.filter(s => s.band === band);
  const [regular, advanced] = of(0);
  show(`${BRUSH}<h1>Band Vocabulary</h1>
    <p class="lead">Choose a band. Every word has an easy English description, the Bengali meaning, examples, British and American sound, and five exercises.</p>
    <div class="lessons">${[6, 7, 8, 9].map(b => tile("words-" + b, "Band " + b, "Writing and Speaking, " + countText(sum(of(b), "done"), sum(of(b), "total")))).join("")}
      ${[regular, advanced].map(s => tile("words-" + s.key, s.title, `${s.about.replace(/\.$/, "")}, ${countText(s.done, s.total)}`)).join("")}
      ${tile("words-add", "+ Add vocabulary", "Add a word of your own")}
      ${menu.own.total ? tile("words-own", "My words", countText(menu.own.done, menu.own.total)) : ""}</div>
    <p class="hint">IELTS has no official word list for each band. These words fit the level of the band, but words alone do not give a band. Use them only where they fit.</p>`, "WORDS");
}

async function bandPage(band, here) {
  const menu = await API("words_menu");
  if (!here()) return;
  show(`${BRUSH}${trail([["words", "Band Vocabulary"]])}<h1>Band ${band}</h1>
    <div class="lessons two">${menu.sets.filter(s => s.band === band).map(s => tile("words-" + s.key, s.skill === "writing" ? "Writing" : "Speaking", `${s.about.replace(/\.$/, "")}, ${countText(s.done, s.total)}`)).join("")}</div>`, "BAND\n" + band);
}

const listTrail = list => [["words", "Band Vocabulary"], ...(list.band ? [["words-" + list.band, "Band " + list.band]] : [])];
const board = list => list.band ? "BAND\n" + list.band : "WORDS";
function listPage(list) {
  const topics = [];
  for (let i = 0; i < list.words.length; i += 10) topics.push(list.words.slice(i, i + 10));
  show(`${trail(listTrail(list))}<h1>${safe(list.title)}</h1>
    <ol class="topics">${topics.map((words, n) => {
      const done = words.filter(w => doneIn(list, w) === FULL).length;
      return `<li><button type="button" class="plain" data-page="words-${list.key}.${n + 1}"><strong>${n + 1}. ${safe(words[0].topic)}</strong><small>${words.slice(0, 4).map(w => safe(w.word)).join(", ")}…</small><span class="count">${done} / ${words.length}</span></button></li>`;
    }).join("")}</ol>`, board(list));
}

const wordRow = (list, w, hash) => {
  const done = doneIn(list, w);
  return `<li><button type="button" class="plain" data-page="${hash}"><strong class="ink">${safe(w.word)}</strong><small>${safe(w.mean)}</small><span class="count">${done === FULL ? "Done" : `${done} / ${FULL}`}</span></button></li>`;
};
function topicPage(list, n) {
  const from = (n - 1) * 10;
  show(`${trail([...listTrail(list), ["words-" + list.key, list.title]])}<h1>${safe(list.words[from].topic)}</h1>
    <ol class="topics words">${list.words.slice(from, from + 10).map((w, i) => wordRow(list, w, wordHash(list, from + i))).join("")}</ol>`, board(list));
}

// ---------------------------------------------------------------- one word

function exercises(w) {
  const word = `<b class="ink">${safe(w.word)}</b>`, speak = w.skill === "speaking", write = speak ? "Say" : "Write";
  return [
    [speak ? "Say Example 1 aloud three times." : "Write Example 1 again, but change one detail.", w.ex1],
    [speak ? "Say the full sentence, with the missing words." : "Complete the sentence.", w.gap],
    w.normal ? [`${speak ? "Say it again, but better" : "Write it better"}. Use ${word}.`, w.normal] : [`${speak ? "Ask" : "Write"} a question with ${word}.`, ""],
    [`${speak ? "Answer the question in your own words" : "Write your own sentence for this task"}. Use ${word}.`, w.task],
    speak ? [`Go up: talk for 30 seconds. Use ${word}${w.pair ? ` and <b class="ink">${safe(w.pair)}</b>` : ""}.`, ""]
      : [w.pair ? `Go up: write two linked sentences with ${word} and <b class="ink">${safe(w.pair)}</b>.` : `Go up: write two linked sentences. Use ${word} in one of them.`, ""],
  ];
}

function wordCard(list, i) {
  const w = list.words[i], saved = list.work[w.id] || {}, speak = w.skill === "speaking", own = list.key === "own";
  const file = part => w.audio ? `${w.id}-${part}` : "", ink = text => blue(text, w.find), hash = n => own ? `words-own.${n + 1}` : wordHash(list, n);
  const Recognition = speak && (window.SpeechRecognition || window.webkitSpeechRecognition);
  const box = (n, label, rows) => `<textarea id="w${n}" name="text" rows="${rows}" maxlength="400" autocomplete="off" spellcheck="false" ${label}>${safe(saved[n] ?? "")}</textarea>`;
  const topic = Math.floor(i / 10) + 1;
  show(`${trail(own ? [["words", "Band Vocabulary"], ["words-own", "My words"]] : [...listTrail(list), ["words-" + list.key, list.title], [`words-${list.key}.${topic}`, w.topic]])}
    <article class="word">
      <div class="headword"><h1 class="ink">${safe(w.word)}</h1><p>${safe(kindOf(w))}</p></div>
      <div class="sounds">${sayButton("British", file("uk"), w.word)}${sayButton("American", file("us"), w.word, "en-US")}
        ${w.american ? `<p>American spelling: <strong>${safe(w.american)}</strong></p>` : ""}</div>
      <p class="meaning">${safe(w.mean)}</p>
      <p class="bengali" lang="bn">${safe(w.bn)}</p>
      <h2>Examples</h2>
      <p class="sentence">${ink(w.ex1)}</p><p class="sentence">${ink(w.ex2)}</p>
      <form data-part="0"><label for="w0">Your sentence</label>${box(0, "", 2)}<div class="row"><button class="plain">Check and save</button></div><div class="reply" role="status"></div></form>
      ${w.example ? `<h2>${speak ? "Speaking" : "Writing"} example</h2><p>${speak ? "Question" : "Task"}: ${safe(w.task)}</p><p class="sentence">${ink(w.example)}</p>${speak ? `<div class="sounds">${sayButton("Hear the answer", file("s"), w.example)}</div>` : ""}` : ""}
      <h2>${speak ? "Speaking" : "Writing"}: 5 exercises</h2>
      ${speak ? `<p class="hint">${Recognition ? "Press Speak and say your answer. Your browser turns it into text. You can also type." : "This browser cannot turn speech into text. Say your answer aloud, then type it. In Google Chrome you can speak."}</p>` : ""}
      <ol class="tasks">${exercises(w).map(([ask, text], n) => `<li${saved[n + 1] !== undefined ? ' class="done"' : ""}><form data-part="${n + 1}"><p id="ask${n + 1}">${ask}</p>${text ? `<p class="sentence" id="text${n + 1}">${n === 1 ? safe(text).replace("__________", '<span class="blank">?</span>') : n ? safe(text) : ink(text)}</p>` : ""}
        ${n === 1 ? `<input id="w2" name="text" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="80" aria-labelledby="ask2" value="${safe(saved[2] ?? "")}">` : box(n + 1, `aria-labelledby="ask${n + 1}"`, n === 4 ? 3 : 2)}
        <div class="row">${Recognition ? '<button type="button" class="plain" data-speak>Speak</button>' : ""}<button class="go">Check</button></div><div class="reply" role="status"></div></form></li>`).join("")}</ol>
      <h2>Listening example</h2>
      ${w.normal ? `<p class="hint">Hear how the normal sentence goes up.</p><dl class="goesup"><dt>A. Normal</dt><dd><p>${safe(w.normal)}</p>${sayButton("Play A", file("a"), w.normal)}</dd><dt>B. With this word</dt><dd><p>${ink(w.better)}</p>${sayButton("Play B", file("b"), w.better)}</dd></dl>`
        : `<div class="sounds">${sayButton("Example 1", "", w.ex1)}${sayButton("Example 2", "", w.ex2)}</div>`}
    </article>
    <div class="row turn">${i ? `<button type="button" class="plain" data-page="${hash(i - 1)}">Previous word</button>` : ""}${list.words[i + 1] ? `<button type="button" class="go" data-page="${hash(i + 1)}">Next word</button>` : `<button type="button" class="go" data-page="${own ? "words-own" : "words-" + list.key}">Back to the list</button>`}
      ${own ? '<button type="button" class="plain" id="drop">Remove this word</button>' : ""}</div>`, w.word.length > 14 ? board(list) : w.word.toUpperCase());

  const quiet = sayButtons();
  let ear = null, talking = null;
  const stopEar = async () => {
    if (!ear) return;
    const old = ear, button = talking;
    ear = talking = null;
    button.textContent = "Saving…";
    const { text } = await old.stop();
    if (!button.isConnected) return;
    if (text) button.form.elements.text.value = text;
    button.textContent = "Speak again";
  };
  cleanUp = () => { quiet(); ear?.kill(); };
  app.querySelectorAll("[data-speak]").forEach(b => b.addEventListener("click", async () => {
    if (talking === b) { stopEar(); return; }
    await stopEar();
    quiet();
    const input = b.form.elements.text, reply = b.form.querySelector(".reply");
    talking = b;
    const began = Date.now(), clock = setInterval(() => { if (talking === b && b.isConnected) b.textContent = `Stop (${Math.round((Date.now() - began) / 1000)} s)`; else clearInterval(clock); }, 500);
    b.textContent = "Stop (0 s)";
    input.value = reply.textContent = "";
    b.form.dataset.spoken = "1";
    ear = ears((text, failed) => { if (talking !== b) return; if (failed) { reply.textContent = failed; stopEar(); } else input.value = text; });
  }));
  app.querySelectorAll(".word form").forEach(form => {
    const part = Number(form.dataset.part), reply = form.querySelector(".reply");
    form.elements.text.addEventListener("input", () => { if (!ear) delete form.dataset.spoken; });
    form.addEventListener("submit", async e => {
      e.preventDefault();
      if (talking?.form === form) await stopEar();
      const button = form.querySelector(".row button:last-child");
      const label = button.textContent;
      button.disabled = true;
      try {
        const tries = Number(form.dataset.tries || 0) + 1, spoken = Boolean(form.dataset.spoken);
        const r = await API("words_check", { word: w.id, part, text: form.elements.text.value, spoken, tries });
        form.dataset.tries = r.ok ? 0 : tries;
        if (r.ok) { (list.work[w.id] ??= {})[part] = r.text; form.closest("li")?.classList.add("done"); }
        const all = r.ok && part && doneIn(list, w) === FULL;
        reply.innerHTML = `<p class="verdict ${r.ok ? "yes" : "no"}">${r.ok ? part ? all ? "Right. All five are done." : "Right." : "Saved." : "Not yet."}</p>
          ${[...r.must, ...r.notes].length ? `<ul>${[...r.must, ...r.notes].map(t => `<li>${safe(t)}</li>`).join("")}</ul>` : ""}
          ${r.model ? `<p>${part === 2 ? "The full sentence" : "Our answer"}: ${ink(r.model)}</p>` : ""}`;
      } catch (error) { reply.innerHTML = `<p class="verdict no">${safe(error.message)}</p>`; }
      button.disabled = false;
      button.textContent = label;
    });
  });
  find("#drop")?.addEventListener("click", e => {
    if (!e.target.dataset.sure) { e.target.dataset.sure = "1"; e.target.textContent = "Press again to remove it"; return; }
    run(e.target, async () => { await API("words_remove", { word: w.id }); delete wordLists.own; location.hash = "words-own"; });
  });
}

// ---------------------------------------------------------------- the candidate's own words

function ownPage(list) {
  show(`${trail([["words", "Band Vocabulary"]])}<h1>My words</h1>
    ${list.words.length ? `<ol class="topics words">${list.words.map((w, i) => wordRow(list, w, `words-own.${i + 1}`)).join("")}</ol>` : '<p class="lead">You have not added a word yet.</p>'}
    <div class="row"><button type="button" class="go" data-page="words-add">+ Add vocabulary</button></div>`, "MY\nWORDS");
}

function addPage() {
  show(`${trail([["words", "Band Vocabulary"]])}<h1>Add vocabulary</h1>
    <p class="lead">Write a word. We look for it in a dictionary first, so only real words get into your list.</p>
    <form id="look"><label for="new">Word or short phrase</label><div class="lookup"><input id="new" name="word" maxlength="42" autocomplete="off" autocapitalize="none" spellcheck="false" required><button class="go">Check the word</button></div></form>
    <div id="found" role="status"></div>`, "ADD\nWORDS");
  const look = find("#look"), box = find("#found");
  const search = word => run(look.querySelector("button"), async () => {
    const r = await API("words_look", { word });
    if (r.found) { look.elements.word.value = r.word; addForm(box, r); return; }
    box.innerHTML = `<p class="verdict no">“${safe(r.word)}” is not in the dictionary.</p>${r.near.length ? `<p>Did you mean one of these?</p><div class="near">${r.near.map(x => `<button type="button" class="plain" data-near="${safe(x)}">${safe(x)}</button>`).join("")}</div>` : "<p>Check the spelling and try again.</p>"}`;
    box.querySelectorAll("[data-near]").forEach(b => b.addEventListener("click", () => { look.elements.word.value = b.dataset.near; search(b.dataset.near); }));
  });
  look.addEventListener("submit", e => { e.preventDefault(); search(look.elements.word.value); });
}

function addForm(box, r) {
  const kinds = { noun: "noun", verb: "verb", adj: "adjective", adverb: "adverb", phrase: "phrase or other" };
  const first = r.senses[0], field = (name, label, value, hint = "", more = "") => `<label for="n-${name}">${label}</label><input id="n-${name}" name="${name}" maxlength="${name === "bn" ? 120 : 200}" autocomplete="off" value="${safe(value)}" ${more}>${hint ? `<p class="hint">${hint}</p>` : ""}`;
  const examples = s => [...(s?.examples || []), ...r.examples, "", ""].slice(0, 2), start = examples(first);
  box.innerHTML = `<p class="verdict yes">“${safe(r.word)}” is a real word.</p>
    <div class="sounds">${sayButton("British", "", r.word)}${sayButton("American", "", r.american, "en-US")}${r.american !== r.word ? `<p>American spelling: <strong>${safe(r.american)}</strong></p>` : ""}</div>
    <form id="add">
      ${r.senses.length ? `<fieldset><legend>Which meaning do you want?</legend><div class="choices senses">${r.senses.map((s, i) => `<label class="text"><input type="radio" name="sense" value="${i}"${i ? "" : " checked"}><strong>${kinds[s.pos]}</strong><span>${safe(s.mean)}</span></label>`).join("")}</div></fieldset>`
        : '<p class="lead">The dictionary has this word, but no English description. Please write one.</p>'}
      <fieldset><legend>Where will you use it?</legend><div class="choices">${[["writing", "Writing"], ["speaking", "Speaking"]].map(([v, t], i) => `<label><input type="radio" name="skill" value="${v}"${i ? "" : " checked"}><strong>${t}</strong></label>`).join("")}</div></fieldset>
      <label for="n-pos">Kind of word</label><select id="n-pos" name="pos">${Object.entries(kinds).map(([v, t]) => `<option value="${v}"${v === (first?.pos || "phrase") ? " selected" : ""}>${t}</option>`).join("")}</select>
      ${field("mean", "English description", first?.mean || "", "This comes from the dictionary. Make it easier in your own words if you like.", "required")}
      ${field("bn", "Bengali meaning", r.bn, r.bn ? "Read it and correct it if it does not fit your meaning." : "Write it in Bengali letters.", 'lang="bn" required')}
      ${field("ex1", "Example 1", start[0], "", "required")}${field("ex2", "Example 2", start[1], "Both examples must use the word.", "required")}
      <h2 class="group">Normal sentence and better sentence</h2><p class="hint">You can leave these two empty.</p>
      ${field("normal", "A. Normal, without the word", "")}${field("better", "B. With this word", "")}
      <p class="limit" id="wrong" role="alert"></p>
      <div class="row"><button class="go">Add to my words</button></div></form>
    <p class="hint">Descriptions: WordNet, Princeton University. Bengali: BengaliDictionary by Minhas Kamal. Some examples are from Wikipedia, CC BY-SA.</p>`;
  const form = box.querySelector("#add"), quiet = sayButtons();
  cleanUp = quiet;
  form.addEventListener("change", e => {
    if (e.target.name !== "sense") return;
    const s = r.senses[e.target.value], [a, b] = examples(s);
    form.elements.pos.value = s.pos;
    form.elements.mean.value = s.mean;
    form.elements.ex1.value = a;
    form.elements.ex2.value = b;
  });
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const button = form.querySelector(".go"), data = Object.fromEntries(new FormData(form));
    button.disabled = true;
    try {
      const { id } = await API("words_add", { ...data, word: r.word });
      delete wordLists.own;
      const list = await getList("own");
      location.hash = `words-own.${list.words.findIndex(w => w.id === id) + 1}`;
    } catch (error) { form.querySelector("#wrong").textContent = error.message; button.disabled = false; }
  });
  box.querySelector(".verdict").scrollIntoView({ block: "start", behavior: "smooth" });
}
