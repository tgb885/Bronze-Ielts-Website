// The Alumni pages. Candidates find people who finished IELTS, read their guides, write to them and ask for a call.
// The alumni have their own three pages: Message, Call and Profile. The owner of the website also gets the Admin page.
const SKILL = { listening: "Listening", reading: "Reading", writing: "Writing", speaking: "Speaking" };
const TIME = { morning: "Morning", evening: "Evening", night: "Night" };
const ICON = {
  message: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h18v13H9l-6 4z"/></svg>',
  call: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h4l2 5-3 2a12 12 0 0 0 6 6l2-3 5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 3 5a2 2 0 0 1 2-2z"/></svg>',
};
const isAlumni = USER.role === "alumni";
const alumniAPI = (action, body) => API("alumni_" + action, body);
const when = t => new Date(t * 1000).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const face = (id, stamp, name) => stamp ? `<img class="face" src="/photo/${id}?v=${stamp}" alt="">` : `<span class="face" aria-hidden="true">${safe(name.trim()[0].toUpperCase())}</span>`;
const day = iso => new Date(iso + "T12:00").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
const scoreLine = m => `<p>Date of the test: <strong>${day(m.test_date)}</strong></p><div class="result"><div><span class="big">${m.overall.toFixed(1)}</span><br>overall band</div>${Object.keys(SKILL).map(s => `<div><span class="mid">${m.bands[s].toFixed(1)}</span><br>${SKILL[s]}</div>`).join("")}</div>`;
const lines = text => `<p class="mine">${safe(text)}</p>`;
const options = (list, chosen, first) => `<option value="">${first}</option>${list.map(([v, t]) => `<option value="${safe(v)}"${v === chosen ? " selected" : ""}>${safe(t)}</option>`).join("")}`;

// The numbers beside the links in the menu
function badges(news) {
  const set = (hash, n) => {
    const a = nav.querySelector(`a[href="${hash}"]`);
    if (!a) return;
    a.querySelector("b")?.remove();
    if (n) a.insertAdjacentHTML("beforeend", ` <b aria-label="${n} new">${n}</b>`);
  };
  set(isAlumni ? "#message" : "#alumni", news.messages);
  if (isAlumni) set("#call", news.calls);
}

// Makes a picture small before it is sent. square = cut the middle of it, for a profile photo.
async function shrink(file, size, most, square) {
  let image;
  try { image = await createImageBitmap(file); } catch (e) { throw new Error("Please choose a JPG or PNG picture."); }
  const side = Math.min(image.width, image.height), w = square ? side : image.width, h = square ? side : image.height, k = Math.min(1, size / Math.max(w, h));
  const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(w * k), height: Math.round(h * k) }), pen = canvas.getContext("2d");
  pen.fillStyle = "#fff";
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(image, (image.width - w) / 2, (image.height - h) / 2, w, h, 0, 0, canvas.width, canvas.height);
  for (let q = 0.85; q > 0.2; q -= 0.15) {
    const data = canvas.toDataURL("image/jpeg", q);
    if (data.length * 0.75 < most) return data;
  }
  throw new Error("This picture is too big.");
}

// ---------------------------------------------------------------- for the candidates

const contactButtons = (p, adult) => adult ? `<div class="contact"><button type="button" class="plain" data-page="alumni-m${p.id}">${ICON.message}Message</button>
  <button type="button" class="plain" data-page="alumni-c${p.id}">${ICON.call}Call</button></div>` : "";
const tooYoung = '<p class="message ok">You can read every guide now. You can write to the alumni and call them when you are 18.</p>';

