// The LED board. led("KARIM\n2004") lights up that text, one row per line.
{
  // Each letter is 7 rows of 5 dots, written as hex numbers.
  const FONT = {};
  `A0E11111F111111 B1E11111E11111E C0E11101010110E D1E11111111111E E1F10101E10101F F1F10101E101010
G0E11101711110E H1111111F111111 I0E04040404040E J0702020202120C K11121418141211 L1010101010101F
M111B1515111111 N11111915131111 O0E11111111110E P1E11111E101010 Q0E11111115120D R1E11111E141211
S0F10100E01011E T1F040404040404 U1111111111110E V11111111110A04 W11111115151B11 X11110A040A1111
Y11110A04040404 Z1F01020408101F 00E11131519110E 1040C040404040E 20E11010204081F 31F02040201110E
402060A121F0202 51F101E0101110E 60608101E11110E 71F010204080808 80E11110E11110E 90E11110F01020C
_0000000000001F -0000001F000000 :00040400040400 .00000000000C0C`.split(/\s+/).forEach(s => FONT[s[0]] = s.slice(1).match(/../g).map(h => parseInt(h, 16)));

  // The lit dots of one line as [row, column] pairs, for the PDF result.
  window.ledDots = line => [...line].flatMap((ch, i) => (FONT[ch] || []).flatMap((bits, r) => [0, 1, 2, 3, 4].filter(c => bits & (16 >> c)).map(c => [r, i * 6 + c])));

  const canvas = document.getElementById("led"), ctx = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let text = "", start = 0, frame = 0, old = new Set();

  function layout() {
    const w = canvas.clientWidth, h = canvas.clientHeight, lines = text.split("\n");
    const longest = Math.max(...lines.map(l => l.length));
    const size = Math.min(w / Math.max(38, longest * 6 + 3), h / (lines.length * 10 + 1));
    const cols = Math.floor(w / size), rows = Math.floor(h / size), lit = new Set();
    const top = Math.floor((rows - lines.length * 10 + 3) / 2);
    lines.forEach((line, n) => {
      const left = Math.floor((cols - line.length * 6 + 1) / 2);
      [...line].forEach((ch, i) => (FONT[ch] || []).forEach((bits, r) => {
        for (let c = 0; c < 5; c++) if (bits & (16 >> c)) lit.add((top + n * 10 + r) * 1000 + left + i * 6 + c);
      }));
    });
    return { w, h, size, cols, rows, lit };
  }

  function draw(now) {
    const { w, h, size, cols, rows, lit } = layout(), dpr = devicePixelRatio || 1;
    if (canvas.width !== Math.round(w * dpr)) canvas.width = Math.round(w * dpr);
    if (canvas.height !== Math.round(h * dpr)) canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    // New text sweeps in from left to right.
    const sweep = still.matches ? cols : (now - start) / 450 * cols;
    for (const on of [false, true]) {
      ctx.fillStyle = on ? "#fff" : "rgba(40,14,0,.2)";
      ctx.beginPath();
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
        if ((c <= sweep ? lit : old).has(r * 1000 + c) !== on) continue;
        const x = (c + .5) * size, y = (r + .5) * size, d = size * (on ? .43 : .3);
        ctx.moveTo(x + d, y);
        ctx.arc(x, y, d, 0, 7);
      }
      ctx.fill();
    }
    frame = 0;
    if (sweep < cols) frame = requestAnimationFrame(draw); else old = lit;
  }

  const redraw = () => { if (!frame) frame = requestAnimationFrame(draw); };
  window.led = value => {
    value = value.toUpperCase();
    if (value === text) return;
    text = value;
    start = performance.now();
    redraw();
  };
  // karim2004 -> KARIM on one row and 2004 on the next
  window.ledUsername = name => led(name.replace(/(\d{4})/, "\n$1"));
  new ResizeObserver(redraw).observe(canvas);
}
