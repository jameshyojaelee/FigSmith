#!/usr/bin/env node
/**
 * FigSmith Cinema Commercial V2 — 40.000 s at 60 Hz (1920x1080, 2,400 frames, silent).
 * Hybrid 2x Supersampled Canvas2D (3840x2160) + WebGL2 RGBA16F Paper-Safe Selective Bloom.
 *
 * 5-Act Calm Cinema Cut:
 *   Act I   (0.0–6.5 s,   f0..390)    Emerald mark, bilayer + GPCR + B-DNA, clean hero poster f120, BioRender alternative hold
 *   Act II  (6.5–15.0 s,  f390..900)  2,020 illustrations grid, Editorial Flat <-> Studio 3D wipe, 16 presets + caliper + CVD + 3x loupe
 *   Act III (15.0–31.0 s, f900..1860) Bring Your Own AI Subscription + Build Figure (34 local MCP tools) + In-App Scientific Animation Studio
 *   Act IV  (31.0–36.0 s, f1860..2160) Your figure. Your file. + Free. Local. Open source.
 *   Act V   (36.0–40.0 s, f2160..2400) FigSmith emblem lockup, cleared optical rings, legal disclosures, loop seam fade to #07090D
 *
 * Usage:
 *   node scripts/render-figsmith-commercial.mjs --proof           # Render 20 QC stills + contact sheet (~12s)
 *   node scripts/render-figsmith-commercial.mjs --proof=2.0,28.4  # Render selected seconds
 *   node scripts/render-figsmith-commercial.mjs                   # Full 40s 1080p60 master + WebP + poster + QC
 *   node scripts/render-figsmith-commercial.mjs --qc              # Re-verify master & rebuild contact sheet
 */
import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  writeFileSync,
} from 'node:fs';
import { createServer } from 'node:http';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const scratch = '/tmp/figsmith-commercial-work';
const fontCache = '/tmp/osi-commercial-work';
const out = join(root, 'out/commercial');
const assetsOut = join(root, 'assets');

const movie = 'figsmith-commercial.mp4';
const webpOut = 'figsmith-commercial.webp';
const poster = 'figsmith-commercial-poster.png';
const sheet = 'contact-sheet.png';

const W = 1920, H = 1080, FPS = 60, DURATION = 40, frames = DURATION * FPS;
const POSTER_FRAME = Math.round(2.00 * FPS); // Frame 120 (Act I complete biological hero at 2.00 s, zero competitor text)
const WEBP_STRIDE = 4; // Every 4th 60 Hz frame -> 15 fps direct uncompressed RGB -> exact 40,000 ms WebP

const checks = [
  1.10,  2.00,  3.50,  7.60,
  9.20,  9.95, 10.80, 11.80,
 14.40, 17.35, 18.10, 19.65,
 21.45, 23.20, 25.55, 26.90,
 28.40, 32.20, 34.80, 38.20,
];

const proof = process.argv.find((a) => a.startsWith('--proof'));
const qcOnly = process.argv.includes('--qc');
mkdirSync(scratch, { recursive: true });
mkdirSync(out, { recursive: true });
mkdirSync(assetsOut, { recursive: true });
process.env.TMPDIR = scratch;

const ff = (...args) =>
  execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...args], { cwd: scratch });

const fonts = [
  ['Plus Jakarta Sans', 500, 'plusjakartasans/v12/LDIbaomQNQcsA88c7O9yZ4KMCoOg4IA6-91aHEjcWuA_m07NSg.ttf'],
  ['Plus Jakarta Sans', 600, 'plusjakartasans/v12/LDIbaomQNQcsA88c7O9yZ4KMCoOg4IA6-91aHEjcWuA_d0nNSg.ttf'],
  ['Plus Jakarta Sans', 700, 'plusjakartasans/v12/LDIbaomQNQcsA88c7O9yZ4KMCoOg4IA6-91aHEjcWuA_TknNSg.ttf'],
  ['Geist Mono', 500, 'geistmono/v6/or3yQ6H-1_WfwkMZI_qYPLs1a-t7PU0AbeEPKJ5T.ttf'],
];

const assets = new Map();
const expose = (key, p) => {
  assert(existsSync(p), 'Missing input: ' + p);
  assets.set('/' + key, p);
};

for (const [family, weight, url] of fonts) {
  const cached = join(fontCache, basename(url));
  const local = join(scratch, basename(url));
  const file = existsSync(cached) ? cached : local;
  if (!existsSync(file)) {
    writeFileSync(
      file,
      execFileSync('curl', ['-fsSL', '--retry', '3', 'https://fonts.gstatic.com/s/' + url]),
    );
  }
  expose(family[0] + weight + '.ttf', file);
}

// Local bundled Arimo + STIX Two Math fonts (embedded directly into exported SVGs for true-vector text!)
const arimoRegPath = join(root, 'assets/fonts/arimo/Arimo-Regular.ttf');
const arimoBoldPath = join(root, 'assets/fonts/arimo/Arimo-Bold.ttf');
const arimoItalicPath = join(root, 'assets/fonts/arimo/Arimo-Italic.ttf');
const arimoBoldItalicPath = join(root, 'assets/fonts/arimo/Arimo-BoldItalic.ttf');
const stixPath = join(root, 'assets/fonts/stix-two-math/STIXTwoMath-Regular.ttf');
expose('A400.ttf', arimoRegPath);
expose('A700.ttf', arimoBoldPath);

function findFigSmithCli() {
  const rel = join(root, 'target/release/figsmith');
  const dbg = join(root, 'target/debug/figsmith');
  if (existsSync(rel)) return rel;
  if (existsSync(dbg)) return dbg;
  throw new Error('figsmith CLI binary not found in target/release or target/debug');
}

function buildFontStyleBlock(includeAll = true) {
  const b64 = (p) => readFileSync(p).toString('base64');
  const faces = [
    `@font-face{font-family:'Arimo';font-weight:700;font-style:normal;src:url(data:font/ttf;base64,${b64(arimoBoldPath)}) format('truetype');}`,
  ];
  if (includeAll) {
    faces.push(
      `@font-face{font-family:'Arimo';font-weight:400;font-style:normal;src:url(data:font/ttf;base64,${b64(arimoRegPath)}) format('truetype');}`,
      `@font-face{font-family:'Arimo';font-weight:400;font-style:italic;src:url(data:font/ttf;base64,${b64(arimoItalicPath)}) format('truetype');}`,
      `@font-face{font-family:'Arimo';font-weight:700;font-style:italic;src:url(data:font/ttf;base64,${b64(arimoBoldItalicPath)}) format('truetype');}`,
      `@font-face{font-family:'STIX Two Math';font-weight:400;font-style:normal;src:url(data:font/ttf;base64,${b64(stixPath)}) format('truetype');}`,
    );
  }
  return `<style type="text/css"><![CDATA[${faces.join('')}]]></style>`;
}

function patchSvgForVectorRender(svgText, widthPx, heightPx, styleBlock, customViewBox = null) {
  let outSvg = svgText.replace(/<svg([^>]*)>/, (m, attrs) => {
    let a = attrs
      .replace(/\s+width="[^"]*"/, '')
      .replace(/\s+height="[^"]*"/, '');
    if (customViewBox) {
      a = a.replace(/\s+viewBox="[^"]*"/, '') + ` viewBox="${customViewBox}"`;
    }
    return `<svg${a} width="${widthPx}" height="${heightPx}">`;
  });
  if (styleBlock) {
    if (outSvg.includes('<defs>')) {
      outSvg = outSvg.replace('<defs>', `<defs>${styleBlock}`);
    } else {
      outSvg = outSvg.replace(/<svg[^>]*>/, (m) => `${m}<defs>${styleBlock}</defs>`);
    }
  }
  return outSvg;
}

function sources() {
  const cli = findFigSmithCli();
  const pack = join(root, 'corpus/packs/pack-core-hero.fspack');
  const artDir = join(scratch, 'art_v2');
  mkdirSync(artDir, { recursive: true });

  const fullFontStyle = buildFontStyleBlock(true);
  const boldFontStyle = buildFontStyleBlock(false);

  // 1. Export all 6 editorial templates (ed01..ed06) as genuine pure SVGs with live bundled Arimo + STIX fonts
  const edSpecs = [
    ['ed01_nature_in_vivo_crispr_lnp',         183, 116],
    ['ed02_nature_car_t_solid_tumor',          183, 114],
    ['ed03_science_single_cell_multiome',      184, 112],
    ['ed04_cell_protac_ubiquitin_degradation', 174, 112],
    ['ed05_nature_neurovascular_microglia',    183, 114],
    ['ed06_cell_clinical_biomarker_trial',     174, 110],
  ];

  for (let i = 0; i < edSpecs.length; i++) {
    const [stem, wMm, hMm] = edSpecs[i];
    const srcDoc = join(root, 'apps/web/public/templates/editorial_v2', stem + '.figsmith');
    const rawSvg = join(artDir, `ed0${i + 1}_raw.svg`);
    const readySvg = join(artDir, `ed0${i + 1}.svg`);
    if (!existsSync(rawSvg) || !existsSync(readySvg)) {
      execFileSync(
        cli,
        ['--workspace', root, '--pack', pack, 'export', '--format', 'svg', '--allow-warnings', '-o', rawSvg, srcDoc],
        { cwd: root, stdio: 'pipe' },
      );
      const patched = patchSvgForVectorRender(readFileSync(rawSvg, 'utf8'), wMm * 12, hMm * 12, fullFontStyle);
      writeFileSync(readySvg, patched);
    }
    expose(`ed0${i + 1}.svg`, readySvg);

    // Dedicated native 1024x1024 pure-vector 3x circular loupe viewBox centered on ed04's `Washout` + blue curve
    // ed04 on screen is 174*6 = 1044 px wide; loupe r=132 px -> 264/3 = 88 px = 14.6667 mm span (radius 7.3333 mm).
    // Center (128.8, 69.7) mm puts left edge at 121.467 mm (~38.4 px clear margin left of `W` at 123.6 mm)!
    if (i === 3) {
      const loupeSvg = join(artDir, 'ed04_loupe.svg');
      const cxMm = 128.8, cyMm = 69.7, spanMm = 264 / (3 * 6); // 14.666667 mm
      const vb = `${(cxMm - spanMm * 0.5).toFixed(4)} ${(cyMm - spanMm * 0.5).toFixed(4)} ${spanMm.toFixed(4)} ${spanMm.toFixed(4)}`;
      writeFileSync(loupeSvg, patchSvgForVectorRender(readFileSync(rawSvg, 'utf8'), 1024, 1024, fullFontStyle, vb));
      expose('ed04_loupe.svg', loupeSvg);
    }
  }

  // 2. Build, UNCONDITIONALLY independently audit, and slice the real MCP-composed CRISPRi figure into pure SVG groups!
  const mcpDir = join(artDir, 'mcp_crispri');
  mkdirSync(mcpDir, { recursive: true });
  const crispriDoc = join(mcpDir, 'live_crispri-pooled-screen.figsmith');
  const crispriSvg = join(mcpDir, 'live_crispri-pooled-screen.svg');
  const auditJson = join(mcpDir, 'cli-audit.json');

  if (!existsSync(crispriDoc)) {
    const pyBuild = `
import json, pathlib, subprocess, sys
cli, pack, work = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
p = subprocess.Popen(
    [cli, '--workspace', str(work), '--pack', pack, 'mcp', 'stdio'],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
)
req_id = 0
def rpc(m, params):
    global req_id
    req_id += 1
    msg = {'jsonrpc': '2.0', 'method': m, 'params': params}
    if not m.startswith('notifications'):
        msg['id'] = req_id
    print(json.dumps(msg), file=p.stdin, flush=True)
    if 'id' in msg:
        return json.loads(p.stdout.readline())['result']

rpc('initialize', {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'figsmith-commercial', 'version': '1'}})
rpc('notifications/initialized', {})
rev = None
doc = 'crispri-pooled-screen'
def call(name, **a):
    global rev
    if name not in ('search_icons', 'list_journal_presets'):
        a['documentId'] = doc
    if rev is not None:
        a['rev'] = rev
    res = json.loads(rpc('tools/call', {'name': name, 'arguments': a})['content'][0]['text'])
    assert 'error' not in res, res
    if res.get('rev') is not None:
        rev = res['rev']
    return res

icons = ['sgrna_hairpin', 'tumor_cell', 'plate_96well', 'sequencing_flowcell', 'heatmap_matrix']
for k in icons:
    assert 'fs_ed_' + k in str(call('search_icons', query='fs_ed_' + k, limit=1, zeroOnly=True))
call('create_journal_plate', title='CRISPRi pooled screen', preset='nature-2col', heightMm=64, rows=1, cols=1, marginMm=4, gapMm=0)
for j, k in enumerate(icons):
    call('place_icon', nodeId=f'i{j}', layerId='main', originMm=[11.5 + j * 34, 15], iconId='fs_ed_' + k, widthMm=24, style='original')
for j in range(4):
    call('connect_nodes', nodeId=f'c{j}', layerId='main', **{'from': {'nodeId': f'i{j}', 'port': 'east'}, 'to': {'nodeId': f'i{j+1}', 'port': 'west'}}, kind='activation', route='straight', stroke='#334155', strokePt=0.9)
for j, label in enumerate(['Library', 'Cells', 'Screen', 'Readout', 'Analysis']):
    call('add_text_label', nodeId=f't{j}', layerId='main', originMm=[23.5 + j * 34, 48], fontPt=9, align='center', runs=[{'text': label, 'bold': True, 'italic': False, 'baseline': 'normal', 'ink': '#172033'}])
audit = call('run_reviewer_audit', target={'format': 'svg', 'dpi': None})
assert audit['data']['status'] == 'pass' and audit['data']['score'] == 100, audit
assert len(audit['data']['errors']) == 0 and len(audit['data']['warnings']) == 0, audit
call('save_document', file='live_crispri-pooled-screen.figsmith', portable=False)
p.stdin.close()
p.wait()
`;
    execFileSync('python3', ['-c', pyBuild, cli, pack, mcpDir], { stdio: 'inherit' });
  }

  // UNCONDITIONAL independent saved-file audit on EVERY build (never bypassed by cache!)
  const auditRaw = execFileSync(
    cli,
    ['--workspace', mcpDir, '--pack', pack, 'audit', 'live_crispri-pooled-screen.figsmith', '--format', 'svg', '--json'],
    { cwd: mcpDir, encoding: 'utf8' },
  );
  writeFileSync(auditJson, auditRaw);
  const parsedAudit = JSON.parse(auditRaw);
  assert.equal(parsedAudit.status, 'pass', 'Expected pass audit on saved CRISPRi fixture');
  assert.equal(parsedAudit.score, 100, 'Expected score 100 on saved CRISPRi fixture');
  assert.equal(parsedAudit.errors.length, 0, 'Expected 0 errors');
  assert.equal(parsedAudit.warnings.length, 0, 'Expected 0 warnings');
  assert(
    parsedAudit.checks.every((c) => c.status !== 'incomplete'),
    'Expected no incomplete checks on SVG target',
  );

  // Re-export the canonical SVG directly from the freshly audited document every build
  execFileSync(
    cli,
    ['--workspace', mcpDir, '--pack', pack, 'export', '--format', 'svg', '-o', crispriSvg, 'live_crispri-pooled-screen.figsmith'],
    { cwd: mcpDir, stdio: 'pipe' },
  );

  // Extract genuine per-group standalone SVGs directly from the audited live_crispri-pooled-screen.svg DOM!
  // Preserves exact 183x64 mm viewBox, exact transforms, exact <defs>, and bundled Arimo Bold live text.
  const layersDir = join(mcpDir, 'svg_layers');
  mkdirSync(layersDir, { recursive: true });
  const pySlice = `
import copy, pathlib, sys, xml.etree.ElementTree as ET
svg_path = pathlib.Path(sys.argv[1])
out_dir = pathlib.Path(sys.argv[2])
ET.register_namespace('', 'http://www.w3.org/2000/svg')
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
tree = ET.parse(svg_path)
root = tree.getroot()
ns = {'svg': 'http://www.w3.org/2000/svg'}

# Full audited SVG (with white backdrop)
(out_dir / 'crispri_full_raw.svg').write_text(ET.tostring(root, encoding='unicode'))

# Locate layer-main and remove the white background rect for transparent overlays
layer_ids = ['panel-1', 'i0', 'i1', 'i2', 'i3', 'i4', 'c0', 'c1', 'c2', 'c3', 't0', 't1', 't2', 't3', 't4']
for keep_id in layer_ids:
    clone = copy.deepcopy(root)
    # Remove full-canvas white fill rect so each layer composites cleanly over the white sheet
    for parent in clone.iter():
        for child in list(parent):
            if child.tag.endswith('path') and child.attrib.get('fill') == '#ffffff' and child.attrib.get('d') == 'M 0 0 L 183 0 L 183 64 L 0 64 Z':
                parent.remove(child)
    main_g = None
    for g in clone.iter():
        if g.attrib.get('id') == 'layer-main':
            main_g = g
            break
    assert main_g is not None, 'layer-main not found in audited SVG'
    found = False
    for child in list(main_g):
        if child.attrib.get('id') == keep_id:
            found = True
        else:
            main_g.remove(child)
    assert found, f'Group {keep_id} missing from audited SVG'
    (out_dir / f'crispri_{keep_id}_raw.svg').write_text(ET.tostring(clone, encoding='unicode'))
`;
  execFileSync('python3', ['-c', pySlice, crispriSvg, layersDir], { stdio: 'inherit' });

  const writeLayeredSvg = (rawName, outKey, needsFont) => {
    const rawText = readFileSync(join(layersDir, rawName), 'utf8');
    const patched = patchSvgForVectorRender(rawText, 2196, 768, needsFont ? boldFontStyle : '');
    const p = join(layersDir, outKey);
    writeFileSync(p, patched);
    expose(outKey, p);
  };
  writeLayeredSvg('crispri_full_raw.svg', 'crispri_full.svg', true);
  writeLayeredSvg('crispri_panel-1_raw.svg', 'crispri_panel.svg', true);
  for (let i = 0; i < 5; i++) writeLayeredSvg(`crispri_i${i}_raw.svg`, `crispri_i${i}.svg`, false);
  for (let i = 0; i < 4; i++) writeLayeredSvg(`crispri_c${i}_raw.svg`, `crispri_c${i}.svg`, false);
  for (let i = 0; i < 5; i++) writeLayeredSvg(`crispri_t${i}_raw.svg`, `crispri_t${i}.svg`, true);

  // Whitelisted CC0-1.0 + US-Gov-PD standalone icons
  expose('favicon.svg', join(root, 'apps/web/public/favicon.svg'));
  expose('ed_mito.svg', join(root, 'corpus/editorial_scientific/batch_08/fs_ed_mitochondrion_cutaway.svg'));
  expose('st_mito.svg', join(root, 'corpus/bespoke_studio/batch_08/fs_studio_mitochondrion_cutaway.svg'));
  expose('ed_plate.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_plate_96well.svg'));
  expose('st_plate.svg', join(root, 'corpus/bespoke_studio/batch_19/fs_studio_96_well_microplate.svg'));
  expose('ed_pipette.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_micropipette.svg'));
  expose('st_pipette.svg', join(root, 'corpus/bespoke_studio/batch_19/fs_studio_single_channel_micropipette.svg'));
  expose('gpcr.svg', join(root, 'corpus/normalized/niaid_651.svg'));

  // Act III 5 CC0 icons for search_icons preview thumbnails
  expose('ci0.svg', join(root, 'corpus/editorial_scientific/batch_01/fs_ed_sgrna_hairpin.svg'));
  expose('ci1.svg', join(root, 'corpus/editorial_scientific/batch_06/fs_ed_tumor_cell.svg'));
  expose('ci2.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_plate_96well.svg'));
  expose('ci3.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_sequencing_flowcell.svg'));
  expose('ci4.svg', join(root, 'corpus/editorial_scientific/batch_16/fs_ed_heatmap_matrix.svg'));
}