pages.alumni = async part => {
  const id = Number(part?.slice(1));
  try {
    if (part === "messages") return chatList();
    if (part?.[0] === "m") return await openChat(id);
    if (part?.[0] === "c") return await openChat(id, true);
    if (part?.[0] === "p") return alumniProfile(await alumniAPI("profile", { id }));
    const { alumni, adult } = await alumniAPI("list");
    if (!location.hash.startsWith("#alumni")) return;
    show(`<h1>Alumni</h1><p class="lead">These people finished IELTS and want to help you finish yours. Read their guides, send a message or ask for a call.</p>
      ${adult ? '<div class="row up"><button type="button" class="plain" data-page="alumni-messages">My messages and calls</button></div>' : tooYoung}
      ${alumni.length ? `<ul class="people">${alumni.map(p => `<li><div class="person">${face(p.id, p.photo, p.name)}
          <div><a href="#alumni-p${p.id}">${safe(p.name)}</a><p>${[p.subject, p.university].filter(Boolean).map(safe).join(", ")}</p></div>
          <p class="score"><b>${p.overall.toFixed(1)}</b> band</p></div>
          <p class="best">Best module: <strong>${SKILL[p.best]} ${p.best_band.toFixed(1)}</strong></p>${contactButtons(p, adult)}</li>`).join("")}</ul>`
        : `<p class="message ok">No alumni are here yet. Do you know somebody who finished IELTS? Ask them to press "Join as an alumni" on the sign-up page.</p>`}
      <p class="hint">We look at every certificate before a profile is shown. We cannot ask IELTS itself, so be careful: never send money, a password or a code to anyone here.</p>`, "ALUMNI");
  } catch (error) {
    show('<h1>Alumni</h1><p><a href="#alumni">Back to all alumni</a></p>', "ALUMNI");
    problem(error);
  }
};

function alumniProfile(p) {
  const row = (name, value) => value ? `<div><dt>${name}</dt><dd>${safe(value)}</dd></div>` : "";
  show(`<p><a href="#alumni">Back to all alumni</a></p>
    <div class="person top-person">${face(p.id, p.photo, p.name)}<div><h1>${safe(p.name)}</h1><p>Best module: <strong>${SKILL[p.best]} ${p.best_band.toFixed(1)}</strong></p></div></div>
    ${p.adult ? contactButtons(p, true) : tooYoung}
    <h2 class="part">Profile summary</h2>
    <dl class="summary">${row("Born in", p.born)}${row("Study abroad country", p.country)}${row("Current university", p.university)}${row("Subject", p.subject)}${row("Counselling hours", p.hours)}</dl>
    <h2 class="part">IELTS result</h2>${scoreLine(p)}
    <h2 class="part">IELTS suggestion guide</h2>
    ${p.times.length || p.focus.length || p.challenge || p.wrong ? `<h3 class="group">How to study</h3><dl class="summary">${row("Best time to prepare", p.times.map(t => TIME[t]).join(", "))}${row("Where to focus", p.focus.map(s => SKILL[s]).join(", "))}${row("The hardest module", SKILL[p.challenge])}</dl>
      ${p.wrong ? `<h3 class="group">What went wrong most often</h3>${lines(p.wrong)}` : ""}` : ""}
    ${p.start ? `<h3 class="group">How to start IELTS preparation</h3>${lines(p.start)}` : ""}
    ${p.extra ? `<h3 class="group">More from ${safe(p.name)}</h3>${lines(p.extra)}` : ""}`, `BAND\n${p.overall.toFixed(1)}`);
  scrollTo(0, 0);
}

// ---------------------------------------------------------------- messages, for both sides

const chatHash = id => isAlumni ? `message-m${id}` : `alumni-m${id}`;
const STATUS = { asked: "Waiting for an answer", accepted: "Accepted", declined: "Not possible" };
const chatRows = chats => chats.length ? `<ul class="chats">${chats.map(c => `<li><button type="button" class="plain" data-page="${chatHash(c.id)}">${face(c.id, c.photo, c.name)}
    <span><strong>${safe(c.name)}</strong><small>${c.mine ? "You: " : ""}${safe(c.text)}</small></span><span><small>${when(c.at)}</small>${c.fresh ? `<b>${c.fresh} new</b>` : ""}</span></button></li>`).join("")}</ul>` : "";

