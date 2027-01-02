'use strict';

const $ = selector => document.querySelector(selector);
const repeat = (count, draw) => Array.from({ length: count }, (_, i) => draw(i)).join('');

/* =========================================================================
   Theme & Mobile Navigation
   ========================================================================= */
const root = document.documentElement;
const themeBtn = $('#theme-toggle');
function syncThemeButton() {
  themeBtn.setAttribute('aria-pressed', String(root.dataset.theme === 'light'));
}
syncThemeButton();
themeBtn.onclick = () => {
  const next = root.dataset.theme === 'dark' ? 'light' : 'dark';
  const apply = () => {
    root.dataset.theme = next;
    syncThemeButton();
    try { localStorage.setItem('figsmith:theme', root.dataset.theme); } catch {}
  };
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced || !document.startViewTransition || document.hidden) {
    apply();
    return;
  }
  root.classList.add('vt-active', 'vt-theme');
  const vt = document.startViewTransition(apply);
  vt.ready.then(() => {
    const r = themeBtn.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    root.animate(
      { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
      { duration: 480, easing: 'cubic-bezier(0.5, 0, 0.2, 1)', pseudoElement: '::view-transition-new(root)' },
    );
  }).catch(() => {});
  vt.finished.catch(() => {}).then(() => {
    root.classList.remove('vt-active', 'vt-theme');
  });
};

function setMenuOpen(open) {
  $('#links').classList.toggle('open', open);
  $('#menu').setAttribute('aria-expanded', String(open));
}
$('#menu').onclick = () => setMenuOpen(!$('#links').classList.contains('open'));
$('#links').onclick = () => setMenuOpen(false);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  const dlg = $('#showcase-proof-dialog');
  if (dlg && dlg.open) {
    if (dlg.close) dlg.close();
    else dlg.removeAttribute('open');
    return;
  }
  if ($('#links').classList.contains('open')) {
    setMenuOpen(false);
    $('#menu').focus();
  }
});

function wireToggleGroup(selector, onChange) {
  const buttons = [...$(selector).querySelectorAll('button')];
  buttons.forEach((btn, idx) => {
    btn.onclick = () => {
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      onChange(idx, btn);
    };
  });
}

function wireTabs(selector, onSelect) {
  const buttons = [...$(selector).querySelectorAll('button[role="tab"]')];
  const panel = document.getElementById(buttons[0].getAttribute('aria-controls'));
  function activate(btn) {
    buttons.forEach(b => {
      b.tabIndex = b === btn ? 0 : -1;
      b.setAttribute('aria-selected', String(b === btn));
    });
    panel.setAttribute('aria-labelledby', btn.id);
    onSelect(btn.id);
  }
  buttons.forEach((btn, i) => {
    btn.onclick = () => activate(btn);
    btn.onkeydown = event => {
      const next = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: buttons.length - 1 }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const target = buttons[(next + buttons.length) % buttons.length];
      target.focus();
      activate(target);
    };
  });
  activate(buttons[0]);
}

/* =========================================================================
   SVG Helpers & Print Palettes (Okabe-Ito vs. Raw Unverified)
   ========================================================================= */
const OKABE = {
  blue: '#0072B2',
  teal: '#007A5E',
  orange: '#C45100',
  magenta: '#9E3773',
  sky: '#56B4E9',
  ink: '#171614',
  muted: '#5A564F',
};
const RAW = ['#FF0000', '#00BB00', '#CC00CC'];

const svgCircle = (x, y, r, fill, stroke = '', sw = 0) =>
  `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}" fill="${fill}"${stroke ? ` stroke="${stroke}" stroke-width="${sw}"` : ''}/>`;
const svgLine = (d, color = '#171614', width = 1, dash = '') =>
  `<path d="${d}" stroke="${color}" stroke-width="${width}" fill="none"${dash ? ` stroke-dasharray="${dash}"` : ''}/>`;
const svgText = (x, y, text, size = 12, anchor = 'middle', fill = '#171614', weight = '500', style = 'normal') =>
  `<text x="${x}" y="${y}" font-size="${size}" text-anchor="${anchor}" fill="${fill}" font-weight="${weight}" font-style="${style}" font-family="-apple-system,Inter,Helvetica,Arial,sans-serif">${text}</text>`;

/* =========================================================================
   HERO PANEL A: Pure-Vector 3D AlphaFold / PDB Protein Projector
   Real 3D coordinates (α-helices, β-strands, Zn2+ catalytic core),
   live 3D rotation matrix + depth sorting + Ribbon / Goodsell / pLDDT modes
   ========================================================================= */
const proteinNodes = (() => {
  const pts = [];
  // Helix 1 (N-terminal α-helix, residues 1..26)
  for (let i = 0; i < 26; i++) {
    const t = i / 25;
    const ang = i * 1.15;
    pts.push({
      x: -54 + t * 44 + Math.cos(ang) * 14,
      y: -48 + t * 38 + Math.sin(ang) * 14,
      z: -24 + Math.sin(ang * 0.7) * 18 + t * 22,
      ss: 'helix',
      plddt: 94 - (i % 5),
      res: 96 + i,
    });
  }
  // Loop + Beta Strand 1..3 (β-sandwich core, residues 27..56)
  for (let i = 0; i < 30; i++) {
    const strand = Math.floor(i / 10);
    const u = (i % 10) / 9;
    const dir = strand % 2 === 0 ? 1 : -1;
    const pleat = (i % 2 === 0 ? 1 : -1) * 4.5;
    pts.push({
      x: -14 + strand * 22 + pleat * 0.5,
      y: -38 * dir + u * 76 * dir,
      z: -8 + strand * 14 + pleat,
      ss: 'sheet',
      plddt: 88 - strand * 4,
      res: 122 + i,
    });
  }
  // Helix 2 (DNA-binding α-helix H2, residues 57..80)
  for (let i = 0; i < 24; i++) {
    const t = i / 23;
    const ang = i * 1.18 + 0.6;
    pts.push({
      x: 18 + t * 48 + Math.cos(ang) * 13,
      y: 36 - t * 62 + Math.sin(ang) * 13,
      z: 22 - t * 36 + Math.cos(ang * 0.6) * 12,
      ss: 'helix',
      plddt: 92 - (i > 18 ? (i - 18) * 6 : 0),
      res: 152 + i,
    });
  }
  // C-terminal flexible loop (low pLDDT region)
  for (let i = 0; i < 12; i++) {
    const t = i / 11;
    pts.push({
      x: 64 + Math.sin(t * Math.PI) * 16 - t * 18,
      y: -26 - t * 28 + Math.cos(t * 4) * 8,
      z: -14 - t * 24,
      ss: 'loop',
      plddt: 56 + Math.round(Math.sin(t * 3) * 12),
      res: 176 + i,
    });
  }
  return pts;
})();

const heroState = {
  yaw: 0.42,
  pitch: 0.31,
  style: 'ribbon',
  autoOrbit: false,
  selectedHit: 160, // IFNGR1, first labeled hit
  rules: {
    fig001: false,
    fig004: false,
    fig010: false,
  },
};

function project3D(p, yaw, pitch) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const x1 = p.x * cy - p.z * sy;
  const z1 = p.x * sy + p.z * cy;
  const y2 = p.y * cp - z1 * sp;
  const z2 = p.y * sp + z1 * cp;
  const persp = 380 / (380 - z2);
  return {
    sx: 170 + x1 * persp * 1.24,
    sy: 138 + y2 * persp * 1.24,
    z: z2,
    scale: persp,
    ss: p.ss,
    plddt: p.plddt,
    res: p.res,
  };
}

function plddtColor(score, broken) {
  if (broken) return score > 80 ? '#00AA00' : '#E60000';
  if (score >= 90) return '#0053D6';
  if (score >= 70) return '#56B4E9';
  return '#E69F00';
}

function ssColor(ss, broken) {
  if (broken) return ss === 'helix' ? '#E60000' : ss === 'sheet' ? '#00AA00' : '#888888';
  if (ss === 'helix') return '#0072B2';
  if (ss === 'sheet') return '#009E73';
  return '#7D7870';
}

