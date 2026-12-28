// Pictures: the Writing Part 1 charts, maps and diagrams, and the line graph on the Profile page.
const SERIES = ["#a35522", "#257de0"];
// A source of energy always has the same colour. Every slice also carries its name and number.
const SLICES = { Coal: "#6a4ce2", Gas: "#f47230", Oil: "#ec4647", Nuclear: "#ee7fac", Water: "#257de0", Wind: "#00b894", Sun: "#f2a600", "Other renewable": "#008a17", Other: "#8a8a8a" };
const T = (x, y, text, more = "") => `<text x="${x}" y="${y}" ${more}>${safe(text)}</text>`;
const nice = max => { const p = 10 ** Math.floor(Math.log10(max)); return [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].map(k => k * p).find(v => v >= max); };
const short = v => v >= 1e4 ? v.toLocaleString("en") : String(v);

function barChart(d) {
  const W = 720, H = 400, left = 64, bottom = 330, top = 62, max = nice(Math.max(...d.series.flatMap(s => s.values)));
  const y = v => bottom - (bottom - top) * v / max, step = (W - left - 10) / d.cats.length, bw = Math.min(34, step * 0.32);
  const grid = [0, 1, 2, 3, 4].map(i => { const v = max * i / 4; return `<path d="M${left} ${y(v)}H${W - 10}" stroke="#d9d2cc"/>` + T(left - 8, y(v) + 5, short(Math.round(v * 100) / 100), 'text-anchor="end"'); }).join("");
  const bars = d.cats.map((c, i) => {
    const mid = left + step * (i + 0.5), words = c.split(" ");
    return d.series.map((s, k) => {
      const x = mid + (k ? 1 : -bw - 1), v = s.values[i], h = Math.max(v ? 2 : 0, bottom - y(v)), r = Math.min(4, h);
      return `<path d="M${x} ${bottom}v${-(h - r)}q0 ${-r} ${r} ${-r}h${bw - 2 * r}q${r} 0 ${r} ${r}v${h - r}z" fill="${SERIES[k]}"><title>${safe(c)}, ${s.name}: ${v} ${safe(d.unit)}</title></path>`
        + T(x + bw / 2, y(v) - 6, short(v), 'text-anchor="middle"');
    }).join("") + words.map((w, n) => T(mid, bottom + 20 + n * 18, w, 'text-anchor="middle"')).join("");
  }).join("");
  const legend = d.series.map((s, k) => `<rect x="${left + k * 90}" y="30" width="14" height="14" rx="2" fill="${SERIES[k]}"/>` + T(left + 20 + k * 90, 42, s.name)).join("");
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${safe(d.title)}">${T(left, 18, `Unit: ${d.unit}`)}${legend}${grid}${bars}<path d="M${left} ${bottom}H${W - 10}" stroke="#1d120b"/></svg>`;
}

function pieChart(d) {
  const one = (s, cx) => {
    let a = -Math.PI / 2;
    return T(cx, 46, s.name, 'text-anchor="middle" font-weight="700" font-size="20"') + d.cats.map((c, i) => {
      const v = s.values[i], b = a + v / 100 * 2 * Math.PI, m = (a + b) / 2, R = 118, p = (t, r) => `${(cx + r * Math.cos(t)).toFixed(1)} ${(200 + r * Math.sin(t)).toFixed(1)}`;
      if (!v) return "";
      const path = v >= 100 ? `<circle cx="${cx}" cy="200" r="${R}" fill="${SLICES[c]}"/>` : `<path d="M${cx} 200L${p(a, R)}A${R} ${R} 0 ${v > 50 ? 1 : 0} 1 ${p(b, R)}Z" fill="${SLICES[c]}" stroke="#fff" stroke-width="2"><title>${safe(c)}: ${v}%</title></path>`;
      a = b;
      const [x, y] = p(m, R + 16).split(" ").map(Number);
      return path + T(x, y + 5, `${v}%`, `text-anchor="${Math.abs(x - cx) < 14 ? "middle" : x > cx ? "start" : "end"}" font-weight="600"`);
    }).join("");
  };
  const legend = d.cats.map((c, i) => `<rect x="${40 + i % 5 * 134}" y="${350 + Math.floor(i / 5) * 24}" width="14" height="14" rx="2" fill="${SLICES[c]}"/>` + T(60 + i % 5 * 134, 362 + Math.floor(i / 5) * 24, c)).join("");
  return `<svg viewBox="0 20 720 382" role="img" aria-label="${safe(d.title)}">${one(d.series[0], 190)}${one(d.series[1], 530)}${legend}</svg>`;
}
const chartTable = d => `<details class="figures"><summary>Show the numbers as a table</summary><div class="scroll"><table><thead><tr><th></th>${d.series.map(s => `<th>${s.name}</th>`).join("")}</tr></thead>
  <tbody>${d.cats.map((c, i) => `<tr><th>${safe(c)}</th>${d.series.map(s => `<td>${s.values[i]}</td>`).join("")}</tr>`).join("")}</tbody></table><p class="hint">Unit: ${safe(d.unit)}</p></div></details>`;