async function chatList() {
  const { chats, calls } = await alumniAPI("chats");
  show(`${isAlumni ? "" : '<p><a href="#alumni">Back to all alumni</a></p>'}<h1>${isAlumni ? "Message" : "My messages and calls"}</h1>
    ${chatRows(chats) || `<p class="lead">${isAlumni ? "No messages yet. New candidates can write to you when your profile is on the list." : "You have no messages yet. Choose an alumni and press Message."}</p>`}
    ${!isAlumni && calls.length ? `<h2 class="part">Calls</h2><ul class="chats">${calls.map(c => `<li><button type="button" class="plain" data-page="${chatHash(c.with)}"><span><strong>${safe(c.name)}</strong><small>${safe(c.note)}</small></span><span><small>${when(c.at)}</small><b>${STATUS[c.status]}</b></span></button></li>`).join("")}</ul>` : ""}`, isAlumni ? "MESSAGE" : "ALUMNI");
}

function callBox(c) {
  if (isAlumni) return c.call?.status === "asked" ? `<div class="nextstep"><p><strong>${safe(c.name)} asks for a call:</strong> ${safe(c.call.note)}</p>${answerButtons(c.call.id)}</div>` : c.call?.status === "accepted" ? '<p class="hint">You accepted a call. This candidate can see your phone number.</p>' : "";
  const ask = `<form id="ask"><label for="note">When are you free, and what do you want to talk about?</label><textarea id="note" class="low" maxlength="300" required></textarea>
      <button class="go">Ask for a call</button><p class="hint">You see the phone number when the alumni says yes.</p></form>`;
  if (!c.call) return `<details id="callbox"><summary>Ask for a call</summary>${ask}</details>`;
  const told = c.call.status === "asked" ? "You asked for a call. Please wait for the answer."
    : c.call.status === "declined" ? "This call is not possible. You can ask for another time." : c.call.phone ? `${safe(c.name)} said yes. <a href="tel:${safe(c.call.phone)}">Call ${safe(c.call.phone)}</a>` : "";
  return `${told ? `<div class="nextstep"><p>${told}</p></div>` : ""}${c.call.status === "asked" ? "" : `<details id="callbox"><summary>Ask for another call</summary>${ask}</details>`}`;
}
const answerButtons = id => `<div class="row"><button type="button" class="go" data-answer="${id}" data-ok="1">Yes, show my number</button><button type="button" class="plain" data-answer="${id}">Not possible</button></div>`;

