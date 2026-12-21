#!/usr/bin/env node
/**
 * FigSmith Cinema Commercial V4 — 44.000 s at 60 Hz (1920x1080, 2,640 frames, silent).
 * Pure 2x Supersampled Flat-Matte Canvas2D (3840x2160 -> 1920x1080).
 * Editorial Terracotta & Warm Stone palette + Icon C (Drafting Pen Nib + Bezier Arc).
 * Zero WebGL bloom, zero neon glow, zero glass reflections.
 *
 * 5-Act Editorial Choreography:
 *   Act I     (0.0–6.0 s,   f0..360)    Warm espresso-graphite hero, Icon C, matte bilayer + GPCR + B-DNA, poster f120, BioRender alternative hold
 *   Act II    (6.0–13.4 s,  f360..804)  Warm alabaster print precision: 6-figure grid, Flat <-> Studio 3D wipe, 16 presets + terracotta caliper + CVD + flat 3x loupe
 *   Act III-A (13.4–17.2 s, f804..1032) Sleek tactile "Bring your own AI subscription" beat + crisp architectural morph into Copilot
 *   Act III-B (17.2–24.6 s, f1032..1476) Warm matte studio Build Figure: pure-SVG matte Nature Reviews 3-panel LNP–CRISPR + terracotta hairline scan + 100 PASS
 *   Act III-C (24.6–35.6 s, f1476..2136) Warm matte Motion Studio: 4 zoomed vector beats + flat timeline + 1.5 px terracotta playhead
 *   Act IV    (35.6–40.2 s, f2136..2412) Your figure. Your file. (matte LNP–CRISPR plate) + Free. Local. Open source.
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

// Exact pure-SVG layer manifest for flagship 183x116 mm matte LNP-CRISPR template
// Each crop box [x0, y0, w, h] in mm encloses the group cleanly with generous margin and renders at 20 px/mm!
const LNP_LAYERS = [
  ['lnp_a_header',         'panel_a', ['a_title', 'a_subtitle'],            true,  true,  [0, 0, 183, 15]],
  ['lnp_comp_circ',        'panel_a', ['a_comp_circ', 'a_comp_circ_lbl'],   false, true,  [0, 8, 68, 44]],
  ['lnp_comp_cyto',        'panel_a', ['a_comp_cyto', 'a_comp_cyto_lbl'],   false, true,  [66, 8, 64, 44]],
  ['lnp_a_ann_escape',     'panel_a', ['a_ann_escape'],                     false, true,  [86, 18, 26, 14]],
  ['lnp_grp_nucleus',      'panel_a', ['grp_nucleus'],                      false, true,  [122, 8, 61, 44]],
  ['lnp_grp_iv_dose',      'panel_a', ['grp_iv_dose'],                      false, true,  [0, 12, 28, 34]],
  ['lnp_grp_lnp_circ',     'panel_a', ['grp_lnp_circ'],                     false, true,  [20, 12, 28, 34]],
  ['lnp_grp_liver',        'panel_a', ['grp_liver'],                        false, true,  [40, 12, 28, 34]],
  ['lnp_grp_membrane',     'panel_a', ['grp_membrane'],                     false, true,  [48, 8, 40, 46]],
  ['lnp_grp_endosome',     'panel_a', ['grp_endosome'],                     false, true,  [69, 12, 28, 34]],
  ['lnp_grp_mrna_escape',  'panel_a', ['grp_mrna_escape'],                  false, true,  [94, 12, 38, 34]],
  ['lnp_grp_base_editor',  'panel_a', ['grp_base_editor'],                  false, true,  [122, 12, 34, 34]],
  ['lnp_grp_bdna_target',  'panel_a', ['grp_bdna_target'],                  false, false, [147, 18, 36, 24]],
  ['lnp_grp_edit_locus',   'panel_a', ['grp_edit_locus'],                   false, true,  [148, 20, 34, 26]],
  ['lnp_conn_iv_lnp',      'panel_a', ['conn_iv_lnp'],                      false, false, [19, 25, 10, 10]],
  ['lnp_conn_lnp_liver',   'panel_a', ['conn_lnp_liver'],                   false, false, [39, 25, 10, 10]],
  ['lnp_conn_liver_endo',  'panel_a', ['conn_liver_endo'],                  false, false, [59, 25, 20, 10]],
  ['lnp_conn_endo_mrna',   'panel_a', ['conn_endo_mrna'],                   false, false, [88, 25, 22, 10]],
  ['lnp_conn_mrna_editor', 'panel_a', ['conn_mrna_editor'],                 false, false, [119, 25, 15, 10]],
  ['lnp_conn_editor_dna',  'panel_a', ['conn_editor_dna'],                  false, false, [144, 25, 10, 10]],
  ['lnp_panel_b_frame',    'panel_b', ['panel_b_frame'],                    true,  true,  [0, 54, 92, 62]],
  ['lnp_panel_b_curve',    'panel_b', ['panel_b_curve'],                    false, true,  [16, 64, 72, 40]],
  ['lnp_panel_b_points',   'panel_b', ['panel_b_points'],                   false, false, [16, 64, 72, 40]],
  ['lnp_panel_c_frame',    'panel_c', ['panel_c_frame'],                    true,  true,  [90, 54, 93, 62]],
  ['lnp_panel_c_offtarget','panel_c', ['panel_c_offtarget'],                false, false, [106, 66, 70, 36]],
  ['lnp_panel_c_alt',      'panel_c', ['panel_c_alt'],                      false, false, [106, 66, 70, 36]],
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

  // 2. UNCONDITIONAL fresh CLI audit, motion validation, pure-SVG export & layer slicing of flagship matte LNP-CRISPR template
  const lnpDoc = join(root, 'apps/web/public/templates/showcase_v2/lnp_crispr_in_vivo_3d_motion.figsmith');
  assert(existsSync(lnpDoc), 'Missing flagship template: ' + lnpDoc);

  const lnpDir = join(artDir, 'lnp_editorial_motion');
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

  // Slice clean per-layer pure SVGs preserving exact <defs>, clipPaths, and bundled Arimo + STIX fonts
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

  // Act III-B `search_icons` 6 Editorial Scientific CC0-1.0 icon thumbnails matching the matte LNP-CRISPR template
  expose('si0.svg', join(root, 'corpus/editorial_scientific/batch_11/fs_ed_syringe_iv.svg'));
  expose('si1.svg', join(root, 'corpus/editorial_scientific/batch_04/fs_ed_lnp_cutaway.svg'));
  expose('si2.svg', join(root, 'corpus/editorial_scientific/batch_10/fs_ed_liver_organ.svg'));
  expose('si3.svg', join(root, 'corpus/editorial_scientific/batch_08/fs_ed_early_endosome.svg'));
  expose('si4.svg', join(root, 'corpus/editorial_scientific/batch_01/fs_ed_mrna_transcript.svg'));
  expose('si5.svg', join(root, 'corpus/editorial_scientific/batch_01/fs_ed_base_editor.svg'));
}

// ---------------------------------------------------------------------------
// Headless Chrome Pure 2x Supersampled Flat-Matte Canvas2D Engine (ZERO WebGL/Bloom!)
// ---------------------------------------------------------------------------
async function studio({ fonts, W, H, FPS, frames, LNP_CROPS }) {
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
  function setFont(ctx, family, weight, size) {
    ctx.font = `${weight} ${size}px "${family}"`;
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
      'lnp_full.svg',
      ...Object.keys(LNP_CROPS).map((k) => `${k}.svg`),
      'ed_mito.svg', 'st_mito.svg', 'ed_plate.svg', 'st_plate.svg', 'ed_pipette.svg', 'st_pipette.svg',
      'gpcr.svg', 'gpcr_dark.svg',
      'si0.svg', 'si1.svg', 'si2.svg', 'si3.svg', 'si4.svg', 'si5.svg',
    ];
    await Promise.all(list.map(async (k) => { IM[k] = await loadImg(k); }));
  }

  // Draw one sliced LNP-CRISPR pure-SVG layer in exact mm coordinates
  function drawLnpLayer(key, opts = {}) {
    const {
      alpha = 1, dxMm = 0, dyMm = 0, scale = 1, scaleX = null, scaleY = null, pivotMm = null,
      clipRectMm = null,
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
      drawM('51 templates', 1800, 170 + 20 * (1 - enter), 30, COL.subLight, 'right', enter);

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
  // ACT III-B (f1032..1476, 17.2–24.6 s): Build Matte 3-Panel LNP-CRISPR Figure
  // Stationary `✓ 100 PASS · 0 errors` hold from 23.3–24.6 s (f1398..1476)
  // =========================================================================
  const buildRows = [
    { label: 'search_icons',         start: 1164, end: 1194 },
    { label: 'create_journal_plate', start: 1194, end: 1222 },
    { label: 'place_icon ×6',        start: 1222, end: 1274 },
    { label: 'add_bio_primitive ×2', start: 1274, end: 1314 },
    { label: 'add_data_panels',      start: 1314, end: 1350 },
    { label: 'run_reviewer_audit',   start: 1350, end: 1398 },
  ];

  const motionRows = [
    { label: 'configure_motion',     start: 1548, end: 1563 },
    { label: 'add_motion_beat ×4',   start: 1563, end: 1578 },
    { label: 'animate_nodes',        start: 1578, end: 1593 },
    { label: 'validate_motion',      start: 1593, end: 1608 },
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
    drawM('Nature 2-col · 183 × 116 mm', 1792, 198, 19, COL.warmFog, 'right', 1);
    drawM('Editorial Scientific · Zero-attribution CC0-1.0', 1792, 229, 16.5, COL.mutedDark, 'right', 1);

    // Waiting prompt state (f < 1164)
    if (f < 1164) {
      const waitU = arr(f, 1028, 14);
      g.save();
      g.globalAlpha *= waitU;
      g.strokeStyle = '#332F2A';
      g.lineWidth = 1.4;
      g.setLineDash([7, 7]);
      g.beginPath(); g.roundRect(819, 254, 890, 564, 10); g.stroke();
      g.setLineDash([]);
      g.restore();
      drawM('Ready · 183 × 116 mm Nature 2-col plate', 1264, 526, 22, COL.warmFog, 'center', waitU);
      drawM('Waiting for Claude Code MCP tool calls...', 1264, 562, 18, COL.mutedDark, 'center', waitU);
      g.restore();
      return;
    }

    // Phase B1 (f1164..1193): `search_icons` 6 Editorial Scientific CC0 icon cards
    if (f >= 1164 && f < 1194) {
      const labels = ['IV dose', 'LNP cutaway', 'Liver', 'Endosome', 'Editor mRNA', 'Base editor'];
      for (let i = 0; i < 6; i++) {
        const thU = arr(f, 1166 + i * 3, 10);
        if (thU <= 0.001) continue;
        const cx = 824 + i * 176, cy = 516;
        const sc = lerp(0.90, 1.0, thU);
        g.save();
        g.globalAlpha *= thU;
        g.translate(cx, cy);
        g.scale(sc, sc);
        g.shadowColor = 'rgba(0, 0, 0, 0.24)';
        g.shadowBlur = 14;
        g.shadowOffsetY = 5;
        g.fillStyle = COL.sheet;
        g.beginPath(); g.roundRect(-64, -64, 128, 128, 10); g.fill();
        g.shadowColor = 'transparent';
        g.strokeStyle = COL.lightRule;
        g.lineWidth = 1.5;
        g.stroke();
        drawContain(IM[`si${i}.svg`], -52, -52, 104, 104, 4);
        g.restore();
        drawM(labels[i], cx, cy + 90, 14.5, COL.warmFog, 'center', thU);
      }
      drawM('6 zero-attribution Editorial CC0 assets matched (CC0-1.0)', 1264, 672, 19, COL.ivory, 'center', arr(f, 1168, 10));
      g.restore();
      return;
    }

    // Phase B2+ (f >= 1194): Progressive Pure-SVG assembly of matte Nature Reviews 3-panel LNP-CRISPR plate
    const sheetSnap = arr(f, 1194, 12);
    const sx = 819, sy = 254, sw = 890, sh = 564;
    const pxPerMm = sw / 183;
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

    // Enter exact mm artboard space (0..183 x 0..116 mm)
    g.save();
    g.translate(sx, sy);
    g.scale(pxPerMm, pxPerMm);

    // 1. Frames & compartments (create_journal_plate, f >= 1194)
    const frU = arr(f, 1194, 12);
    drawLnpLayer('lnp_a_header', { alpha: frU });
    drawLnpLayer('lnp_comp_circ', { alpha: arr(f, 1198, 10) });
    drawLnpLayer('lnp_comp_cyto', { alpha: arr(f, 1202, 10) });
    drawLnpLayer('lnp_grp_nucleus', { alpha: arr(f, 1206, 10) });
    drawLnpLayer('lnp_panel_b_frame', { alpha: arr(f, 1208, 10) });
    drawLnpLayer('lnp_panel_c_frame', { alpha: arr(f, 1211, 10) });

    // 2. 6 Editorial Biological Actors (place_icon x6, f1222..1274) with crisp 1 px terracotta/charcoal brackets
    const actors = [
      { key: 'lnp_grp_iv_dose',     t0: 1222, box: [6.0, 19.0, 16.0, 21.8], pivot: [14.0, 29.5] },
      { key: 'lnp_grp_lnp_circ',    t0: 1229, box: [26.0, 19.0, 16.0, 21.8], pivot: [34.0, 29.5] },
      { key: 'lnp_grp_liver',       t0: 1236, box: [46.0, 19.0, 16.0, 21.8], pivot: [54.0, 29.5] },
      { key: 'lnp_grp_endosome',    t0: 1243, box: [75.0, 19.0, 16.0, 21.8], pivot: [83.0, 29.5] },
      { key: 'lnp_grp_mrna_escape', t0: 1250, box: [105.5, 19.0, 17.0, 21.8], pivot: [114.0, 29.5] },
      { key: 'lnp_grp_base_editor', t0: 1257, box: [130.5, 19.0, 16.0, 21.8], pivot: [138.5, 29.5] },
    ];
    for (const a of actors) {
      if (f < a.t0) continue;
      const dt = f - a.t0;
      const ia = clamp((dt + 2) / 5);
      let isc = 1.0;
      if (dt < 8) isc = lerp(0.90, 1.03, S(f, a.t0, a.t0 + 8));
      else if (dt < 14) isc = lerp(1.03, 1.0, S(f, a.t0 + 8, a.t0 + 14));
      drawLnpLayer(a.key, { alpha: ia, scale: isc, pivotMm: a.pivot });

      if (dt < 18) {
        const ba = 1 - clamp((dt - 7) / 11);
        drawMmBrackets(a.box[0], a.box[1], a.box[2], a.box[3], ba * 0.92, pxPerMm);
      }
    }

    // 3. Parametric Primitives (add_bio_primitive x2, f1274..1314): Phospholipid Bilayer + B-DNA + Edit Locus + 6 Connectors
    if (f >= 1274) {
      const memU = S(f, 1274, 1292);
      drawLnpLayer('lnp_grp_membrane', {
        alpha: clamp(memU * 1.4),
        clipRectMm: [48, 8, 40, lerp(4, 46, memU)],
      });
      if (f < 1296) {
        drawMmBrackets(63.2, 12.2, 8.6, 38.6, 1 - S(f, 1286, 1296), pxPerMm);
      }
    }
    if (f >= 1282) {
      const dnaU = S(f, 1282, 1300);
      drawLnpLayer('lnp_grp_bdna_target', {
        alpha: clamp(dnaU * 1.4),
        clipRectMm: [148, 18, lerp(2, 34, dnaU), 24],
      });
      if (f < 1304) {
        drawMmBrackets(151.0, 24.5, 25.5, 10.5, 1 - S(f, 1294, 1304), pxPerMm);
      }
    }
    if (f >= 1294) {
      const locU = arr(f, 1294, 12);
      drawLnpLayer('lnp_grp_edit_locus', {
        alpha: locU,
        scale: lerp(0.88, 1.0, locU),
        pivotMm: [164.3, 32.0],
      });
      drawLnpLayer('lnp_a_ann_escape', { alpha: arr(f, 1290, 10) });
    }

    // 6 Connectors sweeping left-to-right (f1280..1312)
    const conns = [
      ['lnp_conn_iv_lnp',      21.2, 26.8, 1280],
      ['lnp_conn_lnp_liver',   41.2, 46.8, 1284],
      ['lnp_conn_liver_endo',  61.2, 75.8, 1288],
      ['lnp_conn_endo_mrna',   90.2, 106.8, 1292],
      ['lnp_conn_mrna_editor', 121.2, 131.3, 1296],
      ['lnp_conn_editor_dna',  145.7, 151.5, 1300],
    ];
    for (const [ck, x1, x2, ct0] of conns) {
      if (f < ct0) continue;
      const cu = S(f, ct0, ct0 + 10);
      drawLnpLayer(ck, { clipRectMm: [x1 - 0.5, 25, lerp(0, x2 - x1 + 1.0, cu), 10] });
    }

    // 4. Panels b & c Data Layers (add_data_panels, f1314..1350)
    if (f >= 1314) {
      const curU = S(f, 1314, 1334);
      drawLnpLayer('lnp_panel_b_curve', { clipRectMm: [18, 64, lerp(0, 68, curU), 40] });
      const ptU = S(f, 1318, 1338);
      drawLnpLayer('lnp_panel_b_points', { clipRectMm: [18, 64, lerp(0, 68, ptU), 40] });

      const offU = S(f, 1320, 1340);
      drawLnpLayer('lnp_panel_c_offtarget', { scaleX: 1, scaleY: offU, pivotMm: [140.0, 98.0] });

      const altU = S(f, 1326, 1346);
      drawLnpLayer('lnp_panel_c_alt', { scaleX: 1, scaleY: altU, pivotMm: [140.0, 98.0] });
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
      // Subtle flat 12 px trailing tint band (matte, zero bloom)
      g.fillStyle = 'rgba(200, 90, 58, 0.08)';
      g.fillRect(sx, scanY - 12, sw, 12);
      // Razor-sharp 1.5 px solid terracotta hairline
      g.strokeStyle = COL.terraLight;
      g.lineWidth = 1.6;
      g.beginPath(); g.moveTo(sx, scanY); g.lineTo(sx + sw, scanY); g.stroke();
      g.restore();
    }

    g.restore(); // exit sheet scale/translate

    // Bottom preflight caption & stationary hold (23.3–24.6 s = f1398..1476): `✓ 100 PASS · 0 errors` in calm matte sage!
    if (f >= 1350) {
      drawM('Reviewer #2 · SVG preflight', 819, 858, 22, COL.warmFog, 'left', arr(f, 1350, 8));
    }
    if (f >= 1398) {
      const passU = arr(f, 1398, 8);
      const py = 930 + 8 * (1 - passU);
      g.save();
      g.globalAlpha *= passU;
      drawCheckPath(g, 837, py - 15, 34, COL.sageDark, 5.2);
      g.restore();
      drawJ('100 PASS · 0 errors', 872, py, 46, 700, COL.sageDark, 'left', passU);
    }

    g.restore();
  }

  // =========================================================================
  // ACT III-C (f1476..2136, 24.6–35.6 s — 11.0 s WARM MATTE MOTION STUDIO)
  // 4 Crisp Zoomed Motion Beats (26.8–35.6 s = f1608..2136)
  // =========================================================================
  function getMotionCamera(f) {
    if (f < 1608) return { x: 91.5, y: 58.0, z: 1.00 };
    // Beat 1 (f1608..1728, 26.8–28.8 s): Panel a left (`Circulation & liver uptake`, CAM 2.22x)
    if (f < 1728) {
      const u = smoother(iv(f, 1608, 1636));
      return {
        x: lerp(91.5, 55.0, u),
        y: lerp(58.0, 27.6, u),
        z: lerp(1.00, 2.22, u),
      };
    }
    // Beat 2 (f1728..1854, 28.8–30.9 s): `Plasma membrane` & `Hepatocyte cytoplasm` (CAM 2.24x)
    if (f < 1854) {
      const u = smoother(iv(f, 1728, 1758));
      return {
        x: lerp(55.0, 92.5, u),
        y: lerp(27.6, 28.2, u),
        z: lerp(2.22, 2.24, u),
      };
    }
    // Beat 3 (f1854..1980, 30.9–33.0 s): `Nucleus` (`Base editor` + `B-DNA` + `A·T → G·C`, CAM 2.42x)
    if (f < 1980) {
      const u = smoother(iv(f, 1854, 1884));
      return {
        x: lerp(92.5, 148.5, u),
        y: lerp(28.2, 28.2, u),
        z: lerp(2.24, 2.42, u),
      };
    }
    // Beat 4 (f1980..2136, 33.0–35.6 s): Panels b & c (CAM 1.66x -> smooth pull back to 1.00x)
    if (f < 2086) {
      const u = smoother(iv(f, 1980, 2018));
      return {
        x: lerp(148.5, 91.5, u),
        y: lerp(28.2, 88.0, u),
        z: lerp(2.42, 1.66, u),
      };
    }
    const uOut = smoother(iv(f, 2086, 2122));
    return {
      x: 91.5,
      y: lerp(88.0, 58.0, uOut),
      z: lerp(1.66, 1.00, uOut),
    };
  }

  function renderAct3CMotion(f) {
    drawStudioChrome(f, 1, false);

    // Fade out Build tool rows cleanly (f1476..1488), animate 4 Motion MCP rows (f1548..1608)
    const fadeOld = 1 - S(f, 1476, 1488);
    if (fadeOld > 0.005) drawToolRows(f, buildRows, fadeOld);
    drawToolRows(f, motionRows, 1);

    // Clean flat summary card (f >= 1608): `✓ Motion valid · 4 beats · 16.0 s · 60 fps · Local · 4 zero-AI recipes`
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
      drawM('4 zero-AI recipes · Zero cloud upload', 128, 850, 16.5, COL.warmFog, 'left', cardU);
    }

    const dockU = S(f, 1548, 1574);
    const isPlaying = f >= 1608;
    const playU = isPlaying ? iv(f, 1608, 2122) : 0;

    const beatsInfo = [
      { num: '01 / 04', title: 'IV LNP delivery to liver',           start: 1608, end: 1728 },
      { num: '02 / 04', title: 'Membrane entry & endosomal escape',  start: 1728, end: 1854 },
      { num: '03 / 04', title: 'Nuclear A·T → G·C base editing',     start: 1854, end: 1980 },
      { num: '04 / 04', title: 'Dose efficacy & safety profile',     start: 1980, end: 2136 },
    ];
    let beatIdx = 0;
    if (f >= 1980) beatIdx = 3;
    else if (f >= 1854) beatIdx = 2;
    else if (f >= 1728) beatIdx = 1;

    const cam = getMotionCamera(f);

    // Right Studio Well header
    drawM('Motion Studio · Animate Figure', 736, 198, 22, COL.ivory, 'left', 1);
    drawM('127.0.0.1:47861/mcp · 4 motion tools', 736, 228, 17.5, COL.terraDark, 'left', 1);

    if (dockU > 0.01) {
      const curSec = playU * 16.0;
      const tc = `00:${String(Math.floor(curSec)).padStart(2, '0')}.${Math.floor((curSec % 1) * 10)} / 00:16.0`;
      drawM(tc, 1792, 198, 20, isPlaying ? COL.ivory : COL.warmFog, 'right', dockU);
      drawM('16:9 · 1080p60 · Editorial', 1792, 228, 16.5, COL.mutedDark, 'right', dockU);
    } else {
      drawM('Nature 2-col · 183 × 116 mm', 1792, 198, 19, COL.warmFog, 'right', 1);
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
    const basePxPerMm = 362 / 116;

    const startCx = 819 + 445, startCy = 254 + 282, startPxMm = 890 / 183;
    const curCx = lerp(startCx, vcx, dockU);
    const curCy = lerp(startCy, vcy, dockU);
    const effPxMm = lerp(startPxMm, basePxPerMm * cam.z, dockU);
    const effCamX = lerp(91.5, cam.x, dockU);
    const effCamY = lerp(58.0, cam.y, dockU);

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

    // Apply live camera transform into mm space (0..183 x 0..116 mm)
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
    g.fillRect(0, 0, 183, 116);
    g.restore();

    const playIntro = arr(f, 1608, 12);
    const dimBase = isPlaying ? lerp(1.0, 0.25, playIntro) : 1.0;

    const b1On = isPlaying ? (1 - S(f, 1728, 1748)) : 1;
    const b2On = isPlaying ? (S(f, 1728, 1748) * (1 - S(f, 1854, 1874))) : 1;
    const b3On = isPlaying ? (S(f, 1854, 1874) * (1 - S(f, 1980, 2000))) : 1;
    const b4On = isPlaying ? S(f, 1980, 2000) : 1;
    const finalAll = isPlaying ? S(f, 2086, 2118) : 0;

    const alphaB1 = isPlaying ? Math.max(lerp(dimBase, 1.0, b1On), lerp(dimBase, 0.42, b2On), finalAll) : 1.0;
    const alphaB2 = isPlaying ? Math.max(lerp(dimBase, 1.0, b2On), lerp(dimBase, 0.42, b3On), finalAll) : 1.0;
    const alphaB3 = isPlaying ? Math.max(lerp(dimBase, 1.0, b3On), finalAll) : 1.0;
    const alphaB4 = isPlaying ? Math.max(lerp(dimBase, 1.0, b4On), finalAll) : 1.0;

    // Header & Compartment Frames
    drawLnpLayer('lnp_a_header', { alpha: isPlaying ? Math.max(0.76, finalAll) : 1.0 });
    drawLnpLayer('lnp_comp_circ', { alpha: alphaB1 });
    drawLnpLayer('lnp_comp_cyto', { alpha: alphaB2 });
    drawLnpLayer('lnp_grp_nucleus', { alpha: alphaB3 });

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

    // --- BEAT 1 (f1608..1728): IV dose -> LNP glides smoothly to Liver ---
    const ivPop = isPlaying ? arr(f, 1616, 18) : 1;
    drawLnpLayer('lnp_grp_iv_dose', {
      alpha: alphaB1 * (isPlaying ? clamp(ivPop * 1.4) : 1),
      dxMm: isPlaying ? lerp(-4.5, 0, ivPop) : 0,
      scale: isPlaying ? lerp(0.88, 1.0, ivPop) : 1,
      pivotMm: [14.0, 29.5],
    });

    const cIvU = isPlaying ? S(f, 1630, 1648) : 1;
    if (cIvU > 0.01) {
      drawLnpLayer('lnp_conn_iv_lnp', { alpha: alphaB1, clipRectMm: [21.0, 25, lerp(0, 6.2, cIvU), 10] });
    }

    // LNP glides smoothly (f1640..1680) framed by a crisp surgical 1.5 px hairline terracotta focus ring!
    const lnpU = isPlaying ? S(f, 1640, 1680) : 1;
    const lnpDx = isPlaying ? lerp(-5.5, 0, lnpU) + Math.sin(lnpU * Math.PI) * 1.6 : 0;
    const lnpSc = isPlaying ? lerp(0.88, 1.0, arr(f, 1640, 16)) + Math.sin(lnpU * Math.PI) * 0.045 : 1;
    if (isPlaying && f >= 1640 && f < 1718) {
      const rOp = Math.sin(clamp((f - 1640) / 76) * Math.PI) * 0.88;
      const hx = 34.0 + lnpDx, hy = 27.6;
      drawMmFocusRing(hx, hy, 8.6 + Math.sin(lnpU * Math.PI) * 1.1, COL.terraLight, rOp, false);
    }
    drawLnpLayer('lnp_grp_lnp_circ', {
      alpha: alphaB1 * (isPlaying ? clamp(arr(f, 1640, 10)) : 1),
      dxMm: lnpDx,
      scale: lnpSc,
      pivotMm: [34.0, 29.5],
    });

    const cLnpU = isPlaying ? S(f, 1656, 1676) : 1;
    if (cLnpU > 0.01) {
      drawLnpLayer('lnp_conn_lnp_liver', { alpha: alphaB1, clipRectMm: [41.0, 25, lerp(0, 6.2, cLnpU), 10] });
    }

    const livU = isPlaying ? arr(f, 1658, 22) : 1;
    const livPulse = isPlaying && f >= 1666 && f < 1718 ? 1 + Math.sin(iv(f, 1666, 1718) * Math.PI) * 0.05 : 1;
    drawLnpLayer('lnp_grp_liver', {
      alpha: alphaB1 * (isPlaying ? lerp(0.32, 1.0, livU) : 1),
      scale: livPulse,
      pivotMm: [54.0, 29.5],
    });

    // --- BEAT 2 (f1728..1854): Membrane entry -> Endosome surgical focus ring -> Escape -> Editor mRNA ---
    drawLnpLayer('lnp_grp_membrane', { alpha: alphaB2 });

    const cLivEndoU = isPlaying ? S(f, 1742, 1768) : 1;
    drawLnpLayer('lnp_conn_liver_endo', {
      alpha: alphaB2,
      clipRectMm: [61.0, 25, lerp(0, 15.2, isPlaying ? (f >= 1742 ? cLivEndoU : 0) : 1), 10],
    });

    // Endosome crisp surgical 1.5 px hairline terracotta vector focus ring (ZERO hazy green glow!)
    const endoPulseU = isPlaying && f >= 1762 && f < 1816 ? iv(f, 1762, 1816) : 0;
    const endoSc = endoPulseU > 0 ? 1 + Math.sin(endoPulseU * Math.PI) * 0.065 : 1;
    if (endoPulseU > 0.01 && endoPulseU < 0.99) {
      const er = lerp(7.4, 11.4, A(endoPulseU));
      drawMmFocusRing(83.0, 28.0, er, COL.terraLight, (1 - endoPulseU) * 0.92, false);
      drawMmFocusRing(83.0, 28.0, 7.6, COL.terraLight, Math.sin(endoPulseU * Math.PI) * 0.55, true);
    }
    drawLnpLayer('lnp_grp_endosome', {
      alpha: alphaB2,
      scale: endoSc,
      pivotMm: [83.0, 28.0],
    });

    drawLnpLayer('lnp_a_ann_escape', { alpha: alphaB2 * (isPlaying ? arr(f, 1780, 12) : 1) });
    const cEndoMrnaU = isPlaying ? S(f, 1780, 1808) : 1;
    drawLnpLayer('lnp_conn_endo_mrna', {
      alpha: alphaB2,
      clipRectMm: [90.0, 25, lerp(0, 17.2, isPlaying ? (f >= 1780 ? cEndoMrnaU : 0) : 1), 10],
    });

    const mrnaU = isPlaying ? arr(f, 1796, 28) : 1;
    drawLnpLayer('lnp_grp_mrna_escape', {
      alpha: alphaB2 * (isPlaying ? (f >= 1794 ? clamp(mrnaU * 1.4) : 0.25) : 1),
      dxMm: isPlaying && f >= 1794 ? lerp(-6.5, 0, mrnaU) : 0,
      scale: isPlaying && f >= 1794 ? lerp(0.88, 1.0, mrnaU) : 1,
      pivotMm: [114.0, 29.5],
    });

    // --- BEAT 3 (f1854..1980): Nuclear Base Editor -> B-DNA -> Crisp Surgical Hairline Vector Focus Rings! ---
    const cMrnaEdU = isPlaying ? S(f, 1860, 1880) : 1;
    drawLnpLayer('lnp_conn_mrna_editor', {
      alpha: alphaB3,
      clipRectMm: [121.0, 25, lerp(0, 10.6, isPlaying ? (f >= 1860 ? cMrnaEdU : 0) : 1), 10],
    });

    const edU = isPlaying ? S(f, 1872, 1902) : 1;
    drawLnpLayer('lnp_grp_base_editor', {
      alpha: alphaB3,
      dxMm: isPlaying && f >= 1872 ? lerp(-5.5, 0, edU) : 0,
      scale: isPlaying && f >= 1872 ? lerp(0.90, 1.0, edU) : 1,
      pivotMm: [138.5, 29.5],
    });

    const cEdDnaU = isPlaying ? S(f, 1888, 1904) : 1;
    drawLnpLayer('lnp_conn_editor_dna', {
      alpha: alphaB3,
      clipRectMm: [145.5, 25, lerp(0, 6.4, isPlaying ? (f >= 1888 ? cEdDnaU : 0) : 1), 10],
    });

    drawLnpLayer('lnp_grp_bdna_target', { alpha: alphaB3 });

    // Surgical 1.5 px hairline sage & terracotta vector focus rings on A·T -> G·C locus (ZERO radial glow/bloom!)
    const editActive = isPlaying && f >= 1898 && f < 1980;
    if (editActive) {
      const ex = 164.3, ey = 29.75;
      // Steady surgical inner ring + crisp expanding outer hairline ring
      drawMmFocusRing(ex, ey, 5.2, COL.sageLight, 0.85, false);
      for (const [phaseOff, col] of [[0, COL.sageLight], [0.5, COL.terraLight]]) {
        const ru = ((f - 1898) / 42 + phaseOff) % 1;
        const rr = lerp(5.2, 11.4, A(ru));
        const ra = (1 - ru) * (1 - ru) * 0.88;
        drawMmFocusRing(ex, ey, rr, col, ra, false);
      }
    }
    const locPop = isPlaying && f >= 1898 && f < 1926 ? 1 + Math.sin(iv(f, 1898, 1926) * Math.PI) * 0.055 : 1;
    drawLnpLayer('lnp_grp_edit_locus', {
      alpha: alphaB3,
      scale: locPop,
      pivotMm: [164.3, 32.0],
    });

    // --- BEAT 4 (f1980..2136): Panels b & c Live Data Reveal ---
    drawLnpLayer('lnp_panel_b_frame', { alpha: alphaB4 });
    drawLnpLayer('lnp_panel_c_frame', { alpha: alphaB4 });

    const bCurveU = isPlaying ? (f >= 2008 ? S(f, 2008, 2064) : 0) : 1;
    if (bCurveU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_b_curve', {
        alpha: alphaB4,
        clipRectMm: [18, 64, lerp(0, 68, isPlaying ? bCurveU : 1), 40],
      });
    }
    const bPtsU = isPlaying ? (f >= 2014 ? S(f, 2014, 2068) : 0) : 1;
    if (bPtsU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_b_points', {
        alpha: alphaB4,
        clipRectMm: [18, 64, lerp(0, 68, isPlaying ? bPtsU : 1), 40],
      });
    }

    // Proportional baseline-rising Panel c bars anchored strictly at y = 98.0 mm!
    const cOffU = isPlaying ? (f >= 2018 ? S(f, 2018, 2060) : 0) : 1;
    if (cOffU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_c_offtarget', {
        alpha: alphaB4,
        scaleX: 1,
        scaleY: isPlaying ? cOffU : 1,
        pivotMm: [140.0, 98.0],
      });
    }
    const cAltU = isPlaying ? (f >= 2030 ? S(f, 2030, 2074) : 0) : 1;
    if (cAltU > 0.005 || !isPlaying) {
      drawLnpLayer('lnp_panel_c_alt', {
        alpha: alphaB4,
        scaleX: 1,
        scaleY: isPlaying ? cAltU : 1,
        pivotMm: [140.0, 98.0],
      });
    }

    // Tiny crisp matte terracotta tracking dot along active connectors & curve leading edge (ZERO glow!)
    const drawMmDot = (mmX, mmY, a) => {
      if (a <= 0.02) return;
      const sxPin = curCx + (mmX - effCamX) * effPxMm;
      const syPin = curCy + (mmY - effCamY) * effPxMm;
      g.save();
      g.setTransform(2, 0, 0, 2, 0, 0);
      drawMattePin(sxPin, syPin, COL.terraLight, COL.sheet, 4.0, a);
      g.restore();
    };
    if (isPlaying) {
      if (f >= 1630 && f < 1648) drawMmDot(lerp(21.5, 26.5, cIvU), 29.75, Math.sin(cIvU * Math.PI));
      if (f >= 1656 && f < 1676) drawMmDot(lerp(41.5, 46.5, cLnpU), 29.75, Math.sin(cLnpU * Math.PI));
      if (f >= 1742 && f < 1768) drawMmDot(lerp(61.5, 75.5, cLivEndoU), 29.75, Math.sin(cLivEndoU * Math.PI));
      if (f >= 1780 && f < 1808) drawMmDot(lerp(90.5, 106.5, cEndoMrnaU), 29.75, Math.sin(cEndoMrnaU * Math.PI));
      if (f >= 1860 && f < 1880) drawMmDot(lerp(121.5, 131.0, cMrnaEdU), 29.75, Math.sin(cMrnaEdU * Math.PI));
      if (f >= 1888 && f < 1904) drawMmDot(lerp(146.0, 151.1, cEdDnaU), 29.75, Math.sin(cEdDnaU * Math.PI));
      if (f >= 2010 && f < 2060) {
        // Sample the exact SVG polyline of `panel_b_curve` so the tracking dot rides dead-center on the blue curve!
        const bCurveYs = [
          98.000, 96.161, 93.161, 90.006, 87.077, 84.504, 82.300,
          80.433, 78.856, 77.523, 76.390, 75.423, 74.594, 73.877,
          73.255, 72.711, 72.234, 71.812, 71.439, 71.105, 70.807,
        ];
        const cxMm = 18 + 68 * bCurveU;
        if (cxMm >= 21.0 && cxMm <= 82.0) {
          const idxF = (cxMm - 21.0) / 3.05;
          const i0 = Math.min(bCurveYs.length - 2, Math.max(0, Math.floor(idxF)));
          const cyMm = lerp(bCurveYs[i0], bCurveYs[i0 + 1], idxF - i0);
          const edgeFade = clamp((cxMm - 21.0) / 4.0) * clamp((82.0 - cxMm) / 4.0);
          drawMmDot(cxMm, cyMm, edgeFade * 0.95);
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

      // Right-aligned live Camera Zoom pill (`CAM 2.24×`)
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
        drawM('Reviewer #2 · SVG preflight', 819, 858, 22, COL.warmFog, 'left', fadeOld);
        g.save();
        g.globalAlpha = fadeOld;
        drawCheckPath(g, 837, 915, 34, COL.sageDark, 5.2);
        g.restore();
        drawJ('100 PASS · 0 errors', 872, 930, 46, 700, COL.sageDark, 'left', fadeOld);
      } else {
        const hintA = arr(f, 1490, 12) * (1 - S(f, 1540, 1552));
        drawM('189 verified Editorial nodes & 3 panels ready to animate', 1264, 886, 21, COL.warmFog, 'center', hintA);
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
        'LNP & Bilayer',
        'Endosome & mRNA',
        'Base Editor & DNA',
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
          [0.0, 4.0, '01 Delivery'],
          [4.0, 8.2, '02 Escape'],
          [8.2, 12.0, '03 Base Edit'],
          [12.0, 16.0, '04 Readouts'],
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

      // Lanes 1–4 populated by `animate_nodes` (f >= 1578): muted matte terracotta / slate-cobalt / warm-stone clips!
      if (f >= 1578) {
        const nodeClips = [
          [1, 0.2, 3.9,  'IV → LNP → Liver',        0, 'cobalt'],
          [1, 4.1, 6.4,  'Bilayer',                 1, 'cobalt'],
          [2, 4.4, 8.1,  'Endosome → mRNA',         1, 'stone'],
          [3, 8.3, 11.9, 'Editor · B-DNA · A→G',    2, 'terra'],
          [4, 12.1, 15.8,'Dose curve · Safety',     3, 'ochre'],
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
      drawDraftingGuide(920, 198, 926, 626, u * 0.85);

      // Matte Nature Reviews 183 x 116 mm LNP-CRISPR plate (`840 x 532 px` at `x=964, y=246`)
      const cw = 840, ch = 532, cx = 964, cy = 246;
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
      g.drawImage(IM['lnp_full.svg'], -cw * 0.5, -ch * 0.5, cw, ch);
      g.restore();
      g.strokeStyle = '#38342E';
      g.lineWidth = 1.4;
      g.beginPath(); g.roundRect(-cw * 0.5, -ch * 0.5, cw, ch, 8); g.stroke();
      g.restore();

      // 6 crisp registration hairlines + calm sage checkmarks beneath the plate
      const iconCentersMm = [14.0, 34.0, 54.0, 83.0, 114.0, 138.5];
      iconCentersMm.forEach((mx, i) => {
        const tu = arr(f, 2148 + 5 * i, 12);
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
      const c1 = '6 zero-attribution Editorial CC0 credits · ';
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
  // Crisp Icon C + bold FigSmith + openscienceinfra.com + legal disclosures -> exact loop fade to #161513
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
    drawM('openscienceinfra.com', 960, 650 + 14 * (1 - domU), 34, COL.terraDark, 'center', domU);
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
        <title>FigSmith Cinema V4 — Editorial Terracotta</title><script type="module">
        try {
          console.log = msg => fetch('/log', { method: 'POST', body: msg });
          await (${studio.toString()})(${JSON.stringify({ fonts, W, H, FPS, frames, LNP_CROPS })});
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
          // Archive V4 in out/commercial/versions/ while preserving V1/V2/V3 intact
          const verDir = join(out, 'versions');
          mkdirSync(verDir, { recursive: true });
          copyFileSync(join(scratch, movie), join(verDir, 'v4-44s-terracotta-editorial-1080p60.mp4'));
          copyFileSync(join(scratch, webpOut), join(verDir, 'v4-44s-terracotta-editorial.webp'));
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
      : '44s FigSmith V4 Terracotta Editorial 1080p60 master + direct-RGB WebP + poster + versions archive ready!',
  );
} finally {
  encoder?.stdin.end();
  webpRawEncoder?.stdin.end();
  browser?.kill('SIGTERM');
  server.closeAllConnections?.();
  server.close();
}