// ---------------------------------------------------------------------------
// Headless Chrome Hybrid 2x Canvas2D + WebGL2 RGBA16F Selective-Bloom Engine
// ---------------------------------------------------------------------------
async function studio({ fonts, W, H, FPS }) {
  const fontSpecs = [
    ...fonts.map(([family, weight]) => [family, weight, '/' + family[0] + weight + '.ttf']),
    ['Arimo', 400, '/A400.ttf'],
    ['Arimo', 700, '/A700.ttf'],
  ];
  await Promise.all(
    fontSpecs.map(async ([family, weight, url]) => {
      const font = new FontFace(family, `url(${url})`, { weight: String(weight) });
      document.fonts.add(await font.load());
      if (font.status !== 'loaded' || !document.fonts.check(`${weight} 64px "${family}"`)) {
        throw Error(`Font load failed: ${family} ${weight}`);
      }
    }),
  );
  await document.fonts.ready;
  console.log([...document.fonts].map((f) => `${f.family} ${f.weight} ${f.status}`).join(', '));

  const makeCanvas = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });
  const loadImg = async (path) => {
    const im = new Image();
    im.src = '/' + path;
    await im.decode();
    return im;
  };

  window.contact = async (times) => {
    const c = makeCanvas(1992, 1600), ctx = c.getContext('2d');
    ctx.fillStyle = '#0d1016';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.imageSmoothingQuality = 'high';
    for (const [k, t] of times.entries()) {
      const x = 18 + 492 * (k % 4);
      const y = 18 + 314 * Math.floor(k / 4);
      ctx.drawImage(await loadImg('qc' + k + '.png'), x, y, 480, 270);
      ctx.fillStyle = '#b5c3d3';
      ctx.font = '500 16px "Geist Mono"';
      const f = Math.round(t * FPS);
      ctx.fillText(
        `00:${String(Math.floor(f / FPS)).padStart(2, '0')}:${String(f % FPS).padStart(2, '0')}`,
        x + 3,
        y + 294,
      );
    }
    return c.toDataURL().split(',')[1];
  };

  // --- WebGL2 RGBA16F Selective-Bloom Compositor ---
  const glCanvas = makeCanvas(W, H);
  const gl = glCanvas.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: true });
  if (!gl?.getExtension('EXT_color_buffer_float')) throw Error('Need WebGL2 + EXT_color_buffer_float');
  console.log(gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL));

  const pre = `#version 300 es
    precision highp float;
    const vec2 res = vec2(1920., 1080.);
    const float PI = 3.14159265359;
    float sat(float x) { return clamp(x, 0., 1.); }
    float bell(float x) { return exp(-x * x); }
    float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
    float boxClear(vec2 p, vec2 c, vec2 halfExt, float feather) {
      vec2 q = abs(p - c) - halfExt;
      float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
      return smoothstep(-2.0, feather, d);
    }
  `;
  const fullVS = `
    out vec2 uv;
    void main() {
      uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
      gl_Position = vec4(2. * uv - 1., 0., 1.);
    }`;

  function compileProgram(vs, fs) {
    const p = gl.createProgram();
    for (const [type, code] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, 'out vec4 frag;\n' + fs]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, pre + code);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s) + code);
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
    const loc = {};
    return (values = {}, textures = []) => {
      gl.useProgram(p);
      for (const [k, v] of Object.entries(values)) {
        const l = (loc[k] ??= gl.getUniformLocation(p, k));
        if (typeof v === 'number') gl.uniform1f(l, v);
        else gl['uniform' + v.length + 'fv'](l, v);
      }
      textures.forEach((tex, i) => {
        gl.activeTexture(gl.TEXTURE0 + i);
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.uniform1i((loc[i] ??= gl.getUniformLocation(p, 'tex' + i)), i);
      });
    };
  }

  function createTex(w, h, halfFloat = false) {
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    if (halfFloat) {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null);
    } else {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    }
    return tex;
  }

  function createSurface(w, h) {
    const tex = createTex(w, h, true);
    const fb = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw Error('FBO incomplete');
    return { fb, tex, w, h };
  }

  const fboBloom1 = createSurface(480, 270);
  const fboBloom2 = createSurface(240, 135);
  const fboBloom3 = createSurface(120, 68);
  const texScene = createTex(W * 2, H * 2, false);
  const texEmissive = createTex(960, 540, false);

  const blurDown = compileProgram(fullVS, `
    in vec2 uv;
    uniform sampler2D tex0;
    uniform vec2 delta;
    void main() {
      vec3 s = vec3(0.);
      for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
          float w = (i == 0 ? 2. : 1.) * (j == 0 ? 2. : 1.);
          s += texture(tex0, uv + vec2(float(i), float(j)) * delta).rgb * w;
        }
      }
      frag = vec4(s / 16., 1.);
    }`);

  // Final 2x supersample resolve + shutter-masked paper-safe selective bloom + cleared Act V optical rings + HDR rolloff + IGN dither
  const finishProg = compileProgram(fullVS, `
    in vec2 uv;
    uniform sampler2D tex0, tex1, tex2, tex3;
    uniform float fade, bloomGain, ringsAmt, t;
    uniform vec2 ringsCenter;
    uniform vec4 bloomMask; // (xMin, yMin, xMax, yMax) in normalized [0..1] screen coords; prevents shutter bloom leak
    void main() {
      // Canvas2D uploaded with UNPACK_FLIP_Y_WEBGL=false puts top row at v=0,
      // and gl.readPixels reads bottom-up starting from uv.y=0 -> uv maps top-to-top directly.
      vec2 suv = uv;
      vec2 p = suv * res;

      // Exact 4-tap supersample box resolve from 3840x2160 Canvas2D -> 1920x1080
      vec2 px = vec2(0.25 / 1920., 0.25 / 1080.);
      vec3 c = 0.25 * (
        texture(tex0, suv + vec2(-px.x, -px.y)).rgb +
        texture(tex0, suv + vec2( px.x, -px.y)).rgb +
        texture(tex0, suv + vec2(-px.x,  px.y)).rgb +
        texture(tex0, suv + vec2( px.x,  px.y)).rgb
      );

      // Act V concentric optical rings (outer r=464 -> y in [56, 984], strictly clear of all text & footer boxes)
      if (ringsAmt > 0.001) {
        vec2 d = p - ringsCenter;
        float r = length(d);
        float ang = atan(d.y, d.x);
        float rings =
          bell((r - 290.) / 1.15) * 0.24 +
          bell((r - 405.) / 1.25) * 0.44 * (0.58 + 0.42 * sin(ang - t * 0.55)) +
          bell((r - 464.) / 1.15) * 0.22;
        float tickAng = mod(ang + PI, PI / 24.) - PI / 48.;
        float ticks = bell(tickAng / 0.0046) * smoothstep(396., 399., r) * (1. - smoothstep(412., 415., r));

        // Exact smooth SDF exclusion boxes behind FigSmith, openscienceinfra.com, Open BioSuite, and legal footer
        float textClear =
          boxClear(p, vec2(960., 516.), vec2(270., 74.), 26.) *
          boxClear(p, vec2(960., 642.), vec2(265., 34.), 22.) *
          boxClear(p, vec2(960., 715.), vec2(320., 34.), 24.) *
          boxClear(p, vec2(960., 933.), vec2(570., 60.), 26.);
        vec3 ringCol = mix(vec3(0.0392, 0.6745, 0.5020), vec3(0.4314, 0.9059, 0.7176), 0.5 + 0.5 * sin(ang + t * 0.4));
        c += ringsAmt * textClear * ringCol * (rings * 0.36 + ticks * 0.24) * (1. - smoothstep(0.65, 0.92, luma(c)));
      }

      // 3-tier isolated selective bloom (masked cleanly across shutters & paper-safe)
      vec3 bloom = vec3(0.);
      for (int i = 0; i < 8; i++) {
        float a = float(i) * 0.78539816;
        vec2 dir = vec2(cos(a), sin(a));
        bloom += 0.056 * texture(tex1, suv + dir * vec2(0.0022, 0.0039)).rgb;
        bloom += 0.042 * texture(tex2, suv + dir * vec2(0.0075, 0.0133)).rgb;
        bloom += 0.026 * texture(tex3, suv + dir * vec2(0.0190, 0.0338)).rgb;
      }
      float inMask =
        smoothstep(bloomMask.x - 0.004, bloomMask.x + 0.004, suv.x) *
        (1.0 - smoothstep(bloomMask.z - 0.004, bloomMask.z + 0.004, suv.x)) *
        smoothstep(bloomMask.y - 0.004, bloomMask.y + 0.004, suv.y) *
        (1.0 - smoothstep(bloomMask.w - 0.004, bloomMask.w + 0.004, suv.y));
      float paperProtect = mix(1.0, 0.12, smoothstep(0.72, 0.96, luma(c)));
      vec3 bAdd = bloom * bloomGain * paperProtect * inMask;

      // Active luminance-selective HDR bloom roll-off (smooth knee at 0.88 for bloomed darks; untouched exact 1.0 on white paper!)
      vec3 cHdr = c + bAdd;
      vec3 knee = max(cHdr - 0.88, 0.0);
      vec3 cSoft = min(cHdr, 0.88) + 0.12 * (1.0 - exp(-knee * 7.5));
      c = mix(cHdr, cSoft, smoothstep(0.01, 0.14, luma(bAdd)) * (1.0 - smoothstep(0.75, 0.96, luma(c))));

      // Stationary Interleaved Gradient Noise dither (applied strictly on dark obsidian, zero white-paper tint)
      float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5;
      float darkMask = 1.0 - smoothstep(0.25, 0.70, luma(c));
      c += ign * (0.55 / 255.) * darkMask;

      vec3 obsidian = vec3(7., 9., 13.) / 255.;
      frag = vec4(clamp(mix(obsidian, c, fade), 0., 1.), 1.);
    }`);

  // Preallocated 2x Supersampled Canvas2D (3840x2160) + Emissive Light Canvas (960x540) + readback buffer
  const c2d = makeCanvas(W * 2, H * 2);
  const g = c2d.getContext('2d', { alpha: false });
  g.scale(2, 2);

  const cEm = makeCanvas(960, 540);
  const em = cEm.getContext('2d', { alpha: false });
  em.scale(0.5, 0.5);

  const pixelBuf = new Uint8Array(W * H * 4);

  // Palette tokens locked to Blueprint
  const COL = {
    obsidian: '#07090D',
    well: '#0C0F15',
    lift: '#141923',
    border: '#27303F',
    ink: '#111820',
    desk: '#F8F7F3',
    paper: '#FFFFFF',
    ice: '#EEF6FF',
    secondary: '#BECDE0',
    graphite: '#475569',
    mint: '#34D399',
    mintHi: '#6EE7B7',
    mintDeep: '#0AAC80',
    accentLight: '#00664E',
    cyan: '#38BDF8',
    amber: '#F59E0B',
  };

  // Pure deterministic easing helpers matching Blueprint
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const lerp = (a, b, u) => a + (b - a) * u;
  const smooth = (u) => { const q = clamp(u); return q * q * (3 - 2 * q); };
  const A = (u) => 1 - (1 - clamp(u)) ** 4;
  function iv(f, a, b) {
    if (b <= a + 1) return f >= a ? 1 : 0;
    return clamp((f - a) / (b - a - 1));
  }
  const S = (f, a, b) => smooth(iv(f, a, b));
  const arr = (f, a, dur = 12) => A(iv(f, a, a + dur));

  function cubicPt(P, u) {
    const m = 1 - u;
    return [
      m * m * m * P[0][0] + 3 * m * m * u * P[1][0] + 3 * m * u * u * P[2][0] + u * u * u * P[3][0],
      m * m * m * P[0][1] + 3 * m * m * u * P[1][1] + 3 * m * u * u * P[2][1] + u * u * u * P[3][1],
    ];
  }
  function cubicTan(P, u) {
    const m = 1 - u;
    const dx = 3 * m * m * (P[1][0] - P[0][0]) + 6 * m * u * (P[2][0] - P[1][0]) + 3 * u * u * (P[3][0] - P[2][0]);
    const dy = 3 * m * m * (P[1][1] - P[0][1]) + 6 * m * u * (P[2][1] - P[1][1]) + 3 * u * u * (P[3][1] - P[2][1]);
    const l = Math.hypot(dx, dy) || 1;
    return [dx / l, dy / l];
  }
  function arcLut(P, samples = 240) {
    const s = new Float64Array(samples + 1);
    let prev = cubicPt(P, 0);
    for (let i = 1; i <= samples; i++) {
      const cur = cubicPt(P, i / samples);
      s[i] = s[i - 1] + Math.hypot(cur[0] - prev[0], cur[1] - prev[1]);
      prev = cur;
    }
    return {
      total: s[samples],
      uAt(dist) {
        const d = Math.max(0, Math.min(s[samples], dist));
        let lo = 0, hi = samples;
        while (lo + 1 < hi) { const mid = (lo + hi) >> 1; if (s[mid] < d) lo = mid; else hi = mid; }
        const span = s[hi] - s[lo] || 1;
        return (lo + (d - s[lo]) / span) / samples;
      },
    };
  }

  // Exact Viénot 1999 deuteranopia simulation (matching apps/web/src/color/color.ts)
  const toLin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const toEnc = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
  function simDeutanHex(hex) {
    const n = parseInt(hex.slice(1), 16);
    const r = toLin(((n >> 16) & 255) / 255);
    const gr = toLin(((n >> 8) & 255) / 255);
    const b = toLin((n & 255) / 255);
    const sr = clamp(0.367322 * r + 0.860646 * gr - 0.227968 * b);
    const sg = clamp(0.280085 * r + 0.672501 * gr + 0.047413 * b);
    const sb = clamp(-0.011820 * r + 0.042940 * gr + 0.968881 * b);
    const ch = (v) => Math.round(clamp(toEnc(v)) * 255).toString(16).padStart(2, '0');
    return `#${ch(sr)}${ch(sg)}${ch(sb)}`;
  }
  function mixHex(a, b, u) {
    const na = parseInt(a.slice(1), 16), nb = parseInt(b.slice(1), 16);
    const ch = (sh) => Math.round(lerp((na >> sh) & 255, (nb >> sh) & 255, u)).toString(16).padStart(2, '0');
    return `#${ch(16)}${ch(8)}${ch(0)}`;
  }

  // Typography helpers with Blueprint tracking + Swiss display word-spacing relief
  function setFont(ctx, family, weight, size) {
    ctx.font = `${weight} ${size}px "${family}"`;
    if (family === 'Plus Jakarta Sans') {
      const emTrack = size >= 118 ? -0.044 : size >= 64 ? -0.035 : -0.012;
      ctx.letterSpacing = `${(emTrack * size).toFixed(2)}px`;
      ctx.wordSpacing = size >= 64 ? `${(0.055 * size).toFixed(2)}px` : '0px';
    } else if (family === 'Geist Mono') {
      ctx.letterSpacing = `${(0.015 * size).toFixed(2)}px`;
      ctx.wordSpacing = '0px';
    } else {
      ctx.letterSpacing = '0px';
      ctx.wordSpacing = '0px';
    }
  }
  function drawJ(s, x, y, size, weight, color, align = 'left', alpha = 1) {
    if (alpha <= 0.001) return 0;
    g.save();
    g.globalAlpha *= clamp(alpha);
    setFont(g, 'Plus Jakarta Sans', weight, size);
    g.textAlign = align;
    g.textBaseline = 'alphabetic';
    g.fillStyle = color;
    g.fillText(s, Math.round(x), Math.round(y));
    const w = g.measureText(s).width;
    g.restore();
    return w;
  }
  function drawM(s, x, y, size, color, align = 'left', alpha = 1) {
    if (alpha <= 0.001) return 0;
    g.save();
    g.globalAlpha *= clamp(alpha);
    setFont(g, 'Geist Mono', 500, size);
    g.textAlign = align;
    g.textBaseline = 'alphabetic';
    g.fillStyle = color;
    g.fillText(s, Math.round(x), Math.round(y));
    const w = g.measureText(s).width;
    g.restore();
    return w;
  }
  function measureJ(s, size, weight) {
    g.save();
    setFont(g, 'Plus Jakarta Sans', weight, size);
    const w = g.measureText(s).width;
    g.restore();
    return w;
  }

  // Glowing point emitter helper (dark studio surfaces)
  function emitGlowDot(x, y, radius = 9, color = COL.mint, alpha = 1, haloRadius = 46, coreScale = 2.2) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    const grd = g.createRadialGradient(x, y, 0, x, y, radius * coreScale);
    grd.addColorStop(0, '#FFFFFF');
    grd.addColorStop(0.38, COL.mintHi);
    grd.addColorStop(0.7, color);
    grd.addColorStop(1, 'rgba(52, 211, 153, 0)');
    g.fillStyle = grd;
    g.beginPath();
    g.arc(x, y, radius * coreScale, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = '#FFFFFF';
    g.beginPath();
    g.arc(x, y, radius * 0.45, 0, Math.PI * 2);
    g.fill();
    g.restore();

    em.save();
    em.globalAlpha *= clamp(alpha);
    const eGrd = em.createRadialGradient(x, y, 0, x, y, haloRadius);
    eGrd.addColorStop(0, '#A7F3D0');
    eGrd.addColorStop(0.32, color);
    eGrd.addColorStop(1, 'rgba(0,0,0,0)');
    em.fillStyle = eGrd;
    em.beginPath();
    em.arc(x, y, haloRadius, 0, Math.PI * 2);
    em.fill();
    em.restore();
  }

  // Crisp paper-safe optical focal pin (light desk/paper surfaces — never a fuzzy pastel smudge)
  function drawPaperFocalPin(x, y, alpha = 1) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.fillStyle = COL.accentLight;
    g.beginPath(); g.arc(x, y, 6.8, 0, Math.PI * 2); g.fill();
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(x, y, 4.3, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#FFFFFF';
    g.beginPath(); g.arc(x - 1.0, y - 1.0, 1.6, 0, Math.PI * 2); g.fill();
    g.restore();

    em.save();
    em.globalAlpha *= clamp(alpha) * 0.42;
    const eGrd = em.createRadialGradient(x, y, 0, x, y, 18);
    eGrd.addColorStop(0, '#6EE7B7');
    eGrd.addColorStop(0.45, COL.mint);
    eGrd.addColorStop(1, 'rgba(0,0,0,0)');
    em.fillStyle = eGrd;
    em.beginPath(); em.arc(x, y, 18, 0, Math.PI * 2); em.fill();
    em.restore();
  }

  function emitGlowLine(x1, y1, x2, y2, color, width = 3, alpha = 1, glowW = 18, cap = 'round') {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.strokeStyle = color;
    g.lineWidth = width;
    g.lineCap = cap;
    g.beginPath();
    g.moveTo(x1, y1);
    g.lineTo(x2, y2);
    g.stroke();
    g.restore();

    em.save();
    em.globalAlpha *= clamp(alpha);
    em.strokeStyle = color;
    em.lineWidth = glowW;
    em.lineCap = cap;
    em.beginPath();
    em.moveTo(x1, y1);
    em.lineTo(x2, y2);
    em.stroke();
    em.restore();
  }

  function emitLandingRipple(x, y, u, maxR = 42, color = COL.mint) {
    if (u <= 0 || u >= 1) return;
    const r = lerp(6, maxR, A(u));
    const a = (1 - u) * (1 - u) * 0.82;
    g.save();
    g.globalAlpha = a;
    g.strokeStyle = color;
    g.lineWidth = lerp(2.6, 1.0, u);
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.stroke();
    g.restore();

    em.save();
    em.globalAlpha = a * 0.65;
    em.strokeStyle = color;
    em.lineWidth = 6;
    em.beginPath(); em.arc(x, y, r, 0, Math.PI * 2); em.stroke();
    em.restore();
  }

  // Original FigSmith favicon.svg geometry verbatim with animatable arc rotation & central node
  const bladeOuter = new Path2D('M1 16C1 7.7 5.7 2 14 2H22L16.25 7.75H12C6 7.75 3 11 1 16Z');
  const bladeCut = new Path2D('M1 16Q5 3 22 2L16.25 7.75H12C6 7.75 3 11 1 16Z');

  function drawFigSmithMark(cx, cy, size, opts = {}) {
    const { alpha = 1, arcRotRad = 0, showCenterDot = true, glow = 0.72 } = opts;
    if (alpha <= 0.001) return;
    const sc = size / 24;

    const paint = (ctx, isEmissive) => {
      ctx.save();
      ctx.globalAlpha *= clamp(alpha);
      ctx.translate(cx, cy);
      ctx.scale(sc, sc);
      ctx.translate(-12, -12);

      const gArc = ctx.createLinearGradient(3, 14, 15, 1);
      gArc.addColorStop(0, '#0AAC80');
      gArc.addColorStop(0.6, '#34D399');
      gArc.addColorStop(1, '#6EE7B7');

      const gCut = ctx.createLinearGradient(6, 11, 22, 2);
      gCut.addColorStop(0, '#00946E');
      gCut.addColorStop(0.67, '#08B17F');
      gCut.addColorStop(1, '#10B981');

      const gNode = ctx.createLinearGradient(0, 0, 8.4, 24);
      gNode.addColorStop(0, '#4EE7AC');
      gNode.addColorStop(1, '#10B981');

      ctx.save();
      ctx.translate(12, 12);
      ctx.rotate(-arcRotRad);
      ctx.translate(-12, -12);
      ctx.fillStyle = isEmissive ? '#34D399' : gArc;
      ctx.fill(bladeOuter);
      if (!isEmissive) {
        ctx.fillStyle = gCut;
        ctx.fill(bladeCut);
      }
      ctx.restore();

      ctx.save();
      ctx.translate(12, 12);
      ctx.rotate(Math.PI + arcRotRad);
      ctx.translate(-12, -12);
      ctx.fillStyle = isEmissive ? '#34D399' : gArc;
      ctx.fill(bladeOuter);
      if (!isEmissive) {
        ctx.fillStyle = gCut;
        ctx.fill(bladeCut);
      }
      ctx.restore();

      if (showCenterDot) {
        ctx.fillStyle = isEmissive ? '#6EE7B7' : gNode;
        ctx.beginPath();
        ctx.arc(12, 12, 2.55, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    };

    paint(g, false);
    if (glow > 0.01) {
      em.save();
      em.globalAlpha *= clamp(glow);
      paint(em, true);
      em.restore();
    }
  }

  // Parametric curved phospholipid bilayer (clean split hydrophobic band, zero stub or GPCR bridge)
  function drawBilayer(P, opts = {}) {
    const {
      progress = 1,
      pitch = 16.5,
      halfThick = 24,
      headR = 6.2,
      style = 'studio', // 'blueprint' | 'editorial' | 'studio'
      dockT = null,
      dockGap = 52,
      darkBg = true,
      alpha = 1,
    } = opts;
    if (progress <= 0.005 || alpha <= 0.001) return;
    const lut = arcLut(P, 220);
    const L = lut.total;
    const maxS = L * clamp(progress);
    const gapCenter = dockT !== null ? dockT * L : -9999;

    g.save();
    g.globalAlpha *= clamp(alpha);
    const count = Math.floor(L / pitch);

    // Subtle hydrophobic band clamped strictly to rendered lipid range & split cleanly around GPCR dock
    if (style !== 'blueprint' && count > 1) {
      const sFirst = 0.5 * pitch;
      const sLast = Math.min(maxS, (count - 0.5) * pitch);
      const segments =
        dockT !== null && dockGap > 2
          ? [[sFirst, Math.min(sLast, gapCenter - dockGap)], [Math.max(sFirst, gapCenter + dockGap), sLast]]
          : [[sFirst, sLast]];

      g.fillStyle = style === 'editorial' ? 'rgba(148, 163, 184, 0.16)' : 'rgba(52, 211, 153, 0.12)';
      for (const [segA, segB] of segments) {
        if (segB - segA < 6) continue;
        const steps = Math.max(8, Math.round((segB - segA) / 10));
        const topPts = [], botPts = [];
        for (let i = 0; i <= steps; i++) {
          const s = lerp(segA, segB, i / steps);
          const u = lut.uAt(s);
          const pt = cubicPt(P, u);
          const [tx, ty] = cubicTan(P, u);
          const nx = -ty, ny = tx;
          topPts.push([pt[0] + nx * (halfThick - headR * 0.6), pt[1] + ny * (halfThick - headR * 0.6)]);
          botPts.push([pt[0] - nx * (halfThick - headR * 0.6), pt[1] - ny * (halfThick - headR * 0.6)]);
        }
        g.beginPath();
        g.moveTo(topPts[0][0], topPts[0][1]);
        for (let i = 1; i < topPts.length; i++) g.lineTo(topPts[i][0], topPts[i][1]);
        for (let i = botPts.length - 1; i >= 0; i--) g.lineTo(botPts[i][0], botPts[i][1]);
        g.closePath();
        g.fill();
      }
    }

    for (let k = 0; k < count; k++) {
      const s = (k + 0.5) * pitch;
      if (s > maxS) break;
      if (Math.abs(s - gapCenter) < dockGap) continue;
      const a = A((maxS - s) / 42);
      if (a <= 0.01) continue;

      const u = lut.uAt(s);
      const pt = cubicPt(P, u);
      const [tx, ty] = cubicTan(P, u);
      const nx = -ty, ny = tx;

      for (const side of [-1, 1]) {
        const hx = pt[0] + side * nx * halfThick;
        const hy = pt[1] + side * ny * halfThick;

        g.strokeStyle = darkBg
          ? `rgba(176, 198, 218, ${(0.56 * a).toFixed(3)})`
          : style === 'editorial'
            ? '#64748B'
            : '#475569';
        g.lineWidth = style === 'editorial' ? 1.45 : 1.75;
        g.lineCap = 'round';
        for (const off of [-0.42, 0.42]) {
          const sx = hx - side * nx * (headR * 0.9) + tx * headR * off;
          const sy = hy - side * ny * (headR * 0.9) + ty * headR * off;
          const ex = pt[0] + side * nx * 3.5 + tx * headR * off * 0.8;
          const ey = pt[1] + side * ny * 3.5 + ty * headR * off * 0.8;
          const mx = (sx + ex) * 0.5 + tx * (off > 0 ? 2.4 : -2.4);
          const my = (sy + ey) * 0.5 + ty * (off > 0 ? 2.4 : -2.4);
          g.beginPath();
          g.moveTo(sx, sy);
          g.quadraticCurveTo(mx, my, ex, ey);
          g.stroke();
        }

        const r = headR * (0.4 + 0.6 * a);
        g.beginPath();
        g.arc(hx, hy, r, 0, Math.PI * 2);
        if (style === 'editorial') {
          g.fillStyle = '#CBD5E1';
          g.fill();
          g.strokeStyle = '#334155';
          g.lineWidth = 1.3;
          g.stroke();
        } else if (style === 'studio') {
          const gr = g.createRadialGradient(hx - r * 0.32, hy - r * 0.32, r * 0.1, hx, hy, r);
          gr.addColorStop(0, '#A7F3D0');
          gr.addColorStop(0.55, '#10B981');
          gr.addColorStop(1, '#065F46');
          g.fillStyle = gr;
          g.fill();
          g.strokeStyle = darkBg ? '#6EE7B7' : '#064E3B';
          g.lineWidth = 1.1;
          g.stroke();
        } else {
          const gr = g.createRadialGradient(hx - r * 0.3, hy - r * 0.3, r * 0.1, hx, hy, r);
          gr.addColorStop(0, '#6EE7B7');
          gr.addColorStop(0.6, '#0AAC80');
          gr.addColorStop(1, '#064E3B');
          g.fillStyle = gr;
          g.fill();
          g.strokeStyle = `rgba(167, 243, 208, ${(0.72 * a).toFixed(3)})`;
          g.lineWidth = 1.05;
          g.stroke();
        }
      }
    }
    g.restore();
    return lut;
  }

  // Parametric B-DNA double helix (10.5 bp/turn, 130 deg groove phase, depth-sorted crossings + cylindrical crest highlight)
  function drawBDna(x0, y0, length, turns, amp, progress = 1, phaseShift = 0) {
    if (progress <= 0.005) return;
    const maxX = length * clamp(progress);
    const lambda = length / turns; // 176 px per turn (4 turns = 704 px)
    const omega = (Math.PI * 2) / lambda;
    const groove = (130 * Math.PI) / 180;
    const rungStep = lambda / 10.5;

    g.save();
    const nRungs = Math.floor(maxX / rungStep);
    for (let k = 0; k <= nRungs; k++) {
      const dx = k * rungStep;
      const x = x0 + dx;
      const y1 = y0 + amp * Math.sin(omega * dx + phaseShift);
      const y2 = y0 + amp * Math.sin(omega * dx + phaseShift + groove);
      if (Math.abs(y2 - y1) < 10) continue;
      const ym = (y1 + y2) * 0.5;
      const dir = Math.sign(y2 - y1);
      g.lineWidth = 2.4;
      g.lineCap = 'round';
      g.strokeStyle = 'rgba(110, 231, 183, 0.58)';
      g.beginPath(); g.moveTo(x, y1 + dir * 4); g.lineTo(x, ym - dir * 3); g.stroke();
      g.strokeStyle = 'rgba(148, 163, 184, 0.62)';
      g.beginPath(); g.moveTo(x, y2 - dir * 4); g.lineTo(x, ym + dir * 3); g.stroke();
    }

    const step = 4;
    for (let dx = 0; dx < maxX; dx += step) {
      const dx1 = Math.min(dx + step, maxX);
      const xm = dx + (dx1 - dx) * 0.5;
      const z1 = Math.cos(omega * xm + phaseShift);
      const z2 = Math.cos(omega * xm + phaseShift + groove);
      const s1a = y0 + amp * Math.sin(omega * dx + phaseShift);
      const s1b = y0 + amp * Math.sin(omega * dx1 + phaseShift);
      const s2a = y0 + amp * Math.sin(omega * dx + phaseShift + groove);
      const s2b = y0 + amp * Math.sin(omega * dx1 + phaseShift + groove);

      const order = z1 < z2
        ? [[s1a, s1b, '#38BDF8', '#BAE6FD', false], [s2a, s2b, '#34D399', '#A7F3D0', true]]
        : [[s2a, s2b, '#34D399', '#A7F3D0', false], [s1a, s1b, '#38BDF8', '#BAE6FD', true]];

      for (const [ya, yb, col, hiCol, isFront] of order) {
        if (isFront && Math.abs(s1a - s2a) < 16) {
          g.strokeStyle = COL.obsidian;
          g.lineWidth = 10.5;
          g.lineCap = 'round';
          g.beginPath(); g.moveTo(x0 + dx, ya); g.lineTo(x0 + dx1, yb); g.stroke();
        }
        g.strokeStyle = col;
        g.globalAlpha = isFront ? 0.96 : 0.62;
        g.lineWidth = isFront ? 4.4 : 3.5;
        g.lineCap = 'round';
        g.beginPath(); g.moveTo(x0 + dx, ya); g.lineTo(x0 + dx1, yb); g.stroke();

        // Sculptural cylindrical specular crest on front strand
        if (isFront) {
          g.strokeStyle = hiCol;
          g.globalAlpha = 0.72;
          g.lineWidth = 1.2;
          g.beginPath();
          g.moveTo(x0 + dx - 0.8, ya - 0.8);
          g.lineTo(x0 + dx1 - 0.8, yb - 0.8);
          g.stroke();
        }
      }
    }
    g.restore();
  }

  // Architectural blueprint viewport grid with major/minor cadence & subtle `+` intersection pips
  function drawBlueprintGrid(x, y, w, h, alpha = 1) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.beginPath(); g.rect(x, y, w, h); g.clip();

    // Minor 48 px lines
    g.strokeStyle = 'rgba(52, 211, 153, 0.036)';
    g.lineWidth = 1;
    for (let gx = x; gx <= x + w; gx += 48) {
      g.beginPath(); g.moveTo(Math.round(gx) + 0.5, y); g.lineTo(Math.round(gx) + 0.5, y + h); g.stroke();
    }
    for (let gy = y; gy <= y + h; gy += 48) {
      g.beginPath(); g.moveTo(x, Math.round(gy) + 0.5); g.lineTo(x + w, Math.round(gy) + 0.5); g.stroke();
    }

    // Major 192 px lines + subtle vertex `+` pips
    g.strokeStyle = 'rgba(52, 211, 153, 0.085)';
    g.lineWidth = 1;
    for (let gx = x + 48; gx < x + w; gx += 192) {
      g.beginPath(); g.moveTo(Math.round(gx) + 0.5, y); g.lineTo(Math.round(gx) + 0.5, y + h); g.stroke();
    }
    for (let gy = y + 48; gy < y + h; gy += 192) {
      g.beginPath(); g.moveTo(x, Math.round(gy) + 0.5); g.lineTo(x + w, Math.round(gy) + 0.5); g.stroke();
    }
    g.strokeStyle = 'rgba(110, 231, 183, 0.16)';
    for (let gx = x + 48; gx < x + w; gx += 192) {
      for (let gy = y + 48; gy < y + h; gy += 192) {
        g.beginPath(); g.moveTo(gx - 3.5, gy); g.lineTo(gx + 3.5, gy); g.stroke();
        g.beginPath(); g.moveTo(gx, gy - 3.5); g.lineTo(gx, gy + 3.5); g.stroke();
      }
    }

    // Soft outer vignette so the grid floats organically in obsidian space
    const vig = g.createRadialGradient(x + w * 0.5, y + h * 0.5, Math.min(w, h) * 0.25, x + w * 0.5, y + h * 0.5, Math.max(w, h) * 0.65);
    vig.addColorStop(0, 'rgba(7, 9, 13, 0)');
    vig.addColorStop(1, 'rgba(7, 9, 13, 0.72)');
    g.fillStyle = vig;
    g.fillRect(x, y, w, h);
    g.restore();

    // Corner registration crosshairs
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.strokeStyle = '#4B5B6E';
    g.lineWidth = 1.5;
    for (const cx of [x, x + w]) {
      for (const cy of [y, y + h]) {
        g.beginPath(); g.moveTo(cx - 10, cy); g.lineTo(cx + 10, cy); g.stroke();
        g.beginPath(); g.moveTo(cx, cy - 10); g.lineTo(cx, cy + 10); g.stroke();
      }
    }
    g.restore();
  }

  function drawContain(im, x, y, w, h, pad = 0) {
    const bw = w - pad * 2, bh = h - pad * 2;
    const sc = Math.min(bw / im.naturalWidth, bh / im.naturalHeight);
    const dw = im.naturalWidth * sc, dh = im.naturalHeight * sc;
    const dx = x + (w - dw) * 0.5, dy = y + (h - dh) * 0.5;
    g.drawImage(im, dx, dy, dw, dh);
    return { dx, dy, dw, dh };
  }

  function drawCheckPath(ctx, cx, cy, size, color, lineWidth = 4) {
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(cx - size * 0.42, cy + size * 0.04);
    ctx.lineTo(cx - size * 0.12, cy + size * 0.34);
    ctx.lineTo(cx + size * 0.44, cy - size * 0.32);
    ctx.stroke();
    ctx.restore();
  }

  // Load all verified pure-SVG assets before frame 0
  const IM = {};
  async function initAssets() {
    const list = [
      'ed01.svg', 'ed02.svg', 'ed03.svg', 'ed04.svg', 'ed05.svg', 'ed06.svg', 'ed04_loupe.svg',
      'crispri_full.svg', 'crispri_panel.svg',
      'crispri_i0.svg', 'crispri_i1.svg', 'crispri_i2.svg', 'crispri_i3.svg', 'crispri_i4.svg',
      'crispri_c0.svg', 'crispri_c1.svg', 'crispri_c2.svg', 'crispri_c3.svg',
      'crispri_t0.svg', 'crispri_t1.svg', 'crispri_t2.svg', 'crispri_t3.svg', 'crispri_t4.svg',
      'ed_mito.svg', 'st_mito.svg', 'ed_plate.svg', 'st_plate.svg', 'ed_pipette.svg', 'st_pipette.svg', 'gpcr.svg',
      'ci0.svg', 'ci1.svg', 'ci2.svg', 'ci3.svg', 'ci4.svg',
    ];
    await Promise.all(list.map(async (k) => { IM[k] = await loadImg(k); }));
  }

  // =========================================================================
  // ACT I (0–390, 0.0–6.5 s): Identify the tool — Emerald mark, bilayer + GPCR + B-DNA,
  // clean hero poster at f120 (2.00 s), calmer 3.8 s BioRender alternative hold (f150..378)
  // =========================================================================
  function renderAct1(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    // Subtle atmospheric emerald studio glow on right drafting bay (gated cleanly at f0)
    const openU = arr(f, 0, 18);
    const bgGlow = g.createRadialGradient(1372, 480, 40, 1372, 480, 620);
    bgGlow.addColorStop(0, `rgba(16, 185, 129, ${(0.085 * openU).toFixed(4)})`);
    bgGlow.addColorStop(0.55, `rgba(56, 189, 248, ${(0.025 * openU).toFixed(4)})`);
    bgGlow.addColorStop(1, 'rgba(7, 9, 13, 0)');
    g.fillStyle = bgGlow;
    g.fillRect(0, 0, W, H);

    // Right blueprint bay (920, 96, 904, 888)
    drawBlueprintGrid(920, 96, 904, 888, arr(f, 0, 22));

    // Mark reveal (112 px centered at 176, 190) + `FigSmith` J134/700 (120, 410)
    const markEnter = arr(f, 0, 22);
    const pointLeft = f >= 8;
    drawFigSmithMark(176, 190, 112, {
      alpha: markEnter,
      arcRotRad: (1 - markEnter) * 0.28,
      showCenterDot: !pointLeft,
      glow: 0.65 * markEnter,
    });
    drawJ('FigSmith', 120, 410 + 24 * (1 - markEnter), 134, 700, COL.ice, 'left', markEnter);

    // Bilayer spine: exact cubic (978,482) via (1110, 326->250), (1540,688) to (1770,386)
    const bendU = S(f, 44, 82);
    const c1y = lerp(326, 250, bendU);
    const Pmem = [[978, 482], [1110, c1y], [1540, 688], [1770, 386]];

    // Synchronize membrane gap opening smoothly with GPCR arrival at f72..82 (zero lipid overlap!)
    const draftU = S(f, 10, 46);
    const dockGapAnim = f >= 72 ? 48 * arr(f, 72, 10) : 0;
    const lut = drawBilayer(Pmem, {
      progress: draftU,
      pitch: 17.5,
      halfThick: 24,
      headR: 6.0,
      style: 'blueprint',
      dockT: f >= 72 ? 0.27 : null,
      dockGap: dockGapAnim,
      darkBg: true,
    });

    // Both Bezier tangent handles (P0->P1 and P3->P2) during vector manipulation f24..102 (spotless before poster f120!)
    if (f >= 24 && f < 104) {
      const hAlpha = S(f, 24, 38) * (1 - S(f, 84, 104));
      g.save();
      g.globalAlpha = hAlpha;
      g.strokeStyle = COL.mint;
      g.lineWidth = 2;
      g.setLineDash([6, 5]);
      g.beginPath(); g.moveTo(Pmem[0][0], Pmem[0][1]); g.lineTo(Pmem[1][0], Pmem[1][1]); g.stroke();
      g.beginPath(); g.moveTo(Pmem[3][0], Pmem[3][1]); g.lineTo(Pmem[2][0], Pmem[2][1]); g.stroke();
      g.setLineDash([]);
      g.fillStyle = COL.obsidian;
      g.strokeStyle = COL.mint;
      g.lineWidth = 2;
      for (const [ax, ay] of [Pmem[0], Pmem[3]]) {
        g.fillRect(ax - 4, ay - 4, 8, 8);
        g.strokeRect(ax - 4, ay - 4, 8, 8);
      }
      for (const [hx, hy] of [Pmem[1], Pmem[2]]) {
        g.beginPath(); g.arc(hx, hy, 5.5, 0, Math.PI * 2); g.fill(); g.stroke();
      }
      g.restore();
      if (f >= 44 && f < 102) {
        emitGlowDot(Pmem[1][0], Pmem[1][1], 7.5, COL.mint, hAlpha, 38, 1.9);
      }
    }

    // Dock GPCR receptor (`niaid_651.svg`, US-Gov-PD) at t = 0.27 perpendicular to membrane normal at f72..84
    if (f >= 72 && lut) {
      const dockU = arr(f, 72, 12);
      const u = lut.uAt(0.27 * lut.total);
      const pt = cubicPt(Pmem, u);
      const [tx, ty] = cubicTan(Pmem, u);
      const angle = Math.atan2(ty, tx);
      g.save();
      g.globalAlpha = dockU;
      g.translate(pt[0], pt[1]);
      g.rotate(angle);
      const sc = lerp(0.88, 1.0, dockU);
      g.scale(sc, sc);
      g.drawImage(IM['gpcr.svg'], -60, -64, 120, 128);
      g.restore();
    }

    // Trace B-DNA from (1020, 730) to (1724, 730): 4 turns of 176 px, ±52 px amplitude (f44..104, complete well before f120!)
    const dnaU = S(f, 44, 104);
    drawBDna(1020, 730, 704, 4, 52, dnaU, 0.35);

    // Sub-beats copy (strictly NO overlapping headlines; poster at f120 has ZERO competitor text!)
    if (f >= 44 && f < 150) {
      const u1 = arr(f, 44, 14);
      const u2 = arr(f, 54, 14);
      drawJ('Biological figures.', 120, 535 + 24 * (1 - u1), 72, 700, COL.ice, 'left', u1);
      drawJ('Editable vectors.', 120, 625 + 24 * (1 - u2), 72, 700, COL.mint, 'left', u2);
    } else if (f >= 150 && f < 378) {
      // Calmer 3.80 s readable hold (cleared cleanly before shutter at f378..390)
      drawJ('An alternative to BioRender', 120, 535, 50, 600, COL.ice, 'left', 1);
      drawJ('for biological figures.', 120, 601, 50, 600, COL.ice, 'left', 1);
      drawJ('No affiliation or endorsement.', 120, 699, 34, 500, COL.secondary, 'left', 1);
      drawM('B-DNA · 10.5 bp/turn', 1372, 862, 26, COL.secondary, 'center', 1);
    }

    // Moving green point throughline in Act I — snapped cleanly onto the exact spline centerline!
    const midPt = lut ? cubicPt(Pmem, lut.uAt(0.50 * lut.total)) : [1372, 470];
    if (f < 44) {
      const pu = S(f, 0, 44);
      const [px, py] = cubicPt([[176, 190], [470, 80], [850, 140], midPt], pu);
      emitGlowDot(px, py, 8.5, COL.mint, arr(f, 0, 10), 44, 1.9);
    } else if (f < 150) {
      if (f >= 82) {
        emitGlowDot(midPt[0], midPt[1], 7.5, COL.mint, 0.92, 34, 1.8);
      }
    } else if (f < 378 && lut) {
      const gu = S(f, 150, 222);
      const u = lut.uAt(lerp(0.50, 0.92, gu) * lut.total);
      const [px, py] = cubicPt(Pmem, u);
      emitGlowDot(px, py, 7.5, COL.mint, 0.95, 36, 1.8);
    }
  }

  // =========================================================================
  // ACT II (390–900, 6.5–15.0 s): Draw and measure —
  //   2A (f390..522, 2.2 s): 2,020 illustrations · 48 templates 6-figure grid
  //   2B (f522..684, 2.7 s): Editorial Flat <-> Studio 3D diagonal wipe (all 4 CC0/PD specimens)
  //   2C (f684..888, 3.4 s): 16 layout presets + Swiss caliper + Okabe-Ito CVD + 3x vector loupe
  //   Shutter (f888..900)
  // =========================================================================
  function renderAct2(f) {
    g.fillStyle = COL.desk;
    g.fillRect(0, 0, W, H);

    if (f < 522) {
      // 390..522 (2.20 s): 6 real Editorial Flat pure-SVG sheets (ed01..06.svg) in 3x2 grid
      const enter = arr(f, 390, 14);
      drawJ('2,020 illustrations', 120, 184 + 24 * (1 - enter), 82, 700, COL.ink, 'left', enter);
      drawM('48 templates', 1800, 174 + 24 * (1 - enter), 32, COL.graphite, 'right', enter);

      for (let idx = 0; idx < 6; idx++) {
        const c = idx % 3, r = Math.floor(idx / 3);
        const startF = 396 + c * 5 + r * 6;
        const u = arr(f, startF, 14);
        if (u <= 0.001) continue;
        const bx = 144 + 552 * c;
        const by = 236 + 362 * r;
        const bw = 528, bh = 338;
        const sc = lerp(0.976, 1.0, u);
        const dy = 28 * (1 - u);

        g.save();
        g.globalAlpha = u;
        g.translate(bx + bw * 0.5, by + bh * 0.5 + dy);
        g.scale(sc, sc);
        g.shadowColor = 'rgba(17, 24, 32, 0.10)';
        g.shadowBlur = 22;
        g.shadowOffsetY = 8;
        g.fillStyle = COL.paper;
        g.beginPath(); g.roundRect(-bw * 0.5, -bh * 0.5, bw, bh, 8); g.fill();
        g.shadowColor = 'transparent';
        g.strokeStyle = '#DCE1E8';
        g.lineWidth = 1.5;
        g.stroke();
        drawContain(IM[`ed0${idx + 1}.svg`], -bw * 0.5, -bh * 0.5, bw, bh, 12);
        g.restore();
      }
      return;
    }

    if (f < 684) {
      // 522..684 (2.70 s): Editorial Flat <-> Studio 3D diagonal sweep on white specimen sheet (120,240,1680,630)
      drawJ('2,020 illustrations', 120, 184, 82, 700, COL.ink, 'left', 1);

      const sweepU = S(f, 576, 618); // 0.90 s Flat hold -> 0.70 s calm diagonal wipe -> 1.10 s Studio 3D hold
      const flatActive = sweepU < 0.5;
      drawJ('Editorial Flat', 1315, 169, 32, 600, flatActive ? COL.ink : '#7B8794', 'center', 1);
      drawJ('Studio 3D', 1650, 169, 32, 600, !flatActive ? COL.ink : '#7B8794', 'center', 1);

      // 4 px emerald underline sliding cleanly between labels
      const ulX = lerp(1315, 1650, sweepU);
      const ulW = lerp(196, 152, sweepU);
      g.fillStyle = COL.accentLight;
      g.fillRect(Math.round(ulX - ulW * 0.5), 184, Math.round(ulW), 4);

      // Pure white specimen canvas elevation shadow + rounded fill
      g.save();
      g.shadowColor = 'rgba(17, 24, 32, 0.08)';
      g.shadowBlur = 26;
      g.shadowOffsetY = 10;
      g.fillStyle = COL.paper;
      g.beginPath(); g.roundRect(120, 240, 1680, 630, 8); g.fill();
      g.restore();

      const drawStageArt = (isStudio) => {
        // Mitochondrion centered at (530, 545), 500 px square (CC0 pair)
        g.drawImage(IM[isStudio ? 'st_mito.svg' : 'ed_mito.svg'], 530 - 250, 545 - 250, 500, 500);
        // Bilayer + docked GPCR centered at (1240, 446), full 840 px width (x: 820..1660)
        const P2 = [[820, 466], [1050, 392], [1430, 506], [1660, 424]];
        const lut2 = drawBilayer(P2, {
          progress: 1,
          pitch: 18,
          halfThick: 22,
          headR: 5.8,
          style: isStudio ? 'studio' : 'editorial',
          dockT: 0.48,
          dockGap: 46,
          darkBg: false,
        });
        if (lut2) {
          const u = lut2.uAt(0.48 * lut2.total);
          const pt = cubicPt(P2, u);
          const [tx, ty] = cubicTan(P2, u);
          g.save();
          g.translate(pt[0], pt[1]);
          g.rotate(Math.atan2(ty, tx));
          g.drawImage(IM['gpcr.svg'], -52, -56, 104, 112);
          g.restore();
        }
        // 96-well plate (1100, 721) and micropipette (1440, 721) — both verified CC0 Editorial/Studio pairs!
        g.drawImage(IM[isStudio ? 'st_plate.svg' : 'ed_plate.svg'], 1100 - 101, 721 - 101, 202, 202);
        g.drawImage(IM[isStudio ? 'st_pipette.svg' : 'ed_pipette.svg'], 1440 - 101, 721 - 101, 202, 202);
      };

      // Clip ALL art cleanly to the rounded specimen card
      g.save();
      g.beginPath(); g.roundRect(120, 240, 1680, 630, 8); g.clip();
      if (sweepU >= 0.999) {
        drawStageArt(true);
      } else {
        drawStageArt(false);
        if (sweepU > 0.001) {
          const cxSweep = lerp(120 - 64, 1800 + 64, sweepU);
          const xTop = cxSweep + 0.18 * (240 - 555);
          const xBot = cxSweep + 0.18 * (870 - 555);
          g.save();
          g.beginPath();
          g.moveTo(120, 240);
          g.lineTo(xTop, 240);
          g.lineTo(xBot, 870);
          g.lineTo(120, 870);
          g.closePath();
          g.clip();
          g.fillStyle = COL.paper;
          g.fillRect(120, 240, 1680, 630);
          drawStageArt(true);
          g.restore();

          em.save();
          em.beginPath(); em.roundRect(120, 240, 1680, 630, 8); em.clip();
          emitGlowLine(xTop, 240, xBot, 870, COL.mint, 3.0, 1, 16, 'butt');
          em.restore();
          drawPaperFocalPin(cxSweep, 555, 1);
        }
      }
      g.restore();

      g.save();
      g.strokeStyle = '#D5DCE4';
      g.lineWidth = 1.5;
      g.beginPath(); g.roundRect(120, 240, 1680, 630, 8); g.stroke();
      g.restore();
      return;
    }

    // 684..888 (3.40 s): 16 layout presets + Swiss millimeter caliper + Okabe-Ito CVD preview + true-vector 3x loupe
    const activeIdx = f < 732 ? 0 : f < 780 ? 1 : 2;
    const widthsMm = [183, 184, 174];
    const presetImgs = [IM['ed01.svg'], IM['ed03.svg'], IM['ed04.svg']];
    const presetNativeH = [116, 112, 112];

    let curMm = 183;
    if (f >= 732 && f < 780) curMm = lerp(183, 184, S(f, 732, 744));
    else if (f >= 780) curMm = lerp(184, 174, S(f, 780, 792));

    if (f < 888) {
      const enter = arr(f, 684, 14);
      drawJ('16 layout presets', 120, 178 + 24 * (1 - enter), 70, 700, COL.ink, 'left', enter);

      const rows = [
        ['Nature 2-col · 183 mm', 396],
        ['Science 3-col · 184 mm', 514],
        ['Cell 2-col · 174 mm', 632],
      ];
      rows.forEach(([txt, y], i) => {
        const on = i === activeIdx;
        if (on) {
          g.fillStyle = COL.accentLight;
          g.fillRect(96, y - 28, 6, 36);
        }
        drawM(txt, 120, y, 30, on ? COL.ink : '#6B7785', 'left', 1);
      });

      // Okabe-Ito + `CVD preview` (swatches morph smoothly under Viénot 1999 deuteranopia matrix f838..858)
      if (f >= 804) {
        const cvdEnter = arr(f, 804, 14);
        const deutanU = S(f, 838, 858);
        drawJ('Okabe-Ito', 120, 790 + 18 * (1 - cvdEnter), 38, 600, COL.ink, 'left', cvdEnter);
        drawM(
          'CVD preview',
          120,
          845 + 18 * (1 - cvdEnter),
          26,
          deutanU > 0.5 ? COL.accentLight : COL.graphite,
          'left',
          cvdEnter,
        );
        const okabe = ['#0072B2', '#E69F00', '#009E73', '#CC79A7', '#56B4E9', '#D55E00'];
        okabe.forEach((hex, k) => {
          const swCol = deutanU > 0.001 ? mixHex(hex, simDeutanHex(hex), deutanU) : hex;
          g.save();
          g.globalAlpha = cvdEnter;
          g.fillStyle = swCol;
          g.beginPath();
          g.roundRect(120 + k * 66, 880, 56, 30, 5);
          g.fill();
          g.strokeStyle = 'rgba(17, 24, 32, 0.16)';
          g.lineWidth = 1;
          g.stroke();
          g.restore();
        });
      }
    }

    // Active real pure-SVG figure centered at (1248, 550), scaled EXACTLY 6 px/mm
    const snapStart = activeIdx === 0 ? 684 : activeIdx === 1 ? 732 : 780;
    const snapU = arr(f, snapStart, 12);
    const sheetW = widthsMm[activeIdx] * 6;
    const sheetH = presetNativeH[activeIdx] * 6;
    const sheetTop = Math.round(550 - sheetH * 0.5);
    const sheetBot = Math.round(550 + sheetH * 0.5);

    g.save();
    const sc = lerp(0.976, 1.0, snapU);
    const dy = 20 * (1 - snapU);
    g.translate(1248, 550 + dy);
    g.scale(sc, sc);
    g.shadowColor = 'rgba(17, 24, 32, 0.10)';
    g.shadowBlur = 24;
    g.shadowOffsetY = 8;
    g.fillStyle = COL.paper;
    g.fillRect(-sheetW * 0.5, -sheetH * 0.5, sheetW, sheetH);
    g.shadowColor = 'transparent';
    g.drawImage(presetImgs[activeIdx], -sheetW * 0.5, -sheetH * 0.5, sheetW, sheetH);
    g.strokeStyle = '#CFD8E3';
    g.lineWidth = 1.5;
    g.strokeRect(-sheetW * 0.5, -sheetH * 0.5, sheetW, sheetH);

    // Subtle source target reticle on ed04 during 3x loupe
    if (activeIdx === 2 && f >= 804 && f < 888) {
      const lU = arr(f, 804, 14);
      const rx = -sheetW * 0.5 + 128.8 * 6 - 44;
      const ry = -sheetH * 0.5 + 69.7 * 6 - 44;
      g.strokeStyle = `rgba(0, 102, 78, ${(0.34 * lU).toFixed(3)})`;
      g.lineWidth = 1.5;
      g.strokeRect(rx, ry, 88, 88);
    }

    // Crisp 12 px `#00664E` architectural corner L-brackets around the sheet
    g.strokeStyle = COL.accentLight;
    g.lineWidth = 2;
    const br = 12;
    for (const sx of [-1, 1]) {
      for (const sy of [-1, 1]) {
        const cx = sx * sheetW * 0.5, cy = sy * sheetH * 0.5;
        g.beginPath();
        g.moveTo(cx - sx * br, cy); g.lineTo(cx, cy); g.lineTo(cx, cy - sy * br);
        g.stroke();
      }
    }
    g.restore();

    // Precision Swiss millimeter caliper jaws at x = 1248 ± 3 * curMm (guides stop 4 px clear of sheet!)
    const jawL = 1248 - 3 * curMm;
    const jawR = 1248 + 3 * curMm;
    g.save();
    g.strokeStyle = COL.accentLight;
    g.lineWidth = 2.2;
    g.beginPath(); g.moveTo(jawL, 190); g.lineTo(jawR, 190); g.stroke();
    g.beginPath(); g.moveTo(jawL, 174); g.lineTo(jawL, 206); g.stroke();
    g.beginPath(); g.moveTo(jawR, 174); g.lineTo(jawR, 206); g.stroke();

    // Subtle 10 mm (60 px) micrometer scale ticks along the y=190 rail
    g.strokeStyle = 'rgba(0, 102, 78, 0.42)';
    g.lineWidth = 1.2;
    for (let tx = jawL + 60; tx < jawR - 10; tx += 60) {
      if (Math.abs(tx - 1248) < 104) continue;
      g.beginPath(); g.moveTo(tx, 190); g.lineTo(tx, 196); g.stroke();
    }

    // Vertical dashed guides above & below sheet (4 px clear of card edges)
    g.strokeStyle = 'rgba(0, 102, 78, 0.34)';
    g.lineWidth = 1.6;
    g.setLineDash([5, 5]);
    g.beginPath();
    g.moveTo(jawL, 208); g.lineTo(jawL, sheetTop - 4);
    g.moveTo(jawL, sheetBot + 4); g.lineTo(jawL, 910);
    g.moveTo(jawR, 208); g.lineTo(jawR, sheetTop - 4);
    g.moveTo(jawR, sheetBot + 4); g.lineTo(jawR, 910);
    g.stroke();
    g.setLineDash([]);

    // Knockout dimension pill centered on top rail
    g.fillStyle = COL.desk;
    g.fillRect(1248 - 96, 168, 192, 42);
    g.restore();
    drawM(`${curMm.toFixed(0)} mm`, 1248, 199, 26, COL.accentLight, 'center', 1);
    if (f < 888) {
      drawPaperFocalPin(jawR, 190, 1);
    }

    // True-Vector 3x Circular Loupe on ed04 (f804..888), radius 132 at (1400, 554)
    if (f >= 804 && f < 888) {
      const lU = arr(f, 804, 14);
      const cx = 1400, cy = 554, r = 132 * lerp(0.84, 1.0, lU);

      g.save();
      g.globalAlpha = lU;
      g.shadowColor = 'rgba(17, 24, 32, 0.28)';
      g.shadowBlur = 28;
      g.shadowOffsetY = 10;
      g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fillStyle = COL.paper; g.fill();
      g.shadowColor = 'transparent';

      g.save();
      g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.clip();
      g.imageSmoothingEnabled = true;
      g.imageSmoothingQuality = 'high';
      g.drawImage(IM['ed04_loupe.svg'], cx - r, cy - r, r * 2, r * 2);

      const sheen = g.createRadialGradient(cx - r * 0.35, cy - r * 0.35, r * 0.05, cx, cy, r);
      sheen.addColorStop(0, 'rgba(255, 255, 255, 0.14)');
      sheen.addColorStop(0.55, 'rgba(255, 255, 255, 0)');
      sheen.addColorStop(0.92, 'rgba(17, 24, 32, 0.04)');
      sheen.addColorStop(1, 'rgba(17, 24, 32, 0.10)');
      g.fillStyle = sheen;
      g.fillRect(cx - r, cy - r, r * 2, r * 2);
      g.restore();

      g.strokeStyle = COL.ink;
      g.lineWidth = 3.5;
      g.beginPath(); g.arc(cx, cy, r + 1.5, 0, Math.PI * 2); g.stroke();
      g.strokeStyle = COL.accentLight;
      g.lineWidth = 2;
      g.beginPath(); g.arc(cx, cy, r + 5.5, 0, Math.PI * 2); g.stroke();
      g.fillStyle = COL.ink;
      g.beginPath(); g.roundRect(cx - 30, cy + r - 14, 60, 28, 14); g.fill();
      g.restore();
      drawM('3×', cx, cy + r + 7, 19, COL.mintHi, 'center', lU);
    }
  }

  // =========================================================================
  // ACT III (900–1860, 15.0–31.0 s — 16 FULL SECONDS HERO CENTERPIECE!)
  //   Part A (f900..1440,  15.0–24.0 s): Bring Your Own AI Subscription + Build Figure (34 local MCP tools)
  //   Part B (f1440..1860, 24.0–31.0 s): In-App Scientific Animation Studio (Animate Figure + Motion Timeline + Live Spotlight!)
  // =========================================================================
  function spotlightPos(u) {
    const seg = clamp(u) * 5;
    const i = Math.min(4, Math.floor(seg));
    const frac = seg - i;
    if (i >= 4) return 4;
    return i + smooth((frac - 0.68) / 0.32);
  }

  function renderAct3(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    const isPartB = f >= 1440;
    const tabSlide = S(f, 1440, 1458);

    // Persistent top-right disclosure (`Animated demo · time compressed`) FULL CONTRAST throughout Act III (f900..1859)
    drawJ('FigSmith Copilot', 120, 126, 40, 700, COL.ice, 'left', 1);
    drawJ('Animated demo · time compressed', 1800, 120, 30, 600, COL.ice, 'right', 1);

    // Left Copilot Drawer (96, 152, 560, 840) & Right Studio Well (704, 152, 1120, 840)
    for (const [x, y, w, h] of [[96, 152, 560, 840], [704, 152, 1120, 840]]) {
      g.fillStyle = COL.well;
      g.beginPath(); g.roundRect(x, y, w, h, 14); g.fill();
      g.strokeStyle = COL.border;
      g.lineWidth = 2;
      g.stroke();

      const rim = g.createLinearGradient(x + 20, y, x + w - 20, y);
      rim.addColorStop(0, 'rgba(238, 246, 255, 0)');
      rim.addColorStop(0.5, 'rgba(238, 246, 255, 0.11)');
      rim.addColorStop(1, 'rgba(238, 246, 255, 0)');
      g.strokeStyle = rim;
      g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(x + 14, y + 1); g.lineTo(x + w - 14, y + 1); g.stroke();
    }

    // Subtle 24 px studio canvas dot-grid inside right well
    g.save();
    g.beginPath(); g.roundRect(706, 154, 1116, 836, 12); g.clip();
    g.fillStyle = 'rgba(148, 163, 184, 0.068)';
    for (let dx = 724; dx < 1810; dx += 24) {
      for (let dy = 174; dy < 982; dy += 24) {
        g.fillRect(dx, dy, 1.5, 1.5);
      }
    }
    g.restore();

    // --- 1. Mode Segmented Tabs: [ Build Figure | Animate Figure ] (x=112, y=170, w=528, h=46) ---
    g.fillStyle = '#080B10';
    g.beginPath(); g.roundRect(112, 170, 528, 46, 10); g.fill();
    g.strokeStyle = '#243041';
    g.lineWidth = 1.5;
    g.stroke();

    const pillX = lerp(116, 376, tabSlide);
    g.fillStyle = '#0E241C';
    g.beginPath(); g.roundRect(pillX, 174, 260, 38, 8); g.fill();
    g.strokeStyle = COL.mint;
    g.lineWidth = 1.8;
    g.stroke();
    if (f >= 1440 && f < 1468) {
      const flashA = Math.sin(iv(f, 1440, 1468) * Math.PI) * 0.55;
      emitGlowLine(pillX + 16, 174, pillX + 244, 174, COL.mint, 2.5, flashA, 14);
    }
    drawJ('Build Figure', 246, 200, 21, 600, tabSlide < 0.5 ? COL.ice : '#8897AC', 'center', 1);
    drawJ('Animate Figure', 506, 200, 21, 600, tabSlide >= 0.5 ? COL.ice : '#8897AC', 'center', 1);

    // --- 2. Prominent BYO AI Subscription Value Pill (x=112, y=228, w=528, h=40) ---
    g.fillStyle = 'rgba(16, 185, 129, 0.13)';
    g.beginPath(); g.roundRect(112, 228, 528, 40, 20); g.fill();
    g.strokeStyle = 'rgba(52, 211, 153, 0.58)';
    g.lineWidth = 1.5;
    g.stroke();
    const byoText = 'Your AI subscription · $0 FigSmith AI fees';
    const byoW = measureJ(byoText, 19, 600);
    const byoDotX = 376 - (byoW + 18) * 0.5 + 4.5;
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(byoDotX, 248, 4.5, 0, Math.PI * 2); g.fill();
    drawJ(byoText, byoDotX + 13, 255, 19, 600, COL.mintHi, 'left', 1);

    // --- 3. Prompt Input Box (x=112, y=280, w=528, h=110) ---
    const isTypingA = !isPartB && f < 1068;
    const isTypingB = isPartB && f >= 1456 && f < 1545;
    g.fillStyle = COL.lift;
    g.beginPath(); g.roundRect(112, 280, 528, 110, 10); g.fill();
    g.strokeStyle = isTypingA || isTypingB ? COL.mint : '#2B3647';
    g.lineWidth = isTypingA || isTypingB ? 2 : 1.5;
    g.stroke();

    if (!isPartB) {
      // Part A calm typing: f912..1032 (2.00 s typing) + f1032..1068 (0.60 s reading beat!)
      const line1Full = 'CRISPRi pooled screen workflow';
      const line2Full = '— Nature 2-col';
      const fullPrompt = line1Full + '\n' + line2Full;
      const typedCount = f < 912 ? 0 : f >= 1032 ? fullPrompt.length : Math.floor(iv(f, 912, 1032) * fullPrompt.length);
      const l1 = line1Full.slice(0, Math.min(typedCount, line1Full.length));
      const l2 = typedCount > line1Full.length + 1 ? line2Full.slice(0, typedCount - line1Full.length - 1) : '';
      const w1 = drawJ(l1, 128, 325, 26, 600, COL.ice, 'left', 1);
      const w2 = l2 ? drawJ(l2, 128, 363, 26, 600, COL.ice, 'left', 1) : 0;

      if (f < 1068) {
        const cx = typedCount <= line1Full.length ? 128 + w1 + 5 : 128 + w2 + 5;
        const cy = typedCount <= line1Full.length ? 299 : 337;
        g.fillStyle = COL.mint;
        g.fillRect(Math.round(cx), cy, 3, 30);
        emitGlowLine(cx + 1.5, cy, cx + 1.5, cy + 30, COL.mint, 3, 0.85, 12);
      }
    } else {
      // Part B calm typing: f1458..1530 (1.20 s typing) + f1530..1545 (0.25 s beat)
      const fadeOld = 1 - S(f, 1440, 1452);
      if (fadeOld > 0.01) {
        drawJ('CRISPRi pooled screen workflow', 128, 325, 26, 600, COL.ice, 'left', fadeOld);
        drawJ('— Nature 2-col', 128, 363, 26, 600, COL.ice, 'left', fadeOld);
      }
      if (f >= 1454) {
        const line1Full = 'Animate for a 15s paper post';
        const line2Full = '— 16:9';
        const fullPrompt = line1Full + '\n' + line2Full;
        const typedCount = f < 1458 ? 0 : f >= 1530 ? fullPrompt.length : Math.floor(iv(f, 1458, 1530) * fullPrompt.length);
        const l1 = line1Full.slice(0, Math.min(typedCount, line1Full.length));
        const l2 = typedCount > line1Full.length + 1 ? line2Full.slice(0, typedCount - line1Full.length - 1) : '';
        const w1 = drawJ(l1, 128, 325, 26, 600, COL.ice, 'left', 1);
        const w2 = l2 ? drawJ(l2, 128, 363, 26, 600, COL.ice, 'left', 1) : 0;

        if (f < 1545) {
          const cx = typedCount <= line1Full.length ? 128 + w1 + 5 : 128 + w2 + 5;
          const cy = typedCount <= line1Full.length ? 299 : 337;
          g.fillStyle = COL.mint;
          g.fillRect(Math.round(cx), cy, 3, 30);
          emitGlowLine(cx + 1.5, cy, cx + 1.5, cy + 30, COL.mint, 3, 0.85, 12);
        }
      }
    }

    // --- 4. Bottom Drawer Connection Footer (y=908..976) ---
    g.strokeStyle = '#1E2838';
    g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(112, 908); g.lineTo(640, 908); g.stroke();
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(124, 944, 4.5, 0, Math.PI * 2); g.fill();
    drawM('Claude Code · Local MCP', 138, 951, 18, COL.secondary, 'left', 1);
    drawM('34 tools', 636, 951, 18, COL.mint, 'right', 1);

    // Helper to draw a left-drawer MCP tool row + comet pulse into right studio well
    const drawToolRows = (rows, fadeMult = 1) => {
      if (fadeMult <= 0.005) return;
      const visibleCount = rows.filter((r) => f >= r.start).length;
      if (visibleCount >= 2) {
        g.save();
        g.globalAlpha = fadeMult;
        g.strokeStyle = '#1F2B3B';
        g.lineWidth = 1.5;
        g.beginPath();
        g.moveTo(620, 441 + 16);
        g.lineTo(620, 441 + 78 * (visibleCount - 1) - 16);
        g.stroke();
        g.restore();
      }
      rows.forEach((row, j) => {
        if (f < row.start) return;
        const topY = 412 + 78 * j;
        const baseY = 450 + 78 * j;
        const dotY = topY + 29;
        const active = f >= row.start && f < row.end;
        const done = f >= row.end;
        const uIn = arr(f, row.start, 8) * fadeMult;

        g.save();
        g.globalAlpha = uIn;
        g.fillStyle = active ? '#121C26' : '#0E131B';
        g.beginPath(); g.roundRect(112, topY, 528, 58, 9); g.fill();
        if (active) {
          g.save();
          g.beginPath(); g.roundRect(112, topY, 528, 58, 9); g.clip();
          const wash = g.createLinearGradient(112, 0, 420, 0);
          wash.addColorStop(0, 'rgba(52, 211, 153, 0.10)');
          wash.addColorStop(1, 'rgba(52, 211, 153, 0)');
          g.fillStyle = wash;
          g.fillRect(112, topY, 528, 58);
          g.fillStyle = COL.mint;
          g.fillRect(112, topY, 3, 58);
          g.restore();
        }
        g.strokeStyle = active ? COL.mint : '#243040';
        g.lineWidth = active ? 2 : 1.5;
        g.stroke();
        g.restore();

        drawM(row.label, 128, baseY, 24, active ? COL.ice : COL.secondary, 'left', uIn);
        if (active) {
          emitGlowDot(620, dotY, 6.2, COL.mint, uIn, 24, 2.0);
        } else if (done) {
          g.save();
          g.globalAlpha = uIn;
          drawCheckPath(g, 620, dotY, 17, COL.mint, 2.8);
          g.restore();
        }
      });
    };

    const drawComets = (rows) => {
      rows.forEach((row, j) => {
        if (f < row.start || f >= row.start + 30) return;
        const srcY = 441 + 78 * j;
        const [tx, ty] = row.target;
        const P = [[620, srcY], [700, srcY], [tx - 80, ty - 64], [tx, ty]];

        if (f < row.start + 18) {
          const pu = S(f, row.start, row.start + 16);
          const [hx, hy] = cubicPt(P, pu);

          g.save();
          g.beginPath(); g.rect(620, 152, 1204, 840); g.clip();
          const trailGrd = g.createLinearGradient(620, srcY, hx, hy);
          trailGrd.addColorStop(0, 'rgba(56, 189, 248, 0.14)');
          trailGrd.addColorStop(0.55, 'rgba(56, 189, 248, 0.45)');
          trailGrd.addColorStop(1, 'rgba(52, 211, 153, 0.85)');
          g.strokeStyle = trailGrd;
          g.lineWidth = 2.6;
          g.lineCap = 'round';
          g.beginPath();
          const segs = 24;
          for (let k = 0; k <= segs; k++) {
            const s = (pu * k) / segs;
            const pt = cubicPt(P, s);
            if (k === 0) g.moveTo(pt[0], pt[1]); else g.lineTo(pt[0], pt[1]);
          }
          g.stroke();
          g.restore();

          em.save();
          em.beginPath(); em.rect(620, 152, 1204, 840); em.clip();
          const emGrd = em.createLinearGradient(620, srcY, hx, hy);
          emGrd.addColorStop(0, '#38BDF8');
          emGrd.addColorStop(1, '#34D399');
          em.strokeStyle = emGrd;
          em.lineWidth = 8;
          em.lineCap = 'round';
          em.beginPath();
          for (let k = 0; k <= segs; k++) {
            const s = Math.max(0, pu - 0.38 + (0.38 * k) / segs);
            const pt = cubicPt(P, s);
            if (k === 0) em.moveTo(pt[0], pt[1]); else em.lineTo(pt[0], pt[1]);
          }
          em.stroke();
          em.restore();

          emitGlowDot(hx, hy, 7.2, COL.mint, 1 - clamp((f - (row.start + 14)) / 4), 38, 2.0);
        }

        if (f >= row.start + 14 && f < row.start + 28) {
          emitLandingRipple(tx, ty, iv(f, row.start + 14, row.start + 28), 40, COL.mint);
        }
      });
    };

    const partARows = [
      { label: 'search_icons',         start: 1068, end: 1102, target: [856, 536] },
      { label: 'create_journal_plate', start: 1102, end: 1134, target: [760, 384] },
      { label: 'place_icon ×5',        start: 1134, end: 1214, target: [856, 512] },
      { label: 'connect_nodes ×4',     start: 1214, end: 1264, target: [958, 512] },
      { label: 'add_text_label ×5',    start: 1264, end: 1296, target: [856, 628] },
      { label: 'run_reviewer_audit',   start: 1296, end: 1344, target: [730, 360] },
    ];

    const partBRows = [
      { label: 'configure_motion',     start: 1545, end: 1567, target: [1264, 672] },
      { label: 'add_motion_beat',      start: 1567, end: 1589, target: [1060, 732] },
      { label: 'animate_nodes',        start: 1589, end: 1611, target: [1120, 796] },
      { label: 'validate_motion',      start: 1611, end: 1632, target: [1264, 434] },
    ];

    // =====================================================================
    // PART A (f900..1440): Bring Your Own AI Subscription + Build Figure
    // =====================================================================
    if (!isPartB) {
      drawToolRows(partARows, 1);

      // Phase A0 (f900..1067, 2.80 s calm hold): BYO AI Subscription Selector Card!
      if (f < 1068) {
        const cardIn = arr(f, 900, 14);
        drawJ('Bring your own AI subscription', 1264, 344 + 14 * (1 - cardIn), 38, 700, COL.ice, 'center', cardIn);
        drawJ('Connect your local CLI — zero extra AI plan.', 1264, 392 + 12 * (1 - cardIn), 24, 500, COL.mintHi, 'center', cardIn);

        // Clean 4-provider selector row (`Claude Code` active pill + Codex CLI · Gemini CLI · Local Ollama)
        const providers = [
          { name: 'Claude Code', active: true },
          { name: 'Codex CLI', active: false },
          { name: 'Gemini CLI', active: false },
          { name: 'Local Ollama', active: false },
        ];
        const gapP = 16;
        const pWidths = providers.map((p) => Math.round(measureJ(p.name, 21, 600) + (p.active ? 56 : 44)));
        const rowW = pWidths.reduce((a, b) => a + b, 0) + gapP * (providers.length - 1);
        let px = Math.round(1264 - rowW * 0.5);
        const py = 442;
        const ph = 58;

        providers.forEach((p, idx) => {
          const pw = pWidths[idx];
          g.save();
          g.globalAlpha = cardIn;
          if (p.active) {
            g.fillStyle = '#0D261D';
            g.beginPath(); g.roundRect(px, py, pw, ph, 12); g.fill();
            g.strokeStyle = COL.mint;
            g.lineWidth = 2.2;
            g.stroke();
            g.fillStyle = COL.mint;
            g.beginPath(); g.arc(px + 22, py + ph * 0.5, 5, 0, Math.PI * 2); g.fill();
            drawJ(p.name, px + 36, py + 36, 21, 600, COL.ice, 'left', cardIn);
            emitGlowDot(px + 22, py + ph * 0.5, 5.2, COL.mint, cardIn * 0.85, 22, 1.8);
          } else {
            g.fillStyle = '#111722';
            g.beginPath(); g.roundRect(px, py, pw, ph, 12); g.fill();
            g.strokeStyle = '#293548';
            g.lineWidth = 1.5;
            g.stroke();
            drawJ(p.name, px + pw * 0.5, py + 36, 21, 600, idx === 3 ? COL.mintHi : COL.secondary, 'center', cardIn);
          }
          g.restore();
          px += pw + gapP;
        });

        // Subtle divider + local MCP / privacy specs + static disclosure
        g.save();
        g.globalAlpha = cardIn;
        g.strokeStyle = '#253142';
        g.lineWidth = 1.5;
        g.beginPath(); g.moveTo(960, 550); g.lineTo(1568, 550); g.stroke();
        g.restore();

        drawM('3 privacy tiers · 34 local MCP tools', 1264, 604, 24, COL.ice, 'center', cardIn);
        drawM('127.0.0.1:47861/mcp', 1264, 648, 22, COL.mint, 'center', cardIn);
        drawJ('Provider fees may apply.', 1264, 736, 28, 500, COL.secondary, 'center', 1);
        return;
      }

      // Draw MCP comet pulses BEFORE header text (keeps type strictly above effects!)
      drawComets(partARows);

      // Active MCP session header inside right well (f >= 1068)
      drawM('Claude Code · 34 local MCP tools', 736, 206, 26, COL.ice, 'left', 1);
      drawM('127.0.0.1:47861/mcp', 736, 246, 22, COL.mint, 'left', 1);
      drawM('Local · $0 AI fees', 1792, 206, 20, COL.mintHi, 'right', 1);

      // Phase A1 (f1068..1102): Staggered 5 CC0 thumbnails from search_icons
      if (f >= 1068 && f < 1102) {
        for (let i = 0; i < 5; i++) {
          const thU = arr(f, 1070 + 3 * i, 10);
          if (thU <= 0.001) continue;
          const cx = 856 + 204 * i, cy = 536;
          const sc = lerp(0.90, 1.0, thU);
          g.save();
          g.globalAlpha = thU;
          g.translate(cx, cy);
          g.scale(sc, sc);
          g.shadowColor = 'rgba(0, 0, 0, 0.36)';
          g.shadowBlur = 18;
          g.shadowOffsetY = 6;
          g.fillStyle = COL.paper;
          g.beginPath(); g.roundRect(-56, -56, 112, 112, 10); g.fill();
          g.shadowColor = 'transparent';
          g.strokeStyle = 'rgba(52, 211, 153, 0.62)';
          g.lineWidth = 1.6;
          g.stroke();
          g.drawImage(IM[`ci${i}.svg`], -42, -42, 84, 84);
          g.restore();
        }
      }

      // Phase A2+ (f >= 1102): Real 183 x 64 mm Nature 2-col white artboard from genuine audited SVG groups!
      if (f >= 1102) {
        drawM('Nature 2-col · 183 mm', 744, 314, 24, COL.secondary, 'left', 1);

        const sheetSnap = arr(f, 1102, 12);
        const sx = 715, sy = 340, sw = 1098, sh = 384; // Exact 6 px/mm (183*6 = 1098, 64*6 = 384)
        const sc = lerp(0.976, 1.0, sheetSnap);
        const dy = 26 * (1 - sheetSnap);

        g.save();
        g.translate(sx + sw * 0.5, sy + sh * 0.5 + dy);
        g.scale(sc, sc);
        g.translate(-(sx + sw * 0.5), -(sy + sh * 0.5));

        g.save();
        g.shadowColor = 'rgba(0, 0, 0, 0.44)';
        g.shadowBlur = 28;
        g.shadowOffsetY = 12;
        g.fillStyle = COL.paper;
        g.fillRect(sx, sy, sw, sh);
        g.restore();

        // Authentic panel letter `a` (`panel-1` group)
        g.drawImage(IM['crispri_panel.svg'], sx, sy, sw, sh);

        // Genuine audited SVG icon groups `i0..i4` with crisp corner selection handles
        for (let i = 0; i < 5; i++) {
          const t0 = 1138 + 14 * i;
          if (f < t0) continue;
          const dt = f - t0;
          let isc = 1.0;
          if (dt < 8) isc = lerp(0.88, 1.025, S(f, t0, t0 + 8));
          else if (dt < 14) isc = lerp(1.025, 1.0, S(f, t0 + 8, t0 + 14));
          const ia = clamp(dt / 4);

          const ix = sx + (11.5 + 34 * i) * 6;
          const iy = sy + 15 * 6;
          const iw = 144, ih = 144;
          const icx = ix + iw * 0.5, icy = iy + ih * 0.5;

          g.save();
          g.globalAlpha = ia;
          g.translate(icx, icy);
          g.scale(isc, isc);
          g.translate(-icx, -icy);
          g.drawImage(IM[`crispri_i${i}.svg`], sx, sy, sw, sh);
          g.restore();

          if (dt >= 4 && dt < 16) {
            emitLandingRipple(icx, icy, (dt - 4) / 12, 34, COL.accentLight);
          }

          if (dt < 18) {
            const ba = 1 - clamp((dt - 6) / 12);
            const bx = ix + 4, by = iy + 4, bw = iw - 8, bh = ih - 8;
            g.save();
            g.globalAlpha = ba * 0.88;
            g.strokeStyle = COL.mint;
            g.lineWidth = 1.8;
            g.strokeRect(bx, by, bw, bh);
            g.fillStyle = COL.paper;
            g.strokeStyle = COL.accentLight;
            g.lineWidth = 1.6;
            for (const [hx, hy] of [[bx, by], [bx + bw, by], [bx, by + bh], [bx + bw, by + bh]]) {
              g.fillRect(hx - 3.5, hy - 3.5, 7, 7);
              g.strokeRect(hx - 3.5, hy - 3.5, 7, 7);
            }
            g.restore();
          }
        }

        // Genuine audited SVG connectors `c0..c3`
        for (let i = 0; i < 4; i++) {
          const t0 = 1214 + 10 * i;
          if (f < t0) continue;
          const x1 = sx + (35.5 + 34 * i) * 6;
          const x2 = sx + (45.5 + 34 * i) * 6;
          const cy = sy + 27 * 6;
          const cu = S(f, t0, t0 + 14);
          if (cu < 0.999) {
            const xCur = lerp(x1, x2, cu);
            g.save();
            g.strokeStyle = COL.accentLight;
            g.lineWidth = 2.4;
            g.setLineDash([8, 6]);
            g.lineDashOffset = -(f - t0) * 1.4;
            g.beginPath(); g.moveTo(x1, cy); g.lineTo(xCur, cy); g.stroke();
            g.restore();
            drawPaperFocalPin(xCur, cy, 0.95);
          } else {
            g.drawImage(IM[`crispri_c${i}.svg`], sx, sy, sw, sh);
          }
        }

        // Genuine audited SVG live Arimo Bold 9 pt labels `t0..t4`
        for (let i = 0; i < 5; i++) {
          const t0 = 1264 + 5 * i;
          if (f < t0) continue;
          const lu = arr(f, t0, 8);
          g.save();
          g.globalAlpha = lu;
          g.drawImage(IM[`crispri_t${i}.svg`], sx, sy + 8 * (1 - lu), sw, sh);
          g.restore();
        }

        // Reviewer #2 dual-tone emerald-amber horizontal laser sweep (f1302..1344, clipped strictly inside sheet!)
        if (f >= 1302 && f < 1344) {
          const scanU = S(f, 1302, 1344);
          const scanY = lerp(sy, sy + sh, scanU);
          const lOp = clamp(scanU / 0.08) * clamp((1 - scanU) / 0.10);
          g.save();
          g.beginPath(); g.rect(sx, sy, sw, sh); g.clip();
          const tail = g.createLinearGradient(0, scanY - 18, 0, scanY);
          tail.addColorStop(0, 'rgba(245, 158, 11, 0)');
          tail.addColorStop(0.42, `rgba(245, 158, 11, ${(0.14 * lOp).toFixed(3)})`);
          tail.addColorStop(1, `rgba(52, 211, 153, ${(0.28 * lOp).toFixed(3)})`);
          g.fillStyle = tail;
          g.fillRect(sx, scanY - 18, sw, 18);

          em.save();
          em.beginPath(); em.rect(sx, sy, sw, sh); em.clip();
          emitGlowLine(sx, scanY, sx + sw, scanY, COL.mint, 2.8, lOp, 14, 'butt');
          em.restore();
          g.restore();
        }

        g.restore();
      }

      // Bottom preflight caption & stationary `✓ 100 PASS · 0 errors` (1.60 s calm hold f1344..1440!)
      if (f >= 1296) {
        drawM('Reviewer #2 · SVG preflight', 744, 804, 26, COL.secondary, 'left', arr(f, 1296, 8));
      }
      if (f >= 1344) {
        const passU = arr(f, 1344, 8);
        const py = 894 + 12 * (1 - passU);
        g.save();
        g.globalAlpha = passU;
        drawCheckPath(g, 766, py - 18, 40, COL.mint, 6.2);
        g.restore();
        drawJ('100 PASS · 0 errors', 804, py, 52, 700, COL.mint, 'left', passU);
        if (f < 1352) {
          const gOp = (1 - iv(f, 1344, 1352)) * 0.9;
          emitGlowDot(766, py - 18, 8.5, COL.mint, gOp, 44, 1.9);
        }
      }
      return;
    }

    // =====================================================================
    // PART B (f1440..1860, 24.0–31.0 s): In-App Scientific Animation Studio
    // =====================================================================
    const fadePartA = 1 - S(f, 1440, 1452);
    if (fadePartA > 0.005) {
      drawToolRows(partARows, fadePartA);
    }
    drawToolRows(partBRows, 1);

    // Animation Ready summary card in left drawer after `validate_motion` completes (f >= 1632)
    if (f >= 1632) {
      const cardU = arr(f, 1632, 12);
      g.save();
      g.globalAlpha = cardU;
      g.fillStyle = '#0C1B16';
      g.beginPath(); g.roundRect(112, 734, 528, 144, 10); g.fill();
      g.strokeStyle = 'rgba(52, 211, 153, 0.52)';
      g.lineWidth = 1.6;
      g.stroke();
      drawCheckPath(g, 140, 772, 20, COL.mint, 3.2);
      g.restore();
      drawJ('Motion valid · 5 beats', 162, 780, 23, 700, COL.mint, 'left', cardU);
      drawM('16:9 · 15.0 s · 60 fps · Local', 128, 822, 19, COL.ice, 'left', cardU);
      drawM('4 zero-AI offline recipes included', 128, 856, 18, COL.secondary, 'left', cardU);
    }

    // Draw Motion MCP comet pulses into the right well (before header text!)
    drawComets(partBRows);

    // Right studio well transition geometry (lifts seamlessly into 16:9 stage when `configure_motion` fires at f1545!)
    const dockU = S(f, 1545, 1572);
    const playU = f < 1632 ? 0 : iv(f, 1632, 1848);
    const isPlaying = f >= 1632;
    const focusPos = isPlaying ? spotlightPos(playU) : 0;
    const activeStepIdx = Math.min(4, Math.round(focusPos));
    const stepNames = ['Library', 'Cells', 'Screen', 'Readout', 'Analysis'];

    // Right studio well header (aligned to 736..1792 Swiss rail)
    drawM('Motion Studio · Animate Figure', 736, 204, 25, COL.ice, 'left', 1);
    drawM('127.0.0.1:47861/mcp · 4 motion tools', 736, 236, 20, COL.mint, 'left', 1);

    // Live timecode readout on top-right once timeline configures
    if (dockU > 0.01) {
      const curSec = playU * 15.0;
      const tc = `00:${String(Math.floor(curSec)).padStart(2, '0')}.${Math.floor((curSec % 1) * 10)} / 00:15.0`;
      drawM(tc, 1792, 204, 22, isPlaying ? COL.mintHi : COL.secondary, 'right', dockU);
      drawM('16:9 · 1080p60', 1792, 236, 18, COL.secondary, 'right', dockU);
    } else {
      drawM('Local · $0 AI fees', 1792, 204, 20, COL.mintHi, 'right', 1);
    }

    // Subtle dark 16:9 preview matte frame aligned cleanly to 736..1792 matching timeline & format pills
    if (dockU > 0.01) {
      g.save();
      g.globalAlpha = dockU;
      g.fillStyle = '#070A0F';
      g.beginPath(); g.roundRect(736, 248, 1056, 396, 10); g.fill();
      g.strokeStyle = isPlaying ? 'rgba(52, 211, 153, 0.42)' : '#253244';
      g.lineWidth = 1.6;
      g.stroke();
      g.restore();
    }

    // Interpolated CRISPRi artboard frame (smoothly lifts from Part A placement into the Motion preview stage)
    const sx = lerp(715, 784, dockU);
    const sy = lerp(340, 264, dockU);
    const sw = lerp(1098, 960, dockU);
    const sh = lerp(384, 336, dockU);
    const pxPerMm = sw / 183;

    // Pure white CRISPRi sheet
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.42)';
    g.shadowBlur = 24;
    g.shadowOffsetY = 10;
    g.fillStyle = COL.paper;
    g.fillRect(sx, sy, sw, sh);
    g.restore();

    // Draw pure-SVG panel letter `a`
    g.save();
    g.globalAlpha = isPlaying ? 0.55 : 1.0;
    g.drawImage(IM['crispri_panel.svg'], sx, sy, sw, sh);
    g.restore();

    // Draw each pure-SVG icon `i0..i4` and label `t0..t4` with live per-layer spotlight dimming & subtle focal pop!
    const playIntro = arr(f, 1632, 12);
    for (let i = 0; i < 5; i++) {
      const dist = Math.abs(i - focusPos);
      const fw = clamp(1 - dist);
      const layerAlpha = isPlaying ? lerp(1.0, lerp(0.28, 1.0, fw), playIntro) : 1.0;
      const popSc = isPlaying ? lerp(1.0, lerp(1.0, 1.045, fw), playIntro) : 1.0;

      const icx = sx + (23.5 + 34 * i) * pxPerMm;
      const icy = sy + 27 * pxPerMm;

      g.save();
      g.globalAlpha = layerAlpha;
      g.translate(icx, icy);
      g.scale(popSc, popSc);
      g.translate(-icx, -icy);
      g.drawImage(IM[`crispri_i${i}.svg`], sx, sy, sw, sh);
      g.drawImage(IM[`crispri_t${i}.svg`], sx, sy, sw, sh);
      g.restore();
    }

    // Draw each pure-SVG connector `c0..c3` (illuminating along the pathway as the spotlight glides!)
    for (let i = 0; i < 4; i++) {
      let cAlpha = 1.0;
      if (isPlaying) {
        const traversed = focusPos >= i + 0.95;
        const bridging = focusPos > i && focusPos < i + 1;
        const targetA = bridging ? 1.0 : traversed ? 0.72 : 0.25;
        cAlpha = lerp(1.0, targetA, playIntro);
      }
      g.save();
      g.globalAlpha = cAlpha;
      g.drawImage(IM[`crispri_c${i}.svg`], sx, sy, sw, sh);
      g.restore();

      // Subtle emerald directional flow pin gliding across connector `i` during beat transition
      if (isPlaying && focusPos > i + 0.02 && focusPos < i + 0.98) {
        const cu = clamp(focusPos - i);
        const x1 = sx + (35.5 + 34 * i) * pxPerMm;
        const x2 = sx + (45.5 + 34 * i) * pxPerMm;
        const cy = sy + 27 * pxPerMm;
        drawPaperFocalPin(lerp(x1, x2, cu), cy, Math.sin(cu * Math.PI) * 0.95);
      }
    }

    // Gliding Emerald Spotlight Ring + 4 Corner Crop Brackets on active CRISPRi step (f >= 1632)
    if (isPlaying) {
      const spotX = sx + (23.5 + 34 * focusPos) * pxPerMm;
      const spotY = sy + 30.8 * pxPerMm;
      const boxW = 160;
      const boxH = 224;
      const bx = spotX - boxW * 0.5;
      const by = spotY - boxH * 0.5;
      const ringR = 76;

      g.save();
      g.beginPath(); g.rect(sx, sy, sw, sh); g.clip();
      g.globalAlpha = playIntro;

      // Soft translucent emerald spotlight disc
      const spGrd = g.createRadialGradient(spotX, spotY - 8, 8, spotX, spotY - 8, ringR * 1.15);
      spGrd.addColorStop(0, 'rgba(16, 185, 129, 0.13)');
      spGrd.addColorStop(0.7, 'rgba(16, 185, 129, 0.05)');
      spGrd.addColorStop(1, 'rgba(16, 185, 129, 0)');
      g.fillStyle = spGrd;
      g.beginPath(); g.arc(spotX, spotY - 8, ringR * 1.15, 0, Math.PI * 2); g.fill();

      // Crisp emerald optical spotlight ring
      g.strokeStyle = 'rgba(0, 102, 78, 0.72)';
      g.lineWidth = 2.0;
      g.beginPath(); g.arc(spotX, spotY - 8, ringR, 0, Math.PI * 2); g.stroke();

      // 4 crisp corner crop brackets framing the active step + label
      const br = 18;
      g.strokeStyle = COL.accentLight;
      g.lineWidth = 3.0;
      g.lineCap = 'square';
      for (const [cx, cy, dx, dy] of [
        [bx, by, 1, 1],
        [bx + boxW, by, -1, 1],
        [bx, by + boxH, 1, -1],
        [bx + boxW, by + boxH, -1, -1],
      ]) {
        g.beginPath();
        g.moveTo(cx + dx * br, cy);
        g.lineTo(cx, cy);
        g.lineTo(cx, cy + dy * br);
        g.stroke();
      }

      // Subtle inner emerald hair-frame
      g.strokeStyle = 'rgba(16, 185, 129, 0.34)';
      g.lineWidth = 1.2;
      g.strokeRect(bx + 1, by + 1, boxW - 2, boxH - 2);
      g.restore();

      // Restrained emissive glow along top/bottom crop corner hints (paper-safe!)
      em.save();
      em.beginPath(); em.rect(sx, sy, sw, sh); em.clip();
      em.globalAlpha = playIntro * 0.36;
      em.strokeStyle = COL.mint;
      em.lineWidth = 4;
      em.beginPath(); em.arc(spotX, spotY - 8, ringR, 0, Math.PI * 2); em.stroke();
      em.restore();
    }

    // Subtle Lower-Third Caption inside the dark 16:9 preview matte (y=606..640, completely clear of white sheet!)
    if (dockU > 0.05) {
      const capA = dockU;
      const stepNum = String(activeStepIdx + 1).padStart(2, '0');
      const capPrefix = `${stepNum} / 05`;
      const capBody = ' · Pooled CRISPRi screen workflow';
      const wPref = drawM(capPrefix, 760, 629, 19, COL.mintHi, 'left', capA);
      drawJ(capBody, 760 + wPref + 4, 629, 19, 600, COL.ice, 'left', capA);

      // Right-aligned active step chip inside lower-third matte
      const stepTag = stepNames[activeStepIdx];
      const tagW = Math.round(measureJ(stepTag, 17, 600) + 28);
      g.save();
      g.globalAlpha = capA;
      g.fillStyle = isPlaying ? '#0D291F' : '#131A24';
      g.beginPath(); g.roundRect(1768 - tagW, 608, tagW, 28, 6); g.fill();
      g.strokeStyle = isPlaying ? 'rgba(52, 211, 153, 0.65)' : '#2B3647';
      g.lineWidth = 1.2;
      g.stroke();
      g.restore();
      drawJ(stepTag, 1768 - tagW * 0.5, 628, 17, 600, isPlaying ? COL.mintHi : COL.secondary, 'center', capA);
    }

    // Fade out Part A bottom badge cleanly during Part B intro (f1440..1458), show calm readiness note until timeline slides up
    if (f < 1548) {
      if (fadePartA > 0.01) {
        drawM('Reviewer #2 · SVG preflight', 744, 804, 26, COL.secondary, 'left', fadePartA);
        g.save();
        g.globalAlpha = fadePartA;
        drawCheckPath(g, 766, 876, 40, COL.mint, 6.2);
        g.restore();
        drawJ('100 PASS · 0 errors', 804, 894, 52, 700, COL.mint, 'left', fadePartA);
      } else {
        const hintA = arr(f, 1456, 12) * (1 - S(f, 1536, 1548));
        drawM('14 verified SVG nodes ready to animate', 744, 808, 24, COL.secondary, 'left', hintA);
      }
    }

    // --- Sleek Bottom Motion Timeline Strip (slides up cleanly at f1545..1572) ---
    if (dockU > 0.005) {
      const tlX = 736, tlW = 1056, tlH = 224;
      const tlY = lerp(1004, 660, dockU);
      const trackX = 898, trackW = 876;

      g.save();
      g.beginPath(); g.roundRect(706, 154, 1116, 836, 12); g.clip();
      g.globalAlpha = dockU;

      // Timeline housing
      g.fillStyle = '#090D13';
      g.beginPath(); g.roundRect(tlX, tlY, tlW, tlH, 10); g.fill();
      g.strokeStyle = '#253244';
      g.lineWidth = 1.6;
      g.stroke();

      // Top timeline ruler header bar (h=36)
      g.fillStyle = '#0F151E';
      g.beginPath(); g.roundRect(tlX + 1, tlY + 1, tlW - 2, 35, [9, 9, 0, 0]); g.fill();
      g.strokeStyle = '#1E2A3A';
      g.lineWidth = 1;
      g.beginPath(); g.moveTo(tlX, tlY + 36); g.lineTo(tlX + tlW, tlY + 36); g.stroke();

      // Play icon + compact Timeline gutter label (zero overlap with 0s ruler tick!)
      g.fillStyle = isPlaying ? COL.mint : '#64748B';
      g.beginPath();
      g.moveTo(tlX + 18, tlY + 11);
      g.lineTo(tlX + 30, tlY + 18);
      g.lineTo(tlX + 18, tlY + 25);
      g.closePath();
      g.fill();
      drawJ('Timeline', tlX + 39, tlY + 24, 16, 600, COL.ice, 'left', dockU);

      // Ruler ticks 0s..15s (cleanly above playhead diamond)
      for (let s = 0; s <= 15; s += 3) {
        const tx = trackX + (s / 15) * (trackW - 4);
        g.strokeStyle = '#2A394D';
        g.lineWidth = 1.2;
        g.beginPath(); g.moveTo(tx, tlY + 28); g.lineTo(tx, tlY + 36); g.stroke();
        drawM(`${s}s`, s === 0 ? tx + 10 : s === 15 ? tx - 2 : tx + 5, tlY + 22, 14, '#7E90A6', s === 15 ? 'right' : 'left', dockU);
      }

      // Vertical gutter divider
      g.strokeStyle = '#1F2B3B';
      g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(trackX - 12, tlY + 36); g.lineTo(trackX - 12, tlY + tlH); g.stroke();

      // 3 Track Lanes: `Beats & Cam`, `i0..i4`, `c0..c3`
      const laneLabels = ['Beats & Cam', 'i0..i4', 'c0..c3'];
      const laneH = 48, laneGap = 10;
      laneLabels.forEach((lbl, li) => {
        const ly = tlY + 48 + li * (laneH + laneGap);
        g.fillStyle = li % 2 === 0 ? 'rgba(20, 27, 38, 0.55)' : 'rgba(15, 21, 30, 0.45)';
        g.beginPath(); g.roundRect(trackX - 4, ly, trackW, laneH, 6); g.fill();
        drawM(lbl, tlX + 16, ly + 30, 17, li === 0 ? COL.ice : COL.secondary, 'left', dockU);
      });

      // Lane 0 (`Beats & Cam`) clips populated by `add_motion_beat` (f >= 1567)
      const beatW = (trackW - 32) / 5;
      if (f >= 1567) {
        for (let i = 0; i < 5; i++) {
          const bu = arr(f, 1567 + 3 * i, 10);
          if (bu <= 0.01) continue;
          const bx = trackX + 2 + i * (beatW + 6);
          const by = tlY + 54;
          const bh = 36;
          const isCur = isPlaying && activeStepIdx === i;
          g.save();
          g.globalAlpha = dockU * bu;
          g.fillStyle = isCur ? '#113628' : '#0E241C';
          g.beginPath(); g.roundRect(bx, by, beatW, bh, 6); g.fill();
          g.strokeStyle = isCur ? COL.mintHi : 'rgba(52, 211, 153, 0.52)';
          g.lineWidth = isCur ? 2.0 : 1.3;
          g.stroke();
          g.restore();
          drawJ(stepNames[i], bx + beatW * 0.5, by + 24, 16, 600, isCur ? COL.ice : COL.mintHi, 'center', dockU * bu);
        }
      }

      // Lane 1 (`i0..i4`) clips populated by `animate_nodes` (f >= 1589)
      if (f >= 1589) {
        for (let i = 0; i < 5; i++) {
          const nu = arr(f, 1589 + 2 * i, 10);
          if (nu <= 0.01) continue;
          const bx = trackX + 8 + i * (beatW + 6);
          const by = tlY + 54 + (laneH + laneGap);
          const bw = beatW - 12;
          const bh = 36;
          const isCur = isPlaying && activeStepIdx === i;
          g.save();
          g.globalAlpha = dockU * nu;
          g.fillStyle = isCur ? '#13323E' : '#10212B';
          g.beginPath(); g.roundRect(bx, by, bw, bh, 6); g.fill();
          g.strokeStyle = isCur ? COL.mint : 'rgba(56, 189, 248, 0.55)';
          g.lineWidth = isCur ? 1.8 : 1.2;
          g.stroke();
          g.restore();
          drawM(`i${i} · focus`, bx + bw * 0.5, by + 24, 15, isCur ? COL.ice : COL.secondary, 'center', dockU * nu);
        }
      }

      // Lane 2 (`c0..c3`) connector draw clips populated by `animate_nodes` (f >= 1595)
      if (f >= 1595) {
        for (let i = 0; i < 4; i++) {
          const cu = arr(f, 1595 + 2 * i, 10);
          if (cu <= 0.01) continue;
          const cxStart = trackX + 2 + (i + 0.66) * (beatW + 6);
          const cw = beatW * 0.52;
          const by = tlY + 54 + 2 * (laneH + laneGap);
          const bh = 36;
          const activeConn = isPlaying && focusPos > i + 0.05 && focusPos < i + 0.95;
          g.save();
          g.globalAlpha = dockU * cu;
          g.fillStyle = activeConn ? '#163547' : '#111E2B';
          g.beginPath(); g.roundRect(cxStart, by, cw, bh, 6); g.fill();
          g.strokeStyle = activeConn ? COL.cyan : 'rgba(56, 189, 248, 0.48)';
          g.lineWidth = activeConn ? 1.8 : 1.2;
          g.stroke();
          g.restore();
          drawM(`c${i}`, cxStart + cw * 0.5, by + 24, 15, activeConn ? COL.ice : COL.cyan, 'center', dockU * cu);
        }
      }

      // Glowing Emerald Playhead Needle sweeping smoothly left-to-right across the timeline!
      const phX = lerp(trackX + 2, trackX + trackW - 8, playU);
      g.strokeStyle = COL.mint;
      g.lineWidth = 2.4;
      g.beginPath(); g.moveTo(phX, tlY + 37); g.lineTo(phX, tlY + tlH - 6); g.stroke();
      g.fillStyle = COL.mintHi;
      g.beginPath();
      g.moveTo(phX, tlY + 30);
      g.lineTo(phX + 6.5, tlY + 37);
      g.lineTo(phX, tlY + 44);
      g.lineTo(phX - 6.5, tlY + 37);
      g.closePath();
      g.fill();

      em.save();
      em.beginPath(); em.roundRect(706, 154, 1116, 836, 12); em.clip();
      emitGlowLine(phX, tlY + 37, phX, tlY + tlH - 6, COL.mint, 2.4, dockU * (isPlaying ? 0.95 : 0.45), 14);
      em.restore();

      g.restore();
    }

    // --- Output Format Pills & Use-Case Strip (y=904..968, fades in cleanly as `validate_motion` completes at f >= 1616) ---
    if (f >= 1616) {
      const outU = arr(f, 1616, 14);
      const formats = ['MP4', 'WebP', 'GIF', 'WebM'];
      let fx = 736;
      const fy = 910;
      const fh = 46;
      formats.forEach((fmt) => {
        const fw = Math.round(measureJ(fmt, 20, 600) + 38);
        g.save();
        g.globalAlpha = outU;
        g.fillStyle = '#0D211A';
        g.beginPath(); g.roundRect(fx, fy, fw, fh, 9); g.fill();
        g.strokeStyle = 'rgba(52, 211, 153, 0.56)';
        g.lineWidth = 1.5;
        g.stroke();
        g.restore();
        drawM(fmt, fx + fw * 0.5, fy + 30, 20, COL.mintHi, 'center', outU);
        fx += fw + 12;
      });

      drawJ('Paper threads · Video abstracts · Talks', 1792, 941, 22, 600, COL.ice, 'right', outU);
    }
  }

  // =========================================================================
  // ACT IV (1860–2160, 31.0–36.0 s): Take the file with you —
  //   4A (f1860..2010, 2.5 s): Your figure. Your file. (including MP4 / WebP / GIF!)
  //   4B (f2010..2160, 2.5 s): Free. Local. Open source.
  // =========================================================================
  function renderAct4(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    if (f < 2010) {
      const u = arr(f, 1860, 14);
      drawJ('Your figure. Your file.', 120, 273 + 24 * (1 - u), 74, 700, COL.ice, 'left', u);
      drawM('.figsmith · Git-friendly JSON', 120, 390 + 18 * (1 - u), 30, COL.mintHi, 'left', u);
      drawJ('Automatic credits', 120, 500 + 18 * (1 - u), 38, 600, COL.ice, 'left', u);

      g.save();
      g.globalAlpha = u;
      g.strokeStyle = COL.border;
      g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(120, 588); g.lineTo(840, 588); g.stroke();
      g.restore();

      drawM('SVG · Type-42 PDF · 600 dpi PNG', 120, 676, 28, COL.secondary, 'left', u);
      drawM('MP4 / WebP / GIF', 120, 735, 28, COL.mintHi, 'left', u);

      // Subtle blueprint grid vignette behind right floating sheet
      drawBlueprintGrid(918, 324, 934, 424, u * 0.78);

      // Pure-SVG paper snaps into (962, 380, 846, 296) with crisp emerald outer rim
      const sc = lerp(0.976, 1.0, u);
      const dy = 28 * (1 - u);
      g.save();
      g.globalAlpha = u;
      g.translate(962 + 423, 380 + 148 + dy);
      g.scale(sc, sc);
      g.shadowColor = 'rgba(0, 0, 0, 0.45)';
      g.shadowBlur = 30;
      g.shadowOffsetY = 12;
      g.fillStyle = COL.paper;
      g.beginPath(); g.roundRect(-423, -148, 846, 296, 8); g.fill();
      g.shadowColor = 'transparent';
      g.save();
      g.beginPath(); g.roundRect(-423, -148, 846, 296, 8); g.clip();
      g.drawImage(IM['crispri_full.svg'], -423, -148, 846, 296);
      g.restore();
      g.strokeStyle = 'rgba(52, 211, 153, 0.34)';
      g.lineWidth = 1.5;
      g.beginPath(); g.roundRect(-423, -148, 846, 296, 8); g.stroke();
      g.restore();

      // 5 registration hairlines + checkmarks connecting sheet bottom to automatic credits
      for (let i = 0; i < 5; i++) {
        const tu = arr(f, 1874 + 6 * i, 12);
        if (tu <= 0.001) continue;
        const tx = 962 + ((23.5 + 34 * i) / 183) * 846;
        g.save();
        g.globalAlpha = tu;
        g.strokeStyle = 'rgba(52, 211, 153, 0.52)';
        g.lineWidth = 1.6;
        g.beginPath(); g.moveTo(tx, 678); g.lineTo(tx, 708); g.stroke();
        drawCheckPath(g, tx, 728, 18, COL.mint, 2.8);
        g.restore();
      }
      return;
    }

    // 2010..2160 (2.50 s): Free. Local. Open source.
    const stageWash = g.createRadialGradient(960, 480, 40, 960, 480, 680);
    stageWash.addColorStop(0, 'rgba(16, 185, 129, 0.075)');
    stageWash.addColorStop(0.55, 'rgba(16, 185, 129, 0.02)');
    stageWash.addColorStop(1, 'rgba(7, 9, 13, 0)');
    g.fillStyle = stageWash;
    g.fillRect(0, 0, W, H);

    const phrases = ['Free.', 'Local.', 'Open source.'];
    const gap = 36;
    const widths = phrases.map((s) => measureJ(s, 106, 700));
    const totalW = widths.reduce((a, b) => a + b, 0) + gap * 2;
    let curX = (W - totalW) * 0.5;

    phrases.forEach((s, i) => {
      const pu = arr(f, 2010 + 6 * i, 14);
      const yBase = 457 + 32 * (1 - pu);
      if (i === 1) {
        const wWord = measureJ('Local', 106, 700);
        const dotW = widths[1] - wWord;
        drawJ('Local', curX, yBase, 106, 700, COL.ice, 'left', pu);
        const px = curX + wWord + dotW * 0.50;
        const py = yBase - 6.8;
        g.save();
        g.globalAlpha = pu;
        g.fillStyle = COL.mint;
        g.beginPath(); g.arc(px, py, 6.8, 0, Math.PI * 2); g.fill();
        g.restore();
        em.save();
        em.globalAlpha = pu * 0.72;
        const eGrd = em.createRadialGradient(px, py, 0, px, py, 16);
        eGrd.addColorStop(0, '#A7F3D0');
        eGrd.addColorStop(0.4, COL.mint);
        eGrd.addColorStop(1, 'rgba(0,0,0,0)');
        em.fillStyle = eGrd;
        em.beginPath(); em.arc(px, py, 16, 0, Math.PI * 2); em.fill();
        em.restore();
      } else {
        drawJ(s, curX, yBase, 106, 700, i === 2 ? COL.mintHi : COL.ice, 'left', pu);
      }
      curX += widths[i] + gap;
    });

    drawM('FigSmith license · $0 · MIT', 960, 572, 36, COL.mint, 'center', 1);
    drawM('macOS · Windows · Linux · Web WASM · CLI', 960, 715, 30, COL.ice, 'center', 1);
    drawJ('Optional AI services may cost extra.', 960, 843, 30, 500, COL.secondary, 'center', 1);
  }

  // =========================================================================
  // ACT V (2160–2400, 36.0–40.0 s): Sign the page — FigSmith emblem lockup & legal footer
  // =========================================================================
  function renderAct5(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    const markU = arr(f, 2160, 26);
    const nameU = arr(f, 2160, 18);
    const domU = arr(f, 2174, 18);
    const suiteU = arr(f, 2188, 18);

    // Point moves into mark center (960, 334) while original arcs rotate into register from ±18 deg
    const arcRot = (1 - S(f, 2160, 2202)) * (18 * Math.PI / 180);
    drawFigSmithMark(960, 334, 152, {
      alpha: markU,
      arcRotRad: arcRot,
      showCenterDot: true,
      glow: 0.78 * markU,
    });

    // `FigSmith` J118/700 C(960, 556) with crisp additive silver-mint specular sheen during f2214..2298
    drawJ('FigSmith', 960, 556 + 24 * (1 - nameU), 118, 700, COL.ice, 'center', nameU);
    if (f >= 2214 && f <= 2298) {
      const shU = S(f, 2214, 2298);
      const sx = lerp(660, 1260, shU);
      const shAlpha = Math.sin(shU * Math.PI);
      g.save();
      g.globalCompositeOperation = 'lighter';
      g.globalAlpha = 0.24 * shAlpha;
      const shGrd = g.createLinearGradient(sx - 80, 455, sx + 80, 565);
      shGrd.addColorStop(0, 'rgba(255, 255, 255, 0)');
      shGrd.addColorStop(0.5, '#FFFFFF');
      shGrd.addColorStop(1, 'rgba(110, 231, 183, 0)');
      setFont(g, 'Plus Jakarta Sans', 700, 118);
      g.textAlign = 'center';
      g.textBaseline = 'alphabetic';
      g.fillStyle = shGrd;
      g.fillText('FigSmith', 960, 556);
      g.restore();

      em.save();
      em.globalAlpha = 0.32 * shAlpha;
      const eSh = em.createLinearGradient(sx - 65, 455, sx + 65, 565);
      eSh.addColorStop(0, 'rgba(0,0,0,0)');
      eSh.addColorStop(0.5, '#6EE7B7');
      eSh.addColorStop(1, 'rgba(0,0,0,0)');
      setFont(em, 'Plus Jakarta Sans', 700, 118);
      em.textAlign = 'center';
      em.textBaseline = 'alphabetic';
      em.fillStyle = eSh;
      em.fillText('FigSmith', 960, 556);
      em.restore();
    }

    drawM('openscienceinfra.com', 960, 659 + 18 * (1 - domU), 36, COL.mintHi, 'center', domU);
    drawM('Open BioSuite · Open Science Infra', 960, 728 + 14 * (1 - suiteU), 26, COL.secondary, 'center', suiteU);

    // Legal disclosures static from f2196 through fade (> 3.0 s readable hold)
    if (f >= 2196) {
      drawJ('Research use only.', 960, 912, 28, 500, COL.secondary, 'center', 1);
      drawJ(
        'Third-party names identify their owners’ products. No affiliation or endorsement.',
        960,
        964,
        28,
        500,
        COL.secondary,
        'center',
        1,
      );
    }
  }

  // =========================================================================
  // Master Frame Director (Strict half-open intervals, exact f0==f2399 obsidian loop seam!)
  // =========================================================================
  function directFrame(f) {
    em.fillStyle = '#000000';
    em.fillRect(0, 0, W, H);

    let ringsAmt = 0;
    let fade = f < 8 ? S(f, 0, 8) : 1.0; // Ensures f0 == f2399 == pure solid #07090D!
    let bloomMask = [0, 0, 1, 1];

    if (f < 378) {
      renderAct1(f);
    } else if (f < 390) {
      // Right-to-left vertical shutter from Obsidian (Act I cleared) into Warm Editorial Desk
      const su = S(f, 378, 390);
      const edgeX = W * (1 - su);
      const edgeVis = clamp(su / 0.08) * clamp((1 - su) / 0.08);
      renderAct1(378);
      g.save();
      g.beginPath(); g.rect(edgeX, 0, W - edgeX, H); g.clip();
      g.fillStyle = COL.desk;
      g.fillRect(edgeX, 0, W - edgeX, H);
      g.restore();

      em.fillStyle = '#000000';
      em.fillRect(edgeX, 0, W - edgeX, H);
      bloomMask = [0, 0, clamp((edgeX + 20) / W), 1];
      if (edgeVis > 0.001) {
        emitGlowLine(edgeX, 0, edgeX, H, COL.mint, 3.5, edgeVis, 20, 'butt');
        emitGlowDot(edgeX, 540, 8.5, COL.mint, edgeVis, 42, 1.9);
      }
    } else if (f < 888) {
      renderAct2(f);
    } else if (f < 900) {
      // Caliper top rail sweeps down from y=190 to y=1080 revealing Obsidian Studio above
      const su = S(f, 888, 900);
      const edgeY = lerp(190, H, su);
      const edgeVis = clamp(su / 0.08) * clamp((1 - su) / 0.08);
      renderAct2(888);
      g.save();
      g.beginPath(); g.rect(0, 0, W, edgeY); g.clip();
      g.fillStyle = COL.obsidian;
      g.fillRect(0, 0, W, edgeY);
      g.restore();

      em.fillStyle = '#000000';
      em.fillRect(0, 0, W, edgeY);
      bloomMask = [0, clamp((edgeY - 24) / H), 1, 1];
      if (edgeVis > 0.001) {
        emitGlowLine(0, edgeY, W, edgeY, COL.mint, 3.5, edgeVis, 20, 'butt');
        emitGlowDot(960, edgeY, 8.5, COL.mint, edgeVis, 40, 1.9);
      }
    } else if (f < 1860) {
      renderAct3(f);
    } else if (f < 2160) {
      renderAct4(f);
    } else {
      renderAct5(f);
      ringsAmt = S(f, 2160, 2204) * 0.88;
      if (f >= 2376) {
        fade = 1 - S(f, 2376, 2400);
      }
    }

    // Stream 2x Canvas2D + Emissive Canvas into preallocated GPU textures
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.bindTexture(gl.TEXTURE_2D, texScene);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, c2d);
    gl.bindTexture(gl.TEXTURE_2D, texEmissive);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, cEm);

    // 3-tier half-float selective bloom pyramid
    gl.disable(gl.BLEND);
    const passBlur = (srcTex, srcW, srcH, dst, d) => {
      gl.bindFramebuffer(gl.FRAMEBUFFER, dst.fb);
      gl.viewport(0, 0, dst.w, dst.h);
      blurDown({ delta: [d / srcW, d / srcH] }, [srcTex]);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
    passBlur(texEmissive, 960, 540, fboBloom1, 1.8);
    passBlur(fboBloom1.tex, 480, 270, fboBloom2, 1.8);
    passBlur(fboBloom2.tex, 240, 135, fboBloom3, 1.8);

    // Final resolve into 1920x1080 backbuffer
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, W, H);
    finishProg(
      { fade, bloomGain: 0.92, ringsAmt, t: f / FPS, ringsCenter: [960, 520], bloomMask },
      [texScene, fboBloom1.tex, fboBloom2.tex, fboBloom3.tex],
    );
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, pixelBuf);
    const err = gl.getError();
    if (err !== gl.NO_ERROR || gl.isContextLost()) throw Error(`WebGL error ${err} at frame ${f}`);
    return pixelBuf;
  }

  window.render = async (sequence) => {
    await initAssets();
    for (const n of sequence) {
      const body = directFrame(n);
      const response = await fetch('/frame/' + n, { method: 'POST', body });
      if (!response.ok) throw Error(`Frame ${n}: ${await response.text()}`);
    }
  };
}