async function openChat(id, wantsCall) {
  let c = await alumniAPI("chat", { with: id }), seen = "";
  const list = () => c.messages.length ? c.messages.map(m => `<li${m.mine ? ' class="me"' : ""}><p>${safe(m.text)}</p><small>${m.mine ? "You" : safe(c.name)}, ${when(m.at)}</small></li>`).join("") : '<li class="none">No messages yet. Say hello, and tell your band goal and your test date.</li>';
  const side = () => c.closed ? `<div class="nextstep"><p>This chat is closed. ${c.closed_by_me ? "You closed it." : ""}</p>${c.closed_by_me ? '<button type="button" class="plain inline" data-do="open">Open it again</button>' : ""}</div>`
    : `${callBox(c)}${c.can_finish ? `<div class="nextstep"><p><strong>Did ${safe(c.name)} help you?</strong> Finish this counselling and give ${c.each} points as a thank you.</p><button type="button" class="go" data-do="finish">Finish and give ${c.each} points</button></div>` : ""}
      ${c.counsellings ? `<p class="hint">Finished counsellings together: ${c.counsellings}.</p>` : ""}`;
  show(`<p><a href="#${isAlumni ? "message" : "alumni-messages"}">Back to the messages</a></p>
    <div class="chat"><section><div class="person top-person">${isAlumni ? "" : face(c.id, c.photo, c.name)}<h1>${isAlumni ? safe(c.name) : `<a href="#alumni-p${c.id}">${safe(c.name)}</a>`}</h1></div>
      <ol class="talking" id="talking" tabindex="0" aria-label="Messages"></ol>
      <form id="write"><label for="say">Your message</label><textarea id="say" class="low" maxlength="1000" required></textarea><button class="go">Send</button></form></section>
      <aside><div id="side"></div>
        <details class="care"><summary>Close or report this chat</summary><p>Closing stops new messages. If you report it, the owner of the website reads this chat.</p>
          <button type="button" class="plain" data-do="block">Close this chat</button>
          <form id="report"><label for="reason">What happened?</label><textarea id="reason" class="low" maxlength="500" required></textarea><button class="plain">Report and close</button></form></details>
        <p class="hint">Never send money, a password or a code to anyone here.</p></aside></div>`, isAlumni ? "MESSAGE" : "ALUMNI");
  const draw = fresh => {
    const now = JSON.stringify(fresh);
    if (now === seen) return;
    const old = seen && JSON.parse(seen), box = find("#talking");
    c = fresh;
    seen = now;
    if (!old || old.messages.length !== c.messages.length || old.messages.at(-1)?.at !== c.messages.at(-1)?.at) { box.innerHTML = list(); box.scrollTop = box.scrollHeight; }
    const rest = x => JSON.stringify({ ...x, messages: 0 });
    if (!old || rest(old) !== rest(c)) { find("#side").innerHTML = side(); find("#write").hidden = c.closed; wire(); }
  };
  const act = (button, action, body) => run(button, async () => draw(await alumniAPI(action, { with: id, ...body })));
  function wire() {
    const ask = find("#ask");
    if (ask) ask.onsubmit = e => { e.preventDefault(); act(ask.querySelector("button"), "call", { note: find("#note").value }); };
    find("#side").querySelectorAll("[data-do]").forEach(b => b.onclick = () => b.dataset.do === "finish" ? act(b, "finish") : act(b, "block", { open: b.dataset.do === "open" }));
    find("#side").querySelectorAll("[data-answer]").forEach(b => b.onclick = () => run(b, async () => { await alumniAPI("answer", { id: Number(b.dataset.answer), ok: Boolean(b.dataset.ok) }); draw(await alumniAPI("chat", { with: id })); }));
  }
  draw(c);
  find(".care [data-do]").onclick = e => act(e.target, "block");
  find("#report").onsubmit = e => { e.preventDefault(); act(e.target.querySelector("button"), "report", { reason: find("#reason").value }).then(() => { find("#reason").value = ""; }); };
  find("#write").onsubmit = e => {
    e.preventDefault();
    run(e.target.querySelector("button"), async () => { const fresh = await alumniAPI("send", { with: id, text: find("#say").value }); find("#say").value = ""; draw(fresh); });
  };
  if (wantsCall && find("#callbox")) { find("#callbox").open = true; find("#note").focus(); }
  const timer = setInterval(() => { if (!document.hidden) alumniAPI("chat", { with: id }).then(x => { if (find("#talking")) draw(x); }).catch(() => {}); }, 15000);
  cleanUp = () => clearInterval(timer);
  alumniAPI("news").then(badges).catch(() => {});
}

// ---------------------------------------------------------------- the three pages of an alumni

const tryPage = page => async part => {
  try { await page(part); } catch (error) { show(`<h1>${isAlumni ? "Alumni" : "Admin"}</h1>`); problem(error); }
};

function alumniPages() {
  ["home", "customization", "mock", "full", "reading", "listening", "alumni"].forEach(name => delete pages[name]);
  pages.message = tryPage(part => part?.[0] === "m" ? openChat(Number(part.slice(1))) : chatList());
  pages.call = tryPage(async () => callPage((await alumniAPI("chats")).calls));
  pages.profile = tryPage(async () => profilePage(await alumniAPI("mine")));
  if (!location.hash) history.replaceState(null, "", "#message");
  pages.home = pages.message;
  setInterval(() => { if (!document.hidden) alumniAPI("news").then(badges).catch(() => {}); }, 60000);
}

function callPage(calls) {
  show(`<h1>Call</h1><p class="lead">Candidates ask here before they call you. They see your phone number only after you say yes.</p>
    ${calls.length ? `<ul class="asks">${calls.map(c => `<li><p><a href="#message-m${c.with}">${safe(c.name)}</a> <small>${when(c.at)}</small></p><p>${safe(c.note)}</p>${c.status === "asked" ? answerButtons(c.id) : `<p><b>${STATUS[c.status]}</b></p>`}</li>`).join("")}</ul>` : '<p class="message ok">Nobody asked for a call yet.</p>'}`, "CALL");
  app.querySelectorAll("[data-answer]").forEach(b => b.onclick = () => run(b, async () => { callPage((await alumniAPI("answer", { id: Number(b.dataset.answer), ok: Boolean(b.dataset.ok) })).calls); badges(await alumniAPI("news")); }));
}

