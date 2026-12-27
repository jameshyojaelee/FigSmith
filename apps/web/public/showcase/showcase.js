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
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  syncThemeButton();
  try { localStorage.setItem('figsmith:theme', root.dataset.theme); } catch {}
};

function setMenuOpen(open) {
  $('#links').classList.toggle('open', open);
  $('#menu').setAttribute('aria-expanded', String(open));
}
$('#menu').onclick = () => setMenuOpen(!$('#links').classList.contains('open'));
$('#links').onclick = () => setMenuOpen(false);
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && $('#links').classList.contains('open')) {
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
const RAW = ['#E60000', '#00AA00', '#CC00CC'];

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
  selectedHit: 4,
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
const volcanoGenes = [
  // Resistance / Enriched hits (positive log2FC)
  { gene: 'TP53', fc: 3.15, fdr: 6.4, cls: 'up' },
  { gene: 'B2M', fc: 2.78, fdr: 5.8, cls: 'up' },
  { gene: 'JAK1', fc: 2.42, fdr: 5.1, cls: 'up' },
  { gene: 'IFNAR1', fc: 2.08, fdr: 4.3, cls: 'up' },
  { gene: 'CD19', fc: 3.42, fdr: 7.1, cls: 'up' },
  { gene: 'PTEN', fc: 1.84, fdr: 3.7, cls: 'up' },
  { gene: 'STAT1', fc: 1.56, fdr: 3.1, cls: 'up' },
  { gene: 'TAP1', fc: 1.42, fdr: 2.6, cls: 'up' },
  // Sensitizer / Depleted hits (negative log2FC)
  { gene: 'BCL2', fc: -2.92, fdr: 6.1, cls: 'down' },
  { gene: 'MCL1', fc: -2.54, fdr: 5.4, cls: 'down' },
  { gene: 'CFLAR', fc: -2.18, fdr: 4.6, cls: 'down' },
  { gene: 'TRAF2', fc: -1.86, fdr: 3.9, cls: 'down' },
  { gene: 'BIRC2', fc: -1.62, fdr: 3.3, cls: 'down' },
  { gene: 'XIAP', fc: -1.35, fdr: 2.5, cls: 'down' },
  // Background genes (34 non-significant points)
  ...Array.from({ length: 34 }, (_, i) => {
    const fc = -2.2 + ((i * 73) % 100) / 100 * 4.4;
    const fdr = 0.25 + ((i * 37) % 100) / 100 * (Math.abs(fc) > 1.2 ? 1.5 : 2.1);
    return { gene: `CTRL${i + 1}`, fc: Number(fc.toFixed(2)), fdr: Number(fdr.toFixed(2)), cls: 'ns' };
  }),
];

const VX = fc => 44 + ((fc + 4) / 8) * 278;
const VY = fdr => 222 - (fdr / 8) * 194;

function renderVolcano() {
  const stage = $('#volcano-stage');
  const brokenColor = heroState.rules.fig004;
  const brokenType = heroState.rules.fig001;
  const upCol = brokenColor ? '#E60000' : OKABE.orange;
  const downCol = brokenColor ? '#00AA00' : OKABE.blue;
  const nsCol = brokenColor ? '#D0D0D0' : '#B9B4AA';
  const axisFont = brokenType ? 6 : 10;

  let out = '';
  if (brokenColor) {
    // Raw noisy gray box when violation active
    out += '<rect x="44" y="28" width="278" height="194" fill="#EAEAEA" stroke="#666" stroke-width="2"/>';
    out += repeat(9, i => svgLine(`M${44 + i * 34.75} 28V222`, '#CCCCCC', 0.8));
    out += repeat(6, i => svgLine(`M44 ${28 + i * 32.3}H322`, '#CCCCCC', 0.8));
  }

  // Significance thresholds (|log2FC| >= 1, -log10 FDR >= 2)
  out += svgLine(`M44 ${VY(2).toFixed(1)}H322`, '#C9C4BA', 1, '4 3');
  out += svgLine(`M${VX(-1).toFixed(1)} 28V222M${VX(1).toFixed(1)} 28V222`, '#C9C4BA', 1, '4 3');

  // Axes
  out += svgLine('M44 28V222H322', '#171614', 1.1);
  [-4, -2, 0, 2, 4].forEach(t => {
    const x = VX(t);
    out += svgLine(`M${x.toFixed(1)} 222v4`, '#171614', 1);
    out += svgText(x.toFixed(1), 236, String(t), axisFont, 'middle', brokenColor ? '#A6A6A6' : '#33302B');
  });
  [0, 2, 4, 6, 8].forEach(t => {
    const y = VY(t);
    out += svgLine(`M40 ${y.toFixed(1)}h4`, '#171614', 1);
    out += svgText(35, (y + 3.5).toFixed(1), String(t), axisFont, 'end', brokenColor ? '#A6A6A6' : '#33302B');
  });
  out += svgText(183, 255, 'log₂ fold change (sgRNA enrichment)', brokenType ? 6.2 : 10.5, 'middle', '#171614', '600');
  out += `<g transform="translate(13 125) rotate(-90)">${svgText(0, 0, '−log₁₀(FDR)', brokenType ? 6.2 : 10.5, 'middle', '#171614', '600')}</g>`;

  // Points
  volcanoGenes.forEach((g, idx) => {
    const x = VX(g.fc), y = VY(g.fdr);
    const fill = g.cls === 'up' ? upCol : g.cls === 'down' ? downCol : nsCol;
    const r = g.cls === 'ns' ? 3.2 : 4.6;
    if (g.cls === 'down' && !brokenColor) {
      out += `<rect x="${(x - 4).toFixed(1)}" y="${(y - 4).toFixed(1)}" width="8" height="8" fill="${fill}" stroke="#FFFFFF" stroke-width="0.9"/>`;
    } else if (g.cls === 'up' && !brokenColor) {
      out += `<path d="M${x.toFixed(1)} ${(y - 5.2).toFixed(1)}l5 9.2h-10Z" fill="${fill}" stroke="#FFFFFF" stroke-width="0.9"/>`;
    } else {
      out += svgCircle(x, y, r, fill, '#FFFFFF', 0.8);
    }
    if (['CD19', 'TP53', 'B2M', 'BCL2', 'MCL1'].includes(g.gene)) {
      const dx = g.cls === 'up' ? -12 : 9;
      const anchor = g.cls === 'up' ? 'end' : 'start';
      out += svgText((x + dx).toFixed(1), (y + 3).toFixed(1), g.gene, brokenType ? 5.8 : 9.5, anchor, '#171614', '600', 'italic');
    }
    if (idx === heroState.selectedHit) {
      out += svgLine(`M44 ${y.toFixed(1)}H${x.toFixed(1)}V222`, '#171614', 0.8, '2 3');
      out += svgCircle(x, y, 8.5, 'none', '#171614', 1.4);
    }
  });

  if (brokenType) {
    out += '<rect x="132" y="244" width="102" height="15" fill="rgba(224,108,104,0.18)" stroke="#E06C68" stroke-width="1.1" stroke-dasharray="3 2"/>';
  }

  stage.innerHTML = out;
  const hit = volcanoGenes[heroState.selectedHit];
  const label = `${hit.gene} · log2FC ${hit.fc > 0 ? '+' : ''}${hit.fc.toFixed(2)} · -log10(FDR) ${hit.fdr.toFixed(1)} · locked`;
  $('#volcano-readout').textContent = label;
  stage.setAttribute('aria-valuenow', String(heroState.selectedHit + 1));
  stage.setAttribute('aria-valuetext', label);
}

const volcanoStage = $('#volcano-stage');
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
    ${raw ? repeat(20, i => svgText(i * 12.3, 185, `${i}.0`, 8.5)) : ''}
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

function drawCellSchematic(x, y, scale, raw) {
  const c1 = raw ? '#FFBBBB' : '#D4E9F4';
  const s1 = raw ? '#CC0000' : '#0072B2';
  const c2 = raw ? '#BBFFBB' : '#FBE2D0';
  const s2 = raw ? '#008800' : '#C45100';
  return `<g transform="translate(${x} ${y}) scale(${scale})">
    <path d="M128 84C158 92 162 128 158 158S142 224 102 226S30 206 24 162S34 86 78 78Q106 74 128 84Z" fill="${c1}" stroke="${s1}" stroke-width="2.4"/>
    <ellipse cx="86" cy="152" rx="34" ry="26" fill="${raw ? '#FF8888' : '#8FC2DE'}" stroke="${s1}" stroke-width="1.6"/>
    <path d="M214 96C236 74 282 72 308 100S328 178 302 212S234 232 212 204S192 122 214 96Z" fill="${c2}" stroke="${s2}" stroke-width="2.4"/>
    <ellipse cx="264" cy="152" rx="32" ry="24" fill="${raw ? '#77DD77' : '#EEB996'}" stroke="${s2}" stroke-width="1.6"/>
    ${[124, 152, 180].map(yy =>
      `<path d="M156 ${yy}h22l6-6m-6 6 6 6" stroke="${s1}" stroke-width="2.5" fill="none" stroke-linecap="round"/>` +
      `<path d="M208 ${yy}h-18l-6-5v10l6-5" stroke="${s2}" stroke-width="2.2" fill="${s2}"/>`
    ).join('')}
    ${svgText(90, 56, 'Effector T cell', raw ? 11 : 14, 'middle', '#171614', '700')}
    ${svgText(264, 56, 'Tumor target', raw ? 11 : 14, 'middle', '#171614', '700')}
    ${svgText(183, 248, 'Immune synapse', raw ? 10 : 12.5, 'middle', '#4A4741', '600')}
  </g>`;
}

function renderUpgradePlate(raw) {
  const badge = (letter, x) =>
    svgText(x, raw ? 30 + (x % 5) * 3 : 28, raw ? `(${letter.toUpperCase()})` : letter, raw ? 18 : 15, 'start', '#171614', '800');
  return badge('a', 18) + badge('b', 338) + badge('c', 666) +
    (raw ? '<rect x="24" y="54" width="286" height="192" fill="#E0DFDA" stroke="#555" stroke-width="3.5"/>' : '') +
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
function drawScatterPreview(raw) {
  const pts = [
    [[12, 68], [18, 74], [24, 81], [30, 86], [36, 90]],
    [[40, 42], [47, 48], [53, 54], [60, 59], [66, 65]],
    [[70, 14], [76, 20], [82, 24], [88, 30], [94, 35]],
  ];
  const px = x => 58 + x * 4.1;
  const py = y => 255 - y * 2.1;
  let s = raw ? '<rect x="58" y="45" width="410" height="210" fill="#E0DFDA" stroke="#555" stroke-width="3"/>' : '';
  s += svgLine('M58 45V255H468', '#171614', 1.2);
  [0, 25, 50, 75, 100].forEach(t => {
    s += svgText(px(t), 273, String(t), raw ? 10 : 12);
    s += svgText(48, py(t) + 4, String(t), raw ? 10 : 12, 'end');
  });
  s += svgText(263, 298, 'Exhaustion score', raw ? 11 : 13, 'middle', '#171614', '600');
  s += `<g transform="translate(16 150) rotate(-90)">${svgText(0, 0, 'Cytotoxicity (%)', raw ? 11 : 13, 'middle', '#171614', '600')}</g>`;
  pts.forEach((grp, gIdx) => {
    const col = raw ? RAW[gIdx] : [OKABE.blue, OKABE.teal, OKABE.orange][gIdx];
    s += svgLine(`M${px(grp[0][0] - 3)} ${py(grp[0][1] - 3)}L${px(grp[4][0] + 3)} ${py(grp[4][1] + 3)}`, col, 2.2);
    grp.forEach(([x, y]) => { s += markShape(px(x), py(y), gIdx, raw); });
  });
  return s;
}

function drawCas9Schematic(raw) {
  const dna = raw ? '#CC0000' : OKABE.blue;
  const rna = raw ? '#00AA00' : OKABE.orange;
  const lobe = raw ? '#DDD' : '#EBF4F8';
  const lobeStroke = raw ? '#555' : OKABE.blue;
  return `<rect x="76" y="64" width="348" height="196" rx="44" fill="${lobe}" stroke="${lobeStroke}" stroke-width="2.2"/>
    <path d="M24 148c44 0 58 28 106 28s66-28 118-28 66 28 116 28 62-28 112-28" fill="none" stroke="${dna}" stroke-width="4.2"/>
    <path d="M24 172c44 0 58-28 106-28s66 28 118 28 66-28 116-28 62 28 112 28" fill="none" stroke="${dna}" stroke-width="4.2" opacity="0.55"/>
    <path d="M138 148h154c18 0 28-14 28-30s-14-26-30-26-26 12-26 24" fill="none" stroke="${rna}" stroke-width="4" stroke-linecap="round"/>
    <path d="M246 112v22m0 54v22" stroke="${rna}" stroke-width="2.6" stroke-dasharray="4 3"/>
    ${svgText(250, 44, 'SpCas9 · sgRNA ribonucleoprotein', raw ? 12 : 15, 'middle', '#171614', '700')}
    ${svgText(250, 286, 'Double-strand break at 3 bp upstream of PAM', raw ? 11 : 13, 'middle', '#4A4741', '500')}`;
}

function drawVolcanoPreview(raw) {
  const vx = x => 58 + ((x + 4) / 8) * 410;
  const vy = y => 255 - (y / 8) * 210;
  let s = raw ? '<rect x="58" y="45" width="410" height="210" fill="#E0DFDA" stroke="#555" stroke-width="3"/>' : '';
  s += svgLine(`M58 ${vy(2)}H468M${vx(-1)} 45V255M${vx(1)} 45V255`, '#C9C4BA', 1, '4 3');
  s += svgLine('M58 45V255H468', '#171614', 1.2);
  [-4, -2, 0, 2, 4].forEach(t => { s += svgText(vx(t), 273, String(t), raw ? 10 : 12); });
  [0, 2, 4, 6, 8].forEach(t => { s += svgText(48, vy(t) + 4, String(t), raw ? 10 : 12, 'end'); });
  s += svgText(263, 298, 'log₂ fold change', raw ? 11 : 13, 'middle', '#171614', '600');
  s += `<g transform="translate(16 150) rotate(-90)">${svgText(0, 0, '−log₁₀(FDR)', raw ? 11 : 13, 'middle', '#171614', '600')}</g>`;
  volcanoGenes.forEach(g => {
    const col = g.cls === 'up' ? (raw ? RAW[0] : OKABE.orange) : g.cls === 'down' ? (raw ? RAW[1] : OKABE.blue) : '#BDB8AE';
    s += svgCircle(vx(g.fc), vy(g.fdr), g.cls === 'ns' ? 3.2 : 4.8, col, '#FFFFFF', 0.8);
    if (['CD19', 'TP53', 'BCL2', 'MCL1'].includes(g.gene)) {
      s += svgText(vx(g.fc) + (g.cls === 'up' ? -8 : 8), vy(g.fdr) + 3, g.gene, 11, g.cls === 'up' ? 'end' : 'start', '#171614', '700', raw ? 'normal' : 'italic');
    }
  });
  return s;
}

function drawKmPreview(raw) {
  const arms = [
    { name: 'Armored CAR-T', pts: [[0, 100], [6, 94], [12, 88], [18, 84], [24, 79], [30, 76], [36, 74]] },
    { name: 'Standard CAR-T', pts: [[0, 100], [6, 84], [12, 68], [18, 54], [24, 44], [30, 38], [36, 32]] },
    { name: 'Control', pts: [[0, 100], [6, 68], [12, 42], [18, 22], [24, 14], [30, 8], [36, 6]] },
  ];
  const kx = m => 58 + (m / 36) * 410;
  const ky = p => 255 - (p / 100) * 210;
  let s = raw ? '<rect x="58" y="45" width="410" height="210" fill="#E0DFDA" stroke="#555" stroke-width="3"/>' : '';
  s += svgLine('M58 45V255H468', '#171614', 1.2);
  [0, 12, 24, 36].forEach(t => { s += svgText(kx(t), 273, String(t), raw ? 10 : 12); });
  [0, 50, 100].forEach(t => { s += svgText(48, ky(t) + 4, `${t}%`, raw ? 10 : 12, 'end'); });
  s += svgText(263, 298, 'Months post-infusion', raw ? 11 : 13, 'middle', '#171614', '600');
  s += `<g transform="translate(16 150) rotate(-90)">${svgText(0, 0, 'Overall survival', raw ? 11 : 13, 'middle', '#171614', '600')}</g>`;
  arms.forEach((arm, i) => {
    const col = raw ? RAW[i] : [OKABE.blue, OKABE.teal, OKABE.orange][i];
    const stepD = arm.pts.map(([m, p], j) => (j === 0 ? `M${kx(m)} ${ky(p)}` : `H${kx(m)}V${ky(p)}`)).join('');
    s += svgLine(stepD, col, raw ? 3.2 : 2.5);
    const last = arm.pts[arm.pts.length - 1];
    s += svgText(kx(last[0]) - 6, ky(last[1]) - 8, arm.name, raw ? 9.5 : 11.5, 'end', col, '700');
  });
  return s;
}

const studies = {
  nature: {
    title: 'Single-cell cytotoxicity & immune synapse — Nature 183 mm (2-col)',
    scoreAfter: 'RUST AUDIT: 100 / 100 PASS (0E · 0W)',
    scoreBefore: 'RAW DRAFT: 42 / 100 BLOCKED (3E · 5W)',
    templateId: 'v4_fusion_simpson_cell_subtypes',
    file: '../templates/v4_fusion/v4_fusion_simpson_cell_subtypes.figsmith',
    art: raw => drawCellSchematic(48, 22, 1.18, raw),
    chart: drawScatterPreview,
  },
  cell: {
    title: 'Genome-wide CRISPR knockout screen & SpCas9 complex — Cell 174 mm (2-col)',
    scoreAfter: 'RUST AUDIT: 100 / 100 PASS (0E · 0W)',
    scoreBefore: 'RAW DRAFT: 39 / 100 BLOCKED (4E · 6W)',
    templateId: 'v4_fusion_crispr_screen_volcano',
    file: '../templates/v4_fusion/v4_fusion_crispr_screen_volcano.figsmith',
    art: drawCas9Schematic,
    chart: drawVolcanoPreview,
  },
  science: {
    title: 'Armored CAR-T survival kinetics & target lysis — Science 121 mm (2-col)',
    scoreAfter: 'RUST AUDIT: 100 / 100 PASS (0E · 0W)',
    scoreBefore: 'RAW DRAFT: 44 / 100 BLOCKED (2E · 5W)',
    templateId: 'v4_fusion_cart_survival_km',
    file: '../templates/v4_fusion/v4_fusion_cart_survival_km.figsmith',
    art: raw => drawCellSchematic(48, 22, 1.18, raw),
    chart: drawKmPreview,
  },
};

let currentStudy = 'nature';
let showRawStudy = false;

function renderStudy() {
  const s = studies[currentStudy];
  $('#study').textContent = s.title;
  $('#panels').classList.toggle('raw', showRawStudy);
  $('#illustration').innerHTML = s.art(showRawStudy);
  $('#chart').innerHTML = s.chart(showRawStudy);
  const scoreEl = $('#score');
  scoreEl.textContent = showRawStudy ? s.scoreBefore : s.scoreAfter;
  scoreEl.classList.toggle('tag-bad', showRawStudy);
  scoreEl.classList.toggle('tag-ok', !showRawStudy);
  $('#open').href = `../?template=${s.templateId}`;
  $('#template-file').href = s.file;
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
    'figsmith render figures/ --format pdf,svg,png --audit-fail',
    'Compile .figsmith figures deterministically in CI, Quarto, or Typst manuscripts — failing the build on any Reviewer #2 error.',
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
