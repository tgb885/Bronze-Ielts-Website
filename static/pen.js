// The yellow pen. Drag over words, or press one word, to mark it. Do it again to take the mark away.
// Every box with data-ink="name" can be marked. The marks are pairs of places in the text of the box: { name: [[from, to], ...] }.
// They stay in this browser until the test is given in, and they never change the score.
let penOn = true;
const penButton = `<button type="button" id="pen" class="pen" aria-pressed="true">Pen on</button>`;
const penHint = `<p class="hint penhint"><span>Yellow pen: drag over words, or press one word, to mark it. Do it again to take the mark away.</span> <button type="button" class="plain inline" id="wipe" disabled>Remove all marks</button></p>`;
const penKey = id => `ink-${USER.username}-${id}`;
function forgetInk(id) { try { localStorage.removeItem(penKey(id)); } catch (e) { /* no storage */ } }

function yellowPen(id, signal) {
  let ink = {}, marked = false, finger = false, wait = 0;
  try { ink = JSON.parse(localStorage.getItem(penKey(id))) || {}; } catch (e) { /* no storage */ }
  const boxOf = node => (node?.nodeType === 1 ? node : node?.parentElement)?.closest("[data-ink]");
  const place = (box, node, offset) => { const r = document.createRange(); r.setStart(box, 0); r.setEnd(node, offset); return r.toString().length; };

  const letter = c => c && /[\p{L}\p{N}'’-]/u.test(c);

  function draw(box) {
    box.querySelectorAll("mark.ink").forEach(m => m.replaceWith(...m.childNodes));
    box.normalize();
    const walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), texts = [];
    for (let at = 0; walk.nextNode(); at += walk.currentNode.length) texts.push([walk.currentNode, at]);
    for (const [node, at] of texts) {
      if (!node.data.trim() || node.parentElement.closest("select, button, svg")) continue;
      for (const [from, to] of [...(ink[box.dataset.ink] || [])].reverse()) {
        const a = Math.max(0, from - at), b = Math.min(node.length, to - at);
        if (a >= b) continue;
        const part = node.splitText(a), mark = document.createElement("mark");
        part.splitText(b - a);
        mark.className = "ink";
        part.replaceWith(mark);
        mark.append(part);
      }
    }
  }
  function change(box, from, to, always) {      // marks the words from..to, or takes the mark away when all of them are marked
    const name = box.dataset.ink, old = ink[name] || [];
    if (!always && old.some(([a, b]) => a <= from && b >= to)) {
      ink[name] = old.flatMap(([a, b]) => b <= from || a >= to ? [[a, b]] : [[a, from], [to, b]].filter(([x, y]) => y > x));
    } else {
      const near = old.filter(([a, b]) => a <= to && b >= from);
      ink[name] = [...old.filter(p => !near.includes(p)), [Math.min(from, ...near.map(p => p[0])), Math.max(to, ...near.map(p => p[1]))]].sort((x, y) => x[0] - y[0]);
    }
    try { localStorage.setItem(penKey(id), JSON.stringify(ink)); } catch (e) { /* no storage */ }
    draw(box);
    count();
  }
  function markSelection(always) {
    const s = getSelection();
    if (!penOn || !s.rangeCount || s.isCollapsed) return false;
    const r = s.getRangeAt(0), box = boxOf(r.startContainer) || boxOf(r.endContainer);
    if (!box) return false;
    const { startContainer: a, endContainer: b } = r;                  // always whole words
    let i = r.startOffset, j = r.endOffset;
    if (a.nodeType === 3) while (letter(a.data[i]) && letter(a.data[i - 1])) i--;
    if (b.nodeType === 3) while (j && letter(b.data[j - 1]) && letter(b.data[j])) j++;
    let from = box.contains(r.startContainer) ? place(box, a, i) : 0;
    let to = box.contains(r.endContainer) ? place(box, b, j) : box.textContent.length;
    const text = box.textContent;
    while (from < to && /\s/.test(text[from])) from++;
    while (to > from && /\s/.test(text[to - 1])) to--;
    s.removeAllRanges();
    if (from >= to) return false;
    change(box, from, to, always);
    return true;
  }
  function markWord(x, y, target) {
    const spot = document.caretPositionFromPoint?.(x, y), r = spot ? null : document.caretRangeFromPoint?.(x, y);
    const node = spot?.offsetNode || r?.startContainer, offset = spot ? spot.offset : r?.startOffset, box = boxOf(node);
    if (!box || node.nodeType !== 3 || !target.contains(node)) return;
    let a = offset, b = offset;
    while (letter(node.data[a - 1])) a--;
    while (letter(node.data[b])) b++;
    if (a === b) return;
    const word = document.createRange();
    word.setStart(node, a);
    word.setEnd(node, b);
    if (![...word.getClientRects()].some(q => x >= q.left - 2 && x <= q.right + 2 && y >= q.top - 2 && y <= q.bottom + 2)) return;
    const from = place(box, node, a), to = from + b - a;
    change(box, from, to);
  }

  const count = () => { const b = document.getElementById("wipe"); if (b) b.disabled = !Object.values(ink).some(list => list.length); };
  const boxes = () => app.querySelectorAll("[data-ink]");
  const button = document.getElementById("pen"), look = () => { button.setAttribute("aria-pressed", penOn); button.textContent = penOn ? "Pen on" : "Pen off"; boxes().forEach(b => b.classList.toggle("inkable", penOn)); };
  button.onclick = () => { penOn = !penOn; look(); };
  document.getElementById("wipe").onclick = () => { ink = {}; forgetInk(id); boxes().forEach(draw); count(); };

  app.addEventListener("pointerdown", e => { finger = e.pointerType === "touch"; marked = false; }, { signal });
  document.addEventListener("mouseup", e => { if (!finger) marked = markSelection(e.detail > 1); }, { signal });
  document.addEventListener("selectionchange", () => {      // on a phone the words are chosen with a long press
    clearTimeout(wait);
    if (finger) wait = setTimeout(() => markSelection(true), 900);
  }, { signal });
  app.addEventListener("click", e => {
    if (!penOn || !boxOf(e.target)) return;
    if (marked) { e.preventDefault(); marked = false; return; }        // dragging over an option must not choose it
    if (e.detail === 1 && getSelection().isCollapsed && !e.target.closest("label, a, input, select, button, textarea")) markWord(e.clientX, e.clientY, e.target);
  }, { signal, capture: true });
  boxes().forEach(draw);
  look();
  count();
}