const progress = m => `<p><strong>Your profile is ${m.percent}% complete.</strong> ${m.public ? "It is on the list now." : m.percent < m.publish_at ? `It needs ${m.publish_at}% to be on the list.` : m.status === "verified" ? "" : "It also needs a checked certificate to be on the list."}</p>
  ${bar(m.percent, 100, m.publish_at)}${m.missing.length ? `<p class="hint">Still empty: ${m.missing.join(", ")}.</p>` : ""}`;

function certificateBox(m) {
  if (m.status === "verified") return `<p class="message ok">Your certificate is checked. We deleted the file and the number. Candidates see only this:</p>${scoreLine(m)}`;
  if (m.status === "waiting") return `<p class="message ok">Thank you. The tool finished its checks, and now a person looks at it. Candidates will see only this:</p>${scoreLine(m)}`;
  const nine = Array.from({ length: 19 }, (_, i) => [String(9 - i / 2), (9 - i / 2).toFixed(1)]);
  return `${m.status === "refused" ? `<p class="message error">We could not accept your certificate: ${safe(m.reason)}</p>` : ""}
    <p class="lead">Send your Test Report Form as a PDF, JPG, PNG or Word document. A tool reads it and checks that the name, the dates, the bands and the numbers agree. Then a person looks at it. Candidates see only the date and your scores, and we delete the file after the check.</p>
    <form id="certificate"><label for="paper">Your IELTS certificate</label><input id="paper" type="file" accept=".pdf,.jpg,.jpeg,.png,.docx,image/*,application/pdf" required>
      <p class="hint">The PDF from your IELTS account works best. In a picture the whole page must be sharp and straight. You can cover your passport or ID number.</p>
      <p id="wrong-file" class="message error" role="alert" hidden></p>
      <button class="go">Check my certificate</button>
      <details id="by-hand"><summary>The tool cannot read my certificate</summary><p>Type the date and the bands here, and a person compares them with your file.</p>
        <div class="five">${[...Object.entries(SKILL), ["overall", "Overall"]].map(([k, t]) => `<div><label for="b-${k}">${t}</label><select id="b-${k}">${options(nine, "", "Band")}</select></div>`).join("")}</div>
        <label for="test_date">Date of the test</label><input id="test_date" type="date" min="1995-01-01" max="${new Date().toISOString().slice(0, 10)}">
        <button type="button" class="plain" id="typed">Send it to a person</button></details></form>`;
}

// PDF, JPG, PNG and Word files go as they are. A very big or unusual picture is made smaller first.
async function fileData(file) {
  if (!file) throw new Error("Choose the file of your certificate.");
  if (file.type.startsWith("image/") && (file.size > 4500000 || !["image/jpeg", "image/png"].includes(file.type))) return shrink(file, 2800, 4500000);
  if (file.size > 4900000) throw new Error("This file is too big. Send a file smaller than 5 MB.");
  return new Promise((done, fail) => { const r = new FileReader(); r.onload = () => done(r.result); r.onerror = () => fail(new Error("Your browser could not open this file.")); r.readAsDataURL(file); });
}

