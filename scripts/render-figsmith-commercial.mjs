#!/usr/bin/env node
/**
 * FigSmith Cinema Commercial V5 — 44.000 s at 60 Hz (1920x1080, 2,640 frames, silent).
 * Pure 2x Supersampled Flat-Matte Canvas2D (3840x2160 -> 1920x1080).
 * Editorial Terracotta & Warm Stone palette + Icon C (Drafting Pen Nib + Bezier Arc).
 * Zero WebGL bloom, zero neon glow, zero glass reflections.
 *
 * 5-Act Editorial Choreography:
 *   Act I     (0.0–6.0 s,   f0..360)    Warm espresso-graphite hero, Icon C, matte bilayer + GPCR + B-DNA, poster f120, BioRender alternative hold
 *   Act II    (6.0–13.4 s,  f360..804)  Warm alabaster print precision: 6-figure grid (52 templates), Flat <-> Studio 3D wipe, 16 presets + terracotta caliper + CVD + flat 3x loupe
 *   Act III-A (13.4–17.2 s, f804..1032) Sleek tactile "Bring your own AI subscription" beat + crisp architectural morph into Copilot
 *   Act III-B (17.2–24.6 s, f1032..1476) Warm matte studio Build Figure: pure-SVG matte Nature Reviews 2-col TCR / CAR-T Immune Synapse + terracotta hairline scan + 100 PASS
 *   Act III-C (24.6–35.6 s, f1476..2136) Warm matte Motion Studio: 4 dynamic 3-branch signaling kinetic beats (docking, +P wave, IκBα↓, triple nuclear import, kinetics/bars)
 *   Act IV    (35.6–40.2 s, f2136..2412) Your figure. Your file. (matte TCR / CAR-T plate, 3 CC0 credits) + Free. Local. Open source.
 *   Act V     (40.2–44.0 s, f2412..2640) Warm matte endcard, 6% organic biological contour lines, Icon C + FigSmith lockup, legal disclosures, exact loop f0 === f2639
 *
 * Usage:
 *   node scripts/render-figsmith-commercial.mjs --proof           # Render 20 QC stills + contact sheet (~15s)
 *   node scripts/render-figsmith-commercial.mjs --proof=2,14.8    # Render selected seconds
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

// Exact pure-SVG layer manifest for flagship 183x132 mm TCR / CAR-T Immune Synapse Signaling template
// Each crop box [x0, y0, w, h] in mm encloses the group cleanly with generous margin and renders at 20 px/mm!
const TCR_LAYERS = [
  // Panel a static headers, zones & text labels
  ['tcr_a_header',          'panel_a', ['a_title', 'a_subtitle'],                                              true,  true,  [0, 0, 120, 13]],
  ['tcr_a_zones',           'panel_a', ['a_apc_zone', 'a_apc_lbl', 'a_synapse_note', 'a_tcell_frame', 'a_tcell_lbl'], false, true, [4, 10, 113, 117]],
  ['tcr_receptor_lbls',     'panel_a', ['tcr_lbl', 'car_lbl', 'car_sub_lbl'],                                  false, true,  [8, 22, 106, 13]],
  ['tcr_branch_lbls',       'panel_a', ['lbl_branch_ca', 'lbl_branch_nfkb', 'lbl_branch_mapk'],                false, true,  [6, 51, 109, 14]],

  // Membranes & synapse receptors
  ['tcr_grp_apc_membrane',  'panel_a', ['grp_apc_membrane'],   false, false, [6, 18, 108, 7]],
  ['tcr_grp_tcell_membrane','panel_a', ['grp_tcell_membrane'], false, false, [6, 30, 108, 8]],
  ['tcr_grp_pmhc',          'panel_a', ['grp_pmhc'],           false, true,  [10, 22, 29, 8]],
  ['tcr_grp_tcr_complex',   'panel_a', ['grp_tcr_complex'],    false, false, [24, 18, 20, 27]],
  ['tcr_grp_cd19',          'panel_a', ['grp_cd19'],           false, true,  [75, 19, 22, 11]],
  ['tcr_grp_car_complex',   'panel_a', ['grp_car_complex'],    false, false, [71, 26, 17, 17]],

  // Proximal kinases, ITAM +P wave & LAT hub
  ['tcr_grp_lck',           'panel_a', ['grp_lck'],            false, true,  [7, 36, 18, 9]],
  ['tcr_grp_p_itam_1',      'panel_a', ['grp_p_itam_1'],       false, true,  [24, 37, 8, 8]],
  ['tcr_grp_p_itam_2',      'panel_a', ['grp_p_itam_2'],       false, true,  [36, 37, 9, 8]],
  ['tcr_grp_p_itam_3',      'panel_a', ['grp_p_itam_3'],       false, true,  [71, 37, 9, 8]],
  ['tcr_grp_zap70',         'panel_a', ['grp_zap70'],          false, true,  [46, 36, 24, 10]],
  ['tcr_grp_p_zap70',       'panel_a', ['grp_p_zap70'],        false, true,  [62, 34, 9, 8]],
  ['tcr_grp_lat_hub',       'panel_a', ['grp_lat_hub'],        false, true,  [40, 46, 38, 10]],
  ['tcr_grp_p_lat',         'panel_a', ['grp_p_lat'],          false, true,  [71, 44, 9, 8]],

  // Branch 1: PLCg1 -> Ca2+ -> Calcineurin -> NFAT
  ['tcr_grp_plcg1',         'panel_a', ['grp_plcg1'],          false, true,  [10, 56, 24, 10]],
  ['tcr_grp_ca2_burst',     'panel_a', ['grp_ca2_burst'],      false, true,  [6, 64, 26, 8]],
  ['tcr_grp_calcineurin',   'panel_a', ['grp_calcineurin'],    false, true,  [8, 70, 33, 9]],
  ['tcr_grp_nfat',          'panel_a', ['grp_nfat'],           false, true,  [10, 80, 24, 10]],

  // Branch 2: PKCt -> IKK(+P) -> IkBa(+P, degraded) / NF-kB
  ['tcr_grp_pkct',          'panel_a', ['grp_pkct'],           false, true,  [46, 56, 24, 10]],
  ['tcr_grp_ikk',           'panel_a', ['grp_ikk'],            false, true,  [47, 68, 22, 9]],
  ['tcr_grp_p_ikk',         'panel_a', ['grp_p_ikk'],          false, true,  [64, 66, 9, 8]],
  ['tcr_grp_nfkb',          'panel_a', ['grp_nfkb'],           false, true,  [46, 80, 24, 10]],
  ['tcr_grp_ikba',          'panel_a', ['grp_ikba'],           false, true,  [67, 80, 22, 13]],
  ['tcr_grp_p_ikba',        'panel_a', ['grp_p_ikba'],         false, true,  [77, 76, 9, 8]],

  // Branch 3: RAS-GTP -> RAF -> MEK(+P) -> p-ERK(+P)
  ['tcr_grp_ras_gtp',       'panel_a', ['grp_ras_gtp'],        false, true,  [84, 56, 25, 9]],
  ['tcr_grp_raf',           'panel_a', ['grp_raf'],            false, true,  [85, 64, 22, 8]],
  ['tcr_grp_mek',           'panel_a', ['grp_mek'],            false, true,  [85, 72, 22, 8]],
  ['tcr_grp_p_mek',         'panel_a', ['grp_p_mek'],          false, true,  [102, 70, 9, 8]],
  ['tcr_grp_erk',           'panel_a', ['grp_erk'],            false, true,  [84, 80, 24, 10]],
  ['tcr_grp_p_erk',         'panel_a', ['grp_p_erk'],          false, true,  [103, 78, 9, 8]],

  // Nucleus, 3 Nuclear Pores, Enhancer, 130 deg B-DNA & Cytokine mRNA
  ['tcr_grp_nucleus_env',   'panel_a', ['grp_nucleus_env'],    false, true,  [6, 91, 108, 35]],
  ['tcr_grp_pore_1',        'panel_a', ['grp_pore_1'],         false, false, [16, 89, 12, 8]],
  ['tcr_grp_pore_2',        'panel_a', ['grp_pore_2'],         false, false, [52, 89, 12, 8]],
  ['tcr_grp_pore_3',        'panel_a', ['grp_pore_3'],         false, false, [90, 89, 12, 8]],
  ['tcr_grp_enhancer_locus','panel_a', ['grp_enhancer_locus'], false, true,  [12, 95, 94, 12]],
  ['tcr_grp_bdna_promoter', 'panel_a', ['grp_bdna_promoter'],  false, false, [15, 102, 90, 10]],
  ['tcr_grp_cytokine_mrna', 'panel_a', ['grp_cytokine_mrna'],  false, true,  [25, 111, 70, 12]],

  // All 17 signaling & translocation connectors
  ['tcr_conn_lck_itam',     'panel_a', ['conn_lck_itam'],      false, false, [20, 38, 7, 5]],
  ['tcr_conn_tcr_zap',      'panel_a', ['conn_tcr_zap'],       false, false, [41, 38, 10, 6]],
  ['tcr_conn_car_zap',      'panel_a', ['conn_car_zap'],       false, false, [66, 38, 9, 6]],
  ['tcr_conn_zap_lat',      'panel_a', ['conn_zap_lat'],       false, false, [55, 42, 6, 8]],
  ['tcr_conn_lat_plcg',     'panel_a', ['conn_lat_plcg'],      false, false, [19, 49, 25, 12]],
  ['tcr_conn_lat_pkct',     'panel_a', ['conn_lat_pkct'],      false, false, [55, 52, 6, 9]],
  ['tcr_conn_lat_ras',      'panel_a', ['conn_lat_ras'],       false, false, [72, 48, 27, 12]],
  ['tcr_conn_plcg_cn',      'panel_a', ['conn_plcg_cn'],       false, false, [19, 62, 6, 12]],
  ['tcr_conn_cn_nfat',      'panel_a', ['conn_cn_nfat'],       false, false, [19, 75, 6, 9]],
  ['tcr_conn_pkct_ikk',     'panel_a', ['conn_pkct_ikk'],      false, false, [55, 62, 6, 10]],
  ['tcr_conn_ikk_nfkb',     'panel_a', ['conn_ikk_nfkb'],      false, false, [55, 73, 6, 11]],
  ['tcr_conn_ras_raf',      'panel_a', ['conn_ras_raf'],       false, false, [93, 60, 6, 8]],
  ['tcr_conn_raf_mek',      'panel_a', ['conn_raf_mek'],       false, false, [93, 68, 6, 8]],
  ['tcr_conn_mek_erk',      'panel_a', ['conn_mek_erk'],       false, false, [93, 76, 6, 8]],
  ['tcr_conn_nfat_nuc',     'panel_a', ['conn_nfat_nuc'],      false, false, [19, 86, 6, 7]],
  ['tcr_conn_nfkb_nuc',     'panel_a', ['conn_nfkb_nuc'],      false, false, [55, 86, 6, 7]],
  ['tcr_conn_erk_nuc',      'panel_a', ['conn_erk_nuc'],       false, false, [93, 86, 6, 7]],

  // Panel b: Staggered Signaling Kinetics
  ['tcr_panel_b_frame',     'panel_b', ['panel_b_frame'],      true,  true,  [118, 0, 65, 63]],
  ['tcr_panel_b_curve_zap', 'panel_b', ['panel_b_curve_zap'],  false, false, [131, 17, 49, 35]],
  ['tcr_panel_b_curve_erk', 'panel_b', ['panel_b_curve_erk'],  false, false, [131, 17, 49, 35]],
  ['tcr_panel_b_curve_nfat','panel_b', ['panel_b_curve_nfat'], false, false, [131, 17, 49, 35]],

  // Panel c: Effector Cytokine Induction
  ['tcr_panel_c_frame',     'panel_c', ['panel_c_frame'],      true,  true,  [118, 62, 65, 70]],
  ['tcr_panel_c_bars_rest', 'panel_c', ['panel_c_bars_rest'],  false, false, [134, 80, 44, 36]],
  ['tcr_panel_c_bars_tcr',  'panel_c', ['panel_c_bars_tcr'],   false, false, [134, 80, 44, 36]],
  ['tcr_panel_c_bars_cart', 'panel_c', ['panel_c_bars_cart'],  false, false, [134, 80, 44, 36]],
];

const TCR_CROPS = Object.fromEntries(TCR_LAYERS.map(([key, , , , , crop]) => [key, crop]));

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
  const artDir = join(scratch, 'art_v4');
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

  // 2. UNCONDITIONAL fresh CLI audit, motion validation, pure-SVG export & layer slicing of flagship TCR / CAR-T Immune Synapse Signaling template
  const tcrDoc = join(root, 'apps/web/public/templates/showcase_v2/tcr_cart_synapse_signaling_motion.figsmith');
  assert(existsSync(tcrDoc), 'Missing flagship TCR/CAR-T template: ' + tcrDoc);

  const tcrDir = join(artDir, 'tcr_cart_synapse_motion');
  const tcrLayersDir = join(tcrDir, 'svg_layers');
  mkdirSync(tcrLayersDir, { recursive: true });

  // Unconditional Reviewer #2 audit (NEVER bypassed by cache!)
  const auditRaw = execFileSync(
    cli,
    ['audit', tcrDoc, '--format', 'svg', '--json'],
    { cwd: root, encoding: 'utf8' },
  );
  writeFileSync(join(tcrDir, 'cli-audit.json'), auditRaw);
  const parsedAudit = JSON.parse(auditRaw);
  assert.equal(parsedAudit.status, 'pass', 'Expected pass audit on flagship TCR/CAR-T template');
  assert.equal(parsedAudit.score, 100, 'Expected score 100 on flagship TCR/CAR-T template');
  assert.equal(parsedAudit.errors.length, 0, 'Expected 0 audit errors');
  assert.equal(parsedAudit.warnings.length, 0, 'Expected 0 audit warnings');
  const incompleteCount = parsedAudit.checks.filter((c) => c.status === 'incomplete').length;
  assert.equal(incompleteCount, 0, 'Expected 0 incomplete checks on SVG target');

  // Unconditional Motion Studio timeline validation (NEVER bypassed by cache!)
  const motionRaw = execFileSync(
    cli,
    ['motion', 'validate', tcrDoc, '--json'],
    { cwd: root, encoding: 'utf8' },
  );
  writeFileSync(join(tcrDir, 'motion-validate.json'), motionRaw);
  const parsedMotion = JSON.parse(motionRaw);
  assert.equal(parsedMotion.valid, true, 'Expected valid motion timeline on flagship TCR/CAR-T template');
  assert.equal(parsedMotion.issues.length, 0, 'Expected 0 motion validation issues');
  console.log(
    `Verified flagship TCR/CAR-T template: audit=${parsedAudit.status} (${parsedAudit.score}/100, 0 err, 0 warn, 0 incomplete) | motion valid=${parsedMotion.valid} (${parsedMotion.durationS}s, 0 issues)`,
  );

  // Unconditional fresh pure-SVG export directly from the audited template
  const tcrRawSvg = join(tcrDir, 'tcr_raw.svg');
  execFileSync(
    cli,
    ['export', tcrDoc, '--format', 'svg', '-o', tcrRawSvg],
    { cwd: root, stdio: 'pipe' },
  );

  // Slice clean per-layer pure SVGs preserving exact <defs>, clipPaths, and bundled Arimo + STIX fonts
  const manifestPath = join(tcrDir, 'layers_manifest.json');
  writeFileSync(manifestPath, JSON.stringify(TCR_LAYERS));
  const pySliceTcr = `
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
(out_dir / 'tcr_full_raw.svg').write_text(ET.tostring(root, encoding='unicode'))

# Verify 100% coverage of all panel groups so nothing is accidentally omitted
all_svg_ids = set()
for g in root.iter():
    if g.attrib.get('id') == 'layer-layer_main':
        for panel_el in g:
            for ch in panel_el:
                if ch.tag.split('}')[-1] == 'g':
                    for sub in ch:
                        sid = sub.attrib.get('id')
                        if sid:
                            all_svg_ids.add(sid)
covered_ids = set()
for _key, _tp, keep_ids, _kl, _nf, _crop in specs:
    covered_ids.update(keep_ids)
uncovered = all_svg_ids - covered_ids
assert not uncovered, f'Uncovered SVG groups in TCR template: {sorted(uncovered)}'

for key, target_panel, keep_ids, keep_letter, _needs_fonts, _crop in specs:
    clone = copy.deepcopy(root)
    # Remove full-canvas white fill backdrop so every layer composites cleanly over the white sheet
    for parent in clone.iter():
        for child in list(parent):
            if child.tag.endswith('path') and child.attrib.get('fill') == '#ffffff' and child.attrib.get('d') == 'M 0 0 L 183 0 L 183 132 L 0 132 Z':
                parent.remove(child)

    layer_main = None
    for g in clone.iter():
        if g.attrib.get('id') == 'layer-layer_main':
            layer_main = g
            break
    assert layer_main is not None, 'layer-layer_main not found in exported TCR SVG'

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
  execFileSync('python3', ['-c', pySliceTcr, tcrRawSvg, manifestPath, tcrLayersDir], { stdio: 'inherit' });

  // Full plate at 16 px/mm (2928x2112) + every animated sub-layer at 20 px/mm cropped to its exact mm box!
  const tcrFullPath = join(tcrLayersDir, 'tcr_full.svg');
  writeFileSync(
    tcrFullPath,
    patchSvgForVectorRender(readFileSync(join(tcrLayersDir, 'tcr_full_raw.svg'), 'utf8'), 183 * 16, 132 * 16, fullFontStyle),
  );
  expose('tcr_full.svg', tcrFullPath);

  const PX_PER_MM_LAYER = 20;
  for (const [key, , , , needsFonts, crop] of TCR_LAYERS) {
    const [cx0, cy0, cw, ch] = crop;
    const rawText = readFileSync(join(tcrLayersDir, `${key}_raw.svg`), 'utf8');
    const vb = `${cx0} ${cy0} ${cw} ${ch}`;
    const patched = patchSvgForVectorRender(
      rawText,
      Math.round(cw * PX_PER_MM_LAYER),
      Math.round(ch * PX_PER_MM_LAYER),
      needsFonts ? fullFontStyle : '',
      vb,
    );
    const outPath = join(tcrLayersDir, `${key}.svg`);
    writeFileSync(outPath, patched);
    expose(`${key}.svg`, outPath);
  }

  // Warm matte dark-stage recolor of US-Gov-PD 7-TM GPCR (niaid_651.svg) for Act I hero on #161513
  // (Source file untouched; derived editorial ink SVG lives solely in scratch!)
  const gpcrRaw = readFileSync(join(root, 'corpus/normalized/niaid_651.svg'), 'utf8');
  const gpcrDark = gpcrRaw
    .replaceAll('stroke="#233044"', 'stroke="#EFECE5"')
    .replaceAll('fill="#e6c45a"', 'fill="#C9934E"')
    .replaceAll('fill="#050f21"', 'fill="#161513"');
  const gpcrDarkPath = join(artDir, 'gpcr_dark.svg');
  writeFileSync(gpcrDarkPath, patchSvgForVectorRender(gpcrDark, 384, 384, ''));
  expose('gpcr_dark.svg', gpcrDarkPath);

  // Whitelisted CC0-1.0 + US-Gov-PD standalone icons (Act II wipe)
  expose('ed_mito.svg', join(root, 'corpus/editorial_scientific/batch_08/fs_ed_mitochondrion_cutaway.svg'));
  expose('st_mito.svg', join(root, 'corpus/bespoke_studio/batch_08/fs_studio_mitochondrion_cutaway.svg'));
  expose('ed_plate.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_plate_96well.svg'));
  expose('st_plate.svg', join(root, 'corpus/bespoke_studio/batch_19/fs_studio_96_well_microplate.svg'));
  expose('ed_pipette.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_micropipette.svg'));
  expose('st_pipette.svg', join(root, 'corpus/bespoke_studio/batch_19/fs_studio_single_channel_micropipette.svg'));
  expose('gpcr.svg', join(root, 'corpus/normalized/niaid_651.svg'));

  // Act III-B `search_icons` 3 Editorial Scientific CC0-1.0 icon thumbnails matching the TCR/CAR-T template
  expose('si0.svg', join(root, 'corpus/editorial_scientific/batch_02/fs_ed_tcr_pmhc.svg'));
  expose('si1.svg', join(root, 'corpus/editorial_scientific/batch_02/fs_ed_car_receptor.svg'));
  expose('si2.svg', join(root, 'corpus/editorial_scientific/batch_01/fs_ed_mrna_transcript.svg'));
}

// ---------------------------------------------------------------------------
// Headless Chrome Pure 2x Supersampled Flat-Matte Canvas2D Engine (ZERO WebGL/Bloom!)
// ---------------------------------------------------------------------------
async function studio({ fonts, W, H, FPS, frames, TCR_CROPS }) {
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
    ctx.fillStyle = '#161513';
    ctx.fillRect(0, 0, c.width, c.height);
    ctx.imageSmoothingQuality = 'high';
    for (const [k, t] of times.entries()) {
      const x = 18 + 492 * (k % 4);
      const y = 18 + 314 * Math.floor(k / 4);
      ctx.drawImage(await loadImg('qc' + k + '.png'), x, y, 480, 270);
      ctx.strokeStyle = '#2B2823';
      ctx.lineWidth = 1;
      ctx.strokeRect(x + 0.5, y + 0.5, 479, 269);
      ctx.fillStyle = '#A8A298';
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

  // Pure 2x supersampled Canvas2D (3840x2160 -> crisp high-quality downsample to 1920x1080)
  const c2d = makeCanvas(W * 2, H * 2);
  const g = c2d.getContext('2d', { alpha: false });
  g.scale(2, 2);
  g.imageSmoothingEnabled = true;
  g.imageSmoothingQuality = 'high';

  const cOut = makeCanvas(W, H);
  const dst = cOut.getContext('2d', { alpha: false, willReadFrequently: true });
  dst.imageSmoothingEnabled = true;
  dst.imageSmoothingQuality = 'high';

  // Locked Editorial Terracotta & Warm Stone Palette (ZERO neon emerald, ZERO electric cyan, ZERO cold blue-black!)
  const COL = {
    darkBg:      '#161513', // Warm espresso-graphite stage
    darkSidebar: '#1E1C19', // Studio sidebar / subtle drafting surface
    darkWell:    '#1A1816', // Recessed studio canvas well
    darkCard:    '#201E1B', // Elevated solid tactile surface
    darkCardAct: '#26231F', // Active tactile card surface
    darkLift:    '#282521', // Prompt input / elevated chip
    darkRule:    '#302D28', // Crisp neutral hairline border
    darkRuleHi:  '#3E3932', // Subtle emphasis hairline border
    darkGrid:    '#1F1D1A', // Refined matte drafting guide

    paper:       '#F8F6F1', // Warm alabaster light stage
    sheet:       '#FFFFFF', // Crisp publication figure sheet
    lightTrack:  '#EFECE4', // Warm stone toggle track
    lightRule:   '#DDD8CE', // Warm stone hairline border

    ivory:       '#F4F1EA', // Primary warm ink on dark
    ivorySoft:   '#EFECE5', // Hero biological vector ink
    warmFog:     '#A8A298', // Secondary warm fog on dark
    mutedDark:   '#78736A', // Tertiary muted stone on dark
    ink:         '#1A1917', // Primary charcoal ink on light
    subLight:    '#5C5851', // Secondary charcoal on light
    mutedLight:  '#857F76', // Tertiary muted stone on light

    terraDark:   '#DE7454', // Primary brand accent on dark (Warm Editorial Terracotta)
    terraLight:  '#C85A3A', // Primary brand accent on paper
    cobaltDark:  '#6794B8', // Secondary editorial accent on dark (Slate Cobalt)
    cobaltLight: '#3E6B8E', // Secondary editorial accent on paper
    ochreDark:   '#C9934E', // Warm editorial ochre (hero biology + timeline data lane)
    ochreLight:  '#B07B36',

    sageDark:    '#4FA082', // Semantic PASS / valid ONLY on dark
    sageLight:   '#2D7A5F', // Semantic PASS / valid ONLY on light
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

  // Crisp Typography Helpers (editorial tight tracking on display type, open clarity on UI sizes < 28 px)
  // Include loaded Arimo as sans fallback so Greek biological symbols (κ, α, γ, θ) render in clean sans-serif instead of system serif!
  function setFont(ctx, family, weight, size) {
    const stack = family === 'Plus Jakarta Sans'
      ? `"Plus Jakarta Sans", "Arimo", sans-serif`
      : family === 'Geist Mono'
        ? `"Geist Mono", "Arimo", monospace`
        : `"${family}"`;
    ctx.font = `${weight} ${size}px ${stack}`;
    if (family === 'Plus Jakarta Sans') {
      const emTrack = size >= 110 ? -0.044 : size >= 60 ? -0.036 : size >= 28 ? -0.014 : 0;
      ctx.letterSpacing = `${(emTrack * size).toFixed(2)}px`;
      ctx.wordSpacing = size >= 60 ? `${(0.05 * size).toFixed(2)}px` : '0px';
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

  // -------------------------------------------------------------------------
  // LOCKED BRAND ICON — Icon C (Drafting Pen Nib + Bezier Arc)
  // Exact 64x64 architectural coordinates matching assets/brand/figsmith-app-icon.svg.
  // -------------------------------------------------------------------------
  function drawIconC(cx, cy, size, opts = {}) {
    const {
      alpha = 1,
      tile = true,
      tileBg = '#1D1B18',
      tileBorder = '#332F2A',
      dark = true,
      scale = 1,
    } = opts;
    if (alpha <= 0.001) return;

    const sc = (size / 64) * scale;
    const inkStroke = dark ? COL.ivory : COL.ink;
    const terra = dark ? COL.terraDark : COL.terraLight;
    const cobalt = dark ? COL.cobaltDark : COL.cobaltLight;
    const nibFill = dark ? 'rgba(222, 116, 84, 0.16)' : 'rgba(200, 90, 58, 0.14)';

    g.save();
    g.globalAlpha *= clamp(alpha);
    g.translate(cx, cy);
    g.scale(sc, sc);
    g.translate(-32, -32);

    if (tile) {
      g.fillStyle = tileBg;
      g.beginPath();
      g.roundRect(0, 0, 64, 64, 15);
      g.fill();
      g.strokeStyle = tileBorder;
      g.lineWidth = 1.5;
      g.stroke();
    }

    // 1. Graceful Slate-Cobalt Bezier control arc overhead + two terminal anchor dots
    g.strokeStyle = cobalt;
    g.lineWidth = 2.1;
    g.lineCap = 'round';
    g.beginPath();
    g.moveTo(11.5, 20);
    g.bezierCurveTo(17, 12.6, 24, 9.5, 32, 9.5);
    g.bezierCurveTo(40, 9.5, 47, 12.6, 52.5, 20);
    g.stroke();

    g.fillStyle = cobalt;
    for (const [ax, ay] of [[11.5, 20], [52.5, 20]]) {
      g.beginPath();
      g.arc(ax, ay, 2.8, 0, Math.PI * 2);
      g.fill();
    }

    // 2. Crisp drafting pen nib: (32,13)->(48,35)->(40.5,49)->(23.5,49)->(16,35)
    g.beginPath();
    g.moveTo(32, 13);
    g.lineTo(48, 35);
    g.lineTo(40.5, 49);
    g.lineTo(23.5, 49);
    g.lineTo(16, 35);
    g.closePath();
    g.fillStyle = nibFill;
    g.fill();
    g.strokeStyle = inkStroke;
    g.lineWidth = 2.45;
    g.lineJoin = 'round';
    g.stroke();

    // 3. Center nib slit from tip (32, 13.8) down to nucleus node (32, 30.6)
    g.strokeStyle = inkStroke;
    g.lineWidth = 2.05;
    g.lineCap = 'round';
    g.beginPath();
    g.moveTo(32, 13.8);
    g.lineTo(32, 30.6);
    g.stroke();

    // 4. Solid terracotta nucleus circle: (32, 35.5), r=5.4
    g.fillStyle = terra;
    g.beginPath();
    g.arc(32, 35.5, 5.4, 0, Math.PI * 2);
    g.fill();

    // 5. Flat ferrule bar at y = 53
    g.strokeStyle = inkStroke;
    g.lineWidth = 2.55;
    g.lineCap = 'round';
    g.beginPath();
    g.moveTo(22.5, 53);
    g.lineTo(41.5, 53);
    g.stroke();

    g.restore();
  }

  // Flat-matte editorial phospholipid bilayer (ZERO radial specular bubbles, ZERO neon emerald!)
  function drawBilayer(P, opts = {}) {
    const {
      progress = 1, pitch = 16.8, halfThick = 24, headR = 6.0,
      style = 'darkHero', dockT = null, dockGap = 52, darkBg = true, alpha = 1,
    } = opts;
    if (progress <= 0.005 || alpha <= 0.001) return null;
    const lut = arcLut(P, 220);
    const L = lut.total;
    const maxS = L * clamp(progress);
    const gapCenter = dockT !== null ? dockT * L : -9999;

    g.save();
    g.globalAlpha *= clamp(alpha);
    const count = Math.floor(L / pitch);

    // Subtle matte hydrophobic core band
    if (count > 1) {
      const sFirst = 0.5 * pitch;
      const sLast = Math.min(maxS, (count - 0.5) * pitch);
      const segments =
        dockT !== null && dockGap > 2
          ? [[sFirst, Math.min(sLast, gapCenter - dockGap)], [Math.max(sFirst, gapCenter + dockGap), sLast]]
          : [[sFirst, sLast]];

      g.fillStyle = style === 'darkHero'
        ? 'rgba(103, 148, 184, 0.085)'
        : style === 'editorial'
          ? 'rgba(148, 163, 184, 0.14)'
          : 'rgba(62, 107, 142, 0.13)';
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
          topPts.push([pt[0] + nx * (halfThick - headR * 0.55), pt[1] + ny * (halfThick - headR * 0.55)]);
          botPts.push([pt[0] - nx * (halfThick - headR * 0.55), pt[1] - ny * (halfThick - headR * 0.55)]);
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
      const a = A((maxS - s) / 40);
      if (a <= 0.01) continue;

      const u = lut.uAt(s);
      const pt = cubicPt(P, u);
      const [tx, ty] = cubicTan(P, u);
      const nx = -ty, ny = tx;

      for (const side of [-1, 1]) {
        const hx = pt[0] + side * nx * halfThick;
        const hy = pt[1] + side * ny * halfThick;

        // Dual wavy fatty-acid tails
        g.strokeStyle = darkBg
          ? `rgba(184, 178, 168, ${(0.58 * a).toFixed(3)})`
          : style === 'editorial' ? '#707B88' : '#4E5B69';
        g.lineWidth = style === 'editorial' ? 1.45 : 1.65;
        g.lineCap = 'round';
        for (const off of [-0.42, 0.42]) {
          const sx = hx - side * nx * (headR * 0.88) + tx * headR * off;
          const sy = hy - side * ny * (headR * 0.88) + ty * headR * off;
          const ex = pt[0] + side * nx * 3.5 + tx * headR * off * 0.8;
          const ey = pt[1] + side * ny * 3.5 + ty * headR * off * 0.8;
          const mx = (sx + ex) * 0.5 + tx * (off > 0 ? 2.4 : -2.4);
          const my = (sy + ey) * 0.5 + ty * (off > 0 ? 2.4 : -2.4);
          g.beginPath();
          g.moveTo(sx, sy);
          g.quadraticCurveTo(mx, my, ex, ey);
          g.stroke();
        }

        const r = headR * (0.42 + 0.58 * a);
        g.beginPath();
        g.arc(hx, hy, r, 0, Math.PI * 2);
        if (style === 'editorial') {
          g.fillStyle = '#D5CEC3';
          g.fill();
          g.strokeStyle = '#3C3833';
          g.lineWidth = 1.25;
          g.stroke();
        } else if (style === 'studio') {
          // Warm matte editorial shaded Slate Cobalt (for Act II Studio 3D wipe — zero neon green!)
          const gr = g.createRadialGradient(hx - r * 0.28, hy - r * 0.28, r * 0.12, hx, hy, r);
          gr.addColorStop(0, '#96B8D4');
          gr.addColorStop(0.58, '#3E6B8E');
          gr.addColorStop(1, '#26445B');
          g.fillStyle = gr;
          g.fill();
          g.strokeStyle = '#20384B';
          g.lineWidth = 1.1;
          g.stroke();
        } else {
          // Act I Warm Matte Flat-Shaded Editorial Ink (Slate Cobalt heads, crisp dark ink separation, ZERO specular bubble!)
          g.fillStyle = COL.cobaltDark;
          g.fill();
          g.strokeStyle = COL.darkBg;
          g.lineWidth = 1.4;
          g.stroke();
          // Subtle flat inner matte highlight crescent (editorial print craft, non-glossy)
          g.fillStyle = 'rgba(244, 241, 234, 0.22)';
          g.beginPath();
          g.arc(hx - r * 0.22, hy - r * 0.22, r * 0.34, 0, Math.PI * 2);
          g.fill();
        }
      }
    }
    g.restore();
    return lut;
  }

  // Depth-sorted 130 deg B-DNA double helix in Warm Matte Editorial Ink (Terracotta + Slate Cobalt + Warm Ivory + Soft Ochre)
  function drawBDna(x0, y0, length, turns, amp, progress = 1, phaseShift = 0) {
    if (progress <= 0.005) return;
    const maxX = length * clamp(progress);
    const lambda = length / turns;
    const omega = (Math.PI * 2) / lambda;
    const groove = (130 * Math.PI) / 180;
    const rungStep = lambda / 10.5;

    g.save();
    // Base-pair rungs (split Warm Ivory + Soft Ochre at hydrogen-bond midpoint)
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
      g.strokeStyle = 'rgba(201, 147, 78, 0.72)'; // Soft Ochre
      g.beginPath(); g.moveTo(x, y1 + dir * 4.2); g.lineTo(x, ym - dir * 2.8); g.stroke();
      g.strokeStyle = 'rgba(239, 236, 229, 0.58)'; // Warm Ivory
      g.beginPath(); g.moveTo(x, y2 - dir * 4.2); g.lineTo(x, ym + dir * 2.8); g.stroke();
    }

    // Depth-sorted sugar-phosphate backbones (flat matte editorial ink, ZERO neon highlights!)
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
        ? [[s1a, s1b, COL.cobaltDark, false], [s2a, s2b, COL.terraDark, true]]
        : [[s2a, s2b, COL.terraDark, false], [s1a, s1b, COL.cobaltDark, true]];

      for (const [ya, yb, col, isFront] of order) {
        if (isFront && Math.abs(s1a - s2a) < 16) {
          g.strokeStyle = COL.darkBg;
          g.lineWidth = 10.5;
          g.lineCap = 'round';
          g.beginPath(); g.moveTo(x0 + dx, ya); g.lineTo(x0 + dx1, yb); g.stroke();
        }
        g.strokeStyle = col;
        g.globalAlpha = isFront ? 0.98 : 0.64;
        g.lineWidth = isFront ? 4.8 : 3.6;
        g.lineCap = 'round';
        g.beginPath(); g.moveTo(x0 + dx, ya); g.lineTo(x0 + dx1, yb); g.stroke();
      }
    }
    g.restore();
  }

  // Refined matte subtle warm drafting guide (ZERO neon grid, ZERO dark vignette cloud!)
  function drawDraftingGuide(x, y, w, h, alpha = 1) {
    if (alpha <= 0.001) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.beginPath(); g.rect(x, y, w, h); g.clip();

    // Minor 48 px warm matte guide lines (#1F1D1A)
    g.strokeStyle = COL.darkGrid;
    g.lineWidth = 1;
    for (let gx = x; gx <= x + w; gx += 48) {
      g.beginPath(); g.moveTo(Math.round(gx) + 0.5, y); g.lineTo(Math.round(gx) + 0.5, y + h); g.stroke();
    }
    for (let gy = y; gy <= y + h; gy += 48) {
      g.beginPath(); g.moveTo(x, Math.round(gy) + 0.5); g.lineTo(x + w, Math.round(gy) + 0.5); g.stroke();
    }

    // Subtle major 192 px guide hairlines (#272420)
    g.strokeStyle = '#272420';
    for (let gx = x + 48; gx < x + w; gx += 192) {
      g.beginPath(); g.moveTo(Math.round(gx) + 0.5, y); g.lineTo(Math.round(gx) + 0.5, y + h); g.stroke();
    }
    for (let gy = y + 48; gy < y + h; gy += 192) {
      g.beginPath(); g.moveTo(x, Math.round(gy) + 0.5); g.lineTo(x + w, Math.round(gy) + 0.5); g.stroke();
    }
    g.restore();

    // Crisp outer frame hairline + 4 corner registration '+' ticks
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.strokeStyle = '#282521';
    g.lineWidth = 1;
    g.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);

    g.strokeStyle = '#555048';
    g.lineWidth = 1.5;
    for (const cx of [x, x + w]) {
      for (const cy of [y, y + h]) {
        g.beginPath(); g.moveTo(cx - 9, cy); g.lineTo(cx + 9, cy); g.stroke();
        g.beginPath(); g.moveTo(cx, cy - 9); g.lineTo(cx, cy + 9); g.stroke();
      }
    }
    g.restore();
  }

  // Subtle flat-matte surgical indicator pin (ZERO glow/bloom!)
  function drawMattePin(x, y, fillCol = COL.terraLight, ringCol = COL.sheet, r = 5.2, alpha = 1) {
    if (alpha <= 0.005) return;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.fillStyle = ringCol;
    g.beginPath(); g.arc(x, y, r + 2.0, 0, Math.PI * 2); g.fill();
    g.fillStyle = fillCol;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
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

  function drawCheckPath(ctx, cx, cy, size, color, lineWidth = 3.2) {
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
      'tcr_full.svg',
      ...Object.keys(TCR_CROPS).map((k) => `${k}.svg`),
      'ed_mito.svg', 'st_mito.svg', 'ed_plate.svg', 'st_plate.svg', 'ed_pipette.svg', 'st_pipette.svg',
      'gpcr.svg', 'gpcr_dark.svg',
      'si0.svg', 'si1.svg', 'si2.svg',
    ];
    await Promise.all(list.map(async (k) => { IM[k] = await loadImg(k); }));
  }

  // Draw one sliced TCR / CAR-T pure-SVG layer in exact mm coordinates
  function drawTcrLayer(key, opts = {}) {
    const {
      alpha = 1, dxMm = 0, dyMm = 0, scale = 1, scaleX = null, scaleY = null, pivotMm = null,
      clipRectMm = null,
    } = opts;
    if (alpha <= 0.002) return;
    const sx = scaleX ?? scale;
    const sy = scaleY ?? scale;
    if (Math.abs(sx) <= 0.001 || Math.abs(sy) <= 0.001) return;
    const [cx0, cy0, cw, ch] = TCR_CROPS[key];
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

  // Crisp 1 px terracotta/charcoal vector selection brackets in mm space (Build Figure)
  function drawMmBrackets(x, y, w, h, alpha, pxPerMm) {
    if (alpha <= 0.005) return;
    const lw = 1.25 / pxPerMm;
    const hs = 2.8 / pxPerMm;
    g.save();
    g.globalAlpha *= clamp(alpha);
    g.strokeStyle = COL.terraLight;
    g.lineWidth = lw;
    g.strokeRect(x, y, w, h);
    g.fillStyle = COL.sheet;
    g.strokeStyle = COL.ink;
    g.lineWidth = 1.15 / pxPerMm;
    for (const [hx, hy] of [[x, y], [x + w, y], [x, y + h], [x + w, y + h]]) {
      g.fillRect(hx - hs, hy - hs, hs * 2, hs * 2);
      g.strokeRect(hx - hs, hy - hs, hs * 2, hs * 2);
    }
    g.restore();
  }

  // =========================================================================
  // ACT I (0–360, 0.0–6.0 s): Warm Editorial Biological Hero
  // Hero Poster at f120 (2.00 s, zero competitor text)
  // 2.6–5.8 s (f156..348): BioRender alternative hold, clears cleanly before shutter f348..360
  // =========================================================================
  function renderAct1(f) {
    g.fillStyle = COL.darkBg;
    g.fillRect(0, 0, W, H);

    // Refined matte subtle drafting guide on right half (#1F1D1A)
    const guideU = arr(f, 0, 20);
    drawDraftingGuide(920, 96, 904, 888, guideU);

    // Clean editorial technical header/footer tags inside right drafting guide
    drawM('01  MEMBRANE & B-DNA', 944, 130, 15, COL.mutedDark, 'left', guideU);
    drawM('NATURE  ·  183 MM', 1800, 130, 15, COL.mutedDark, 'right', guideU);
    drawM('130° B-DNA  ·  10.5 BP/TURN', 1800, 958, 15, COL.mutedDark, 'right', guideU);

    // Left Column: Crisp Icon C + bold warm-ivory FigSmith
    const markEnter = arr(f, 0, 20);
    drawIconC(174, 180, 108, {
      alpha: markEnter,
      tile: true,
      tileBg: COL.darkCard,
      tileBorder: '#35312B',
      dark: true,
      scale: lerp(0.92, 1.0, markEnter),
    });
    drawJ('FigSmith', 120, 398 + 20 * (1 - markEnter), 130, 700, COL.ivory, 'left', markEnter);

    // Subtle left bottom architectural rule & label
    g.save();
    g.globalAlpha = markEnter;
    g.strokeStyle = '#2B2823';
    g.lineWidth = 1;
    g.beginPath(); g.moveTo(120, 922); g.lineTo(836, 922); g.stroke();
    g.restore();
    drawM('OPEN SCIENCE INFRA  ·  MIT LICENSE', 120, 958, 16, COL.mutedDark, 'left', markEnter);

    // Parametric phospholipid bilayer + docked 7-TM GPCR + depth-sorted 130 deg B-DNA
    const bendU = S(f, 44, 82);
    const c1y = lerp(322, 248, bendU);
    const Pmem = [[978, 476], [1110, c1y], [1540, 678], [1770, 382]];

    const draftU = S(f, 10, 46);
    const dockGapAnim = f >= 72 ? 54 * arr(f, 72, 10) : 0;
    const lut = drawBilayer(Pmem, {
      progress: draftU,
      pitch: 17.4,
      halfThick: 24,
      headR: 6.0,
      style: 'darkHero',
      dockT: f >= 72 ? 0.27 : null,
      dockGap: dockGapAnim,
      darkBg: true,
    });

    // Crisp vector Bezier control handles during membrane flex (f24..104, matte terracotta, ZERO glow!)
    if (f >= 24 && f < 104) {
      const hAlpha = S(f, 24, 38) * (1 - S(f, 84, 104));
      g.save();
      g.globalAlpha = hAlpha;
      g.strokeStyle = COL.terraDark;
      g.lineWidth = 1.6;
      g.setLineDash([5, 5]);
      g.beginPath(); g.moveTo(Pmem[0][0], Pmem[0][1]); g.lineTo(Pmem[1][0], Pmem[1][1]); g.stroke();
      g.beginPath(); g.moveTo(Pmem[3][0], Pmem[3][1]); g.lineTo(Pmem[2][0], Pmem[2][1]); g.stroke();
      g.setLineDash([]);

      g.fillStyle = COL.darkBg;
      g.strokeStyle = COL.terraDark;
      g.lineWidth = 1.8;
      for (const [ax, ay] of [Pmem[0], Pmem[3]]) {
        g.fillRect(ax - 4.5, ay - 4.5, 9, 9);
        g.strokeRect(ax - 4.5, ay - 4.5, 9, 9);
      }
      for (const [hx, hy] of [Pmem[1], Pmem[2]]) {
        g.beginPath(); g.arc(hx, hy, 5.2, 0, Math.PI * 2); g.fill(); g.stroke();
      }
      if (f >= 44 && f < 96) {
        g.fillStyle = COL.terraDark;
        g.beginPath(); g.arc(Pmem[1][0], Pmem[1][1], 5.2, 0, Math.PI * 2); g.fill();
        g.strokeStyle = COL.ivory;
        g.lineWidth = 1.5;
        g.beginPath(); g.arc(Pmem[1][0], Pmem[1][1], 9.0, 0, Math.PI * 2); g.stroke();
      }
      g.restore();
    }

    // Docked 7-TM GPCR in warm matte ochre & warm ivory loops (f >= 72)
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
      const sc = lerp(0.90, 1.0, dockU);
      g.scale(sc, sc);
      g.drawImage(IM['gpcr_dark.svg'], -60, -64, 120, 128);
      g.restore();
    }

    // Depth-sorted 130 deg B-DNA double helix (Terracotta + Slate Cobalt + Warm Ivory + Soft Ochre)
    const dnaU = S(f, 44, 104);
    drawBDna(1020, 740, 704, 4, 52, dnaU, 0.35);

    // Crisp surgical drafting node along bilayer during intro/flex (pure flat matte, ZERO glow!)
    if (f >= 10 && f < 48 && lut) {
      const headU = lut.uAt(clamp(draftU) * lut.total);
      const [hx, hy] = cubicPt(Pmem, headU);
      drawMattePin(hx, hy, COL.terraDark, COL.ivory, 4.5, 1 - S(f, 42, 48));
    }

    // Left Copy:
    //   0.4–2.6 s (f24..156): Hero Poster copy (ZERO competitor text!)
    //   2.6–5.8 s (f156..348): BioRender alternative hold (plain uniform type, clears cleanly before f348 shutter!)
    if (f >= 24 && f < 156) {
      const outA = f >= 148 ? 1 - S(f, 148, 156) : 1;
      const u1 = arr(f, 26, 14) * outA;
      const u2 = arr(f, 36, 14) * outA;
      const u3 = arr(f, 52, 14) * outA;
      drawJ('Biological figures.', 120, 524 + 20 * (1 - arr(f, 26, 14)), 68, 700, COL.ivory, 'left', u1);

      const evBaseY = 608 + 20 * (1 - arr(f, 36, 14));
      const evW = drawJ('Editable vectors', 120, evBaseY, 68, 700, COL.ivory, 'left', u2);
      drawJ('.', 120 + evW + 1, evBaseY, 68, 700, COL.terraDark, 'left', u2);

      drawJ(
        '2,020 illustrations. 16 journal presets. Local & MIT.',
        120,
        686 + 14 * (1 - arr(f, 52, 14)),
        27,
        500,
        COL.warmFog,
        'left',
        u3,
      );
    } else if (f >= 156 && f < 348) {
      const inA = arr(f, 156, 10);
      drawJ('An alternative to BioRender', 120, 526 + 12 * (1 - inA), 48, 600, COL.ivory, 'left', inA);
      drawJ('for biological figures.', 120, 592 + 12 * (1 - inA), 48, 600, COL.ivory, 'left', inA);
      drawJ('No affiliation or endorsement.', 120, 684 + 10 * (1 - inA), 30, 500, COL.warmFog, 'left', inA);
    }
  }

  // =========================================================================
  // ACT II (360–804, 6.0–13.4 s): Warm Alabaster Print Precision
  //   6.0–8.0 s  (f360..480): 2,020 illustrations / 51 templates 6-figure editorial grid
  //   8.0–10.3 s (f480..618): Editorial Flat <-> Studio 3D crisp pill toggle + clean diagonal wipe
  //   10.3–13.2s (f618..792): 16 layout presets + terracotta caliper + Okabe-Ito CVD + flat-bezel 3x loupe
  //   Shutter    (f792..804)
  // =========================================================================
  function renderAct2(f) {
    g.fillStyle = COL.paper;
    g.fillRect(0, 0, W, H);

    // 6.0–8.0 s: 6-figure editorial grid
    if (f < 480) {
      const enter = arr(f, 360, 14);
      drawJ('2,020 illustrations', 120, 178 + 20 * (1 - enter), 78, 700, COL.ink, 'left', enter);
      drawM('52 templates', 1800, 170 + 20 * (1 - enter), 30, COL.subLight, 'right', enter);

      g.save();
      g.globalAlpha = enter;
      g.strokeStyle = COL.lightRule;
      g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(120, 206); g.lineTo(1800, 206); g.stroke();
      g.restore();

      for (let idx = 0; idx < 6; idx++) {
        const c = idx % 3, r = Math.floor(idx / 3);
        const startF = 365 + c * 5 + r * 6;
        const u = arr(f, startF, 14);
        if (u <= 0.001) continue;
        const bx = 144 + 552 * c;
        const by = 238 + 362 * r;
        const bw = 528, bh = 338;
        const sc = lerp(0.98, 1.0, u);
        const dy = 22 * (1 - u);

        g.save();
        g.globalAlpha = u;
        g.translate(bx + bw * 0.5, by + bh * 0.5 + dy);
        g.scale(sc, sc);
        g.shadowColor = 'rgba(26, 25, 23, 0.06)';
        g.shadowBlur = 16;
        g.shadowOffsetY = 5;
        g.fillStyle = COL.sheet;
        g.beginPath(); g.roundRect(-bw * 0.5, -bh * 0.5, bw, bh, 8); g.fill();
        g.shadowColor = 'transparent';
        g.strokeStyle = COL.lightRule;
        g.lineWidth = 1.5;
        g.stroke();
        drawContain(IM[`ed0${idx + 1}.svg`], -bw * 0.5, -bh * 0.5, bw, bh, 12);
        g.restore();
      }
      return;
    }

    // 8.0–10.3 s: Editorial Flat <-> Studio 3D crisp pill toggle + clean diagonal wipe
    if (f < 618) {
      drawJ('2,020 illustrations', 120, 178, 78, 700, COL.ink, 'left', 1);

      const sweepU = S(f, 520, 560); // f540 (9.0 s) = exact mid diagonal wipe
      const flatActive = sweepU < 0.5;

      // Crisp warm-stone pill toggle housing (x=1220..1800, y=126..182, r=28)
      const togX = 1220, togY = 126, togW = 580, togH = 56;
      g.save();
      g.fillStyle = COL.lightTrack;
      g.beginPath(); g.roundRect(togX, togY, togW, togH, 28); g.fill();
      g.strokeStyle = COL.lightRule;
      g.lineWidth = 1.5;
      g.stroke();

      // Sliding white tactile pill inside track with crisp centered terracotta bottom bar (never collides with labels!)
      const pillW = 282;
      const pillX = lerp(togX + 5, togX + togW - pillW - 5, sweepU);
      g.shadowColor = 'rgba(26, 25, 23, 0.07)';
      g.shadowBlur = 10;
      g.shadowOffsetY = 2;
      g.fillStyle = COL.sheet;
      g.beginPath(); g.roundRect(pillX, togY + 5, pillW, togH - 10, 23); g.fill();
      g.shadowColor = 'transparent';
      g.strokeStyle = '#D5CFC4';
      g.lineWidth = 1.2;
      g.stroke();

      g.fillStyle = COL.terraLight;
      g.beginPath();
      g.roundRect(pillX + pillW * 0.5 - 22, togY + togH - 9.5, 44, 2.5, 1.25);
      g.fill();
      g.restore();

      drawJ('Editorial Flat', togX + 146, togY + 35, 24, 600, flatActive ? COL.ink : COL.mutedLight, 'center', 1);
      drawJ('Studio 3D', togX + togW - 146, togY + 35, 24, 600, !flatActive ? COL.ink : COL.mutedLight, 'center', 1);

      // Clean rounded hairline specimen card
      g.save();
      g.shadowColor = 'rgba(26, 25, 23, 0.06)';
      g.shadowBlur = 20;
      g.shadowOffsetY = 6;
      g.fillStyle = COL.sheet;
      g.beginPath(); g.roundRect(120, 236, 1680, 636, 12); g.fill();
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
      g.beginPath(); g.roundRect(120, 236, 1680, 636, 12); g.clip();
      if (sweepU >= 0.999) {
        drawStageArt(true);
      } else {
        drawStageArt(false);
        if (sweepU > 0.001) {
          const cxSweep = lerp(120 - 64, 1800 + 64, sweepU);
          const xTop = cxSweep + 0.18 * (236 - 554);
          const xBot = cxSweep + 0.18 * (872 - 554);
          g.save();
          g.beginPath();
          g.moveTo(120, 236); g.lineTo(xTop, 236); g.lineTo(xBot, 872); g.lineTo(120, 872); g.closePath();
          g.clip();
          g.fillStyle = COL.sheet;
          g.fillRect(120, 236, 1680, 636);
          drawStageArt(true);
          g.restore();

          // Clean razor-sharp solid terracotta wipe divider (ZERO glow!)
          g.strokeStyle = COL.terraLight;
          g.lineWidth = 2.5;
          g.beginPath(); g.moveTo(xTop, 236); g.lineTo(xBot, 872); g.stroke();
          drawMattePin(cxSweep, 554, COL.terraLight, COL.sheet, 5.5, 1);
        }
      }
      g.restore();

      g.save();
      g.strokeStyle = COL.lightRule;
      g.lineWidth = 1.5;
      g.beginPath(); g.roundRect(120, 236, 1680, 636, 12); g.stroke();
      g.restore();
      return;
    }

    // 10.3–13.2 s (f618..792): 16 layout presets + terracotta caliper + Okabe-Ito CVD + flat-bezel 3x vector loupe
    const activeIdx = f < 660 ? 0 : f < 702 ? 1 : 2;
    const widthsMm = [183, 184, 174];
    const presetImgs = [IM['ed01.svg'], IM['ed03.svg'], IM['ed04.svg']];
    const presetNativeH = [116, 112, 112];

    let curMm = 183;
    if (f >= 660 && f < 702) curMm = lerp(183, 184, S(f, 660, 672));
    else if (f >= 702) curMm = lerp(184, 174, S(f, 702, 714));

    if (f < 792) {
      const enter = arr(f, 618, 14);
      drawJ('16 layout presets', 120, 176 + 20 * (1 - enter), 68, 700, COL.ink, 'left', enter);

      const rows = [
        ['Nature 2-col · 183 mm', 396],
        ['Science 3-col · 184 mm', 512],
        ['Cell 2-col · 174 mm', 628],
      ];
      rows.forEach(([txt, y], i) => {
        const on = i === activeIdx;
        if (on) {
          g.fillStyle = COL.terraLight;
          g.fillRect(96, y - 27, 4.5, 34);
        }
        drawM(txt, 120, y, 29, on ? COL.ink : COL.mutedLight, 'left', 1);
      });

      if (f >= 722) {
        const cvdEnter = arr(f, 722, 14);
        const deutanU = S(f, 748, 768);
        drawJ('Okabe-Ito', 120, 788 + 16 * (1 - cvdEnter), 36, 600, COL.ink, 'left', cvdEnter);
        drawM(
          'CVD preview',
          120,
          842 + 16 * (1 - cvdEnter),
          25,
          deutanU > 0.5 ? COL.terraLight : COL.subLight,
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
          g.roundRect(120 + k * 66, 878, 56, 30, 5);
          g.fill();
          g.strokeStyle = 'rgba(26, 25, 23, 0.14)';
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
    const sc = lerp(0.98, 1.0, snapU);
    const dy = 18 * (1 - snapU);
    g.translate(1248, 550 + dy);
    g.scale(sc, sc);
    g.shadowColor = 'rgba(26, 25, 23, 0.08)';
    g.shadowBlur = 20;
    g.shadowOffsetY = 6;
    g.fillStyle = COL.sheet;
    g.fillRect(-sheetW * 0.5, -sheetH * 0.5, sheetW, sheetH);
    g.shadowColor = 'transparent';
    g.drawImage(presetImgs[activeIdx], -sheetW * 0.5, -sheetH * 0.5, sheetW, sheetH);
    g.strokeStyle = COL.lightRule;
    g.lineWidth = 1.5;
    g.strokeRect(-sheetW * 0.5, -sheetH * 0.5, sheetW, sheetH);

    // Subtle terracotta target box on `— Washout` when loupe appears
    if (activeIdx === 2 && f >= 722 && f < 792) {
      const lU = arr(f, 722, 14);
      const rx = -sheetW * 0.5 + 128.8 * 6 - 44;
      const ry = -sheetH * 0.5 + 69.7 * 6 - 44;
      g.strokeStyle = `rgba(200, 90, 58, ${(0.45 * lU).toFixed(3)})`;
      g.lineWidth = 1.5;
      g.strokeRect(rx, ry, 88, 88);
    }

    // Crisp terracotta print crop brackets
    g.strokeStyle = COL.terraLight;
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

    // Terracotta #C85A3A Caliper (183 -> 184 -> 174 mm)
    const jawL = 1248 - 3 * curMm;
    const jawR = 1248 + 3 * curMm;
    g.save();
    g.strokeStyle = COL.terraLight;
    g.lineWidth = 2.0;
    g.beginPath(); g.moveTo(jawL, 190); g.lineTo(jawR, 190); g.stroke();
    g.beginPath(); g.moveTo(jawL, 174); g.lineTo(jawL, 206); g.stroke();
    g.beginPath(); g.moveTo(jawR, 174); g.lineTo(jawR, 206); g.stroke();

    g.strokeStyle = 'rgba(200, 90, 58, 0.40)';
    g.lineWidth = 1.2;
    for (let tx = jawL + 60; tx < jawR - 10; tx += 60) {
      if (Math.abs(tx - 1248) < 104) continue;
      g.beginPath(); g.moveTo(tx, 190); g.lineTo(tx, 196); g.stroke();
    }

    g.strokeStyle = 'rgba(200, 90, 58, 0.30)';
    g.lineWidth = 1.4;
    g.setLineDash([5, 5]);
    g.beginPath();
    g.moveTo(jawL, 208); g.lineTo(jawL, sheetTop - 4);
    g.moveTo(jawL, sheetBot + 4); g.lineTo(jawL, 910);
    g.moveTo(jawR, 208); g.lineTo(jawR, sheetTop - 4);
    g.moveTo(jawR, sheetBot + 4); g.lineTo(jawR, 910);
    g.stroke();
    g.setLineDash([]);

    g.fillStyle = COL.paper;
    g.fillRect(1248 - 92, 168, 184, 42);
    g.restore();
    drawM(`${curMm.toFixed(0)} mm`, 1248, 199, 26, COL.terraLight, 'center', 1);

    if (f < 792) drawMattePin(jawR, 190, COL.terraLight, COL.paper, 4.5, 1);

    // Crisp flat-bezel 3x vector loupe on `— Washout` (ZERO plastic glass sheen!)
    if (f >= 722 && f < 792) {
      const lU = arr(f, 722, 14);
      const cx = 1400, cy = 554, r = 132 * lerp(0.86, 1.0, lU);

      g.save();
      g.globalAlpha = lU;
      g.shadowColor = 'rgba(26, 25, 23, 0.16)';
      g.shadowBlur = 22;
      g.shadowOffsetY = 8;
      g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fillStyle = COL.sheet; g.fill();
      g.shadowColor = 'transparent';

      g.save();
      g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.clip();
      g.imageSmoothingEnabled = true;
      g.imageSmoothingQuality = 'high';
      g.drawImage(IM['ed04_loupe.svg'], cx - r, cy - r, r * 2, r * 2);
      g.restore();

      // Flat architectural bezel (charcoal + terracotta hairline, zero glossy sheen)
      g.strokeStyle = COL.ink;
      g.lineWidth = 3.0;
      g.beginPath(); g.arc(cx, cy, r + 1.5, 0, Math.PI * 2); g.stroke();
      g.strokeStyle = COL.terraLight;
      g.lineWidth = 1.6;
      g.beginPath(); g.arc(cx, cy, r + 5.2, 0, Math.PI * 2); g.stroke();

      g.fillStyle = COL.ink;
      g.beginPath(); g.roundRect(cx - 29, cy + r - 14, 58, 28, 14); g.fill();
      g.restore();
      drawM('3×', cx, cy + r + 6.5, 18.5, COL.ivory, 'center', lU);
    }
  }

  // =========================================================================
  // ACT III-A (f804..1032, 13.4–17.2 s, 3.8 s):
  // Sleek Modern Zero-Slop "Bring Your Own AI Subscription" Beat
  // Clean hold f804..996 (13.4–16.6 s) + smooth architectural morph f996..1032 (16.6–17.2 s)
  // =========================================================================
  const BYO_PROVIDERS = [
    { name: 'Claude Code',  code: 'CC', sub: 'Anthropic subscription · Connected', badge: 'CONNECTED', meta: 'Local CLI · $0 FigSmith markup', active: true,  offline: false },
    { name: 'Codex CLI',    code: 'CX', sub: 'OpenAI subscription',                badge: 'BYO CLI',   meta: 'Local CLI · ChatGPT / API',     active: false, offline: false },
    { name: 'Gemini CLI',   code: 'GM', sub: 'Google AI subscription',             badge: 'BYO CLI',   meta: 'Local CLI · Google AI / Vertex',active: false, offline: false },
    { name: 'Local Ollama', code: 'OL', sub: '100% Offline · Air-Gapped',          badge: 'OFFLINE',   meta: 'Zero cloud · Local weights',    active: false, offline: true  },
  ];

  function drawByoProviderCard(x, y, w, h, p, alpha) {
    if (alpha <= 0.002) return;
    g.save();
    g.globalAlpha *= clamp(alpha);

    const cardY = p.active ? y - 4 : y;

    // Solid tactile flat surface with subtle physical elevation shadow (ZERO glass gradient, ZERO glow!)
    g.shadowColor = p.active ? 'rgba(0, 0, 0, 0.34)' : 'rgba(0, 0, 0, 0.22)';
    g.shadowBlur = p.active ? 20 : 12;
    g.shadowOffsetY = p.active ? 8 : 4;
    g.fillStyle = p.active ? COL.darkCardAct : COL.darkCard;
    g.beginPath(); g.roundRect(x, cardY, w, h, 12); g.fill();
    g.shadowColor = 'transparent';

    // Crisp 2.5 px terracotta top accent bar on active Claude Code card (clipped cleanly to rounded corners)
    if (p.active) {
      g.save();
      g.beginPath(); g.roundRect(x, cardY, w, h, 12); g.clip();
      g.fillStyle = COL.terraDark;
      g.fillRect(x, cardY, w, 3.0);
      g.restore();
    }

    // Crisp 1 px neutral hairline border (ZERO neon border!)
    g.strokeStyle = p.active ? '#3E3932' : COL.darkRule;
    g.lineWidth = 1.25;
    g.beginPath(); g.roundRect(x, cardY, w, h, 12); g.stroke();

    // Top-left tactile monogram tile
    g.fillStyle = p.active ? '#2E2A24' : '#1A1816';
    g.beginPath(); g.roundRect(x + 22, cardY + 22, 42, 42, 8); g.fill();
    g.strokeStyle = p.active ? '#433D35' : '#2C2924';
    g.lineWidth = 1.1;
    g.stroke();
    drawM(
      p.code,
      x + 43,
      cardY + 49,
      17,
      p.active ? COL.terraDark : p.offline ? COL.cobaltDark : COL.ivory,
      'center',
      alpha,
    );

    // Top-right flat matte status badge
    const pillW = Math.round(measureM(p.badge, 12.5) + (p.active ? 32 : 22));
    const pillX = x + w - 22 - pillW;
    const pillY = cardY + 29;
    g.fillStyle = p.active ? '#312722' : p.offline ? '#1C2329' : '#1B1917';
    g.beginPath(); g.roundRect(pillX, pillY, pillW, 27, 6); g.fill();
    g.strokeStyle = p.active ? '#4F392F' : p.offline ? '#314454' : '#2E2B26';
    g.lineWidth = 1.0;
    g.stroke();

    if (p.active) {
      g.fillStyle = COL.terraDark;
      g.beginPath(); g.arc(pillX + 13, pillY + 13.5, 3.6, 0, Math.PI * 2); g.fill();
      drawM(p.badge, pillX + 23, pillY + 18, 12.5, COL.ivory, 'left', alpha);
    } else {
      drawM(p.badge, pillX + pillW * 0.5, pillY + 18, 12.5, p.offline ? COL.cobaltDark : COL.warmFog, 'center', alpha);
    }

    // Provider Name, Subtitle & Bottom Meta
    drawJ(p.name, x + 22, cardY + 106, 27, 700, COL.ivory, 'left', alpha);
    drawJ(p.sub, x + 22, cardY + 136, 17.5, 500, p.active ? '#E2DBD0' : COL.warmFog, 'left', alpha);
    drawM(p.meta, x + 22, cardY + 165, 13.5, COL.mutedDark, 'left', alpha);

    // Clean small bottom architectural terminal node
    g.fillStyle = p.active ? COL.terraDark : '#4A453D';
    g.beginPath(); g.arc(x + w * 0.5, cardY + h, 3.5, 0, Math.PI * 2); g.fill();

    g.restore();
  }

  // Orthogonal architectural bus path helper with rounded 90-degree corners (ZERO curvy laser tubes!)
  function traceOrthoBus(pts, radius = 14) {
    g.beginPath();
    g.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length - 1; i++) {
      g.arcTo(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], radius);
    }
    g.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
  }
  function samplePolyline(pts, u) {
    let total = 0;
    const segs = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const len = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
      segs.push(len);
      total += len;
    }
    let dist = clamp(u) * total;
    for (let i = 0; i < segs.length; i++) {
      if (dist <= segs[i] || i === segs.length - 1) {
        const t = segs[i] > 0 ? dist / segs[i] : 0;
        return [lerp(pts[i][0], pts[i + 1][0], t), lerp(pts[i][1], pts[i + 1][1], t)];
      }
      dist -= segs[i];
    }
    return pts[pts.length - 1];
  }

  function renderAct3AByoHero(f, fadeOut = 1, skipClaudeCard = false) {
    if (fadeOut <= 0.002) return;

    const enterU = arr(f, 804, 16);

    // Ultra-subtle tactile warm stone dot field (ZERO radial glow, ZERO cyberpunk grid!)
    g.save();
    g.globalAlpha = 0.65 * enterU * fadeOut;
    g.fillStyle = '#25221E';
    for (let dx = 112; dx <= 1808; dx += 36) {
      for (let dy = 84; dy <= 996; dy += 36) {
        g.fillRect(dx, dy, 1.5, 1.5);
      }
    }
    g.restore();

    // 1. Top Crisp Mono Eyebrow (`NO EXTRA AI PLAN  ·  $0 FIGSMITH AI FEES`, warm stone muted label, NO neon pill!)
    const ebU = arr(f, 804, 14) * fadeOut;
    const ebText = 'NO EXTRA AI PLAN  ·  $0 FIGSMITH AI FEES';
    const ebY = Math.round(118 + 10 * (1 - arr(f, 804, 14)));
    const ebW = measureM(ebText, 16);
    g.save();
    g.globalAlpha = ebU;
    g.strokeStyle = '#3A3630';
    g.lineWidth = 1.25;
    g.beginPath();
    g.moveTo(960 - ebW * 0.5 - 42, ebY - 5); g.lineTo(960 - ebW * 0.5 - 16, ebY - 5);
    g.moveTo(960 + ebW * 0.5 + 16, ebY - 5); g.lineTo(960 + ebW * 0.5 + 42, ebY - 5);
    g.stroke();
    g.restore();
    drawM(ebText, 960, ebY, 16, COL.warmFog, 'center', ebU);

    // 2. Huge Crisp Warm-Ivory Headline (`66 px` Bold): `Bring your own AI subscription.` (`own` in terracotta `#DE7454`!)
    const hlU = arr(f, 808, 16) * fadeOut;
    const hlY = 204 + 16 * (1 - arr(f, 808, 16));
    const seg1 = 'Bring your ';
    const seg2 = 'own';
    const seg3 = ' AI subscription.';
    const w1 = measureJ(seg1, 66, 700);
    const w2 = measureJ(seg2, 66, 700);
    const w3 = measureJ(seg3, 66, 700);
    const startX = 960 - (w1 + w2 + w3) * 0.5;
    drawJ(seg1, startX, hlY, 66, 700, COL.ivory, 'left', hlU);
    drawJ(seg2, startX + w1, hlY, 66, 700, COL.terraDark, 'left', hlU);
    drawJ(seg3, startX + w1 + w2, hlY, 66, 700, COL.ivory, 'left', hlU);

    // 3. Calm Subhead (`24 px` `#A8A298`)
    const subU = arr(f, 814, 16) * fadeOut;
    drawJ(
      'Connect the AI CLI you already pay for — or run 100% locally with Ollama.',
      960,
      264 + 12 * (1 - arr(f, 814, 16)),
      24,
      500,
      COL.warmFog,
      'center',
      subU,
    );

    // 4. Clean Matte Architectural Connector Lines (`1.5 px` solid `#3A3630`, active Claude Code solid `#DE7454` + tiny crisp 4 px matte dot!)
    const cardW = 382, cardH = 186, cardGap = 32, cardY = 330;
    const cardXs = [148, 148 + (cardW + cardGap), 148 + 2 * (cardW + cardGap), 148 + 3 * (cardW + cardGap)];
    const targetXs = [780, 900, 1020, 1140];
    const dockY = 706;
    const busYs = [620, 594, 594, 620];

    const traceU = S(f, 828, 862);
    if (traceU > 0.005) {
      // Draw inactive architectural connectors first, active Claude Code line cleanly on top
      for (const i of [1, 2, 3, 0]) {
        const sx = cardXs[i] + cardW * 0.5;
        const sy = (i === 0 ? cardY - 4 : cardY) + cardH;
        const tx = targetXs[i];
        const by = busYs[i];
        const pts = [[sx, sy], [sx, by], [tx, by], [tx, dockY]];
        const isPrimary = i === 0;

        g.save();
        g.globalAlpha = fadeOut * traceU;
        g.strokeStyle = isPrimary ? COL.terraDark : '#3A3630';
        g.lineWidth = isPrimary ? 1.8 : 1.5;
        g.lineCap = 'round';
        g.lineJoin = 'round';
        traceOrthoBus(pts, 14);
        g.stroke();

        // Tiny crisp 4 px matte dot travelling cleanly along active Claude Code connector (ZERO blur/glow!)
        if (isPrimary && f >= 850 && fadeOut > 0.1) {
          const phase = ((f - 850) % 72) / 72;
          const [px, py] = samplePolyline(pts, smoother(phase));
          const pAlpha = Math.sin(phase * Math.PI) * fadeOut;
          g.globalAlpha = pAlpha;
          g.fillStyle = COL.darkBg;
          g.beginPath(); g.arc(px, py, 5.0, 0, Math.PI * 2); g.fill();
          g.fillStyle = COL.terraDark;
          g.beginPath(); g.arc(px, py, 3.2, 0, Math.PI * 2); g.fill();
        }
        g.restore();
      }
    }

    // 5. Four Sleek, Solid, Tactile Modern Cards
    BYO_PROVIDERS.forEach((p, idx) => {
      if (skipClaudeCard && idx === 0) return;
      const cu = arr(f, 810 + idx * 6, 16);
      const dy = 18 * (1 - cu);
      drawByoProviderCard(cardXs[idx], cardY + dy, cardW, cardH, p, cu * fadeOut);
    });

    // 6. Sleek Solid Tactile `FigSmith Local MCP Harness` Dock (`x=400, y=706, w=1120, h=124, r=12`)
    const brU = arr(f, 824, 16) * fadeOut;
    const bx = 400, by = Math.round(dockY + 14 * (1 - arr(f, 824, 16))), bw = 1120, bh = 124;
    g.save();
    g.globalAlpha = brU;
    g.shadowColor = 'rgba(0, 0, 0, 0.28)';
    g.shadowBlur = 20;
    g.shadowOffsetY = 8;
    g.fillStyle = COL.darkCard;
    g.beginPath(); g.roundRect(bx, by, bw, bh, 12); g.fill();
    g.shadowColor = 'transparent';
    g.strokeStyle = '#35312B';
    g.lineWidth = 1.4;
    g.stroke();

    // 4 matte port terminals along top edge of dock
    targetXs.forEach((tx, idx) => {
      g.fillStyle = idx === 0 ? COL.terraDark : '#4A453D';
      g.beginPath(); g.arc(tx, by, 3.5, 0, Math.PI * 2); g.fill();
    });
    g.restore();

    // Crisp Icon C inside dock
    drawIconC(bx + 62, by + 62, 64, {
      alpha: brU,
      tile: true,
      tileBg: '#191715',
      tileBorder: '#34302A',
      dark: true,
    });
    drawJ('FigSmith Local MCP Harness', bx + 114, by + 56, 27, 700, COL.ivory, 'left', brU);

    // Top-right calm matte `LOCALHOST ONLY` badge
    const lhText = 'LOCALHOST ONLY';
    const lhW = Math.round(measureM(lhText, 13) + 32);
    const lhX = bx + bw - 26 - lhW;
    const lhY = by + 26;
    g.save();
    g.globalAlpha = brU;
    g.fillStyle = '#282521';
    g.beginPath(); g.roundRect(lhX, lhY, lhW, 28, 6); g.fill();
    g.strokeStyle = '#3B362F';
    g.lineWidth = 1.0;
    g.stroke();
    g.fillStyle = COL.terraDark;
    g.beginPath(); g.arc(lhX + 13, lhY + 14, 3.4, 0, Math.PI * 2); g.fill();
    g.restore();
    drawM(lhText, lhX + 23, lhY + 18.5, 13, COL.ivory, 'left', brU);

    // Exact requested mono spec line
    const addr = '127.0.0.1:47861/mcp';
    const rest = ' · 34 local vector & motion tools · 3 privacy tiers';
    const wAddr = drawM(addr, bx + 114, by + 95, 17.5, COL.ivory, 'left', brU);
    drawM(rest, bx + 114 + wAddr, by + 95, 17.5, COL.warmFog, 'left', brU);

    // 7. Static Clean Footnote (`y = 958`)
    const ftA = (f >= 808 ? 1 : arr(f, 804, 6)) * fadeOut;
    drawJ(
      'Optional third-party AI provider fees may apply. Local Ollama runs offline.',
      960,
      958,
      21,
      500,
      COL.warmFog,
      'center',
      ftA,
    );
  }

  // =========================================================================
  // ACT III-B & III-C SHARED WARM ESPRESSO-GRAPHITE STUDIO CHROME
  //   Act III-B (f1032..1476, 17.2–24.6 s): Build Figure (matte LNP-CRISPR + 100 PASS)
  //   Act III-C (f1476..2136, 24.6–35.6 s): Motion Studio (4 zoomed vector beats + flat timeline)
  // =========================================================================
  function drawStudioChrome(f, chromeAlpha = 1, hideByoBar = false) {
    if (chromeAlpha <= 0.002) return;
    const isPartC = f >= 1476;
    const tabSlide = S(f, 1476, 1494);

    g.save();
    g.globalAlpha *= clamp(chromeAlpha);

    // Persistent top header (`Animated demo · time compressed` FULL CONTRAST throughout III-B & III-C!)
    drawIconC(137, 112, 34, { alpha: 1, tile: true, tileBg: COL.darkCard, tileBorder: '#35312B', dark: true });
    drawJ('FigSmith Copilot', 166, 125, 36, 700, COL.ivory, 'left', 1);
    drawJ('Animated demo · time compressed', 1800, 120, 28, 600, COL.ivory, 'right', 1);

    // Left Sidebar (`#1E1C19`, crisp `1 px #302D28` border) & Right Studio Well (`#1A1816`, `1 px #302D28`)
    const panels = [
      [96, 152, 560, 840, COL.darkSidebar],
      [704, 152, 1120, 840, COL.darkWell],
    ];
    for (const [x, y, w, h, fill] of panels) {
      g.fillStyle = fill;
      g.beginPath(); g.roundRect(x, y, w, h, 12); g.fill();
      g.strokeStyle = COL.darkRule;
      g.lineWidth = 1.25;
      g.stroke();
    }

    // Subtle 24 px warm dot-grid inside right well
    g.save();
    g.beginPath(); g.roundRect(706, 154, 1116, 836, 11); g.clip();
    g.fillStyle = 'rgba(244, 241, 234, 0.048)';
    for (let dx = 724; dx < 1810; dx += 24) {
      for (let dy = 174; dy < 982; dy += 24) {
        g.fillRect(dx, dy, 1.4, 1.4);
      }
    }
    g.restore();

    // 1. Clean Tactile Segmented Tabs: `[ Build Figure | Animate Figure ]` (`x=112, y=168, w=528, h=46`)
    // Active tab uses warm ivory fill `#F4F1EA` + `#161513` dark ink text (ZERO glowing green outline!)
    g.fillStyle = COL.darkBg;
    g.beginPath(); g.roundRect(112, 168, 528, 46, 9); g.fill();
    g.strokeStyle = COL.darkRule;
    g.lineWidth = 1.2;
    g.stroke();

    const pillX = lerp(116, 376, tabSlide);
    g.fillStyle = COL.ivory;
    g.beginPath(); g.roundRect(pillX, 172, 260, 38, 7); g.fill();

    drawJ('Build Figure', 246, 198, 20.5, 600, tabSlide < 0.5 ? COL.darkBg : COL.warmFog, 'center', 1);
    drawJ('Animate Figure', 506, 198, 20.5, 600, tabSlide >= 0.5 ? COL.darkBg : COL.warmFog, 'center', 1);

    // 2. Clean Connection Bar (`● Claude Code · Your AI subscription · $0 AI markup`, terracotta dot, calm mono/sans!)
    if (!hideByoBar) {
      g.fillStyle = '#25221E';
      g.beginPath(); g.roundRect(112, 224, 528, 40, 8); g.fill();
      g.strokeStyle = '#36322C';
      g.lineWidth = 1.1;
      g.stroke();
      const byoText = 'Claude Code · Your AI subscription · $0 AI markup';
      const byoW = measureM(byoText, 14.5);
      const dotX = 376 - (byoW + 18) * 0.5 + 4;
      g.fillStyle = COL.terraDark;
      g.beginPath(); g.arc(dotX, 244, 4.0, 0, Math.PI * 2); g.fill();
      drawM(byoText, dotX + 12, 249, 14.5, '#DDD7CC', 'left', 1);
    }

    // 3. Prompt Input Box (`x=112, y=274, w=528, h=118`)
    const isTypingB = !isPartC && f >= 1034 && f < 1164;
    const isTypingC = isPartC && f >= 1482 && f < 1548;
    g.fillStyle = COL.darkLift;
    g.beginPath(); g.roundRect(112, 274, 528, 118, 10); g.fill();
    g.strokeStyle = isTypingB || isTypingC ? COL.terraDark : '#35312B';
    g.lineWidth = isTypingB || isTypingC ? 1.5 : 1.1;
    g.stroke();

    const drawMultiLinePrompt = (lines, typedCount, showCaret) => {
      let rem = typedCount;
      let caretX = 128, caretY = 288;
      const lineYs = [310, 342, 374];
      for (let li = 0; li < lines.length; li++) {
        const s = lines[li];
        const take = Math.max(0, Math.min(s.length, rem));
        const sub = s.slice(0, take);
        const w = sub ? drawJ(sub, 128, lineYs[li], 21.5, 600, COL.ivory, 'left', 1) : 0;
        if (rem >= 0 && rem <= s.length) {
          caretX = 128 + w + 4;
          caretY = lineYs[li] - 20;
        }
        rem -= (s.length + 1);
      }
      if (showCaret) {
        g.fillStyle = COL.terraDark;
        g.fillRect(Math.round(caretX), Math.round(caretY), 2.5, 24);
      }
    };

    const linesB = [
      'TCR & CAR-T immune synapse',
      'signaling — Nature Reviews 2-col,',
      '3 branches & kinetics',
    ];
    const linesC = [
      'Animate docking, +P cascade,',
      'IκBα degradation & triple',
      'nuclear translocation',
    ];

    if (!isPartC) {
      const totalChars = linesB.join('\n').length;
      const typed = f < 1038 ? 0 : f >= 1146 ? totalChars : Math.floor(iv(f, 1038, 1146) * totalChars);
      drawMultiLinePrompt(linesB, typed, f >= 1036 && f < 1164);
    } else {
      const fadeOld = 1 - S(f, 1476, 1486);
      if (fadeOld > 0.01) {
        g.save();
        g.globalAlpha *= fadeOld;
        drawMultiLinePrompt(linesB, 999, false);
        g.restore();
      }
      if (f >= 1484) {
        const totalChars = linesC.join('\n').length;
        const typed = f < 1484 ? 0 : f >= 1548 ? totalChars : Math.floor(iv(f, 1484, 1548) * totalChars);
        drawMultiLinePrompt(linesC, typed, f < 1548);
      }
    }

    // 4. Bottom Drawer Connection Footer (`y=908..976`)
    g.strokeStyle = COL.darkRule;
    g.lineWidth = 1.1;
    g.beginPath(); g.moveTo(112, 908); g.lineTo(640, 908); g.stroke();
    g.fillStyle = COL.terraDark;
    g.beginPath(); g.arc(124, 944, 4.0, 0, Math.PI * 2); g.fill();
    drawM('127.0.0.1:47861/mcp', 138, 950, 16.5, COL.warmFog, 'left', 1);
    drawM('34 local tools', 636, 950, 16.5, COL.ivory, 'right', 1);

    g.restore();
  }

  // Clean Matte MCP Tool Rows (ZERO glowing Bezier laser arcs flying across the screen!)
  function drawToolRows(f, rows, fadeMult = 1) {
    if (fadeMult <= 0.005) return;
    const rowTop0 = 406, rowPitch = 76, rowH = 56;
    const visibleCount = rows.filter((r) => f >= r.start).length;

    if (visibleCount >= 2) {
      g.save();
      g.globalAlpha = fadeMult;
      g.strokeStyle = '#302D28';
      g.lineWidth = 1.25;
      g.beginPath();
      g.moveTo(620, rowTop0 + rowH * 0.5 + 14);
      g.lineTo(620, rowTop0 + rowPitch * (visibleCount - 1) + rowH * 0.5 - 14);
      g.stroke();
      g.restore();
    }

    rows.forEach((row, j) => {
      if (f < row.start) return;
      const topY = rowTop0 + rowPitch * j;
      const baseY = topY + 36;
      const dotY = topY + rowH * 0.5;
      const active = f >= row.start && f < row.end;
      const done = f >= row.end;
      const uIn = arr(f, row.start, 8) * fadeMult;

      g.save();
      g.globalAlpha = uIn;
      g.fillStyle = active ? COL.darkCardAct : '#191715';
      g.beginPath(); g.roundRect(112, topY, 528, rowH, 8); g.fill();
      if (active) {
        g.save();
        g.beginPath(); g.roundRect(112, topY, 528, rowH, 8); g.clip();
        g.fillStyle = COL.terraDark;
        g.fillRect(112, topY, 3, rowH);
        g.restore();
      }
      g.strokeStyle = active ? '#433D35' : '#2C2924';
      g.lineWidth = 1.2;
      g.stroke();
      g.restore();

      drawM(row.label, 128, baseY, 21, active ? COL.ivory : COL.warmFog, 'left', uIn);

      if (active) {
        // Clean solid matte terracotta progress dot (ZERO glow!)
        g.save();
        g.globalAlpha = uIn;
        g.fillStyle = COL.terraDark;
        g.beginPath(); g.arc(620, dotY, 4.8, 0, Math.PI * 2); g.fill();
        g.restore();
      } else if (done) {
        // Calm Botanical Sage checkmark
        g.save();
        g.globalAlpha = uIn;
        drawCheckPath(g, 620, dotY, 16, COL.sageDark, 2.6);
        g.restore();
      }
    });
  }

  // =========================================================================
  // ACT III-B (f1032..1476, 17.2–24.6 s): Build Vertical 2-Col TCR / CAR-T Immune Synapse Plate
  // Stationary `✓ 100 PASS · 0 errors` hold from 23.3–24.6 s (f1398..1476)
  // =========================================================================
  const buildRows = [
    { label: 'search_icons',          start: 1164, end: 1194 },
    { label: 'create_journal_plate',  start: 1194, end: 1222 },
    { label: 'place_synapse_nodes',   start: 1222, end: 1268 },
    { label: 'build_3branch_cascade', start: 1268, end: 1314 },
    { label: 'add_data_panels',       start: 1314, end: 1350 },
    { label: 'run_reviewer_audit',    start: 1350, end: 1398 },
  ];

  const motionRows = [
    { label: 'configure_motion',      start: 1548, end: 1563 },
    { label: 'add_motion_beat ×4',    start: 1563, end: 1578 },
    { label: 'animate_nodes ×59',     start: 1578, end: 1593 },
    { label: 'validate_motion',       start: 1593, end: 1608 },
  ];

  function renderAct3BBuild(f, alphaOverride = 1, hideByoBar = false) {
    drawStudioChrome(f, alphaOverride, hideByoBar);
    if (alphaOverride <= 0.05) return;

    drawToolRows(f, buildRows, alphaOverride);

    g.save();
    g.globalAlpha *= clamp(alphaOverride);

    // Right Studio Well header
    drawM('Claude Code · 34 local MCP tools', 736, 198, 22, COL.ivory, 'left', 1);
    drawM('127.0.0.1:47861/mcp', 736, 229, 18.5, COL.terraDark, 'left', 1);
    drawM('Nature 2-col · 183 × 132 mm', 1792, 198, 19, COL.warmFog, 'right', 1);
    drawM('Editorial Scientific · Zero-attribution CC0-1.0', 1792, 229, 16.5, COL.mutedDark, 'right', 1);

    // Plate geometry inside right well (`183 x 132 mm` -> `798 x 576 px` centered at x=1264, y=246..822)
    const sx = 865, sy = 246, sw = 798, sh = 576;
    const pxPerMm = sw / 183;

    // Waiting prompt state (f < 1164)
    if (f < 1164) {
      const waitU = arr(f, 1028, 14);
      g.save();
      g.globalAlpha *= waitU;
      g.strokeStyle = '#332F2A';
      g.lineWidth = 1.4;
      g.setLineDash([7, 7]);
      g.beginPath(); g.roundRect(sx, sy, sw, sh, 10); g.stroke();
      g.setLineDash([]);
      g.restore();
      drawM('Ready · 183 × 132 mm Nature 2-col plate', 1264, 522, 22, COL.warmFog, 'center', waitU);
      drawM('Waiting for Claude Code MCP tool calls...', 1264, 558, 18, COL.mutedDark, 'center', waitU);
      g.restore();
      return;
    }

    // Phase B1 (f1164..1193): `search_icons` 3 Editorial Scientific CC0 icon cards matching the TCR/CAR-T template
    if (f >= 1164 && f < 1194) {
      const labels = ['TCR–pMHC complex', 'CAR receptor', 'Cytokine mRNA'];
      for (let i = 0; i < 3; i++) {
        const thU = arr(f, 1166 + i * 5, 10);
        if (thU <= 0.001) continue;
        const cx = 1024 + i * 240, cy = 516;
        const sc = lerp(0.90, 1.0, thU);
        g.save();
        g.globalAlpha *= thU;
        g.translate(cx, cy);
        g.scale(sc, sc);
        g.shadowColor = 'rgba(0, 0, 0, 0.24)';
        g.shadowBlur = 14;
        g.shadowOffsetY = 5;
        g.fillStyle = COL.sheet;
        g.beginPath(); g.roundRect(-78, -78, 156, 156, 10); g.fill();
        g.shadowColor = 'transparent';
        g.strokeStyle = COL.lightRule;
        g.lineWidth = 1.5;
        g.stroke();
        drawContain(IM[`si${i}.svg`], -64, -64, 128, 128, 6);
        g.restore();
        drawM(labels[i], cx, cy + 106, 15.5, COL.warmFog, 'center', thU);
      }
      drawM('3 zero-attribution Editorial CC0 assets matched (CC0-1.0)', 1264, 692, 19, COL.ivory, 'center', arr(f, 1168, 10));
      g.restore();
      return;
    }

    // Phase B2+ (f >= 1194): Progressive Pure-SVG assembly of Nature Reviews 2-col TCR / CAR-T Immune Synapse plate
    const sheetSnap = arr(f, 1194, 12);
    const sc = lerp(0.98, 1.0, sheetSnap);
    const dy = 18 * (1 - sheetSnap);

    g.save();
    g.translate(sx + sw * 0.5, sy + sh * 0.5 + dy);
    g.scale(sc, sc);
    g.translate(-(sx + sw * 0.5), -(sy + sh * 0.5));

    // Clean elevated white publication plate
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.34)';
    g.shadowBlur = 22;
    g.shadowOffsetY = 9;
    g.fillStyle = COL.sheet;
    g.fillRect(sx, sy, sw, sh);
    g.restore();

    // Enter exact mm artboard space (0..183 x 0..132 mm)
    g.save();
    g.translate(sx, sy);
    g.scale(pxPerMm, pxPerMm);

    // 1. Frames & compartments (create_journal_plate, f >= 1194)
    drawTcrLayer('tcr_a_header', { alpha: arr(f, 1194, 12) });
    drawTcrLayer('tcr_a_zones', { alpha: arr(f, 1198, 12) });
    drawTcrLayer('tcr_panel_b_frame', { alpha: arr(f, 1206, 12) });
    drawTcrLayer('tcr_panel_c_frame', { alpha: arr(f, 1210, 12) });

    // 2. Membranes, TCR/CAR receptors & proximal kinases (place_synapse_nodes, f1222..1268)
    if (f >= 1222) {
      const memU = S(f, 1222, 1236);
      drawTcrLayer('tcr_grp_apc_membrane', { alpha: clamp(memU * 1.4), clipRectMm: [6, 18, lerp(2, 108, memU), 7] });
      drawTcrLayer('tcr_grp_tcell_membrane', { alpha: clamp(memU * 1.4), clipRectMm: [6, 30, lerp(2, 108, memU), 8] });
      if (f < 1238) drawMmBrackets(8, 20, 104, 16, 1 - S(f, 1230, 1238), pxPerMm);
    }
    const synapseNodes = [
      { key: 'tcr_grp_tcr_complex', t0: 1228, pivot: [34.0, 31.7], box: [25.5, 20.0, 16.5, 23.0] },
      { key: 'tcr_grp_pmhc',        t0: 1231, pivot: [30.2, 26.4], box: null },
      { key: 'tcr_grp_car_complex', t0: 1234, pivot: [79.0, 34.1], box: [72.0, 26.5, 14.0, 15.0] },
      { key: 'tcr_grp_cd19',        t0: 1237, pivot: [85.2, 24.0], box: null },
      { key: 'tcr_receptor_lbls',   t0: 1238, pivot: [58.0, 28.5], box: null },
      { key: 'tcr_grp_lck',         t0: 1242, pivot: [15.6, 40.6], box: [9.0, 37.8, 13.4, 5.8] },
      { key: 'tcr_grp_p_itam_1',    t0: 1246, pivot: [27.9, 40.6], box: null },
      { key: 'tcr_grp_p_itam_2',    t0: 1248, pivot: [40.7, 40.6], box: null },
      { key: 'tcr_grp_p_itam_3',    t0: 1250, pivot: [75.5, 40.8], box: null },
      { key: 'tcr_grp_zap70',       t0: 1251, pivot: [58.0, 41.2], box: [48.2, 38.0, 19.8, 6.4] },
      { key: 'tcr_grp_p_zap70',     t0: 1254, pivot: [66.6, 37.5], box: null },
      { key: 'tcr_grp_lat_hub',     t0: 1256, pivot: [58.7, 51.0], box: [41.8, 47.8, 34.0, 6.4] },
      { key: 'tcr_grp_p_lat',       t0: 1260, pivot: [75.9, 47.4], box: null },
    ];
    for (const a of synapseNodes) {
      if (f < a.t0) continue;
      const u = arr(f, a.t0, 9);
      drawTcrLayer(a.key, { alpha: u, scale: lerp(0.90, 1.0, u), pivotMm: a.pivot });
      if (a.box && f - a.t0 < 14) {
        drawMmBrackets(a.box[0], a.box[1], a.box[2], a.box[3], (1 - clamp((f - a.t0 - 5) / 9)) * 0.9, pxPerMm);
      }
    }
    if (f >= 1245) {
      for (const [ck, ct0] of [
        ['tcr_conn_lck_itam', 1245], ['tcr_conn_tcr_zap', 1252],
        ['tcr_conn_car_zap', 1253],  ['tcr_conn_zap_lat', 1257],
      ]) {
        if (f >= ct0) drawTcrLayer(ck, { alpha: arr(f, ct0, 7) });
      }
    }

    // 3. 3 Parallel Cytosolic Branches + Nucleus + 130 deg B-DNA + Cytokine mRNA (build_3branch_cascade, f1268..1314)
    if (f >= 1268) {
      drawTcrLayer('tcr_branch_lbls', { alpha: arr(f, 1268, 9) });
      const brConns = [
        ['tcr_conn_lat_plcg', 1268], ['tcr_conn_lat_pkct', 1268], ['tcr_conn_lat_ras', 1268],
        ['tcr_conn_plcg_cn', 1274],  ['tcr_conn_pkct_ikk', 1274], ['tcr_conn_ras_raf', 1274],
        ['tcr_conn_cn_nfat', 1280],  ['tcr_conn_ikk_nfkb', 1280], ['tcr_conn_raf_mek', 1278],
        ['tcr_conn_mek_erk', 1283],
      ];
      for (const [ck, ct0] of brConns) {
        if (f >= ct0) drawTcrLayer(ck, { alpha: arr(f, ct0, 7) });
      }

      const brNodes = [
        ['tcr_grp_plcg1',       1270, [22.0, 61.2]],
        ['tcr_grp_pkct',        1270, [58.0, 61.2]],
        ['tcr_grp_ras_gtp',     1270, [96.4, 60.0]],
        ['tcr_grp_ca2_burst',   1275, [21.0, 68.2]],
        ['tcr_grp_calcineurin', 1277, [24.6, 74.2]],
        ['tcr_grp_ikk',         1276, [58.0, 72.4]],
        ['tcr_grp_p_ikk',       1279, [68.8, 69.8]],
        ['tcr_grp_raf',         1276, [96.0, 67.8]],
        ['tcr_grp_mek',         1280, [96.0, 75.8]],
        ['tcr_grp_p_mek',       1282, [106.9, 73.6]],
        ['tcr_grp_nfat',        1283, [22.0, 84.8]],
        ['tcr_grp_nfkb',        1283, [58.0, 84.8]],
        ['tcr_grp_ikba',        1285, [77.9, 86.7]],
        ['tcr_grp_p_ikba',      1286, [81.8, 80.2]],
        ['tcr_grp_erk',         1285, [96.0, 84.8]],
        ['tcr_grp_p_erk',       1287, [108.0, 82.2]],
      ];
      for (const [key, t0, piv] of brNodes) {
        if (f < t0) continue;
        const u = arr(f, t0, 8);
        drawTcrLayer(key, { alpha: u, scale: lerp(0.90, 1.0, u), pivotMm: piv });
      }

      // Nucleus, 3 Nuclear Pores, Enhancer, 130 deg B-DNA & Cytokine mRNA (f1288..1314)
      if (f >= 1288) {
        drawTcrLayer('tcr_grp_nucleus_env', { alpha: arr(f, 1288, 10) });
        drawTcrLayer('tcr_grp_pore_1', { alpha: arr(f, 1290, 8) });
        drawTcrLayer('tcr_grp_pore_2', { alpha: arr(f, 1291, 8) });
        drawTcrLayer('tcr_grp_pore_3', { alpha: arr(f, 1292, 8) });
        drawTcrLayer('tcr_conn_nfat_nuc', { alpha: arr(f, 1292, 7) });
        drawTcrLayer('tcr_conn_nfkb_nuc', { alpha: arr(f, 1293, 7) });
        drawTcrLayer('tcr_conn_erk_nuc', { alpha: arr(f, 1294, 7) });
      }
      if (f >= 1294) {
        const dnaU = S(f, 1294, 1308);
        drawTcrLayer('tcr_grp_bdna_promoter', {
          alpha: clamp(dnaU * 1.4),
          clipRectMm: [15, 102, lerp(2, 90, dnaU), 10],
        });
        if (f < 1312) drawMmBrackets(17.5, 103.5, 85.0, 6.2, 1 - S(f, 1304, 1312), pxPerMm);
      }
      if (f >= 1298) {
        const enhU = arr(f, 1298, 9);
        drawTcrLayer('tcr_grp_enhancer_locus', { alpha: enhU, scale: lerp(0.94, 1.0, enhU), pivotMm: [59.0, 100.9] });
      }
      if (f >= 1302) {
        const mrnaU = S(f, 1302, 1314);
        drawTcrLayer('tcr_grp_cytokine_mrna', {
          alpha: clamp(mrnaU * 1.4),
          clipRectMm: [25, 111, lerp(2, 70, mrnaU), 12],
        });
      }
    }

    // 4. Panels b & c Data Layers (add_data_panels, f1314..1350)
    if (f >= 1314) {
      drawTcrLayer('tcr_panel_b_curve_zap', { clipRectMm: [132, 17, lerp(0, 47, S(f, 1314, 1330)), 35] });
      drawTcrLayer('tcr_panel_b_curve_erk', { clipRectMm: [132, 17, lerp(0, 47, S(f, 1320, 1336)), 35] });
      drawTcrLayer('tcr_panel_b_curve_nfat', { clipRectMm: [132, 17, lerp(0, 47, S(f, 1326, 1342)), 35] });

      drawTcrLayer('tcr_panel_c_bars_rest', { scaleX: 1, scaleY: S(f, 1322, 1334), pivotMm: [155.0, 113.8] });
      drawTcrLayer('tcr_panel_c_bars_tcr',  { scaleX: 1, scaleY: S(f, 1327, 1341), pivotMm: [155.0, 113.8] });
      drawTcrLayer('tcr_panel_c_bars_cart', { scaleX: 1, scaleY: S(f, 1332, 1348), pivotMm: [155.0, 113.8] });
    }

    g.restore(); // exit mm space

    // 5. Clean 1.5 px solid terracotta Reviewer #2 hairline scan (f1350..1398, ZERO glow!)
    if (f >= 1350 && f < 1398) {
      const scanU = S(f, 1350, 1398);
      const scanY = lerp(sy, sy + sh, scanU);
      const lOp = clamp(scanU / 0.06) * clamp((1 - scanU) / 0.08);
      g.save();
      g.beginPath(); g.rect(sx, sy, sw, sh); g.clip();
      g.globalAlpha = lOp;
      g.fillStyle = 'rgba(200, 90, 58, 0.08)';
      g.fillRect(sx, scanY - 12, sw, 12);
      g.strokeStyle = COL.terraLight;
      g.lineWidth = 1.6;
      g.beginPath(); g.moveTo(sx, scanY); g.lineTo(sx + sw, scanY); g.stroke();
      g.restore();
    }

    g.restore(); // exit sheet scale/translate

    // Bottom preflight caption & stationary hold (23.3–24.6 s = f1398..1476): `✓ 100 PASS · 0 errors` in calm matte sage!
    if (f >= 1350) {
      drawM('Reviewer #2 · SVG preflight', sx, 858, 22, COL.warmFog, 'left', arr(f, 1350, 8));
    }
    if (f >= 1398) {
      const passU = arr(f, 1398, 8);
      const py = 930 + 8 * (1 - passU);
      g.save();
      g.globalAlpha *= passU;
      drawCheckPath(g, sx + 18, py - 15, 34, COL.sageDark, 5.2);
      g.restore();
      drawJ('100 PASS · 0 errors', sx + 53, py, 46, 700, COL.sageDark, 'left', passU);
    }

    g.restore();
  }

  // =========================================================================
  // ACT III-C (f1476..2136, 24.6–35.6 s — 11.0 s SHOWSTOPPER DYNAMIC SIGNALING MOTION)
  // 4 Truly Dynamic Kinetic Beats (26.8–35.6 s = f1608..2136):
  //   Beat 1 (f1608..1728, 26.8–28.8 s): Synapse docking, LCK glide, +P ITAM domino wave, ZAP70 arc up -> LAT
  //   Beat 2 (f1728..1860, 28.8–31.0 s): Triple-branch LAT cascade (Ca2+ burst, IkBa +P -> 18% degraded, RAS->ERK)
  //   Beat 3 (f1860..1986, 31.0–33.1 s): Triple nuclear translocation (+6.5 mm into 3 pores) + 130° B-DNA + cytokine mRNA
  //   Beat 4 (f1986..2136, 33.1–35.6 s): Staggered kinetics curves (0.35 s apart) + rising effector bars -> full plate
  // =========================================================================
  function getMotionCamera(f) {
    if (f < 1608) return { x: 91.5, y: 66.0, z: 1.00 };
    // Beat 1 (f1608..1728, 26.8–28.8 s): Top APC/T-cell synapse & proximal kinases (CAM 1.96x, balanced plate framing!)
    if (f < 1728) {
      const u = smoother(iv(f, 1608, 1634));
      return {
        x: lerp(91.5, 86.0, u),
        y: lerp(66.0, 34.5, u),
        z: lerp(1.00, 1.96, u),
      };
    }
    // Beat 2 (f1728..1860, 28.8–31.0 s): All 3 cytosolic signaling branches simultaneously (CAM 1.84x)
    if (f < 1860) {
      const u = smoother(iv(f, 1728, 1756));
      return {
        x: lerp(86.0, 88.0, u),
        y: lerp(34.5, 70.0, u),
        z: lerp(1.96, 1.84, u),
      };
    }
    // Beat 3 (f1860..1986, 31.0–33.1 s): Nuclear Envelope, 3 Nuclear Pores & 130 deg B-DNA (CAM 1.92x)
    if (f < 1986) {
      const u = smoother(iv(f, 1860, 1886));
      return {
        x: lerp(88.0, 86.0, u),
        y: lerp(70.0, 101.5, u),
        z: lerp(1.84, 1.92, u),
      };
    }
    // Beat 4 (f1986..2136, 33.1–35.6 s): Panel b close-up (1.65x) -> Panels b & c framed symmetrically (1.12x) -> full plate (1.00x)
    if (f < 2024) {
      const u = smoother(iv(f, 1986, 2010));
      return {
        x: lerp(86.0, 106.0, u),
        y: lerp(101.5, 36.0, u),
        z: lerp(1.92, 1.65, u),
      };
    }
    if (f < 2088) {
      const u = smoother(iv(f, 2024, 2052));
      return {
        x: lerp(106.0, 94.0, u),
        y: lerp(36.0, 66.0, u),
        z: lerp(1.65, 1.12, u),
      };
    }
    const uOut = smoother(iv(f, 2088, 2124));
    return {
      x: lerp(94.0, 91.5, uOut),
      y: 66.0,
      z: lerp(1.12, 1.00, uOut),
    };
  }

  function springPop(f, startF, dur = 16, fromScale = 0.60) {
    if (f < startF) return { alpha: 0, scale: fromScale };
    const u = clamp((f - startF) / dur);
    const alpha = clamp(u * 2.2);
    // Crisp damped overshoot (1.0 + 0.10 overshoot settling cleanly to 1.0)
    const s = u < 0.55
      ? lerp(fromScale, 1.10, smoother(u / 0.55))
      : lerp(1.10, 1.00, smoother((u - 0.55) / 0.45));
    return { alpha, scale: s };
  }

  function samplePolylineY(xs, ys, x) {
    if (x <= xs[0]) return ys[0];
    if (x >= xs[xs.length - 1]) return ys[ys.length - 1];
    for (let i = 0; i < xs.length - 1; i++) {
      if (x >= xs[i] && x <= xs[i + 1]) {
        return lerp(ys[i], ys[i + 1], (x - xs[i]) / (xs[i + 1] - xs[i]));
      }
    }
    return ys[ys.length - 1];
  }

  function renderAct3CMotion(f) {
    drawStudioChrome(f, 1, false);

    // Fade out Build tool rows cleanly (f1476..1488), animate 4 Motion MCP rows (f1548..1608)
    const fadeOld = 1 - S(f, 1476, 1488);
    if (fadeOld > 0.005) drawToolRows(f, buildRows, fadeOld);
    drawToolRows(f, motionRows, 1);

    // Clean flat summary card (f >= 1608): `✓ Motion valid · 4 beats · 16.0 s · 60 fps · Local · move_to · fade_out · clip_reveal`
    if (f >= 1608) {
      const cardU = arr(f, 1608, 12);
      g.save();
      g.globalAlpha = cardU;
      g.fillStyle = COL.darkCard;
      g.beginPath(); g.roundRect(112, 718, 528, 166, 10); g.fill();
      g.save();
      g.beginPath(); g.roundRect(112, 718, 528, 166, 10); g.clip();
      g.fillStyle = COL.sageDark;
      g.fillRect(112, 718, 3.5, 166);
      g.restore();
      g.strokeStyle = '#36322C';
      g.lineWidth = 1.2;
      g.beginPath(); g.roundRect(112, 718, 528, 166, 10); g.stroke();
      drawCheckPath(g, 140, 756, 19, COL.sageDark, 3.0);
      g.restore();
      drawJ('Motion valid · 4 beats', 162, 764, 22.5, 700, COL.sageDark, 'left', cardU);
      drawM('16.0 s · 60 fps · Local', 128, 810, 18.5, COL.ivory, 'left', cardU);
      drawM('move_to · fade_out · clip_reveal', 128, 850, 16.5, COL.warmFog, 'left', cardU);
    }

    const dockU = S(f, 1548, 1574);
    const isPlaying = f >= 1608;
    const playU = isPlaying ? iv(f, 1608, 2124) : 0;

    const beatsInfo = [
      { num: '01 / 04', title: 'Synapse docking & ITAM +P wave',       start: 1608, end: 1728 },
      { num: '02 / 04', title: 'Triple-branch LAT cascade',            start: 1728, end: 1860 },
      { num: '03 / 04', title: 'Triple nuclear translocation',         start: 1860, end: 1986 },
      { num: '04 / 04', title: 'Staggered kinetics & effector bars',   start: 1986, end: 2136 },
    ];
    let beatIdx = 0;
    if (f >= 1986) beatIdx = 3;
    else if (f >= 1860) beatIdx = 2;
    else if (f >= 1728) beatIdx = 1;

    const cam = getMotionCamera(f);

    // Right Studio Well header
    drawM('Motion Studio · Animate Figure', 736, 198, 22, COL.ivory, 'left', 1);
    drawM('127.0.0.1:47861/mcp · 59 kinetic tracks', 736, 228, 17.5, COL.terraDark, 'left', 1);

    if (dockU > 0.01) {
      const curSec = playU * 16.0;
      const tc = `00:${String(Math.floor(curSec)).padStart(2, '0')}.${Math.floor((curSec % 1) * 10)} / 00:16.0`;
      drawM(tc, 1792, 198, 20, isPlaying ? COL.ivory : COL.warmFog, 'right', dockU);
      drawM('16:9 · 1080p60 · Editorial', 1792, 228, 16.5, COL.mutedDark, 'right', dockU);
    } else {
      drawM('Nature 2-col · 183 × 132 mm', 1792, 198, 19, COL.warmFog, 'right', 1);
    }

    // Warm matte 16:9 Motion Studio Viewport Housing (`x=736, y=242, w=1056, h=434`)
    if (dockU > 0.01) {
      g.save();
      g.globalAlpha = dockU;
      g.fillStyle = '#131210';
      g.beginPath(); g.roundRect(736, 242, 1056, 434, 10); g.fill();
      g.strokeStyle = COL.darkRule;
      g.lineWidth = 1.25;
      g.stroke();
      g.restore();
    }

    // Active Video Viewport Box (`vx=744, vy=248, vw=1040, vh=386`)
    const vx = 744, vy = 248, vw = 1040, vh = 386;
    const vcx = vx + vw * 0.5, vcy = vy + vh * 0.5;
    const basePxPerMm = 364 / 132;

    const startCx = 865 + 399, startCy = 246 + 288, startPxMm = 798 / 183;
    const curCx = lerp(startCx, vcx, dockU);
    const curCy = lerp(startCy, vcy, dockU);
    const effPxMm = lerp(startPxMm, basePxPerMm * cam.z, dockU);
    const effCamX = lerp(91.5, cam.x, dockU);
    const effCamY = lerp(66.0, cam.y, dockU);

    g.save();
    if (dockU > 0.05) {
      g.beginPath();
      g.roundRect(
        lerp(712, vx, dockU),
        lerp(244, vy, dockU),
        lerp(1104, vw, dockU),
        lerp(586, vh, dockU),
        6,
      );
      g.clip();
    }

    // Apply live camera transform into mm space (0..183 x 0..132 mm)
    g.save();
    g.translate(curCx, curCy);
    g.scale(effPxMm, effPxMm);
    g.translate(-effCamX, -effCamY);

    // Crisp white publication artboard
    g.save();
    g.shadowColor = 'rgba(0, 0, 0, 0.34)';
    g.shadowBlur = 20 / effPxMm;
    g.shadowOffsetY = 6 / effPxMm;
    g.fillStyle = COL.sheet;
    g.fillRect(0, 0, 183, 132);
    g.restore();

    const playIntro = arr(f, 1608, 12);
    const dimBase = isPlaying ? lerp(1.0, 0.24, playIntro) : 1.0;

    const b1On = isPlaying ? (1 - S(f, 1728, 1746)) : 1;
    const b2On = isPlaying ? (S(f, 1728, 1746) * (1 - S(f, 1860, 1878))) : 1;
    const b3On = isPlaying ? (S(f, 1860, 1878) * (1 - S(f, 1986, 2004))) : 1;
    const b4On = isPlaying ? S(f, 1986, 2004) : 1;
    const finalAll = isPlaying ? S(f, 2088, 2120) : 0;

    const alphaB1 = isPlaying ? Math.max(lerp(dimBase, 1.0, b1On), lerp(dimBase, 0.42, b2On), finalAll) : 1.0;
    const alphaB2 = isPlaying ? Math.max(lerp(dimBase, 1.0, b2On), lerp(dimBase, 0.40, b3On), finalAll) : 1.0;
    const alphaB3 = isPlaying ? Math.max(lerp(dimBase, 1.0, b3On), finalAll) : 1.0;
    const alphaB4 = isPlaying ? Math.max(lerp(dimBase, 1.0, b4On), finalAll) : 1.0;

    // Helper: crisp surgical 1.5 px screen-space hairline focus ring in mm coordinates (ZERO bloom!)
    const drawMmFocusRing = (mmX, mmY, rMm, color, alpha, dashed = false) => {
      if (alpha <= 0.01) return;
      g.save();
      g.globalAlpha *= clamp(alpha);
      g.strokeStyle = color;
      g.lineWidth = 1.5 / effPxMm;
      if (dashed) g.setLineDash([4 / effPxMm, 3 / effPxMm]);
      g.beginPath();
      g.arc(mmX, mmY, rMm, 0, Math.PI * 2);
      g.stroke();
      g.setLineDash([]);
      g.restore();
    };

    const drawMmDot = (mmX, mmY, a, col = COL.terraLight) => {
      if (a <= 0.02) return;
      const sxPin = curCx + (mmX - effCamX) * effPxMm;
      const syPin = curCy + (mmY - effCamY) * effPxMm;
      g.save();
      g.setTransform(2, 0, 0, 2, 0, 0);
      drawMattePin(sxPin, syPin, col, COL.sheet, 3.8, a);
      g.restore();
    };

    // Panel a headers & zone frames
    drawTcrLayer('tcr_a_header', { alpha: isPlaying ? Math.max(0.76, finalAll) : 1.0 });
    drawTcrLayer('tcr_a_zones', { alpha: isPlaying ? Math.max(0.68, b1On, b2On, b3On, finalAll) : 1.0 });

    // =========================================================================
    // BEAT 1 (f1608..1728): Synapse Docking, LCK Glide, +P ITAM Domino Wave, ZAP70 Curved Arc Up -> LAT
    // =========================================================================
    drawTcrLayer('tcr_grp_apc_membrane', { alpha: alphaB1 });
    drawTcrLayer('tcr_grp_tcell_membrane', { alpha: alphaB1 });
    drawTcrLayer('tcr_grp_tcr_complex', { alpha: alphaB1 });
    drawTcrLayer('tcr_grp_car_complex', { alpha: alphaB1 });
    drawTcrLayer('tcr_receptor_lbls', { alpha: alphaB1 });

    // pMHC & CD19 physically descend (-3.2 mm -> 0) onto TCR & CAR!
    const pmhcU = isPlaying ? A(iv(f, 1612, 1642)) : 1;
    drawTcrLayer('tcr_grp_pmhc', {
      alpha: alphaB1,
      dyMm: isPlaying ? lerp(-3.2, 0, pmhcU) : 0,
    });
    if (isPlaying && f >= 1636 && f < 1676) {
      const pu = iv(f, 1636, 1676);
      drawMmFocusRing(34.0, 26.6, lerp(4.0, 7.6, A(pu)), COL.terraLight, (1 - pu) * 0.90, false);
    }

    const cd19U = isPlaying ? A(iv(f, 1615, 1645)) : 1;
    drawTcrLayer('tcr_grp_cd19', {
      alpha: alphaB1,
      dyMm: isPlaying ? lerp(-3.2, 0, cd19U) : 0,
    });
    if (isPlaying && f >= 1639 && f < 1679) {
      const cu = iv(f, 1639, 1679);
      drawMmFocusRing(79.0, 26.6, lerp(4.0, 7.6, A(cu)), COL.terraLight, (1 - cu) * 0.90, false);
    }

    // LCK physically glides right (-5.5 mm -> 0) along inner membrane leaflet!
    const lckU = isPlaying ? smoother(iv(f, 1624, 1652)) : 1;
    drawTcrLayer('tcr_grp_lck', {
      alpha: alphaB1,
      dxMm: isPlaying ? lerp(-5.5, 0, lckU) : 0,
    });

    const cLckU = isPlaying ? S(f, 1640, 1652) : 1;
    if (cLckU > 0.01) {
      drawTcrLayer('tcr_conn_lck_itam', { alpha: alphaB1, clipRectMm: [20, 38, lerp(0, 7, cLckU), 5] });
    }

    // Staggered +P ITAM domino wave!
    const itamSpecs = [
      ['tcr_grp_p_itam_1', 1642, 27.9, 40.6],
      ['tcr_grp_p_itam_2', 1648, 40.7, 40.6],
      ['tcr_grp_p_itam_3', 1654, 75.5, 40.8],
    ];
    for (const [key, t0, px, py] of itamSpecs) {
      const p = isPlaying ? springPop(f, t0, 14, 0.45) : { alpha: 1, scale: 1 };
      drawTcrLayer(key, { alpha: alphaB1 * p.alpha, scale: p.scale, pivotMm: [px, py] });
      if (isPlaying && f >= t0 + 4 && f < t0 + 30) {
        const ru = iv(f, t0 + 4, t0 + 30);
        drawMmFocusRing(px, py, lerp(2.6, 5.8, A(ru)), COL.terraLight, (1 - ru) * 0.90, false);
      }
    }

    // ZAP70 physically translocates UP along a curved arc (+7.5 mm -> 0, arcMm = -2.0)!
    const zapU = isPlaying ? smoother(iv(f, 1648, 1688)) : 1;
    const zapDx = isPlaying ? -2.0 * Math.sin(zapU * Math.PI) : 0;
    const zapDy = isPlaying ? lerp(7.5, 0, zapU) : 0;
    drawTcrLayer('tcr_grp_zap70', {
      alpha: alphaB1 * (isPlaying ? (f >= 1640 ? lerp(0.55, 1.0, arr(f, 1644, 10)) : 0.35) : 1),
      dxMm: zapDx,
      dyMm: zapDy,
    });

    const cTcrZapU = isPlaying ? S(f, 1674, 1690) : 1;
    if (cTcrZapU > 0.01) {
      drawTcrLayer('tcr_conn_tcr_zap', { alpha: alphaB1, clipRectMm: [41, 38, lerp(0, 10, cTcrZapU), 6] });
    }
    const cCarZapU = isPlaying ? S(f, 1676, 1692) : 1;
    if (cCarZapU > 0.01) {
      const cw = lerp(0, 9, cCarZapU);
      drawTcrLayer('tcr_conn_car_zap', { alpha: alphaB1, clipRectMm: [75 - cw, 38, cw, 6] });
    }

    const pZap = isPlaying ? springPop(f, 1686, 14, 0.45) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_p_zap70', { alpha: alphaB1 * pZap.alpha, scale: pZap.scale, pivotMm: [66.55, 37.5] });
    if (isPlaying && f >= 1690 && f < 1716) {
      const ru = iv(f, 1690, 1716);
      drawMmFocusRing(66.55, 37.5, lerp(2.5, 5.6, A(ru)), COL.terraLight, (1 - ru) * 0.88, false);
    }

    const cZapLatU = isPlaying ? S(f, 1692, 1706) : 1;
    if (cZapLatU > 0.01) {
      drawTcrLayer('tcr_conn_zap_lat', { alpha: alphaB1, clipRectMm: [55, 42, 6, lerp(0, 8, cZapLatU)] });
    }

    // LAT / SLP-76 hub stays bright across Beat 1 finish AND Beat 2!
    const alphaLat = Math.max(alphaB1, alphaB2);
    const latPop = isPlaying ? springPop(f, 1698, 15, 0.82) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_lat_hub', {
      alpha: alphaLat * (isPlaying ? Math.max(0.28, latPop.alpha) : 1),
      scale: isPlaying ? (f >= 1698 ? latPop.scale : 1) : 1,
      pivotMm: [58.7, 51.0],
    });
    const pLat = isPlaying ? springPop(f, 1704, 14, 0.45) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_p_lat', { alpha: alphaLat * pLat.alpha, scale: pLat.scale, pivotMm: [75.85, 47.4] });

    // =========================================================================
    // BEAT 2 (f1728..1860): All 3 Diverging Cytosolic Branches in Parallel!
    // =========================================================================
    drawTcrLayer('tcr_branch_lbls', { alpha: alphaB2 });

    // 3 diverging connectors from LAT draw in parallel (f1730..1744)
    const cLatDivU = isPlaying ? S(f, 1730, 1744) : 1;
    if (cLatDivU > 0.01) {
      const wLeft = lerp(0, 25, cLatDivU);
      drawTcrLayer('tcr_conn_lat_plcg', { alpha: alphaB2, clipRectMm: [44 - wLeft, 49, wLeft, 12] });
      drawTcrLayer('tcr_conn_lat_pkct', { alpha: alphaB2, clipRectMm: [55, 52, 6, lerp(0, 9, cLatDivU)] });
      drawTcrLayer('tcr_conn_lat_ras',  { alpha: alphaB2, clipRectMm: [72, 48, lerp(0, 27, cLatDivU), 12] });
    }

    // --- LEFT BRANCH: PLCg1 -> Ca2+ burst moving physically downward (-4.2 mm -> 0) -> Calcineurin -> NFAT ---
    const plcgP = isPlaying ? springPop(f, 1738, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_plcg1', { alpha: alphaB2 * Math.max(dimBase, plcgP.alpha), scale: isPlaying && f >= 1738 ? plcgP.scale : 1, pivotMm: [22.0, 61.2] });

    const cPlcgCnU = isPlaying ? S(f, 1744, 1756) : 1;
    if (cPlcgCnU > 0.01) drawTcrLayer('tcr_conn_plcg_cn', { alpha: alphaB2, clipRectMm: [19, 62, 6, lerp(0, 12, cPlcgCnU)] });

    const caMoveU = isPlaying ? A(iv(f, 1746, 1776)) : 1;
    const caPop = isPlaying ? springPop(f, 1746, 18, 0.65) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_ca2_burst', {
      alpha: alphaB2 * (isPlaying ? caPop.alpha : 1),
      dyMm: isPlaying ? lerp(-4.2, 0, caMoveU) : 0,
      scale: isPlaying ? caPop.scale : 1,
      pivotMm: [21.0, 68.2],
    });

    const cnP = isPlaying ? springPop(f, 1752, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_calcineurin', { alpha: alphaB2 * Math.max(dimBase, cnP.alpha), scale: isPlaying && f >= 1752 ? cnP.scale : 1, pivotMm: [24.6, 74.2] });

    const cCnNfatU = isPlaying ? S(f, 1758, 1770) : 1;
    if (cCnNfatU > 0.01) drawTcrLayer('tcr_conn_cn_nfat', { alpha: alphaB2, clipRectMm: [19, 75, 6, lerp(0, 9, cCnNfatU)] });

    // --- CENTER BRANCH: PKCt -> IKK(+P) -> IkBa(+P) SHRINKS & FADES TO 18% -> Liberates NF-kB ---
    const pkctP = isPlaying ? springPop(f, 1738, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_pkct', { alpha: alphaB2 * Math.max(dimBase, pkctP.alpha), scale: isPlaying && f >= 1738 ? pkctP.scale : 1, pivotMm: [58.0, 61.2] });

    const cPkctIkkU = isPlaying ? S(f, 1744, 1756) : 1;
    if (cPkctIkkU > 0.01) drawTcrLayer('tcr_conn_pkct_ikk', { alpha: alphaB2, clipRectMm: [55, 62, 6, lerp(0, 10, cPkctIkkU)] });

    const ikkP = isPlaying ? springPop(f, 1750, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_ikk', { alpha: alphaB2 * Math.max(dimBase, ikkP.alpha), scale: isPlaying && f >= 1750 ? ikkP.scale : 1, pivotMm: [58.0, 72.4] });

    const pIkk = isPlaying ? springPop(f, 1758, 12, 0.50) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_p_ikk', { alpha: alphaB2 * pIkk.alpha, scale: pIkk.scale, pivotMm: [68.8, 69.8] });

    const cIkkNfkbU = isPlaying ? S(f, 1758, 1770) : 1;
    if (cIkkNfkbU > 0.01) drawTcrLayer('tcr_conn_ikk_nfkb', { alpha: alphaB2, clipRectMm: [55, 73, 6, lerp(0, 11, cIkkNfkbU)] });

    // IkBa degradation: visible at 100%, +P pops on (f1754..1764), then visibly SHRINKS (1.0 -> 0.86) & FADES to 18%!
    const ikbaFadeU = isPlaying ? smoother(iv(f, 1760, 1798)) : 0;
    const ikbaIn = isPlaying ? clamp(Math.max(dimBase, arr(f, 1748, 10))) : 1;
    const ikbaOp = isPlaying ? lerp(ikbaIn, 0.18, ikbaFadeU) : 1;
    const ikbaSc = isPlaying ? lerp(1.00, 0.86, ikbaFadeU) : 1;
    drawTcrLayer('tcr_grp_ikba', {
      alpha: alphaB2 * ikbaOp,
      scale: ikbaSc,
      pivotMm: [77.9, 86.7],
    });
    const pIkba = isPlaying ? springPop(f, 1754, 11, 0.50) : { alpha: 1, scale: 1 };
    const pIkbaOp = isPlaying ? lerp(pIkba.alpha, 0.22, ikbaFadeU) : 1;
    drawTcrLayer('tcr_grp_p_ikba', { alpha: alphaB2 * pIkbaOp, scale: pIkba.scale, pivotMm: [81.75, 80.2] });
    if (isPlaying && f >= 1758 && f < 1794) {
      const ru = iv(f, 1758, 1794);
      drawMmFocusRing(81.75, 80.2, lerp(2.2, 5.4, A(ru)), COL.terraLight, (1 - ru) * 0.90, false);
    }

    // --- RIGHT BRANCH: RAS-GTP -> RAF -> MEK(+P) -> p-ERK(+P) ---
    const rasP = isPlaying ? springPop(f, 1738, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_ras_gtp', { alpha: alphaB2 * Math.max(dimBase, rasP.alpha), scale: isPlaying && f >= 1738 ? rasP.scale : 1, pivotMm: [96.4, 60.0] });

    const cRasRafU = isPlaying ? S(f, 1744, 1756) : 1;
    if (cRasRafU > 0.01) drawTcrLayer('tcr_conn_ras_raf', { alpha: alphaB2, clipRectMm: [93, 60, 6, lerp(0, 8, cRasRafU)] });

    const rafP = isPlaying ? springPop(f, 1750, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_raf', { alpha: alphaB2 * Math.max(dimBase, rafP.alpha), scale: isPlaying && f >= 1750 ? rafP.scale : 1, pivotMm: [96.0, 67.8] });

    const cRafMekU = isPlaying ? S(f, 1758, 1770) : 1;
    if (cRafMekU > 0.01) drawTcrLayer('tcr_conn_raf_mek', { alpha: alphaB2, clipRectMm: [93, 68, 6, lerp(0, 8, cRafMekU)] });

    const mekP = isPlaying ? springPop(f, 1764, 13, 0.80) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_mek', { alpha: alphaB2 * Math.max(dimBase, mekP.alpha), scale: isPlaying && f >= 1764 ? mekP.scale : 1, pivotMm: [96.0, 75.8] });

    const pMek = isPlaying ? springPop(f, 1770, 12, 0.50) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_p_mek', { alpha: alphaB2 * pMek.alpha, scale: pMek.scale, pivotMm: [106.85, 73.6] });

    const cMekErkU = isPlaying ? S(f, 1772, 1784) : 1;
    if (cMekErkU > 0.01) drawTcrLayer('tcr_conn_mek_erk', { alpha: alphaB2, clipRectMm: [93, 76, 6, lerp(0, 8, cMekErkU)] });

    // =========================================================================
    // BEAT 3 (f1860..1986): Nucleus, 3 Nuclear Pores, TRIPLE NUCLEAR TRANSLOCATION (+6.5 mm!),
    //                       Enhancer Locus, 130 deg B-DNA & Cytokine mRNA Sweep!
    // =========================================================================
    drawTcrLayer('tcr_grp_nucleus_env', { alpha: alphaB3 });

    const pore1P = isPlaying ? springPop(f, 1862, 14, 0.78) : { alpha: 1, scale: 1 };
    const pore2P = isPlaying ? springPop(f, 1866, 14, 0.78) : { alpha: 1, scale: 1 };
    const pore3P = isPlaying ? springPop(f, 1870, 14, 0.78) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_pore_1', { alpha: alphaB3 * Math.max(dimBase, pore1P.alpha), scale: isPlaying && f >= 1862 ? pore1P.scale : 1, pivotMm: [22.0, 92.8] });
    drawTcrLayer('tcr_grp_pore_2', { alpha: alphaB3 * Math.max(dimBase, pore2P.alpha), scale: isPlaying && f >= 1866 ? pore2P.scale : 1, pivotMm: [58.0, 92.8] });
    drawTcrLayer('tcr_grp_pore_3', { alpha: alphaB3 * Math.max(dimBase, pore3P.alpha), scale: isPlaying && f >= 1870 ? pore3P.scale : 1, pivotMm: [96.0, 92.8] });

    // Dashed translocation arrows draw downward into the 3 nuclear pores
    const cNfatNucU = isPlaying ? S(f, 1872, 1892) : 1;
    const cNfkbNucU = isPlaying ? S(f, 1875, 1895) : 1;
    const cErkNucU  = isPlaying ? S(f, 1878, 1898) : 1;
    if (cNfatNucU > 0.01) drawTcrLayer('tcr_conn_nfat_nuc', { alpha: alphaB3, clipRectMm: [19, 86, 6, lerp(0, 7, cNfatNucU)] });
    if (cNfkbNucU > 0.01) drawTcrLayer('tcr_conn_nfkb_nuc', { alpha: alphaB3, clipRectMm: [55, 86, 6, lerp(0, 7, cNfkbNucU)] });
    if (cErkNucU > 0.01)  drawTcrLayer('tcr_conn_erk_nuc',  { alpha: alphaB3, clipRectMm: [93, 86, 6, lerp(0, 7, cErkNucU)] });

    // NFAT, NF-kB, and p-ERK (+p_erk): active in Beat 2 AND ALL THREE physically translocate DOWNWARD (+6.5 mm) into the 3 nuclear pores in Beat 3!
    const alphaTfs = Math.max(alphaB2, alphaB3);

    const nfatP = isPlaying ? springPop(f, 1766, 14, 0.84) : { alpha: 1, scale: 1 };
    const nfatTransDy = isPlaying ? lerp(0, 6.5, smoother(iv(f, 1876, 1922))) : 0;
    drawTcrLayer('tcr_grp_nfat', {
      alpha: alphaTfs * Math.max(dimBase, nfatP.alpha),
      dyMm: nfatTransDy,
      scale: isPlaying && f >= 1766 ? nfatP.scale : 1,
      pivotMm: [22.0, 84.8],
    });
    if (isPlaying && f >= 1776 && f < 1852) {
      const pu = ((f - 1776) % 38) / 38;
      drawMmFocusRing(22.0, 84.8, lerp(4.8, 8.6, A(pu)), COL.sageLight, (1 - pu) * 0.72, false);
    }

    const nfkbP = isPlaying ? springPop(f, 1764, 14, 0.84) : { alpha: 1, scale: 1 };
    const nfkbLibSc = isPlaying && f >= 1778 && f < 1810 ? 1 + Math.sin(iv(f, 1778, 1810) * Math.PI) * 0.055 : 1;
    const nfkbTransDy = isPlaying ? lerp(0, 6.5, smoother(iv(f, 1880, 1926))) : 0;
    // Liberated NF-kB crisp surgical hairline terracotta ring during IkBa degradation!
    if (isPlaying && f >= 1776 && f < 1858) {
      const pu = ((f - 1776) % 36) / 36;
      drawMmFocusRing(58.0, 84.8, lerp(5.4, 9.6, A(pu)), COL.terraLight, (1 - pu) * 0.90, false);
      drawMmFocusRing(58.0, 84.8, 5.2, COL.terraLight, 0.72, false);
    }
    drawTcrLayer('tcr_grp_nfkb', {
      alpha: alphaTfs * Math.max(dimBase, nfkbP.alpha),
      dyMm: nfkbTransDy,
      scale: (isPlaying && f >= 1764 ? nfkbP.scale : 1) * nfkbLibSc,
      pivotMm: [58.0, 84.8],
    });

    const erkP = isPlaying ? springPop(f, 1776, 14, 0.84) : { alpha: 1, scale: 1 };
    const pErkP = isPlaying ? springPop(f, 1782, 12, 0.50) : { alpha: 1, scale: 1 };
    const erkTransDy = isPlaying ? lerp(0, 6.5, smoother(iv(f, 1884, 1930))) : 0;
    drawTcrLayer('tcr_grp_erk', {
      alpha: alphaTfs * Math.max(dimBase, erkP.alpha),
      dyMm: erkTransDy,
      scale: isPlaying && f >= 1776 ? erkP.scale : 1,
      pivotMm: [96.0, 84.8],
    });
    drawTcrLayer('tcr_grp_p_erk', {
      alpha: alphaTfs * pErkP.alpha,
      dyMm: erkTransDy,
      scale: pErkP.scale,
      pivotMm: [107.95, 82.2],
    });
    if (isPlaying && f >= 1786 && f < 1854) {
      const pu = ((f - 1786) % 38) / 38;
      drawMmFocusRing(96.0, 84.8, lerp(4.8, 8.6, A(pu)), COL.cobaltLight, (1 - pu) * 0.78, false);
    }

    // 130 deg B-DNA promoter + Enhancer Locus (NFAT · NF-kB · AP-1) + crisp surgical hairline focus rings (ZERO bloom!)
    const dnaActU = isPlaying ? S(f, 1890, 1924) : 1;
    drawTcrLayer('tcr_grp_bdna_promoter', {
      alpha: alphaB3 * (isPlaying ? lerp(0.35, 1.0, dnaActU) : 1),
    });

    const enhP = isPlaying ? springPop(f, 1894, 18, 0.86) : { alpha: 1, scale: 1 };
    drawTcrLayer('tcr_grp_enhancer_locus', {
      alpha: alphaB3 * (isPlaying ? Math.max(dimBase, enhP.alpha) : 1),
      scale: isPlaying && f >= 1894 ? enhP.scale : 1,
      pivotMm: [59.0, 100.9],
    });
    if (isPlaying && f >= 1898 && f < 1984) {
      const ru = ((f - 1898) % 38) / 38;
      for (const [ex, col] of [[22.0, COL.sageLight], [58.0, COL.terraLight], [96.0, COL.cobaltLight]]) {
        drawMmFocusRing(ex, 100.2, 4.4, col, 0.78, false);
        drawMmFocusRing(ex, 100.2, lerp(4.4, 8.8, A(ru)), col, (1 - ru) * (1 - ru) * 0.85, false);
      }
    }

    // Cytokine mRNA (`IL2 · IFNG · GZMB transcription`) sweeps smoothly left-to-right!
    const mrnaSweepU = isPlaying ? (f >= 1900 ? S(f, 1900, 1956) : 0) : 1;
    if (mrnaSweepU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_grp_cytokine_mrna', {
        alpha: alphaB3,
        clipRectMm: [25, 111, lerp(0, 70, isPlaying ? mrnaSweepU : 1), 12],
      });
    }

    // =========================================================================
    // BEAT 4 (f1986..2136): Staggered Kinetics Curves (0.35 s = 21 f apart) & Rising Effector Bars!
    // =========================================================================
    drawTcrLayer('tcr_panel_b_frame', { alpha: alphaB4 });
    drawTcrLayer('tcr_panel_c_frame', { alpha: alphaB4 });

    const bZapU  = isPlaying ? (f >= 1992 ? S(f, 1992, 2034) : 0) : 1;
    const bErkU  = isPlaying ? (f >= 2013 ? S(f, 2013, 2055) : 0) : 1; // +0.35 s staggered!
    const bNfatU = isPlaying ? (f >= 2034 ? S(f, 2034, 2076) : 0) : 1; // +0.35 s staggered!

    if (bZapU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_panel_b_curve_zap', { alpha: alphaB4, clipRectMm: [132, 17, lerp(0, 47, isPlaying ? bZapU : 1), 35] });
    }
    if (bErkU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_panel_b_curve_erk', { alpha: alphaB4, clipRectMm: [132, 17, lerp(0, 47, isPlaying ? bErkU : 1), 35] });
    }
    if (bNfatU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_panel_b_curve_nfat', { alpha: alphaB4, clipRectMm: [132, 17, lerp(0, 47, isPlaying ? bNfatU : 1), 35] });
    }

    // Panel c bars rise cleanly upward from the x-axis baseline (`y = 113.80 mm`)!
    const cRestU = isPlaying ? (f >= 2022 ? S(f, 2022, 2042) : 0) : 1;
    const cTcrU  = isPlaying ? (f >= 2030 ? S(f, 2030, 2060) : 0) : 1;
    const cCartU = isPlaying ? (f >= 2040 ? S(f, 2040, 2074) : 0) : 1;
    if (cRestU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_panel_c_bars_rest', { alpha: alphaB4, scaleX: 1, scaleY: isPlaying ? cRestU : 1, pivotMm: [155.0, 113.8] });
    }
    if (cTcrU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_panel_c_bars_tcr',  { alpha: alphaB4, scaleX: 1, scaleY: isPlaying ? cTcrU : 1, pivotMm: [155.0, 113.8] });
    }
    if (cCartU > 0.005 || !isPlaying) {
      drawTcrLayer('tcr_panel_c_bars_cart', { alpha: alphaB4, scaleX: 1, scaleY: isPlaying ? cCartU : 1, pivotMm: [155.0, 113.8] });
    }

    // Tiny crisp matte tracking pins along active curves & cytokine mRNA leading edge (ZERO glow!)
    if (isPlaying) {
      if (f >= 1902 && f < 1956) {
        drawMmDot(lerp(28, 92, mrnaSweepU), 117.1, Math.sin(mrnaSweepU * Math.PI) * 0.9, COL.sageLight);
      }
      const bXs = [135.0, 137.72, 141.8, 148.6, 162.2, 175.8];
      const curveTraces = [
        [bZapU,  [48.016, 21.376, 27.296, 36.768, 42.984, 45.056], COL.terraLight],
        [bErkU,  [48.312, 42.096, 23.744, 22.560, 33.808, 40.024], COL.cobaltLight],
        [bNfatU, [47.720, 45.944, 39.728, 30.848, 24.336, 21.672], COL.sageLight],
      ];
      for (const [cu, ys, col] of curveTraces) {
        if (cu > 0.03 && cu < 0.97) {
          const cxMm = 132 + 47 * cu;
          if (cxMm >= 135.0 && cxMm <= 175.8) {
            const cyMm = samplePolylineY(bXs, ys, cxMm);
            const fade = clamp((cxMm - 135.0) / 3.0) * clamp((175.8 - cxMm) / 3.0);
            drawMmDot(cxMm, cyMm, fade * 0.95, col);
          }
        }
      }
    }

    g.restore(); // exit mm space
    g.restore(); // exit viewport clip

    // Lower-Third Caption Bar inside the dark Motion Studio housing (`y=636..674`)
    if (dockU > 0.05) {
      const capA = dockU;
      const b = beatsInfo[beatIdx];
      const wPref = drawM(b.num, 758, 661, 17.5, COL.terraDark, 'left', capA);
      drawJ(` · ${b.title}`, 758 + wPref + 4, 661, 18.5, 600, COL.ivory, 'left', capA);

      // Right-aligned live Camera Zoom pill (`CAM 1.96×`)
      const zoomTag = `CAM ${cam.z.toFixed(2)}×`;
      const tagW = Math.round(measureM(zoomTag, 15) + 28);
      g.save();
      g.globalAlpha = capA;
      g.fillStyle = isPlaying ? '#27231E' : '#1E1C19';
      g.beginPath(); g.roundRect(1772 - tagW, 642, tagW, 26, 6); g.fill();
      g.strokeStyle = isPlaying ? '#473E36' : COL.darkRule;
      g.lineWidth = 1.1;
      g.stroke();
      g.restore();
      drawM(zoomTag, 1772 - tagW * 0.5, 660, 15, isPlaying ? COL.ivory : COL.warmFog, 'center', capA);
    }

    // Fade out Act III-B bottom PASS badge cleanly during intro (f1476..1492)
    if (f < 1552) {
      if (fadeOld > 0.01) {
        drawM('Reviewer #2 · SVG preflight', 865, 858, 22, COL.warmFog, 'left', fadeOld);
        g.save();
        g.globalAlpha = fadeOld;
        drawCheckPath(g, 883, 915, 34, COL.sageDark, 5.2);
        g.restore();
        drawJ('100 PASS · 0 errors', 918, 930, 46, 700, COL.sageDark, 'left', fadeOld);
      } else {
        const hintA = arr(f, 1490, 12) * (1 - S(f, 1540, 1552));
        drawM('59 kinetic tracks across 3 signaling branches ready to animate', 1264, 886, 21, COL.warmFog, 'center', hintA);
      }
    }

    // --- 5-Lane Flat Warm-Graphite Bottom Motion Timeline (`x=736, y=686, w=1056, h=232`) ---
    if (dockU > 0.005) {
      const tlX = 736, tlW = 1056, tlH = 232;
      const tlY = lerp(1006, 686, dockU);
      const trackX = 934, trackW = 842;

      g.save();
      g.beginPath(); g.roundRect(706, 154, 1116, 836, 11); g.clip();
      g.globalAlpha = dockU;

      g.fillStyle = '#1D1B18';
      g.beginPath(); g.roundRect(tlX, tlY, tlW, tlH, 10); g.fill();
      g.strokeStyle = COL.darkRule;
      g.lineWidth = 1.25;
      g.stroke();

      // Ruler header bar (h=34)
      g.fillStyle = '#24211D';
      g.beginPath(); g.roundRect(tlX + 1, tlY + 1, tlW - 2, 33, [9, 9, 0, 0]); g.fill();
      g.strokeStyle = COL.darkRule;
      g.lineWidth = 1;
      g.beginPath(); g.moveTo(tlX, tlY + 34); g.lineTo(tlX + tlW, tlY + 34); g.stroke();

      g.fillStyle = isPlaying ? COL.terraDark : COL.mutedDark;
      g.beginPath();
      g.moveTo(tlX + 16, tlY + 10);
      g.lineTo(tlX + 27, tlY + 17);
      g.lineTo(tlX + 16, tlY + 24);
      g.closePath();
      g.fill();
      drawJ('Timeline', tlX + 36, tlY + 23, 15.5, 600, COL.ivory, 'left', dockU);

      for (let s = 0; s <= 16; s += 4) {
        const tx = trackX + (s / 16) * (trackW - 4);
        g.strokeStyle = '#3C3831';
        g.lineWidth = 1.1;
        g.beginPath(); g.moveTo(tx, tlY + 26); g.lineTo(tx, tlY + 34); g.stroke();
        drawM(`${s}s`, s === 0 ? tx + 8 : s === 16 ? tx - 2 : tx + 5, tlY + 21, 13.5, COL.mutedDark, s === 16 ? 'right' : 'left', dockU);
      }

      g.strokeStyle = '#2C2924';
      g.lineWidth = 1.1;
      g.beginPath(); g.moveTo(trackX - 10, tlY + 34); g.lineTo(trackX - 10, tlY + tlH); g.stroke();

      const laneLabels = [
        'Beats & Cam',
        'Synapse & +P',
        '3-Branch LAT',
        'Nuclear Import',
        'Panels b & c',
      ];
      const laneH = 32, laneGap = 6;
      const laneY0 = tlY + 42;
      laneLabels.forEach((lbl, li) => {
        const ly = laneY0 + li * (laneH + laneGap);
        g.fillStyle = li % 2 === 0 ? '#22201C' : '#1E1C19';
        g.beginPath(); g.roundRect(trackX - 2, ly, trackW, laneH, 5); g.fill();
        drawM(lbl, tlX + 14, ly + 21, 13.5, li === 0 ? COL.ivory : COL.warmFog, 'left', dockU);
      });

      const sToX = (sec) => trackX + (sec / 16) * (trackW - 6);

      // Lane 0 (Beats & Cam): 4 matte terracotta/warm-stone beat blocks
      if (f >= 1563) {
        const bClips = [
          [0.0,  4.0,  '01 Synapse'],
          [4.0,  8.5,  '02 3-Branch'],
          [8.5,  12.5, '03 Nucleus'],
          [12.5, 16.0, '04 Readouts'],
        ];
        bClips.forEach(([s0, s1, lbl], i) => {
          const bu = arr(f, 1563 + i * 3, 10);
          if (bu <= 0.01) return;
          const bx = sToX(s0) + 2;
          const bw = sToX(s1) - sToX(s0) - 5;
          const by = laneY0 + 3;
          const isCur = isPlaying && beatIdx === i;
          g.save();
          g.globalAlpha = dockU * bu;
          g.fillStyle = isCur ? '#38251E' : '#282521';
          g.beginPath(); g.roundRect(bx, by, bw, 26, 5); g.fill();
          g.strokeStyle = isCur ? COL.terraDark : '#403B34';
          g.lineWidth = isCur ? 1.5 : 1.0;
          g.stroke();
          g.restore();
          drawJ(lbl, bx + bw * 0.5, by + 18, 13.5, 600, isCur ? COL.ivory : '#CFC9BE', 'center', dockU * bu);
        });
      }

      // Lanes 1–4 populated by `animate_nodes ×59` (f >= 1578): muted matte cobalt / stone / terracotta / ochre clips!
      if (f >= 1578) {
        const nodeClips = [
          [1, 0.2,  3.9,  'pMHC/CAR · LCK · ZAP70',  0, 'cobalt'],
          [2, 4.1,  8.4,  'Ca²⁺ · IκBα↓ · MAPK',     1, 'stone'],
          [3, 8.6,  12.4, 'NFAT · NF-κB · p-ERK',    2, 'terra'],
          [4, 12.6, 15.8, 'Kinetics · Cytokines',    3, 'ochre'],
        ];
        const PAL_CLIP = {
          cobalt: { actBg: '#23313D', bg: '#1D252C', actBr: COL.cobaltDark, br: '#394E60' },
          stone:  { actBg: '#2E2B26', bg: '#25231F', actBr: '#A8A298',      br: '#433F38' },
          terra:  { actBg: '#39251E', bg: '#2A201C', actBr: COL.terraDark,  br: '#573B31' },
          ochre:  { actBg: '#352B1D', bg: '#27221A', actBr: COL.ochreDark,  br: '#524430' },
        };
        nodeClips.forEach(([li, s0, s1, lbl, bi, mode], idx) => {
          const nu = arr(f, 1578 + idx * 2, 10);
          if (nu <= 0.01) return;
          const bx = sToX(s0) + 2;
          const bw = sToX(s1) - sToX(s0) - 4;
          const by = laneY0 + li * (laneH + laneGap) + 3;
          const isCur = isPlaying && beatIdx === bi;
          const pal = PAL_CLIP[mode];
          g.save();
          g.globalAlpha = dockU * nu;
          g.fillStyle = isCur ? pal.actBg : pal.bg;
          g.beginPath(); g.roundRect(bx, by, bw, 26, 5); g.fill();
          g.strokeStyle = isCur ? pal.actBr : pal.br;
          g.lineWidth = isCur ? 1.4 : 1.0;
          g.stroke();
          g.restore();
          drawM(lbl, bx + bw * 0.5, by + 17.5, 12, isCur ? COL.ivory : COL.warmFog, 'center', dockU * nu);
        });
      }

      // Razor-sharp 1.5 px solid terracotta #DE7454 vertical playhead (ZERO neon glow, ZERO lightsaber flare!)
      const phX = lerp(trackX + 2, trackX + trackW - 6, playU);
      g.strokeStyle = COL.terraDark;
      g.lineWidth = 1.6;
      g.beginPath(); g.moveTo(phX, tlY + 34); g.lineTo(phX, tlY + tlH - 6); g.stroke();
      g.fillStyle = COL.terraDark;
      g.beginPath();
      g.moveTo(phX - 5, tlY + 26);
      g.lineTo(phX + 5, tlY + 26);
      g.lineTo(phX + 5, tlY + 32);
      g.lineTo(phX, tlY + 37);
      g.lineTo(phX - 5, tlY + 32);
      g.closePath();
      g.fill();

      g.restore();
    }

    // Bottom Export Chips (`MP4 · WebP · GIF · WebM` + `Paper threads · Video abstracts · Talks`, y=928..970)
    if (f >= 1594) {
      const outU = arr(f, 1594, 14);
      const formats = ['MP4', 'WebP', 'GIF', 'WebM'];
      let fx = 736;
      const fy = 928;
      const fh = 40;
      formats.forEach((fmt) => {
        const fw = Math.round(measureM(fmt, 17) + 32);
        g.save();
        g.globalAlpha = outU;
        g.fillStyle = COL.darkCard;
        g.beginPath(); g.roundRect(fx, fy, fw, fh, 7); g.fill();
        g.strokeStyle = '#38342E';
        g.lineWidth = 1.15;
        g.stroke();
        g.restore();
        drawM(fmt, fx + fw * 0.5, fy + 26, 17, COL.ivory, 'center', outU);
        fx += fw + 10;
      });

      drawJ('Paper threads · Video abstracts · Talks', 1792, 955, 20, 600, '#D8D2C6', 'right', outU);
    }
  }

  // =========================================================================
  // ACT III MASTER ROUTER (f804..2136, 13.4–35.6 s):
  //   f804..996   (13.4–16.6 s): Sleek matte BYO-AI Hero Beat
  //   f996..1032  (16.6–17.2 s): Crisp architectural slide/morph into Copilot
  //   f1032..1476 (17.2–24.6 s): Act III-B Build Figure (matte LNP-CRISPR + 100 PASS)
  //   f1476..2136 (24.6–35.6 s): Act III-C Warm Matte Motion Studio (4 zoomed beats)
  // =========================================================================
  function renderAct3(f) {
    g.fillStyle = COL.darkBg;
    g.fillRect(0, 0, W, H);

    // Phase III-A clean hold (13.4–16.6 s, f804..996)
    if (f < 996) {
      renderAct3AByoHero(f, 1, false);
      return;
    }

    // Crisp architectural slide/morph (16.6–17.2 s, f996..1032) — zero overlapping headlines!
    if (f < 1032) {
      const mU = smoother(iv(f, 996, 1032));
      const heroFade = 1 - S(f, 996, 1006);
      const studioIn = S(f, 1007, 1026);

      if (studioIn > 0.005) {
        renderAct3BBuild(f, studioIn, true);
      }
      if (heroFade > 0.005) {
        renderAct3AByoHero(f, heroFade, true);
      }

      // Morphing solid matte `Claude Code` card (148, 326, 382, 186, r=12) -> Copilot connection bar (112, 224, 528, 40, r=8)
      const mx = lerp(148, 112, mU);
      const my = lerp(326, 224, mU);
      const mw = lerp(382, 528, mU);
      const mh = lerp(186, 40, mU);
      const mr = lerp(12, 8, mU);

      g.save();
      g.shadowColor = 'rgba(0, 0, 0, 0.28)';
      g.shadowBlur = lerp(18, 6, mU);
      g.shadowOffsetY = lerp(8, 2, mU);
      g.fillStyle = mixHex(COL.darkCardAct, '#25221E', mU);
      g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.fill();
      g.shadowColor = 'transparent';

      // Fade out top terracotta bar smoothly as card flattens into connection bar
      const barA = 1 - smooth((mU - 0.1) / 0.45);
      if (barA > 0.01) {
        g.save();
        g.globalAlpha = barA;
        g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.clip();
        g.fillStyle = COL.terraDark;
        g.fillRect(mx, my, mw, 3.0);
        g.restore();
      }

      g.strokeStyle = mixHex('#433D35', '#36322C', mU);
      g.lineWidth = 1.2;
      g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.stroke();
      g.restore();

      const oldCardAlpha = 1 - smooth((mU - 0.05) / 0.30);
      const newBarAlpha = smooth((mU - 0.26) / 0.36);
      if (oldCardAlpha > 0.01) {
        g.save();
        g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.clip();
        drawJ('Claude Code', mx + 22, my + Math.min(106, mh * 0.56), lerp(27, 21, mU), 700, COL.ivory, 'left', oldCardAlpha);
        drawJ('Anthropic subscription · Connected', mx + 22, my + Math.min(136, mh * 0.80), 17, 500, '#E2DBD0', 'left', oldCardAlpha);
        g.restore();
      }
      if (newBarAlpha > 0.01) {
        g.save();
        g.beginPath(); g.roundRect(mx, my, mw, mh, mr); g.clip();
        const byoText = 'Claude Code · Your AI subscription · $0 AI markup';
        const byoW = measureM(byoText, 14.5);
        const cx = mx + mw * 0.5;
        const cy = my + mh * 0.5;
        const dotX = cx - (byoW + 18) * 0.5 + 4;
        g.globalAlpha = newBarAlpha;
        g.fillStyle = COL.terraDark;
        g.beginPath(); g.arc(dotX, cy, 4.0, 0, Math.PI * 2); g.fill();
        drawM(byoText, dotX + 12, cy + 5, 14.5, '#DDD7CC', 'left', newBarAlpha);
        g.restore();
      }

      // Clean matte `127.0.0.1:47861/mcp` tag gliding from dock -> studio well header
      const px = lerp(514, 736, mU);
      const py = lerp(784, 206, mU);
      const tagA = Math.sin(mU * Math.PI) * 0.92;
      if (tagA > 0.02) {
        const txt = '127.0.0.1:47861/mcp';
        const pw = Math.round(measureM(txt, 17) + 24);
        g.save();
        g.globalAlpha = clamp(tagA);
        g.fillStyle = COL.darkCard;
        g.beginPath(); g.roundRect(px - 8, py - 2, pw, 30, 6); g.fill();
        g.strokeStyle = '#3E3932';
        g.lineWidth = 1.1;
        g.stroke();
        g.restore();
        drawM(txt, px + 4, py + 18, 17, COL.terraDark, 'left', clamp(tagA));
      }
      return;
    }

    // Act III-B Build Figure (17.2–24.6 s, f1032..1476)
    if (f < 1476) {
      renderAct3BBuild(f, 1, false);
      return;
    }

    // Act III-C Warm Matte Motion Studio (24.6–35.6 s, f1476..2136)
    renderAct3CMotion(f);
  }

  // =========================================================================
  // ACT IV (2136–2412, 35.6–40.2 s):
  //   4A (f2136..2274, 2.30 s): Your figure. Your file. (matte LNP-CRISPR plate)
  //   4B (f2274..2412, 2.30 s): Free. Local. Open source.
  // =========================================================================
  function renderAct4(f) {
    g.fillStyle = COL.darkBg;
    g.fillRect(0, 0, W, H);

    if (f < 2274) {
      const u = arr(f, 2136, 14);
      drawJ('Your figure. Your file.', 120, 272 + 20 * (1 - u), 70, 700, COL.ivory, 'left', u);
      drawM('.figsmith · Git-friendly JSON', 120, 384 + 16 * (1 - u), 28, COL.terraDark, 'left', u);
      drawJ('Automatic credits', 120, 490 + 16 * (1 - u), 34, 600, COL.ivory, 'left', u);

      g.save();
      g.globalAlpha = u;
      g.strokeStyle = COL.darkRule;
      g.lineWidth = 1.25;
      g.beginPath(); g.moveTo(120, 574); g.lineTo(820, 574); g.stroke();
      g.restore();

      drawM('SVG · Type-42 PDF · 600 dpi PNG', 120, 660, 26, COL.warmFog, 'left', u);
      drawM('MP4 / WebP / GIF', 120, 718, 26, COL.ivory, 'left', u);

      // Refined matte drafting guide behind right plate
      drawDraftingGuide(920, 174, 926, 650, u * 0.85);

      // Matte Nature Reviews 183 x 132 mm TCR / CAR-T Immune Synapse plate (`804 x 580 px` at `x=981, y=206`)
      const cw = 804, ch = 580, cx = 981, cy = 206;
      const sc = lerp(0.98, 1.0, u);
      const dy = 20 * (1 - u);
      g.save();
      g.globalAlpha = u;
      g.translate(cx + cw * 0.5, cy + ch * 0.5 + dy);
      g.scale(sc, sc);
      g.shadowColor = 'rgba(0, 0, 0, 0.36)';
      g.shadowBlur = 24;
      g.shadowOffsetY = 10;
      g.fillStyle = COL.sheet;
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.fill();
      g.shadowColor = 'transparent';
      g.save();
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.clip();
      g.imageSmoothingEnabled = true;
      g.imageSmoothingQuality = 'high';
      g.drawImage(IM['tcr_full.svg'], -cw * 0.5, -ch * 0.5, cw, ch);
      g.restore();
      g.strokeStyle = '#38342E';
      g.lineWidth = 1.4;
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.stroke();
      g.restore();

      // 3 crisp registration hairlines + calm sage checkmarks beneath the plate (TCR-pMHC, CAR, Cytokine mRNA)
      const iconCentersMm = [34.0, 60.0, 79.0];
      iconCentersMm.forEach((mx, i) => {
        const tu = arr(f, 2148 + 6 * i, 12);
        if (tu <= 0.001) return;
        const tx = cx + (mx / 183) * cw;
        g.save();
        g.globalAlpha = tu;
        g.strokeStyle = '#4A453D';
        g.lineWidth = 1.25;
        g.beginPath(); g.moveTo(tx, cy + ch + 2); g.lineTo(tx, cy + ch + 28); g.stroke();
        drawCheckPath(g, tx, cy + ch + 46, 16, COL.sageDark, 2.5);
        g.restore();
      });

      const capA = arr(f, 2162, 14);
      const c1 = '3 zero-attribution Editorial CC0 credits · ';
      const c2 = '100 PASS';
      const wC1 = measureM(c1, 17.5);
      const wC2 = measureM(c2, 17.5);
      const cStart = cx + cw * 0.5 - (wC1 + wC2) * 0.5;
      drawM(c1, cStart, cy + ch + 86, 17.5, COL.warmFog, 'left', capA);
      drawM(c2, cStart + wC1, cy + ch + 86, 17.5, COL.sageDark, 'left', capA);
      return;
    }

    // 37.9–40.2 s (f2274..2412): Free. Local. Open source. (warm ivory bold + terracotta period `.`, static disclosure)
    const words = ['Free.', 'Local.', 'Open source'];
    const gap = 34;
    const widths = words.map((s) => measureJ(s, 102, 700));
    const dotW = measureJ('.', 102, 700);
    const totalW = widths.reduce((a, b) => a + b, 0) + dotW + gap * 2;
    let curX = (W - totalW) * 0.5;

    words.forEach((s, i) => {
      const pu = arr(f, 2274 + 6 * i, 14);
      const yBase = 456 + 24 * (1 - pu);
      drawJ(s, curX, yBase, 102, 700, COL.ivory, 'left', pu);
      if (i === 2) {
        drawJ('.', curX + widths[2] + 1, yBase, 102, 700, COL.terraDark, 'left', pu);
      }
      curX += widths[i] + gap;
    });

    drawM('FigSmith license · $0 · MIT', 960, 572, 34, COL.terraDark, 'center', 1);
    drawM('macOS · Windows · Linux · Web WASM · CLI', 960, 712, 28, COL.ivory, 'center', 1);
    drawJ('Optional AI services may cost extra.', 960, 842, 28, 500, COL.warmFog, 'center', 1);
  }

  // =========================================================================
  // ACT V (2412–2640, 40.2–44.0 s): Warm Matte Endcard
  // Subtle 6% warm ivory organic biological contour lines (ZERO sci-fi radar rings!),
  // Crisp Icon C + bold FigSmith + github.com/jameshyojaelee/FigSmith + legal disclosures -> exact loop fade to #161513
  // =========================================================================
  function drawOrganicContours(f, alpha) {
    if (alpha <= 0.002) return;
    const drift = (f - 2412) * 0.006;
    g.save();
    g.globalAlpha = 0.062 * clamp(alpha);
    g.strokeStyle = COL.ivory;
    g.lineWidth = 1.35;

    // Gentle organic membrane/topographic nested contour curves sweeping left and right edges (clear of center text!)
    const drawContourRibbon = (side) => {
      for (let k = 0; k < 5; k++) {
        const offset = k * 42;
        g.beginPath();
        const xBase = side < 0 ? 110 + offset : 1810 - offset;
        for (let y = -40; y <= H + 40; y += 24) {
          const t = y / H;
          const wave =
            Math.sin(t * Math.PI * 2.2 + k * 0.45 + drift) * 44 +
            Math.cos(t * Math.PI * 1.3 - k * 0.3 + drift * 0.6) * 24;
          const x = xBase + side * (-wave + Math.sin(t * Math.PI) * 58);
          if (y === -40) g.moveTo(x, y); else g.lineTo(x, y);
        }
        g.stroke();
      }
    };
    drawContourRibbon(-1);
    drawContourRibbon(1);
    g.restore();
  }

  function renderAct5(f) {
    g.fillStyle = COL.darkBg;
    g.fillRect(0, 0, W, H);

    const contU = S(f, 2412, 2450);
    drawOrganicContours(f, contU);

    const markU = arr(f, 2412, 22);
    const nameU = arr(f, 2416, 18);
    const domU = arr(f, 2428, 18);
    const suiteU = arr(f, 2440, 18);

    // Crisp Icon C centered above FigSmith wordmark
    drawIconC(960, 326, 138, {
      alpha: markU,
      tile: true,
      tileBg: COL.darkCard,
      tileBorder: '#35312B',
      dark: true,
      scale: lerp(0.92, 1.0, markU),
    });

    drawJ('FigSmith', 960, 548 + 20 * (1 - nameU), 116, 700, COL.ivory, 'center', nameU);
    drawM('github.com/jameshyojaelee/FigSmith', 960, 650 + 14 * (1 - domU), 34, COL.terraDark, 'center', domU);
    drawM('Open BioSuite · Open Science Infra', 960, 718 + 12 * (1 - suiteU), 25, COL.warmFog, 'center', suiteU);

    // Subtle crisp divider above static legal disclosures
    g.save();
    g.globalAlpha = suiteU;
    g.strokeStyle = '#2B2823';
    g.lineWidth = 1;
    g.beginPath(); g.moveTo(680, 840); g.lineTo(1240, 840); g.stroke();
    g.restore();

    // Static legal disclosures (f2440..2640, > 3.0 s readable hold)
    if (f >= 2440) {
      drawJ('Research use only.', 960, 904, 26, 500, COL.warmFog, 'center', 1);
      drawJ(
        'Third-party names identify their owners’ products. No affiliation or endorsement.',
        960,
        954,
        26,
        500,
        COL.warmFog,
        'center',
        1,
      );
    }
  }

  // =========================================================================
  // Master Frame Director (Pure Flat-Matte 2x Canvas2D, exact f0 === f2639 loop!)
  // =========================================================================
  function directFrame(f) {
    // Guarantees f0 === f2639 === pure solid #161513 warm espresso-graphite!
    let fade = f < 8 ? S(f, 0, 8) : 1.0;

    if (f === 0 || f === frames - 1) {
      g.fillStyle = COL.darkBg;
      g.fillRect(0, 0, W, H);
      return;
    }

    if (f < 348) {
      renderAct1(f);
    } else if (f < 360) {
      // Clean crisp architectural right-to-left shutter unveiling warm alabaster paper
      const su = S(f, 348, 360);
      const edgeX = W * (1 - su);
      renderAct1(348);
      g.save();
      g.beginPath(); g.rect(edgeX, 0, W - edgeX, H); g.clip();
      g.fillStyle = COL.paper;
      g.fillRect(edgeX, 0, W - edgeX, H);
      g.restore();
      if (su > 0.01 && su < 0.99) {
        g.fillStyle = COL.terraLight;
        g.fillRect(Math.round(edgeX) - 1, 0, 2.5, H);
      }
    } else if (f < 792) {
      renderAct2(f);
    } else if (f < 804) {
      // Clean crisp horizontal architectural shutter unveiling warm espresso-graphite
      const su = S(f, 792, 804);
      const edgeY = lerp(190, H, su);
      renderAct2(792);
      g.save();
      g.beginPath(); g.rect(0, 0, W, edgeY); g.clip();
      g.fillStyle = COL.darkBg;
      g.fillRect(0, 0, W, edgeY);
      g.restore();
      if (su > 0.01 && su < 0.99) {
        g.fillStyle = COL.terraDark;
        g.fillRect(0, Math.round(edgeY) - 1, W, 2.5);
      }
    } else if (f < 2136) {
      renderAct3(f);
    } else if (f < 2412) {
      renderAct4(f);
    } else {
      renderAct5(f);
      if (f >= 2616) {
        fade = 1 - S(f, 2616, 2640);
      }
    }

    if (fade < 0.999) {
      g.save();
      g.globalAlpha = clamp(1 - fade);
      g.fillStyle = COL.darkBg;
      g.fillRect(0, 0, W, H);
      g.restore();
    }
  }

  window.render = async (sequence) => {
    await initAssets();
    for (const n of sequence) {
      directFrame(n);
      dst.drawImage(c2d, 0, 0, W, H);
      const body = dst.getImageData(0, 0, W, H).data;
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
        <title>FigSmith Cinema V5 — Dynamic TCR / CAR-T Signaling</title><script type="module">
        try {
          console.log = msg => fetch('/log', { method: 'POST', body: msg });
          await (${studio.toString()})(${JSON.stringify({ fonts, W, H, FPS, frames, TCR_CROPS })});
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
          // Archive V5 in out/commercial/versions/ while preserving V1/V2/V3/V4 intact
          const verDir = join(out, 'versions');
          mkdirSync(verDir, { recursive: true });
          copyFileSync(join(scratch, movie), join(verDir, 'v5-44s-tcr-signaling-1080p60.mp4'));
          copyFileSync(join(scratch, webpOut), join(verDir, 'v5-44s-tcr-signaling.webp'));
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
      : '44s FigSmith V5 Dynamic TCR/CAR-T Signaling 1080p60 master + direct-RGB WebP + poster + versions archive ready!',
  );
} finally {
  encoder?.stdin.end();
  webpRawEncoder?.stdin.end();
  browser?.kill('SIGTERM');
  server.closeAllConnections?.();
  server.close();
}
