/* Zap! — capa do dia. Um pôster de formas geométricas no espírito Memphis dos anos 90,
   gerado a partir da data: todo mundo vê o mesmo no mesmo dia, e amanhã é outro. */
(function () {
  // [fundo, cor A, cor B, cor C, tinta, papel]
  const PALETTES = [
    { name: "Electric", c: ["#2b2bff", "#ffe14d", "#ff4fa3", "#3dffb8", "#111111", "#ffffff"] },
    { name: "Bubblegum", c: ["#ff4fa3", "#ffe14d", "#2b2bff", "#3dffb8", "#111111", "#ffffff"] },
    { name: "Mint", c: ["#3dffb8", "#ff4fa3", "#2b2bff", "#ffe14d", "#111111", "#ffffff"] },
    { name: "Lemon", c: ["#ffe14d", "#ff4fa3", "#2b2bff", "#00c2ff", "#111111", "#ffffff"] },
    { name: "Grape", c: ["#7b2bff", "#ffe14d", "#3dffb8", "#ff7a00", "#111111", "#ffffff"] },
    { name: "Tangerine", c: ["#ff7a00", "#2b2bff", "#fff3b0", "#ff4fa3", "#111111", "#ffffff"] },
    { name: "Cyan", c: ["#00c2ff", "#ffe14d", "#ff4fa3", "#7b2bff", "#111111", "#ffffff"] },
    { name: "Night", c: ["#16161d", "#ffe14d", "#ff4fa3", "#3dffb8", "#000000", "#ffffff"] },
    { name: "Paper", c: ["#f4efe3", "#ff4fa3", "#2b2bff", "#ffe14d", "#111111", "#ffffff"] }
  ];
  const LAYOUTS = ["Confetti", "Orbit", "Corners", "Sticker bomb"];

  function hash(str) { let h = 2166136261; for (const ch of str) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const dayKey = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const EPOCH = Date.UTC(2026, 11, 11);
  const issue = d => Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - EPOCH) / 864e5) + 1;
  function plan(date) {
    const key = dayKey(date), r = rng(hash("zap90:" + key));
    return { key, seed: hash("cover90:" + key), palette: PALETTES[Math.floor(r() * PALETTES.length)], scene: LAYOUTS[Math.floor(r() * LAYOUTS.length)], issue: issue(date) };
  }

  /* formas: cada uma desenhada com contorno preto e sombra dura deslocada */
  function shape(ctx, kind, x, y, s, rot, fill, C, u) {
    const ink = C[4], lw = Math.max(2, u * 3.2), off = u * 6;
    const path = () => {
      ctx.beginPath();
      switch (kind) {
        case "circle": ctx.arc(0, 0, s / 2, 0, 7); break;
        case "half": ctx.arc(0, s * .12, s / 2, Math.PI, 0); ctx.closePath(); break;
        case "tri": ctx.moveTo(0, -s * .55); ctx.lineTo(s * .52, s * .4); ctx.lineTo(-s * .52, s * .4); ctx.closePath(); break;
        case "square": ctx.rect(-s * .42, -s * .42, s * .84, s * .84); break;
        case "pill": { const w = s * 1.1, h = s * .34, r = h / 2; ctx.moveTo(-w / 2 + r, -h / 2); ctx.arcTo(w / 2, -h / 2, w / 2, h / 2, r); ctx.arcTo(w / 2, h / 2, -w / 2, h / 2, r); ctx.arcTo(-w / 2, h / 2, -w / 2, -h / 2, r); ctx.arcTo(-w / 2, -h / 2, w / 2, -h / 2, r); ctx.closePath(); break; }
        case "plus": { const a = s * .5, b = s * .16; ctx.moveTo(-b, -a); ctx.lineTo(b, -a); ctx.lineTo(b, -b); ctx.lineTo(a, -b); ctx.lineTo(a, b); ctx.lineTo(b, b); ctx.lineTo(b, a); ctx.lineTo(-b, a); ctx.lineTo(-b, b); ctx.lineTo(-a, b); ctx.lineTo(-a, -b); ctx.lineTo(-b, -b); ctx.closePath(); break; }
        case "bolt": { const k = s / 24; const p = [[13.4, 1.8], [4.2, 13.6], [10.6, 13.6], [9.6, 22.2], [19.8, 9.2], [13.3, 9.2]]; p.forEach(([px, py], i) => i ? ctx.lineTo((px - 12) * k, (py - 12) * k) : ctx.moveTo((px - 12) * k, (py - 12) * k)); ctx.closePath(); break; }
      }
    };
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.lineJoin = "round"; ctx.lineCap = "round";
    if (kind === "squiggle" || kind === "zigzag" || kind === "ring") {
      const line = () => {
        ctx.beginPath();
        if (kind === "ring") ctx.arc(0, 0, s / 2, 0, 7);
        else { const n = kind === "zigzag" ? 7 : 40, w = s * 1.3; for (let i = 0; i <= n; i++) { const t = i / n, px = -w / 2 + w * t, py = kind === "zigzag" ? (i % 2 ? -1 : 1) * s * .14 : Math.sin(t * Math.PI * 4) * s * .14; i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); } }
      };
      const thick = u * (kind === "ring" ? 16 : 14);
      ctx.save(); ctx.translate(off, off); line(); ctx.strokeStyle = ink; ctx.lineWidth = thick + lw * 2; ctx.stroke(); ctx.restore();
      line(); ctx.strokeStyle = ink; ctx.lineWidth = thick + lw * 2; ctx.stroke(); line(); ctx.strokeStyle = fill; ctx.lineWidth = thick; ctx.stroke();
    } else if (kind === "dots") {
      const n = 5, g = s / n;
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { ctx.beginPath(); ctx.arc(-s / 2 + g * (i + .5), -s / 2 + g * (j + .5), g * .18, 0, 7); ctx.fillStyle = ink; ctx.fill(); }
    } else if (kind === "checker") {
      const n = 4, g = s / n;
      ctx.save(); ctx.translate(off, off); ctx.fillStyle = ink; ctx.fillRect(-s / 2, -s / 2, s, s); ctx.restore();
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { ctx.fillStyle = (i + j) % 2 ? ink : C[5]; ctx.fillRect(-s / 2 + g * i, -s / 2 + g * j, g + .5, g + .5); }
      ctx.strokeStyle = ink; ctx.lineWidth = lw; ctx.strokeRect(-s / 2, -s / 2, s, s);
    } else {
      ctx.save(); ctx.translate(off, off); path(); ctx.fillStyle = ink; ctx.fill(); ctx.restore();
      path(); ctx.fillStyle = fill; ctx.fill(); ctx.strokeStyle = ink; ctx.lineWidth = lw; ctx.stroke();
    }
    ctx.restore();
  }

  function draw(canvas, date, opts) {
    opts = opts || {};
    const P = plan(date || new Date()), r = rng(P.seed);
    const dpr = Math.min(opts.dpr || window.devicePixelRatio || 1, 2);
    const cw = canvas.clientWidth || opts.width || 800, ch = canvas.clientHeight || opts.height || 600;
    const W = Math.round(cw * dpr), H = Math.round(ch * dpr);
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext("2d"), C = P.palette.c, m = Math.min(W, H), u = dpr * Math.max(.6, Math.min(1.2, m / dpr / 800));
    ctx.fillStyle = C[0]; ctx.fillRect(0, 0, W, H);
    // textura leve de pontinhos
    ctx.save(); ctx.globalAlpha = .12; ctx.fillStyle = C[4]; const gs = 26 * dpr;
    for (let y = gs / 2; y < H; y += gs) for (let x = (Math.floor(y / gs) % 2) * gs / 2; x < W; x += gs) { ctx.beginPath(); ctx.arc(x, y, 1.6 * dpr, 0, 7); ctx.fill(); }
    ctx.restore();
    const fills = [C[1], C[2], C[3], C[5]];
    const kinds = ["circle", "half", "tri", "square", "pill", "plus", "squiggle", "zigzag", "ring", "dots", "checker", "bolt"];
    const calm = !!opts.calm, cut = n => calm ? Math.max(2, Math.round(n * .55)) : n;
    const cx = W / 2, cy = H / 2, clear = m * (calm ? .46 : .3);
    const spot = (minR) => { for (let k = 0; k < 40; k++) { const x = r() * W, y = r() * H; if (Math.hypot((x - cx) / (W / m), (y - cy) / (H / m)) > minR) return [x, y]; } return [r() < .5 ? W * .1 : W * .9, r() * H]; };
    const layout = P.scene;
    const items = [];
    if (layout === "Corners") {
      const corners = [[0, 0], [W, 0], [0, H], [W, H]];
      corners.forEach(([x, y]) => items.push([pickK(), x + (x ? -1 : 1) * m * (.08 + r() * .08), y + (y ? -1 : 1) * m * (.08 + r() * .08), m * (.26 + r() * .14)]));
      for (let i = 0; i < cut(6); i++) { const [x, y] = spot(clear * 1.1); items.push([pickK(), x, y, m * (.06 + r() * .08)]); }
    } else if (layout === "Orbit") {
      const n = cut(9 + Math.floor(r() * 4));
      for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2 + r() * .4, R = m * (calm ? .56 + r() * .1 : .36 + r() * .14); items.push([pickK(), cx + Math.cos(a) * R * (W / m) * .9, cy + Math.sin(a) * R, m * (.08 + r() * .1)]); }
    } else if (layout === "Sticker bomb") {
      for (let i = 0; i < cut(16); i++) { const [x, y] = spot(clear); items.push([pickK(), x, y, m * (.07 + r() * .13)]); }
    } else {
      for (let i = 0; i < cut(12); i++) { const [x, y] = spot(clear); items.push([pickK(), x, y, m * (.05 + r() * .12)]); }
      ctx.save(); for (let i = 0; i < (calm ? 0 : 28); i++) { const [x, y] = spot(clear * .9); ctx.save(); ctx.translate(x, y); ctx.rotate(r() * 3.14); ctx.fillStyle = fills[i % 4]; ctx.strokeStyle = C[4]; ctx.lineWidth = u * 2; ctx.beginPath(); ctx.rect(-m * .012, -m * .004, m * .024, m * .008); ctx.fill(); ctx.stroke(); ctx.restore(); } ctx.restore();
    }
    function pickK() { return kinds[Math.floor(r() * kinds.length)]; }
    items.sort((a, b) => b[3] - a[3]).forEach(([k, x, y, s], i) => shape(ctx, k, x, y, s, (r() - .5) * 1.2, fills[(i + Math.floor(r() * 4)) % 4], C, u));
    return P;
  }

  window.ZapCover = { draw, plan, dayKey, issue, PALETTES };
})();