function renderProtein() {
  const stage = $('#protein-stage');
  const brokenColor = heroState.rules.fig004;
  const brokenType = heroState.rules.fig001;
  const proj = proteinNodes.map(p => project3D(p, heroState.yaw, heroState.pitch));
  const zn = project3D({ x: 8, y: 12, z: 14, ss: 'zn', plddt: 99, res: 0 }, heroState.yaw, heroState.pitch);

  const segments = [];
  for (let i = 0; i < proj.length - 1; i++) {
    const a = proj[i], b = proj[i + 1];
    segments.push({ a, b, z: (a.z + b.z) * 0.5, ss: a.ss, plddt: a.plddt });
  }
  segments.push({ zn, z: zn.z });
  segments.sort((u, v) => u.z - v.z);

  const isGoodsell = heroState.style === 'goodsell';
  const isPlddt = heroState.style === 'plddt';

  let out = '';
  // Subtle coordinate crosshair in background
  out += svgLine('M22 138H318M170 22V252', '#ECE9E2', 0.8, '3 4');

  for (const item of segments) {
    if (item.zn) {
      const r = 8.5 * item.zn.scale;
      out += svgCircle(item.zn.sx, item.zn.sy, r + 2.5, '#FFFFFF');
      out += svgCircle(item.zn.sx, item.zn.sy, r, brokenColor ? '#FF00AA' : '#D55E00', '#171614', 1.4);
      out += svgText(item.zn.sx + r + 5, item.zn.sy + 3, 'Zn²⁺', brokenType ? 6 : 10, 'start', '#171614', '700');
      continue;
    }
    const { a, b, ss, plddt } = item;
    const baseFill = isPlddt ? plddtColor(plddt, brokenColor) : ssColor(ss, brokenColor);
    const depthAlpha = Math.max(0.55, Math.min(1, 0.78 + (item.z / 160))).toFixed(2);
    const width = ss === 'helix' ? 8.6 * a.scale : ss === 'sheet' ? 7.2 * a.scale : 3.4 * a.scale;

    if (isGoodsell) {
      // Goodsell bold dark outline + flat warm/cool molecular illustration cells
      const gFill = ss === 'helix' ? (brokenColor ? '#FF5555' : '#85C0E2') : ss === 'sheet' ? (brokenColor ? '#55DD55' : '#8AD4BC') : '#D5D0C6';
      out += `<line x1="${a.sx.toFixed(1)}" y1="${a.sy.toFixed(1)}" x2="${b.sx.toFixed(1)}" y2="${b.sy.toFixed(1)}" stroke="#171614" stroke-width="${(width + 3.8).toFixed(1)}" stroke-linecap="round"/>`;
      out += `<line x1="${a.sx.toFixed(1)}" y1="${a.sy.toFixed(1)}" x2="${b.sx.toFixed(1)}" y2="${b.sy.toFixed(1)}" stroke="${gFill}" stroke-width="${(width + 0.6).toFixed(1)}" stroke-linecap="round"/>`;
    } else {
      // Smooth depth-cued Cartoon Ribbon with subtle dark rim and clean top highlight
      out += `<line x1="${a.sx.toFixed(1)}" y1="${a.sy.toFixed(1)}" x2="${b.sx.toFixed(1)}" y2="${b.sy.toFixed(1)}" stroke="#171614" stroke-opacity="0.22" stroke-width="${(width + 1.8).toFixed(1)}" stroke-linecap="round"/>`;
      out += `<line x1="${a.sx.toFixed(1)}" y1="${a.sy.toFixed(1)}" x2="${b.sx.toFixed(1)}" y2="${b.sy.toFixed(1)}" stroke="${baseFill}" stroke-opacity="${depthAlpha}" stroke-width="${width.toFixed(1)}" stroke-linecap="round"/>`;
      out += `<line x1="${a.sx.toFixed(1)}" y1="${(a.sy - 1.2).toFixed(1)}" x2="${b.sx.toFixed(1)}" y2="${(b.sy - 1.2).toFixed(1)}" stroke="rgba(255,255,255,0.45)" stroke-width="${(width * 0.25).toFixed(1)}" stroke-linecap="round"/>`;
    }
  }

  // Clean margin-pinned callout labels with thin leader lines (zero overlap with structure)
  const labelSize = brokenType ? 6.2 : 10;
  const labelColor = brokenColor ? '#A8A8A8' : '#171614';
  const h1 = proj[4], sh = proj[38], h2 = proj[66];
  out += svgLine(`M${h1.sx.toFixed(1)} ${h1.sy.toFixed(1)}L64 46H52`, '#8A857C', 0.85);
  out += svgText(48, 49, 'α1 helix', labelSize, 'end', labelColor, '600');
  out += svgLine(`M${h2.sx.toFixed(1)} ${h2.sy.toFixed(1)}L274 52H286`, '#8A857C', 0.85);
  out += svgText(290, 55, 'H2 DNA', labelSize, 'start', labelColor, '600');
  out += svgLine(`M${sh.sx.toFixed(1)} ${sh.sy.toFixed(1)}L170 218`, '#8A857C', 0.85);
  out += svgText(170, 230, 'β-sandwich core', labelSize, 'middle', labelColor, '600');

  if (brokenType) {
    out += '<rect x="134" y="219" width="72" height="15" fill="rgba(224,108,104,0.18)" stroke="#E06C68" stroke-width="1.2" stroke-dasharray="3 2"/>';
    out += svgText(210, 230, '3.6 pt < 5 pt', 9.2, 'start', '#C4433F', '700');
  }

  // Compact Legend strip inside plate corner
  if (isPlddt) {
    out += `<g font-family="-apple-system,Inter,sans-serif" font-size="9.5">
      <rect x="14" y="246" width="8" height="8" rx="2" fill="${brokenColor ? '#00AA00' : '#0053D6'}"/>
      <text x="26" y="254" fill="#4A4741">pLDDT &gt;90</text>
      <rect x="86" y="246" width="8" height="8" rx="2" fill="${brokenColor ? '#00AA00' : '#56B4E9'}"/>
      <text x="98" y="254" fill="#4A4741">70–90</text>
      <rect x="140" y="246" width="8" height="8" rx="2" fill="${brokenColor ? '#E60000' : '#E69F00'}"/>
      <text x="152" y="254" fill="#4A4741">&lt;70 loop</text>
    </g>`;
  } else {
    out += `<g font-family="-apple-system,Inter,sans-serif" font-size="9.5">
      <rect x="14" y="246" width="8" height="8" rx="2" fill="${ssColor('helix', brokenColor)}"/>
      <text x="26" y="254" fill="#4A4741">α-helix</text>
      <rect x="74" y="246" width="8" height="8" rx="2" fill="${ssColor('sheet', brokenColor)}"/>
      <text x="86" y="254" fill="#4A4741">β-sheet</text>
      <circle cx="136" cy="250" r="4" fill="${brokenColor ? '#FF00AA' : '#D55E00'}"/>
      <text x="144" y="254" fill="#4A4741">Zn²⁺ site</text>
    </g>`;
  }

  stage.innerHTML = out;
  const yawDeg = Math.round(((heroState.yaw * 180) / Math.PI) % 360);
  const pitchDeg = Math.round((heroState.pitch * 180) / Math.PI);
  $('#angle-readout').textContent = `yaw ${yawDeg}° · pitch ${pitchDeg}°`;
  stage.setAttribute('aria-label', `Interactive 3D vector protein (${heroState.style}), yaw ${yawDeg} degrees, pitch ${pitchDeg} degrees. Drag or press arrow keys to rotate.`);
  const modeMap = {
    ribbon: 'CartoonRibbon · SVG',
    goodsell: 'GoodsellSilhouette · SVG',
    plddt: 'AlphaFold pLDDT · SVG',
  };
  $('#protein-mode-label').textContent = modeMap[heroState.style];
}

// Drag & keyboard rotation for 3D protein stage
const proteinStage = $('#protein-stage');
let draggingProtein = false;
let lastPtr = null;
proteinStage.onpointerdown = e => {
  draggingProtein = true;
  lastPtr = { x: e.clientX, y: e.clientY };
  proteinStage.setPointerCapture(e.pointerId);
};
proteinStage.onpointermove = e => {
  if (!draggingProtein || !lastPtr) return;
  const dx = e.clientX - lastPtr.x;
  const dy = e.clientY - lastPtr.y;
  lastPtr = { x: e.clientX, y: e.clientY };
  heroState.yaw += dx * 0.012;
  heroState.pitch = Math.max(-1.25, Math.min(1.25, heroState.pitch + dy * 0.012));
  renderProtein();
};
proteinStage.onpointerup = proteinStage.onpointercancel = () => {
  draggingProtein = false;
  lastPtr = null;
};
proteinStage.onkeydown = e => {
  const step = 0.14;
  if (e.key === 'ArrowLeft') heroState.yaw -= step;
  else if (e.key === 'ArrowRight') heroState.yaw += step;
  else if (e.key === 'ArrowUp') heroState.pitch = Math.max(-1.25, heroState.pitch - step);
  else if (e.key === 'ArrowDown') heroState.pitch = Math.min(1.25, heroState.pitch + step);
  else return;
  e.preventDefault();
  renderProtein();
};

wireToggleGroup('#protein-style', (_idx, btn) => {
  heroState.style = btn.dataset.style;
  renderProtein();
});

let orbitRaf = 0;
function orbitTick() {
  if (!heroState.autoOrbit) return;
  if (!draggingProtein) {
    heroState.yaw += 0.012;
    renderProtein();
  }
  orbitRaf = requestAnimationFrame(orbitTick);
}
$('#orbit-toggle').onclick = () => {
  heroState.autoOrbit = !heroState.autoOrbit;
  $('#orbit-toggle').setAttribute('aria-pressed', String(heroState.autoOrbit));
  if (heroState.autoOrbit) orbitTick();
  else cancelAnimationFrame(orbitRaf);
};

/* =========================================================================
   HERO PANEL B: Native DataBoundPlotNode (CRISPR Knockout Screen Volcano)
   ========================================================================= */
// Compact snapshots from corpus/templates/v4_fusion. These teaching datasets
// are also embedded in the downloadable documents. Never jitter the x/y pairs.
// b_plot_volcano: log2 fold change, -log10 BH FDR, gene. Names beyond the
// five highlighted labels are from the matching sourceSha256 CSV generated
// by _build_crispr_volcano_dataset in scripts/editorial_generators/gen_v4_fusion_templates.py.
const volcanoSeries = [
  { cls: 'ns', points: [
    [0.568,0.639], [-0.891,0.498], [-0.49,0.937], [0.322,0.292], [-0.81,0.456], [-1.588,1.053],
    [0.539,0.439], [-0.018,0.927], [-0.769,0.437], [-1.134,0.775], [-1.676,0.906], [0.845,0.509],
    [-1.519,0.617], [0.752,0.482], [0.209,0.275], [2.146,0.87], [0.939,0.853], [-0.517,1.084],
    [-0.193,0.345], [0.072,1.235], [-0.981,0.557], [0.25,0.208], [-0.676,0.353], [-0.309,0.41],
    [-0.24,0.608], [-1.905,1.26], [0.769,0.535], [0.813,0.361], [-0.596,0.548], [-1.067,0.614],
    [-0.508,0.591], [-0.996,0.49], [-0.047,0.396], [1.622,0.786], [2.53,1.26], [-0.709,0.825],
    [2.249,1.203], [-0.313,0.45], [-0.485,0.319], [0.461,0.505], [0.569,0.297], [-0.335,0.636],
    [-0.074,0.85], [0.099,0.593], [-0.226,0.798], [-0.255,0.202], [0.666,0.686], [1.242,0.995],
    [-0.605,0.664], [0.009,0.882], [-0.637,0.46], [0.263,0.218], [-1.181,0.677], [-0.581,0.773],
    [-0.202,0.549], [-0.969,0.865], [0.179,0.207], [-0.478,0.3], [0.271,0.312], [-0.235,0.305],
    [0.096,0.331], [-0.679,1.0], [0.447,0.919], [0.506,0.745], [0.077,0.926], [0.442,0.293],
    [-1.145,0.586], [0.884,0.399], [-1.09,0.49], [-0.092,0.229], [-0.651,0.341], [-0.191,0.676],
    [0.148,0.209], [-0.886,0.526], [-1.008,1.26], [-0.647,0.493], [-0.007,0.533], [0.399,1.26],
    [-0.457,0.573], [-1.122,1.26], [-0.123,0.204], [-1.412,0.718], [1.247,1.26], [0.956,0.432],
    [0.212,0.299], [1.321,1.26], [-0.644,0.396], [0.43,0.664], [-0.068,0.235], [1.462,0.746],
    [-0.141,0.21], [-0.686,0.745], [-1.407,0.659], [0.673,0.431], [0.072,0.17], [0.025,0.277],
    [-1.497,1.26], [0.793,1.253], [1.152,0.519], [0.528,0.278], [0.54,0.519], [-0.422,0.602],
    [-1.358,0.714], [1.567,0.896], [-0.201,0.398], [-0.994,0.746], [-0.462,1.26], [-1.024,1.26],
    [-0.308,0.468], [-1.005,0.774], [0.209,0.684], [-0.067,0.232], [0.227,0.275], [-0.141,0.475],
    [1.015,1.119], [-0.433,0.338], [0.476,0.272], [-0.612,0.393], [0.351,0.59], [-0.341,0.231],
    [-0.507,0.331], [-1.293,0.6], [-1.786,0.754], [-0.393,0.318], [1.189,0.533], [-2.034,0.79],
    [0.609,1.895], [0.557,1.78], [-0.276,1.574], [-0.22,1.709], [0.453,2.041], [-0.352,1.914],
    [0.302,1.918], [-0.202,1.653], [0.723,2.168], [-0.32,2.491], [-0.064,2.656], [0.595,2.662],
    [-0.211,1.469], [0.325,1.803], [0.19,2.009], [-0.318,1.749], [-0.051,1.742], [0.353,1.571],
    [0.014,1.558], [0.445,1.663], [-0.265,2.161], [0.351,2.222], [-0.039,1.511], [-0.187,1.771],
    [0.245,1.486], [0.94,1.949], [0.384,3.15], [0.031,1.797], [-0.727,2.0], [-0.678,1.625],
    [0.174,2.268], [-0.792,1.678], [-0.276,1.734], [-0.333,1.527],
  ] },
  { cls: 'up', points: [
    [3.18,7.12,'IFNGR1'], [2.34,6.45,'JAK1'], [2.92,5.28,'B2M'], [1.82,4.95,'STAT1'], [2.68,4.18,'JAK2'],
    [1.58,3.92,'IFNGR2'], [2.46,3.58,'TAP1'], [1.36,3.18,'TAP2'], [2.14,2.86,'HLA-A'], [1.28,2.48,'IRF1'],
    [1.72,2.34,'APLNR'], [2.52,2.12,'NLRC5'], [1.88,1.82,'PSMB8'], [1.18,1.66,'TAPBP'], [2.24,1.58,'CALR'],
    [1.46,2.02,'ERAP1'], [1.98,2.56,'PSMB9'], [1.62,1.52,'PDIA3'], [2.32,3.14,'RFX5'], [1.44,3.56,'RFXAP'],
    [1.22,2.84,'RFXANK'], [2.06,1.44,'CIITA'], [1.74,3.24,'STUB1'], [2.78,2.62,'CMTM6'], [1.34,1.48,'MYD88'],
    [1.12,2.14,'STAT2'],
  ] },
  { cls: 'down', points: [
    [-2.98,6.82,'TP53'], [-2.12,5.62,'CDKN2A'], [-2.64,4.58,'PTPN2'], [-1.42,4.28,'RBCK1'], [-1.68,3.74,'RNF31'],
    [-2.28,3.42,'ADAR'], [-1.86,2.88,'BIRC2'], [-2.44,2.68,'TRAF2'], [-1.28,2.64,'OTULIN'], [-2.05,2.12,'CASP8'],
    [-1.54,1.94,'FADD'], [-1.18,1.82,'PRMT1'], [-2.36,1.74,'SETDB1'], [-1.38,1.54,'KDM1A'], [-2.74,2.94,'CFLAR'],
    [-1.64,2.38,'SHARPIN'], [-1.94,3.28,'TBK1'], [-1.24,3.16,'IKBKG'], [-1.48,2.74,'RELA'], [-2.18,1.56,'NFKBIA'],
    [-1.78,1.62,'SOCS1'], [-2.56,2.04,'ARID2'], [-1.82,2.26,'PBRM1'], [-1.14,1.44,'BRD7'], [-1.62,1.42,'MAP3K7'],
    [-1.32,2.18,'RIPK1'],
  ] },
];