function profilePage(m) {
  const tick = (name, list, chosen) => `<div class="choices">${Object.entries(list).map(([k, t]) => `<label><input type="checkbox" name="${name}" value="${k}"${chosen.includes(k) ? " checked" : ""}>${t}</label>`).join("")}</div>`;
  const field = (key, name, most, hint = "") => `<div><label for="${key}">${name}</label><input id="${key}" maxlength="${most}" value="${safe(m[key] ?? "")}">${hint && `<p class="hint">${hint}</p>`}</div>`;
  show(`<div class="corner"><h1>Profile</h1><p class="points"><b>${m.points}</b> points<br><small>${m.counsellings} ${m.counsellings === 1 ? "counselling" : "counsellings"}</small></p></div>
    <p class="hint">You get ${m.each} points when a candidate finishes a counselling with you.</p>
    <div id="progress">${progress(m)}</div>
    <h2 class="part">Your IELTS certificate</h2><div id="proof">${certificateBox(m)}</div>
    <h2 class="part">Your photo</h2>
    <div class="person"><span id="face">${face(m.id, m.photo, m.name)}</span><div><label for="photo">Choose a photo</label><input id="photo" type="file" accept="image/*"></div></div>
    <form id="about-me"><h2 class="part">Profile summary</h2>
      <p>Name: <strong>${safe(m.name)}</strong>. Candidates see the year you were born (${m.born}), not the full date.</p>
      <div class="pair"><div><label for="study_country">Study abroad country</label><select id="study_country">${options(COUNTRY_NAMES.map(c => [c, c]), m.country, "Select country")}</select></div>${field("university", "Current university", 120)}</div>
      <div class="pair">${field("subject", "Subject", 120)}${field("hours", "Counselling hours", 120, "Such as: Friday and Saturday, 8 to 10 pm.")}</div>
      ${field("phone", "Phone number", 30, "Only a candidate whose call you accept can see it.")}
      <h2 class="part">IELTS suggestion guide</h2>
      <fieldset><legend>Best time to prepare</legend>${tick("times", TIME, m.times)}</fieldset>
      <fieldset><legend>Where to focus</legend>${tick("focus", SKILL, m.focus)}</fieldset>
      <label for="challenge">Which module was the hardest?</label><select id="challenge">${options(Object.entries(SKILL), m.challenge, "Select module")}</select>
      <label for="wrong">Which part did you get wrong most often, and how did you fix it?</label><textarea id="wrong" class="low" maxlength="1500">${safe(m.wrong)}</textarea>
      <label for="start">How to start IELTS preparation</label><textarea id="start" maxlength="3000">${safe(m.start)}</textarea>
      <label for="extra">Something more (optional)</label><textarea id="extra" class="low" maxlength="1500">${safe(m.extra)}</textarea>
      <div class="row"><button class="go">Save my profile</button><span id="saved" role="status"></span></div></form>`, `POINTS\n${m.points}`);
  const update = x => { find("#progress").innerHTML = progress(x); };
  find("#photo").onchange = async e => {
    if (!e.target.files[0]) return;
    try {
      const x = await alumniAPI("photo", { picture: await shrink(e.target.files[0], 320, 190000, true) });
      find("#face").innerHTML = face(x.id, x.photo, x.name);
      update(x);
    } catch (error) { problem(error); }
  };
  const proof = find("#certificate");
  if (proof) {
    const sendIt = (button, typed) => run(button, async () => {
      const wrong = find("#wrong-file");
      wrong.hidden = true;
      if (!typed) button.textContent = "The tool is reading…";
      try {
        const x = await alumniAPI("certificate", { file: await fileData(find("#paper").files[0]), typed });
        find("#proof").innerHTML = certificateBox(x);
        update(x);
      } catch (error) { wrong.textContent = error.message; wrong.hidden = false; }
    });
    proof.onsubmit = e => { e.preventDefault(); sendIt(proof.querySelector(".go")); };
    find("#typed").onclick = e => {
      const typed = { test_date: find("#test_date").value };
      for (const k of [...Object.keys(SKILL), "overall"]) typed[k] = find("#b-" + k).value;
      sendIt(e.target, typed);
    };
  }
  const form = find("#about-me");
  form.oninput = () => { find("#saved").textContent = ""; };
  form.onsubmit = e => {
    e.preventDefault();
    run(form.querySelector("button"), async () => {
      const body = Object.fromEntries(["study_country", "university", "subject", "hours", "phone", "challenge", "wrong", "start", "extra"].map(k => [k, find("#" + k).value]));
      for (const k of ["times", "focus"]) body[k] = [...form.querySelectorAll(`[name=${k}]:checked`)].map(x => x.value);
      update(await alumniAPI("save", body));
      find("#saved").textContent = "Saved.";
    });
  };
}

// ---------------------------------------------------------------- the owner of the website

