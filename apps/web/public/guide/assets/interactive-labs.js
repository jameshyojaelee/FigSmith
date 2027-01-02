/* ============================================================================
   FigSmith Guide: interactive labs
   Load after motion.js and hero-artboard.js (uses FIGSMITH_GUIDE.draft).

   FIGSMITH_GUIDE.labs.initPipelineDemos(container)
     Fills [data-demo="scaling"] and [data-demo="diff"] inside container, adding
     them when absent.
   FIGSMITH_GUIDE.labs.initReviewerLab(canvas, opts?)
     Returns { update, applyFix, reset, getState, destroy }.
   ============================================================================ */
(function () {
  'use strict';

  const NS = (window.FIGSMITH_GUIDE = window.FIGSMITH_GUIDE || {});
  const D = NS.draft;
  if (!D) {
    console.error('interactive-labs.js needs hero-artboard.js loaded first.');
    return;
  }
  const { PT, INK, RULE, clamp, lerp, ease, rng, text, line, disc, box } = D;
  const PLAIN = { C: (h) => h, cvd: 'normal' };
  const reduced = () => (NS.motion ? NS.motion.reducedMotion() : window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const themeColor = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  const SAFE = { up: '#D55E00', down: '#0072B2', chA: '#56B4E9', chB: '#E69F00' };
  const TRAP = { up: '#D62728', down: '#2CA02C', chA: '#00C800', chB: '#E00000' };

  /* Dose-response panel used by both labs. Type size is the only thing that varies. */
  function doseCurve(ctx, b, pt, letter, title, pal) {
    const em = pt * PT;
    const x = b.x + em * 1.5 + 2.5;
    const y = b.y + 7;
    const w = b.w - (x - b.x) - 2;
    const h = b.h - 7 - em * 1.6 - 1.5;
    D.axes(ctx, PLAIN, x, y, w, h, 'Dose (log₁₀ µM)', 'Response (%)', pt);
    [[0.62, pal.down, 'Vehicle', 0.34], [0.4, pal.up, 'Drug', 0.9]].forEach((s, i) => {
      const curve = (t) => y + h * (1 - 0.06 - s[3] * 0.86 / (1 + Math.exp(-(t - s[0]) * 13)));
      const pts = [];
      for (let t = 0.02; t <= 0.98; t += 0.02) pts.push([x + t * w, curve(t)]);
      line(ctx, pts, s[1], 0.5);
      for (let t = 0.08; t < 1; t += 0.14) disc(ctx, x + t * w, curve(t), 0.85, s[1]);
      text(ctx, s[2], x + 1.6, y + 2 + em * (1 + i * 1.3), { pt: pt, color: s[1] === SAFE.up ? '#A84500' : s[1], bold: true });
    });
    text(ctx, letter, b.x, b.y + 3, { pt: 8, bold: true });
    if (title) text(ctx, title, b.x + 4.6, b.y + 3, { pt: Math.max(pt, 6) });
  }

  function barPanel(ctx, b, pt, letter) {
    const em = pt * PT;
    const x = b.x + em * 1.5 + 2.5;
    const y = b.y + 7;
    const w = b.w - (x - b.x) - 1;
    const h = b.h - 7 - em * 1.6 - 1.5;
    D.axes(ctx, PLAIN, x, y, w, h, '', 'Viability (%)', pt);
    [['WT', 0.9, '#c9c1b3'], ['KO', 0.38, '#0072B2'], ['OE', 0.7, '#d9a24e']].forEach((v, i) => {
      const cx = x + (w * (i + 0.55)) / 3.1;
      box(ctx, cx - w * 0.1, y + h * (1 - v[1]), w * 0.2, h * v[1], 0, v[2], INK, 0.2);
      text(ctx, v[0], cx, y + h + em * 1.35, { pt: pt, align: 'center' });
    });
    text(ctx, letter, b.x, b.y + 3, { pt: 8, bold: true });
  }

  function membranePanel(ctx, b, pt, letter) {
    const k = clamp(b.w / 66, 0.42, 0.8);
    const y = b.y + b.h * 0.55;
    const f = D.spine((x) => y - 2 * Math.sin(((x - b.x) / b.w) * Math.PI), b.x + 0.5, b.x + b.w - 0.5, 200);
    const s = f.length_mm * 0.55;
    D.drawBilayer(ctx, PLAIN, f, { h: 3.9 * k, r: 1.05 * k, gap: [s - 8.8 * k, s + 8.8 * k] });
    D.drawReceptor(ctx, PLAIN, D.frameAt(f, s), { h: 3.9 * k, size: k, ligand: 1 });
    text(ctx, 'ADRB2', b.x + b.w * 0.55, b.y + b.h - 1.2, { pt: pt, align: 'center', italic: true });
    text(ctx, letter, b.x, b.y + 3, { pt: 8, bold: true });
  }

  /* ==========================================================================
     1. Locked print type against a plain vector shrink
     ========================================================================== */
  const STRIP = 44;
  const TYPE = 6;
  const FLOOR = 5;

  function strip(ctx, w) {
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, STRIP);
    const m = 4;
    const g = w > 130 ? 6 : 4;
    const cell = (w - m * 2 - g * 2) / 3;
    const at = (i) => ({ x: m + i * (cell + g), y: 4, w: cell, h: STRIP - 7 });
    membranePanel(ctx, at(0), TYPE, 'a');
    doseCurve(ctx, at(1), TYPE, 'b', '', SAFE);
    barPanel(ctx, at(2), TYPE, 'c');
  }

  function scalingDemo(host) {
    host.classList.add('how-box');
    host.innerHTML =
      '<div class="how-head"><div><h3>Type stays at print size when the column changes</h3>' +
      '<p>Both sheets start as the same 183 mm figure with 6.0 pt labels. One is scaled down to fit. The other is laid out again at the new width.</p></div>' +
      '<label class="how-control"><span>Column</span><input type="range" class="param-range" min="89" max="183" step="1" value="89" aria-label="Column width in millimetres"><output></output></label></div>' +
      '<div class="scale-rows">' +
      '<div class="scale-row"><div class="scale-row-head"><strong>Laid out again in mm</strong><b data-locked></b></div><canvas role="img"></canvas></div>' +
      '<div class="scale-row"><div class="scale-row-head"><strong>Scaled to fit</strong><b data-shrunk></b></div><canvas role="img"></canvas></div>' +
      '</div>';
    const input = host.querySelector('input');
    const out = host.querySelector('output');
    const [a, b] = host.querySelectorAll('canvas');
    const rows = host.querySelector('.scale-rows');
    const set = (el, pt) => {
      const ok = pt >= FLOOR;
      el.dataset.status = ok ? 'pass' : 'blocked';
      el.textContent = 'FIG-001 ' + (ok ? 'PASS' : 'FAIL') + ' · labels ' + pt.toFixed(1) + ' pt';
    };

    function sheet(canvas, width, locked) {
      const cw = rows.clientWidth;
      if (!cw) return;
      const s = (cw - 4) / 183;
      const scale = locked ? 1 : width / 183;
      const ht = STRIP * s + 24;
      canvas.style.height = ht + 'px';
      const dpr = D.fitCanvas(canvas, cw, ht);
      const ctx = canvas.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, cw, ht);
      ctx.fillStyle = themeColor('--lift');
      ctx.fillRect(0, 0, cw, STRIP * s + 2);
      ctx.fillStyle = 'rgba(20, 18, 15, 0.16)';
      ctx.fillRect(3, 3, width * s, STRIP * scale * s);
      ctx.save();
      ctx.translate(1, 1);
      ctx.scale(s * scale, s * scale);
      ctx.lineJoin = 'round';
      strip(ctx, locked ? width : 183);
      ctx.restore();

      /* Dimension line under the sheet. */
      const y = STRIP * s + 9;
      const ink = themeColor('--sub');
      line(ctx, [[1.5, y], [1 + width * s, y]], ink, 1);
      line(ctx, [[1.5, y - 4], [1.5, y + 4]], ink, 1);
      line(ctx, [[1 + width * s, y - 4], [1 + width * s, y + 4]], ink, 1);
      ctx.fillStyle = ink;
      ctx.font = '500 12px ui-monospace, Menlo, Consolas, monospace';
      ctx.textBaseline = 'alphabetic';
      const label = width + ' mm';
      const lw = ctx.measureText(label).width + 12;
      ctx.clearRect(1 + (width * s - lw) / 2, y - 6, lw, 12);
      ctx.textAlign = 'center';
      ctx.fillText(label, 1 + (width * s) / 2, y + 4);

      /* The freed column holds an enlarged label, so the sizes compare directly. */
      const room = cw - width * s - 40;
      if (room > 120) {
        const pt = TYPE * scale;
        const k = clamp(room / 26, 4, 9);
        const x = width * s + 24;
        ctx.textAlign = 'left';
        ctx.fillStyle = themeColor('--sub');
        ctx.font = '500 12px ui-monospace, Menlo, Consolas, monospace';
        ctx.fillText('Axis label', x, 24);
        ctx.fillStyle = themeColor(pt >= FLOOR ? '--text' : '--red');
        ctx.font = '400 ' + pt * PT * k * 2 + 'px Arimo, Arial, sans-serif';
        ctx.fillText('Response (%)', x, 36 + TYPE * PT * k * 1.5);
      }
      canvas.setAttribute('aria-label', (locked ? 'Laid out again' : 'Scaled to fit') + ' at ' + width + ' mm: labels print at ' + (TYPE * scale).toFixed(1) + ' pt.');
    }

    function render() {
      const w = Number(input.value);
      out.textContent = w + ' mm';
      set(host.querySelector('[data-locked]'), TYPE);
      set(host.querySelector('[data-shrunk]'), (TYPE * w) / 183);
      sheet(a, w, true);
      sheet(b, w, false);
    }
    input.addEventListener('input', render);
    return render;
  }

  /* ==========================================================================
     2. One label edit, one changed line of .figsmith JSON
     ========================================================================== */
  const sub = (s) => s.replace('₅₀', '<tspan dy="0.7" font-size="1.7">50</tspan><tspan dy="-0.7"> </tspan>').replace('> = ', '>= ');

  function textNode(id, name, str, x, y, pt, extra) {
    return {
      align: 'left', creditIds: [], fontPt: pt, id: id, locked: false, name: name, opacity: 1, originMm: [x, y], rotationDeg: 0,
      runs: [Object.assign({ baseline: 'normal', bold: false, ink: '#171614', italic: false, text: str }, extra)],
      scale: 1, type: 'text', visible: true,
    };
  }
  const NODES = () => ({
    label_drug: textNode('label_drug', 'Series label', 'Erlotinib', 51.5, 17, 7, { bold: true }),
    label_gene: textNode('label_gene', 'Gene label', 'EGFR', 15, 47.5, 7, { italic: true }),
    label_ic50: textNode('label_ic50', 'Potency callout', 'IC₅₀ = 4.2 µM', 68, 33, 6.5),
    label_title: textNode('label_title', 'Panel title', 'Dose response', 43, 7.4, 7),
  });
  const EDITS = {
    label_ic50: { hint: 'Correct the IC₅₀ value', apply: (n) => { n.runs[0].text = 'IC₅₀ = 3.8 µM'; } },
    label_drug: { hint: 'Recolor the series label', apply: (n) => { n.runs[0].ink = '#0072B2'; } },
    label_gene: { hint: 'Nudge the gene label 1 mm right', apply: (n) => { n.originMm[0] = 16; } },
    label_title: { hint: 'Set the panel title at 8 pt', apply: (n) => { n.fontPt = 8; } },
  };

  function sorted(v) {
    if (Array.isArray(v)) return v.map(sorted);
    if (!v || typeof v !== 'object') return v;
    return Object.keys(v).sort().reduce((o, k) => { o[k] = sorted(v[k]); return o; }, {});
  }
  const serialize = (nodes) => JSON.stringify(sorted({
    artboard: { backgroundHex: '#FFFFFF', bleedMm: 0, heightMm: 52, unit: 'mm', widthMm: 89 },
    documentId: 'fig1_dose_response', journalPreset: 'nature-1col', nodes: nodes,
  }), null, 2).split('\n');

  function diffDemo(host) {
    host.classList.add('how-box');
    host.innerHTML =
      '<div class="how-head"><div><h3>One edit, one changed line</h3>' +
      '<p>A <code>.figsmith</code> file is JSON with sorted keys and one value per line. Pick any outlined label to edit it and read the diff a reviewer would see.</p></div></div>' +
      '<div class="diff-demo"><div class="diff-figure"><svg viewBox="0 0 89 52" role="group" aria-label="Editable figure"></svg><p aria-live="polite"></p></div>' +
      '<div class="code-card"><div class="code-card-head"><span class="code-card-title">git diff fig1.figsmith</span><span class="diff-stat"></span></div>' +
      '<pre class="diff-code" tabindex="0" aria-label="Diff"></pre></div></div>';
    const svg = host.querySelector('svg');
    const pre = host.querySelector('pre');
    const note = host.querySelector('.diff-figure p');
    const stat = host.querySelector('.diff-stat');
    let active = 'label_ic50';
    const pen = document.createElement('canvas').getContext('2d');
    const width = (run, fs) => {
      pen.font = (run.italic ? 'italic ' : '') + (run.bold ? '700' : '400') + ' 40px Arimo, Arial, sans-serif';
      return (pen.measureText(run.text).width / 40) * fs;
    };

    const P = (x, y) => x.toFixed(2) + ' ' + y.toFixed(2);
    let curve = '';
    let dots = '';
    for (let i = 0; i <= 40; i++) {
      const t = i / 40;
      curve += (i ? 'L' : 'M') + P(49 + t * 34, 40 - 27 / (1 + Math.exp(-(t - 0.48) * 12)));
    }
    for (let i = 1; i < 8; i++) {
      const t = i / 8;
      dots += '<circle cx="' + (49 + t * 34).toFixed(2) + '" cy="' + (40 - 27 / (1 + Math.exp(-(t - 0.48) * 12))).toFixed(2) + '" r="0.8" fill="#0072B2"/>';
    }
    let lipids = '';
    for (let i = 0; i < 15; i++) {
      const x = 5 + i * 2.1;
      if (i > 5 && i < 10) continue;
      lipids += '<path d="M' + P(x - 0.4, 25) + 'v3.2M' + P(x + 0.4, 25) + 'v3.2M' + P(x - 0.4, 32.4) + 'v-3.2M' + P(x + 0.4, 32.4) + 'v-3.2" stroke="#a0988a" stroke-width="0.25"/>' +
        '<circle cx="' + x + '" cy="24.3" r="0.95" fill="#6794b8" stroke="#2c4a63" stroke-width="0.2"/><circle cx="' + x + '" cy="33.1" r="0.95" fill="#6794b8" stroke="#2c4a63" stroke-width="0.2"/>';
    }
    const art =
      lipids +
      '<path d="M18.2 23v12M21.4 23v12" stroke="#6b4a1c" stroke-width="2.3" stroke-linecap="round"/><path d="M18.2 23v12M21.4 23v12" stroke="#d9a24e" stroke-width="1.8" stroke-linecap="round"/>' +
      '<path d="M15.6 14.5q0 5.5 3 7M24 14.5q0 5.5-3 7" fill="none" stroke="#6b4a1c" stroke-width="2.1" stroke-linecap="round"/><path d="M15.6 14.5q0 5.5 3 7M24 14.5q0 5.5-3 7" fill="none" stroke="#d9a24e" stroke-width="1.6" stroke-linecap="round"/>' +
      '<circle cx="19.8" cy="13.6" r="1.9" fill="#de7454" stroke="#7c3320" stroke-width="0.25"/>' +
      '<ellipse cx="18" cy="38.6" rx="2.4" ry="2.9" fill="#8fb0a2" stroke="#2c5a48" stroke-width="0.25"/><ellipse cx="22" cy="38.6" rx="2.4" ry="2.9" fill="#8fb0a2" stroke="#2c5a48" stroke-width="0.25"/>' +
      '<path d="M49 11v29h34" fill="none" stroke="#171614" stroke-width="0.28"/><path d="' + curve + '" fill="none" stroke="#0072B2" stroke-width="0.5"/>' + dots +
      '<g font-size="2.3" fill="#171614"><text x="66" y="44.6" text-anchor="middle">Dose (log₁₀ µM)</text><text transform="translate(46.6 26) rotate(-90)" text-anchor="middle">Inhibition (%)</text></g>' +
      '<g font-weight="700" font-size="2.82"><text x="4" y="7.4">a</text><text x="39" y="7.4">b</text></g>';

    function render() {
      const before = NODES();
      const after = NODES();
      if (active) EDITS[active].apply(after[active]);
      svg.innerHTML = '<rect width="89" height="52" fill="#fff"/><g font-family="Arimo, STIX Two Math, Arial, sans-serif" stroke-linejoin="round">' + art +
        Object.keys(after).map((id) => {
          const n = after[id];
          const r = n.runs[0];
          const fs = n.fontPt * PT;
          const w = width(r, fs) + 1.8;
          return '<g data-edit="' + id + '" role="button" tabindex="0" aria-pressed="' + (id === active) + '" aria-label="' + EDITS[id].hint + '">' +
            '<rect class="hit" x="' + (n.originMm[0] - 0.9) + '" y="' + (n.originMm[1] - fs * 0.95) + '" width="' + w.toFixed(2) + '" height="' + (fs * 1.35).toFixed(2) + '" rx="0.6"/>' +
            '<text x="' + n.originMm[0] + '" y="' + n.originMm[1] + '" font-size="' + fs.toFixed(3) + '" fill="' + r.ink + '"' + (r.bold ? ' font-weight="700"' : '') + (r.italic ? ' font-style="italic"' : '') + '>' + sub(r.text) + '</text></g>';
        }).join('') + '</g>';

      const a = serialize(before);
      const b = serialize(after);
      const changed = [];
      a.forEach((l, i) => { if (l !== b[i]) changed.push(i); });
      const hl = (s) => (NS.motion ? NS.motion.highlightCode(s, 'json') : s.replace(/&/g, '&amp;').replace(/</g, '&lt;'));
      const row = (cls, no, sign, s) => '<span class="ln ' + cls + '"><i>' + no + '</i>' + sign + ' ' + hl(s) + '</span>';
      const c = changed.length ? changed[0] : a.findIndex((l) => l.includes('label_ic50'));
      let html = '';
      for (let i = Math.max(0, c - 5); i <= Math.min(a.length - 1, c + 5); i++) {
        if (changed.includes(i)) html += row('del', i + 1, '-', a[i]) + row('add', i + 1, '+', b[i]);
        else html += row('', i + 1, ' ', b[i]);
      }
      pre.innerHTML = html;
      if (!reduced()) pre.querySelectorAll('.add').forEach((el) => el.animate([{ backgroundColor: 'rgba(222, 116, 84, 0.55)' }, {}], { duration: 800, easing: 'ease-out' }));
      stat.textContent = changed.length ? '+' + changed.length + ' −' + changed.length : 'no changes';
      note.textContent = active ? EDITS[active].hint + '. ' + changed.length + ' of ' + a.length + ' lines changed.' : 'No edits. Pick an outlined label.';
    }

    function pick(el) {
      const id = el.dataset.edit;
      active = active === id ? null : id;
      render();
      const again = svg.querySelector('[data-edit="' + id + '"]');
      if (again) again.focus({ preventScroll: true });
    }
    svg.addEventListener('click', (e) => { const g = e.target.closest('[data-edit]'); if (g) pick(g); });
    svg.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      const g = e.target.closest('[data-edit]');
      if (g) { e.preventDefault(); pick(g); }
    });
    render();
    return render;
  }

  function initPipelineDemos(container) {
    const root = typeof container === 'string' ? document.querySelector(container) : container;
    if (!root) return null;
    if (root._demos) return root._demos;
    const slot = (name) => {
      let el = root.querySelector('[data-demo="' + name + '"]');
      if (!el) {
        el = document.createElement('div');
        el.dataset.demo = name;
        root.append(el);
      }
      return el;
    };
    const redraw = scalingDemo(slot('scaling'));
    const rediff = diffDemo(slot('diff'));
    redraw();
    let seen = 0;
    const sizes = new ResizeObserver(() => { if (root.clientWidth !== seen) { seen = root.clientWidth; redraw(); } });
    sizes.observe(root);
    const themes = new MutationObserver(redraw);
    themes.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    if (document.fonts && document.fonts.ready) Promise.all([document.fonts.load('400 20px Arimo'), document.fonts.load('700 20px Arimo'), document.fonts.load('italic 20px Arimo')]).then(() => { redraw(); rediff(); }, () => {});
    return (root._demos = { redraw: redraw, destroy: () => { sizes.disconnect(); themes.disconnect(); root._demos = null; } });
  }

  /* ==========================================================================
     3. Reviewer #2 preflight lab
     Scoring matches the auditor: 100 minus 10 per error. Of the five findings
     here only FIG-001 carries an automatic fix (font_floor, set to the preset
     floor plus 1 pt). The others need the author to act, and the sheet says so.
     ========================================================================== */
  const RULES = ['FIG-001', 'FIG-003', 'FIG-004', 'FIG-009', 'FIG-013'];
  const BROKEN = { fontPt: 3.2, dpi: 72, palette: 'red-green', scaleBar: false, duplicate: true };
  const FIXED = { fontPt: 6, dpi: 300, palette: 'okabe-ito', scaleBar: true, duplicate: false };
  const KEY = { 'FIG-001': 'fontPt', 'FIG-003': 'dpi', 'FIG-004': 'palette', 'FIG-009': 'scaleBar', 'FIG-013': 'duplicate' };
  const RESOLVER = {
    'FIG-001': { auto: true, label: '--fix set 6.0 pt' },
    'FIG-003': { auto: false, label: 'relinked at 300 DPI' },
    'FIG-004': { auto: false, label: 'okabe-ito theme' },
    'FIG-009': { auto: false, label: 'bar calibrated' },
    'FIG-013': { auto: false, label: 'correct field linked' },
  };

  function findingsFor(s) {
    const f = [];
    const add = (rule, code, tag, message) => f.push({ rule: rule, severity: 'error', code: code, tag: tag, message: message, auto: RESOLVER[rule].auto, resolver: RESOLVER[rule].label });
    if (s.fontPt < FLOOR) add('FIG-001', 'SMALL_TYPE', s.fontPt.toFixed(1) + ' pt', 'Axis labels print at ' + s.fontPt.toFixed(1) + ' pt. Nature needs at least 5 pt.');
    if (s.dpi < 300) add('FIG-003', 'LOW_DPI', Math.round(s.dpi) + ' DPI', 'The histology inset prints at ' + Math.round(s.dpi) + ' DPI. The floor is 300.');
    if (s.palette === 'red-green') add('FIG-004', 'RED_GREEN', 'red + green', 'Red and green channels merge for readers with deuteranopia.');
    if (!s.scaleBar) add('FIG-009', 'NO_BAR', 'no scale bar', 'The confocal panels have no calibrated scale bar.');
    if (s.duplicate) add('FIG-013', 'DUPLICATE', 'c = d', 'Panels c and d show the same image.');
    return f;
  }

  const slides = new Map();
  function histology(px, ratio) {
    const key = px + '|' + ratio.toFixed(3);
    if (slides.has(key)) return slides.get(key);
    const cv = document.createElement('canvas');
    cv.width = Math.round(px);
    cv.height = Math.round(px / ratio);
    const c = cv.getContext('2d');
    const u = cv.width / 100;
    const r = rng(88);
    c.fillStyle = '#f3dde6';
    c.fillRect(0, 0, cv.width, cv.height);
    const rows = Math.ceil(100 / ratio / 7) + 1;
    for (let j = 0; j < rows; j++) {
      for (let i = 0; i < 15; i++) {
        const x = (i * 7.3 + (j % 2) * 3.6 + (r() - 0.5) * 2.2) * u;
        const y = (j * 7 + (r() - 0.5) * 2.2) * u;
        c.beginPath();
        c.ellipse(x, y, (3.5 + r() * 0.7) * u, (3.2 + r() * 0.6) * u, r() * 3, 0, Math.PI * 2);
        c.fillStyle = ['#e3a9c2', '#dc9ab8', '#e9b9cd'][Math.floor(r() * 3)];
        c.fill();
        c.strokeStyle = '#c47a9d';
        c.lineWidth = Math.max(0.4, 0.28 * u);
        c.stroke();
        c.beginPath();
        c.ellipse(x + (r() - 0.5) * u, y + (r() - 0.5) * u, (1.35 + r() * 0.6) * u, (1.15 + r() * 0.4) * u, r() * 3, 0, Math.PI * 2);
        c.fillStyle = r() > 0.25 ? '#5b4590' : '#43306f';
        c.fill();
      }
    }
    if (slides.size > 24) slides.clear();
    slides.set(key, cv);
    return cv;
  }

  function initReviewerLab(canvasEl, opts) {
    const canvas = typeof canvasEl === 'string' ? document.querySelector(canvasEl) : canvasEl;
    if (!canvas) return null;
    if (canvas._lab) return canvas._lab;
    const o = opts || {};
    const ctx = canvas.getContext('2d');
    const state = Object.assign({}, BROKEN);
    /* What is on screen: numbers glide, switches crossfade between 0 and 1. */
    const shown = { fontPt: state.fontPt, dpi: state.dpi, safe: 0, bar: 0, distinct: 0 };
    const flag = {};
    RULES.forEach((r) => { flag[r] = { bad: 1, note: 0 }; });
    let geo = { w: 0, h: 0, s: 1, W: 183, H: 96, pad: 12 };
    let tweens = [];
    let raf = 0;
    let dead = false;
    let fixing = null;
    let run = 0;

    const report = () => {
      const f = findingsFor(state);
      const score = 100 - 10 * f.length;
      return { score: score, status: f.length ? 'blocked' : 'pass', findings: f };
    };

    function announce() {
      const a = report();
      canvas.setAttribute('aria-label', 'Four-panel figure, ' + a.score + ' of 100. ' + (a.findings.length ? a.findings.map((f) => f.rule + ': ' + f.message).join(' ') : 'All five checks pass.'));
      canvas.dispatchEvent(new CustomEvent('figsmith:audit', { bubbles: true, detail: a }));
      if (o.onChange) o.onChange(a);
      return a;
    }

    /* ---- Tweens ---------------------------------------------------------- */
    function tween(obj, key, to, ms, delay) {
      tweens = tweens.filter((t) => t.obj !== obj || t.key !== key);
      if (reduced() || !geo.w) { obj[key] = to; request(); return; }
      tweens.push({ obj: obj, key: key, from: obj[key], to: to, ms: ms, start: performance.now() + (delay || 0) });
      request();
    }
    function request() { if (!raf && !dead) raf = requestAnimationFrame(tick); }
    function tick(now) {
      raf = 0;
      tweens = tweens.filter((t) => {
        if (now < t.start) return true;
        const k = clamp((now - t.start) / t.ms, 0, 1);
        t.obj[t.key] = lerp(t.from, t.to, ease(k));
        return k < 1;
      });
      render();
      if (tweens.length) request();
    }

    function settle(ms) {
      tween(shown, 'fontPt', state.fontPt, ms);
      tween(shown, 'dpi', state.dpi, ms);
      tween(shown, 'safe', state.palette === 'red-green' ? 0 : 1, ms);
      tween(shown, 'bar', state.scaleBar ? 1 : 0, ms);
      tween(shown, 'distinct', state.duplicate ? 0 : 1, ms);
      const bad = new Set(findingsFor(state).map((f) => f.rule));
      RULES.forEach((r) => {
        tween(flag[r], 'bad', bad.has(r) ? 1 : 0, ms);
        if (bad.has(r)) { tweens = tweens.filter((t) => t.obj !== flag[r] || t.key !== 'note'); flag[r].note = 0; }
      });
    }

    /* ---- Drawing --------------------------------------------------------- */
    function layout() {
      const w = canvas.parentElement ? canvas.parentElement.clientWidth : canvas.clientWidth;
      if (!w) return false;
      const narrow = w < 520;
      const W = narrow ? 89 : 183;
      const H = narrow ? 104 : 96;
      const pad = narrow ? 10 : 16;
      const s = (w - pad * 2) / W;
      geo = { w: w, h: Math.round(H * s + pad * 2 + 30), s: s, W: W, H: H, pad: pad, narrow: narrow };
      canvas.style.width = '100%';
      canvas.style.height = geo.h + 'px';
      return true;
    }

    function confocal(b, letter, title, second) {
      const y = b.y + 6;
      const h = b.h - 6;
      const draw = (seed, pal, alpha) => {
        if (alpha <= 0.004) return;
        ctx.globalAlpha = alpha;
        ctx.drawImage(D.field({ seed: seed, a: pal.chA, b: pal.chB, px: 640, ratio: b.w / h }), b.x, y, b.w, h);
        ctx.globalAlpha = 1;
      };
      draw(12, TRAP, 1);
      draw(12, SAFE, shown.safe);
      if (second && shown.distinct > 0) {
        draw(57, TRAP, shown.distinct * (shown.safe < 1 ? 1 : 0));
        draw(57, SAFE, shown.distinct * shown.safe);
      }
      if (shown.bar > 0) {
        const len = 12 * shown.bar;
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(b.x + b.w - 3 - len, y + h - 3, len, 0.8);
        if (shown.bar > 0.6) text(ctx, '20 µm', b.x + b.w - 9, y + h - 4, { pt: 6, align: 'center', color: '#ffffff' });
      }
      text(ctx, letter, b.x, b.y + 3, { pt: 8, bold: true });
      text(ctx, title, b.x + 4.6, b.y + 3, { pt: 7 });
    }

    function slide(b) {
      const y = b.y + 6;
      const h = b.h - 6;
      const px = Math.max(16, (Math.round(shown.dpi / 12) * 12 * b.w) / 25.4);
      const img = histology(Math.round(px), b.w / h);
      const crisp = shown.dpi >= 299;
      ctx.imageSmoothingEnabled = crisp;
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(img, b.x, y, b.w, h);
      /* A 4x inset makes print resolution visible at screen size. */
      const q = geo.narrow ? 15 : 20;
      const ix = b.x + b.w - q - 1.5;
      const iy = y + h - q - 1.5;
      const src = (q / 4 / b.w) * img.width;
      ctx.drawImage(img, img.width * 0.3, img.height * 0.34, src, src, ix, iy, q, q);
      ctx.imageSmoothingEnabled = true;
      box(ctx, ix, iy, q, q, 0, null, '#ffffff', 0.7);
      box(ctx, ix, iy, q, q, 0, null, INK, 0.2);
      box(ctx, b.x + b.w * 0.3, y + h * 0.34, q / 4, q / 4, 0, null, INK, 0.3);
      text(ctx, '4×', ix + 1, iy + 3.2, { pt: 7, bold: true, halo: '#ffffff' });
      text(ctx, 'b', b.x, b.y + 3, { pt: 8, bold: true });
      text(ctx, 'Histology', b.x + 4.6, b.y + 3, { pt: 7 });
    }

    /* Red outline and tag while a rule fails, green note as it clears. */
    function mark(rule, r, tx, ty, align) {
      const g = flag[rule];
      const f = findingsFor(state).find((q) => q.rule === rule);
      const a = Math.max(g.bad, g.note);
      if (a <= 0.01) return;
      const ok = g.note > g.bad;
      const color = ok ? '#2d7a5f' : '#b83a3a';
      ctx.globalAlpha = a;
      const grow = ok ? (1 - g.note) * 1.6 : 0;
      ctx.setLineDash(ok ? [] : [1.5, 1]);
      box(ctx, r[0] - grow, r[1] - grow, r[2] + grow * 2, r[3] + grow * 2, 0.8, null, color, 0.5);
      ctx.setLineDash([]);
      const label = rule + '  ' + (ok ? RESOLVER[rule].label : f ? f.tag : '');
      const pt = geo.narrow ? 6.5 : 7;
      const w = measure(label, pt) + 3;
      const h = pt * PT * 1.75;
      const x = align === 'right' ? tx - w : tx;
      box(ctx, x, ty, w, h, 0.9, color);
      text(ctx, label, x + 1.5, ty + h * 0.7, { pt: pt, bold: true, color: '#ffffff' });
      ctx.globalAlpha = 1;
    }
    function measure(str, pt) {
      ctx.save();
      ctx.font = '700 ' + pt * PT * 20 + "px Arimo, Arial, sans-serif";
      const w = ctx.measureText(str).width / 20;
      ctx.restore();
      return w;
    }

    function render() {
      if (dead || (!geo.w && !layout())) return;
      const g = geo;
      const dpr = D.fitCanvas(canvas, g.w, g.h);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = themeColor('--well') || '#f8f6f1';
      ctx.fillRect(0, 0, g.w, g.h);
      ctx.fillStyle = 'rgba(20, 18, 15, 0.16)';
      ctx.fillRect(g.pad + 2, g.pad + 3, g.W * g.s, g.H * g.s);
      ctx.save();
      ctx.translate(g.pad, g.pad);
      ctx.scale(g.s, g.s);
      ctx.beginPath();
      ctx.rect(0, 0, g.W, g.H);
      ctx.clip();
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, g.W, g.H);
      ctx.lineJoin = 'round';
      const m = 5;
      const gut = 5;
      const cw = (g.W - m * 2 - gut) / 2;
      const ch = (g.H - m * 2 - gut) / 2;
      const P = [0, 1, 2, 3].map((i) => ({ x: m + (i % 2) * (cw + gut), y: m + (i > 1 ? ch + gut : 0), w: cw, h: ch }));

      doseCurve(ctx, P[0], shown.fontPt, 'a', 'Dose response', { up: SAFE.up, down: SAFE.down });
      slide(P[1]);
      confocal(P[2], 'c', 'Vehicle', false);
      confocal(P[3], 'd', 'Drug', true);

      const em = shown.fontPt * PT;
      const top = P[2].y + 6;
      const inner = ch - 6;
      const th = (g.narrow ? 6.5 : 7) * PT * 1.75;
      mark('FIG-001', [P[0].x - 1.6, P[0].y + ch - em * 1.6 - 1.2, cw + 2, em * 1.6 + 2.6], P[0].x + cw, P[0].y + ch - em * 1.6 - 2 - th, 'right');
      mark('FIG-003', [P[1].x, P[1].y + 6, cw, inner], P[1].x + 1.5, P[1].y + 7.5, 'left');
      mark('FIG-004', [P[2].x, top, cw, inner], P[2].x + 1.5, top + 1.5, 'left');
      mark('FIG-009', [P[2].x + cw - 17, top + inner - 8, 15.5, 6.5], P[2].x + cw - 1.5, top + inner - 9.5 - th, 'right');
      mark('FIG-013', [P[3].x, top, cw, inner], P[3].x + 1.5, top + 1.5, 'left');
      ctx.restore();

      /* Rule strip and score under the sheet. */
      const a = report();
      const y = g.pad * 2 + g.H * g.s - 4;
      const mono = '600 12px ui-monospace, Menlo, Consolas, monospace';
      ctx.font = mono;
      ctx.textBaseline = 'middle';
      const score = a.score + ' / 100 ' + (a.findings.length ? 'BLOCKED' : 'PASS');
      const room = g.w - g.pad * 2 - ctx.measureText(score).width * 1.17 - 24;
      const cell = room / RULES.length;
      RULES.forEach((r, i) => {
        const x = g.pad + i * cell;
        const bad = flag[r].bad > 0.5;
        ctx.fillStyle = themeColor(bad ? '--red' : '--green');
        ctx.fillRect(x, y, cell - 5, 3);
        ctx.textAlign = 'left';
        ctx.fillText(cell > 62 ? r : r.slice(4), x, y + 15);
      });
      ctx.textAlign = 'right';
      ctx.fillStyle = themeColor(a.findings.length ? '--red' : '--green');
      ctx.font = '700 14px ui-monospace, Menlo, Consolas, monospace';
      ctx.fillText(score, g.w - g.pad, y + 10);
    }

    /* ---- API ------------------------------------------------------------- */
    function normalize(next) {
      const n = {};
      if (Array.isArray(next)) {
        RULES.forEach((r) => { n[KEY[r]] = (next.includes(r) ? BROKEN : FIXED)[KEY[r]]; });
        return n;
      }
      Object.keys(next || {}).forEach((k) => {
        const rule = RULES.find((r) => r.replace('-', '').toLowerCase() === k.replace('-', '').toLowerCase());
        if (rule) n[KEY[rule]] = (next[k] ? BROKEN : FIXED)[KEY[rule]];
        else if (k in BROKEN) n[k] = typeof BROKEN[k] === 'number' ? Number(next[k]) : next[k];
      });
      if ('fontPt' in n) n.fontPt = clamp(n.fontPt || BROKEN.fontPt, 1, 14);
      if ('dpi' in n) n.dpi = clamp(n.dpi || BROKEN.dpi, 24, 600);
      return n;
    }

    /* update({ fontPt, dpi, palette, scaleBar, duplicate }), or rule switches such
       as { 'FIG-004': true }, or an array naming the failing rules. */
    function update(next) {
      run++;
      fixing = null;
      fixingMode = null;
      Object.assign(state, normalize(next));
      settle(260);
      return announce();
    }

    /* Clears the findings one after another. { autoOnly: true } stops after the
       ones audit --fix can repair without the author. Resolves with the audit. */
    let fixingMode = null;
    function applyFix(fo) {
      const mode = fo && fo.autoOnly ? 'auto' : 'all';
      if (fixing && fixingMode === mode) return fixing;
      const todo = findingsFor(state).filter((f) => !(fo && fo.autoOnly) || f.auto).map((f) => f.rule);
      if (!todo.length) { fixing = null; fixingMode = null; return Promise.resolve(report()); }
      const me = ++run;
      const quick = reduced();
      fixingMode = mode;
      fixing = todo.reduce((chain, rule, idx) => chain.then(() => new Promise((next) => {
        if (me !== run || dead) { next(); return; }
        state[KEY[rule]] = FIXED[KEY[rule]];
        settle(420);
        flag[rule].note = quick ? 0 : 1;
        if (!quick) tween(flag[rule], 'note', 0, 700, 1500);
        announce();
        if (quick || idx === todo.length - 1) next();
        else setTimeout(next, 430);
      })), Promise.resolve()).then(() => {
        if (me === run) { fixing = null; fixingMode = null; }
        return report();
      });
      return fixing;
    }

    const reset = () => update(BROKEN);
    const getState = () => Object.assign({}, state, report());

    const sizes = new ResizeObserver(() => {
      const w = canvas.parentElement ? canvas.parentElement.clientWidth : 0;
      if (w && w !== geo.w && layout()) render();
    });
    sizes.observe(canvas.parentElement || canvas);
    const themes = new MutationObserver(request);
    themes.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    if (document.fonts && document.fonts.load) Promise.all([document.fonts.load('400 20px Arimo'), document.fonts.load('700 20px Arimo')]).then(request, () => {});
    canvas.setAttribute('role', 'img');
    Object.assign(state, normalize(o.state || {}));
    shown.fontPt = state.fontPt;
    shown.dpi = state.dpi;
    shown.safe = state.palette === 'red-green' ? 0 : 1;
    shown.bar = state.scaleBar ? 1 : 0;
    shown.distinct = state.duplicate ? 0 : 1;
    const bad0 = findingsFor(state).map((f) => f.rule);
    RULES.forEach((r) => { flag[r].bad = bad0.includes(r) ? 1 : 0; });
    layout();
    render();
    announce();

    return (canvas._lab = {
      update: update, applyFix: applyFix, reset: reset, getState: getState,
      destroy: () => { dead = true; run++; sizes.disconnect(); themes.disconnect(); canvas._lab = null; },
    });
  }

  NS.labs = { initPipelineDemos: initPipelineDemos, initReviewerLab: initReviewerLab };
})();