// ---------------------------------------------------------------------------
// Local Transport + FFmpeg Master H.264 BT.709 + Exact-30s Direct-RGB WebP + Contact Sheet QC
// ---------------------------------------------------------------------------
const proofFrames = (proof?.split('=')[1]?.split(',').map(Number) ?? checks).map((x) => Math.round(x * FPS));
const sequence = proof ? proofFrames : Array.from({ length: frames }, (_, i) => i);
let encoder, webpRawEncoder, received = 0;
const bytes = W * H * 4;
const webpRawDir = join(scratch, 'webp_rgb_direct');
mkdirSync(webpRawDir, { recursive: true });

function png(data, name) {
  execFileSync(
    'ffmpeg',
    [
      '-loglevel', 'error', '-y',
      '-f', 'rawvideo', '-video_size', `${W}x${H}`, '-pixel_format', 'rgba',
      '-i', 'pipe:0', '-frames:v', '1', '-pix_fmt', 'rgb24', name,
    ],
    { input: data, cwd: scratch },
  );
}

const job = Promise.withResolvers();
let finished;

function startEncoder() {
  encoder = spawn(
    'ffmpeg',
    [
      '-loglevel', 'error', '-y',
      '-f', 'rawvideo', '-s', `${W}x${H}`, '-pixel_format', 'rgba', '-framerate', String(FPS), '-i', 'pipe:0',
      '-an',
      '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
      '-c:v', 'libx264', '-profile:v', 'high', '-level:v', '4.2', '-crf', '15', '-preset', 'slow',
      '-maxrate', '8000k', '-bufsize', '24000k',
      '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
      'raw-master.mp4',
    ],
    { cwd: scratch, stdio: ['pipe', 'ignore', 'inherit'] },
  );
  finished = once(encoder, 'exit');
  encoder.on('error', job.reject);
  encoder.stdin.on('error', job.reject);

  for (const old of execFileSync('sh', ['-c', `ls "${webpRawDir}" 2>/dev/null || true`], { encoding: 'utf8' }).split('\n').filter(Boolean)) {
    try { execFileSync('rm', ['-f', join(webpRawDir, old)]); } catch {}
  }
  webpRawEncoder = spawn(
    'ffmpeg',
    [
      '-loglevel', 'error', '-y',
      '-f', 'rawvideo', '-s', `${W}x${H}`, '-pixel_format', 'rgba', '-framerate', String(FPS / WEBP_STRIDE), '-i', 'pipe:0',
      '-pix_fmt', 'rgb24', '-compression_level', '2',
      join(webpRawDir, 'f_%04d.png'),
    ],
    { cwd: scratch, stdio: ['pipe', 'ignore', 'inherit'] },
  );
  webpRawEncoder.on('error', job.reject);
  webpRawEncoder.stdin.on('error', job.reject);
}