// c_plot_stratified concatenates to b_plot_pooled in source order.
const states = [
  { name: 'Effector', color: '#009E73', points: [
    [3.49,7.73], [1.305,5.471], [2.409,6.248], [2.615,6.869], [2.713,6.345], [1.235,5.582],
    [1.944,6.112], [2.796,7.665], [1.492,4.806], [2.237,7.638], [1.548,5.506], [3.043,6.805],
    [3.011,6.5], [2.23,6.141], [2.178,6.177], [2.587,7.14], [2.66,6.427], [2.808,6.551],
  ] },
  { name: 'Stem-like', color: '#0072B2', points: [
    [5.02,6.095], [4.663,5.052], [4.82,4.573], [4.19,5.364], [4.351,4.446], [3.981,4.247],
    [4.981,5.246], [4.911,5.456], [4.485,5.261], [4.522,4.964], [5.677,6.735], [3.791,4.269],
    [4.284,4.4], [2.941,3.966], [5.566,6.037], [4.489,5.255], [4.108,3.549], [4.221,5.084],
  ] },
  { name: 'Exhausted', color: '#D55E00', points: [
    [6.57,3.003], [5.754,2.754], [6.246,2.447], [7.858,4.647], [6.251,2.968], [7.595,4.431],
    [6.918,4.487], [5.875,2.742], [6.295,2.707], [6.892,3.238], [6.639,3.277], [7.693,4.96],
    [6.557,3.794], [5.927,4.259], [5.864,2.701], [7.107,3.731], [6.644,4.411], [7.014,3.729],
  ] },
];

// c_plot_validation: individual survival percentages and supplied SD limits.
const validation = [
  { name: 'sgNTC', color: '#56B4E9', values: [47.2, 49.6, 51.4, 48.5, 52.8, 50.5], low: 47.985, high: 52.015 },
  { name: 'sgTP53', color: '#0072B2', values: [19.4, 21.8, 24.1, 20.6, 25.3, 23.2], low: 20.185, high: 24.615 },
  { name: 'sgCDKN2A', color: '#009E73', values: [25.2, 27.6, 30.4, 26.8, 29.5, 28.5], low: 26.119, high: 29.881 },
  { name: 'sgIFNGR1', color: '#D55E00', values: [85.8, 88.4, 91.2, 87.6, 93.4, 90.6], low: 86.75, high: 92.25 },
  { name: 'sgJAK1', color: '#E69F00', values: [78.4, 81.2, 84.6, 79.8, 85.2, 82.8], low: 79.314, high: 84.686 },
];

// b_plot_km: x, mean or survival %, lower, upper, censor flag.
const survival = [
  { name: 'Vehicle', color: '#D55E00', points: [
    [0,100,100,100], [14,91.667,76.029,100], [17,83.333,62.247,100],
    [19,75,50.5,99.5], [21,66.667,39.994,93.339], [23,58.333,30.439,86.228],
    [24,50,21.71,78.29], [26,41.667,13.772,69.561], [28,33.333,6.661,60.006],
    [31,25,0.5,49.5], [34,16.667,0,37.753], [37,8.333,0,23.971],
    [41,0,0,0],
  ] },
  { name: 'Conv. CAR-T', color: '#E69F00', points: [
    [0,100,100,100], [28,91.667,76.029,100], [33,83.333,62.247,100],
    [38,75,50.5,99.5], [41,66.667,39.994,93.339], [44,58.333,30.439,86.228],
    [46,50,21.71,78.29], [52,41.667,13.772,69.561], [58,33.333,6.661,60.006],
    [66,25,0.5,49.5], [74,25,0.5,49.5,1], [82,25,0.5,49.5,1],
    [90,25,0.5,49.5,1],
  ] },
  { name: 'Logic CAR-T', color: '#0072B2', points: [
    [0,100,100,100], [48,91.667,76.029,100], [64,83.333,62.247,100],
    [78,83.333,62.247,100,1], [84,83.333,62.247,100,1], [90,83.333,62.247,100,1],
  ] },
];

// c_plot_dose_response: x, mean or survival %, lower, upper (± SD).
const lysis = [
  { name: 'Logic CAR-T · Ag A⁺B⁺', color: '#0072B2', points: [
    [-1,12.08,8.48,15.68], [-0.602,29.234,25.634,32.834], [-0.301,50.861,47.261,54.461],
    [0,71.902,68.302,75.502], [0.301,85.185,81.585,88.785], [0.699,92.523,88.923,96.123],
    [1,94.387,90.787,97.987],
  ] },
  { name: 'Conv. CAR-T · Ag A⁺B⁺', color: '#009E73', points: [
    [-1,6,1.9,10.1], [-0.602,12.118,8.018,16.218], [-0.301,22.343,18.243,26.443],
    [0,38.523,34.423,42.623], [0.301,56.798,52.698,60.898], [0.699,74.248,70.148,78.348],
    [1,80.789,76.689,84.889],
  ] },
  { name: 'Logic CAR-T · Self⁺', color: '#CC79A7', points: [
    [-1,2.283,0.483,4.083], [-0.602,2.621,0.821,4.421], [-0.301,3.094,1.294,4.894],
    [0,3.847,2.047,5.647], [0.301,4.927,3.127,6.727], [0.699,6.713,4.913,8.513],
    [1,8.051,6.251,9.851],
  ] },
];

const volcanoGenes = volcanoSeries.flatMap(({ cls, points }) =>
  points.map(([fc, fdr, gene], i) => ({
    fc, fdr, cls, gene: gene || `GENE_BG_${String(i + 1).padStart(3, '0')}`,
  })));
// Explicit [dx, dy] callout vectors keep every label collision-free in both hero and Cell plate.
const volcanoLabels = {
  IFNGR1: { main: true,  dx: -1, dy: -4 },
  JAK1:   { main: true,  dx: -1, dy: -4 },
  B2M:    { main: true,  dx: -1, dy: -6 },
  STAT1:  { main: false, dx: -1, dy:  2 },
  TAP1:   { main: false, dx:  1, dy: -4 },
  TP53:   { main: true,  dx:  1, dy: -4 },
  CDKN2A: { main: true,  dx:  1, dy: -3 },
  PTPN2:  { main: false, dx:  1, dy: -3 },
  RNF31:  { main: false, dx: -1, dy: -10 },
};
const ink = '#192933';
const slate = '#485d6a';
const blue = '#0072B2', orange = '#D55E00', teal = '#009E73';
const label = (x, y, text, size = 13, color = ink, anchor = 'start', weight = 600) =>
  svgText(x, y, text, size, anchor, color, weight);
const groupAt = (x, y, content, scale = 1) =>
  `<g transform="translate(${x} ${y}) scale(${scale})">${content}</g>`;
const rect = (x, y, w, h, fill, r = 0, stroke = 'none', sw = 1) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;
const path = (d, fill, stroke = 'none', sw = 1) =>
  `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}" stroke-linejoin="round"/>`;
function point(x, y, color, shape = 0, r = 4.6) {
  if (shape === 1) return rect(x - r, y - r, 2 * r, 2 * r, color, 0.6, 'white', 0.9);
  if (shape === 2) return path(`M${x} ${y - r * 1.3}l${r * 1.16} ${r * 2.1}h${-r * 2.32}Z`, color, 'white', 0.9);
  return svgCircle(x, y, r, color, 'white', 0.9);
}

// Share the plot geometry with pointer hit-testing and both gallery revisions.
const linear = ([min, max], a, b) => v => a + (v - min) * (b - a) / (max - min);
function axes({ left = 60, right = 356, top = 86, bottom = 362, xRange, yRange,
  xt, yt, xTitle, yTitle, raw, size = 12, formatX = String, xOffset = 43 }) {
  const x = linear(xRange, left, right), y = linear(yRange, bottom, top);
  let out = raw ? rect(left, top, right - left, bottom - top, '#E5E5E5', 0, '#555', 2.5) +
    repeat(11, i => svgLine(`M${left + (i + 1) * (right - left) / 12} ${top}V${bottom}M${left} ${top + (i + 1) * (bottom - top) / 12}H${right}`, 'white', 1.4)) : '';
  out += svgLine(`M${left} ${top}V${bottom}H${right}`, ink, 1.25);
  for (const t of xt) out += svgLine(`M${x(t)} ${bottom}v5`, ink) +
    svgText(x(t), bottom + size + 6, formatX(t).replace('-', '−'), size);
  for (const t of yt) out += svgLine(`M${left} ${y(t)}h-5`, ink) +
    svgText(left - 9, y(t) + size / 3, t, size, 'end');
  if (xTitle) out += label((left + right) / 2, bottom + xOffset, xTitle, size + 1, ink, 'middle');
  out += `<g transform="translate(${left - size * 3.3} ${(bottom + top) / 2}) rotate(-90)">${label(0, 0, yTitle, size + 1, ink, 'middle')}</g>`;
  return { x, y, out };
}

