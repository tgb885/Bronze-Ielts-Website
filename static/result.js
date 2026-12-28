// The result of a full mock test as a one-page PDF. It is made in the browser, without any library.
// It has its own design on purpose: it must never look like an official IELTS Test Report Form.
const WIDTHS = {};                       // the width of each letter of Helvetica, measured once
function textWidth(text, size, bold) {
  const ctx = WIDTHS.ctx ??= document.createElement("canvas").getContext("2d");
  ctx.font = `${bold ? "bold " : ""}100px Helvetica, Arial, sans-serif`;
  return ctx.measureText(text).width * size / 100;
}

function resultPDF(m) {
  const W = 842, H = 595, out = [], rgb = h => [1, 3, 5].map(i => (parseInt(h.slice(i, i + 2), 16) / 255).toFixed(3)).join(" ");
  // Standard PDF fonts know Latin letters only, so é stays and other scripts are left out.
  const clean = t => [...String(t).normalize("NFC").replace(/[–—−]/g, "-").replace(/[’‘]/g, "'")].map(c => c.charCodeAt(0) < 256 ? c : c.normalize("NFD")[0].charCodeAt(0) < 256 ? c.normalize("NFD")[0] : "").join("");
  const esc = t => clean(t).replace(/[\\()]/g, "\\$&");
  const box = (x, y, w, h, color) => out.push(`${rgb(color)} rg ${x} ${H - y - h} ${w} ${h} re f`);
  const text = (x, y, t, size, { bold = false, color = "#1d120b", align = "left" } = {}) => {
    const w = textWidth(clean(t), size, bold), at = align === "center" ? x - w / 2 : align === "right" ? x - w : x;
    out.push(`BT ${rgb(color)} rg /${bold ? "B" : "R"} ${size} Tf ${at.toFixed(2)} ${(H - y).toFixed(2)} Td (${esc(t)}) Tj ET`);
  };
  const dot = (x, y, r, color) => { const k = r * 0.5523, Y = H - y; out.push(`${rgb(color)} rg ${x + r} ${Y} m ${x + r} ${Y + k} ${x + k} ${Y + r} ${x} ${Y + r} c ${x - k} ${Y + r} ${x - r} ${Y + k} ${x - r} ${Y} c ${x - r} ${Y - k} ${x - k} ${Y - r} ${x} ${Y - r} c ${x + k} ${Y - r} ${x + r} ${Y - k} ${x + r} ${Y} c f`); };

  // left: the bronze board with the overall band in lights
  box(0, 0, 280, H, "#a35522");
  text(34, 56, "Bronze Ielts", 24, { bold: true, color: "#ffffff" });
  const band = m.band.toFixed(1), cell = 9.2, cols = 24, rows = 13, left = 34, top = 190, glyph = window.ledDots(band), wide = band.length * 6 - 1, shift = Math.floor((cols - wide) / 2);
  const lit = new Set(glyph.map(([r, c]) => (r + 3) * 100 + c + shift));
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) dot(left + c * cell + 3, top + r * cell, lit.has(r * 100 + c) ? 3.9 : 2.1, lit.has(r * 100 + c) ? "#ffffff" : "#8a4519");
  text(140, 160, "Overall band", 17, { color: "#ffffff", align: "center" });
  text(34, 545, "When you're tired,", 13, { color: "#ffffff" });
  text(34, 562, "remember your dream", 13, { color: "#ffffff" });

  // right: who, when, and the four skills
  const x = 326, end = 796, date = new Date(m.at * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
  text(x, 62, "Practice test result", 30, { bold: true });
  text(x, 86, "Full mock test with four skills", 13, { color: "#5f5047" });
  let y = 128;
  const row = (a, b) => { text(x, y, a, 12, { color: "#5f5047" }); text(x + 130, y, b, 15, { bold: true }); y += 25; };
  let name = USER.name;
  while (textWidth(clean(name), 15, true) > end - x - 130) name = name.slice(0, -2);
  row("Name", clean(name).trim() || USER.username);
  row("Username", USER.username);
  row("Date", date);
  row("Mock test", `Number ${m.test} of 120 (difficulty ${200 + 50 * m.test} stars)`);
  y = 262;
  for (const s of ["listening", "reading", "writing", "speaking"]) {
    const r = m.results[s];
    box(x, y - 22, end - x, 1, "#cfc4bb");
    text(x, y + 6, s[0].toUpperCase() + s.slice(1), 17, { bold: true });
    text(x, y + 24, r.of ? `${r.right} of ${r.of} right` : "Estimated by a program", 11, { color: "#5f5047" });
    box(x + 150, y - 6, 250, 12, "#f3e6da");
    box(x + 150, y - 6, 250 * r.band / 9, 12, "#a35522");
    text(end, y + 7, r.band.toFixed(1), 24, { bold: true, align: "right" });
    y += 58;
  }
  box(x, y - 22, end - x, 1, "#cfc4bb");
  text(x, y + 8, "Bands go from 0 to 9. The overall band is the average of the four skills,", 11);
  text(x, y + 23, "to the nearest half band: 6.25 becomes 6.5 and 6.20 becomes 6.0.", 11);
  text(x, 545, "This is a practice result from the Bronze Ielts website. It is not an official IELTS", 10.5, { bold: true, color: "#a11d2b" });
  text(x, 560, "result, and it cannot be used for study, work or a visa.", 10.5, { bold: true, color: "#a11d2b" });

  const body = out.join("\n"), parts = [
    "<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Contents 4 0 R /Resources << /Font << /R 5 0 R /B 6 0 R >> >> >>`,
    `<< /Length ${body.length} >>\nstream\n${body}\nendstream`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>", "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    `<< /Title (${esc(`Bronze Ielts practice result, mock test ${m.test}`)}) /Author (Bronze Ielts) >>`];
  let file = "%PDF-1.4\n";
  const at = parts.map((p, i) => { const n = file.length; file += `${i + 1} 0 obj\n${p}\nendobj\n`; return n; }), table = file.length;
  file += `xref\n0 ${parts.length + 1}\n0000000000 65535 f \n${at.map(n => String(n).padStart(10, "0") + " 00000 n \n").join("")}trailer\n<< /Size ${parts.length + 1} /Root 1 0 R /Info 7 0 R >>\nstartxref\n${table}\n%%EOF`;
  return new Blob([Uint8Array.from(file, c => c.charCodeAt(0))], { type: "application/pdf" });
}

async function saveResult(m) {
  const file = resultPDF(m), name = `Bronze-Ielts-mock-test-${m.test}.pdf`;
  if (window.SAVE_FILE && await window.SAVE_FILE(name, file)) return;        // only the demo has its own way to save
  const link = document.createElement("a"), url = URL.createObjectURL(file);
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