function tagMaster() {
  ff(
    '-i', 'raw-master.mp4',
    '-c:v', 'copy',
    '-bsf:v', 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0:sample_aspect_ratio=1/1',
    '-movflags', '+faststart',
    movie,
  );
}

function encodeReadmeWebp() {
  const pyScript = `
import sys
from pathlib import Path
from PIL import Image

scratch = Path(sys.argv[1])
raw_dir = Path(sys.argv[2])
webp_out = scratch / sys.argv[3]
base_fps = float(sys.argv[4])
total_ms = int(sys.argv[5])

paths = sorted(raw_dir.glob('f_*.png'))
assert len(paths) > 0, f'No direct RGB frames in {raw_dir}'

# Lock 960x540 first for crisp README/social delivery; exact 40,000 ms per-frame durations + kmax=1 (<= 7.0 MB cap)
candidates = [
    (960, 540, 12.0, 80),
    (960, 540, 12.0, 76),
    (960, 540, 10.0, 78),
    (854, 480, 10.0, 78),
]

for w, h, target_fps, q in candidates:
    if target_fps < base_fps - 0.1:
        n_out = max(2, round(len(paths) * target_fps / base_fps))
        selected = [paths[round(i * (len(paths) - 1) / (n_out - 1))] for i in range(n_out)]
    else:
        selected = paths
    n = len(selected)
    durations = [round((i + 1) * total_ms / n) - round(i * total_ms / n) for i in range(n)]
    assert sum(durations) == total_ms, f'Duration sum mismatch: {sum(durations)} != {total_ms}'

    imgs = [Image.open(p).convert('RGB').resize((w, h), Image.Resampling.LANCZOS) for p in selected]
    imgs[0].save(
        webp_out,
        format='WEBP',
        save_all=True,
        append_images=imgs[1:],
        duration=durations,
        loop=0,
        quality=q,
        method=5,
        minimize_size=False,
        kmin=0,
        kmax=1,
    )
    sz = webp_out.stat().st_size

    # Independently parse RIFF/ANMF binary chunks to verify exact 30,000 ms duration & full-frame non-blending keyframes
    import struct
    raw = webp_out.read_bytes()
    pos, durs, rects = 12, [], set()
    while pos < len(raw):
        tag = raw[pos:pos+4]
        chunk_sz = struct.unpack('<I', raw[pos+4:pos+8])[0]
        if tag == b'ANMF':
            hdr = raw[pos+8:pos+24]
            fx = int.from_bytes(hdr[0:3], 'little') * 2
            fy = int.from_bytes(hdr[3:6], 'little') * 2
            fw = int.from_bytes(hdr[6:9], 'little') + 1
            fh = int.from_bytes(hdr[9:12], 'little') + 1
            fd = int.from_bytes(hdr[12:15], 'little')
            rects.add((fx, fy, fw, fh))
            durs.append(fd)
        pos += 8 + chunk_sz + (chunk_sz & 1)
    assert 1 <= len(durs) <= n, f'Unexpected ANMF count {len(durs)} (source {n})'
    assert sum(durs) == total_ms, f'Decoded ANMF duration {sum(durs)}ms != {total_ms}ms'
    assert rects == {(0, 0, w, h)}, f'Expected full-frame keyframes {(0, 0, w, h)}, got {rects}'

    print(f'WebP direct-RGB keyframes ({w}x{h}@{target_fps:.1f}fps q={q}, {len(durs)} unique ANMF, {sum(durs)}ms, kmax=1): {sz / 1048576:.2f} MB', flush=True)
    if sz <= 7.0 * 1024 * 1024:
        sys.exit(0)
print(f'ERROR: WebP still exceeded 7.0 MB ({webp_out.stat().st_size} bytes)', file=sys.stderr)
sys.exit(1)
`;
  const res = execFileSync(
    'python3',
    ['-c', pyScript, scratch, webpRawDir, webpOut, String(FPS / WEBP_STRIDE), String(DURATION * 1000)],
    { encoding: 'utf8' },
  );
  process.stdout.write(res);
}