const heroBounds = { left: 46, right: 326, top: 29, bottom: 222 };
const screenRange = { xRange: [-4, 4], yRange: [0, 8] };
function volcano(raw, hero = false, small = false) {
  const bounds = hero ? heroBounds : { left: 56, right: 358, top: 99, bottom: 352 };
  const { left, right, top, bottom } = bounds;
  const up = raw ? RAW[0] : orange, down = raw ? RAW[1] : blue;
  const size = small ? 6 : hero ? 10 : raw ? 10.5 : 12.5;
  const { x, y, out } = axes({ ...bounds, ...screenRange, raw, size,
    xt: raw ? [-4,-3,-2,-1,0,1,2,3,4] : [-4,-2,0,2,4], yt: raw ? [0,1,2,3,4,5,6,7,8] : [0,2,4,6,8],
    xTitle: 'log₂ fold change (selected / input)', yTitle: '−log₁₀(BH FDR)', xOffset: hero ? 35 : 43 });
  const cutoff = y(1.301);
  let s = out;
  if (!raw) s += rect(left + 1, top, x(-1) - left - 1, cutoff - top, '#0072B20A') +
    rect(x(1), top, right - x(1), cutoff - top, '#D55E000B');
  s += svgLine(`M${left} ${cutoff}H${right}M${x(-1)} ${top}V${bottom}M${x(1)} ${top}V${bottom}`, '#8295a2', 1, '4 4');
  s += label(left + 5, top - 9, 'Sensitizers', size + 0.5, raw ? down : '#005887') +
    label(right - 5, top - 9, 'Resistance', size + 0.5, raw ? up : '#A04600', 'end') +
    label(left + 5, cutoff + 12, 'FDR = 0.05', size - 0.5, slate);
  const hit = volcanoGenes[heroState.selectedHit];
  if (hero) s += svgLine(`M${left} ${y(hit.fdr)}H${x(hit.fc)}V${bottom}`, slate, 0.85, '2 3');
  for (const { gene, fc, fdr, cls } of volcanoGenes) {
    const px = x(fc), py = y(fdr), isUp = cls === 'up';
    if (cls === 'ns') {
      s += svgCircle(px, py, hero ? 2.5 : 3.0, '#7D91A5BB', 'white', 0.5);
      continue;
    }
    const color = isUp ? up : down;
    const spec = volcanoLabels[gene];
    const main = Boolean(spec && spec.main);
    const radius = main ? 5.2 : spec ? 4.4 : hero ? 2.9 : 3.3;
    s += point(px, py, spec ? color : color + 'C8', raw ? 0 : isUp ? 2 : 1, radius);
    if (!spec) continue;
    const dx = spec.dx;
    const ty = py + spec.dy;
    s += svgLine(`M${px + dx * 7} ${py}L${px + dx * 14} ${ty}h${dx * 5}`, color, 1) +
      `<g stroke="${raw ? '#E5E5E5' : '#fff'}" stroke-width="3" paint-order="stroke">${svgText(
        px + dx * 22, ty + size / 3, gene, size, dx < 0 ? 'end' : 'start', ink, main ? 650 : 500, raw ? 'normal' : 'italic'
      )}</g>`;
  }
  if (hero) s += svgCircle(x(hit.fc), y(hit.fdr), 8.4, 'none', ink, 1.3);
  return s;
}

function renderVolcano() {
  const stage = $('#volcano-stage');
  const { fig004, fig001 } = heroState.rules;
  stage.innerHTML = volcano(fig004, true, fig001) +
    (fig001 ? rect(127, 245, 118, 16, '#E06C6828', 1, '#E06C68') : '');
  const hit = volcanoGenes[heroState.selectedHit];
  const description = `${hit.gene} · log₂FC ${hit.fc > 0 ? '+' : ''}${hit.fc} · −log₁₀ FDR ${hit.fdr}`;
  $('#volcano-readout').textContent = description;
  stage.setAttribute('aria-valuenow', String(heroState.selectedHit + 1));
  stage.setAttribute('aria-valuetext', description);
}

const volcanoStage = $('#volcano-stage');
volcanoStage.setAttribute('aria-valuemax', String(volcanoGenes.length));
const VX = linear(screenRange.xRange, heroBounds.left, heroBounds.right);
const VY = linear(screenRange.yRange, heroBounds.bottom, heroBounds.top);

function pickNearestHit(e) {
  const box = volcanoStage.getBoundingClientRect();
  const px = ((e.clientX - box.left) * 340) / box.width;
  const py = ((e.clientY - box.top) * 270) / box.height;
  let best = 0, bestDist = Infinity;
  volcanoGenes.forEach((g, i) => {
    const d = Math.hypot(VX(g.fc) - px, VY(g.fdr) - py);
    if (d < bestDist) { bestDist = d; best = i; }
  });
  if (best !== heroState.selectedHit) {
    heroState.selectedHit = best;
    renderVolcano();
  }
}
volcanoStage.onpointermove = volcanoStage.onpointerdown = pickNearestHit;
volcanoStage.onkeydown = e => {
  const next = {
    Home: 0,
    End: volcanoGenes.length - 1,
    ArrowRight: heroState.selectedHit + 1,
    ArrowUp: heroState.selectedHit + 1,
    ArrowLeft: heroState.selectedHit - 1,
    ArrowDown: heroState.selectedHit - 1,
  }[e.key];
  if (next === undefined) return;
  e.preventDefault();
  heroState.selectedHit = Math.max(0, Math.min(volcanoGenes.length - 1, next));
  renderVolcano();
};

/* =========================================================================
   Live Reviewer #2 Rule Inspector
   ========================================================================= */
function syncReviewer2() {
  const r = heroState.rules;
  const activeCount = Number(r.fig001) + Number(r.fig004) + Number(r.fig010);
  const score = 100 - (r.fig001 ? 18 : 0) - (r.fig004 ? 22 : 0) - (r.fig010 ? 12 : 0);
  const badge = $('#r2-badge');
  badge.classList.remove('r2-pass', 'r2-review', 'r2-block');
  if (activeCount === 0) {
    badge.textContent = '100 / 100 PASS';
    badge.classList.add('r2-pass');
  } else if (score >= 70) {
    badge.textContent = `${score} / 100 REVIEW`;
    badge.classList.add('r2-review');
  } else {
    badge.textContent = `${score} / 100 BLOCKED`;
    badge.classList.add('r2-block');
  }

  const banner = $('#r2-banner');
  if (r.fig010) {
    banner.hidden = false;
    banner.textContent = 'FIG-010 PROVENANCE MISSING · Unlicensed bitmap/asset detected without CC0-1.0 SHA-256 attribution record';
  } else if (activeCount > 0) {
    const codes = [r.fig001 && 'FIG-001 (type < 5 pt)', r.fig004 && 'FIG-004 (red/green + WCAG contrast)'].filter(Boolean);
    banner.hidden = false;
    banner.textContent = `REVIEWER #2 FLAGGED: ${codes.join(' · ')} — click "Fix all" to snap to 100/100`;
  } else {
    banner.hidden = true;
  }

  $('#r2-fix-all').hidden = activeCount === 0;

  document.querySelectorAll('.rule-chip').forEach(btn => {
    const key = btn.dataset.rule;
    const violated = heroState.rules[key];
    btn.setAttribute('aria-pressed', String(violated));
    btn.querySelector('.rule-state').textContent = violated ? 'FAIL' : 'PASS';
  });

  renderProtein();
  renderVolcano();
}

document.querySelectorAll('.rule-chip').forEach(btn => {
  btn.onclick = () => {
    const key = btn.dataset.rule;
    heroState.rules[key] = !heroState.rules[key];
    syncReviewer2();
  };
});

$('#r2-fix-all').onclick = () => {
  heroState.rules.fig001 = false;
  heroState.rules.fig004 = false;
  heroState.rules.fig010 = false;
  syncReviewer2();
};

/* =========================================================================
   SECTION 2: Upgrade My Draft Comparator (Exact DataCoordinateLock)
   ========================================================================= */
function markShape(x, y, group, raw) {
  const color = raw ? RAW[group] : [OKABE.blue, OKABE.teal, OKABE.orange][group];
  if (group === 0 || raw) return svgCircle(x, y, 4.4, color, '#FFFFFF', 0.7);
  if (group === 1) return `<rect x="${(x - 4).toFixed(1)}" y="${(y - 4).toFixed(1)}" width="8" height="8" fill="${color}" stroke="#FFFFFF" stroke-width="0.7"/>`;
  return `<path d="M${x.toFixed(1)} ${(y - 5.2).toFixed(1)}l5.2 9.4h-10.4Z" fill="${color}" stroke="#FFFFFF" stroke-width="0.7"/>`;
}

