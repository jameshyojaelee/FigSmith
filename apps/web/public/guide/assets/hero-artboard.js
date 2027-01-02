/* ============================================================================
   FigSmith Guide: physical-mm hero artboard
   One canvas, drawn in millimetres on a nature-2col sheet (183 x 110 mm). On
   narrow screens the sheet becomes nature-1col (89 x 110 mm), so print type
   keeps its true size instead of shrinking.

   Geometry follows crates/figsmith-bio: leaflets offset along the unit normal
   with the cusp guard h_eff = min(h, 0.82 / |k|), and right-handed B-DNA with a
   130 degree strand offset at 10.5 bp per turn. Color-vision simulation and
   CIEDE2000 follow crates/figsmith-core/src/color.rs.

   Exposes window.FIGSMITH_GUIDE.initHeroArtboard(opts?) and the drawing kit
   window.FIGSMITH_GUIDE.draft, which interactive-labs.js reuses.
   ============================================================================ */
(function () {
  'use strict';

  const NS = (window.FIGSMITH_GUIDE = window.FIGSMITH_GUIDE || {});
  const TAU = Math.PI * 2;
  const PT = 25.4 / 72; // one point in mm
  const INK = '#171614';
  const SOFT = '#5a564f';
  const RULE = '#dedad2';
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
  const reduced = () => (NS.motion ? NS.motion.reducedMotion() : window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  /* ==========================================================================
     Color vision
     ========================================================================== */
  const CVD = {
    protanopia: [0.152286, 1.052583, -0.204868, 0.114503, 0.786281, 0.099216, -0.003882, -0.048116, 1.051998],
    deuteranopia: [0.367322, 0.860646, -0.227968, 0.280085, 0.672501, 0.047413, -0.01182, 0.04294, 0.968881],
  };
  const TRITAN_A = [1.01354, 0.14268, -0.15622, -0.01181, 0.87561, 0.13619, 0.07707, 0.81208, 0.11085];
  const TRITAN_B = [0.93337, 0.19999, -0.13336, 0.05809, 0.82565, 0.11626, -0.37923, 1.13825, 0.24098];

  const toLinear = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  const toSrgb = (c) => {
    const v = clamp(c, 0, 1);
    return v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055;
  };
  const LUT = Float64Array.from({ length: 256 }, (_, i) => toLinear(i / 255));
  const hexToLinear = (h) => [1, 3, 5].map((i) => LUT[parseInt(h.slice(i, i + 2), 16)]);

  function simulateLinear(c, mode) {
    if (mode === 'normal') return c;
    let m = CVD[mode];
    if (mode === 'tritanopia') m = 0.34478 * c[0] - 0.24645 * c[1] - 0.09833 * c[2] >= 0 ? TRITAN_A : TRITAN_B;
    return [0, 3, 6].map((r) => clamp(m[r] * c[0] + m[r + 1] * c[1] + m[r + 2] * c[2], 0, 1));
  }

  const simCache = new Map();
  function simulateHex(hex, mode) {
    if (!mode || mode === 'normal') return hex;
    const key = mode + hex;
    let v = simCache.get(key);
    if (!v) {
      v = '#' + simulateLinear(hexToLinear(hex), mode)
        .map((c) => Math.round(toSrgb(c) * 255).toString(16).padStart(2, '0')).join('');
      simCache.set(key, v);
    }
    return v;
  }

  /* Same transform, per pixel, for raster panels. */
  function simulateImage(ctx, w, h, mode) {
    if (!mode || mode === 'normal') return;
    const img = ctx.getImageData(0, 0, w, h);
    const d = img.data;
    for (let i = 0; i < d.length; i += 4) {
      const s = simulateLinear([LUT[d[i]], LUT[d[i + 1]], LUT[d[i + 2]]], mode);
      d[i] = toSrgb(s[0]) * 255;
      d[i + 1] = toSrgb(s[1]) * 255;
      d[i + 2] = toSrgb(s[2]) * 255;
    }
    ctx.putImageData(img, 0, 0);
  }

  function toLab(l) {
    const f = (t) => (t > 216 / 24389 ? Math.cbrt(t) : (t * 841) / 108 + 4 / 29);
    const x = f((0.4124564 * l[0] + 0.3575761 * l[1] + 0.1804375 * l[2]) / 0.95047);
    const y = f(0.2126729 * l[0] + 0.7151522 * l[1] + 0.072175 * l[2]);
    const z = f((0.0193339 * l[0] + 0.119192 * l[1] + 0.9503041 * l[2]) / 1.08883);
    return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
  }

  function ciede2000(p, q) {
    const rad = Math.PI / 180;
    const cm = (Math.hypot(p[1], p[2]) + Math.hypot(q[1], q[2])) / 2;
    const g = 0.5 * (1 - Math.sqrt(Math.pow(cm, 7) / (Math.pow(cm, 7) + Math.pow(25, 7))));
    const a1 = p[1] * (1 + g);
    const a2 = q[1] * (1 + g);
    const c1 = Math.hypot(a1, p[2]);
    const c2 = Math.hypot(a2, q[2]);
    const hue = (b, a) => (a || b ? (Math.atan2(b, a) / rad + 360) % 360 : 0);
    const h1 = hue(p[2], a1);
    const h2 = hue(q[2], a2);
    const dl = q[0] - p[0];
    const dc = c2 - c1;
    let dh = h2 - h1;
    if (c1 * c2 === 0) dh = 0;
    else if (dh > 180) dh -= 360;
    else if (dh < -180) dh += 360;
    const dH = 2 * Math.sqrt(c1 * c2) * Math.sin((dh / 2) * rad);
    const lm = (p[0] + q[0]) / 2;
    const cp = (c1 + c2) / 2;
    let hm = h1 + h2;
    if (c1 * c2 !== 0) {
      if (Math.abs(h1 - h2) <= 180) hm /= 2;
      else hm = hm < 360 ? (hm + 360) / 2 : (hm - 360) / 2;
    }
    const t = 1 - 0.17 * Math.cos((hm - 30) * rad) + 0.24 * Math.cos(2 * hm * rad) +
      0.32 * Math.cos((3 * hm + 6) * rad) - 0.2 * Math.cos((4 * hm - 63) * rad);
    const sl = 1 + (0.015 * Math.pow(lm - 50, 2)) / Math.sqrt(20 + Math.pow(lm - 50, 2));
    const sc = 1 + 0.045 * cp;
    const sh = 1 + 0.015 * cp * t;
    const rt = -2 * Math.sqrt(Math.pow(cp, 7) / (Math.pow(cp, 7) + Math.pow(25, 7))) *
      Math.sin(60 * Math.exp(-Math.pow((hm - 275) / 25, 2)) * rad);
    return Math.sqrt(Math.pow(dl / sl, 2) + Math.pow(dc / sc, 2) + Math.pow(dH / sh, 2) + rt * (dc / sc) * (dH / sh));
  }

  function deltaE(a, b, mode) {
    return ciede2000(
      toLab(simulateLinear(hexToLinear(a), mode || 'normal')),
      toLab(simulateLinear(hexToLinear(b), mode || 'normal')));
  }

  /* ==========================================================================
     Drawing kit. Every coordinate is in mm; type is in points.
     ========================================================================== */
  function fitCanvas(canvas, w, h) {
    const dpr = Math.min(3, window.devicePixelRatio || 1);
    const pw = Math.round(w * dpr);
    const ph = Math.round(h * dpr);
    if (canvas.width !== pw) canvas.width = pw;
    if (canvas.height !== ph) canvas.height = ph;
    return dpr;
  }

  /* Type is laid out at 20x and scaled back, so small sizes keep exact advances. */
  function text(ctx, str, x, y, o) {
    const p = o || {};
    ctx.save();
    ctx.translate(x, y);
    if (p.rotate) ctx.rotate(p.rotate);
    ctx.scale(0.05, 0.05);
    ctx.font = (p.italic ? 'italic ' : '') + (p.bold ? '700 ' : '400 ') + (p.pt || 7) * PT * 20 + "px Arimo, 'STIX Two Math', Arial, sans-serif";
    ctx.textAlign = p.align || 'left';
    ctx.textBaseline = p.base || 'alphabetic';
    if (p.halo) {
      ctx.strokeStyle = p.halo;
      ctx.lineWidth = 22;
      ctx.lineJoin = 'round';
      ctx.strokeText(str, 0, 0);
    }
    ctx.fillStyle = p.color || INK;
    ctx.fillText(str, 0, 0);
    const w = ctx.measureText(str).width * 0.05;
    ctx.restore();
    return w;
  }

  function line(ctx, pts, color, width, dash) {
    if (pts.length < 2) return;
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.setLineDash(dash || []);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function disc(ctx, x, y, r, fill, stroke, width) {
    if (r <= 0) return;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width || 0.2; ctx.stroke(); }
  }

  function box(ctx, x, y, w, h, r, fill, stroke, width) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width || 0.2; ctx.stroke(); }
  }

  /* Dimension line with end ticks, the way a drafter marks a length. */
  function dimension(ctx, x1, x2, y, label, color) {
    line(ctx, [[x1, y], [x2, y]], color, 0.2);
    line(ctx, [[x1, y - 1], [x1, y + 1]], color, 0.2);
    line(ctx, [[x2, y - 1], [x2, y + 1]], color, 0.2);
    text(ctx, label, (x1 + x2) / 2, y + 3.4, { pt: 6, align: 'center', color: color });
  }

  /* Sample y(x) over [x0, x1] into frames with arc length, normal and curvature. */
  function spine(fn, x0, x1, n) {
    const f = [];
    let s = 0;
    for (let i = 0; i <= n; i++) {
      const x = lerp(x0, x1, i / n);
      const y = fn(x);
      if (i) s += Math.hypot(x - f[i - 1].x, y - f[i - 1].y);
      f.push({ x: x, y: y, s: s });
    }
    f.forEach((p, i) => {
      const a = f[Math.max(0, i - 1)];
      const b = f[Math.min(n, i + 1)];
      const l = Math.hypot(b.x - a.x, b.y - a.y);
      p.tx = (b.x - a.x) / l;
      p.ty = (b.y - a.y) / l;
      p.nx = p.ty;
      p.ny = -p.tx;
    });
    f.forEach((p, i) => {
      const a = f[Math.max(0, i - 1)];
      const b = f[Math.min(n, i + 1)];
      p.k = -((b.nx - a.nx) * p.tx + (b.ny - a.ny) * p.ty) / (b.s - a.s);
    });
    f.length_mm = s;
    return f;
  }

  function frameAt(frames, s) {
    let lo = 0;
    let hi = frames.length - 1;
    while (hi - lo > 1) {
      const m = (lo + hi) >> 1;
      if (frames[m].s < s) lo = m; else hi = m;
    }
    const a = frames[lo];
    const b = frames[hi];
    const t = clamp((s - a.s) / (b.s - a.s || 1), 0, 1);
    const o = {};
    ['x', 'y', 's', 'tx', 'ty', 'nx', 'ny', 'k'].forEach((key) => { o[key] = lerp(a[key], b[key], t); });
    return o;
  }

  const halfThickness = (h, sigma, k) => (sigma * k > 1e-9 ? Math.min(h, 0.82 / (sigma * k)) : h);

  /* Heads spaced evenly along each leaflet's own arc, with a gap for a receptor. */
  function leaflet(frames, sigma, h, r, gap) {
    const total = frames.length_mm;
    const ranges = gap ? [[0, gap[0]], [gap[1], total]] : [[0, total]];
    const heads = [];
    ranges.forEach((range) => {
      const pts = frames.filter((f) => f.s >= range[0] && f.s <= range[1]).map((f) => {
        const he = halfThickness(h, sigma, f.k);
        return { x: f.x + f.nx * sigma * he, y: f.y + f.ny * sigma * he, f: f, he: he };
      });
      if (pts.length < 2) return;
      let arc = 0;
      pts.forEach((p, i) => { if (i) arc += Math.hypot(p.x - pts[i - 1].x, p.y - pts[i - 1].y); p.a = arc; });
      const n = Math.max(1, Math.round((arc - r * 2) / (r * 2.16)));
      let j = 1;
      for (let i = 0; i <= n; i++) {
        const target = r + ((arc - r * 2) * i) / n;
        while (j < pts.length - 1 && pts[j].a < target) j++;
        const a = pts[j - 1];
        const b = pts[j];
        const t = clamp((target - a.a) / (b.a - a.a || 1), 0, 1);
        heads.push({ x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), nx: a.f.nx, ny: a.f.ny, tx: a.f.tx, ty: a.f.ty, he: a.he, s: lerp(a.f.s, b.f.s, t) });
      }
    });
    return heads;
  }

  /* Returns the lipid counts. env.C maps an ink through the active simulation. */
  function drawBilayer(ctx, env, frames, o) {
    const C = env.C;
    const h = o.h;
    const r = o.r;
    const grow = o.progress === undefined ? 1 : o.progress;
    const total = frames.length_mm;
    const edge = total * grow * 1.15;
    const counts = [];
    const gap = o.gap;
    (gap ? [[0, gap[0]], [gap[1], total]] : [[0, total]]).forEach((range) => {
      const part = frames.filter((f) => f.s >= range[0] && f.s <= Math.min(range[1], edge));
      if (part.length < 2) return;
      ctx.beginPath();
      part.forEach((f, i) => { const q = halfThickness(h, 1, f.k); ctx[i ? 'lineTo' : 'moveTo'](f.x + f.nx * q, f.y + f.ny * q); });
      part.slice().reverse().forEach((f) => { const q = halfThickness(h, -1, f.k); ctx.lineTo(f.x - f.nx * q, f.y - f.ny * q); });
      ctx.closePath();
      ctx.fillStyle = C('#f1ece1');
      ctx.fill();
    });
    [1, -1].forEach((sigma) => {
      const heads = leaflet(frames, sigma, h, r, gap);
      counts.push(heads.length);
      ctx.beginPath();
      heads.forEach((p, i) => {
        if (p.s > edge) return;
        const len = 0.88 * p.he - 0.85 * r;
        const sway = (((i * 7919) % 13) / 13 - 0.5) * r * 0.5;
        [-0.42, 0.42].forEach((side) => {
          const ox = p.tx * r * side;
          const oy = p.ty * r * side;
          const x0 = p.x + ox - p.nx * sigma * r * 0.8;
          const y0 = p.y + oy - p.ny * sigma * r * 0.8;
          ctx.moveTo(x0, y0);
          ctx.quadraticCurveTo(
            x0 - p.nx * sigma * len * 0.55 + p.tx * (sway + side * r * 0.5), y0 - p.ny * sigma * len * 0.55 + p.ty * (sway + side * r * 0.5),
            x0 - p.nx * sigma * len, y0 - p.ny * sigma * len);
        });
      });
      ctx.strokeStyle = C('#a0988a');
      ctx.lineWidth = r * 0.24;
      ctx.stroke();
      heads.forEach((p) => {
        const pop = clamp((edge - p.s) / 9, 0, 1);
        disc(ctx, p.x, p.y, r * (grow >= 1 ? 1 : ease(pop)), C('#6794b8'), C('#2c4a63'), r * 0.2);
      });
    });
    return counts;
  }

  /* Seven rigid helices, antiparallel turns, N-terminus out, C-terminus in. */
  function drawReceptor(ctx, env, frame, o) {
    const C = env.C;
    const k = o.size;
    const hh = o.h + 1.7 * k;
    const pitch = 2.35 * k;
    ctx.save();
    ctx.translate(frame.x + frame.nx * (o.lift || 0), frame.y + frame.ny * (o.lift || 0));
    ctx.rotate(Math.atan2(frame.ty, frame.tx));
    ctx.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    ctx.lineCap = 'round';
    for (let i = 0; i < 6; i++) {
      const up = i % 2 === 1;
      const x = (i - 2.5) * pitch;
      const d = (up ? -1 : 1) * (hh + 0.1 * k);
      const bow = (up ? -1 : 1) * (i === 4 ? 4.6 : 2.5) * k;
      ctx.beginPath();
      ctx.moveTo(x - pitch / 2, d);
      ctx.bezierCurveTo(x - pitch / 2, d + bow, x + pitch / 2, d + bow, x + pitch / 2, d);
      ctx.strokeStyle = C('#6b4a1c');
      ctx.lineWidth = 0.42 * k;
      ctx.stroke();
    }
    ctx.beginPath();
    ctx.moveTo(-3 * pitch, -hh);
    ctx.bezierCurveTo(-3 * pitch, -hh - 3 * k, -3.9 * pitch, -hh - 2.2 * k, -3.7 * pitch, -hh - 4.6 * k);
    ctx.moveTo(3 * pitch, hh);
    ctx.bezierCurveTo(3 * pitch, hh + 2.4 * k, 3.5 * pitch, hh + 2 * k, 4.5 * pitch, hh + 2.1 * k);
    ctx.stroke();
    for (let i = 0; i < 7; i++) {
      ctx.save();
      ctx.translate((i - 3) * pitch, 0);
      ctx.rotate((i % 2 ? 1 : -1) * 0.055);
      box(ctx, -0.82 * k, -hh, 1.64 * k, hh * 2, 0.8 * k, C('#d9a24e'), C('#6b4a1c'), 0.26 * k);
      line(ctx, [[-0.3 * k, -hh + 1.2 * k], [-0.3 * k, hh - 1.2 * k]], C('#f0d3a0'), 0.3 * k);
      ctx.restore();
    }
    if (o.ligand) {
      const y = -hh - 4.4 * k - (1 - o.ligand) * 9;
      ctx.globalAlpha = o.ligand;
      ctx.beginPath();
      for (let i = 0; i < 6; i++) ctx[i ? 'lineTo' : 'moveTo'](0.4 * k + 1.9 * k * Math.cos((i * TAU) / 6), y + 1.9 * k * Math.sin((i * TAU) / 6));
      ctx.closePath();
      ctx.fillStyle = C('#de7454');
      ctx.fill();
      ctx.strokeStyle = C('#7c3320');
      ctx.lineWidth = 0.3 * k;
      ctx.stroke();
    }
    ctx.restore();
  }

  /* Heterotrimer under the receptor: alpha in contact, beta and gamma beside it. */
  function drawGProtein(ctx, env, frame, o) {
    if (o.alpha <= 0) return;
    const C = env.C;
    const k = o.size;
    ctx.save();
    ctx.translate(frame.x - frame.nx * o.lift, frame.y - frame.ny * o.lift);
    ctx.rotate(Math.atan2(frame.ty, frame.tx));
    ctx.translate(0, o.h + 8.6 * k);
    ctx.globalAlpha = o.alpha;
    [['#8fb0a2', '#2c5a48', 6.4, 1.2, 4.2, 3.9, '#171614', 'β'], ['#c9d9d1', '#2c5a48', 10.6, 3.6, 1.7, 2.9, '#171614', 'γ'], ['#3e6b8e', '#22405a', -1.6, 0, 5.6, 4.2, '#ffffff', 'α']].forEach((g) => {
      ctx.beginPath();
      ctx.ellipse(g[2] * k, g[3] * k, g[4] * k, g[5] * k, -0.12, 0, TAU);
      ctx.fillStyle = C(g[0]);
      ctx.fill();
      ctx.strokeStyle = C(g[1]);
      ctx.lineWidth = 0.26 * k;
      ctx.stroke();
      text(ctx, g[7], g[2] * k, g[3] * k + 1, { pt: 8, align: 'center', color: C(g[6]) });
    });
    ctx.restore();
  }

  /* Right-handed B-DNA on any spine: back strand, rungs, then front strand. */
  function drawHelix(ctx, env, frames, o) {
    const C = env.C;
    const A = o.amplitude;
    const P = o.pitch;
    const off = (130 * Math.PI) / 180;
    const shown = frames.length_mm * clamp(o.progress === undefined ? 1 : o.progress, 0, 1);
    /* The normal points up the page and z toward the reader, so the near strand
       must fall as s advances for the helix to be right-handed. */
    const at = (s, phase) => {
      const f = frameAt(frames, s);
      const a = (TAU * s) / P + o.phase + phase;
      return { x: f.x - f.nx * A * Math.sin(a), y: f.y - f.ny * A * Math.sin(a), z: Math.cos(a) };
    };
    const strands = [['#de7454', '#8a3a24', 0], ['#6794b8', '#2c4a63', off]];
    const step = P / 64;
    const pass = (front) => strands.forEach((st) => {
      const runs = [];
      let run = null;
      for (let s = 0; s <= shown; s += step) {
        const p = at(s, st[2]);
        if (p.z >= 0 === front) {
          if (!run) { run = []; runs.push(run); }
          run.push([p.x, p.y]);
        } else if (run) { run.push([p.x, p.y]); run = null; }
      }
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      runs.forEach((pts) => {
        if (front) line(ctx, pts, C('#ffffff'), o.width * 1.85);
        line(ctx, pts, C(st[1]), o.width * (front ? 1.28 : 1));
        line(ctx, pts, C(front ? st[0] : st[2] ? '#a9c3d7' : '#eab7a5'), o.width * (front ? 0.86 : 0.62));
      });
    });
    pass(false);
    const rung = P / 10.5;
    let n = 0;
    for (let s = rung / 2; s < shown; s += rung, n++) {
      const a = at(s, 0);
      const b = at(s, off);
      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2;
      const gc = (n * 5 + 1) % 3 === 0;
      ctx.lineCap = 'butt';
      line(ctx, [[a.x, a.y], [mx, my]], C(gc ? '#8c867c' : '#d9a24e'), o.width * 0.5);
      line(ctx, [[mx, my], [b.x, b.y]], C(gc ? '#3e6b8e' : '#c9bfae'), o.width * 0.5);
    }
    pass(true);
    return n;
  }

  /* RNA hairpin: an 11 bp stem capped by a five-base turn. Origin at the 5' end. */
  function drawHairpin(ctx, env, o) {
    const C = env.C;
    const pitch = o.size;
    const w = pitch * 1.75;
    const seq = 'GGCAGAUCUGA';
    const pair = { G: 'C', C: 'G', A: 'U', U: 'A' };
    const tint = { G: '#6794b8', C: '#de7454', A: '#d9a24e', U: '#a0988a' };
    const shown = Math.round(seq.length * clamp(o.progress * 1.3, 0, 1));
    ctx.save();
    ctx.translate(o.x, o.y);
    ctx.rotate(o.rotate || 0);
    const r = pitch * 0.4;
    const top = -pitch * (seq.length - 1);
    line(ctx, [[-w, 0], [-w, -pitch * Math.max(0, shown - 1)]], C('#4b4843'), pitch * 0.14);
    line(ctx, [[w, 0], [w, -pitch * Math.max(0, shown - 1)]], C('#4b4843'), pitch * 0.14);
    for (let i = 0; i < shown; i++) {
      const y = -i * pitch;
      const a = seq[i];
      const b = pair[a];
      line(ctx, [[-w + r, y], [w - r, y]], C('#b9b1a3'), pitch * 0.13, a === 'G' || a === 'C' ? [] : [0.5, 0.4]);
      disc(ctx, -w, y, r, C(tint[a]), C('#3a3732'), pitch * 0.07);
      disc(ctx, w, y, r, C(tint[b]), C('#3a3732'), pitch * 0.07);
    }
    const cap = clamp((o.progress - 0.7) / 0.3, 0, 1);
    if (cap > 0) {
      const R = w * 1.16;
      const cy = top - R * 0.86;
      const pts = [];
      for (let i = 0; i <= 40; i++) {
        const a = lerp(Math.PI * 0.82, Math.PI * 2.18, i / 40);
        pts.push([Math.cos(a) * R, cy + Math.sin(a) * R]);
      }
      pts.unshift([-w, top]);
      pts.push([w, top]);
      ctx.globalAlpha = cap;
      line(ctx, pts, C('#4b4843'), pitch * 0.14);
      'GAAAC'.split('').forEach((b, i) => {
        const a = lerp(Math.PI * 0.95, Math.PI * 2.05, i / 4);
        disc(ctx, Math.cos(a) * R, cy + Math.sin(a) * R, r, C({ G: '#6794b8', C: '#de7454', A: '#d9a24e' }[b]), C('#3a3732'), pitch * 0.07);
      });
    }
    ctx.restore();
  }

  /* Two-channel fluorescence field, generated once per setting and cached.
     px is the raster width: pass a low value for a genuinely coarse inset. */
  const fields = new Map();
  function field(o) {
    const key = [o.seed, o.a, o.b, o.px, o.ratio, o.cvd || 'normal'].join('|');
    if (fields.has(key)) return fields.get(key);
    const w = Math.round(o.px);
    const h = Math.round(o.px / o.ratio);
    const cv = document.createElement('canvas');
    cv.width = w;
    cv.height = h;
    const ctx = cv.getContext('2d', { willReadFrequently: true });
    ctx.fillStyle = '#060607';
    ctx.fillRect(0, 0, w, h);
    ctx.globalCompositeOperation = 'lighter';
    const rand = rng(o.seed);
    const rgba = (hex, a) => 'rgba(' + [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(',') + ',' + a + ')';
    const u = w / 100;
    const cells = [];
    for (let tries = 0; cells.length < 11 && tries < 500; tries++) {
      const c = { x: rand() * 100, y: (rand() * 100) / o.ratio, r: 8 + rand() * 4, a: rand() * TAU };
      if (c.x > 64 && c.y > 72 / o.ratio) continue; // keep the scale-bar corner dark
      if (cells.every((q) => Math.hypot(q.x - c.x, q.y - c.y) > (q.r + c.r) * 0.98)) cells.push(c);
    }
    cells.forEach((c, i) => {
      const body = ctx.createRadialGradient(c.x * u, c.y * u, 0, c.x * u, c.y * u, c.r * 1.25 * u);
      body.addColorStop(0, rgba(o.a, 0.3));
      body.addColorStop(0.75, rgba(o.a, 0.42));
      body.addColorStop(1, rgba(o.a, 0));
      ctx.fillStyle = body;
      ctx.beginPath();
      ctx.ellipse(c.x * u, c.y * u, c.r * 1.3 * u, c.r * 0.98 * u, c.a, 0, TAU);
      ctx.fill();
      ctx.strokeStyle = rgba(o.a, 0.4);
      ctx.lineWidth = Math.max(0.5, 0.35 * u);
      for (let j = 0; j < 26; j++) {
        const t = rand() * TAU;
        const q = 0.55 + rand() * 0.45;
        ctx.beginPath();
        ctx.moveTo((c.x + Math.cos(t) * c.r * 0.45) * u, (c.y + Math.sin(t) * c.r * 0.42) * u);
        ctx.quadraticCurveTo(
          (c.x + Math.cos(t + 0.5) * c.r * q) * u, (c.y + Math.sin(t + 0.5) * c.r * q * 0.9) * u,
          (c.x + Math.cos(t + 0.9 * q) * c.r * 1.2 * q) * u, (c.y + Math.sin(t + 0.9 * q) * c.r * q) * u);
        ctx.stroke();
      }
      const spots = i % 3 === 0 ? 20 : 9;
      for (let j = 0; j < spots; j++) {
        const t = rand() * TAU;
        const q = c.r * (0.5 + rand() * 0.5);
        ctx.fillStyle = rgba(o.b, 0.95);
        ctx.beginPath();
        ctx.arc((c.x + Math.cos(t) * q) * u, (c.y + Math.sin(t) * q * 0.85) * u, (0.55 + rand() * 0.55) * u, 0, TAU);
        ctx.fill();
      }
      const nuc = ctx.createRadialGradient(c.x * u, c.y * u, 0, c.x * u, c.y * u, c.r * 0.5 * u);
      nuc.addColorStop(0, rgba(o.b, 0.62));
      nuc.addColorStop(0.8, rgba(o.b, 0.5));
      nuc.addColorStop(1, rgba(o.b, 0));
      ctx.fillStyle = nuc;
      ctx.beginPath();
      ctx.arc(c.x * u, c.y * u, c.r * 0.5 * u, 0, TAU);
      ctx.fill();
    });
    ctx.globalCompositeOperation = 'source-over';
    simulateImage(ctx, w, h, o.cvd);
    if (fields.size > 40) fields.clear();
    fields.set(key, cv);
    return cv;
  }

  function scaleBar(ctx, x, y, len, label, env, pt) {
    ctx.fillStyle = env.C('#ffffff');
    ctx.fillRect(x - len, y, len, 0.7);
    text(ctx, label, x - len / 2, y - 1, { pt: pt || 6, align: 'center', color: env.C('#ffffff') });
  }

  function axes(ctx, env, x, y, w, h, xl, yl, pt) {
    line(ctx, [[x, y], [x, y + h], [x + w, y + h]], env.C(INK), 0.28);
    if (xl) text(ctx, xl, x + w / 2, y + h + pt * PT * 1.45, { pt: pt, align: 'center', color: env.C(INK) });
    if (yl) text(ctx, yl, x - pt * PT * 0.65, y + h / 2, { pt: pt, align: 'center', rotate: -Math.PI / 2, color: env.C(INK) });
  }

  NS.draft = {
    PT: PT, INK: INK, SOFT: SOFT, RULE: RULE, clamp: clamp, lerp: lerp, ease: ease, rng: rng,
    fitCanvas: fitCanvas, text: text, line: line, disc: disc, box: box, dimension: dimension,
    spine: spine, frameAt: frameAt, drawBilayer: drawBilayer, drawReceptor: drawReceptor, drawHelix: drawHelix,
    field: field, scaleBar: scaleBar, axes: axes, simulateHex: simulateHex, deltaE: deltaE,
  };

  /* ==========================================================================
     Scenes. Each draws one finished sheet from state; p runs 0 to 1 on replay.
     ========================================================================== */
  const SAFE = { up: '#D55E00', down: '#0072B2', chA: '#56B4E9', chB: '#E69F00' };
  const TRAP = { up: '#D62728', down: '#2CA02C', chA: '#00C800', chB: '#E00000' };

  function heading(ctx, env, letter, title, x, y, room) {
    text(ctx, letter, x, y, { pt: 8, bold: true, color: env.C(INK) });
    if (title && (room === undefined || room > 30)) text(ctx, title, x + 4.6, y, { pt: 7, color: env.C(INK) });
  }

  function membrane(W, H, st) {
    const mid = H * 0.53;
    const width = W > 120 ? 21 : 15;
    const fn = (x) => mid + 3.2 * Math.sin((x / W) * TAU * 0.9 + 0.5) + st.bend * Math.exp(-Math.pow((x - st.bendX * W) / width, 2));
    const frames = spine(fn, 7, W - 7, 700);
    const dockX = W > 120 ? W * 0.7 : W * 0.74;
    const dock = frames.find((f) => f.x >= dockX);
    return { frames: frames, dock: dock, mid: mid, fn: fn };
  }

  const scenes = {
    bilayer: function (ctx, env, st, p) {
      const C = env.C;
      const W = env.W;
      const H = env.H;
      const g = membrane(W, H, st);
      const size = W > 120 ? 1.24 : 0.86;
      const h = 4.5 * size;
      const dock = frameAt(g.frames, g.dock.s);
      const half = 9 * size;
      const counts = drawBilayer(ctx, env, g.frames, { h: h, r: 1.1 * size, gap: [dock.s - half, dock.s + half], progress: clamp(p / 0.7, 0, 1) });
      const seat = ease((p - 0.5) / 0.35);
      const bound = ease((p - 0.72) / 0.28);
      drawGProtein(ctx, env, dock, { h: h, size: size, lift: (1 - bound) * 12, alpha: bound });
      drawReceptor(ctx, env, dock, { h: h, size: size, lift: (1 - seat) * 16, alpha: clamp((p - 0.5) / 0.12, 0, 1), ligand: ease((p - 0.8) / 0.2) });

      const hx = st.bendX * W;
      const top = g.frames.reduce((a, f) => (Math.abs(f.x - hx) < Math.abs(a.x - hx) ? f : a));
      const R = Math.abs(top.k) > 1e-4 ? 1 / Math.abs(top.k) : Infinity;
      if (R < 42 && p >= 1) {
        const s = Math.sign(top.k) || 1;
        const cx = top.x + (top.nx * R) * s;
        const cy = top.y + (top.ny * R) * s;
        ctx.beginPath();
        ctx.arc(cx, cy, R, 0, TAU);
        ctx.strokeStyle = C('#c85a3a');
        ctx.lineWidth = 0.18;
        ctx.setLineDash([1.1, 0.9]);
        ctx.save();
        ctx.beginPath();
        ctx.rect(1, 14, W - 2, H - 15);
        ctx.clip();
        ctx.beginPath();
        ctx.arc(cx, cy, R, 0, TAU);
        ctx.stroke();
        ctx.restore();
        ctx.setLineDash([]);
        line(ctx, [[top.x, top.y], [cx, cy]], C('#c85a3a'), 0.18);
        disc(ctx, cx, cy, 0.5, C('#c85a3a'));
        text(ctx, 'R ' + R.toFixed(1) + ' mm', cx, cy + (s > 0 ? -1.6 : 3.6), { pt: 6, align: 'center', color: C('#a8452a'), halo: C('#ffffff') });
      }
      if (p >= 1) {
        disc(ctx, top.x, top.y, 1.7, C('#ffffff'), C('#c85a3a'), 0.5);
        disc(ctx, top.x, top.y, 0.6, C('#c85a3a'));
      }
      heading(ctx, env, 'a', 'Lipid bilayer with a docked 7-TM receptor', 5, 8);
      text(ctx, 'Extracellular', 7, 18, { pt: 6, color: C(SOFT) });
      text(ctx, 'Cytosol', 7, H - 7, { pt: 6, color: C(SOFT) });
      const lx = clamp(dock.x + dock.nx * (h + 12 * size), 20, W - 18);
      const ly = dock.y + dock.ny * (h + 12 * size);
      if (p > 0.95) {
        text(ctx, 'Agonist', lx - 3.4 * size, ly + 4.6 * size, { pt: 7, align: 'right', color: C(INK) });
        text(ctx, '7-TM receptor', clamp(dock.x + dock.tx * 9 * size + dock.nx * (h + 6 * size), 20, W - 20), dock.y + dock.ty * 9 * size + dock.ny * (h + 6 * size), { pt: 7, color: C(INK) });
        text(ctx, 'G protein', clamp(dock.x - dock.nx * (h + 20 * size), 14, W - 14), dock.y - dock.ny * (h + 20 * size) + 2, { pt: 7, align: 'center', color: C(INK) });
      }
      return { counts: counts, radius: R };
    },

    dna: function (ctx, env, st, p) {
      const C = env.C;
      const W = env.W;
      const H = env.H;
      const wide = W > 120;
      const x0 = 8;
      const x1 = wide ? 132 : W - 8;
      const cy = wide ? 52 : 36;
      const A = wide ? 11 : 8;
      const P = wide ? 42 : 31;
      const span = x1 - x0;
      const fn = (x) => cy - st.curve * Math.cos(((x - x0) / span - 0.5) * Math.PI) + st.curve * 0.5;
      const frames = spine(fn, x0, x1, 500);
      const n = drawHelix(ctx, env, frames, { amplitude: A, pitch: P, width: wide ? 1.7 : 1.35, phase: st.twist, progress: clamp(p / 0.8, 0, 1) });

      /* Groove widths: axial distance between front crossings of the two strands. */
      if (p > 0.85) {
        const first = (phase) => { let s = ((-phase - st.twist) / TAU) * P; while (s < P * 0.12) s += P; return s; };
        const off = (130 * Math.PI) / 180;
        const s2 = first(off);
        const marks = [s2, s2 + (130 / 360) * P, s2 + P].filter((s) => s < frames.length_mm);
        const y = cy + A + Math.abs(st.curve) * 0.55 + (wide ? 7 : 5);
        marks.forEach((s) => {
          const f = frameAt(frames, s);
          line(ctx, [[f.x, f.y], [f.x, y]], C('#a0988a'), 0.16, [0.8, 0.7]);
        });
        const X = marks.map((s) => frameAt(frames, s).x);
        if (X[1]) dimension(ctx, X[0], X[1], y, wide ? '130° minor' : 'minor', C('#a8452a'));
        if (X[2]) dimension(ctx, X[1], X[2], y, wide ? '230° major groove' : 'major groove', C('#3e6b8e'));
      }
      heading(ctx, env, 'a', 'Right-handed B-DNA, 10.5 bp per turn', 5, 8);
      if (wide) {
        line(ctx, [[140, 5], [140, H - 5]], C(RULE), 0.2);
        heading(ctx, env, 'b', 'RNA hairpin', 144, 8);
        drawHairpin(ctx, env, { x: 161, y: 88, size: 5, progress: p });
        text(ctx, '5′', 149.5, 95, { pt: 7, color: C(INK) });
        text(ctx, '3′', 169.5, 95, { pt: 7, color: C(INK) });
      } else {
        line(ctx, [[5, 66], [W - 5, 66]], C(RULE), 0.2);
        heading(ctx, env, 'b', 'RNA hairpin', 5, 73);
        drawHairpin(ctx, env, { x: 14, y: 90, size: 4.3, rotate: Math.PI / 2, progress: p });
        text(ctx, '5′', 7, 84.5, { pt: 7, color: C(INK) });
        text(ctx, '3′', 7, 100, { pt: 7, color: C(INK) });
      }
      return { bp: n };
    },

    plate: function (ctx, env, st, p) {
      const C = env.C;
      const W = env.W;
      const H = env.H;
      const M = 5;
      const G = 5;
      const mid = H * 0.5;
      const split = st.split * W;
      const lower = W / 2;
      const rows = [
        { x: M, y: M, w: split - G / 2 - M, h: mid - G / 2 - M },
        { x: split + G / 2, y: M, w: W - M - split - G / 2, h: mid - G / 2 - M },
        { x: M, y: mid + G / 2, w: lower - G / 2 - M, h: H - M - mid - G / 2 },
        { x: lower + G / 2, y: mid + G / 2, w: W - M - lower - G / 2, h: H - M - mid - G / 2 },
      ];
      const guide = C('#3e6b8e');
      const q = clamp(p / 0.5, 0, 1);
      const draw = [miniMembrane, volcano, bars, scope];
      rows.forEach((b, i) => {
        const e = ease((p - i * 0.12) / 0.5);
        if (e <= 0) return;
        ctx.save();
        ctx.globalAlpha = e;
        ctx.translate((1 - e) * (i % 2 ? 9 : -9), (1 - e) * (i > 1 ? 7 : -7));
        ctx.beginPath();
        ctx.rect(b.x - 2, b.y - 2, b.w + 4, b.h + 4);
        ctx.clip();
        draw[i](ctx, env, b, 'abcd'[i]);
        ctx.restore();
      });
      if (q >= 1) {
        ctx.fillStyle = C('#3e6b8e');
        ctx.globalAlpha = 0.1;
        ctx.fillRect(split - G / 2, 2, G, mid - 2 - G / 2);
        ctx.fillRect(lower - G / 2, mid + G / 2, G, H - 2 - mid - G / 2);
        ctx.fillRect(2, mid - G / 2, W - 4, G);
        ctx.globalAlpha = 1;
        const off = Math.abs(split - lower) > 0.25 && Math.abs(split - lower) < 3.5;
        line(ctx, [[split, 2], [split, mid]], off ? C('#c85a3a') : guide, off ? 0.4 : 0.2, [1.4, 1]);
        disc(ctx, split, mid * 0.5, 1.9, C('#ffffff'), C('#c85a3a'), 0.5);
        line(ctx, [[split - 0.55, mid * 0.5 - 0.8], [split - 0.55, mid * 0.5 + 0.8]], C('#c85a3a'), 0.3);
        line(ctx, [[split + 0.55, mid * 0.5 - 0.8], [split + 0.55, mid * 0.5 + 0.8]], C('#c85a3a'), 0.3);
        text(ctx, '5 mm gutter', W > 120 ? 30 : 5, mid + 0.9, { pt: 6, color: C('#2f5878') });
      }
      return { widths: [rows[0].w, rows[1].w] };
    },

    cvd: function (ctx, env, st) {
      const W = env.W;
      const H = env.H;
      const x = st.divider * W;
      const half = (from, to, pal) => {
        if (to <= from) return;
        ctx.save();
        ctx.beginPath();
        ctx.rect(from, 0, to - from, H);
        ctx.clip();
        cvdSheet(ctx, env, pal);
        ctx.restore();
      };
      half(0, x, TRAP);
      half(x, W, SAFE);
      line(ctx, [[x, 0], [x, H]], '#c85a3a', 0.5);
      disc(ctx, x, H / 2, 3, '#c85a3a', '#ffffff', 0.4);
      line(ctx, [[x - 1.5, H / 2 - 0.9], [x - 2.2, H / 2], [x - 1.5, H / 2 + 0.9]], '#ffffff', 0.35);
      line(ctx, [[x + 1.5, H / 2 - 0.9], [x + 2.2, H / 2], [x + 1.5, H / 2 + 0.9]], '#ffffff', 0.35);
      return {};
    },
  };

  function miniMembrane(ctx, env, b, letter) {
    const C = env.C;
    const size = clamp(b.w / 90, 0.5, 0.86);
    const y = b.y + b.h * 0.56;
    const frames = spine((x) => y - 2.5 * Math.sin(((x - b.x) / b.w) * Math.PI), b.x + 1, b.x + b.w - 1, 260);
    const s = frames.length_mm * 0.62;
    drawBilayer(ctx, env, frames, { h: 4 * size, r: 1.05 * size, gap: [s - 8.8 * size, s + 8.8 * size] });
    drawReceptor(ctx, env, frameAt(frames, s), { h: 4 * size, size: size, ligand: 1 });
    heading(ctx, env, letter, 'Receptor docking', b.x, b.y + 3, b.w);
    if (b.w > 45) text(ctx, 'GPCR', b.x + b.w * 0.62, b.y + b.h - 3, { pt: 7, align: 'center', color: C(INK) });
  }

  function points(pal) {
    const r = rng(41);
    const out = [];
    for (let i = 0; i < 150; i++) {
      const a = Math.sqrt(-2 * Math.log(r() + 1e-9)) * Math.cos(TAU * r());
      const fc = a * 0.17;
      const sig = clamp(Math.abs(fc) * 1.7 + r() * 0.16, 0, 1);
      out.push([fc, sig, sig > 0.36 && fc > 0.14 ? pal.up : sig > 0.36 && fc < -0.14 ? pal.down : '#c3bcb0']);
    }
    return out;
  }

  function volcano(ctx, env, b, letter, palette, title) {
    const C = env.C;
    const x = b.x + 9;
    const y = b.y + 7;
    const w = b.w - 11;
    const h = b.h - 15;
    axes(ctx, env, x, y, w, h, 'log₂ fold change', '−log₁₀ FDR', 7);
    line(ctx, [[x, y + h * 0.64], [x + w, y + h * 0.64]], C('#a0988a'), 0.18, [1, 0.8]);
    points(palette || SAFE).forEach((q) => {
      const px = x + w / 2 + q[0] * w * 0.92;
      if (px < x + 1 || px > x + w - 1) return;
      disc(ctx, px, y + h - 1 - q[1] * (h - 3), 0.78, C(q[2]));
    });
    heading(ctx, env, letter, title || 'CRISPR screen', b.x, b.y + 3, b.w);
  }

  function bars(ctx, env, b, letter) {
    const C = env.C;
    const x = b.x + 9;
    const y = b.y + 7;
    const w = b.w - 11;
    const h = b.h - 15;
    axes(ctx, env, x, y, w, h, '', 'Lysis (%)', 7);
    const r = rng(7);
    const v = [0.24, 0.46, 0.88];
    const names = ['Mock', 'CAR', 'AND'];
    v.forEach((f, i) => {
      const bw = w / 5;
      const cx = x + (w * (i + 0.6)) / 3.2;
      const top = y + h * (1 - f);
      box(ctx, cx - bw / 2, top, bw, h * f, 0, C(['#d8d2c6', '#a9c3d7', '#0072B2'][i]), C(INK), 0.22);
      for (let j = 0; j < 4; j++) disc(ctx, cx + (j - 1.5) * bw * 0.2, top + (r() - 0.5) * 4, 0.62, C('#ffffff'), C(INK), 0.2);
      text(ctx, names[i], cx, y + h + 3.7, { pt: 7, align: 'center', color: C(INK) });
    });
    heading(ctx, env, letter, 'Cytotoxicity', b.x, b.y + 3, b.w);
  }

  function scope(ctx, env, b, letter) {
    const y = b.y + 6;
    const h = b.h - 6;
    const img = field({ seed: 12, a: SAFE.chA, b: SAFE.chB, px: 640, ratio: b.w / h, cvd: env.cvd });
    ctx.drawImage(img, b.x, y, b.w, h);
    scaleBar(ctx, b.x + b.w - 3, y + h - 3, 11, '20 µm', env, 7);
    heading(ctx, env, letter, 'Confocal, two channels', b.x, b.y + 3, b.w);
  }

  function cvdSheet(ctx, env, pal) {
    const W = env.W;
    const H = env.H;
    const wide = W > 120;
    const a = wide ? { x: 6, y: 6, w: 82, h: H - 12 } : { x: 5, y: 5, w: W - 10, h: 50 };
    const b = wide ? { x: 96, y: 6, w: 81, h: H - 12 } : { x: 5, y: 60, w: W - 10, h: 45 };
    ctx.fillStyle = env.C('#ffffff');
    ctx.fillRect(0, 0, W, H);
    volcano(ctx, env, a, 'a', pal, 'Up and down regulated genes');
    const y = b.y + 6;
    const h = b.h - 6;
    ctx.drawImage(field({ seed: 12, a: pal.chA, b: pal.chB, px: 720, ratio: b.w / h, cvd: env.cvd }), b.x, y, b.w, h);
    scaleBar(ctx, b.x + b.w - 3, y + h - 3, 13, '20 µm', env, 7);
    heading(ctx, env, 'b', 'Two-channel fluorescence', b.x, b.y + 3);
  }

  /* ==========================================================================
     Controller
     ========================================================================== */
  const MODES = {
    bilayer: { label: 'Bilayer', param: 'Bend', min: -30, max: 30, step: 1, unit: ' mm' },
    dna: { label: 'B-DNA', param: 'Twist', min: 0, max: 360, step: 5, unit: '°' },
    plate: { label: 'Plate', param: 'Column a', min: 48, max: 122, step: 1, unit: ' mm' },
    cvd: { label: 'Color check', param: 'Red-green side', min: 0, max: 100, step: 1, unit: '%' },
  };
  const VISION = { normal: 'Normal', deuteranopia: 'Deutan', protanopia: 'Protan', tritanopia: 'Tritan' };

  function shell() {
    const seg = (items, attr, on, label) =>
      '<div class="segmented" role="group" aria-label="' + label + '">' +
      Object.keys(items).map((k) => '<button type="button" ' + attr + '="' + k + '" aria-pressed="' + (k === on) + '"' +
        (attr === 'data-artboard-cvd' ? ' title="' + k + '"' : '') + '>' + (items[k].label || items[k]) + '</button>').join('') + '</div>';
    return '' +
      '<div class="artboard-bar">' +
        '<span class="artboard-spec" data-artboard-spec></span>' +
        seg(MODES, 'data-artboard-mode', 'bilayer', 'Figure on the artboard') +
        '<span class="r2-badge" data-artboard-badge data-status="pass" aria-live="polite"></span>' +
      '</div>' +
      '<div class="artboard-stage" data-artboard-stage>' +
        '<canvas data-artboard-canvas tabindex="0" role="application" aria-roledescription="Interactive drafting artboard"></canvas>' +
        '<div class="plate-loupe" data-artboard-loupe hidden><canvas aria-hidden="true"></canvas></div>' +
      '</div>' +
      '<div class="artboard-foot">' +
        '<label class="artboard-param"><span data-artboard-param-label></span>' +
          '<input type="range" class="param-range" data-artboard-param><output data-artboard-param-value></output></label>' +
        '<div class="artboard-tools">' +
          seg(VISION, 'data-artboard-cvd', 'normal', 'Color vision simulation') +
          '<button type="button" class="tool-btn" data-artboard-loupe-btn aria-pressed="false" title="2.5x loupe (L)">Loupe</button>' +
          '<button type="button" class="tool-btn" data-artboard-replay>Replay ↻</button>' +
        '</div>' +
        '<p class="artboard-readout" data-artboard-readout></p>' +
      '</div>';
  }

  function initHeroArtboard(opts) {
    const o = opts || {};
    const mount = typeof o.mount === 'string' ? document.querySelector(o.mount) : o.mount || document.getElementById('hero-artboard');
    if (!mount) return null;
    if (mount._artboard) return mount._artboard;
    if (!mount.querySelector('[data-artboard-canvas]')) {
      mount.classList.add('artboard');
      mount.innerHTML = shell();
    }
    const $ = (name) => mount.querySelector('[data-artboard-' + name + ']');
    const stage = $('stage');
    const canvas = $('canvas');
    const loupe = $('loupe');
    const lens = loupe.querySelector('canvas');
    const slider = $('param');
    const ctx = canvas.getContext('2d');
    const lensCtx = lens.getContext('2d');

    const st = {
      mode: MODES[o.mode] ? o.mode : 'bilayer', cvd: VISION[o.cvd] ? o.cvd : 'normal',
      bend: -19, bendX: 0.33, twist: 0.5, curve: 5, split: 0.5, divider: 0.5,
      loupe: false, lx: 60, ly: 55, cursor: null,
    };
    let env = { W: 183, H: 110, cvd: st.cvd, C: (h) => simulateHex(h, st.cvd) };
    let view = { s: 1, x: 0, y: 0, w: 0, h: 0 };
    let css = {};
    let progress = 1;
    let raf = 0;
    let anim = null;
    let info = {};
    let audit = { score: 100, status: 'pass', findings: [] };
    let dead = false;

    const RULER = 18;
    const PAD = 12;

    function readTheme() {
      const g = getComputedStyle(document.documentElement);
      const v = (n, d) => g.getPropertyValue(n).trim() || d;
      css = { well: v('--well', '#f8f6f1'), panel: v('--panel', '#ffffff'), muted: v('--muted', '#706b63'), line: v('--rim', '#cccccc'), tick: v('--tick-major', '#888888'), accent: v('--accent', '#c85a3a') };
    }

    function layout() {
      const w = stage.clientWidth;
      if (!w) return false;
      env.W = w < 500 ? 89 : 183;
      const s = (w - RULER - PAD * 2) / env.W;
      view = { s: s, x: RULER + PAD, y: RULER + PAD, w: w, h: Math.round(RULER + PAD * 2 + env.H * s) };
      canvas.style.height = view.h + 'px';
      return true;
    }

    function paintSheet(c) {
      c.fillStyle = env.C('#ffffff');
      c.fillRect(0, 0, env.W, env.H);
      c.lineJoin = 'round';
      c.lineCap = 'round';
      return scenes[st.mode](c, env, st, progress);
    }

    function rulers() {
      ctx.fillStyle = css.panel;
      ctx.fillRect(0, 0, view.w, RULER);
      ctx.fillRect(0, 0, RULER, view.h);
      ctx.strokeStyle = css.line;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(0, RULER - 0.5);
      ctx.lineTo(view.w, RULER - 0.5);
      ctx.moveTo(RULER - 0.5, 0);
      ctx.lineTo(RULER - 0.5, view.h);
      ctx.stroke();
      ctx.fillStyle = css.muted;
      ctx.font = '500 9.5px ui-monospace, Menlo, Consolas, monospace';
      ctx.textBaseline = 'alphabetic';
      ctx.strokeStyle = css.tick;
      const fine = view.s > 3 ? 1 : 5;
      ctx.beginPath();
      for (let m = 0; m <= env.W; m += fine) {
        const x = Math.round(view.x + m * view.s) + 0.5;
        const t = m % 10 === 0 ? 7 : m % 5 === 0 ? 5 : 3;
        ctx.moveTo(x, RULER - 1);
        ctx.lineTo(x, RULER - 1 - t);
      }
      for (let m = 0; m <= env.H; m += fine) {
        const y = Math.round(view.y + m * view.s) + 0.5;
        const t = m % 10 === 0 ? 7 : m % 5 === 0 ? 5 : 3;
        ctx.moveTo(RULER - 1, y);
        ctx.lineTo(RULER - 1 - t, y);
      }
      ctx.stroke();
      ctx.textAlign = 'left';
      for (let m = 0; m < env.W - 4; m += 20) ctx.fillText(String(m), view.x + m * view.s + 3, 9);
      ctx.save();
      for (let m = 20; m < env.H; m += 20) {
        ctx.save();
        ctx.translate(9, view.y + m * view.s - 3);
        ctx.rotate(-Math.PI / 2);
        ctx.fillText(String(m), 0, 0);
        ctx.restore();
      }
      ctx.restore();
      if (st.cursor) {
        ctx.strokeStyle = css.accent;
        ctx.beginPath();
        const x = Math.round(view.x + st.cursor.x * view.s) + 0.5;
        const y = Math.round(view.y + st.cursor.y * view.s) + 0.5;
        ctx.moveTo(x, 0);
        ctx.lineTo(x, RULER - 1);
        ctx.moveTo(0, y);
        ctx.lineTo(RULER - 1, y);
        ctx.stroke();
      }
    }

    function render() {
      raf = 0;
      if (dead || (!view.w && !layout())) return;
      env.cvd = st.cvd;
      const dpr = fitCanvas(canvas, view.w, view.h);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = css.well;
      ctx.fillRect(0, 0, view.w, view.h);
      ctx.fillStyle = 'rgba(20, 18, 15, 0.14)';
      ctx.fillRect(view.x + 2, view.y + 3, env.W * view.s, env.H * view.s);
      ctx.save();
      ctx.translate(view.x, view.y);
      ctx.scale(view.s, view.s);
      ctx.beginPath();
      ctx.rect(0, 0, env.W, env.H);
      ctx.clip();
      info = paintSheet(ctx) || {};
      ctx.restore();
      rulers();
      if (st.loupe) paintLoupe();
    }

    function paintLoupe() {
      const d = loupe.clientWidth;
      if (!d) return;
      const dpr = fitCanvas(lens, d, d);
      const k = view.s * 2.5;
      lensCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
      lensCtx.fillStyle = css.well;
      lensCtx.fillRect(0, 0, d, d);
      lensCtx.save();
      lensCtx.translate(d / 2 - st.lx * k, d / 2 - st.ly * k);
      lensCtx.scale(k, k);
      lensCtx.beginPath();
      lensCtx.rect(0, 0, env.W, env.H);
      lensCtx.clip();
      paintSheet(lensCtx);
      lensCtx.restore();
      loupe.style.left = clamp(view.x + st.lx * view.s - loupe.offsetWidth / 2, 0, view.w - loupe.offsetWidth) + 'px';
      loupe.style.top = clamp(view.y + st.ly * view.s - loupe.offsetHeight / 2, 0, view.h - loupe.offsetHeight) + 'px';
    }

    function draw() {
      if (!raf) raf = requestAnimationFrame(render);
    }

    /* ---- Live audit: score = 100 - 10 per error - 2 per warning ---------- */
    function runAudit() {
      const f = [];
      if (st.mode === 'plate') {
        const off = Math.abs(st.split - 0.5) * env.W;
        if (off > 0.25 && off < 3.5) f.push({ rule: 'FIG-007', severity: 'warning', message: 'Column edges differ by ' + off.toFixed(1) + ' mm' });
      }
      if (st.mode === 'cvd' && st.divider > 0.03) {
        f.push({ rule: 'FIG-004', severity: 'error', message: 'Red and green marks' });
      }
      const errors = f.filter((x) => x.severity === 'error').length;
      const score = 100 - 10 * errors - 2 * (f.length - errors);
      const status = errors ? 'blocked' : f.length ? 'review' : 'pass';
      const changed = score !== audit.score || status !== audit.status || (f[0] && f[0].rule) !== (audit.findings[0] && audit.findings[0].rule);
      audit = { score: score, status: status, findings: f };
      const badge = $('badge');
      const label = score + ' / 100 ' + (f.length ? f[0].rule : 'PASS');
      if (badge && badge.textContent !== label) badge.textContent = label;
      if (badge) badge.dataset.status = status;
      if (changed && o.onScore) o.onScore(audit);
    }

    function paramValue() {
      if (st.mode === 'bilayer') return Math.round(-st.bend);
      if (st.mode === 'dna') return Math.round((st.twist / TAU) * 360);
      if (st.mode === 'plate') return Math.round(st.split * env.W - 7.5);
      return Math.round(st.divider * 100);
    }

    function setParam(v) {
      const value = Number(v);
      if (!Number.isFinite(value)) return;
      if (st.mode === 'bilayer') st.bend = -clamp(value, -30, 30);
      else if (st.mode === 'dna') st.twist = (clamp(value, 0, 360) / 360) * TAU;
      else if (st.mode === 'plate') st.split = clamp((value + 7.5) / env.W, 0.3, 0.7);
      else st.divider = clamp(value / 100, 0, 1);
      progress = 1;
      anim = null;
      sync();
    }

    function readout() {
      if (st.mode === 'bilayer') {
        const R = info.radius;
        const n = info.counts || [0, 0];
        return 'Drag the membrane. ' + n[0] + ' outer and ' + n[1] + ' inner lipids, each leaflet spaced on its own arc' +
          (R && R < 200 ? '; tightest bend R ' + R.toFixed(1) + ' mm.' : '.');
      }
      if (st.mode === 'dna') return 'Drag sideways to twist, up or down to bend. The 130° strand offset gives one wide and one narrow groove.';
      if (st.mode === 'plate') {
        const off = Math.abs(st.split - 0.5) * env.W;
        const w = (st.split * env.W - 7.5).toFixed(1) + ' and ' + (env.W - st.split * env.W - 7.5).toFixed(1) + ' mm';
        return 'Drag the gutter. Panels a and b are ' + w + (off > 0.25 && off < 3.5 ? '; release to snap the columns into line.' : ', lettered in reading order.');
      }
      const bad = deltaE(TRAP.up, TRAP.down, st.cvd).toFixed(1);
      const good = deltaE(SAFE.up, SAFE.down, st.cvd).toFixed(1);
      return 'Drag the divider. ' + (st.cvd === 'normal' ? 'Normal vision' : st.cvd[0].toUpperCase() + st.cvd.slice(1)) + ': red against green ΔE ' + bad + ', Okabe-Ito pair ΔE ' + good + '.';
    }

    /* Push state to the controls, audit and redraw. */
    function sync() {
      render();
      const m = MODES[st.mode];
      const value = paramValue();
      const lim = st.mode === 'plate' && env.W < 120 ? [20, 54] : [m.min, m.max];
      if (slider) {
        slider.min = lim[0];
        slider.max = lim[1];
        slider.step = m.step;
        slider.value = value;
      }
      if ($('param-label')) $('param-label').textContent = m.param;
      if ($('param-value')) $('param-value').textContent = value + m.unit;
      if ($('spec')) $('spec').textContent = (env.W > 120 ? 'nature-2col · 183' : 'nature-1col · 89') + ' × 110 mm';
      mount.querySelectorAll('[data-artboard-mode]').forEach((b) => setPressed(b, b.dataset.artboardMode === st.mode));
      mount.querySelectorAll('[data-artboard-cvd]').forEach((b) => setPressed(b, b.dataset.artboardCvd === st.cvd));
      if ($('loupe-btn')) setPressed($('loupe-btn'), st.loupe);
      const t = readout();
      if ($('readout')) $('readout').textContent = t;
      canvas.setAttribute('aria-label', MODES[st.mode].label + ' on a ' + env.W + ' by 110 mm sheet. ' + t + ' Arrow keys adjust it, L opens the loupe.');
      runAudit();
      if (o.onChange) o.onChange(getState());
    }

    function setPressed(b, on) {
      const v = String(on);
      if (b.getAttribute('aria-pressed') !== v) b.setAttribute('aria-pressed', v);
    }

    /* ---- Animation ------------------------------------------------------- */
    function animate(ms, step, done) {
      if (reduced()) { step(1); sync(); if (done) done(); return; }
      const me = (anim = {});
      let t0 = null;
      const tick = (now) => {
        if (anim !== me || dead) return;
        if (t0 === null) t0 = now;
        const t = Math.min(1, (now - t0) / ms);
        step(t);
        render();
        if (t < 1) requestAnimationFrame(tick);
        else { anim = null; sync(); if (done) done(); }
      };
      requestAnimationFrame(tick);
    }

    function replay() {
      if (st.mode === 'cvd') {
        const to = 0.5;
        animate(1100, (t) => { progress = 1; st.divider = t < 0.5 ? lerp(st.divider, 0.96, ease(t * 2)) : lerp(0.96, to, ease(t * 2 - 1)); });
        return;
      }
      progress = reduced() ? 1 : 0;
      animate(st.mode === 'plate' ? 1100 : 1700, (t) => { progress = t; });
    }

    function setMode(mode, quiet) {
      if (!MODES[mode]) return;
      st.mode = mode;
      anim = null;
      progress = 1;
      if (quiet) sync();
      else { sync(); replay(); }
    }

    function setCvd(mode) {
      if (!VISION[mode]) return;
      st.cvd = mode;
      sync();
    }

    function toggleLoupe(on) {
      st.loupe = on === undefined ? !st.loupe : !!on;
      loupe.hidden = !st.loupe;
      if (st.loupe) { st.lx = clamp(st.lx, 0, env.W); st.ly = clamp(st.ly, 0, env.H); }
      sync();
    }

    /* ---- Pointer --------------------------------------------------------- */
    let drag = null;
    const toMm = (e) => {
      const r = canvas.getBoundingClientRect();
      return { x: (e.clientX - r.left - view.x) / view.s, y: (e.clientY - r.top - view.y) / view.s };
    };

    function canGrab(m) {
      if (st.mode === 'bilayer') return Math.abs(m.y - membrane(env.W, env.H, st).fn(m.x)) < 9;
      if (st.mode === 'plate') return m.y < env.H / 2 && Math.abs(m.x - st.split * env.W) < 5;
      if (st.mode === 'cvd') return Math.abs(m.x - st.divider * env.W) < 7;
      return m.y > 12 && (env.W < 120 ? m.y < 64 : m.x < 138);
    }

    canvas.addEventListener('pointerdown', (e) => {
      if (e.button) return;
      const m = toMm(e);
      if (!canGrab(m)) return;
      anim = null;
      progress = 1;
      const g = st.mode === 'bilayer' ? membrane(env.W, env.H, st) : null;
      drag = { m: m, twist: st.twist, curve: st.curve, dx: st.mode === 'plate' ? st.split * env.W - m.x : st.mode === 'cvd' ? st.divider * env.W - m.x : 0, base: g && g.mid };
      canvas.setPointerCapture(e.pointerId);
      canvas.classList.add('is-grabbing');
      moveTo(m);
    });

    function moveTo(m) {
      if (st.mode === 'bilayer') {
        st.bendX = clamp(m.x / env.W, 0.14, 0.86);
        st.bend = clamp(m.y - drag.base - 3.2 * Math.sin(st.bendX * TAU * 0.9 + 0.5), -30, 30);
      } else if (st.mode === 'dna') {
        st.twist = (((drag.twist + (m.x - drag.m.x) * 0.07) % TAU) + TAU) % TAU;
        st.curve = clamp(drag.curve - (m.y - drag.m.y) * 0.6, -12, 14);
      } else if (st.mode === 'plate') {
        st.split = clamp((m.x + drag.dx) / env.W, 0.3, 0.7);
      } else {
        st.divider = clamp((m.x + drag.dx) / env.W, 0, 1);
      }
      sync();
    }

    canvas.addEventListener('pointermove', (e) => {
      const m = toMm(e);
      const inside = m.x >= 0 && m.y >= 0 && m.x <= env.W && m.y <= env.H;
      st.cursor = inside ? m : null;
      if (st.loupe && e.pointerType !== 'touch') { st.lx = clamp(m.x, 0, env.W); st.ly = clamp(m.y, 0, env.H); }
      if (drag) { e.preventDefault(); moveTo(m); return; }
      canvas.classList.toggle('can-grab', inside && canGrab(m));
      draw();
    });

    function endDrag() {
      if (!drag) return;
      drag = null;
      canvas.classList.remove('is-grabbing');
      if (st.mode === 'plate') snapPlate();
    }
    canvas.addEventListener('pointerup', endDrag);
    canvas.addEventListener('pointercancel', endDrag);
    canvas.addEventListener('pointerleave', () => { st.cursor = null; draw(); });
    /* Keep the page still while a part is being dragged by touch. */
    canvas.addEventListener('touchmove', (e) => { if (drag) e.preventDefault(); }, { passive: false });

    function snapPlate() {
      const from = st.split;
      const mm = from * env.W;
      const to = (Math.abs(mm - env.W / 2) < 3.5 ? env.W / 2 : Math.round(mm)) / env.W;
      if (Math.abs(to - from) < 1e-6) return;
      animate(240, (t) => { st.split = lerp(from, to, ease(t)); });
    }

    /* ---- Keyboard -------------------------------------------------------- */
    canvas.addEventListener('keydown', (e) => {
      const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (!step || e.metaKey || e.ctrlKey || e.altKey) return;
      e.preventDefault();
      const big = e.shiftKey ? 5 : 1;
      if (st.loupe) {
        st.lx = clamp(st.lx + step[0] * 2 * big, 0, env.W);
        st.ly = clamp(st.ly + step[1] * 2 * big, 0, env.H);
        st.cursor = { x: st.lx, y: st.ly };
        canvas.setAttribute('aria-label', MODES[st.mode].label + ' loupe at ' + Math.round(st.lx) + ' by ' + Math.round(st.ly) + ' mm. ' + readout());
        draw();
        return;
      }
      anim = null;
      progress = 1;
      if (st.mode === 'bilayer') {
        st.bendX = clamp(st.bendX + step[0] * 0.01 * big, 0.14, 0.86);
        st.bend = clamp(st.bend + step[1] * big, -30, 30);
        sync();
      } else if (st.mode === 'dna') {
        st.twist = (st.twist + step[0] * 0.09 * big + TAU) % TAU;
        st.curve = clamp(st.curve - step[1] * big, -12, 14);
        sync();
      } else {
        setParam(paramValue() + (step[0] - step[1]) * big);
      }
    });

    function onKey(e) {
      const t = e.target;
      const typing = t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && t.type !== 'range' || t.isContentEditable);
      if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
      if (document.querySelector('.reader-backdrop.open, .spotlight-backdrop.open, dialog[open], .nav-links.open')) return;
      if (e.key === 'Escape' && st.loupe) { toggleLoupe(false); e.stopPropagation(); return; }
      if (e.key.toLowerCase() !== 'l') return;
      const r = stage.getBoundingClientRect();
      if (r.bottom < 0 || r.top > window.innerHeight) return;
      toggleLoupe();
      if (st.loupe) canvas.focus({ preventScroll: true });
    }
    document.addEventListener('keydown', onKey, true);

    /* ---- Controls -------------------------------------------------------- */
    mount.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (!b) return;
      if (b.dataset.artboardMode) setMode(b.dataset.artboardMode);
      else if (b.dataset.artboardCvd) setCvd(b.dataset.artboardCvd);
      else if (b.hasAttribute('data-artboard-loupe-btn')) { toggleLoupe(); if (st.loupe) canvas.focus({ preventScroll: true }); }
      else if (b.hasAttribute('data-artboard-replay')) replay();
    });
    if (slider) slider.addEventListener('input', () => setParam(slider.value));
    if (slider) slider.addEventListener('change', () => { if (st.mode === 'plate') snapPlate(); });

    /* ---- Environment ----------------------------------------------------- */
    const sizes = new ResizeObserver(() => {
      if (stage.clientWidth === view.w) return;
      if (layout()) sync();
    });
    sizes.observe(stage);
    const themes = new MutationObserver(() => { readTheme(); draw(); });
    themes.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    const scheme = window.matchMedia('(prefers-color-scheme: dark)');
    const onScheme = () => { readTheme(); draw(); };
    scheme.addEventListener('change', onScheme);

    function getState() {
      return { mode: st.mode, cvd: st.cvd, param: paramValue(), loupe: st.loupe, widthMm: env.W, heightMm: env.H, score: audit.score, status: audit.status, findings: audit.findings.slice() };
    }

    function destroy() {
      dead = true;
      anim = null;
      sizes.disconnect();
      themes.disconnect();
      scheme.removeEventListener('change', onScheme);
      document.removeEventListener('keydown', onKey, true);
      mount._artboard = null;
    }

    readTheme();
    layout();
    sync();
    if (document.fonts && document.fonts.load) {
      Promise.all(['400 20px Arimo', '700 20px Arimo', "20px 'STIX Two Math'"].map((f) => document.fonts.load(f))).then(draw, () => {});
    }
    if (o.autoplay !== false && NS.motion && !reduced()) NS.motion.onFirstView(stage, () => { if (!drag) replay(); }, 0.3);

    return (mount._artboard = {
      setMode: setMode, setCvd: setCvd, setParam: setParam, toggleLoupe: toggleLoupe,
      replay: replay, getState: getState, redraw: draw, destroy: destroy,
    });
  }

  NS.initHeroArtboard = initHeroArtboard;
})();