function verify() {
  const master = join(qcOnly ? out : scratch, movie);
  const { streams, format } = JSON.parse(
    execFileSync('ffprobe', ['-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', master]),
  );
  const s = streams[0];
  assert.deepEqual(
    [streams.length, s.width, s.height, s.codec_name, s.profile, s.pix_fmt, s.avg_frame_rate, Number(s.nb_read_frames || s.nb_frames), Number(format.duration)],
    [1, W, H, 'h264', 'High', 'yuv420p', '60/1', frames, DURATION],
  );
  assert.deepEqual(
    [s.color_space, s.color_primaries, s.color_transfer, s.color_range, s.sample_aspect_ratio],
    ['bt709', 'bt709', 'bt709', 'tv', '1:1'],
  );
  assert.equal(s.level, 42);
  const file = readFileSync(master);
  assert(file.indexOf('moov') > 0 && file.indexOf('moov') < file.indexOf('mdat'));

  // Decode-verify exact loop seam (f0 === f2399) directly from the encoded H.264 master!
  const seamRgb = 'scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24';
  const f0Buf = execFileSync(
    'ffmpeg',
    ['-hide_banner', '-loglevel', 'error', '-i', master, '-vf', `select=eq(n\\,0),${seamRgb}`, '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1'],
    { maxBuffer: W * H * 3 + 1024 },
  );
  const fLastBuf = execFileSync(
    'ffmpeg',
    ['-hide_banner', '-loglevel', 'error', '-i', master, '-vf', `select=eq(n\\,${frames - 1}),${seamRgb}`, '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1'],
    { maxBuffer: W * H * 3 + 1024 },
  );
  assert.equal(f0Buf.length, W * H * 3, 'Unexpected f0 byte size');
  assert.equal(fLastBuf.length, W * H * 3, 'Unexpected fLast byte size');
  assert.equal(Buffer.compare(f0Buf, fLastBuf), 0, `Loop seam mismatch: decoded f0 !== f${frames - 1}`);
  console.log(`Verified silent H.264 High@4.2 1080p60 BT.709 tv-range faststart, ${DURATION}.000s (${frames} frames), f0===f${frames - 1}, ${(Number(format.size) / 1048576).toFixed(2)} MB`);

  const selection = checks.map((t) => 'eq(n\\,' + Math.round(t * FPS) + ')').join('+');
  const rgb = 'scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24,setparams=color_trc=iec61966-2-1:color_primaries=bt709:colorspace=gbr';
  ff('-xerror', '-i', master, '-vf', 'select=' + selection + ',' + rgb, '-fps_mode', 'passthrough', '-start_number', '0', 'qc%d.png');
  checks.forEach((_, i) => expose('qc' + i + '.png', join(scratch, 'qc' + i + '.png')));
}

