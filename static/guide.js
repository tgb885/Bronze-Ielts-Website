// The lessons for Reading and Listening. All their text is in guide.json.
// In a passage or an audio text, [[ ]] marks the sentence that holds the answer.
let guide = null;
const plain = text => text.replace(/\[\[|\]\]/g, "");
const evidence = text => text.match(/\[\[([\s\S]*?)\]\]/)[1];
const BLANK = `<span class="blank">?</span>`;

function lessonText(text, marked) {
  return `<div class="text">${safe(marked ? text : plain(text)).replace(/\[\[/g, "<mark>").replace(/\]\]/g, "</mark>").split("\n").map(p => `<p>${p.replace(/^([A-Z][a-z]+:)/, "<strong>$1</strong>")}</p>`).join("")}</div>`;
}

function lessonPicture(item) {
  if (item.svg) return `<figure>${item.svg}</figure>`;          // our own drawing from guide.json
  if (!item.table) return "";
  const cell = c => safe(c).replace("_____", BLANK);
  return `<div class="scroll"><table><thead><tr>${item.table.head.map(h => `<th scope="col">${safe(h)}</th>`).join("")}</tr></thead><tbody>${
    item.table.rows.map(r => `<tr><th scope="row">${cell(r[0])}</th>${r.slice(1).map(c => `<td>${cell(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

const limitText = item => item.rule ? `<p class="hint">${safe(item.rule)}</p>` : item.limit ? `<p class="hint">Write no more than ${["", "one word", "two words", "three words"][item.limit]}${/^\d+$/.test(item.answers[0]) ? " or a number" : ""}.</p>` : "";
const solution = item => `<ol class="solve">${item.steps.map(s => `<li>${safe(s)}</li>`).join("")}</ol>
  <p class="answer-line">Answer: <strong>${safe(item.answers[0])}</strong></p><p>${safe(item.why)}</p>`;

function example(item, i) {
  const hide = state.style === "try";                           // “Let me think first” in Customization
  return `<article class="example"><h3>Example ${i + 1}</h3>${lessonText(item.text, !hide)}${lessonPicture(item)}
    <p class="ask">${safe(item.question)}</p>${limitText(item)}
    ${item.options ? `<ul class="plain-list">${item.options.map(o => `<li>${safe(o)}</li>`).join("")}</ul>` : ""}
    ${hide ? `<button type="button" class="plain go" data-show>Show how to solve it</button><div hidden><p>Look here: <mark>${safe(evidence(item.text))}</mark></p>${solution(item)}</div>` : solution(item)}</article>`;
}

function exercise(item, i) {
  return `<form class="example" data-exercise="${i}"><h3>${safe(item.title || `Exercise ${i + 1}`)}</h3>${item.about ? `<p>${safe(item.about)}</p>` : ""}${item.audio ? `${playButton(item.audio)}<div class="text" hidden></div>` : lessonText(item.text)}${lessonPicture(item)}
    ${item.options ? `<fieldset class="item"><legend class="ask">${safe(item.question)}</legend><div class="choices">${item.options.map(o =>
        `<label class="text"><input type="radio" name="given" value="${safe(o)}" required>${safe(o)}</label>`).join("")}</div></fieldset>`
      : `<label class="ask" for="ex${i}">${safe(item.question)}</label>${limitText(item)}<input id="ex${i}" name="given" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="80" required>`}
    <div class="row"><button class="go">Check my answer</button></div><div class="reply" role="status"></div></form>`;
}

// A button that plays one clip. The same button stops it.
const playButton = (file, label = "Play the audio") => `<button type="button" class="plain play" data-audio="${file}">${label}</button>`;

// First wrong answer: a hint and another try. After that, or when it is right: the full explanation.
function checkExercise(form, item) {
  const given = new FormData(form).get("given").trim(), reply = form.querySelector(".reply");
  const same = text => text.toLowerCase().replace(/[.,!?]/g, "").replace(/\s+/g, " ").trim();
  const bare = text => same(text).replace(/^[£$]\s*/, "").replace(/^(a|an|the) /, "").replace(/(?<=\d)[ -](?=\d)/g, "");
  const long = item.limit && wordCount(given) > item.limit;
  const right = !long && item.answers.some(a => item.options ? a === given : bare(a) === bare(given));
  if (!right && !form.dataset.tried) {
    form.dataset.tried = "1";
    reply.innerHTML = `<p class="verdict no">${long ? `Too long. The limit is ${item.limit} ${item.limit === 1 ? "word" : "words"}.` : "Not yet. Try once more."}</p><p>${safe(item.hint)}</p>`;
    return;
  }
  form.querySelectorAll("input, button:not([data-audio])").forEach(x => { x.disabled = true; });
  form.querySelector(".text").outerHTML = lessonText(item.text, true);
  reply.innerHTML = `<p class="verdict ${right ? "yes" : "no"}">${right ? "Right. Here is why." : "Not this time. Here is how to solve it."}</p>${solution(item)}`;
}

const lessonLinks = types => `<div class="lessons">${types.map(t =>
  `<button type="button" data-page="reading-${t.id}"><span>${safe(t.name)}</span><small>${safe(t.look)}</small></button>`).join("")}</div>`;

function readingHome() {
  const name = id => guide.types.find(t => t.id === id).name, done = state.results.reading;
  show(`<h1>Reading</h1><p class="lead">First learn how each question works. Then take the test.</p>
    <h2 class="part">Short introduction</h2>
    <dl class="facts"><div><dt>Time</dt><dd>60 <span>minutes</span></dd></div><div><dt>Questions</dt><dd>40</dd></div><div><dt>Passages</dt><dd>3</dd></div></dl>
    <p class="lead">This is the real IELTS Reading test. Each right answer gives one mark, and wrong answers do not take marks away. There is no extra time to copy your answers, and wrong spelling loses the mark. The practice test on this website is shorter: one passage, 10 questions and 15 minutes.</p>
    <h2 class="part">The three passages</h2>
    <div class="passages">${guide.passages.map(p => `<section><h3>${safe(p.name)}</h3><p><strong>${safe(p.count)}</strong></p><p>${safe(p.level)}</p><p>Try to finish in ${p.minutes} minutes.</p>
      <p class="hint">Often here:</p><ul>${p.often.map(id => `<li><a href="#reading-${id}">${safe(name(id))}</a></li>`).join("")}</ul></section>`).join("")}</div>
    <p class="hint">Any type of question can come in any passage. In General Training, the first two parts have several shorter texts.</p>
    <h2 class="part">What the questions look like</h2><p class="lead">Choose one to learn it. Each lesson has 3 solved examples and 2 exercises.</p>
    ${BRUSH}${lessonLinks(guide.types)}
    <p class="hint">The real test also has multiple choice, summaries and Yes, No or Not given questions.</p>
    <section class="about"><h2>Reading test</h2><p>${done ? `Your last band is <strong>${done.band.toFixed(1)}</strong>. ` : ""}${SECTIONS.reading[1]} You have ${MINUTES} minutes, and the clock starts at once.</p>
      <button type="button" class="go" data-start="reading">Start the test</button></section>`, "READING");
}

const list = items => `<ul>${items.map(x => `<li>${safe(x)}</li>`).join("")}</ul>`;
const pairList = pairs => `<ul class="pairs">${pairs.map(([a, b, same]) =>
  `<li><span>${safe(a)}</span><b class="${same ? "yes" : "no"}">${same ? "same" : "not the same"}</b><span>${safe(b)}</span></li>`).join("")}</ul>`;
const mistakeList = items => `<ul class="mistakes">${items.map(([bad, good]) => `<li><strong>${safe(bad)}</strong> ${safe(good)}</li>`).join("")}</ul>`;
const stepList = items => `<ol class="solve">${items.map(s => `<li>${safe(s)}</li>`).join("")}</ol>`;

function watchExercises(items) {
  app.querySelectorAll("[data-exercise]").forEach(form => form.addEventListener("submit", e => {
    e.preventDefault();
    checkExercise(form, items[form.dataset.exercise]);
  }));
}

function lesson(t) {
  const next = guide.types[guide.types.indexOf(t) + 1];
  const compare = (title, x) => `<section><h3>${title}</h3><p class="hint">Passage</p><p>${safe(x.text)}</p><p class="hint">Question</p><p>${safe(x.question)}</p>
    <p>Answer: <strong>${safe(x.answer)}</strong></p><p>${safe(x.note)}</p></section>`;
  show(`<div class="lesson"><p><a href="#reading">Back to Reading</a></p><h1>${safe(t.name)}</h1>
    <h2 class="part">What is it?</h2><p>${safe(t.what)}</p>
    <h2 class="part">Where does it come from?</h2>${list(t.where)}
    <h2 class="part">Easy and hard questions</h2><div class="passages two">${compare("Easy", t.easy)}${compare("Hard", t.hard)}</div>
    <h2 class="part">The paraphrasing trap</h2><p>Paraphrasing means saying the same thing with other words. ${safe(t.trap.say)}</p>
    ${pairList(t.trap.pairs)}
    <h2 class="part">Common mistakes</h2>${mistakeList(t.mistakes)}
    <h2 class="part">How to solve it</h2>${stepList(t.steps)}
    <h2 class="part">3 examples, step by step</h2>${t.examples.map(example).join("")}
    <h2 class="part">2 exercises for you</h2>${t.exercises.map(exercise).join("")}
    <div class="row">${next ? `<button type="button" class="go" data-page="reading-${next.id}">Next: ${safe(next.name)}</button>` : ""}
      <button type="button" class="${next ? "plain" : "go"}" data-page="reading">Back to Reading</button></div></div>`, t.led);
  watchExercises(t.exercises);
}

// ---------------------------------------------------------------- Listening

function listeningHome() {
  const done = state.results.listening;
  show(`<h1>Listening</h1><p class="lead">First learn how each part works. Then take the test.</p>
    <h2 class="part">Short introduction</h2>
    <dl class="facts"><div><dt>Time</dt><dd>30 <span>minutes</span></dd></div><div><dt>Questions</dt><dd>40</dd></div><div><dt>Parts</dt><dd>4</dd></div><div><dt>You hear it</dt><dd>1 <span>time</span></dd></div></dl>
    <p class="lead">This is the real IELTS Listening test. It is on a computer, so you type each answer while you listen. At the end you have 2 minutes to check. About 23 right answers out of 40 give band 6.0.</p>
    <h2 class="part">Rules that save marks</h2>${mistakeList(guide.rules.map(([a, b]) => [a + ".", b]))}
    <h2 class="part">The four modules</h2><p class="lead">There is one module for each part of the test. The speakers get faster from module to module, as in the real test.</p>
    ${BRUSH}<div class="lessons two">${guide.modules.map(m =>
      `<button type="button" data-page="listening-${m.id}"><span>${safe(m.name)}</span><small>${safe(m.look)}</small></button>`).join("")}</div>
    <p class="hint">Any type of question can come in any part of the test.</p>
    <h2 class="part">Practise with real voices</h2><p class="lead">Almost all voices on this website are made by a computer. Listen to real people too, for about 10 minutes a day. These links open the official websites.</p>
    <div class="passages two"><section><h3>BBC: 6 Minute English</h3><p>Two people talk about one topic for six minutes. British voices, close to Part 3.</p><p><a href="https://www.bbc.co.uk/programmes/p02pc9tn" target="_blank" rel="noopener">Listen on the BBC website</a></p></section>
      <section><h3>VOA Learning English</h3><p>News and stories in slow, clear English. American voices, close to Part 4.</p><p><a href="https://learningenglish.voanews.com" target="_blank" rel="noopener">Listen on the VOA website</a></p></section></div>
    ${stepList(["Listen once without stopping. Write the topic in one sentence.", "Listen again. Write three facts: a name, a number or a reason.", "Find one idea that the speaker says twice with different words. That is paraphrasing.", "Read the text, if there is one, and check the words you missed."])}
    <section class="about"><h2>Listening test</h2><p>${done ? `Your last band is <strong>${done.band.toFixed(1)}</strong>. ` : ""}${SECTIONS.listening[1]} You have ${MINUTES} minutes, and you can play each audio 2 times.</p>
      <button type="button" class="go" data-start="listening">Start the test</button></section>`, "LISTEN");
}

const audioExample = (item, i) => `<article class="example"><h3>Example ${i + 1}</h3><p class="ask">${safe(item.question)}</p>${limitText(item)}
  ${item.options && !item.svg ? `<ul class="plain-list">${item.options.map(o => `<li>${safe(o)}</li>`).join("")}</ul>` : ""}${lessonPicture(item)}
  <div class="row">${playButton(item.audio)}</div>
  <button type="button" class="plain go open" data-show>Show how to solve it</button><div hidden>${lessonText(item.text, true)}${solution(item)}</div></article>`;

const dictation = (item, i) => `<form class="example" data-dictation="${i}"><h3>Sentence ${i + 1}</h3><div class="row">${playButton(item.audio)}</div>
  <label class="ask" for="write${i}">Write the full sentence</label><input id="write${i}" name="given" autocomplete="off" spellcheck="false" maxlength="200" required>
  <div class="row"><button class="go">Check my sentence</button><button type="button" class="plain" data-reveal>Show the sentence</button></div><div class="reply" role="status"></div></form>`;

// Compares the sentence word by word. Capital letters and full stops do not matter.
function checkDictation(form, item) {
  const clean = w => w.toLowerCase().replace(/’/g, "'").replace(/[^a-z0-9']/g, "");
  const want = item.text.split(" "), key = want.map(clean), given = new FormData(form).get("given").trim().split(/\s+/).map(clean).filter(Boolean);
  // The longest list of words that are right and in the right order
  const best = Array.from({ length: key.length + 1 }, () => Array(given.length + 1).fill(0));
  for (let i = key.length - 1; i >= 0; i--) for (let j = given.length - 1; j >= 0; j--)
    best[i][j] = key[i] === given[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
  const right = new Set();
  for (let i = 0, j = 0; i < key.length && j < given.length;) {
    if (key[i] === given[j]) { right.add(i); i++; j++; } else if (best[i + 1][j] >= best[i][j + 1]) i++; else j++;
  }
  const all = right.size === key.length, exact = all && given.length === key.length, reply = form.querySelector(".reply");
  reply.innerHTML = `<p class="verdict ${exact ? "yes" : "no"}">${exact ? "Perfect. Every word is right." : all ? "All the words are there, but you wrote extra words." : `${right.size} of ${key.length} words are right. Listen again and fill the gaps.`}</p>
    <p class="text">${want.map((w, i) => right.has(i) ? safe(w) : `<span class="blank" aria-label="missing word">${"_".repeat(Math.max(3, clean(w).length))}</span>`).join(" ")}</p>`;
}

function module(m) {
  const next = guide.modules[guide.modules.indexOf(m) + 1], exercises = m.real ? [...m.exercises, m.real] : m.exercises;
  const keyed = text => safe(text).replace(/\[\[/g, "<mark>").replace(/\]\]/g, "</mark>");
  show(`<div class="lesson"><p><a href="#listening">Back to Listening</a></p><h1>${safe(m.name)}</h1><p class="lead">${safe(m.questions)}</p>
    <h2 class="part">How do the questions come?</h2><p>${safe(m.about)}</p>${list(m.come)}
    <h2 class="part">Question types</h2>${mistakeList(m.types.map(([a, b]) => [a + ".", b]))}
    <h2 class="part">Choose the key words</h2><p>Before the audio starts, find the words that carry the meaning. Then think how a speaker could say them.</p>
    <div class="passages two">${m.keywords.map(k => `<section><h3>${keyed(k.q)}</h3><p class="hint">What to expect</p><p>${safe(k.expect)}</p><p class="hint">You may hear</p>${list(k.hear)}</section>`).join("")}</div>
    <h2 class="part">The paraphrasing trap</h2><p>The question and the speaker use different words. Learn which words mean the same.</p>${pairList(m.pairs)}
    <h2 class="part">How the trap works</h2><p>${safe(m.trap)}</p>
    <h2 class="part">Where most students go wrong</h2>${mistakeList(m.mistakes)}
    <h2 class="part">How to solve it</h2>${stepList(m.steps)}
    <h2 class="part">Model audio: only listen</h2><p>Do not write anything. ${safe(m.model.follow)}</p>${lessonPicture(m.model)}
    <div class="row">${playButton(m.model.audio)}</div>
    <button type="button" class="plain go open" data-show>Show the text</button><div hidden>${lessonText(m.model.text)}<h3>What to notice</h3>${list(m.model.notice)}</div>
    <h2 class="part">Listen and write 2 sentences</h2><p>Play each sentence as often as you like. Write every word with the right spelling.</p>${m.dictation.map(dictation).join("")}
    <h2 class="part">3 examples with audio</h2><p>Read the question, play the audio and find your answer. Then look at the solution. In the real test you hear it only once.</p>${m.examples.map(audioExample).join("")}
    <h2 class="part">2 exercises for you</h2>${exercises.map(exercise).join("")}
    <div class="row">${next ? `<button type="button" class="go" data-page="listening-${next.id}">Next: ${safe(next.name.split(":")[0])}</button>` : ""}
      <button type="button" class="${next ? "plain" : "go"}" data-page="listening">Back to Listening</button></div></div>`, m.led);
  watchExercises(exercises);
  app.querySelectorAll("[data-dictation]").forEach(form => {
    const item = m.dictation[form.dataset.dictation];
    form.addEventListener("submit", e => { e.preventDefault(); checkDictation(form, item); });
    form.querySelector("[data-reveal]").addEventListener("click", () => { form.querySelector(".reply").innerHTML = `<p class="text">${safe(item.text)}</p>`; });
  });

  // One player for the whole page, so two clips never play together.
  const player = new Audio();
  let button = null;
  const reset = () => { player.pause(); if (button) { button.textContent = "Play again"; button.disabled = false; } button = null; };
  player.addEventListener("ended", reset);
  cleanUp = () => { button = null; player.pause(); };
  app.querySelectorAll("[data-audio]").forEach(b => b.addEventListener("click", async () => {
    const same = b === button;
    reset();
    if (same) return;
    button = b;
    b.textContent = "Loading…";
    try {
      const url = await AUDIO(b.dataset.audio);
      if (button !== b) return;
      player.src = url;
      await player.play();
      if (button === b) b.textContent = "Stop";
    } catch (e) {
      if (button !== b) return;
      button = null;
      b.textContent = "The audio did not play. Try again";
    }
  }));
}

// ---------------------------------------------------------------- pages

async function openGuide(title, draw) {
  const asked = location.hash;
  if (!guide) {
    show(`<h1>${title}</h1><p>Loading…</p>`, title.toUpperCase());
    try {
      const file = await fetch(GUIDE);
      if (!file.ok) throw new Error();
      guide = await file.json();
    } catch (e) { problem(new Error("The lessons did not load. Check your internet and refresh the page.")); return; }
    if (location.hash !== asked || busy) return;                // the candidate has moved on
  }
  draw();
  scrollTo(0, 0);
}
pages.reading = id => openGuide("Reading", () => { const t = guide.types.find(x => x.id === id); if (t) lesson(t); else readingHome(); });
pages.listening = id => openGuide("Listening", () => { const m = guide.modules.find(x => x.id === id); if (m) module(m); else listeningHome(); });
