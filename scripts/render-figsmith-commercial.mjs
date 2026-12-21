#!/usr/bin/env node
/**
 * FigSmith Cinema Commercial V3 — 44.000 s at 60 Hz (1920x1080, 2,640 frames, silent).
 * Hybrid 2x Supersampled Canvas2D (3840x2160) + WebGL2 RGBA16F Paper-Safe Selective Bloom.
 *
 * 5-Act Calm Cinema Cut:
 *   Act I     (0.0–6.0 s,   f0..360)    Emerald mark, bilayer + GPCR + B-DNA, clean hero poster f120, 3.4s BioRender alternative hold
 *   Act II    (6.0–13.4 s,  f360..804)  2,020 illustrations · 51 templates grid, Flat <-> Studio 3D wipe, 16 presets + caliper + CVD + 3x loupe
 *   Act III-A (13.4–17.0 s, f804..1020) Unmistakable Full-Bleed "Bring Your Own AI Subscription" hero beat + smooth morph into Copilot
 *   Act III-B (17.0–24.2 s, f1020..1452) Build Figure: Editorial Scientific 3-panel LNP–CRISPR in vivo base editing (183x116mm Nature 2-col) + 100 PASS
 *   Act III-C (24.2–35.4 s, f1452..2124) Motion Studio Showstopper: 4-beat 16s high-res vector zoom/pan playback + 5-lane timeline
 *   Act IV    (35.4–40.2 s, f2124..2412) Your figure. Your file. (3-panel Editorial Scientific card + MP4/WebP/GIF) + Free. Local. Open source.
 *   Act V     (40.2–44.0 s, f2412..2640) FigSmith emblem lockup, SDF-cleared optical rings, legal disclosures, exact loop fade to #07090D
 *
 * Usage:
 *   node scripts/render-figsmith-commercial.mjs --proof           # Render 20 QC stills + contact sheet (~15s)
 *   node scripts/render-figsmith-commercial.mjs --proof=14.8,27.6 # Render selected seconds
 *   node scripts/render-figsmith-commercial.mjs                   # Full 44s 1080p60 master + WebP + poster + QC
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

const W = 1920, H = 1080, FPS = 60, DURATION = 44, frames = DURATION * FPS;
const POSTER_FRAME = Math.round(2.00 * FPS); // Frame 120 (Act I complete biological hero at 2.00 s, zero competitor text)
const WEBP_STRIDE = 4; // Every 4th 60 Hz frame -> 15 fps direct uncompressed RGB -> exact 44,000 ms WebP

// 20-tile QC contact sheet spanning every hero beat & transition
const checks = [
   1.10,  2.00,  3.80,  7.00,
   9.00, 11.10, 12.60, 14.80,
  16.80, 18.30, 20.50, 22.70,
  23.50, 25.90, 27.60, 29.70,
  31.80, 34.10, 36.80, 42.00,
];

// Exact pure-SVG layer manifest for flagship 183x116 mm Studio 3D LNP-CRISPR template
// Each crop box [x0, y0, w, h] in mm encloses the group cleanly with generous margin and renders at 20 px/mm!
const LNP_LAYERS = [
  ['lnp_a_header',        'panel_a', ['a_title', 'a_subtitle'],            true,  true,  [0, 0, 183, 15]],
  ['lnp_comp_circ',       'panel_a', ['a_comp_circ', 'a_comp_circ_lbl'],   false, true,  [0, 8, 68, 44]],
  ['lnp_comp_cyto',       'panel_a', ['a_comp_cyto', 'a_comp_cyto_lbl'],   false, true,  [66, 8, 64, 44]],
  ['lnp_a_ann_escape',    'panel_a', ['a_ann_escape'],                     false, true,  [86, 18, 26, 14]],
  ['lnp_grp_nucleus',     'panel_a', ['grp_nucleus'],                      false, true,  [122, 8, 61, 44]],
  ['lnp_grp_iv_dose',     'panel_a', ['grp_iv_dose'],                      false, true,  [0, 12, 28, 34]],
  ['lnp_grp_lnp_circ',    'panel_a', ['grp_lnp_circ'],                     false, true,  [20, 12, 28, 34]],
  ['lnp_grp_liver',       'panel_a', ['grp_liver'],                        false, true,  [40, 12, 28, 34]],
  ['lnp_grp_membrane',    'panel_a', ['grp_membrane'],                     false, true,  [48, 8, 40, 46]],
  ['lnp_grp_endosome',    'panel_a', ['grp_endosome'],                     false, true,  [69, 12, 28, 34]],
  ['lnp_grp_mrna_escape', 'panel_a', ['grp_mrna_escape'],                  false, true,  [94, 12, 38, 34]],
  ['lnp_grp_base_editor', 'panel_a', ['grp_base_editor'],                  false, true,  [122, 12, 34, 34]],
  ['lnp_grp_bdna_target', 'panel_a', ['grp_bdna_target'],                  false, false, [147, 18, 36, 24]],
  ['lnp_grp_edit_locus',  'panel_a', ['grp_edit_locus'],                   false, true,  [148, 20, 34, 26]],
  ['lnp_conn_iv_lnp',     'panel_a', ['conn_iv_lnp'],                      false, false, [19, 25, 10, 10]],
  ['lnp_conn_lnp_liver',  'panel_a', ['conn_lnp_liver'],                   false, false, [39, 25, 10, 10]],
  ['lnp_conn_liver_endo', 'panel_a', ['conn_liver_endo'],                  false, false, [59, 25, 20, 10]],
  ['lnp_conn_endo_mrna',  'panel_a', ['conn_endo_mrna'],                   false, false, [88, 25, 22, 10]],
  ['lnp_conn_mrna_editor','panel_a', ['conn_mrna_editor'],                 false, false, [119, 25, 15, 10]],
  ['lnp_conn_editor_dna', 'panel_a', ['conn_editor_dna'],                  false, false, [144, 25, 10, 10]],
  ['lnp_panel_b_frame',   'panel_b', ['panel_b_frame'],                    true,  true,  [0, 54, 92, 62]],
  ['lnp_panel_b_curve',   'panel_b', ['panel_b_curve'],                    false, true,  [16, 64, 72, 40]],
  ['lnp_panel_b_points',  'panel_b', ['panel_b_points'],                   false, false, [16, 64, 72, 40]],
  ['lnp_panel_c_frame',   'panel_c', ['panel_c_frame'],                    true,  true,  [90, 54, 93, 62]],
  ['lnp_panel_c_offtarget','panel_c',['panel_c_offtarget'],                false, false, [106, 66, 70, 36]],
  ['lnp_panel_c_alt',     'panel_c', ['panel_c_alt'],                      false, false, [106, 66, 70, 36]],
];

const LNP_CROPS = Object.fromEntries(LNP_LAYERS.map(([key, , , , , crop]) => [key, crop]));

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
  const artDir = join(scratch, 'art_v3');
  mkdirSync(artDir, { recursive: true });

  const fullFontStyle = buildFontStyleBlock(true);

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

    // Native 1024x1024 pure-vector 3x circular loupe viewBox centered on ed04's `Washout` + blue curve
    if (i === 3) {
      const loupeSvg = join(artDir, 'ed04_loupe.svg');
      const cxMm = 128.8, cyMm = 69.7, spanMm = 264 / (3 * 6);
      const vb = `${(cxMm - spanMm * 0.5).toFixed(4)} ${(cyMm - spanMm * 0.5).toFixed(4)} ${spanMm.toFixed(4)} ${spanMm.toFixed(4)}`;
      writeFileSync(loupeSvg, patchSvgForVectorRender(readFileSync(rawSvg, 'utf8'), 1024, 1024, fullFontStyle, vb));
      expose('ed04_loupe.svg', loupeSvg);
    }
  }

  // 2. UNCONDITIONAL fresh CLI audit, motion validation, pure-SVG export & layer slicing of flagship Studio 3D LNP-CRISPR template
  const lnpDoc = join(root, 'apps/web/public/templates/showcase_v2/lnp_crispr_in_vivo_3d_motion.figsmith');
  assert(existsSync(lnpDoc), 'Missing flagship template: ' + lnpDoc);

  const lnpDir = join(artDir, 'lnp_3d_motion');
  const lnpLayersDir = join(lnpDir, 'svg_layers');
  mkdirSync(lnpLayersDir, { recursive: true });

  // Unconditional Reviewer #2 audit (NEVER bypassed by cache!)
  const auditRaw = execFileSync(
    cli,
    ['audit', lnpDoc, '--format', 'svg', '--json'],
    { cwd: root, encoding: 'utf8' },
  );
  writeFileSync(join(lnpDir, 'cli-audit.json'), auditRaw);
  const parsedAudit = JSON.parse(auditRaw);
  assert.equal(parsedAudit.status, 'pass', 'Expected pass audit on flagship LNP-CRISPR template');
  assert.equal(parsedAudit.score, 100, 'Expected score 100 on flagship LNP-CRISPR template');
  assert.equal(parsedAudit.errors.length, 0, 'Expected 0 audit errors');
  assert.equal(parsedAudit.warnings.length, 0, 'Expected 0 audit warnings');
  const incompleteCount = parsedAudit.checks.filter((c) => c.status === 'incomplete').length;
  assert.equal(incompleteCount, 0, 'Expected 0 incomplete checks on SVG target');

  // Unconditional Motion Studio timeline validation (NEVER bypassed by cache!)
  const motionRaw = execFileSync(
    cli,
    ['motion', 'validate', lnpDoc, '--json'],
    { cwd: root, encoding: 'utf8' },
  );
  writeFileSync(join(lnpDir, 'motion-validate.json'), motionRaw);
  const parsedMotion = JSON.parse(motionRaw);
  assert.equal(parsedMotion.valid, true, 'Expected valid motion timeline on flagship LNP-CRISPR template');
  assert.equal(parsedMotion.issues.length, 0, 'Expected 0 motion validation issues');
  console.log(
    `Verified flagship LNP-CRISPR template: audit=${parsedAudit.status} (${parsedAudit.score}/100, 0 err, 0 warn, 0 incomplete) | motion valid=${parsedMotion.valid} (${parsedMotion.durationS}s, 0 issues)`,
  );

  // Unconditional fresh pure-SVG export directly from the audited template
  const lnpRawSvg = join(lnpDir, 'lnp_raw.svg');
  execFileSync(
    cli,
    ['export', lnpDoc, '--format', 'svg', '-o', lnpRawSvg],
    { cwd: root, stdio: 'pipe' },
  );

  // Slice clean per-layer pure SVGs preserving exact <defs>, Studio 3D gradients, clipPaths, and bundled Arimo + STIX fonts
  const manifestPath = join(lnpDir, 'layers_manifest.json');
  writeFileSync(manifestPath, JSON.stringify(LNP_LAYERS));
  const pySliceLnp = `
import copy, json, pathlib, sys, xml.etree.ElementTree as ET

svg_path = pathlib.Path(sys.argv[1])
manifest_path = pathlib.Path(sys.argv[2])
out_dir = pathlib.Path(sys.argv[3])

ET.register_namespace('', 'http://www.w3.org/2000/svg')
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
ET.register_namespace('rdf', 'http://www.w3.org/1999/02/22-rdf-syntax-ns#')
ET.register_namespace('dc', 'http://purl.org/dc/elements/1.1/')
ET.register_namespace('cc', 'http://creativecommons.org/ns#')

tree = ET.parse(svg_path)
root = tree.getroot()
specs = json.loads(manifest_path.read_text())

# Full white-backdrop SVG (used in Act IV hero plate)
(out_dir / 'lnp_full_raw.svg').write_text(ET.tostring(root, encoding='unicode'))

for key, target_panel, keep_ids, keep_letter, _needs_fonts, _crop in specs:
    clone = copy.deepcopy(root)
    # Remove full-canvas white fill backdrop so every layer composites cleanly over the white sheet
    for parent in clone.iter():
        for child in list(parent):
            if child.tag.endswith('path') and child.attrib.get('fill') == '#ffffff' and child.attrib.get('d') == 'M 0 0 L 183 0 L 183 116 L 0 116 Z':
                parent.remove(child)

    layer_main = None
    for g in clone.iter():
        if g.attrib.get('id') == 'layer-layer_main':
            layer_main = g
            break
    assert layer_main is not None, 'layer-layer_main not found in exported LNP SVG'

    found_ids = set()
    for panel_el in list(layer_main):
        pid = panel_el.attrib.get('id')
        if pid != target_panel:
            layer_main.remove(panel_el)
            continue
        for ch in list(panel_el):
            tag = ch.tag.split('}')[-1]
            if tag == 'text':
                if not keep_letter:
                    panel_el.remove(ch)
            elif tag == 'g':
                for sub in list(ch):
                    sid = sub.attrib.get('id')
                    if sid in keep_ids:
                        found_ids.add(sid)
                    else:
                        ch.remove(sub)
    missing = set(keep_ids) - found_ids
    assert not missing, f'Layer {key}: missing SVG group(s) {missing} in {target_panel}'
    (out_dir / f'{key}_raw.svg').write_text(ET.tostring(clone, encoding='unicode'))
`;
  execFileSync('python3', ['-c', pySliceLnp, lnpRawSvg, manifestPath, lnpLayersDir], { stdio: 'inherit' });

  // Full plate at 16 px/mm (2928x1856) + every animated sub-layer at 20 px/mm cropped to its exact mm box!
  const lnpFullPath = join(lnpLayersDir, 'lnp_full.svg');
  writeFileSync(
    lnpFullPath,
    patchSvgForVectorRender(readFileSync(join(lnpLayersDir, 'lnp_full_raw.svg'), 'utf8'), 183 * 16, 116 * 16, fullFontStyle),
  );
  expose('lnp_full.svg', lnpFullPath);

  const PX_PER_MM_LAYER = 20;
  for (const [key, , , , needsFonts, crop] of LNP_LAYERS) {
    const [cx0, cy0, cw, ch] = crop;
    const rawText = readFileSync(join(lnpLayersDir, `${key}_raw.svg`), 'utf8');
    const vb = `${cx0} ${cy0} ${cw} ${ch}`;
    const patched = patchSvgForVectorRender(
      rawText,
      Math.round(cw * PX_PER_MM_LAYER),
      Math.round(ch * PX_PER_MM_LAYER),
      needsFonts ? fullFontStyle : '',
      vb,
    );
    const outPath = join(lnpLayersDir, `${key}.svg`);
    writeFileSync(outPath, patched);
    expose(`${key}.svg`, outPath);
  }

  // Whitelisted CC0-1.0 + US-Gov-PD standalone icons (Act I, Act II wipe)
  expose('favicon.svg', join(root, 'apps/web/public/favicon.svg'));
  expose('ed_mito.svg', join(root, 'corpus/editorial_scientific/batch_08/fs_ed_mitochondrion_cutaway.svg'));
  expose('st_mito.svg', join(root, 'corpus/bespoke_studio/batch_08/fs_studio_mitochondrion_cutaway.svg'));
  expose('ed_plate.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_plate_96well.svg'));
  expose('st_plate.svg', join(root, 'corpus/bespoke_studio/batch_19/fs_studio_96_well_microplate.svg'));
  expose('ed_pipette.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_micropipette.svg'));
  expose('st_pipette.svg', join(root, 'corpus/bespoke_studio/batch_19/fs_studio_single_channel_micropipette.svg'));
  expose('gpcr.svg', join(root, 'corpus/normalized/niaid_651.svg'));

  // Act III-B `search_icons` 6 Editorial Scientific CC0-1.0 icon thumbnails matching the matte LNP-CRISPR template
  expose('si0.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_syringe_iv.svg'));
  expose('si1.svg', join(root, 'corpus/editorial_scientific/batch_04/fs_ed_lnp_cutaway.svg'));
  expose('si2.svg', join(root, 'corpus/editorial_scientific/batch_10/fs_ed_liver_organ.svg'));
  expose('si3.svg', join(root, 'corpus/editorial_scientific/batch_08/fs_ed_early_endosome.svg'));
  expose('si4.svg', join(root, 'corpus/editorial_scientific/batch_01/fs_ed_mrna_transcript.svg'));
  expose('si5.svg', join(root, 'corpus/editorial_scientific/batch_01/fs_ed_base_editor.svg'));
}

// ---------------------------------------------------------------------------
// Headless Chrome Hybrid 2x Canvas2D + WebGL2 RGBA16F Selective-Bloom Engine
// ---------------------------------------------------------------------------
async function studio({ fonts, W, H, FPS, LNP_CROPS }) {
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
        `00:${String(Math.floor(f / FPS)).padStart(2, '0')}:${String(f % FPS).padStart(2, '0')} (${t.toFixed(1)}s)`,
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

  const finishProg = compileProgram(fullVS, `
    in vec2 uv;
    uniform sampler2D tex0, tex1, tex2, tex3;
    uniform float fade, bloomGain, ringsAmt, t;
    uniform vec2 ringsCenter;
    uniform vec4 bloomMask;
    void main() {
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

      // Act V concentric optical rings (outer r=464 -> strictly clear of all text & footer boxes!)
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
      float paperProtect = mix(1.0, 0.14, smoothstep(0.72, 0.96, luma(c)));
      vec3 bAdd = bloom * bloomGain * paperProtect * inMask;

      vec3 cHdr = c + bAdd;
      vec3 knee = max(cHdr - 0.88, 0.0);
      vec3 cSoft = min(cHdr, 0.88) + 0.12 * (1.0 - exp(-knee * 7.5));
      c = mix(cHdr, cSoft, smoothstep(0.01, 0.14, luma(bAdd)) * (1.0 - smoothstep(0.75, 0.96, luma(c))));

      float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5;
      float darkMask = 1.0 - smoothstep(0.25, 0.70, luma(c));
      c += ign * (0.55 / 255.) * darkMask;

      vec3 obsidian = vec3(7., 9., 13.) / 255.;
      frag = vec4(clamp(mix(obsidian, c, fade), 0., 1.), 1.);
    }`);

  const c2d = makeCanvas(W * 2, H * 2);
  const g = c2d.getContext('2d', { alpha: false });
  g.scale(2, 2);

  const cEm = makeCanvas(960, 540);
  const em = cEm.getContext('2d', { alpha: false });
  em.scale(0.5, 0.5);

  const pixelBuf = new Uint8Array(W * H * 4);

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

  // Pure deterministic easing helpers
  const clamp = (x) => Math.max(0, Math.min(1, x));
  const lerp = (a, b, u) => a + (b - a) * u;
  const smooth = (u) => { const q = clamp(u); return q * q * (3 - 2 * q); };
  const smoother = (u) => { const q = clamp(u); return q * q * q * (q * (q * 6 - 15) + 10); };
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

  // Exact Viénot 1999 deuteranopia simulation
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

  // Typography helpers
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
  function measureM(s, size) {
    g.save();
    setFont(g, 'Geist Mono', 500, size);
    const w = g.measureText(s).width;
    g.restore();
    return w;
  }

  function emitGlowDot(x, y, radius = 9, color = COL.mint, alpha = 1, haloRadius = 46, coreScale = 2.2) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    const grd = g.createRadialGradient(x, y, 0, x, y, radius * coreScale);
    grd.addColorStop(0, '#FFFFFF');
    grd.addColorStop(0.38, color === COL.cyan ? '#BAE6FD' : COL.mintHi);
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
    eGrd.addColorStop(0, color === COL.cyan ? '#BAE6FD' : '#A7F3D0');
    eGrd.addColorStop(0.32, color);
    eGrd.addColorStop(1, 'rgba(0,0,0,0)');
    em.fillStyle = eGrd;
    em.beginPath();
    em.arc(x, y, haloRadius, 0, Math.PI * 2);
    em.fill();
    em.restore();
  }

  function drawPaperFocalPin(x, y, alpha = 1, radiusScale = 1) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.fillStyle = COL.accentLight;
    g.beginPath(); g.arc(x, y, 6.8 * radiusScale, 0, Math.PI * 2); g.fill();
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(x, y, 4.3 * radiusScale, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#FFFFFF';
    g.beginPath(); g.arc(x - 1.0 * radiusScale, y - 1.0 * radiusScale, 1.6 * radiusScale, 0, Math.PI * 2); g.fill();
    g.restore();

    em.save();
    em.globalAlpha *= clamp(alpha) * 0.42;
    const eGrd = em.createRadialGradient(x, y, 0, x, y, 18 * radiusScale);
    eGrd.addColorStop(0, '#6EE7B7');
    eGrd.addColorStop(0.45, COL.mint);
    eGrd.addColorStop(1, 'rgba(0,0,0,0)');
    em.fillStyle = eGrd;
    em.beginPath(); em.arc(x, y, 18 * radiusScale, 0, Math.PI * 2); em.fill();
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
      if (!isEmissive) { ctx.fillStyle = gCut; ctx.fill(bladeCut); }
      ctx.restore();

      ctx.save();
      ctx.translate(12, 12);
      ctx.rotate(Math.PI + arcRotRad);
      ctx.translate(-12, -12);
      ctx.fillStyle = isEmissive ? '#34D399' : gArc;
      ctx.fill(bladeOuter);
      if (!isEmissive) { ctx.fillStyle = gCut; ctx.fill(bladeCut); }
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

  function drawBilayer(P, opts = {}) {
    const {
      progress = 1, pitch = 16.5, halfThick = 24, headR = 6.2,
      style = 'studio', dockT = null, dockGap = 52, darkBg = true, alpha = 1,
    } = opts;
    if (progress <= 0.005 || alpha <= 0.001) return;
    const lut = arcLut(P, 220);
    const L = lut.total;
    const maxS = L * clamp(progress);
    const gapCenter = dockT !== null ? dockT * L : -9999;

    g.save();
    g.globalAlpha *= clamp(alpha);
    const count = Math.floor(L / pitch);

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
          : style === 'editorial' ? '#64748B' : '#475569';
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

  function drawBDna(x0, y0, length, turns, amp, progress = 1, phaseShift = 0) {
    if (progress <= 0.005) return;
    const maxX = length * clamp(progress);
    const lambda = length / turns;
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

  function drawBlueprintGrid(x, y, w, h, alpha = 1) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.beginPath(); g.rect(x, y, w, h); g.clip();

    g.strokeStyle = 'rgba(52, 211, 153, 0.036)';
    g.lineWidth = 1;
    for (let gx = x; gx <= x + w; gx += 48) {
      g.beginPath(); g.moveTo(Math.round(gx) + 0.5, y); g.lineTo(Math.round(gx) + 0.5, y + h); g.stroke();
    }
    for (let gy = y; gy <= y + h; gy += 48) {
      g.beginPath(); g.moveTo(x, Math.round(gy) + 0.5); g.lineTo(x + w, Math.round(gy) + 0.5); g.stroke();
    }

    g.strokeStyle = 'rgba(52, 211, 153, 0.085)';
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

    const vig = g.createRadialGradient(x + w * 0.5, y + h * 0.5, Math.min(w, h) * 0.25, x + w * 0.5, y + h * 0.5, Math.max(w, h) * 0.65);
    vig.addColorStop(0, 'rgba(7, 9, 13, 0)');
    vig.addColorStop(1, 'rgba(7, 9, 13, 0.72)');
    g.fillStyle = vig;
    g.fillRect(x, y, w, h);
    g.restore();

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
      'lnp_full.svg',
      ...Object.keys(LNP_CROPS).map((k) => `${k}.svg`),
      'ed_mito.svg', 'st_mito.svg', 'ed_plate.svg', 'st_plate.svg', 'ed_pipette.svg', 'st_pipette.svg', 'gpcr.svg',
      'si0.svg', 'si1.svg', 'si2.svg', 'si3.svg', 'si4.svg', 'si5.svg',
    ];
    await Promise.all(list.map(async (k) => { IM[k] = await loadImg(k); }));
  }

  // Helper: draw one sliced LNP-CRISPR pure-SVG layer in exact mm coordinates!
  function drawLnpLayer(key, opts = {}) {
    const {
      alpha = 1, dxMm = 0, dyMm = 0, scale = 1, scaleX = null, scaleY = null, pivotMm = null,
      clipRectMm = null, // [x, y, w, h] in mm
    } = opts;
    if (alpha <= 0.002) return;
    const sx = scaleX ?? scale;
    const sy = scaleY ?? scale;
    if (Math.abs(sx) <= 0.001 || Math.abs(sy) <= 0.001) return;
    const [cx0, cy0, cw, ch] = LNP_CROPS[key];
    g.save();
    g.globalAlpha *= clamp(alpha);
    if (clipRectMm) {
      g.beginPath();
      g.rect(clipRectMm[0], clipRectMm[1], clipRectMm[2], clipRectMm[3]);
      g.clip();
    }
    if (dxMm !== 0 || dyMm !== 0) g.translate(dxMm, dyMm);
    if ((sx !== 1 || sy !== 1) && pivotMm) {
      g.translate(pivotMm[0], pivotMm[1]);
      g.scale(sx, sy);
      g.translate(-pivotMm[0], -pivotMm[1]);
    }
    g.imageSmoothingEnabled = true;
    g.imageSmoothingQuality = 'high';
    g.drawImage(IM[`${key}.svg`], cx0, cy0, cw, ch);
    g.restore();
  }

  // Crisp selection brackets around a biological actor in mm space (Build Figure)
  function drawMmBrackets(x, y, w, h, alpha, pxPerMm) {
    if (alpha <= 0.005) return;
    const lw = 1.6 / pxPerMm;
    const hs = 3.2 / pxPerMm;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.strokeStyle = COL.mint;
    g.lineWidth = lw;
    g.strokeRect(x, y, w, h);
    g.fillStyle = COL.paper;
    g.strokeStyle = COL.accentLight;
    g.lineWidth = 1.4 / pxPerMm;
    for (const [hx, hy] of [[x, y], [x + w, y], [x, y + h], [x + w, y + h]]) {
      g.fillRect(hx - hs, hy - hs, hs * 2, hs * 2);
      g.strokeRect(hx - hs, hy - hs, hs * 2, hs * 2);
    }
    g.restore();
  }

  // =========================================================================
  // ACT I (0–360, 0.0–6.0 s): Emerald mark + bilayer + GPCR + B-DNA
  // Clean hero poster at f120 (2.00 s, zero competitor text)
  // 3.40 s readable BioRender alternative hold (f144..348) cleared before shutter (f348..360)
  // =========================================================================
  function renderAct1(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    const openU = arr(f, 0, 18);
    const bgGlow = g.createRadialGradient(1372, 480, 40, 1372, 480, 620);
    bgGlow.addColorStop(0, `rgba(16, 185, 129, ${(0.085 * openU).toFixed(4)})`);
    bgGlow.addColorStop(0.55, `rgba(56, 189, 248, ${(0.025 * openU).toFixed(4)})`);
    bgGlow.addColorStop(1, 'rgba(7, 9, 13, 0)');
    g.fillStyle = bgGlow;
    g.fillRect(0, 0, W, H);

    drawBlueprintGrid(920, 96, 904, 888, arr(f, 0, 22));

    const markEnter = arr(f, 0, 22);
    const pointLeft = f >= 8;
    drawFigSmithMark(176, 190, 112, {
      alpha: markEnter,
      arcRotRad: (1 - markEnter) * 0.28,
      showCenterDot: !pointLeft,
      glow: 0.65 * markEnter,
    });
    drawJ('FigSmith', 120, 410 + 24 * (1 - markEnter), 134, 700, COL.ice, 'left', markEnter);

    const bendU = S(f, 44, 82);
    const c1y = lerp(326, 250, bendU);
    const Pmem = [[978, 482], [1110, c1y], [1540, 688], [1770, 386]];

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

    const dnaU = S(f, 44, 104);
    drawBDna(1020, 730, 704, 4, 52, dnaU, 0.35);

    if (f >= 44 && f < 144) {
      const u1 = arr(f, 44, 14);
      const u2 = arr(f, 54, 14);
      drawJ('Biological figures.', 120, 535 + 24 * (1 - u1), 72, 700, COL.ice, 'left', u1);
      drawJ('Editable vectors.', 120, 625 + 24 * (1 - u2), 72, 700, COL.mint, 'left', u2);
    } else if (f >= 144 && f < 348) {
      // Exact 3.40 s calm readable hold (f144..348), cleared cleanly before shutter f348..360!
      drawJ('An alternative to BioRender', 120, 535, 50, 600, COL.ice, 'left', 1);
      drawJ('for biological figures.', 120, 601, 50, 600, COL.ice, 'left', 1);
      drawJ('No affiliation or endorsement.', 120, 699, 34, 500, COL.secondary, 'left', 1);
      drawM('B-DNA · 10.5 bp/turn', 1372, 862, 26, COL.secondary, 'center', 1);
    }

    const midPt = lut ? cubicPt(Pmem, lut.uAt(0.50 * lut.total)) : [1372, 470];
    if (f < 44) {
      const pu = S(f, 0, 44);
      const [px, py] = cubicPt([[176, 190], [470, 80], [850, 140], midPt], pu);
      emitGlowDot(px, py, 8.5, COL.mint, arr(f, 0, 10), 44, 1.9);
    } else if (f < 144) {
      if (f >= 82) emitGlowDot(midPt[0], midPt[1], 7.5, COL.mint, 0.92, 34, 1.8);
    } else if (f < 348 && lut) {
      const gu = S(f, 144, 214);
      const u = lut.uAt(lerp(0.50, 0.92, gu) * lut.total);
      const [px, py] = cubicPt(Pmem, u);
      emitGlowDot(px, py, 7.5, COL.mint, 0.95, 36, 1.8);
    }
  }

  // =========================================================================
  // ACT II (360–804, 6.0–13.4 s):
  //   2A (f360..480, 2.00 s): 2,020 illustrations · 49 templates 6-figure editorial grid
  //   2B (f480..618, 2.30 s): Editorial Flat <-> Studio 3D diagonal wipe
  //   2C (f618..792, 2.90 s): 16 layout presets + Swiss caliper + Okabe-Ito CVD + 3x vector loupe
  //   Shutter (f792..804)
  // =========================================================================
  function renderAct2(f) {
    g.fillStyle = COL.desk;
    g.fillRect(0, 0, W, H);

    if (f < 480) {
      const enter = arr(f, 360, 14);
      drawJ('2,020 illustrations', 120, 184 + 24 * (1 - enter), 82, 700, COL.ink, 'left', enter);
      drawM('51 templates', 1800, 174 + 24 * (1 - enter), 32, COL.graphite, 'right', enter);

      for (let idx = 0; idx < 6; idx++) {
        const c = idx % 3, r = Math.floor(idx / 3);
        const startF = 365 + c * 5 + r * 6;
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

    if (f < 618) {
      drawJ('2,020 illustrations', 120, 184, 82, 700, COL.ink, 'left', 1);

      const sweepU = S(f, 520, 560); // 0.67s Flat -> 0.67s diagonal wipe -> 0.97s Studio 3D hold (f540 = exact mid-wipe!)
      const flatActive = sweepU < 0.5;
      drawJ('Editorial Flat', 1315, 169, 32, 600, flatActive ? COL.ink : '#7B8794', 'center', 1);
      drawJ('Studio 3D', 1650, 169, 32, 600, !flatActive ? COL.ink : '#7B8794', 'center', 1);

      const ulX = lerp(1315, 1650, sweepU);
      const ulW = lerp(196, 152, sweepU);
      g.fillStyle = COL.accentLight;
      g.fillRect(Math.round(ulX - ulW * 0.5), 184, Math.round(ulW), 4);

      g.save();
      g.shadowColor = 'rgba(17, 24, 32, 0.08)';
      g.shadowBlur = 26;
      g.shadowOffsetY = 10;
      g.fillStyle = COL.paper;
      g.beginPath(); g.roundRect(120, 240, 1680, 630, 8); g.fill();
      g.restore();

      const drawStageArt = (isStudio) => {
        g.drawImage(IM[isStudio ? 'st_mito.svg' : 'ed_mito.svg'], 530 - 250, 545 - 250, 500, 500);
        const P2 = [[820, 466], [1050, 392], [1430, 506], [1660, 424]];
        const lut2 = drawBilayer(P2, {
          progress: 1, pitch: 18, halfThick: 22, headR: 5.8,
          style: isStudio ? 'studio' : 'editorial', dockT: 0.48, dockGap: 46, darkBg: false,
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
        g.drawImage(IM[isStudio ? 'st_plate.svg' : 'ed_plate.svg'], 1100 - 101, 721 - 101, 202, 202);
        g.drawImage(IM[isStudio ? 'st_pipette.svg' : 'ed_pipette.svg'], 1440 - 101, 721 - 101, 202, 202);
      };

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
          g.moveTo(120, 240); g.lineTo(xTop, 240); g.lineTo(xBot, 870); g.lineTo(120, 870); g.closePath();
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

    // 618..792 (2.90 s): 16 layout presets + Swiss millimeter caliper + Okabe-Ito CVD + true-vector 3x loupe
    const activeIdx = f < 660 ? 0 : f < 702 ? 1 : 2;
    const widthsMm = [183, 184, 174];
    const presetImgs = [IM['ed01.svg'], IM['ed03.svg'], IM['ed04.svg']];
    const presetNativeH = [116, 112, 112];

    let curMm = 183;
    if (f >= 660 && f < 702) curMm = lerp(183, 184, S(f, 660, 672));
    else if (f >= 702) curMm = lerp(184, 174, S(f, 702, 714));

    if (f < 792) {
      const enter = arr(f, 618, 14);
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

      if (f >= 722) {
        const cvdEnter = arr(f, 722, 14);
        const deutanU = S(f, 748, 768);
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

    const snapStart = activeIdx === 0 ? 618 : activeIdx === 1 ? 660 : 702;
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

    if (activeIdx === 2 && f >= 722 && f < 792) {
      const lU = arr(f, 722, 14);
      const rx = -sheetW * 0.5 + 128.8 * 6 - 44;
      const ry = -sheetH * 0.5 + 69.7 * 6 - 44;
      g.strokeStyle = `rgba(0, 102, 78, ${(0.34 * lU).toFixed(3)})`;
      g.lineWidth = 1.5;
      g.strokeRect(rx, ry, 88, 88);
    }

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

    const jawL = 1248 - 3 * curMm;
    const jawR = 1248 + 3 * curMm;
    g.save();
    g.strokeStyle = COL.accentLight;
    g.lineWidth = 2.2;
    g.beginPath(); g.moveTo(jawL, 190); g.lineTo(jawR, 190); g.stroke();
    g.beginPath(); g.moveTo(jawL, 174); g.lineTo(jawL, 206); g.stroke();
    g.beginPath(); g.moveTo(jawR, 174); g.lineTo(jawR, 206); g.stroke();

    g.strokeStyle = 'rgba(0, 102, 78, 0.42)';
    g.lineWidth = 1.2;
    for (let tx = jawL + 60; tx < jawR - 10; tx += 60) {
      if (Math.abs(tx - 1248) < 104) continue;
      g.beginPath(); g.moveTo(tx, 190); g.lineTo(tx, 196); g.stroke();
    }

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

    g.fillStyle = COL.desk;
    g.fillRect(1248 - 96, 168, 192, 42);
    g.restore();
    drawM(`${curMm.toFixed(0)} mm`, 1248, 199, 26, COL.accentLight, 'center', 1);

    if (f < 792) drawPaperFocalPin(jawR, 190, 1);

    if (f >= 722 && f < 792) {
      const lU = arr(f, 722, 14);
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
  // ACT III-A (f804..1020, 13.4–17.0 s, morph settles cleanly by f1032 = 17.2 s):
  // UNMISTAKABLE FULL-BLEED "BRING YOUR OWN AI SUBSCRIPTION" HERO BEAT!
  // =========================================================================
  function drawByoProviderCard(x, y, w, h, p, alpha, glowAmt = 0) {
    if (alpha <= 0.002) return;
    g.save();
    g.globalAlpha *= clamp(alpha);

    // Card surface fill (glassmorphic obsidian gradient)
    const grd = g.createLinearGradient(x, y, x, y + h);
    if (p.active) {
      grd.addColorStop(0, '#0E2920');
      grd.addColorStop(1, '#091513');
    } else if (p.offline) {
      grd.addColorStop(0, '#0D1C22');
      grd.addColorStop(1, '#0A1118');
    } else {
      grd.addColorStop(0, '#121824');
      grd.addColorStop(1, '#0B1018');
    }
    g.shadowColor = p.active ? 'rgba(16, 185, 129, 0.24)' : 'rgba(0, 0, 0, 0.42)';
    g.shadowBlur = p.active ? 32 : 20;
    g.shadowOffsetY = 10;
    g.fillStyle = grd;
    g.beginPath(); g.roundRect(x, y, w, h, 16); g.fill();
    g.shadowColor = 'transparent';

    // Crisp outer border
    g.strokeStyle = p.active ? COL.mint : p.offline ? 'rgba(56, 189, 248, 0.46)' : '#283548';
    g.lineWidth = p.active ? 2.4 : 1.6;
    g.stroke();

    // Subtle glass top specular rim
    const rim = g.createLinearGradient(x + 20, y, x + w - 20, y);
    rim.addColorStop(0, 'rgba(255, 255, 255, 0)');
    rim.addColorStop(0.5, p.active ? 'rgba(110, 231, 183, 0.45)' : 'rgba(238, 246, 255, 0.14)');
    rim.addColorStop(1, 'rgba(255, 255, 255, 0)');
    g.strokeStyle = rim;
    g.lineWidth = 1.4;
    g.beginPath(); g.moveTo(x + 18, y + 1); g.lineTo(x + w - 18, y + 1); g.stroke();

    // Top-left monogram emblem chip
    g.fillStyle = p.active ? 'rgba(52, 211, 153, 0.18)' : p.offline ? 'rgba(56, 189, 248, 0.14)' : 'rgba(148, 163, 184, 0.10)';
    g.beginPath(); g.roundRect(x + 24, y + 22, 44, 44, 10); g.fill();
    g.strokeStyle = p.active ? 'rgba(52, 211, 153, 0.65)' : p.offline ? 'rgba(56, 189, 248, 0.45)' : '#324155';
    g.lineWidth = 1.4;
    g.stroke();
    drawM(p.code, x + 46, y + 51, 18, p.active ? COL.mintHi : p.offline ? '#7DD3FC' : COL.ice, 'center', alpha);

    // Top-right status pill
    const pillW = Math.round(measureM(p.badge, 13) + (p.active ? 34 : 22));
    const pillX = x + w - 22 - pillW;
    const pillY = y + 28;
    g.fillStyle = p.active ? 'rgba(16, 185, 129, 0.18)' : p.offline ? 'rgba(56, 189, 248, 0.13)' : 'rgba(30, 41, 59, 0.72)';
    g.beginPath(); g.roundRect(pillX, pillY, pillW, 28, 14); g.fill();
    g.strokeStyle = p.active ? 'rgba(52, 211, 153, 0.70)' : p.offline ? 'rgba(56, 189, 248, 0.45)' : '#334155';
    g.lineWidth = 1.2;
    g.stroke();
    if (p.active) {
      g.fillStyle = COL.mint;
      g.beginPath(); g.arc(pillX + 14, pillY + 14, 4, 0, Math.PI * 2); g.fill();
      drawM(p.badge, pillX + 24, pillY + 19, 13, COL.mintHi, 'left', alpha);
    } else {
      drawM(p.badge, pillX + pillW * 0.5, pillY + 19, 13, p.offline ? '#7DD3FC' : '#94A3B8', 'center', alpha);
    }

    // Provider Name + Subscription Subtitle + Bottom mono detail
    drawJ(p.name, x + 24, y + 108, 28, 700, COL.ice, 'left', alpha);
    drawJ(p.sub, x + 24, y + 139, 19, 500, p.active || p.offline ? COL.mintHi : COL.secondary, 'left', alpha);
    drawM(p.meta, x + 24, y + 166, 13.5, '#7F94AD', 'left', alpha);

    // Bottom center port node
    g.fillStyle = p.active ? COL.mintHi : p.offline ? COL.cyan : '#64748B';
    g.beginPath(); g.arc(x + w * 0.5, y + h, 4.5, 0, Math.PI * 2); g.fill();

    g.restore();

    if (p.active && glowAmt > 0.01) {
      em.save();
      em.globalAlpha *= clamp(alpha * glowAmt);
      em.strokeStyle = COL.mint;
      em.lineWidth = 5;
      em.beginPath(); em.roundRect(x, y, w, h, 16); em.stroke();
      em.restore();
    }
  }

  const BYO_PROVIDERS = [
    { name: 'Claude Code',  code: 'CC', sub: 'Anthropic subscription',     badge: 'CONNECTED', meta: 'Local CLI · $0 FigSmith markup', active: true,  offline: false },
    { name: 'Codex CLI',    code: 'CX', sub: 'OpenAI subscription',        badge: 'BYO CLI',   meta: 'Local CLI · ChatGPT / API',     active: false, offline: false },
    { name: 'Gemini CLI',   code: 'GM', sub: 'Google AI subscription',     badge: 'BYO CLI',   meta: 'Local CLI · Google AI / Vertex',active: false, offline: false },
    { name: 'Local Ollama', code: 'OL', sub: '100% offline · Air-Gapped',  badge: 'OFFLINE',   meta: 'Zero cloud · Local weights',    active: false, offline: true  },
  ];

  function renderAct3AByoHero(f, fadeOut = 1, skipClaudeCard = false) {
    if (fadeOut <= 0.002) return;

    // Atmospheric radial studio glow + restrained obsidian blueprint grid
    const enterU = arr(f, 804, 18);
    const bgGlow = g.createRadialGradient(960, 240, 40, 960, 440, 860);
    bgGlow.addColorStop(0, `rgba(16, 185, 129, ${(0.11 * enterU * fadeOut).toFixed(4)})`);
    bgGlow.addColorStop(0.45, `rgba(56, 189, 248, ${(0.042 * enterU * fadeOut).toFixed(4)})`);
    bgGlow.addColorStop(1, 'rgba(7, 9, 13, 0)');
    g.fillStyle = bgGlow;
    g.fillRect(0, 0, W, H);
    drawBlueprintGrid(96, 64, 1728, 952, 0.36 * enterU * fadeOut);

    // 1. Top Eyebrow Emerald Pill (`NO EXTRA AI PLAN  ·  $0 FIGSMITH AI FEES`)
    const ebU = arr(f, 804, 14) * fadeOut;
    const ebText = 'NO EXTRA AI PLAN  ·  $0 FIGSMITH AI FEES';
    const ebW = Math.round(measureM(ebText, 17) + 56);
    const ebX = Math.round(960 - ebW * 0.5);
    const ebY = Math.round(86 + 14 * (1 - arr(f, 804, 14)));
    g.save();
    g.globalAlpha = ebU;
    g.fillStyle = 'rgba(16, 185, 129, 0.14)';
    g.beginPath(); g.roundRect(ebX, ebY, ebW, 40, 20); g.fill();
    g.strokeStyle = 'rgba(52, 211, 153, 0.65)';
    g.lineWidth = 1.6;
    g.stroke();
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(ebX + 20, ebY + 20, 4.5, 0, Math.PI * 2); g.fill();
    g.restore();
    drawM(ebText, ebX + 34, ebY + 26, 17, COL.mintHi, 'left', ebU);

    // 2. Huge Centered Headline (`68 px` Bold): `Bring your own AI subscription.` (`own` in emerald `#34D399`!)
    const hlU = arr(f, 808, 16) * fadeOut;
    const hlY = 224 + 20 * (1 - arr(f, 808, 16));
    const seg1 = 'Bring your ';
    const seg2 = 'own';
    const seg3 = ' AI subscription.';
    const w1 = measureJ(seg1, 68, 700);
    const w2 = measureJ(seg2, 68, 700);
    const w3 = measureJ(seg3, 68, 700);
    const startX = 960 - (w1 + w2 + w3) * 0.5;
    drawJ(seg1, startX, hlY, 68, 700, COL.ice, 'left', hlU);
    drawJ(seg2, startX + w1, hlY, 68, 700, COL.mint, 'left', hlU);
    drawJ(seg3, startX + w1 + w2, hlY, 68, 700, COL.ice, 'left', hlU);
    if (hlU > 0.05) {
      em.save();
      em.globalAlpha = hlU * 0.28;
      setFont(em, 'Plus Jakarta Sans', 700, 68);
      em.textAlign = 'left';
      em.textBaseline = 'alphabetic';
      em.fillStyle = COL.mint;
      em.fillText(seg2, Math.round(startX + w1), Math.round(hlY));
      em.restore();
    }

    // 3. Clear Subhead (`25 px`): `Connect the AI CLI you already pay for — or run 100% locally with Ollama.`
    const subU = arr(f, 814, 16) * fadeOut;
    drawJ(
      'Connect the AI CLI you already pay for — or run 100% locally with Ollama.',
      960,
      284 + 14 * (1 - arr(f, 814, 16)),
      25,
      500,
      COL.secondary,
      'center',
      subU,
    );

    // 4. Signal Traces curving from the 4 cards down into the centered MCP Harness Bridge (`y = 526 -> 712`)
    const cardW = 382, cardH = 182, cardGap = 32, cardY = 344;
    const cardXs = [148, 148 + (cardW + cardGap), 148 + 2 * (cardW + cardGap), 148 + 3 * (cardW + cardGap)];
    const targetXs = [816, 912, 1008, 1104];
    const bridgeY = 712;

    const traceU = S(f, 830, 868);
    if (traceU > 0.005) {
      for (let i = 0; i < 4; i++) {
        const sx = cardXs[i] + cardW * 0.5;
        const tx = targetXs[i];
        const P = [[sx, cardY + cardH], [sx, 628], [tx, 616], [tx, bridgeY]];
        const isPrimary = i === 0;

        g.save();
        g.globalAlpha = fadeOut * (isPrimary ? 0.96 : 0.64);
        const tGrd = g.createLinearGradient(sx, cardY + cardH, tx, bridgeY);
        tGrd.addColorStop(0, isPrimary ? COL.mint : COL.cyan);
        tGrd.addColorStop(0.55, isPrimary ? COL.mintHi : '#2DD4BF');
        tGrd.addColorStop(1, COL.mint);
        g.strokeStyle = tGrd;
        g.lineWidth = isPrimary ? 2.8 : 2.0;
        g.lineCap = 'round';
        g.beginPath();
        const segs = 36;
        for (let k = 0; k <= segs; k++) {
          const u = (traceU * k) / segs;
          const pt = cubicPt(P, u);
          if (k === 0) g.moveTo(pt[0], pt[1]); else g.lineTo(pt[0], pt[1]);
        }
        g.stroke();
        g.restore();

        if (isPrimary) {
          em.save();
          em.globalAlpha = fadeOut * 0.55 * traceU;
          em.strokeStyle = COL.mint;
          em.lineWidth = 7;
          em.beginPath();
          for (let k = 0; k <= 24; k++) {
            const pt = cubicPt(P, (traceU * k) / 24);
            if (k === 0) em.moveTo(pt[0], pt[1]); else em.lineTo(pt[0], pt[1]);
          }
          em.stroke();
          em.restore();
        }

        // Animated glowing cyan -> emerald signal packets gliding along all 4 traces!
        if (f >= 852 && fadeOut > 0.1) {
          const period = isPrimary ? 54 : 68;
          const phase = ((f - 852 + i * 17) % period) / period;
          const pu = smoother(phase);
          const [px, py] = cubicPt(P, pu);
          const pAlpha = Math.sin(phase * Math.PI) * fadeOut * (isPrimary ? 1.0 : 0.78);

          // Luminous packet tail
          g.save();
          g.globalAlpha = pAlpha * 0.85;
          g.strokeStyle = isPrimary ? COL.mintHi : COL.cyan;
          g.lineWidth = isPrimary ? 4.2 : 3.2;
          g.lineCap = 'round';
          g.beginPath();
          for (let k = 0; k <= 12; k++) {
            const tu = clamp(pu - 0.22 + (0.22 * k) / 12);
            const pt = cubicPt(P, tu);
            if (k === 0) g.moveTo(pt[0], pt[1]); else g.lineTo(pt[0], pt[1]);
          }
          g.stroke();
          g.restore();

          emitGlowDot(px, py, isPrimary ? 7.0 : 5.4, isPrimary ? COL.mint : COL.cyan, pAlpha, isPrimary ? 34 : 24, 1.9);
        }
      }
    }

    // 5. 4 Large Glassmorphic Provider Cards
    BYO_PROVIDERS.forEach((p, idx) => {
      if (skipClaudeCard && idx === 0) return;
      const cu = arr(f, 810 + idx * 6, 16);
      const dy = 22 * (1 - cu);
      drawByoProviderCard(cardXs[idx], cardY + dy, cardW, cardH, p, cu * fadeOut, idx === 0 ? 0.52 : 0);
    });

    // 6. Centered `FigSmith Local MCP Harness` Bridge Badge (`x=420..1500, y=712..834`)
    const brU = arr(f, 826, 16) * fadeOut;
    const bx = 420, by = Math.round(bridgeY + 18 * (1 - arr(f, 826, 16))), bw = 1080, bh = 122;
    g.save();
    g.globalAlpha = brU;
    const bGrd = g.createLinearGradient(bx, by, bx, by + bh);
    bGrd.addColorStop(0, '#0E1C1A');
    bGrd.addColorStop(1, '#090F17');
    g.shadowColor = 'rgba(16, 185, 129, 0.20)';
    g.shadowBlur = 34;
    g.shadowOffsetY = 10;
    g.fillStyle = bGrd;
    g.beginPath(); g.roundRect(bx, by, bw, bh, 16); g.fill();
    g.shadowColor = 'transparent';
    g.strokeStyle = 'rgba(52, 211, 153, 0.62)';
    g.lineWidth = 2.0;
    g.stroke();

    // Inner top convergence glow where the 4 signal traces meet the bridge
    const convGrd = g.createRadialGradient(960, by, 8, 960, by + 12, 260);
    convGrd.addColorStop(0, 'rgba(52, 211, 153, 0.26)');
    convGrd.addColorStop(1, 'rgba(52, 211, 153, 0)');
    g.fillStyle = convGrd;
    g.beginPath(); g.roundRect(bx, by, bw, bh, 16); g.fill();

    // 4 convergence port dots on top edge
    for (const tx of targetXs) {
      g.fillStyle = COL.mintHi;
      g.beginPath(); g.arc(tx, by, 4.5, 0, Math.PI * 2); g.fill();
    }

    // Left FigSmith emblem well
    g.fillStyle = '#07110E';
    g.beginPath(); g.roundRect(bx + 26, by + 29, 64, 64, 14); g.fill();
    g.strokeStyle = 'rgba(52, 211, 153, 0.45)';
    g.lineWidth = 1.4;
    g.stroke();
    g.restore();

    drawFigSmithMark(bx + 58, by + 61, 42, { alpha: brU, glow: 0.65 * brU });
    drawJ('FigSmith Local MCP Harness', bx + 112, by + 57, 28, 700, COL.ice, 'left', brU);

    // Top-right `LOCALHOST ONLY` pill inside bridge
    const lhText = 'LOCALHOST ONLY';
    const lhW = Math.round(measureM(lhText, 13.5) + 34);
    const lhX = bx + bw - 26 - lhW;
    const lhY = by + 28;
    g.save();
    g.globalAlpha = brU;
    g.fillStyle = 'rgba(16, 185, 129, 0.16)';
    g.beginPath(); g.roundRect(lhX, lhY, lhW, 30, 15); g.fill();
    g.strokeStyle = 'rgba(52, 211, 153, 0.60)';
    g.lineWidth = 1.2;
    g.stroke();
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(lhX + 14, lhY + 15, 3.8, 0, Math.PI * 2); g.fill();
    g.restore();
    drawM(lhText, lhX + 24, lhY + 20, 13.5, COL.mintHi, 'left', brU);

    // Bottom mono spec line (exact requested text!)
    drawM(
      '127.0.0.1:47861/mcp · 34 local vector & motion tools · 3 privacy tiers',
      bx + 112,
      by + 96,
      18,
      COL.mintHi,
      'left',
      brU,
    );

    // 7. Static Clean Footer Note (`f808..984`, fades cleanly with hero)
    const ftA = (f >= 808 ? 1 : arr(f, 804, 6)) * fadeOut;
    drawJ(
      'Optional third-party AI provider fees may apply. Local Ollama runs offline.',
      960,
      964,
      22,
      500,
      '#9FB1C7',
      'center',
      ftA,
    );
  }

  // =========================================================================
  // ACT III-B & III-C SHARED STUDIO CHROME + LIVE HERO LNP-CRISPR COMPOSITOR
  //   Act III-B (f1020..1452, 17.0–24.2 s): Build Figure (3-panel Studio 3D LNP-CRISPR + 100 PASS)
  //   Act III-C (f1452..2124, 24.2–35.4 s): Motion Studio Showstopper (4 beats, real 2.25x vector camera!)
  // =========================================================================
  function drawStudioChrome(f, chromeAlpha = 1, hideByoPill = false) {
    if (chromeAlpha <= 0.002) return;
    const isPartC = f >= 1452;
    const tabSlide = S(f, 1452, 1470);

    g.save();
    g.globalAlpha *= clamp(chromeAlpha);

    // Persistent top header (`Animated demo · time compressed` FULL CONTRAST throughout Act III-B & III-C!)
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

    // Subtle 24 px dot-grid inside right well
    g.save();
    g.beginPath(); g.roundRect(706, 154, 1116, 836, 12); g.clip();
    g.fillStyle = 'rgba(148, 163, 184, 0.068)';
    for (let dx = 724; dx < 1810; dx += 24) {
      for (let dy = 174; dy < 982; dy += 24) {
        g.fillRect(dx, dy, 1.5, 1.5);
      }
    }
    g.restore();

    // 1. Segmented Tabs: [ Build Figure | Animate Figure ] (`x=112, y=168, w=528, h=46`)
    g.fillStyle = '#080B10';
    g.beginPath(); g.roundRect(112, 168, 528, 46, 10); g.fill();
    g.strokeStyle = '#243041';
    g.lineWidth = 1.5;
    g.stroke();

    const pillX = lerp(116, 376, tabSlide);
    g.fillStyle = '#0E241C';
    g.beginPath(); g.roundRect(pillX, 172, 260, 38, 8); g.fill();
    g.strokeStyle = COL.mint;
    g.lineWidth = 1.8;
    g.stroke();
    if (f >= 1452 && f < 1480) {
      const flashA = Math.sin(iv(f, 1452, 1480) * Math.PI) * 0.55;
      emitGlowLine(pillX + 16, 172, pillX + 244, 172, COL.mint, 2.5, flashA, 14);
    }
    drawJ('Build Figure', 246, 198, 21, 600, tabSlide < 0.5 ? COL.ice : '#8897AC', 'center', 1);
    drawJ('Animate Figure', 506, 198, 21, 600, tabSlide >= 0.5 ? COL.ice : '#8897AC', 'center', 1);

    // 2. Prominent Emerald BYO-AI Status Pill (`● Claude Code · Your AI subscription · $0 AI markup`)
    if (!hideByoPill) {
      g.fillStyle = 'rgba(16, 185, 129, 0.14)';
      g.beginPath(); g.roundRect(112, 224, 528, 42, 21); g.fill();
      g.strokeStyle = 'rgba(52, 211, 153, 0.65)';
      g.lineWidth = 1.6;
      g.stroke();
      const byoText = 'Claude Code · Your AI subscription · $0 AI markup';
      const byoW = measureJ(byoText, 17, 600);
      const dotX = 376 - (byoW + 18) * 0.5 + 4.5;
      g.fillStyle = COL.mint;
      g.beginPath(); g.arc(dotX, 245, 4.5, 0, Math.PI * 2); g.fill();
      drawJ(byoText, dotX + 13, 251, 17, 600, COL.mintHi, 'left', 1);
    }

    // 3. Prompt Input Box (`x=112, y=276, w=528, h=118`)
    const isTypingB = !isPartC && f >= 1020 && f < 1158;
    const isTypingC = isPartC && f >= 1460 && f < 1546;
    g.fillStyle = COL.lift;
    g.beginPath(); g.roundRect(112, 276, 528, 118, 10); g.fill();
    g.strokeStyle = isTypingB || isTypingC ? COL.mint : '#2B3647';
    g.lineWidth = isTypingB || isTypingC ? 2 : 1.5;
    g.stroke();

    const drawMultiLinePrompt = (lines, typedCount, showCaret) => {
      let rem = typedCount;
      let caretX = 128, caretY = 290;
      const lineYs = [312, 344, 376];
      for (let li = 0; li < lines.length; li++) {
        const s = lines[li];
        const take = Math.max(0, Math.min(s.length, rem));
        const sub = s.slice(0, take);
        const w = sub ? drawJ(sub, 128, lineYs[li], 22, 600, COL.ice, 'left', 1) : 0;
        if (rem >= 0 && rem <= s.length) {
          caretX = 128 + w + 4;
          caretY = lineYs[li] - 21;
        }
        rem -= (s.length + 1);
      }
      if (showCaret) {
        g.fillStyle = COL.mint;
        g.fillRect(Math.round(caretX), Math.round(caretY), 3, 25);
        emitGlowLine(caretX + 1.5, caretY, caretX + 1.5, caretY + 25, COL.mint, 3, 0.85, 10);
      }
    };

    const linesB = [
      'In vivo LNP-CRISPR base editing in',
      'liver — Nature 2-col, dose &',
      'safety panels',
    ];
    const linesC = [
      'Animate for a 16s paper video —',
      'zoom delivery, DNA edit &',
      'dose data',
    ];

    if (!isPartC) {
      const totalChars = linesB.join('\n').length;
      const typed = f < 1026 ? 0 : f >= 1134 ? totalChars : Math.floor(iv(f, 1026, 1134) * totalChars);
      drawMultiLinePrompt(linesB, typed, f >= 1024 && f < 1158);
    } else {
      const fadeOld = 1 - S(f, 1452, 1464);
      if (fadeOld > 0.01) {
        g.save();
        g.globalAlpha *= fadeOld;
        drawMultiLinePrompt(linesB, 999, false);
        g.restore();
      }
      if (f >= 1462) {
        const totalChars = linesC.join('\n').length;
        const typed = f < 1464 ? 0 : f >= 1542 ? totalChars : Math.floor(iv(f, 1464, 1542) * totalChars);
        drawMultiLinePrompt(linesC, typed, f < 1546);
      }
    }

    // 4. Bottom Drawer Connection Footer (`y=908..976`)
    g.strokeStyle = '#1E2838';
    g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(112, 908); g.lineTo(640, 908); g.stroke();
    g.fillStyle = COL.mint;
    g.beginPath(); g.arc(124, 944, 4.5, 0, Math.PI * 2); g.fill();
    drawM('127.0.0.1:47861/mcp', 138, 951, 17, COL.secondary, 'left', 1);
    drawM('34 local tools', 636, 951, 17, COL.mint, 'right', 1);

    g.restore();
  }

  function drawToolRowsAndComets(f, rows, fadeMult = 1, drawCometPulses = true) {
    if (fadeMult <= 0.005) return;
    const rowTop0 = 408, rowPitch = 76, rowH = 56;
    const visibleCount = rows.filter((r) => f >= r.start).length;
    if (visibleCount >= 2) {
      g.save();
      g.globalAlpha = fadeMult;
      g.strokeStyle = '#1F2B3B';
      g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(620, rowTop0 + rowH * 0.5 + 14);
      g.lineTo(620, rowTop0 + rowPitch * (visibleCount - 1) + rowH * 0.5 - 14);
      g.stroke();
      g.restore();
    }
    rows.forEach((row, j) => {
      if (f < row.start) return;
      const topY = rowTop0 + rowPitch * j;
      const baseY = topY + 37;
      const dotY = topY + rowH * 0.5;
      const active = f >= row.start && f < row.end;
      const done = f >= row.end;
      const uIn = arr(f, row.start, 8) * fadeMult;

      g.save();
      g.globalAlpha = uIn;
      g.fillStyle = active ? '#121C26' : '#0E131B';
      g.beginPath(); g.roundRect(112, topY, 528, rowH, 9); g.fill();
      if (active) {
        g.save();
        g.beginPath(); g.roundRect(112, topY, 528, rowH, 9); g.clip();
        const wash = g.createLinearGradient(112, 0, 420, 0);
        wash.addColorStop(0, 'rgba(52, 211, 153, 0.10)');
        wash.addColorStop(1, 'rgba(52, 211, 153, 0)');
        g.fillStyle = wash;
        g.fillRect(112, topY, 528, rowH);
        g.fillStyle = COL.mint;
        g.fillRect(112, topY, 3, rowH);
        g.restore();
      }
      g.strokeStyle = active ? COL.mint : '#243040';
      g.lineWidth = active ? 2 : 1.5;
      g.stroke();
      g.restore();

      drawM(row.label, 128, baseY, 22, active ? COL.ice : COL.secondary, 'left', uIn);
      if (active) {
        emitGlowDot(620, dotY, 6.0, COL.mint, uIn, 22, 1.9);
      } else if (done) {
        g.save();
        g.globalAlpha = uIn;
        drawCheckPath(g, 620, dotY, 16, COL.mint, 2.8);
        g.restore();
      }
    });

    if (!drawCometPulses) return;
    rows.forEach((row, j) => {
      if (f < row.start || f >= row.start + 28) return;
      const srcY = rowTop0 + rowPitch * j + rowH * 0.5;
      const [tx, ty] = row.target;
      const P = [[620, srcY], [700, srcY], [tx - 80, ty - 56], [tx, ty]];

      if (f < row.start + 16) {
        const pu = S(f, row.start, row.start + 15);
        const [hx, hy] = cubicPt(P, pu);

        g.save();
        g.beginPath(); g.rect(620, 152, 1204, 840); g.clip();
        const trailGrd = g.createLinearGradient(620, srcY, hx, hy);
        trailGrd.addColorStop(0, 'rgba(56, 189, 248, 0.14)');
        trailGrd.addColorStop(0.55, 'rgba(56, 189, 248, 0.48)');
        trailGrd.addColorStop(1, 'rgba(52, 211, 153, 0.88)');
        g.strokeStyle = trailGrd;
        g.lineWidth = 2.6;
        g.lineCap = 'round';
        g.beginPath();
        for (let k = 0; k <= 24; k++) {
          const pt = cubicPt(P, (pu * k) / 24);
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
        for (let k = 0; k <= 24; k++) {
          const s = Math.max(0, pu - 0.38 + (0.38 * k) / 24);
          const pt = cubicPt(P, s);
          if (k === 0) em.moveTo(pt[0], pt[1]); else em.lineTo(pt[0], pt[1]);
        }
        em.stroke();
        em.restore();

        emitGlowDot(hx, hy, 7.0, COL.mint, 1 - clamp((f - (row.start + 13)) / 3), 36, 1.9);
      }
      if (f >= row.start + 13 && f < row.start + 26) {
        emitLandingRipple(tx, ty, iv(f, row.start + 13, row.start + 26), 36, COL.mint);
      }
    });
  }

  // =========================================================================
  // ACT III-B (f1020..1452, 17.0–24.2 s): Build 3-Panel Studio 3D LNP-CRISPR Figure
  // =========================================================================
  const buildRows = [
    { label: 'search_icons',         start: 1158, end: 1188, target: [910, 520] },
    { label: 'create_journal_plate', start: 1188, end: 1216, target: [840, 290] },
    { label: 'place_icon ×6',        start: 1216, end: 1268, target: [1040, 395] },
    { label: 'add_bio_primitive ×2', start: 1268, end: 1308, target: [1520, 395] },
    { label: 'add_data_panels',      start: 1308, end: 1344, target: [1180, 680] },
    { label: 'run_reviewer_audit',   start: 1344, end: 1380, target: [840, 270] },
  ];

  const motionRows = [
    { label: 'configure_motion',     start: 1542, end: 1557, target: [1264, 686] },
    { label: 'add_motion_beat ×4',   start: 1557, end: 1572, target: [1060, 738] },
    { label: 'animate_nodes',        start: 1572, end: 1587, target: [1180, 818] },
    { label: 'validate_motion',      start: 1587, end: 1598, target: [1264, 441] },
  ];

  function renderAct3BBuild(f, alphaOverride = 1, hideByoPill = false) {
    drawStudioChrome(f, alphaOverride, hideByoPill);
    if (alphaOverride <= 0.05) return;

    drawToolRowsAndComets(f, buildRows, alphaOverride, true);

    // Right Studio Well header
    g.save();
    g.globalAlpha *= clamp(alphaOverride);
    drawM('Claude Code · 34 local MCP tools', 736, 198, 24, COL.ice, 'left', 1);
    drawM('127.0.0.1:47861/mcp', 736, 232, 20, COL.mint, 'left', 1);
    drawM('Nature 2-col · 183 × 116 mm', 1792, 198, 20, COL.secondary, 'right', 1);
    drawM('Editorial Scientific · Zero-attribution CC0-1.0', 1792, 232, 17.5, COL.mintHi, 'right', 1);

    // Waiting prompt state (`f < 1158`) inside right well
    if (f < 1158) {
      const waitU = arr(f, 1018, 16);
      g.save();
      g.globalAlpha *= waitU;
      g.strokeStyle = '#253244';
      g.lineWidth = 1.6;
      g.setLineDash([8, 8]);
      g.beginPath(); g.roundRect(819, 254, 890, 564, 10); g.stroke();
      g.setLineDash([]);
      g.restore();
      drawM('Ready · 183 × 116 mm Nature 2-col plate', 1264, 526, 23, COL.secondary, 'center', waitU);
      drawM('Waiting for Claude Code MCP tool calls...', 1264, 564, 19, '#7689A0', 'center', waitU);
      g.restore();
      return;
    }

    // Phase B1 (`f1158..1187`): `search_icons` fans in the 6 Studio 3D CC0/PD icon thumbnails!
    if (f >= 1158 && f < 1188) {
      const labels = ['IV dose', 'LNP cutaway', 'Liver', 'Endosome', 'Editor mRNA', 'Base editor'];
      for (let i = 0; i < 6; i++) {
        const thU = arr(f, 1160 + i * 3, 10);
        if (thU <= 0.001) continue;
        const cx = 824 + i * 176, cy = 516;
        const sc = lerp(0.88, 1.0, thU);
        g.save();
        g.globalAlpha *= thU;
        g.translate(cx, cy);
        g.scale(sc, sc);
        g.shadowColor = 'rgba(0, 0, 0, 0.36)';
        g.shadowBlur = 18;
        g.shadowOffsetY = 6;
        g.fillStyle = COL.paper;
        g.beginPath(); g.roundRect(-64, -64, 128, 128, 12); g.fill();
        g.shadowColor = 'transparent';
        g.strokeStyle = 'rgba(52, 211, 153, 0.65)';
        g.lineWidth = 1.8;
        g.stroke();
        drawContain(IM[`si${i}.svg`], -52, -52, 104, 104, 4);
        g.restore();
        drawM(labels[i], cx, cy + 92, 15, COL.secondary, 'center', thU);
      }
      drawM('6 zero-attribution Editorial CC0 assets matched (CC0-1.0)', 1264, 676, 20, COL.mintHi, 'center', arr(f, 1162, 10));
      g.restore();
      return;
    }

    // Phase B2+ (`f >= 1188`): Progressive assembly of the REAL 3-panel Studio 3D LNP-CRISPR SVG (`890 x 564` centered at `x=819, y=254`)
    const sheetSnap = arr(f, 1188, 12);
    const sx = 819, sy = 254, sw = 890, sh = 564;
    const pxPerMm = sw / 183;
    const sc = lerp(0.976, 1.0, sheetSnap);
    const dy = 24 * (1 - sheetSnap);

    g.save();
    g.translate(sx + sw * 0.5, sy + sh * 0.5 + dy);
    g.scale(sc, sc);
    g.translate(-(sx + sw * 0.5), -(sy + sh * 0.5));

    // Elevated white publication plate
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.44)';
    g.shadowBlur = 28;
    g.shadowOffsetY = 12;
    g.fillStyle = COL.paper;
    g.fillRect(sx, sy, sw, sh);
    g.restore();

    // Enter exact mm artboard space (`0..183 x 0..116 mm`)
    g.save();
    g.translate(sx, sy);
    g.scale(pxPerMm, pxPerMm);

    // 1. Frames & compartments (`create_journal_plate`, f >= 1188)
    const frU = arr(f, 1188, 12);
    drawLnpLayer('lnp_a_header', { alpha: frU });
    drawLnpLayer('lnp_comp_circ', { alpha: arr(f, 1192, 10) });
    drawLnpLayer('lnp_comp_cyto', { alpha: arr(f, 1196, 10) });
    drawLnpLayer('lnp_grp_nucleus', { alpha: arr(f, 1200, 10) });
    drawLnpLayer('lnp_panel_b_frame', { alpha: arr(f, 1202, 10) });
    drawLnpLayer('lnp_panel_c_frame', { alpha: arr(f, 1205, 10) });

    // 2. 6 Studio 3D Biological Actors (`place_icon ×6`, f1216..1268) with spring pop + selection brackets!
    const actors = [
      { key: 'lnp_grp_iv_dose',     t0: 1216, box: [6.0, 19.0, 16.0, 21.8], pivot: [14.0, 29.5] },
      { key: 'lnp_grp_lnp_circ',    t0: 1223, box: [26.0, 19.0, 16.0, 21.8], pivot: [34.0, 29.5] },
      { key: 'lnp_grp_liver',       t0: 1230, box: [46.0, 19.0, 16.0, 21.8], pivot: [54.0, 29.5] },
      { key: 'lnp_grp_endosome',    t0: 1237, box: [75.0, 19.0, 16.0, 21.8], pivot: [83.0, 29.5] },
      { key: 'lnp_grp_mrna_escape', t0: 1244, box: [105.5, 19.0, 17.0, 21.8], pivot: [114.0, 29.5] },
      { key: 'lnp_grp_base_editor', t0: 1251, box: [130.5, 19.0, 16.0, 21.8], pivot: [138.5, 29.5] },
    ];
    for (const a of actors) {
      if (f < a.t0) continue;
      const dt = f - a.t0;
      const ia = clamp((dt + 2) / 5);
      let isc = 1.0;
      if (dt < 8) isc = lerp(0.88, 1.04, S(f, a.t0, a.t0 + 8));
      else if (dt < 14) isc = lerp(1.04, 1.0, S(f, a.t0 + 8, a.t0 + 14));
      drawLnpLayer(a.key, { alpha: ia, scale: isc, pivotMm: a.pivot });

      if (dt < 18) {
        const ba = 1 - clamp((dt - 7) / 11);
        drawMmBrackets(a.box[0], a.box[1], a.box[2], a.box[3], ba * 0.92, pxPerMm);
      }
    }

    // 3. Parametric Primitives (`add_bio_primitive ×2`, f1268..1308): Phospholipid Bilayer + B-DNA + Edit Locus + 6 Connectors!
    if (f >= 1268) {
      const memU = S(f, 1268, 1286);
      drawLnpLayer('lnp_grp_membrane', {
        alpha: clamp(memU * 1.4),
        clipRectMm: [48, 8, 40, lerp(4, 46, memU)],
      });
      if (f < 1290) {
        drawMmBrackets(63.2, 12.2, 8.6, 38.6, 1 - S(f, 1280, 1290), pxPerMm);
      }
    }
    if (f >= 1276) {
      const dnaU = S(f, 1276, 1294);
      drawLnpLayer('lnp_grp_bdna_target', {
        alpha: clamp(dnaU * 1.4),
        clipRectMm: [148, 18, lerp(2, 34, dnaU), 24],
      });
      if (f < 1298) {
        drawMmBrackets(151.0, 24.5, 25.5, 10.5, 1 - S(f, 1288, 1298), pxPerMm);
      }
    }
    if (f >= 1288) {
      const locU = arr(f, 1288, 12);
      drawLnpLayer('lnp_grp_edit_locus', {
        alpha: locU,
        scale: lerp(0.86, 1.0, locU),
        pivotMm: [164.3, 32.0],
      });
      drawLnpLayer('lnp_a_ann_escape', { alpha: arr(f, 1284, 10) });
    }

    // 6 Connectors sweeping left-to-right (`f1274..1306`)
    const conns = [
      ['lnp_conn_iv_lnp',      21.2, 26.8, 1274],
      ['lnp_conn_lnp_liver',   41.2, 46.8, 1278],
      ['lnp_conn_liver_endo',  61.2, 75.8, 1282],
      ['lnp_conn_endo_mrna',   90.2, 106.8, 1286],
      ['lnp_conn_mrna_editor', 121.2, 131.3, 1290],
      ['lnp_conn_editor_dna',  145.7, 151.5, 1294],
    ];
    for (const [ck, x1, x2, ct0] of conns) {
      if (f < ct0) continue;
      const cu = S(f, ct0, ct0 + 10);
      drawLnpLayer(ck, { clipRectMm: [x1 - 0.5, 25, lerp(0, x2 - x1 + 1.0, cu), 10] });
    }

    // 4. Panels b & c Data Layers (`add_data_panels`, f1308..1344)
    if (f >= 1308) {
      const curU = S(f, 1308, 1328);
      drawLnpLayer('lnp_panel_b_curve', { clipRectMm: [18, 64, lerp(0, 68, curU), 40] });
      const ptU = S(f, 1312, 1332);
      drawLnpLayer('lnp_panel_b_points', { clipRectMm: [18, 64, lerp(0, 68, ptU), 40] });

      const offU = S(f, 1314, 1334);
      drawLnpLayer('lnp_panel_c_offtarget', { scaleX: 1, scaleY: offU, pivotMm: [140.0, 98.0] });

      const altU = S(f, 1320, 1340);
      drawLnpLayer('lnp_panel_c_alt', { scaleX: 1, scaleY: altU, pivotMm: [140.0, 98.0] });
    }

    g.restore(); // exit mm space

    // 5. Clipped Dual-Tone Reviewer #2 Laser Sweep (`f1346..1380`)
    if (f >= 1346 && f < 1380) {
      const scanU = S(f, 1346, 1380);
      const scanY = lerp(sy, sy + sh, scanU);
      const lOp = clamp(scanU / 0.08) * clamp((1 - scanU) / 0.10);
      g.save();
      g.beginPath(); g.rect(sx, sy, sw, sh); g.clip();
      const tail = g.createLinearGradient(0, scanY - 22, 0, scanY);
      tail.addColorStop(0, 'rgba(245, 158, 11, 0)');
      tail.addColorStop(0.42, `rgba(245, 158, 11, ${(0.15 * lOp).toFixed(3)})`);
      tail.addColorStop(1, `rgba(52, 211, 153, ${(0.30 * lOp).toFixed(3)})`);
      g.fillStyle = tail;
      g.fillRect(sx, scanY - 22, sw, 22);

      em.save();
      em.beginPath(); em.rect(sx, sy, sw, sh); em.clip();
      emitGlowLine(sx, scanY, sx + sw, scanY, COL.mint, 2.8, lOp, 14, 'butt');
      em.restore();
      g.restore();
    }

    g.restore(); // exit sheet scale/translate

    // Bottom preflight caption & 1.20 s stationary `✓ 100 PASS · 0 errors` hold (`f1380..1452`)
    if (f >= 1344) {
      drawM('Reviewer #2 · SVG preflight', 819, 860, 24, COL.secondary, 'left', arr(f, 1344, 8));
    }
    if (f >= 1380) {
      const passU = arr(f, 1380, 8);
      const py = 936 + 10 * (1 - passU);
      g.save();
      g.globalAlpha *= passU;
      drawCheckPath(g, 839, py - 16, 36, COL.mint, 5.8);
      g.restore();
      drawJ('100 PASS · 0 errors', 874, py, 48, 700, COL.mint, 'left', passU);
      if (f < 1388) {
        const gOp = (1 - iv(f, 1380, 1388)) * 0.9;
        emitGlowDot(839, py - 16, 8.0, COL.mint, gOp, 40, 1.9);
      }
    }

    g.restore();
  }

  // =========================================================================
  // ACT III-C (f1452..2124, 24.2–35.4 s — 11.2 s SHOWSTOPPER MOTION STUDIO!)
  // =========================================================================
  function getMotionCamera(f) {
    // Full plate resting camera: (91.5, 58.0, 1.00)
    if (f < 1596) return { x: 91.5, y: 58.0, z: 1.00 };
    // Beat 1 (`f1596..1716`, 26.6–28.6 s): zoom cleanly into Panel a left (`Circulation & liver uptake` + bilayer edge)
    if (f < 1716) {
      const u = smoother(iv(f, 1596, 1624));
      return {
        x: lerp(91.5, 55.0, u),
        y: lerp(58.0, 27.6, u),
        z: lerp(1.00, 2.22, u),
      };
    }
    // Beat 2 (`f1716..1848`, 28.6–30.8 s): pan across `Plasma membrane` & `Hepatocyte cytoplasm`
    if (f < 1848) {
      const u = smoother(iv(f, 1716, 1746));
      return {
        x: lerp(55.0, 92.5, u),
        y: lerp(27.6, 28.2, u),
        z: lerp(2.22, 2.24, u),
      };
    }
    // Beat 3 (`f1848..1974`, 30.8–32.9 s): pan into `Nucleus` (`Base editor` + `B-DNA` + `A·T -> G·C`, zero membrane stub!)
    if (f < 1974) {
      const u = smoother(iv(f, 1848, 1878));
      return {
        x: lerp(92.5, 148.5, u),
        y: lerp(28.2, 28.2, u),
        z: lerp(2.24, 2.42, u),
      };
    }
    // Beat 4 (`f1974..2124`, 32.9–35.4 s): glide cleanly to Panels b & c (`1.66x`, zero membrane peek!) -> pull back to full plate (`1.00x`)
    if (f < 2076) {
      const u = smoother(iv(f, 1974, 2012));
      return {
        x: lerp(148.5, 91.5, u),
        y: lerp(28.2, 88.0, u),
        z: lerp(2.42, 1.66, u),
      };
    }
    const uOut = smoother(iv(f, 2076, 2110));
    return {
      x: 91.5,
      y: lerp(88.0, 58.0, uOut),
      z: lerp(1.66, 1.00, uOut),
    };
  }

  function renderAct3CMotion(f) {
    drawStudioChrome(f, 1, false);

    // Fade out Build tool rows cleanly (`f1452..1464`), animate 4 Motion MCP tool rows (`f1542..1598`)
    const fadeOld = 1 - S(f, 1452, 1464);
    if (fadeOld > 0.005) drawToolRowsAndComets(f, buildRows, fadeOld, false);
    drawToolRowsAndComets(f, motionRows, 1, true);

    // Left drawer Motion confirmation card (`f >= 1596`, exact tokens!)
    if (f >= 1596) {
      const cardU = arr(f, 1596, 12);
      g.save();
      g.globalAlpha = cardU;
      g.fillStyle = '#0C1B16';
      g.beginPath(); g.roundRect(112, 718, 528, 166, 10); g.fill();
      g.strokeStyle = 'rgba(52, 211, 153, 0.56)';
      g.lineWidth = 1.6;
      g.stroke();
      drawCheckPath(g, 140, 756, 20, COL.mint, 3.2);
      g.restore();
      drawJ('Motion valid · 4 beats', 162, 764, 23, 700, COL.mint, 'left', cardU);
      drawM('16.0 s · 60 fps · Local', 128, 810, 19, COL.ice, 'left', cardU);
      drawM('4 zero-AI recipes · Zero cloud upload', 128, 850, 17, COL.secondary, 'left', cardU);
    }

    // Right studio well transition geometry
    const dockU = S(f, 1542, 1568);
    const isPlaying = f >= 1596;
    const playU = isPlaying ? iv(f, 1596, 2112) : 0; // sweeps 0.0 -> 1.0 across `26.6–35.2 s`, holds final frame `35.2–35.4 s`

    // Active beat index & copy
    const beatsInfo = [
      { num: '01 / 04', title: 'IV LNP delivery to liver',           start: 1596, end: 1716 },
      { num: '02 / 04', title: 'Membrane entry & endosomal escape',  start: 1716, end: 1848 },
      { num: '03 / 04', title: 'Nuclear A·T → G·C base editing',     start: 1848, end: 1974 },
      { num: '04 / 04', title: 'Dose efficacy & safety profile',     start: 1974, end: 2124 },
    ];
    let beatIdx = 0;
    if (f >= 1974) beatIdx = 3;
    else if (f >= 1848) beatIdx = 2;
    else if (f >= 1716) beatIdx = 1;

    const cam = getMotionCamera(f);

    // Right Studio Well header
    drawM('Motion Studio · Animate Figure', 736, 198, 24, COL.ice, 'left', 1);
    drawM('127.0.0.1:47861/mcp · 4 motion tools', 736, 228, 18, COL.mint, 'left', 1);

    if (dockU > 0.01) {
      const curSec = playU * 16.0;
      const tc = `00:${String(Math.floor(curSec)).padStart(2, '0')}.${Math.floor((curSec % 1) * 10)} / 00:16.0`;
      drawM(tc, 1792, 198, 21, isPlaying ? COL.mintHi : COL.secondary, 'right', dockU);
      drawM('16:9 · 1080p60 · Editorial', 1792, 228, 17, COL.secondary, 'right', dockU);
    } else {
      drawM('Nature 2-col · 183 × 116 mm', 1792, 198, 20, COL.secondary, 'right', 1);
    }

    // Dark 16:9 Motion Studio Viewport Housing (`x=736, y=242, w=1056, h=434`)
    if (dockU > 0.01) {
      g.save();
      g.globalAlpha = dockU;
      g.fillStyle = '#070A0F';
      g.beginPath(); g.roundRect(736, 242, 1056, 434, 10); g.fill();
      g.strokeStyle = isPlaying ? 'rgba(52, 211, 153, 0.45)' : '#253244';
      g.lineWidth = 1.6;
      g.stroke();
      g.restore();
    }

    // Active Video Viewport Box inside housing (`vx=744, vy=248, vw=1040, vh=386`)
    const vx = 744, vy = 248, vw = 1040, vh = 386;
    const vcx = vx + vw * 0.5, vcy = vy + vh * 0.5;
    const basePxPerMm = 362 / 116; // 3.1207 px/mm -> full plate 571x362 px centered cleanly at 1.0x

    // Smoothly morph sheet from Act III-B placement (`819, 254, 890, 564`) into the Motion Studio viewport (`dockU`)!
    const startCx = 819 + 445, startCy = 254 + 282, startPxMm = 890 / 183;
    const curCx = lerp(startCx, vcx, dockU);
    const curCy = lerp(startCy, vcy, dockU);
    const effPxMm = lerp(startPxMm, basePxPerMm * cam.z, dockU);
    const effCamX = lerp(91.5, cam.x, dockU);
    const effCamY = lerp(58.0, cam.y, dockU);

    // Clip cleanly to the Motion Studio video viewport once docked (or right well before docking)
    g.save();
    if (dockU > 0.05) {
      g.beginPath();
      g.roundRect(
        lerp(712, vx, dockU),
        lerp(246, vy, dockU),
        lerp(1104, vw, dockU),
        lerp(580, vh, dockU),
        6,
      );
      g.clip();
    }

    // Apply live camera transform into mm space (`0..183 x 0..116 mm`)!
    g.save();
    g.translate(curCx, curCy);
    g.scale(effPxMm, effPxMm);
    g.translate(-effCamX, -effCamY);

    // White publication artboard
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.44)';
    g.shadowBlur = 24 / effPxMm;
    g.shadowOffsetY = 8 / effPxMm;
    g.fillStyle = COL.paper;
    g.fillRect(0, 0, 183, 116);
    g.restore();

    // Compute per-beat spotlight dim weights & animated node states
    const playIntro = arr(f, 1596, 12);
    const dimBase = isPlaying ? lerp(1.0, 0.25, playIntro) : 1.0;

    // Beat emphasis weights (smooth transitions across beat boundaries)
    const b1On = isPlaying ? (1 - S(f, 1716, 1736)) : 1;
    const b2On = isPlaying ? (S(f, 1716, 1736) * (1 - S(f, 1848, 1868))) : 1;
    const b3On = isPlaying ? (S(f, 1848, 1868) * (1 - S(f, 1974, 1994))) : 1;
    const b4On = isPlaying ? S(f, 1974, 1994) : 1;
    const finalAll = isPlaying ? S(f, 2076, 2108) : 0;

    const alphaB1 = isPlaying ? Math.max(lerp(dimBase, 1.0, b1On), lerp(dimBase, 0.42, b2On), finalAll) : 1.0;
    const alphaB2 = isPlaying ? Math.max(lerp(dimBase, 1.0, b2On), lerp(dimBase, 0.42, b3On), finalAll) : 1.0;
    const alphaB3 = isPlaying ? Math.max(lerp(dimBase, 1.0, b3On), finalAll) : 1.0;
    const alphaB4 = isPlaying ? Math.max(lerp(dimBase, 1.0, b4On), finalAll) : 1.0;

    // Header & Compartment Frames
    drawLnpLayer('lnp_a_header', { alpha: isPlaying ? Math.max(0.75, finalAll) : 1.0 });
    drawLnpLayer('lnp_comp_circ', { alpha: alphaB1 });
    drawLnpLayer('lnp_comp_cyto', { alpha: alphaB2 });
    drawLnpLayer('lnp_grp_nucleus', { alpha: alphaB3 });

    // --- BEAT 1 (`f1596..1716`): IV dose -> LNP glides smoothly to Liver! ---
    const ivPop = isPlaying ? arr(f, 1604, 18) : 1;
    drawLnpLayer('lnp_grp_iv_dose', {
      alpha: alphaB1 * (isPlaying ? clamp(ivPop * 1.4) : 1),
      dxMm: isPlaying ? lerp(-4.5, 0, ivPop) : 0,
      scale: isPlaying ? lerp(0.86, 1.0, ivPop) : 1,
      pivotMm: [14.0, 29.5],
    });

    const cIvU = isPlaying ? S(f, 1620, 1638) : 1;
    if (cIvU > 0.01) {
      drawLnpLayer('lnp_conn_iv_lnp', { alpha: alphaB1, clipRectMm: [21.0, 25, lerp(0, 6.2, cIvU), 10] });
    }

    // LNP glides smoothly (`f1632..1674`) with soft paper-safe emerald travel halo!
    const lnpU = isPlaying ? S(f, 1632, 1672) : 1;
    const lnpDx = isPlaying ? lerp(-5.5, 0, lnpU) + Math.sin(lnpU * Math.PI) * 1.8 : 0;
    const lnpSc = isPlaying ? lerp(0.86, 1.0, arr(f, 1632, 16)) + Math.sin(lnpU * Math.PI) * 0.05 : 1;
    if (isPlaying && f >= 1632 && f < 1712) {
      const hOp = Math.sin(clamp((f - 1632) / 70) * Math.PI) * 0.42;
      const hx = 34.0 + lnpDx, hy = 27.6;
      const halo = g.createRadialGradient(hx, hy, 2, hx, hy, 11.5);
      halo.addColorStop(0, `rgba(16, 185, 129, ${(0.36 * hOp).toFixed(3)})`);
      halo.addColorStop(0.65, `rgba(52, 211, 153, ${(0.18 * hOp).toFixed(3)})`);
      halo.addColorStop(1, 'rgba(52, 211, 153, 0)');
      g.fillStyle = halo;
      g.beginPath(); g.arc(hx, hy, 11.5, 0, Math.PI * 2); g.fill();
    }
    drawLnpLayer('lnp_grp_lnp_circ', {
      alpha: alphaB1 * (isPlaying ? clamp(arr(f, 1632, 10)) : 1),
      dxMm: lnpDx,
      scale: lnpSc,
      pivotMm: [34.0, 29.5],
    });

    const cLnpU = isPlaying ? S(f, 1646, 1666) : 1;
    if (cLnpU > 0.01) {
      drawLnpLayer('lnp_conn_lnp_liver', { alpha: alphaB1, clipRectMm: [41.0, 25, lerp(0, 6.2, cLnpU), 10] });
    }

    const livU = isPlaying ? arr(f, 1648, 22) : 1;
    const livPulse = isPlaying && f >= 1656 && f < 1708 ? 1 + Math.sin(iv(f, 1656, 1708) * Math.PI) * 0.055 : 1;
    drawLnpLayer('lnp_grp_liver', {
      alpha: alphaB1 * (isPlaying ? lerp(0.32, 1.0, livU) : 1),
      scale: livPulse,
      pivotMm: [54.0, 29.5],
    });

    // --- BEAT 2 (`f1716..1848`): Membrane entry -> Endosome pulse -> Escape -> Editor mRNA slides out! ---
    const memGlow = isPlaying && f >= 1720 && f < 1770 ? Math.sin(iv(f, 1720, 1770) * Math.PI) : 0;
    if (memGlow > 0.01) {
      const mg = g.createLinearGradient(64, 12, 71, 48);
      mg.addColorStop(0, 'rgba(52, 211, 153, 0)');
      mg.addColorStop(0.5, `rgba(16, 185, 129, ${(0.20 * memGlow).toFixed(3)})`);
      mg.addColorStop(1, 'rgba(52, 211, 153, 0)');
      g.fillStyle = mg;
      g.fillRect(64.5, 12.5, 6.0, 36.0);
    }
    drawLnpLayer('lnp_grp_membrane', { alpha: alphaB2 });

    const cLivEndoU = isPlaying ? S(f, 1732, 1758) : 1;
    drawLnpLayer('lnp_conn_liver_endo', {
      alpha: alphaB2,
      clipRectMm: [61.0, 25, lerp(0, 15.2, isPlaying ? (f >= 1732 ? cLivEndoU : 0) : 1), 10],
    });

    // Endosome pops & pulses cleanly (`f1754..1798`) with optical ring!
    const endoPulseU = isPlaying && f >= 1756 && f < 1806 ? iv(f, 1756, 1806) : 0;
    const endoSc = endoPulseU > 0 ? 1 + Math.sin(endoPulseU * Math.PI) * 0.08 : 1;
    if (endoPulseU > 0.01 && endoPulseU < 0.99) {
      const er = lerp(6.8, 12.2, A(endoPulseU));
      const ea = (1 - endoPulseU) * 0.72;
      g.save();
      g.strokeStyle = `rgba(0, 102, 78, ${ea.toFixed(3)})`;
      g.lineWidth = 0.36;
      g.beginPath(); g.arc(83.0, 28.0, er, 0, Math.PI * 2); g.stroke();
      g.restore();
    }
    drawLnpLayer('lnp_grp_endosome', {
      alpha: alphaB2,
      scale: endoSc,
      pivotMm: [83.0, 28.0],
    });

    drawLnpLayer('lnp_a_ann_escape', { alpha: alphaB2 * (isPlaying ? arr(f, 1774, 12) : 1) });
    const cEndoMrnaU = isPlaying ? S(f, 1774, 1802) : 1;
    drawLnpLayer('lnp_conn_endo_mrna', {
      alpha: alphaB2,
      clipRectMm: [90.0, 25, lerp(0, 17.2, isPlaying ? (f >= 1774 ? cEndoMrnaU : 0) : 1), 10],
    });

    // Editor mRNA slides out cleanly from the escape arrow (`f1790..1830`)!
    const mrnaU = isPlaying ? arr(f, 1788, 28) : 1;
    drawLnpLayer('lnp_grp_mrna_escape', {
      alpha: alphaB2 * (isPlaying ? (f >= 1786 ? clamp(mrnaU * 1.4) : 0.25) : 1),
      dxMm: isPlaying && f >= 1786 ? lerp(-6.5, 0, mrnaU) : 0,
      scale: isPlaying && f >= 1786 ? lerp(0.88, 1.0, mrnaU) : 1,
      pivotMm: [114.0, 29.5],
    });

    // --- BEAT 3 (`f1848..1974`): Nuclear Base Editor -> B-DNA -> Crisp Emerald `A·T → G·C` Optical Pulse! ---
    const cMrnaEdU = isPlaying ? S(f, 1854, 1874) : 1;
    drawLnpLayer('lnp_conn_mrna_editor', {
      alpha: alphaB3,
      clipRectMm: [121.0, 25, lerp(0, 10.6, isPlaying ? (f >= 1854 ? cMrnaEdU : 0) : 1), 10],
    });

    const edU = isPlaying ? S(f, 1866, 1898) : 1;
    drawLnpLayer('lnp_grp_base_editor', {
      alpha: alphaB3,
      dxMm: isPlaying && f >= 1866 ? lerp(-5.5, 0, edU) : 0,
      scale: isPlaying && f >= 1866 ? lerp(0.90, 1.0, edU) : 1,
      pivotMm: [138.5, 29.5],
    });

    const cEdDnaU = isPlaying ? S(f, 1884, 1900) : 1;
    drawLnpLayer('lnp_conn_editor_dna', {
      alpha: alphaB3,
      clipRectMm: [145.5, 25, lerp(0, 6.4, isPlaying ? (f >= 1884 ? cEdDnaU : 0) : 1), 10],
    });

    drawLnpLayer('lnp_grp_bdna_target', { alpha: alphaB3 });

    // `A·T → G·C` edit locus radiates crisp concentric emerald optical pulses (`f1896..1972`, peaking cleanly at proof `31.8 s` = `f1908`!)
    const editActive = isPlaying && f >= 1894 && f < 1974;
    if (editActive) {
      const glowPulse = 0.55 + 0.45 * Math.sin((f - 1894) * 0.16);
      const ex = 164.3, ey = 29.75;
      // Soft emerald radial glow on target base pair
      const eGrd = g.createRadialGradient(ex, ey, 1.2, ex, ey, 10.5);
      eGrd.addColorStop(0, `rgba(16, 185, 129, ${(0.34 * glowPulse).toFixed(3)})`);
      eGrd.addColorStop(0.55, `rgba(52, 211, 153, ${(0.16 * glowPulse).toFixed(3)})`);
      eGrd.addColorStop(1, 'rgba(52, 211, 153, 0)');
      g.fillStyle = eGrd;
      g.beginPath(); g.arc(ex, ey, 10.5, 0, Math.PI * 2); g.fill();

      // Two staggered concentric optical ripples expanding from exact B-DNA edit site (164.3, 29.75)
      for (const phaseOff of [0, 0.5]) {
        const ru = ((f - 1894) / 38 + phaseOff) % 1;
        const rr = lerp(4.2, 11.8, A(ru));
        const ra = (1 - ru) * (1 - ru) * 0.85;
        g.save();
        g.strokeStyle = `rgba(0, 128, 96, ${ra.toFixed(3)})`;
        g.lineWidth = lerp(0.46, 0.18, ru);
        g.beginPath(); g.arc(ex, ey, rr, 0, Math.PI * 2); g.stroke();
        g.restore();
      }
    }
    const locPop = isPlaying && f >= 1894 && f < 1922 ? 1 + Math.sin(iv(f, 1894, 1922) * Math.PI) * 0.06 : 1;
    drawLnpLayer('lnp_grp_edit_locus', {
      alpha: alphaB3,
      scale: locPop,
      pivotMm: [164.3, 32.0],
    });

    // --- BEAT 4 (`f1974..2124`): Panels b & c Live Data Reveal! ---
    drawLnpLayer('lnp_panel_b_frame', { alpha: alphaB4 });
    drawLnpLayer('lnp_panel_c_frame', { alpha: alphaB4 });

    const bCurveU = isPlaying ? (f >= 2002 ? S(f, 2002, 2058) : 0) : 1;
    if (bCurveU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_b_curve', {
        alpha: alphaB4,
        clipRectMm: [18, 64, lerp(0, 68, isPlaying ? bCurveU : 1), 40],
      });
    }
    const bPtsU = isPlaying ? (f >= 2008 ? S(f, 2008, 2062) : 0) : 1;
    if (bPtsU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_b_points', {
        alpha: alphaB4,
        clipRectMm: [18, 64, lerp(0, 68, isPlaying ? bPtsU : 1), 40],
      });
    }

    // Panel c bars rise smoothly & proportionally upward from the exact x-axis baseline `y = 98.0 mm`!
    const cOffU = isPlaying ? (f >= 2012 ? S(f, 2012, 2054) : 0) : 1;
    if (cOffU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_c_offtarget', {
        alpha: alphaB4,
        scaleX: 1,
        scaleY: isPlaying ? cOffU : 1,
        pivotMm: [140.0, 98.0],
      });
    }
    const cAltU = isPlaying ? (f >= 2024 ? S(f, 2024, 2068) : 0) : 1;
    if (cAltU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_c_alt', {
        alpha: alphaB4,
        scaleX: 1,
        scaleY: isPlaying ? cAltU : 1,
        pivotMm: [140.0, 98.0],
      });
    }

    // Subtle traveling focal pins along active connectors & curve leading edge in screen-consistent size!
    const drawMmPin = (mmX, mmY, a) => {
      if (a <= 0.02) return;
      const sxPin = curCx + (mmX - effCamX) * effPxMm;
      const syPin = curCy + (mmY - effCamY) * effPxMm;
      g.save();
      g.setTransform(2, 0, 0, 2, 0, 0);
      drawPaperFocalPin(sxPin, syPin, a, 0.92);
      g.restore();
    };
    if (isPlaying) {
      if (f >= 1620 && f < 1638) drawMmPin(lerp(21.5, 26.5, cIvU), 29.75, Math.sin(cIvU * Math.PI));
      if (f >= 1646 && f < 1666) drawMmPin(lerp(41.5, 46.5, cLnpU), 29.75, Math.sin(cLnpU * Math.PI));
      if (f >= 1732 && f < 1758) drawMmPin(lerp(61.5, 75.5, cLivEndoU), 29.75, Math.sin(cLivEndoU * Math.PI));
      if (f >= 1774 && f < 1802) drawMmPin(lerp(90.5, 106.5, cEndoMrnaU), 29.75, Math.sin(cEndoMrnaU * Math.PI));
      if (f >= 1854 && f < 1874) drawMmPin(lerp(121.5, 131.0, cMrnaEdU), 29.75, Math.sin(cMrnaEdU * Math.PI));
      if (f >= 1884 && f < 1900) drawMmPin(lerp(146.0, 151.1, cEdDnaU), 29.75, Math.sin(cEdDnaU * Math.PI));
      if (f >= 2004 && f < 2054) {
        const cxMm = lerp(21.0, 82.0, bCurveU);
        const cyMm = lerp(97.5, 71.5, Math.pow(bCurveU, 0.58));
        drawMmPin(cxMm, cyMm, Math.sin(bCurveU * Math.PI) * 0.92);
      }
      // Paper-safe emissive pulse highlight on edit locus in Beat 3
      if (editActive) {
        const exS = curCx + (164.3 - effCamX) * effPxMm;
        const eyS = curCy + (29.75 - effCamY) * effPxMm;
        const pGlow = 0.55 + 0.45 * Math.sin((f - 1894) * 0.16);
        em.save();
        em.beginPath(); em.rect(vx, vy, vw, vh); em.clip();
        em.globalAlpha = 0.48 * pGlow;
        const eGrd = em.createRadialGradient(exS, eyS, 2, exS, eyS, 54);
        eGrd.addColorStop(0, '#6EE7B7');
        eGrd.addColorStop(0.5, COL.mint);
        eGrd.addColorStop(1, 'rgba(0,0,0,0)');
        em.fillStyle = eGrd;
        em.beginPath(); em.arc(exS, eyS, 54, 0, Math.PI * 2); em.fill();
        em.restore();
      }
    }

    g.restore(); // exit mm space
    g.restore(); // exit viewport clip

    // Subtle Lower-Third Caption Bar inside the dark Motion Studio housing (`y=636..674`, completely clear of clipped video!)
    if (dockU > 0.05) {
      const capA = dockU;
      const b = beatsInfo[beatIdx];
      const wPref = drawM(b.num, 758, 661, 18, COL.mintHi, 'left', capA);
      drawJ(` · ${b.title}`, 758 + wPref + 4, 661, 18.5, 600, COL.ice, 'left', capA);

      // Right-aligned live Camera Zoom pill (`CAM 2.24×`)
      const zoomTag = `CAM ${cam.z.toFixed(2)}×`;
      const tagW = Math.round(measureM(zoomTag, 15.5) + 28);
      g.save();
      g.globalAlpha = capA;
      g.fillStyle = isPlaying ? '#0D291F' : '#131A24';
      g.beginPath(); g.roundRect(1772 - tagW, 642, tagW, 26, 6); g.fill();
      g.strokeStyle = isPlaying ? 'rgba(52, 211, 153, 0.65)' : '#2B3647';
      g.lineWidth = 1.2;
      g.stroke();
      g.restore();
      drawM(zoomTag, 1772 - tagW * 0.5, 660, 15.5, isPlaying ? COL.mintHi : COL.secondary, 'center', capA);
    }

    // Fade out Act III-B bottom PASS badge cleanly during intro (`f1452..1468`)
    if (f < 1545) {
      if (fadeOld > 0.01) {
        drawM('Reviewer #2 · SVG preflight', 819, 860, 24, COL.secondary, 'left', fadeOld);
        g.save();
        g.globalAlpha = fadeOld;
        drawCheckPath(g, 839, 920, 36, COL.mint, 5.8);
        g.restore();
        drawJ('100 PASS · 0 errors', 874, 936, 48, 700, COL.mint, 'left', fadeOld);
      } else {
        const hintA = arr(f, 1466, 12) * (1 - S(f, 1532, 1545));
        drawM('189 verified Editorial nodes & 3 panels ready to animate', 1264, 886, 22, COL.secondary, 'center', hintA);
      }
    }

    // --- 5-Lane Bottom Motion Timeline (`x=736, y=686, w=1056, h=232`) ---
    if (dockU > 0.005) {
      const tlX = 736, tlW = 1056, tlH = 232;
      const tlY = lerp(1006, 686, dockU);
      const trackX = 934, trackW = 842; // 198 px left gutter cleanly fits `Base Editor & DNA`!

      g.save();
      g.beginPath(); g.roundRect(706, 154, 1116, 836, 12); g.clip();
      g.globalAlpha = dockU;

      g.fillStyle = '#090D13';
      g.beginPath(); g.roundRect(tlX, tlY, tlW, tlH, 10); g.fill();
      g.strokeStyle = '#253244';
      g.lineWidth = 1.6;
      g.stroke();

      // Ruler header bar (`h=34`)
      g.fillStyle = '#0F151E';
      g.beginPath(); g.roundRect(tlX + 1, tlY + 1, tlW - 2, 33, [9, 9, 0, 0]); g.fill();
      g.strokeStyle = '#1E2A3A';
      g.lineWidth = 1;
      g.beginPath(); g.moveTo(tlX, tlY + 34); g.lineTo(tlX + tlW, tlY + 34); g.stroke();

      g.fillStyle = isPlaying ? COL.mint : '#64748B';
      g.beginPath();
      g.moveTo(tlX + 16, tlY + 10);
      g.lineTo(tlX + 27, tlY + 17);
      g.lineTo(tlX + 16, tlY + 24);
      g.closePath();
      g.fill();
      drawJ('Timeline', tlX + 36, tlY + 23, 15.5, 600, COL.ice, 'left', dockU);

      for (let s = 0; s <= 16; s += 4) {
        const tx = trackX + (s / 16) * (trackW - 4);
        g.strokeStyle = '#2A394D';
        g.lineWidth = 1.2;
        g.beginPath(); g.moveTo(tx, tlY + 26); g.lineTo(tx, tlY + 34); g.stroke();
        drawM(`${s}s`, s === 0 ? tx + 8 : s === 16 ? tx - 2 : tx + 5, tlY + 21, 13.5, '#7E90A6', s === 16 ? 'right' : 'left', dockU);
      }

      g.strokeStyle = '#1F2B3B';
      g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(trackX - 10, tlY + 34); g.lineTo(trackX - 10, tlY + tlH); g.stroke();

      // Exact 5 Track Lanes requested by user
      const laneLabels = [
        'Beats & Cam',
        'LNP & Bilayer',
        'Endosome & mRNA',
        'Base Editor & DNA',
        'Panels b & c',
      ];
      const laneH = 32, laneGap = 6;
      const laneY0 = tlY + 42;
      laneLabels.forEach((lbl, li) => {
        const ly = laneY0 + li * (laneH + laneGap);
        g.fillStyle = li % 2 === 0 ? 'rgba(20, 27, 38, 0.58)' : 'rgba(15, 21, 30, 0.45)';
        g.beginPath(); g.roundRect(trackX - 2, ly, trackW, laneH, 5); g.fill();
        drawM(lbl, tlX + 14, ly + 21, 14, li === 0 ? COL.ice : COL.secondary, 'left', dockU);
      });

      const sToX = (sec) => trackX + (sec / 16) * (trackW - 6);

      // Lane 0 (`Beats & Cam`): 4 emerald beat blocks (`0–4s`, `4–8.2s`, `8.2–12s`, `12–16s`)
      if (f >= 1557) {
        const bClips = [
          [0.0, 4.0, '01 Delivery'],
          [4.0, 8.2, '02 Escape'],
          [8.2, 12.0, '03 Base Edit'],
          [12.0, 16.0, '04 Readouts'],
        ];
        bClips.forEach(([s0, s1, lbl], i) => {
          const bu = arr(f, 1557 + i * 3, 10);
          if (bu <= 0.01) return;
          const bx = sToX(s0) + 2;
          const bw = sToX(s1) - sToX(s0) - 5;
          const by = laneY0 + 3;
          const isCur = isPlaying && beatIdx === i;
          g.save();
          g.globalAlpha = dockU * bu;
          g.fillStyle = isCur ? '#113829' : '#0E241C';
          g.beginPath(); g.roundRect(bx, by, bw, 26, 5); g.fill();
          g.strokeStyle = isCur ? COL.mintHi : 'rgba(52, 211, 153, 0.54)';
          g.lineWidth = isCur ? 1.8 : 1.2;
          g.stroke();
          g.restore();
          drawJ(lbl, bx + bw * 0.5, by + 18, 13.5, 600, isCur ? COL.ice : COL.mintHi, 'center', dockU * bu);
        });
      }

      // Lanes 1–4 populated by `animate_nodes` (`f >= 1572`)
      if (f >= 1572) {
        const nodeClips = [
          // [laneIdx, s0, s1, label, beatActive, colorMode]
          [1, 0.2, 3.9,  'IV → LNP → Liver',        0, 'cyan'],
          [1, 4.1, 6.4,  'Bilayer',                 1, 'cyan'],
          [2, 4.4, 8.1,  'Endosome → mRNA',         1, 'teal'],
          [3, 8.3, 11.9, 'Editor · B-DNA · A→G',    2, 'mint'],
          [4, 12.1, 15.8,'Dose curve · Safety',     3, 'amber'],
        ];
        nodeClips.forEach(([li, s0, s1, lbl, bi, mode], idx) => {
          const nu = arr(f, 1572 + idx * 2, 10);
          if (nu <= 0.01) return;
          const bx = sToX(s0) + 2;
          const bw = sToX(s1) - sToX(s0) - 4;
          const by = laneY0 + li * (laneH + laneGap) + 3;
          const isCur = isPlaying && beatIdx === bi;
          const fillCol = mode === 'amber'
            ? (isCur ? '#342410' : '#21180E')
            : mode === 'mint'
              ? (isCur ? '#103427' : '#0D211B')
              : (isCur ? '#133240' : '#0F202B');
          const strokeCol = mode === 'amber'
            ? (isCur ? '#FBBF24' : 'rgba(245, 158, 11, 0.52)')
            : mode === 'mint'
              ? (isCur ? COL.mintHi : 'rgba(52, 211, 153, 0.52)')
              : (isCur ? COL.cyan : 'rgba(56, 189, 248, 0.48)');
          g.save();
          g.globalAlpha = dockU * nu;
          g.fillStyle = fillCol;
          g.beginPath(); g.roundRect(bx, by, bw, 26, 5); g.fill();
          g.strokeStyle = strokeCol;
          g.lineWidth = isCur ? 1.7 : 1.1;
          g.stroke();
          g.restore();
          drawM(lbl, bx + bw * 0.5, by + 17.5, 12, isCur ? COL.ice : COL.secondary, 'center', dockU * nu);
        });
      }

      // Glowing Emerald Playhead Needle sweeping `0s -> 16s`
      const phX = lerp(trackX + 2, trackX + trackW - 6, playU);
      g.strokeStyle = COL.mint;
      g.lineWidth = 2.4;
      g.beginPath(); g.moveTo(phX, tlY + 35); g.lineTo(phX, tlY + tlH - 6); g.stroke();
      g.fillStyle = COL.mintHi;
      g.beginPath();
      g.moveTo(phX, tlY + 28);
      g.lineTo(phX + 6, tlY + 35);
      g.lineTo(phX, tlY + 42);
      g.lineTo(phX - 6, tlY + 35);
      g.closePath();
      g.fill();

      em.save();
      em.beginPath(); em.roundRect(706, 154, 1116, 836, 12); em.clip();
      emitGlowLine(phX, tlY + 35, phX, tlY + tlH - 6, COL.mint, 2.4, dockU * (isPlaying ? 0.95 : 0.45), 14);
      em.restore();

      g.restore();
    }

    // Bottom Export Chips (`MP4 · WebP · GIF · WebM` + `Paper threads · Video abstracts · Talks`, `y=928..968`)
    if (f >= 1588) {
      const outU = arr(f, 1588, 14);
      const formats = ['MP4', 'WebP', 'GIF', 'WebM'];
      let fx = 736;
      const fy = 928;
      const fh = 42;
      formats.forEach((fmt) => {
        const fw = Math.round(measureM(fmt, 18) + 34);
        g.save();
        g.globalAlpha = outU;
        g.fillStyle = '#0D211A';
        g.beginPath(); g.roundRect(fx, fy, fw, fh, 8); g.fill();
        g.strokeStyle = 'rgba(52, 211, 153, 0.56)';
        g.lineWidth = 1.5;
        g.stroke();
        g.restore();
        drawM(fmt, fx + fw * 0.5, fy + 27, 18, COL.mintHi, 'center', outU);
        fx += fw + 10;
      });

      drawJ('Paper threads · Video abstracts · Talks', 1792, 956, 20.5, 600, COL.ice, 'right', outU);
    }
  }

  // =========================================================================
  // ACT III MASTER ROUTER (f804..2124, 13.4–35.4 s):
  //   f804..984:   Full-bleed BYO-AI Hero Beat (3.00 s clean hold)
  //   f984..1032:  Smooth Hero Morph (`Claude Code` card + `127.0.0.1:47861/mcp` glide into Copilot!)
  //   f1032..1452: Act III-B Build Figure (3-panel Studio 3D LNP-CRISPR + 100 PASS)
  //   f1452..2124: Act III-C Motion Studio Showstopper (11.2 s!)
  // =========================================================================
  function renderAct3(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    // Phase III-A clean full-bleed BYO-AI hero hold (`13.4–16.4 s`, `f804..984`)
    if (f < 984) {
      renderAct3AByoHero(f, 1, false);
      return;
    }

    // Smooth Morph (`16.4–17.2 s`, `f984..1032`): Active Claude Code card + MCP pill glide into Copilot!
    if (f < 1032) {
      const mU = smoother(iv(f, 984, 1032));
      const heroFade = 1 - S(f, 984, 1008);
      const studioIn = S(f, 994, 1026);

      // 1. Emerging Studio Split-Screen behind the gliding card (hide static BYO pill until morph lands)
      if (studioIn > 0.005) {
        renderAct3BBuild(f, studioIn, true);
      }

      // 2. Fading full-bleed BYO-AI background elements (excluding Claude Code card which is mid-flight!)
      if (heroFade > 0.005) {
        renderAct3AByoHero(f, heroFade, true);
      }

      // 3. Morphing `Claude Code` card `(148, 344, 382, 182, r=16)` -> Copilot emerald pill `(112, 224, 528, 42, r=21)`
      const mx = lerp(148, 112, mU);
      const my = lerp(344, 224, mU);
      const mw = lerp(382, 528, mU);
      const mh = lerp(182, 42, mU);
      const mr = lerp(16, 21, mU);

      g.save();
      g.fillStyle = mixHex('#0D271E', '#0B241C', mU);
      g.shadowColor = 'rgba(16, 185, 129, 0.34)';
      g.shadowBlur = lerp(30, 14, mU);
      g.shadowOffsetY = lerp(10, 2, mU);
      g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.fill();
      g.shadowColor = 'transparent';
      g.strokeStyle = COL.mint;
      g.lineWidth = lerp(2.4, 1.6, mU);
      g.stroke();
      g.restore();

      // Subtle emerald glow halo during flight
      const flightGlow = Math.sin(mU * Math.PI) * 0.65;
      if (flightGlow > 0.01) {
        em.save();
        em.globalAlpha = flightGlow;
        em.strokeStyle = COL.mint;
        em.lineWidth = 6;
        em.beginPath(); em.roundRect(mx, my, mw, mh, mr); em.stroke();
        em.restore();
      }

      // Crossfade internal content: bright & crisp throughout flight (zero muddy mid-fade dip!)
      const oldCardAlpha = 1 - smooth((mU - 0.04) / 0.28);
      const newPillAlpha = smooth((mU - 0.24) / 0.34);
      if (oldCardAlpha > 0.01) {
        g.save();
        g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.clip();
        drawJ('Claude Code', mx + 24, my + Math.min(108, mh * 0.56), lerp(28, 22, mU), 700, COL.ice, 'left', oldCardAlpha);
        drawJ('Anthropic subscription', mx + 24, my + Math.min(139, mh * 0.78), 18, 500, COL.mintHi, 'left', oldCardAlpha);
        g.restore();
      }
      if (newPillAlpha > 0.01) {
        g.save();
        g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.clip();
        const byoText = 'Claude Code · Your AI subscription · $0 AI markup';
        const byoW = measureJ(byoText, 17, 600);
        const cx = mx + mw * 0.5;
        const cy = my + mh * 0.5;
        const dotX = cx - (byoW + 18) * 0.5 + 4.5;
        g.globalAlpha = newPillAlpha;
        g.fillStyle = COL.mint;
        g.beginPath(); g.arc(dotX, cy, 4.5, 0, Math.PI * 2); g.fill();
        drawJ(byoText, dotX + 13, cy + 6, 17, 600, COL.mintHi, 'left', newPillAlpha);
        g.restore();
      }

      // 4. Morphing `127.0.0.1:47861/mcp` pill gliding cleanly from bridge -> right studio well MCP header
      const px = lerp(532, 736, mU);
      const py = lerp(788, 210, mU);
      const pillAlpha = Math.sin(mU * Math.PI) * 0.92 + (1 - Math.abs(mU - 0.5) * 2) * 0.08;
      if (pillAlpha > 0.02) {
        const txt = '127.0.0.1:47861/mcp';
        const pw = Math.round(measureM(txt, 18) + 28);
        g.save();
        g.globalAlpha = clamp(pillAlpha);
        g.fillStyle = '#0B1D17';
        g.beginPath(); g.roundRect(px - 10, py - 4, pw, 32, 16); g.fill();
        g.strokeStyle = 'rgba(52, 211, 153, 0.72)';
        g.lineWidth = 1.4;
        g.stroke();
        g.restore();
        drawM(txt, px + 4, py + 18, 18, COL.mintHi, 'left', clamp(pillAlpha));
      }
      return;
    }

    // Act III-B Build Figure (`17.2–24.2 s`, `f1032..1452`)
    if (f < 1452) {
      renderAct3BBuild(f, 1, false);
      return;
    }

    // Act III-C Motion Studio (`24.2–35.4 s`, `f1452..2124`)
    renderAct3CMotion(f);
  }

  // =========================================================================
  // ACT IV (2124–2412, 35.4–40.2 s):
  //   4A (f2124..2268, 2.40 s): Your figure. Your file. (REAL 3-panel Studio 3D LNP-CRISPR card!)
  //   4B (f2268..2412, 2.40 s): Free. Local. Open source.
  // =========================================================================
  function renderAct4(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    if (f < 2268) {
      const u = arr(f, 2124, 14);
      drawJ('Your figure. Your file.', 120, 272 + 24 * (1 - u), 72, 700, COL.ice, 'left', u);
      drawM('.figsmith · Git-friendly JSON', 120, 386 + 18 * (1 - u), 29, COL.mintHi, 'left', u);
      drawJ('Automatic credits', 120, 492 + 18 * (1 - u), 36, 600, COL.ice, 'left', u);

      g.save();
      g.globalAlpha = u;
      g.strokeStyle = COL.border;
      g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(120, 576); g.lineTo(820, 576); g.stroke();
      g.restore();

      drawM('SVG · Type-42 PDF · 600 dpi PNG', 120, 662, 27, COL.secondary, 'left', u);
      drawM('MP4 / WebP / GIF', 120, 720, 27, COL.mintHi, 'left', u);

      // Subtle blueprint grid vignette behind right floating 3-panel Studio 3D card
      drawBlueprintGrid(920, 198, 926, 626, u * 0.78);

      // Real 183 x 116 mm Studio 3D LNP-CRISPR plate (`840 x 532 px` at `x=964, y=246`)
      const cw = 840, ch = 532, cx = 964, cy = 246;
      const sc = lerp(0.976, 1.0, u);
      const dy = 26 * (1 - u);
      g.save();
      g.globalAlpha = u;
      g.translate(cx + cw * 0.5, cy + ch * 0.5 + dy);
      g.scale(sc, sc);
      g.shadowColor = 'rgba(0, 0, 0, 0.48)';
      g.shadowBlur = 32;
      g.shadowOffsetY = 14;
      g.fillStyle = COL.paper;
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.fill();
      g.shadowColor = 'transparent';
      g.save();
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.clip();
      g.imageSmoothingEnabled = true;
      g.imageSmoothingQuality = 'high';
      g.drawImage(IM['lnp_full.svg'], -cw * 0.5, -ch * 0.5, cw, ch);
      g.restore();
      g.strokeStyle = 'rgba(52, 211, 153, 0.36)';
      g.lineWidth = 1.6;
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.stroke();
      g.restore();

      // 6 registration hairlines + emerald checkmarks beneath the plate for the 6 verified zero-attribution Studio 3D icons
      const iconCentersMm = [14.0, 34.0, 54.0, 83.0, 114.0, 138.5];
      iconCentersMm.forEach((mx, i) => {
        const tu = arr(f, 2138 + 5 * i, 12);
        if (tu <= 0.001) return;
        const tx = cx + (mx / 183) * cw;
        g.save();
        g.globalAlpha = tu;
        g.strokeStyle = 'rgba(52, 211, 153, 0.52)';
        g.lineWidth = 1.6;
        g.beginPath(); g.moveTo(tx, cy + ch + 2); g.lineTo(tx, cy + ch + 28); g.stroke();
        drawCheckPath(g, tx, cy + ch + 46, 17, COL.mint, 2.8);
        g.restore();
      });
      drawM('6 zero-attribution Editorial CC0 credits · 100 PASS', cx + cw * 0.5, cy + ch + 86, 18, COL.mintHi, 'center', arr(f, 2152, 14));
      return;
    }

    // 2268..2412 (2.40 s): Free. Local. Open source.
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
      const pu = arr(f, 2268 + 6 * i, 14);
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
  // ACT V (2412–2640, 40.2–44.0 s): FigSmith emblem lockup, SDF-cleared rings,
  // static legal disclosures, smooth fade to pure #07090D (`f0 === f2639`)
  // =========================================================================
  function renderAct5(f) {
    g.fillStyle = COL.obsidian;
    g.fillRect(0, 0, W, H);

    const markU = arr(f, 2412, 26);
    const nameU = arr(f, 2412, 18);
    const domU = arr(f, 2426, 18);
    const suiteU = arr(f, 2440, 18);

    const arcRot = (1 - S(f, 2412, 2454)) * (18 * Math.PI / 180);
    drawFigSmithMark(960, 334, 152, {
      alpha: markU,
      arcRotRad: arcRot,
      showCenterDot: true,
      glow: 0.78 * markU,
    });

    drawJ('FigSmith', 960, 556 + 24 * (1 - nameU), 118, 700, COL.ice, 'center', nameU);
    if (f >= 2466 && f <= 2550) {
      const shU = S(f, 2466, 2550);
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

    // Legal disclosures static from f2444 through fade (> 3.0 s readable hold)
    if (f >= 2444) {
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
  // Master Frame Director (Strict half-open intervals, exact f0===f2639 loop!)
  // =========================================================================
  function directFrame(f) {
    em.fillStyle = '#000000';
    em.fillRect(0, 0, W, H);

    let ringsAmt = 0;
    let fade = f < 8 ? S(f, 0, 8) : 1.0; // Guarantees f0 === f2639 === pure solid #07090D!
    let bloomMask = [0, 0, 1, 1];

    if (f < 348) {
      renderAct1(f);
    } else if (f < 360) {
      const su = S(f, 348, 360);
      const edgeX = W * (1 - su);
      const edgeVis = clamp(su / 0.08) * clamp((1 - su) / 0.08);
      renderAct1(348);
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
    } else if (f < 792) {
      renderAct2(f);
    } else if (f < 804) {
      const su = S(f, 792, 804);
      const edgeY = lerp(190, H, su);
      const edgeVis = clamp(su / 0.08) * clamp((1 - su) / 0.08);
      renderAct2(792);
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
    } else if (f < 2124) {
      renderAct3(f);
    } else if (f < 2412) {
      renderAct4(f);
    } else {
      renderAct5(f);
      ringsAmt = S(f, 2412, 2456) * 0.88;
      if (f >= 2616) {
        fade = 1 - S(f, 2616, 2640);
      }
    }

    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.bindTexture(gl.TEXTURE_2D, texScene);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, c2d);
    gl.bindTexture(gl.TEXTURE_2D, texEmissive);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, cEm);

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
// Local Transport + FFmpeg Master H.264 BT.709 + Exact-44s Direct-RGB WebP + Contact Sheet QC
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
import struct, sys
from pathlib import Path
from PIL import Image

scratch = Path(sys.argv[1])
raw_dir = Path(sys.argv[2])
webp_out = scratch / sys.argv[3]
base_fps = float(sys.argv[4])
total_ms = int(sys.argv[5])

paths = sorted(raw_dir.glob('f_*.png'))
assert len(paths) > 0, f'No direct RGB frames in {raw_dir}'

# Lock 960x540 first for crisp README/social delivery; exact 44,000 ms per-frame durations + kmax=1 (<= 6.5 MB / 6,500,000 B decimal cap)
MAX_WEBP_BYTES = 6_500_000
candidates = [
    (960, 540, 10.0, 76),
    (960, 540, 10.0, 74),
    (960, 540, 10.0, 70),
    (960, 540,  9.0, 76),
    (960, 540,  9.0, 72),
    (854, 480, 10.0, 76),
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

    # Independently parse RIFF/ANMF binary chunks to verify exact 44,000 ms duration & full-frame non-blending keyframes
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

    print(f'WebP direct-RGB keyframes ({w}x{h}@{target_fps:.1f}fps q={q}, {len(durs)} unique ANMF, {sum(durs)}ms, kmax=1): {sz} B ({sz / 1_000_000:.2f} MB / {sz / 1048576:.2f} MiB)', flush=True)
    if sz <= MAX_WEBP_BYTES:
        sys.exit(0)
print(f'ERROR: WebP still exceeded 6.5 MB ({webp_out.stat().st_size} bytes)', file=sys.stderr)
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

  // Decode-verify exact loop seam (f0 === f2639) directly from the encoded H.264 master!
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
        <title>FigSmith Cinema V3</title><script type="module">
        try {
          console.log = msg => fetch('/log', { method: 'POST', body: msg });
          await (${studio.toString()})(${JSON.stringify({ fonts, W, H, FPS, LNP_CROPS })});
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
          // Also save named full-res proof frames in out/commercial/proof/ for direct visual inspection
          const proofDir = join(out, 'proof');
          mkdirSync(proofDir, { recursive: true });
          const secTag = (n / FPS).toFixed(2).replace('.', 'p');
          copyFileSync(join(scratch, fname), join(proofDir, `proof_${String(idx).padStart(2, '0')}_${secTag}s.png`));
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
      : '44s FigSmith V3 1080p60 master + direct-RGB WebP + poster + contact sheet ready!',
  );
} finally {
  encoder?.stdin.end();
  webpRawEncoder?.stdin.end();
  browser?.kill('SIGTERM');
  server.closeAllConnections?.();
  server.close();
}