function adminPage(w) {
  const SIGN = { ok: ["good", "✓", "Fine"], look: ["poor", "!", "Look here"], none: ["", "?", "Not checked"] };
  const checks = list => `<p><strong>The tool: ${list.filter(c => c[0] === "ok").length} fine, ${list.filter(c => c[0] === "look").length} to look at, ${list.filter(c => c[0] === "none").length} not checked.</strong></p>
    <ul class="review">${list.map(([state, t]) => `<li><span class="mark ${SIGN[state][0]}" aria-label="${SIGN[state][2]}">${SIGN[state][1]}</span><p>${safe(t)}</p></li>`).join("")}</ul>`;
  show(`<h1>Admin</h1><h2 class="part">Certificates to check: ${w.certificates.length}</h2>
    ${w.certificates.length ? "" : '<p class="lead">Nothing is waiting.</p>'}
    ${w.certificates.map(c => `<section class="mock-row wide-row"><h3 class="group">${safe(c.name)} <small>(${safe(c.username)}, ${safe(c.country)}, born ${c.born})</small></h3>
      <p>Test on ${c.test_date}. ${c.number ? `Number <strong>${safe(c.number)}</strong>. ` : ""}${Object.keys(SKILL).map(s => `${SKILL[s]} ${c.bands[s].toFixed(1)}`).join(", ")}. Overall <strong>${c.overall.toFixed(1)}</strong>.</p>${checks(c.checks)}
      <a href="/certificate/${c.id}" target="_blank" rel="noopener"><img class="proof" src="/certificate/${c.id}" alt="Certificate of ${safe(c.name)}"></a>
      <p class="hint">Compare the bands and the date with the picture, and look at the places with a red sign. If you are not sure, ask for a video call: the person opens the result in their own IELTS account while you watch.</p>
      <label for="why-${c.id}">Reason, if you say no</label><input id="why-${c.id}" maxlength="300">
      <div class="row"><button type="button" class="go" data-decide="${c.id}" data-ok="1">Yes, it looks real</button><button type="button" class="plain" data-decide="${c.id}">No</button></div></section>`).join("")}
    <h2 class="part">Reports: ${w.reports.length}</h2>${w.reports.map(r => `<section class="mock-row wide-row"><p><strong>${safe(r.from)}</strong> reported the chat of ${safe(r.alumni)} (alumni) and ${safe(r.candidate)} on ${when(r.at)}.</p><p class="mine">${safe(r.reason)}</p>
      <details><summary>Read the chat</summary><ol class="talking">${r.messages.map(m => `<li><p>${safe(m.text)}</p><small>${safe(m.from)}, ${when(m.at)}</small></li>`).join("")}</ol></details>
      <button type="button" class="plain inline" data-done="${r.id}">This is done</button></section>`).join("") || '<p class="lead">No reports.</p>'}
    <h2 class="part">All alumni: ${w.members.length}</h2>${w.members.length ? `<div class="scroll"><table class="grid"><thead><tr><th>Name</th><th>On the list</th><th>Certificate</th><th>Points</th><th></th></tr></thead><tbody>${w.members.map(m =>
      `<tr><td>${safe(m.name)}</td><td>${m.public ? "Yes" : "No"}</td><td>${{ none: "Not sent", waiting: "Waiting", verified: "Checked", refused: "Refused" }[m.status]}</td><td>${m.points}</td><td>${m.status === "verified" ? `<details><summary>Take off the list</summary><label for="why-${m.id}">Reason</label><input id="why-${m.id}" maxlength="300"><button type="button" class="plain inline" data-decide="${m.id}">Take off</button></details>` : ""}</td></tr>`).join("")}</tbody></table></div>` : ""}`, "ADMIN");
  app.querySelectorAll("[data-decide]").forEach(b => b.onclick = () => run(b, async () => adminPage(await alumniAPI("decide", { id: Number(b.dataset.decide), ok: Boolean(b.dataset.ok), reason: find("#why-" + b.dataset.decide).value }))));
  app.querySelectorAll("[data-done]").forEach(b => b.onclick = () => run(b, async () => adminPage(await alumniAPI("report_done", { id: Number(b.dataset.done) }))));
}
if (USER.admin) pages.admin = tryPage(async () => adminPage(await alumniAPI("waiting")));
if (isAlumni) alumniPages();