const server = createServer(async (req, res) => {
  try {
    if (req.url === '/') {
      res.setHeader('Content-Type', 'text/html');
      return res.end(`<!doctype html><meta charset="utf-8"><link rel="icon" href="data:,">
        <title>FigSmith Cinema</title><script type="module">
        try {
          console.log = msg => fetch('/log', { method: 'POST', body: msg });
          await (${studio.toString()})(${JSON.stringify({ fonts, W, H, FPS })});
          if (!${qcOnly}) await window.render(${JSON.stringify(sequence)});
          const r = await fetch('/verify', { method: 'POST' });
          if (!r.ok) throw Error(await r.text());
          const body = await window.contact(${JSON.stringify(proof && proof.includes('=') ? proofFrames.map(f => f / FPS) : checks)});
          await fetch('/complete', { method: 'POST', body });
        } catch (e) { await fetch('/error', { method: 'POST', body: String(e) + ' ' + e.stack }); }
        </script>`);
    }
    if (req.method === 'POST') {
      assert.equal(req.headers.origin, 'http://127.0.0.1:' + server.address().port);
      if (req.url === '/frame/' + sequence[received] && !qcOnly) {
        const data = Buffer.allocUnsafe(bytes);
        let size = 0;
        for await (const chunk of req) { data.set(chunk, size); size += chunk.length; }
        assert.equal(size, bytes);
        const idx = received++;
        const n = sequence[idx];
        if (proof) {
          const fname = 'qc' + idx + '.png';
          png(data, fname);
          expose(fname, join(scratch, fname));
          if (n === POSTER_FRAME) png(data, poster);
        } else {
          if (n === POSTER_FRAME) png(data, poster);
          if (!encoder.stdin.write(data)) await once(encoder.stdin, 'drain');
          if (n % WEBP_STRIDE === 0 && webpRawEncoder) {
            if (!webpRawEncoder.stdin.write(data)) await once(webpRawEncoder.stdin, 'drain');
          }
        }
        if (received % 120 === 0 || proof) console.log('Rendered', received, '/', sequence.length);
        return res.end('ok');
      }
      let body = '';
      for await (const chunk of req) body += chunk;
      if (req.url === '/log') console.log(body);
      else if (req.url === '/error') throw Error(body);
      else if (req.url === '/verify') {
        if (!qcOnly) assert.equal(received, sequence.length);
        if (webpRawEncoder) {
          const wDone = once(webpRawEncoder, 'exit');
          webpRawEncoder.stdin.end();
          assert.equal((await wDone)[0], 0);
        }
        if (encoder) {
          encoder.stdin.end();
          assert.equal((await finished)[0], 0);
          tagMaster();
        }
        if (!proof && !qcOnly) encodeReadmeWebp();
        if (!proof) verify();
      } else if (req.url === '/complete') {
        const data = Buffer.from(body, 'base64');
        assert.equal(data.toString('ascii', 1, 4), 'PNG');
        writeFileSync(join(scratch, sheet), data);
        copyFileSync(join(scratch, sheet), join(out, sheet));
        if (!proof && !qcOnly) {
          copyFileSync(join(scratch, movie), join(out, movie));
          copyFileSync(join(scratch, poster), join(out, poster));
          copyFileSync(join(scratch, poster), join(assetsOut, poster));
          copyFileSync(join(scratch, webpOut), join(assetsOut, webpOut));
        } else if (proof && existsSync(join(scratch, poster))) {
          copyFileSync(join(scratch, poster), join(out, poster));
        }
        job.resolve();
      } else {
        throw Error('Unexpected upload: ' + req.url);
      }
      return res.end('ok');
    }
    const p = assets.get(req.url);
    if (!p) { res.writeHead(404); return res.end(); }
    res.setHeader(
      'Content-Type',
      p.endsWith('.ttf') ? 'font/ttf' : p.endsWith('.svg') ? 'image/svg+xml' : 'image/png',
    );
    res.end(readFileSync(p));
  } catch (e) {
    res.writeHead(500);
    res.end(String(e));
    job.reject(e);
  }
});

if (!qcOnly) sources();
server.listen(0, '127.0.0.1');
await once(server, 'listening');
let browser;
try {
  if (!proof && !qcOnly) startEncoder();
  browser = spawn(
    process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    [
      '--headless', '--no-first-run', '--no-default-browser-check',
      '--use-angle=metal', '--enable-gpu',
      '--disable-background-timer-throttling', '--disable-background-networking',
      '--force-color-profile=srgb',
      '--user-data-dir=' + mkdtempSync(join(scratch, 'chrome-')),
      'http://127.0.0.1:' + server.address().port + '/',
    ],
    { stdio: 'ignore' },
  );
  browser.once('error', job.reject);
  browser.once('exit', (code) => job.reject(Error('Chrome exited early: ' + code)));
  await job.promise;
  console.log(
    proof
      ? 'Proof 4x5 contact sheet ready: ' + join(out, sheet)
      : '40s FigSmith V2 1080p60 master + direct-RGB WebP + poster + contact sheet ready!',
  );
} finally {
  encoder?.stdin.end();
  webpRawEncoder?.stdin.end();
  browser?.kill('SIGTERM');
  server.closeAllConnections?.();
  server.close();
}