function drawUpgradePlot(xOff, gene, raw) {
  const size = raw ? 9.5 : 12.5;
  const grid = `<rect width="246" height="175" fill="#E0DFDA" stroke="#555" stroke-width="3.5"/>
    ${repeat(19, i => svgLine(`M${(12.3 * (i + 1)).toFixed(1)} 0v175`, '#B5B4AE', 0.8))}
    ${repeat(13, i => svgLine(`M0 ${(12.5 * (i + 1)).toFixed(1)}h246`, '#B5B4AE', 0.8))}`;

  return `<g transform="translate(${xOff} 66)">
    ${svgText(123, -18, gene, raw ? 13 : 17, 'middle', '#171614', '700', raw ? 'normal' : 'italic')}
    ${raw ? grid : svgLine('M0 0V175H246', '#171614', 1.2)}
    ${repeat(5, i => svgLine(`M${i * 61.5} 175v5M-5 ${i * 43.75}h5`, '#171614', 1) +
      svgText(i * 61.5, 195, String(i * 6), size) +
      svgText(-10, i * 43.75 + 4, String(100 - i * 25), size, 'end'))}
    ${raw ? repeat(13, i => svgText(i * 20.5, 185, `${i * 2}.0`, 8)) : ''}
    ${svgText(123, 219, 'Time (h)', size, 'middle', '#171614', '600')}
    <g transform="translate(-40 88) rotate(-90)">${svgText(0, 0, 'Expression (%)', size, 'middle', '#171614', '600')}</g>
    ${[0, 1].map(group => {
      const color = raw ? RAW[group] : [OKABE.blue, OKABE.teal][group];
      const pts = Array.from({ length: 25 }, (_, i) => [
        i * 10.25,
        148 - i * (gene === 'TP53' ? 4.5 : 3.5) + Math.sin(i * 0.42 + group) * 12 + Math.cos(i * 5 + group) * 8 + group * (i * 2 - 22),
      ]);
      return svgLine('M' + pts.map(p => `${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join('L'), color, raw ? 2.8 : 1.7) +
        pts.map(([px, py]) => markShape(px, py, group, raw)).join('');
    }).join('')}
  </g>`;
}

// Cell coordinates are local to the membrane centre. The nucleus is offset
// away from the granule-rich face of the effector cell.
function lymphocyte(color, kind) {
  const tumor = kind === 'tumor';
  const outline = tumor
    ? 'M-35-19Q-30-35-17-32C-6-33 0-43 13-36S24-30 28-21Q43-9 36 7C40 26 26 25 20 34Q6 42-5 35C-15 38-21 31-28 29Q-42 23-36 10Z'
    : 'M-36-6C-36-24-20-37-6-36S9-40 23-30C37-20 34-12 36-3S36 14 30 20C24 34 10 34 1 36S-20 34-26 26Q-38 15-36-6Z';
  const nucleus = 'M-20-4C-22-14-11-24 0-23S21-14 17-4C13 4 24 10 13 19S-7 23-15 15Q-22 8-20-4Z';
  let s = path(outline, '#fff', color, 2.2) +
    `<g transform="scale(.935)">${path(outline, color + '26', color, 1)}</g>`;
  s += groupAt(tumor ? 5 : -6, 0, path(nucleus, '#D2CFEB', '#655F92', 1.2) +
    path('M-19-6Q-16-22 1-22Q-9-18-9-13Q-10-9-19-6M-17 11Q-6 13-4 18L6 21Q-10 24-17 11M12-16Q21-10 15-2L11-6Z', '#A29DC9') +
    [[-6,-7,4],[8,8,3.2],[-9,6,2],[-2,12,1.7],[6,-11,2.4],[4,-2,1.6],[-14,-2,1.6]]
      .map(([x,y,r]) => svgCircle(x,y,r,'#8078AEAA')).join(''), kind === 'memory' ? 1.18 : 1);
  for (const [x,y,a] of [[-25,-16,-45],[1,28,-5],[4,-29,14],[-27,12,67]]) {
    s += `<g transform="translate(${x} ${y}) rotate(${a})">${rect(-5,-2,10,4,'#FFF2CF',2,'#BC8237',0.8)}
      ${svgLine('M-3 1l1-2 2 2 2-2 1 2','#BC8237',0.8)}</g>`;
  }
  if (kind === 'effector') {
    s += [[15,-19,4],[23,-11,5],[17,-3,3],[26,3,4.5],[17,8,4],[20,18,4.6],[10,23,2.8]]
      .map(([x,y,r]) => svgCircle(x,y,r,'#FCDFB7','#B96333',0.9) + svgCircle(x+0.6,y+0.4,r*0.54,'#BF5421')).join('');
  } else {
    s += repeat(kind === 'exhausted' ? 13 : 7, i =>
      `<g transform="rotate(${i * (kind === 'exhausted' ? 27.7 : 51.4)})">${svgLine('M0-34v-7m-3-3 3 3 3-3', i % 2 ? color : '#845496', 1.9)}
        ${i % 2 ? svgCircle(0,-43,2.5,color) : ''}</g>`);
  }
  return s;
}

function drawCellSchematic(x, y, scale, raw) {
  const a = raw ? RAW[0] : blue, b = raw ? RAW[1] : orange;
  const adhesion = repeat(2, i => groupAt(0, i ? 178 : 124,
    svgLine('M143 0h69', slate, 2) +
    path('M144-2L160-8Q169-8 172-2L162 5Z', a) +
    rect(144,1,23,5,a,2) + repeat(4, j => rect(172 + j*9,-3,8,6,'#FFF0DA',3,b,1.3))));
  const synapse = svgLine('M139 146h79M140 155h75', slate, 1.8) +
    repeat(2, i => groupAt(0, 146 + i * 10,rect(143,-4,13,8,a,3) + rect(157,-4,13,8,a,3) +
      rect(177,-4,14,8,b,3) + rect(192,-4,16,8,b,3))) +
    rect(171,143,5,16,'#723E8E',2) + svgLine('M145 166Q170 170 186 160',teal,3.5) +
    rect(162,162,16,6,teal,3);
  return groupAt(x,y,groupAt(82,151,lymphocyte(a,'effector'),1.75) +
    groupAt(271,151,lymphocyte(b,'tumor'),1.72) + adhesion + synapse +
    svgLine('M174 119V84M173 170V218',slate,1,'2 2') +
    label(82,43,'Effector T cell',15,ink,'middle') + label(268,43,'Tumor target',15,ink,'middle') +
    label(174,77,'LFA-1 · ICAM-1',13,slate,'middle') +
    label(174,230,'TCR · pMHC · CD8',13,slate,'middle'),scale);
}

function renderUpgradePlate(raw) {
  const badge = (letter, x) =>
    svgText(x, raw ? 30 + (x % 5) * 3 : 28, raw ? `(${letter.toUpperCase()})` : letter, raw ? 18 : 15, 'start', '#171614', '800');
  return badge('a', 18) + badge('b', 338) + badge('c', 666) +
    (raw ? '<rect x="24" y="54" width="292" height="197" fill="#E0DFDA" stroke="#555" stroke-width="3.5"/>' : '') +
    drawCellSchematic(18, 42, 0.86, raw) +
    svgCircle(54, 276, 4.6, raw ? RAW[0] : OKABE.blue) + svgText(66, 280, 'Control', raw ? 10.5 : 13, 'start', '#171614', '600') +
    markShape(158, 276, 1, raw) + svgText(170, 280, 'Perturbed', raw ? 10.5 : 13, 'start', '#171614', '600') +
    drawUpgradePlot(392, 'TP53', raw) +
    drawUpgradePlot(720, 'Trp53', raw);
}

$('#after').innerHTML = renderUpgradePlate(false);
$('#before').innerHTML = renderUpgradePlate(true);

const compareBox = $('#compare-box');
const slider = $('#compare-slider');
const setSplit = pct => {
  const clamped = Math.max(0, Math.min(100, pct));
  slider.value = clamped;
  compareBox.style.setProperty('--split', `${clamped}%`);
};
slider.oninput = () => setSplit(Number(slider.value));
let draggingCompare = false;
slider.onpointerdown = e => {
  draggingCompare = true;
  const box = compareBox.getBoundingClientRect();
  setSplit(((e.clientX - box.left) / box.width) * 100);
};
slider.onpointermove = e => {
  if (!draggingCompare) return;
  const box = compareBox.getBoundingClientRect();
  setSplit(((e.clientX - box.left) / box.width) * 100);
};
slider.onpointerup = slider.onpointercancel = () => { draggingCompare = false; };

/* =========================================================================
   SECTION 3: CNS Fusion Plate Deck (All 3 Real V4 Fusion Templates)
   ========================================================================= */
function arrow(x, y, length = 24, color = slate) {
  return svgLine(`M${x} ${y}v${length - 6}`,color,1.5) +
    path(`M${x-4} ${y+length-7}l4 7 4-7Z`,color);
}

function drawStates(raw) {
  const details = [
    ['Effector', 'GZMB⁺   PRF1⁺', 'High basal lysis', 'effector'],
    ['Stem-like memory', 'TCF1⁺   CCR7⁺', 'Intermediate basal lysis', 'memory'],
    ['Terminally exhausted', 'TOX⁺   PD-1ʰⁱ   TIM-3⁺', 'Low basal lysis', 'exhausted'],
  ];
  return details.map(([name, markers, basal, type], i) => {
    const c = raw ? RAW[i] : states[i].color;
    return groupAt(0, 115 + i * 115,
      groupAt(78, 0, lymphocyte(c, type), 1.03) +
      label(149,-23,name,16) +
      rect(148,-12,i === 2 ? 165 : 123,25,c+'14',4) +
      label(157,5,markers,13.5,raw ? c : ['#006B51','#005788','#A04600'][i]) +
      label(149,34,basal,13,slate,'start',500) +
      (i < 2 ? svgLine('M149 57H353','#DFE5E9') +
        svgLine('M72 47Q68 55 75 63',slate,1.2) + path('M70 64l8 3-1-8Z',slate) : ''));
  }).join('');
}

// Vector vignettes for the four icons credited in the screen document.
function screenIcons(raw) {
  const dna = raw ? RAW[0] : '#316D9C', guide = raw ? RAW[1] : '#B74D12';
  const cas = path('M-40-4Q-53-18-33-26Q-28-39-9-34Q7-42 14-28Q37-33 38-16L32-4Q7 8-40-4Z','#B8DFE4','#347485',1.5) +
    path('M-36 4Q-45 15-30 23Q-24 37-7 31Q5 39 15 27Q36 31 39 15L35 1Z','#D1D4F2','#60669D',1.5) +
    svgLine('M-54 4H54M-54-5H-36C-23-5-25-17-9-17S15-5 26-5H54',dna,2.5) +
    repeat(2,i => repeat(6,j => svgLine(`M${(i ? 31 : -52) + j*4} -5v9`,dna,1.3))) +
    repeat(20,i => svgLine(`M${-25+i*2.5} -4v8`,'#925743',1)) +
    svgLine('M-25-4H20Q30-4 25-16V-31C25-40 16-40 16-31V-21Q16-15 10-19V-27C10-34 3-34 3-27V-19',guide,2.6) +
    svgLine('M16-23h9m-9-4h9m-9-4h9',guide,1.2) +
    rect(26,-6,11,11,'#F2CC4DAA',1,'#896E1F') + rect(17,9,29,14,'#FFF4CB',3) + label(31.5,19.6,'NGG',10,'#74561C','middle') +
    label(-15,22,'Cas9',11,'#474F82','middle');
  const vector = svgCircle(0,0,29,'#E3F4F1','#357F80',1.8) +
    svgCircle(0,0,25,'#F5FCFA','#357F80',1) +
    repeat(15,i => `<g transform="rotate(${i*24})">${svgLine('M0-27v-8',dna,1.6)}${rect(-3,-37,6,4,dna,2)}</g>`) +
    path('M-17-10L-5-20 14-14 19 5 6 19-13 14-18 3Z','#C8C9E7','#5E6091',1.4) +
    svgLine('M-17-10L-1-13 14-14 12 7 6 19M-13 14L-10 6-17-10M12 7L-10 6','#8787B6') +
    repeat(2,i => svgLine(`M-11 ${i*6-5}q3-6 7 0t7 0t7 0`,guide,1.9));
  const flask = `<g transform="rotate(-12)">${path('M-42-16H13L28-6H42V9H28L15 24H-42Q-47 24-47 19V-10Q-47-16-42-16Z','#EFF9FA','#47788A',1.8)}
    ${path('M-43-1Q-26 3-8 7T23 13L14 21H-43Z','#F6C4B0','#C3745B')}
    ${rect(38,-10,15,22,dna,2)}${repeat(4,i => svgLine(`M${40+i*3} -8v18`,'#A3CEE3',1.2))}
    ${repeat(8,i => groupAt(-37+i*7,15+(i%3)*1.3,svgCircle(0,0,3.2,'#fff','#966578')+svgCircle(0,0,1.7,'#966578')))}
    ${svgLine('M-40-10H8M-40-6h8','#A4CAD5',2)}</g>`;
  const reads = repeat(5,i => groupAt(-45 + [4,11,0,9,3][i],-31+i*7,
    rect(0,0,77,4.5,'#C4D6E3',1) + rect(9,0,15,4.5,dna) + rect(36,0,9,4.5,guide) + rect(51,0,4,4.5,teal))) +
    [4,8,16,25,20,14,8,11,17,9,6,4,2].map((h,i) => rect(-44+i*7,32-h,5,h,i===3||i===8?guide:dna)).join('') +
    svgLine('M-46 34H47',ink);
  return [cas, vector, flask, reads];
}

function drawScreen(raw) {
  const steps = [
    ['sgRNA library','76,000 guides · 4 per gene'],
    ['Lentiviral transduction','MOI 0.3 · 500× coverage'],
    ['Phenotypic selection','CTL / IFN-γ · 14 days'],
    ['NGS readout','MAGeCK MLE · BH FDR'],
  ];
  return screenIcons(raw).map((icon, i) => groupAt(0,107 + 88*i,
    groupAt(79,0,icon,0.94) + rect(145,-21,25,20,raw?'#555':'#263F54',3) +
    `<text x="157.5" y="-7" font-family="monospace" font-size="12" text-anchor="middle" fill="white">0${i+1}</text>` +
    label(179,-6,steps[i][0],15) + label(145,18,steps[i][1],13,slate,'start',500) +
    (i < 3 ? arrow(157,27,30) + svgLine('M177 44H353','#DFE5E9') : ''))).join('');
}

function drawGates(raw) {
  const colors = raw ? RAW : [blue,teal,'#A24E78'];
  let s = label(190,87,'Tumor / tissue microenvironment',13,slate,'middle') +
    rect(20,191,340,201,'#F1F7FA',6) +
    repeat(34,i => groupAt(25+i*10,189,
      svgLine('M-2-10q-2 3 0 5t0 4M2-10q-2 3 0 5t0 4M-2 10q2-3 0-5t0-4M2 10q2-3 0-5t0-4','#80A1AE',1.3) +
      svgCircle(0,-13,4,'#B1D6DD','#557E8C') + svgCircle(0,13,4,'#B1D6DD','#557E8C'))) +
    svgLine('M221 103V379','#B2C3CE',1,'3 4');
  ['Ag A','Ag B','Self-Ag'].forEach((antigen,i) => {
    const c = colors[i];
    s += groupAt([69,168,289][i],0,label(0,112,antigen,13,ink,'middle') +
      path(['M-10 125Q-10 116 0 119Q12 115 10 126L0 136Z','M-11 120H11V130L0 136-11 130Z','M-11 125L0 117 11 125 0 137Z'][i],c+'49',c,1.6) +
      svgLine('M0 221V151L-13 134M0 151L13 134',c,4) +
      repeat(2,j => `<g transform="translate(${j?11:-11} 136) rotate(${j?36:-36})">${rect(-4,-9,8,18,'white',4,c,2)}</g>`) +
      rect(-5,170,10,38,c,4) + rect(-7,211,14,18,c,5) +
      (i===1 ? svgLine('M0 227v13',c,3) + repeat(3,j=>svgCircle(0,231+j*5,2,c)) : ''));
  });
  const gate = (x, text, c) => rect(x-27,264,54,24,c,12) + label(x,281,text,13,'white','middle',700);
  return s + label(25,164,'Prime',11.5,slate) + label(179,164,'CAR',11.5,slate) +
    label(300,164,'iCAR',11.5,slate) + label(153,222,'CD3ζ',11.5,slate,'end') + label(153,238,'ITAM',11.5,slate,'end') +
    label(303,223,'PD-1',11.5,slate) +
    svgLine('M69 229V245Q69 251 76 251H161Q168 251 168 242M119 251V264M289 229V264',slate,1.7) +
    label(300,249,'ITIM',11.5,slate) + gate(119,'AND','#006E63') + gate(289,'NOT','#903760') +
    arrow(119,289,23) + svgLine('M289 288V308M280 308H298','#903760',2.4) +
    label(119,330,'Ag A⁺ B⁺ tumor',14,ink,'middle') + label(289,330,'Self⁺ tissue',14,ink,'middle') +
    label(119,354,'Selective lysis',15,'#006E63','middle') + label(289,354,'Spared',15,'#903760','middle') +
    label(190,411,'Engineered T-cell cytoplasm',13,slate,'middle');
}

// Pointwise 95% confidence interval for the fitted OLS mean. The only
// sample sizes here are 18 and 54 (Student t with 16 and 52 df).
function regression(points, x, y, color, raw) {
  const n = points.length;
  const mean = j => points.reduce((s,p) => s + p[j], 0) / n;
  const mx = mean(0), my = mean(1);
  const ss = points.reduce((s,[u]) => s + (u-mx)**2, 0);
  const slope = points.reduce((s,[u,v]) => s + (u-mx)*(v-my), 0) / ss;
  const fit = u => my + slope*(u-mx);
  const variance = points.reduce((s,[u,v]) => s + (v-fit(u))**2, 0) / (n-2);
  const margin = u => (n === 18 ? 2.11991 : 2.00665) * Math.sqrt(variance*(1/n + (u-mx)**2/ss));
  const xs = points.map(p => p[0]), lo = Math.min(...xs), hi = Math.max(...xs);
  const grid = Array.from({ length: 41 }, (_,i) => lo + (hi-lo)*i/40);
  const band = grid.map(u => [x(u),y(fit(u)+margin(u))])
    .concat(grid.reverse().map(u => [x(u),y(fit(u)-margin(u))]));
  return (raw ? '' : path('M'+band.join('L')+'Z',color+'28')) +
    svgLine(`M${x(lo)} ${y(fit(lo))}L${x(hi)} ${y(fit(hi))}`,color,2.4);
}

function scatter(raw, stratified) {
  const { x,y,out } = axes({ raw, xRange:[0,9], yRange:[0,10], top:82, bottom:348,
    xt:raw ? [0,1,2,3,4,5,6,7,8,9] : [0,2,4,6,8], yt:[0,2,4,6,8,10], size:raw ? 10 : 12.5,
    xTitle:'Activation stress score (a.u.)', yTitle:'Cytolytic potency index (a.u.)' });
  const data = stratified ? states : [{ color:blue, points:states.flatMap(s => s.points) }];
  let s = out;
  data.forEach(({ color, points }, i) => {
    const c = raw ? RAW[i] : color;
    s += regression(points,x,y,c,raw) +
      points.map(([u,v]) => point(x(u),y(v),c+'D0',raw ? 0 : i,4.8)).join('');
  });
  if (!stratified) {
    // Two-sided Pearson test on the 54 source pairs as stored.
    s += rect(212,95,140,54,'#EDF5FA',5) +
      label(282,117,'r = −0.64',16,'#005587','middle') +
      label(282,137,'p = 1.88 × 10⁻⁷',13,slate,'middle',500);
  } else {
    const positions = [[78,116],[199,159],[205,310]];
    states.forEach(({name},i) => {
      const [tx,ty] = positions[i];
      s += label(tx,ty,`${name}  r = +${['0.78','0.81','0.74'][i]}`,13,
        raw ? ink : ['#006B51','#005887','#A04600'][i]);
    });
  }
  return s + label(204,416,stratified ? 'All three within-state slopes are positive' :
    'The pooled slope is negative',13,slate,'middle');
}

function errorBar(x, top, bottom, c, cap = 5) {
  return svgLine(`M${x} ${top}V${bottom}M${x-cap} ${top}h${cap*2}M${x-cap} ${bottom}h${cap*2}`, c, 1.45);
}

function validationChart(raw) {
  const { x,y,out } = axes({ raw, left:55, right:361, top:78, bottom:332,
    xRange:[0.4,5.6], yRange:[0,130], xt:[], yt:raw ? [0,10,20,30,40,50,60,70,80,90,100] : [0,25,50,75,100],
    size:raw ? 10 : 12.5, yTitle:'Relative survival (%)' });
  let s = out + svgLine(`M55 ${y(50)}H361`,'#738693',1.1,'4 3');
  validation.forEach(({ name, values, color, low, high }, i) => {
    const cx = x(i+1), c = raw ? RAW[i%2] : color;
    const avg = values.reduce((a,b) => a+b,0)/values.length;
    s += rect(cx-20,y(avg),40,y(0)-y(avg),c+(raw?'A0':'29'),0,c,1.5) +
      values.map((v,j) => point(cx + [-18,10,-10,4,18,-4][j], y(v), c, 0, 3.6)).join('') +
      errorBar(cx,y(high),y(low),ink,3.6);
    const text = raw || i===0 ? name : `sg<tspan font-style="italic">${name.slice(2)}</tspan>`;
    s += `<g transform="translate(${cx+7} 348) rotate(-41)">${label(0,0,text,12.5,ink,'end',500)}</g>`;
    if (i && !raw) {
      // Four two-sided Welch tests vs sgNTC, Bonferroni-adjusted p < 0.0001.
      const level = y([0,63,76,105,119][i]);
      s += svgLine(`M${x(1)} ${level+5}v-5H${cx}v5`,ink,1.1) +
        label((cx+x(1))/2,level-2,'****',15,ink,'middle');
    }
  });
  return s + (raw ? '' : label(195,413,'**** p < 0.0001 vs sgNTC · Welch, Bonferroni',12.5,slate,'middle'));
}

function kmChart(raw) {
  const days = [0,20,40,60,80];
  const { x,y,out } = axes({ raw, left:88, right:356, top:108, bottom:278, xOffset:39,
    xRange:[0,90], yRange:[0,105], xt:raw ? [...days,90] : days, yt:[0,25,50,75,100],
    size:raw ? 10 : 12, xTitle:'Days after CAR-T infusion', yTitle:'Survival (%)' });
  // Keep the conventional arm distinct from vehicle in the color simulation.
  const arms = survival.map((arm, i) => ({
    ...arm,
    color: raw ? RAW[i] : arm.color,
    dash: !raw && i === 1 ? '6 2' : '',
    median: arm.points.find(p => p[1] <= 50)?.[0],
  })).reverse();
  const step = (pts,j) => pts.map((p,i) => i ? `H${x(p[0])}V${y(p[j])}` : `M${x(p[0])} ${y(p[j])}`).join('');
  let s = out + rect(16,61,348,39,raw?'#DDD':'white',3,'#CED8DE');
  arms.forEach(({ name, color, points, dash, median }, i) => {
    const start = [23, 155, 273][i];
    s += svgLine(`M${start} 73h15`, color, 2.6, dash) + label(start+19, 77, name, 12);
    s += label(start+19, 93, median ? `Median ${median} d` : 'Median not reached', 11, slate, 'start', 500);
    if (!raw) {
      const lower = points.slice().reverse().map(p => `V${y(p[2])}H${x(p[0])}`).join('');
      s += path(step(points,3)+lower+'Z',color+'22');
    }
  });
  s += svgLine(`M88 ${y(50)}H356`,'#768792',1,'4 4');
  for (const { points, color, dash, median } of arms.slice().reverse()) {
    if (median) s += svgLine(`M${x(median)} ${y(50)}V278`,color,1.2,'4 3');
    s += svgLine(step(points,1), color, raw ? 3 : 2.3, dash);
    for (const [day,pct,,,censored] of points) {
      if (censored) s += svgLine(`M${x(day)} ${y(pct)-5}v10`,color,2.2);
    }
  }
  if (raw) return s;
  // _build_cart_km_dataset in gen_v4_fusion_templates.py gives one removal
  // per time before day 90. Eight logic-arm censors coincide at day 90.
  s += label(13,343,'No. at risk',12.5) + label(356,343,'Log-rank p < 0.0001',12.5,slate,'end') +
    svgLine('M13 349H361','#D9E0E4');
  arms.forEach(({name,color,points},i) => {
    const row = 368+i*22;
    s += svgLine(`M11 ${row-4}h9`,color,2.7) + label(25,row,name.split(' ')[0],11.5);
    for (const day of days) {
      const n = 12 - points.slice(1).filter(p => p[0]<day).length;
      s += svgText(x(day),row,n,12.5);
    }
  });
  return s;
}

// Cubic Hermite segments with harmonic-mean slopes preserve the direction
// of the measured series without overshoot. The x coordinates are log10 E:T.
function smooth(points) {
  const slopes = points.slice(1).map(([x,y],i) => (y-points[i][1])/(x-points[i][0]));
  const tangent = i => {
    const a = slopes[i-1], b = slopes[i];
    if (i===0) return b;
    if (i===slopes.length) return a;
    return a*b <= 0 ? 0 : 2*a*b/(a+b);
  };
  return points.map(([x,y],i) => {
    if (!i) return `M${x} ${y}`;
    const [u,v] = points[i-1], dx = (x-u)/3;
    return `C${u+dx} ${v+dx*tangent(i-1)} ${x-dx} ${y-dx*tangent(i)} ${x} ${y}`;
  }).join('');
}

function doseChart(raw) {
  const { x,y,out } = axes({ raw, left:58, right:359, top:79, bottom:303,
    xRange:[-1.2,1.2], yRange:[0,105], xt:lysis[0].points.map(p => p[0]), yt:[0,25,50,75,100],
    formatX:v => String(+(10**v).toFixed(2)), xTitle:'Effector : target ratio (log scale)', yTitle:'Specific tumor lysis (%)', size:raw?10:12 });
  let s = out + svgLine(`M58 ${y(50)}H359`,'#8295a2',1,'4 4');
  lysis.forEach(({name,color,points},i) => {
    const c = raw ? RAW[i] : color;
    const coords = j => points.map(p => [x(p[0]),y(p[j])]);
    if (!raw) s += path(smooth(coords(3)) + smooth(coords(2).reverse()).replace('M','L') + 'Z', c+'2B');
    s += svgLine(smooth(coords(1)),c,raw?3:2.1);
    for (const [u,v,low,high] of points) {
      s += errorBar(x(u),y(high),y(low),c,4) + point(x(u),y(v),c,raw ? 0 : i,4.3);
    }
    const row = 370 + 21*i;
    s += svgLine(`M70 ${row-4}h25`,c,1.8) + point(82,row-4,c,raw?0:i,4.3) + label(104,row,name,12.5);
  });
  return s + label(74,122,'EC₅₀ = 0.48:1',13,'#005887') +
    svgLine(`M125 130L${x(Math.log10(0.48))} ${y(49.5)-13}`,blue,1.2);
}

const studies = {
  nature: {
    title: 'Simpson’s paradox in CD8⁺ T cells · Nature 183 × 118 mm',
    scoreBefore: 'RAW DRAFT: 42 / 100 BLOCKED (3E · 5W)',
    templateId: 'v4_fusion_simpson_cell_subtypes',
    descriptions: [
      'Effector, stem-like memory and exhausted cells have high, intermediate and low basal lysis.',
      'Activation stress and cytolytic potency have a negative pooled correlation of −0.64.',
      'Within states the correlations reverse to +0.78, +0.81 and +0.74, respectively.',
    ],
    panels: [
      ['CD8⁺ T-cell states', 'Phenotype and basal cytolytic activity', drawStates],
      ['Pooled CD8⁺ cohort', '54 samples · Linear fit and 95% CI', raw => scatter(raw,false)],
      ['Stratified by subtype', '18 per state · Linear fits and 95% CIs', raw => scatter(raw,true)],
    ],
  },
  cell: {
    title: 'Genome-wide CRISPR knockout screen · Cell 174 × 124 mm',
    scoreBefore: 'RAW DRAFT: 39 / 100 BLOCKED (4E · 6W)',
    templateId: 'v4_fusion_crispr_screen_volcano',
    descriptions: [
      'Guide library, transduction, phenotypic selection and sequencing.',
      '14 sensitizer and 14 resistance hits. TP53 and CDKN2A are depleted. IFNGR1, JAK1 and B2M are enriched.',
      'Mean survival is 50% for control, 22.4% for TP53, 28% for CDKN2A, 89.5% for IFNGR1 and 82% for JAK1.',
    ],
    panels: [
      ['Pooled CRISPR screen', 'Cas9⁺ tumor cells · Guide abundance', drawScreen],
      ['Genome-wide perturbation hits', '212 genes · BH FDR < 0.05 and |log₂FC| > 1', raw => volcano(raw)],
      ['Targeted knockout survival', '6 replicates per sgRNA · Mean ± SD', validationChart],
    ],
  },
  science: {
    title: 'Logic-gated CAR-T survival and cytotoxicity · Nature 2-col 183 × 122 mm',
    scoreBefore: 'RAW DRAFT: 44 / 100 BLOCKED (2E · 5W)',
    templateId: 'v4_fusion_cart_survival_km',
    descriptions: [
      'Dual recognition activates lysis. The inhibitory receptor spares self-positive tissue.',
      'Median survival was 24 days for vehicle, 46 days for conventional CAR-T and unreached at day 90 for logic CAR-T.',
      'Logic CAR-T on dual-positive targets has an EC50 of 0.48 to 1. Lysis of self-positive targets stays below 9%.',
    ],
    panels: [
      ['Logic-gated CAR-T cell', 'Dual recognition and self-antigen inhibition', drawGates],
      ['Xenograft overall survival', '12 mice per arm · 95% CI · + censored', kmChart],
      ['Specific tumor lysis', '4 donors · Mean ± SD', doseChart],
    ],
  },
};

function renderPanel(svg, [title, subtitle, draw], i, raw) {
  const letter = 'ABC'[i];
  const badge = raw ? `(${letter})` : currentStudy === 'nature' ? letter.toLowerCase() : letter;
  const caption = raw ? subtitle.split(' · ')[0] : subtitle;
  const content = draw(raw);
  svg.innerHTML = label(15,raw ? [26,35,30][i] : 30,badge,raw ? 17 : 23,ink,'start',800) +
    label(51,30,title,raw ? 15 : 17,ink,'start',700) +
    label(51,51,caption,raw ? 11 : 13,slate,'start',500) +
    (raw && i===0 ? rect(7,61,366,362,'#E5E5E5',0,'#555',2.5) : '') + content;
  svg.setAttribute('aria-label', `${badge}. ${title}. ${caption}. ${studies[currentStudy].descriptions[i]}`);
}

let currentStudy = 'nature';
let showRawStudy = false;

function renderStudy() {
  const s = studies[currentStudy];
  $('#study').textContent = s.title;
  $('#panels').classList.toggle('raw', showRawStudy);
  document.querySelectorAll('#panels svg').forEach((svg, i) => renderPanel(svg, s.panels[i], i, showRawStudy));
  const scoreEl = $('#score');
  scoreEl.textContent = showRawStudy ? s.scoreBefore : 'FIGSMITH AUDIT: 100 / 100 PASS (0E · 0W)';
  scoreEl.classList.toggle('tag-bad', showRawStudy);
  scoreEl.classList.toggle('tag-ok', !showRawStudy);
  $('#open').href = `../?template=${s.templateId}`;
  $('#template-file').href = `../templates/v4_fusion/${s.templateId}.figsmith`;
}

wireTabs('#journals', id => {
  currentStudy = id;
  renderStudy();
});

wireToggleGroup('#revision', idx => {
  showRawStudy = idx === 0;
  renderStudy();
});

$('#cb-sim').onclick = () => {
  const active = $('#panels').classList.toggle('cb-sim');
  $('#cb-sim').setAttribute('aria-pressed', String(active));
};

/* =========================================================================
   SECTION 4: Agent Skills Installer & Category Filters
   ========================================================================= */
const commands = {
  codex: [
    'npx skills@latest add jameshyojaelee/FigSmith',
    'Installs all 9 FigSmith skills into Codex so your coding agent can build, audit, and upgrade publication plates.',
  ],
  claude: [
    'npx skills@latest add jameshyojaelee/FigSmith',
    'Registers all 9 skills from .claude-plugin/plugin.json and .claude-plugin/marketplace.json for Claude Code.',
  ],
  opencode: [
    'npx skills@latest add jameshyojaelee/FigSmith',
    'Discovers and installs all 9 SKILL.md modules for OpenCode workspaces.',
  ],
  cli: [
    'figsmith render figures/ --format pdf,svg,png --strict-audit',
    'Compile .figsmith figures deterministically in CI, Quarto, or Typst manuscripts — failing the build (exit 4) on any Reviewer #2 error or warning.',
  ],
};

wireTabs('#agents', id => {
  const [cmd, note] = commands[id];
  $('#command').textContent = cmd;
  $('#instruction').textContent = note;
  $('#copy').textContent = 'Copy';
});

let copyTimer;
$('#copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText($('#command').textContent);
    $('#copy').textContent = 'Copied';
  } catch {
    $('#copy').textContent = 'Copy failed';
  }
  clearTimeout(copyTimer);
  copyTimer = setTimeout(() => { $('#copy').textContent = 'Copy'; }, 1800);
};

wireToggleGroup('.filters', (_idx, btn) => {
  const cat = btn.textContent;
  document.querySelectorAll('#skills li').forEach(li => {
    li.hidden = cat !== 'All' && li.dataset.category !== cat;
  });
});

/* =========================================================================
   Initial Render
   ========================================================================= */
syncReviewer2();

/* =========================================================================
   Additive Enhancements: Scroll Progress Rail, Gliding Seg-Group Thumbs,
   Video & Feature Animation Reel Theater, and Validation Proof Lightbox
   ========================================================================= */
(function initShowcaseEnhancements() {
  const reduced = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* 1. Gliding thumb on .seg-group controls */
  document.querySelectorAll('.seg-group').forEach(group => {
    if (group.querySelector(':scope > .seg-thumb')) return;
    const thumb = document.createElement('span');
    thumb.className = 'seg-thumb';
    thumb.setAttribute('aria-hidden', 'true');
    group.prepend(thumb);
    group.classList.add('has-thumb');
    let placed = false;
    function place(glide) {
      const on = group.querySelector('button[aria-pressed="true"], button[aria-selected="true"]');
      if (!on || !on.offsetWidth) {
        placed = false;
        thumb.style.opacity = '0';
        return;
      }
      thumb.classList.toggle('glide', glide && placed && !reduced());
      thumb.style.width = `${on.offsetWidth}px`;
      thumb.style.height = `${on.offsetHeight}px`;
      thumb.style.transform = `translate(${on.offsetLeft}px, ${on.offsetTop}px)`;
      thumb.style.opacity = '1';
      placed = true;
    }
    new MutationObserver(() => place(true)).observe(group, {
      attributes: true,
      subtree: true,
      attributeFilter: ['aria-pressed', 'aria-selected'],
    });
    const ro = new ResizeObserver(() => place(false));
    ro.observe(group);
    group.querySelectorAll('button').forEach(b => ro.observe(b));
    place(false);
  });

  /* 2. Topbar scroll progress rail & current section indicator */
  const rail = $('.progress-rail');
  const navAnchors = [...document.querySelectorAll('.nav-links a[href^="#"]')];
  const targets = navAnchors
    .map(a => ({ link: a, el: document.getElementById(a.hash.slice(1)) }))
    .filter(t => t.el);
  let queued = false;
  function updateRail() {
    queued = false;
    if (rail) {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const frac = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
      rail.style.transform = `scaleX(${frac})`;
    }
    const line = window.innerHeight * 0.35;
    let current = null;
    let best = -Infinity;
    targets.forEach(t => {
      const top = t.el.getBoundingClientRect().top;
      if (top <= line && top > best) { best = top; current = t.link; }
    });
    targets.forEach(t => {
      if (t.link === current) t.link.setAttribute('aria-current', 'location');
      else t.link.removeAttribute('aria-current');
    });
  }
  function queueRail() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(updateRail);
  }
  window.addEventListener('scroll', queueRail, { passive: true });
  window.addEventListener('resize', queueRail);
  updateRail();

  /* 3. Video & Feature Animation Reel Theater (accurate v0.4 counts) */
  // Poster text goes into SVG markup, so a raw & would make the image fail to load.
  const xmlText = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  function makePoster(title, sub) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><rect width="960" height="540" fill="#141311"/><rect x="44" y="44" width="872" height="452" rx="12" fill="#1c1a17" stroke="rgba(244,241,234,0.16)"/><rect x="44" y="44" width="872" height="4" fill="#de7454"/><text x="80" y="114" fill="#de7454" font-family="ui-monospace,Menlo,monospace" font-size="16" font-weight="700">FIGSMITH v0.4 · 76,934 WEB ICONS · 18 PRESETS · 38 MCP TOOLS</text><text x="80" y="210" fill="#f4f1ea" font-family="-apple-system,Inter,sans-serif" font-size="40" font-weight="700">${xmlText(title)}</text><text x="80" y="260" fill="#c2bcb2" font-family="-apple-system,Inter,sans-serif" font-size="22">${xmlText(sub)}</text></svg>`;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }

  const reels = [
    {
      id: 'walkthrough',
      kind: 'video',
      src: './media/figsmith-guide-walkthrough.mp4',
      thumb: './media/demo-bioprimitives-icons.webp',
      fallback: makePoster('Full Studio Walkthrough', '76,934 web icons · 18 journal presets · Reviewer #2 preflight'),
      title: 'Full Studio Walkthrough',
      short: 'End-to-end drafting, icons & preflight',
      desc: ' — Physical-mm journal plates, 76,934 deduplicated web icons, deterministic Reviewer #2 preflight, and Motion Studio.',
      meta: 'MP4 · 1280×720 · 19.6 s',
      guideHref: '../guide/#ch-quickstart',
    },
    {
      id: 'bioprimitives',
      kind: 'image',
      src: './media/demo-bioprimitives-icons.webp',
      thumb: './media/demo-bioprimitives-icons.webp',
      fallback: makePoster('Bio-Primitives & 76,934 Icons', 'Normal-offset bilayers, 130° B-DNA & RDKit chemistry'),
      title: 'Bio-Primitives & Icons',
      short: 'Bilayers, 130° B-DNA & 76,934 icons',
      desc: ' — Curvature-consistent bilayers, 130° major/minor-groove B-DNA, and instant search across 83,341 8-pack entries.',
      meta: 'WebP · 960×540 · Animated',
      guideHref: '../guide/#ch-bioprimitives',
    },
    {
      id: 'plates',
      kind: 'image',
      src: './media/demo-journal-plate-handoff.webp',
      thumb: './media/demo-journal-plate-handoff.webp',
      fallback: makePoster('Journal Plates & Handoff', '18 presets · BioSuite links · Illustrator named-layer SVG'),
      title: 'Journal Plates & Handoff',
      short: '18 presets, BioSuite & Illustrator SVG',
      desc: ' — Compose Nature, Science, Cell, and PLOS plates with live BioSuite links and clean Illustrator/Inkscape vector handoff.',
      meta: 'WebP · 960×540 · Animated',
      guideHref: '../guide/#ch-interop',
    },
    {
      id: 'reviewer',
      kind: 'image',
      src: './media/demo-reviewer2-autofix.webp',
      thumb: './media/demo-reviewer2-autofix.webp',
      fallback: makePoster('Reviewer #2 Preflight', 'FIG-001–FIG-015 deterministic audit & exit-4 CI gate'),
      title: 'Reviewer #2 Preflight',
      short: 'FIG-001–FIG-015, CVD & D4 integrity',
      desc: ' — Catch print font floors, low-DPI rasters, deuteranopia collisions, missing scale bars, and duplicate microscopy panels.',
      meta: 'WebP · 960×540 · Animated',
      guideHref: '../guide/#ch-reviewer',
    },
    {
      id: 'motion',
      kind: 'image',
      src: './media/demo-motion-studio-export.webp',
      thumb: './media/demo-motion-studio-export.webp',
      fallback: makePoster('Motion Studio & Video Abstracts', 'Declarative timelines · MP4, WebP, GIF & WebM'),
      title: 'Motion Studio Export',
      short: 'Declarative timelines & video abstracts',
      desc: ' — Animate static figures non-destructively using beats, spotlights, and camera pans for talks and journal video abstracts.',
      meta: 'WebP · 960×540 · Animated',
      guideHref: '../guide/#ch-motion',
    },
  ];

  const screen = $('#showcase-theater-screen');
  const railEl = $('#showcase-theater-rail');
  const titleEl = $('#showcase-theater-title');
  const descEl = $('#showcase-theater-desc');
  const metaEl = $('#showcase-theater-meta');
  const guideEl = $('#showcase-theater-guide');
  let activeShowcaseReelIdx = 0;

  function showReel(idx, forcePlay) {
    activeShowcaseReelIdx = idx;
    const item = reels[idx] || reels[0];
    if (!screen) return;
    screen.innerHTML = '';
    if (reduced() && !forcePlay) {
      const img = document.createElement('img');
      img.src = item.fallback;
      img.alt = item.title;
      const play = document.createElement('button');
      play.type = 'button';
      play.className = 'btn btn-primary';
      play.style.position = 'absolute';
      play.style.left = '16px';
      play.style.bottom = '16px';
      play.textContent = item.kind === 'video' ? 'Play video walkthrough' : 'Play animated clip';
      play.onclick = () => showReel(idx, true);
      screen.append(img, play);
    } else if (item.kind === 'video') {
      const v = document.createElement('video');
      v.controls = true;
      v.playsInline = true;
      v.muted = true;
      v.preload = 'metadata';
      v.poster = item.fallback;
      v.setAttribute('aria-label', item.title);
      const s = document.createElement('source');
      s.src = item.src;
      s.type = 'video/mp4';
      v.append(s);
      v.onerror = () => {
        screen.innerHTML = '';
        const img = document.createElement('img');
        img.src = item.fallback;
        img.alt = item.title;
        screen.append(img);
      };
      screen.append(v);
      if (forcePlay) {
        if (v.play) v.play().catch(() => {});
        v.focus({ preventScroll: true });
      }
    } else {
      const img = document.createElement('img');
      img.src = item.src;
      img.alt = item.title;
      img.onerror = () => { if (img.src !== item.fallback) img.src = item.fallback; };
      screen.append(img);
      if (forcePlay && railEl) {
        const activeBtn = railEl.querySelector(`.theater-item[data-reel-id="${item.id}"]`);
        if (activeBtn && activeBtn.focus) activeBtn.focus({ preventScroll: true });
      }
    }
    if (titleEl) titleEl.textContent = item.title;
    if (descEl) descEl.textContent = item.desc;
    if (metaEl) metaEl.textContent = item.meta;
    if (guideEl) guideEl.href = item.guideHref;
    if (railEl) {
      railEl.querySelectorAll('.theater-item').forEach((b, i) => {
        b.setAttribute('aria-pressed', String(i === idx));
      });
    }
  }

  if (railEl && screen) {
    reels.forEach((item, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'theater-item';
      btn.dataset.reelId = item.id;
      btn.setAttribute('aria-pressed', String(idx === 0));
      const img = document.createElement('img');
      img.src = reduced() ? item.fallback : item.thumb;
      img.alt = '';
      img.loading = 'lazy';
      img.onerror = () => { if (img.src !== item.fallback) img.src = item.fallback; };
      const copy = document.createElement('div');
      copy.innerHTML = `<strong>${item.title}</strong><span>${item.short}</span>`;
      btn.append(img, copy);
      btn.onclick = () => showReel(idx, false);
      railEl.append(btn);
    });
    showReel(0, false);
  }

  if (window.matchMedia) {
    const motionMql = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (motionMql.addEventListener) {
      motionMql.addEventListener('change', () => {
        if (reduced() && heroState.autoOrbit) {
          heroState.autoOrbit = false;
          cancelAnimationFrame(orbitRaf);
          const orbitBtn = $('#orbit-toggle');
          if (orbitBtn) orbitBtn.setAttribute('aria-pressed', 'false');
        }
        if (railEl) {
          railEl.querySelectorAll('.theater-item').forEach((btn, i) => {
            const item = reels[i];
            const tImg = btn.querySelector('img');
            if (item && tImg) tImg.src = reduced() ? item.fallback : item.thumb;
          });
        }
        if (screen) showReel(activeShowcaseReelIdx, false);
      });
    }
  }

  /* 4. Proof lightbox dialog */
  const dlg = $('#showcase-proof-dialog');
  const openBtn = $('#showcase-proof-open');
  const closeBtn = $('#showcase-proof-close');
  const zoomBtn = $('#showcase-proof-zoom');
  const proofImg = $('#showcase-proof-img');
  const syncZoomState = () => {
    if (zoomBtn && dlg) zoomBtn.setAttribute('aria-pressed', String(dlg.classList.contains('zoomed')));
  };
  if (proofImg) {
    proofImg.onerror = () => {
      if (proofImg.dataset.fallbackApplied) return;
      proofImg.dataset.fallbackApplied = '1';
      proofImg.src = makePoster('8-Track Public Data Validation Showcase', 'PubChem, Reactome, Wikimedia & PubMed verified outputs');
    };
  }
  if (openBtn && dlg) {
    openBtn.onclick = () => {
      dlg.classList.remove('zoomed');
      syncZoomState();
      if (dlg.showModal) dlg.showModal();
      else dlg.setAttribute('open', '');
    };
  }
  if (closeBtn && dlg) {
    closeBtn.onclick = () => {
      if (dlg.close) dlg.close();
      else dlg.removeAttribute('open');
    };
  }
  if (zoomBtn && dlg) {
    zoomBtn.onclick = () => {
      dlg.classList.toggle('zoomed');
      syncZoomState();
    };
  }
  if (proofImg && dlg) {
    proofImg.onclick = () => {
      dlg.classList.toggle('zoomed');
      syncZoomState();
    };
  }
  if (dlg) dlg.onclick = e => { if (e.target === dlg && dlg.close) dlg.close(); };
})();