// Two plans of one town. The candidate has to find what changed, so nothing is marked.
function townMaps(d) {
  const plan = (year, places) => {
    const X = [18, 158, 298], Y = [44, 164], cell = (t, x, y, w = 124) => {
      if (!t) return "";
      const words = t.split(" "), half = Math.ceil(words.length / 2), lines = t.length > 13 && words.length > 1 ? [words.slice(0, half).join(" "), words.slice(half).join(" ")] : [t];
      return `<rect x="${x}" y="${y}" width="${w}" height="62" rx="3" fill="#fff" stroke="#1d120b" stroke-width="1.5"/>` + lines.map((l, i) => T(x + w / 2, y + (lines.length === 1 ? 36 : 28 + i * 18), l, 'text-anchor="middle" font-size="15"')).join("");
    };
    const water = d.water === "river" ? `<path d="M0 306Q110 284 220 306T440 300V330Q330 316 220 332T0 330Z" fill="#bfe0f5"/>` + T(30, 322, "River", 'font-size="14" font-style="italic"')
      : d.water === "sea" ? `<rect y="296" width="440" height="44" fill="#bfe0f5"/>` + T(30, 322, "Sea", 'font-size="14" font-style="italic"') : "";
    const roads = `<path d="M0 135H440" stroke="#cfc6be" stroke-width="22"/>${d.road ? '<path d="M290 0V296" stroke="#cfc6be" stroke-width="10"/>' : ""}` + T(8, 140, "Main Road", 'font-size="13"');
    return `<figure><figcaption>${safe(d.title)} in ${year}</figcaption><svg viewBox="0 0 440 340" role="img" aria-label="${safe(d.title)} in ${year}: ${safe(places.filter(Boolean).join(", "))}"><rect width="440" height="340" fill="#f3efe9"/>${water}${roads}
      ${places.slice(0, 6).map((t, i) => cell(t, X[i % 3], Y[Math.floor(i / 3)])).join("")}${cell(places[6], 158, 230)}<path d="M420 40V12M412 20L420 10L428 20" fill="none" stroke="#1d120b" stroke-width="2"/>${T(404, 26, "N", 'text-anchor="middle" font-weight="700"')}</svg></figure>`;
  };
  return `<div class="towns">${plan(d.years[0], d.old)}${plan(d.years[1], d.new)}</div>`;
}

function stepFigure(kind, d) {
  if (kind === "diagram") return `<dl class="layers">${d.steps.map(s => { const [name, ...rest] = s.split(", "); return `<div><dt>${safe(name)}</dt><dd>${safe(rest.join(", "))}</dd></div>`; }).join("")}</dl>`;
  if (kind === "system") return `<ol class="chain">${d.steps.map(s => `<li>${safe(s)}</li>`).join("")}</ol>`;
  if (kind === "process") return `<ol class="chain numbered">${d.steps.map((s, i) => `<li><b>${i + 1}</b> ${safe(s)}</li>`).join("")}</ol>`;
  const out = [];                          // a flow chart with one yes or no question
  for (let i = 0; i < d.steps.length; i++) {
    const s = d.steps[i];
    if (s.startsWith("YES")) { out.push(`<li class="fork"><div><b>Yes</b>${safe(s.slice(4))}</div><div><b>No</b>${safe(d.steps[i + 1].slice(3))}</div></li>`); i++; }
    else out.push(`<li${s.endsWith("?") ? ' class="ask-box"' : ""}>${safe(s)}</li>`);
  }
  return `<ol class="flow chart">${out.join("")}</ol>`;
}

function figureOf(task) {
  const d = task.data;
  const body = task.kind === "bar" ? barChart(d) + chartTable(d) : task.kind === "pie" ? pieChart(d) + chartTable(d) : task.kind === "map" ? townMaps(d) : stepFigure(task.kind, d);
  return `<div class="paper">${body}${task.source ? `<p class="hint">Data: ${safe(task.source)}</p>` : ""}</div>`;
}

// One line of bands from 0 to 9. points = [{ at, band, label }]
// W = the real width in pixels, so the letters are never too small to read.
function growthGraph(points, title, W = 720) {
  const H = 240, left = 34, right = W - 40, bottom = 196, top = 40, y = b => bottom - (bottom - top) * b / 9;
  const x = i => points.length === 1 ? (left + right) / 2 : left + 14 + (right - left - 28) * i / (points.length - 1), last = points[points.length - 1];
  const day = t => new Date(t * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
  const ticks = points.length < 2 ? [0] : [0, points.length - 1];
  return `<figure class="growth"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${safe(title)}. ${points.length} results, the newest is band ${last.band.toFixed(1)}.">
    ${T(0, 18, title, 'font-weight="700" font-size="17"')}${[0, 3, 6, 9].map(b => `<path d="M${left} ${y(b)}H${right}" class="grid"/>` + T(left - 8, y(b) + 5, b, 'text-anchor="end"')).join("")}
    ${points.length > 1 ? `<path d="M${points.map((p, i) => `${x(i).toFixed(1)} ${y(p.band).toFixed(1)}`).join("L")}" class="line"/>` : ""}
    ${points.map((p, i) => `<g class="dot" tabindex="0"><circle cx="${x(i).toFixed(1)}" cy="${y(p.band).toFixed(1)}" r="14" class="hit"/><circle cx="${x(i).toFixed(1)}" cy="${y(p.band).toFixed(1)}" r="${points.length > 40 ? 3 : 5}"/><title>${safe(p.label)}, ${day(p.at)}: band ${p.band.toFixed(1)}</title></g>`).join("")}
    ${T(Math.min(x(points.length - 1), right - 4), y(last.band) - 12, last.band.toFixed(1), 'text-anchor="middle" font-weight="700" font-size="17"')}
    ${ticks.map((i, n) => T(x(i), bottom + 24, day(points[i].at), `text-anchor="${ticks.length === 1 ? "middle" : n ? "end" : "start"}"`)).join("")}</svg></figure>`;
}
