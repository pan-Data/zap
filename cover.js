/* Zap! — capa do dia. Uma cena surreal e calma, original, gerada a partir da data:
   todo mundo vê a mesma capa no mesmo dia, e amanhã ela é outra. */
(function () {
  // [céu alto, horizonte, chão escuro, chão claro, objeto, sombra/acento, luz]
  const PALETTES = [
    { name: "Blue hour", c: ["#22304d", "#c9a7a1", "#1d2433", "#46566c", "#e8d5c4", "#8a9bb3", "#fbe9dc"] },
    { name: "Desert haze", c: ["#7f9cb4", "#ead6bc", "#8c6e54", "#c9a985", "#f3e6d3", "#6b5a4e", "#fff6ea"] },
    { name: "Sea fog", c: ["#86a0a3", "#e0e7e2", "#4e6668", "#93aba8", "#f4efe6", "#5e7b7c", "#ffffff"] },
    { name: "Late gold", c: ["#56688c", "#f0c99a", "#3d3a3a", "#8a7766", "#fbe3bf", "#c98b6b", "#fff4de"] },
    { name: "Lavender dusk", c: ["#3e3a5e", "#dcbac6", "#2e2a3e", "#6f6688", "#f3dce3", "#a08fb5", "#fff0f4"] },
    { name: "Overcast", c: ["#6e7a86", "#cfd1cc", "#3f4448", "#8a8f8f", "#eceae4", "#9aa3a8", "#f7f6f2"] },
    { name: "Night swim", c: ["#0f1a2b", "#3e5b7a", "#0b121c", "#1e3048", "#d7e3ee", "#7f9ab8", "#f2f6fb"] },
    { name: "Peach shore", c: ["#91a9c0", "#f5cdb6", "#7d8f9c", "#c9b8a6", "#fbe6d8", "#d99a82", "#fff7f0"] }
  ];
  const SCENES = ["Still water", "Salt flat", "The door", "Cloud field", "Dunes"];

  function hash(str) { let h = 2166136261; for (const ch of str) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const dayKey = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const EPOCH = Date.UTC(2026, 11, 11);
  const issue = d => Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - EPOCH) / 864e5) + 1;
  function plan(date) {
    const key = dayKey(date), r = rng(hash("zap:" + key));
    return { key, seed: hash("scene:" + key), palette: PALETTES[Math.floor(r() * PALETTES.length)], scene: SCENES[Math.floor(r() * SCENES.length)], issue: issue(date) };
  }

  const lin = (ctx, x0, y0, x1, y1, stops) => { const g = ctx.createLinearGradient(x0, y0, x1, y1); stops.forEach(([o, c]) => g.addColorStop(o, c)); return g; };
  const rad = (ctx, x, y, r0, r1, stops) => { const g = ctx.createRadialGradient(x, y, r0, x, y, r1); stops.forEach(([o, c]) => g.addColorStop(o, c)); return g; };
  const off = (w, h) => { const c = document.createElement("canvas"); c.width = Math.max(1, w | 0); c.height = Math.max(1, h | 0); return c; };
  const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };

  function sky(ctx, W, hz, C, r, sunX, sunY) {
    ctx.fillStyle = lin(ctx, 0, 0, 0, hz, [[0, C[0]], [.62, C[1]], [1, C[1]]]); ctx.fillRect(0, 0, W, hz + 1);
    const R = Math.max(W, hz) * (.55 + r() * .25);
    ctx.fillStyle = rad(ctx, sunX, sunY, 0, R, [[0, rgba(C[6], .55)], [.25, rgba(C[6], .18)], [1, rgba(C[6], 0)]]); ctx.fillRect(0, 0, W, hz + 1);
    if (r() < .55) { const sr = Math.min(W, hz) * .05; ctx.fillStyle = rad(ctx, sunX, sunY, 0, sr, [[0, rgba(C[6], .95)], [.7, rgba(C[6], .7)], [1, rgba(C[6], 0)]]); ctx.beginPath(); ctx.arc(sunX, sunY, sr, 0, 7); ctx.fill(); }
  }

  function clouds(ctx, W, y0, y1, C, r, n, a) {
    for (let i = 0; i < n; i++) {
      const cx = r() * W * 1.2 - W * .1, cy = y0 + (y1 - y0) * r() ** 1.4, w = W * (.12 + r() * .28), puffs = 6 + Math.floor(r() * 8);
      for (let j = 0; j < puffs; j++) {
        const px = cx + (r() - .5) * w, py = cy + (r() - .5) * w * .12, pr = w * (.12 + r() * .18);
        ctx.fillStyle = rad(ctx, px, py - pr * .2, 0, pr, [[0, rgba(C[6], a)], [.6, rgba(C[6], a * .45)], [1, rgba(C[6], 0)]]);
        ctx.beginPath(); ctx.ellipse(px, py, pr, pr * .55, 0, 0, 7); ctx.fill();
      }
    }
  }

  function haze(ctx, W, hz, H, C) { ctx.fillStyle = lin(ctx, 0, hz - H * .12, 0, hz + H * .06, [[0, rgba(C[6], 0)], [.6, rgba(C[6], .32)], [1, rgba(C[6], 0)]]); ctx.fillRect(0, hz - H * .12, W, H * .18); }
  function plain(ctx, W, H, hz, C) { ctx.fillStyle = lin(ctx, 0, hz, 0, H, [[0, C[3]], [1, C[2]]]); ctx.fillRect(0, hz, W, H - hz); }

  const side = r => (r() < .5 ? .1 + r() * .2 : .7 + r() * .2);
  function sphere(ctx, x, y, R, C) {
    ctx.fillStyle = rad(ctx, x - R * .35, y - R * .45, R * .05, R * 1.1, [[0, C[6]], [.35, C[4]], [.85, C[5]], [1, C[2]]]);
    ctx.beginPath(); ctx.arc(x, y, R, 0, 7); ctx.fill();
  }
  function figure(ctx, x, y, h, color) {
    const w = h * .26; ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(x, y - h * .9, h * .095, 0, 7); ctx.fill();
    ctx.beginPath(); ctx.moveTo(x - w * .5, y - h * .78); ctx.lineTo(x + w * .5, y - h * .78); ctx.lineTo(x + w * .36, y - h * .4); ctx.lineTo(x + w * .2, y); ctx.lineTo(x + w * .05, y); ctx.lineTo(x, y - h * .34); ctx.lineTo(x - w * .05, y); ctx.lineTo(x - w * .2, y); ctx.lineTo(x - w * .36, y - h * .4); ctx.closePath(); ctx.fill();
  }
  function longShadow(ctx, x, y, h, skew, color) { ctx.save(); ctx.translate(x, y); ctx.transform(1, 0, skew, .12, 0, 0); figure(ctx, 0, 0, h, color); ctx.restore(); }

  function stillWater(ctx, W, H, C, r) {
    const hz = Math.round(H * (.5 + r() * .08)), top = off(W, hz), t = top.getContext("2d");
    const sx = W * (.25 + r() * .5), sy = hz * (.55 + r() * .3);
    sky(t, W, hz, C, r, sx, sy); clouds(t, W, hz * .15, hz * .8, C, r, 5 + Math.floor(r() * 4), .16);
    const withOrb = r() < .5;
    if (withOrb) sphere(t, W * side(r), hz * (.55 + r() * .2), Math.min(W, H) * (.045 + r() * .03), C);
    ctx.drawImage(top, 0, 0);
    ctx.fillStyle = C[1]; ctx.fillRect(0, hz - 1, W, H - hz + 1);
    ctx.save(); ctx.translate(0, hz * 2 - 1); ctx.scale(1, -1); ctx.globalAlpha = .85; ctx.drawImage(top, 0, 0); ctx.restore();
    ctx.fillStyle = lin(ctx, 0, hz, 0, H, [[0, rgba(C[2], .12)], [1, rgba(C[2], .7)]]); ctx.fillRect(0, hz, W, H - hz);
    ctx.save(); ctx.globalAlpha = .06; ctx.fillStyle = C[6];
    for (let y = hz + 3; y < H; y += 4 + (y - hz) * .03) ctx.fillRect(0, y, W, 1);
    ctx.restore();
    haze(ctx, W, hz, H, C);
    if (!withOrb) figure(ctx, W * side(r), hz + (H - hz) * .28, H * .055, rgba(C[2], .9));
  }

  function saltFlat(ctx, W, H, C, r) {
    const hz = H * (.56 + r() * .1), sx = W * (r() < .5 ? .15 + r() * .2 : .65 + r() * .2), sy = hz * (.75 + r() * .15);
    sky(ctx, W, hz, C, r, sx, sy); clouds(ctx, W, hz * .1, hz * .7, C, r, 4 + Math.floor(r() * 4), .14);
    plain(ctx, W, H, hz, C); haze(ctx, W, hz, H, C);
    const fx = W * side(r), fy = hz + (H - hz) * (.25 + r() * .25), fh = H * .07, dir = sx < fx ? 1 : -1;
    longShadow(ctx, fx, fy, fh, dir * 7, rgba(C[2], .35));
    figure(ctx, fx, fy, fh, rgba(C[2], .92));
    if (r() < .6) { const R = Math.min(W, H) * (.03 + r() * .03), ox = Math.min(W * .94, Math.max(W * .06, fx + (fx < W / 2 ? 1 : -1) * W * (.05 + r() * .1))), oy = hz - H * (.08 + r() * .14); sphere(ctx, ox, oy, R, C); ctx.fillStyle = rgba(C[2], .2); ctx.beginPath(); ctx.ellipse(ox, hz + (H - hz) * .15, R * 1.4, R * .18, 0, 0, 7); ctx.fill(); }
  }

  function door(ctx, W, H, C, r) {
    const hz = H * (.6 + r() * .08), sx = W * (.2 + r() * .6), sy = hz * .7;
    sky(ctx, W, hz, C, r, sx, sy); clouds(ctx, W, hz * .1, hz * .75, C, r, 5, .13);
    plain(ctx, W, H, hz, C); haze(ctx, W, hz, H, C);
    const dw = Math.min(W, H) * (.09 + r() * .04), dh = dw * 2.05, dx = W * side(r) - dw / 2, dy = hz + (H - hz) * .18 - dh;
    ctx.fillStyle = rgba(C[2], .3); ctx.beginPath(); ctx.moveTo(dx, dy + dh); ctx.lineTo(dx + dw, dy + dh); ctx.lineTo(dx + dw + W * .22, dy + dh + (H - hz) * .2); ctx.lineTo(dx + W * .22, dy + dh + (H - hz) * .2); ctx.fill();
    const fr = dw * .07; ctx.fillStyle = C[2]; ctx.fillRect(dx - fr, dy - fr, dw + fr * 2, dh + fr);
    const alt = PALETTES[Math.floor(r() * PALETTES.length)].c;
    ctx.fillStyle = lin(ctx, 0, dy, 0, dy + dh, [[0, alt[0]], [.7, alt[1]], [1, alt[3]]]); ctx.fillRect(dx, dy, dw, dh);
    ctx.fillStyle = rad(ctx, dx + dw / 2, dy + dh * .62, 0, dw * .7, [[0, rgba(alt[6], .7)], [1, rgba(alt[6], 0)]]); ctx.fillRect(dx, dy, dw, dh);
  }

  function cloudField(ctx, W, H, C, r) {
    sky(ctx, W, H, C, r, W * (.3 + r() * .4), H * (.3 + r() * .3));
    ctx.fillStyle = lin(ctx, 0, 0, 0, H, [[0, rgba(C[0], 0)], [1, rgba(C[1], .5)]]); ctx.fillRect(0, 0, W, H);
    clouds(ctx, W, H * .05, H * .95, C, r, 14 + Math.floor(r() * 6), .2);
    const x = W * side(r), y = H * (.25 + r() * .3), s = Math.min(W, H);
    if (r() < .5) sphere(ctx, x, y, s * (.035 + r() * .02), C);
    else {
      ctx.fillStyle = lin(ctx, x, y - s * .05, x, y + s * .05, [[0, C[4]], [1, C[5]]]);
      ctx.beginPath(); ctx.moveTo(x - s * .07, y); ctx.quadraticCurveTo(x - s * .05, y - s * .045, x, y - s * .04); ctx.quadraticCurveTo(x + s * .06, y - s * .035, x + s * .07, y); ctx.quadraticCurveTo(x + s * .02, y + s * .08, x - s * .07, y); ctx.fill();
    }
  }

  function dunes(ctx, W, H, C, r) {
    const hz = H * (.5 + r() * .08), sx = W * (.2 + r() * .6), sy = hz * (.6 + r() * .3);
    sky(ctx, W, hz + H * .1, C, r, sx, sy); clouds(ctx, W, hz * .1, hz * .7, C, r, 4, .12);
    const layers = 5;
    for (let i = 0; i < layers; i++) {
      const t = i / (layers - 1), base = hz + (H - hz) * (t * .85), amp = H * (.025 + t * .05), fq = (1.2 + r() * 1.5) / W, ph = r() * 9, col = t < .5 ? C[3] : C[2];
      ctx.fillStyle = lin(ctx, 0, base - amp, 0, H, [[0, rgba(col, .55 + t * .45)], [1, rgba(C[2], 1)]]);
      ctx.beginPath(); ctx.moveTo(0, H);
      for (let x = 0; x <= W; x += W / 120) ctx.lineTo(x, base - amp * (Math.sin(x * fq * 6.283 + ph) * .6 + Math.sin(x * fq * 15 + ph * 2) * .25));
      ctx.lineTo(W, H); ctx.closePath(); ctx.fill();
      if (i === 1) haze(ctx, W, base, H, C);
    }
    if (r() < .7) figure(ctx, W * side(r), hz + (H - hz) * .55, H * .045, rgba(C[2], .95));
  }

  let grain = null;
  function finish(ctx, W, H) {
    if (!grain) { grain = off(160, 160); const g = grain.getContext("2d"), im = g.createImageData(160, 160); for (let i = 0; i < im.data.length; i += 4) { const v = Math.random() * 255 | 0; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 14; } g.putImageData(im, 0, 0); }
    ctx.save(); ctx.globalCompositeOperation = "overlay"; ctx.fillStyle = ctx.createPattern(grain, "repeat"); ctx.fillRect(0, 0, W, H); ctx.restore();
    ctx.fillStyle = rad(ctx, W / 2, H * .45, Math.min(W, H) * .45, Math.hypot(W, H) * .62, [[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,.3)"]]); ctx.fillRect(0, 0, W, H);
  }

  function draw(canvas, date, opts) {
    opts = opts || {};
    const P = plan(date || new Date()), r = rng(P.seed);
    const dpr = Math.min(opts.dpr || window.devicePixelRatio || 1, 2);
    const cw = canvas.clientWidth || opts.width || 800, ch = canvas.clientHeight || opts.height || 600;
    const W = Math.round(cw * dpr), H = Math.round(ch * dpr);
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext("2d"), C = P.palette.c;
    ({ "Still water": stillWater, "Salt flat": saltFlat, "The door": door, "Cloud field": cloudField, "Dunes": dunes })[P.scene](ctx, W, H, C, r);
    finish(ctx, W, H);
    return P;
  }

  window.ZapCover = { draw, plan, dayKey, issue, PALETTES };
})();
