/* ============================================================================
   FigSmith Guide Book: grounded structured content
   All counts, presets, rules, tools, and validation metrics are drawn directly
   from README.md, crates/figsmith-core/src/schema.rs, crates/figsmith-cli,
   docs/AGENT_INTEGRATION.md, and docs/public_validation_metrics.json.
   Exposes window.FIGSMITH_GUIDE.data.
   ============================================================================ */
(function () {
  'use strict';

  var NS = (window.FIGSMITH_GUIDE = window.FIGSMITH_GUIDE || {});

  /* Inline SVG poster fallback (accurate v0.4 counts; never uses legacy posters) */
  function makePosterSvg(title, subtitle, accentHex) {
    var accent = accentHex || '#de7454';
    // The text goes into SVG markup, so a raw & would make the image fail to load.
    title = title.replace(/&/g, '&amp;').replace(/</g, '&lt;');
    subtitle = subtitle.replace(/&/g, '&amp;').replace(/</g, '&lt;');
    var svg =
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540">' +
      '<defs>' +
      '<pattern id="g" width="40" height="40" patternUnits="userSpaceOnUse">' +
      '<path d="M 40 0 L 0 0 0 40" fill="none" stroke="rgba(244,241,234,0.06)" stroke-width="1"/>' +
      '</pattern>' +
      '</defs>' +
      '<rect width="960" height="540" fill="#141311"/>' +
      '<rect width="960" height="540" fill="url(#g)"/>' +
      '<rect x="48" y="48" width="864" height="444" rx="12" fill="#1c1a17" stroke="rgba(244,241,234,0.16)"/>' +
      '<rect x="48" y="48" width="864" height="4" fill="' + accent + '"/>' +
      '<text x="84" y="112" fill="' + accent + '" font-family="ui-monospace,Menlo,monospace" font-size="16" font-weight="700">FIGSMITH v0.4 · LOCAL-FIRST RUST + WASM</text>' +
      '<text x="84" y="198" fill="#f4f1ea" font-family="-apple-system,Arimo,sans-serif" font-size="40" font-weight="700">' + title + '</text>' +
      '<text x="84" y="248" fill="#c2bcb2" font-family="-apple-system,Arimo,sans-serif" font-size="22">' + subtitle + '</text>' +
      '<g font-family="ui-monospace,Menlo,monospace" font-size="15" fill="#f4f1ea">' +
      '<rect x="84" y="316" width="210" height="64" rx="8" fill="#25221e" stroke="rgba(244,241,234,0.14)"/>' +
      '<text x="102" y="346" font-weight="700">76,934 Icons</text>' +
      '<text x="102" y="366" fill="#9e988e" font-size="12">83,341 across 8 packs</text>' +
      '<rect x="310" y="316" width="210" height="64" rx="8" fill="#25221e" stroke="rgba(244,241,234,0.14)"/>' +
      '<text x="328" y="346" font-weight="700">18 Presets</text>' +
      '<text x="328" y="366" fill="#9e988e" font-size="12">95 CNS &amp; workflow templates</text>' +
      '<rect x="536" y="316" width="210" height="64" rx="8" fill="#25221e" stroke="rgba(244,241,234,0.14)"/>' +
      '<text x="554" y="346" font-weight="700">38 MCP Tools</text>' +
      '<text x="554" y="366" fill="#9e988e" font-size="12">9 coding-agent skills</text>' +
      '</g>' +
      '<text x="84" y="446" fill="#9e988e" font-family="ui-monospace,Menlo,monospace" font-size="14">Offline fallback preview · Live MP4 &amp; WebP reels ship in built dist/guide/media/</text>' +
      '</svg>';
    return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }

  /* --------------------------------------------------------------------------
     1. Video & Feature Animation Reel Theater
     -------------------------------------------------------------------------- */
  var MEDIA_REELS = [
    {
      id: 'walkthrough',
      kind: 'video',
      src: './media/figsmith-guide-walkthrough.mp4',
      thumb: './media/demo-bioprimitives-icons.webp',
      fallback: makePosterSvg('FigSmith Studio Walkthrough', '76,934 web icons · 18 journal presets · Reviewer #2 preflight', '#de7454'),
      title: 'Full Studio Walkthrough',
      short: 'Bio-primitives, 76,934 icons, Reviewer #2 & export',
      caption: 'End-to-end tour across physical-mm drafting, 76,934 deduplicated web icons, 18 journal presets, deterministic Reviewer #2 preflight, and Motion Studio.',
      meta: 'MP4 · 1280×720 · 19.6 s · BT.709',
      anchor: '#ch-quickstart',
      walkthroughId: 'wt-journal-presets',
    },
    {
      id: 'bioprimitives',
      kind: 'image',
      src: './media/demo-bioprimitives-icons.webp',
      thumb: './media/demo-bioprimitives-icons.webp',
      fallback: makePosterSvg('Bio-Primitives & 76,934 Icons', 'Curvature-consistent bilayers, 130° B-DNA & RDKit chemistry', '#6794b8'),
      title: 'Bio-Primitives & Icons',
      short: 'Bilayers, 130° B-DNA & 76,934-icon search',
      caption: 'Equation-driven lipid bilayers with receptor exclusion gaps, right-handed 130° major/minor-groove B-DNA, and instant search across 76,934 web icons (83,341 in 8 packs).',
      meta: 'WebP · 960×540 · Animated',
      anchor: '#ch-bioprimitives',
      walkthroughId: 'wt-bilayer-gpcr',
    },
    {
      id: 'plates',
      kind: 'image',
      src: './media/demo-journal-plate-handoff.webp',
      thumb: './media/demo-journal-plate-handoff.webp',
      fallback: makePosterSvg('Journal Plates & Handoff', '18 presets · BioSuite links · Illustrator & PLOS export', '#52a386'),
      title: 'Journal Plates & Handoff',
      short: '18 presets, BioSuite links & Illustrator SVG',
      caption: 'Compose exact physical-millimeter Nature, Science, Cell, and PLOS plates with live BioSuite links and clean named-layer SVG handoff to Illustrator and Inkscape.',
      meta: 'WebP · 960×540 · Animated',
      anchor: '#ch-interop',
      walkthroughId: 'wt-illustrator-export',
    },
    {
      id: 'reviewer',
      kind: 'image',
      src: './media/demo-reviewer2-autofix.webp',
      thumb: './media/demo-reviewer2-autofix.webp',
      fallback: makePosterSvg('Reviewer #2 Preflight', 'FIG-001–FIG-015 deterministic audit & exit-4 CI gate', '#d99b43'),
      title: 'Reviewer #2 Preflight',
      short: 'FIG-001–FIG-015 audit, CVD & D4 integrity',
      caption: 'Deterministic Rust preflight catches print font floors, low-DPI rasters, deuteranopia collisions, missing scale bars, and D4 near-duplicate microscopy panels before submission.',
      meta: 'WebP · 960×540 · Animated',
      anchor: '#ch-reviewer',
      walkthroughId: 'wt-data-fusion',
    },
    {
      id: 'motion',
      kind: 'image',
      src: './media/demo-motion-studio-export.webp',
      thumb: './media/demo-motion-studio-export.webp',
      fallback: makePosterSvg('Motion Studio & Abstracts', 'Declarative beats, camera pans & MP4/WebP/GIF export', '#de7454'),
      title: 'Motion Studio Export',
      short: 'Declarative timelines for talks & video abstracts',
      caption: 'Animate any static figure non-destructively using declarative beats, spotlight dimming, and connector draw-ons, then render MP4, WebP, GIF, or WebM at 30–60 fps.',
      meta: 'WebP · 960×540 · Animated',
      anchor: '#ch-motion',
      walkthroughId: 'wt-motion-studio',
    },
  ];

  /* --------------------------------------------------------------------------
     2. Quickstart 4-Surface Switcher
     -------------------------------------------------------------------------- */
  var QUICKSTART_SURFACES = [
    {
      id: 'desktop',
      label: 'Desktop',
      title: 'macOS, Windows & Linux Native App (Tauri v2)',
      lang: 'shell',
      code:
        '# macOS — verify SHA-256 checksum & unblock unsigned MIT release\n' +
        'curl -fsSL https://jameshyojaelee.github.io/FigSmith/install.sh | sh\n\n' +
        '# Or after dragging FigSmith.app from the .dmg into /Applications:\n' +
        'shasum -a 256 -c SHA256SUMS.txt --ignore-missing\n' +
        'xattr -cr /Applications/FigSmith.app',
      cards: [
        { title: 'One Pure-Rust Engine', body: 'Identical geometry, HarfRust text shaping, Reviewer #2 preflight, and Type-42 PDF export across Desktop, Web WASM, and CLI.' },
        { title: 'Native Vector Clipboard', body: 'Cmd+C writes lazy vector PDF + 300 DPI PNG for Keynote/PowerPoint; Cmd+Shift+C puts clean named-layer SVG on the clipboard for Illustrator.' },
        { title: 'Live BioSuite Port :47861', body: 'Receives authenticated panel pushes from pStash (:47821), FlowCyto (:47831), SigCurve (:47841), and Pixelogy (:47851) over 127.0.0.1.' },
        { title: 'Zero Accounts · Offline', body: 'Bundled Arimo + STIX Two Math fonts and verified .fspack icon archives run with zero network calls or telemetry.' },
      ],
    },
    {
      id: 'web',
      label: 'Web WASM',
      title: 'Zero-Install Browser Studio (Rust WebAssembly)',
      lang: 'shell',
      code:
        '# Open directly in Chrome, Safari, Firefox, or Edge — zero signup:\n' +
        '#   Web Studio:       https://jameshyojaelee.github.io/FigSmith/\n' +
        '#   V4 Fusion Plate:  https://jameshyojaelee.github.io/FigSmith/?template=v4_fusion_simpson_cell_subtypes\n' +
        '#   Reviewer #2 Demo: https://jameshyojaelee.github.io/FigSmith/?demo=reviewer2\n\n' +
        '# Build and preview locally from a clone:\n' +
        'npm ci && npm run build && npm run preview -w @figsmith/web',
      cards: [
        { title: '76,934 Cached Web Icons', body: 'Streams 56,934 hero icons (pack-core-hero.fspack) plus optional 20,000 V3 icons into local browser OPFS/IndexedDB storage.' },
        { title: 'Private In-Browser Execution', body: 'CSV data plots, PDB/mmCIF 3D protein projections, and SVG/PDF/PNG exports compute inside local WASM — files never leave your browser.' },
        { title: '95 Starter Templates', body: 'Deep-link straight into any Nature, Science, Cell, Motion Studio, or V4 Data+Schematic fusion template via ?template=<id>.' },
        { title: 'Honest Browser Audit Scope', body: 'Checks that need local filesystem hashing or native HarfRust font files report incomplete instead of faking a pass.' },
      ],
    },
    {
      id: 'cli',
      label: 'figsmith CLI',
      title: 'Headless Figures-as-Code & HPC Cluster Binary',
      lang: 'shell',
      code:
        '# Build native Rust CLI from source (or grab static Linux musl release)\n' +
        'cargo build --release -p figsmith-cli\n\n' +
        '# Audit figure in CI / Quarto / Typst (exits 4 on blocking errors)\n' +
        'figsmith audit figure1.figsmith --json\n' +
        'figsmith audit figure1.figsmith --fix   # repairs auto-safe rules in place\n\n' +
        '# Batch render a figures/ directory with strict preflight & depfile\n' +
        'figsmith render figures/ --format pdf,svg,png --strict-audit --depfile figures.d\n' +
        'figsmith export figure1.figsmith --format tiff --out figure1_plos.tif',
      cards: [
        { title: 'Exit Code 4 CI Gate', body: 'figsmith audit returns exit code 4 on any blocking FIG-001–FIG-015 error or incomplete check so manuscript pipelines fail fast.' },
        { title: '1-Line Git Diffs', body: 'figsmith git-init configures .gitattributes and canonical sorted-key .figsmith JSON so changing one label produces a 1-line git diff.' },
        { title: 'PLOS-PACE TIFF & CMYK', body: 'Exports lossless RGB LZW+Predictor-2 sRGB TIFFs with automatic DPI step-down to <= 10 MB, plus CMYK EPS/JPEG and Type-42 PDF.' },
        { title: 'Zero-GUI Static HPC Build', body: 'Single static Linux x86_64 binary runs cleanly on Slurm compute nodes without X11, Wayland, or browser dependencies.' },
      ],
    },
    {
      id: 'mcp',
      label: '38 MCP & 9 Skills',
      title: 'Bring-Your-Own AI Copilot & Coding-Agent Skills',
      lang: 'shell',
      code:
        '# Preview & register local MCP server (38 tools, 7 prompts, 8 resources)\n' +
        'npx @figsmith/cli install-agent --host all --dry-run\n' +
        'npx @figsmith/cli install-agent --host all\n\n' +
        '# Install all 9 FigSmith skills for Codex, Claude Code, and OpenCode\n' +
        'npx skills@latest add jameshyojaelee/FigSmith\n\n' +
        '# Or launch STDIO / isolated air-gapped MCP server directly\n' +
        'FIGSMITH_PRIVACY_TIER=metrics_only_redaction figsmith mcp stdio',
      cards: [
        { title: '38 Closed-Schema Tools', body: '29 V1 static vector tools + 6 Motion Studio tools + 3 V4 authoring tools (add_data_plot, add_protein, add_vector_path). Zero raw SVG injection.' },
        { title: '9 Modular Agent Skills', body: 'figsmith, figure-harness, reviewer2, upgrade-draft, plate, data-schematic, graphical-abstract, colorblind-cmyk, and attribution-repro.' },
        { title: 'Proposal-Branch Review', body: 'In Desktop Studio, AI edits stage on an isolated branch with dashed bounds so you Accept, Reject, or Undo atomically.' },
        { title: '3-Tier Privacy Shield (R-18)', body: 'Monotonic server-side Rust boundary: open_local_default, metrics_only_redaction (blocks pixel previews), and airgapped_local_only (Ollama only).' },
      ],
    },
  ];

  /* --------------------------------------------------------------------------
     3. Interactive "Which Figure Do I Need?" Chooser
     -------------------------------------------------------------------------- */
  var CHOOSER_GOALS = [
    { id: 'mechanism', label: 'Biological mechanism schematic' },
    { id: 'fusion', label: 'Data + schematic CNS plate' },
    { id: 'protein', label: '3D AlphaFold / PDB protein figure' },
    { id: 'microscopy', label: 'Microscopy / blot preflight & PLOS TIFF' },
    { id: 'plate', label: '6- to 384-well assay microplate' },
    { id: 'motion', label: 'Video abstract / conference animation' },
  ];

  var CHOOSER_SURFACES = [
    { id: 'studio', label: 'Desktop / Web Studio' },
    { id: 'cli', label: 'CLI / Quarto / CI' },
    { id: 'agent', label: 'AI Agent + MCP' },
  ];

  var CHOOSER_ROUTES = {
    mechanism: {
      title: 'Curvature-Consistent Bilayer, B-DNA & 76,934 Vetted Icons',
      summary: 'Sketch parametric membranes (M) and right-handed 130° B-DNA (D), dock receptors with automatic lipid exclusion gaps, and search 76,934 deduplicated icons.',
      preset: 'nature-2col (183 × 247 mm · 5 pt floor)',
      templateId: 'v3_drug_gpcr_biased_signaling',
      templateLabel: 'GPCR Biased Signaling Plate',
      walkthroughId: 'wt-bilayer-gpcr',
      steps: {
        studio: [
          'Press Cmd+N and select nature-2col (183 mm) or cell-2col (174 mm).',
          'Press M to sketch a bilayer spine, then press Cmd+I to search GPCR/organelle icons and dock onto the membrane.',
          'Connect signaling steps with L (SBGN activation/inhibition T-bars) and verify with Reviewer #2 (Cmd+Shift+R).',
        ],
        cli: [
          'Compose a pathway from structured JSON with figsmith compose pathway -i pathway.json -o fig1.figsmith.',
          'Run figsmith audit fig1.figsmith --fix to enforce print font floors automatically.',
          'Export editable Type-42 PDF via figsmith export fig1.figsmith --format pdf --out fig1.pdf.',
        ],
        agent: [
          'Ask your coding agent to use the figsmith-plate and figsmith skills with search_icons + draw_membrane + dock_receptor.',
          'Review the staged proposal branch in Desktop Studio (127.0.0.1:47861) before accepting.',
          'Gate export with run_reviewer_audit and generate_attribution_credit.',
        ],
      },
      cliCmd: 'figsmith compose pathway -i gpcr.json -o fig1.figsmith && figsmith audit fig1.figsmith --json',
      mcpCmd:
        '{\n' +
        '  "tool": "draw_membrane",\n' +
        '  "arguments": {\n' +
        '    "documentId": "fig1_gpcr",\n' +
        '    "rev": 1,\n' +
        '    "nodeId": "mem_plasma",\n' +
        '    "layerId": "main",\n' +
        '    "originMm": [10, 54],\n' +
        '    "spine": { "start": [0, 0], "segments": [{ "c1": [48, -16], "c2": [106, 12], "end": [158, -2] }], "closed": false },\n' +
        '    "thicknessMm": 9,\n' +
        '    "headRadiusMm": 1.1,\n' +
        '    "spacingMm": 2.4,\n' +
        '    "head": "slot1",\n' +
        '    "tail": "stroke"\n' +
        '  }\n' +
        '}',
    },
    fusion: {
      title: 'V4 Data + Schematic CNS Fusion Plate (0.00 mm Drift)',
      summary: 'Fuse live CSV/TSV DataBoundPlotNode charts (volcano, Kaplan-Meier, dose-response, scatter) with schematic panels on one physical-mm journal artboard.',
      preset: 'nature-2col (183 mm) or cell-2col (174 mm)',
      templateId: 'v4_fusion_simpson_cell_subtypes',
      templateLabel: 'CD8+ T-Cell Simpson’s Paradox Fusion Plate',
      walkthroughId: 'wt-data-fusion',
      steps: {
        studio: [
          'Start from a V4 Fusion template (v4_fusion_simpson_cell_subtypes or v4_fusion_crispr_screen_volcano).',
          'Drop a CSV/TSV table onto a DataBoundPlotNode; coordinates stay locked at 0.000 mm drift while palettes remap to Okabe-Ito.',
          'Inspect under Deuteranopia simulation and export Type-42 PDF with searchable Arimo + STIX Two Math labels.',
        ],
        cli: [
          'Validate your manuscript folder with figsmith render figures/ --format pdf,svg --strict-audit.',
          'Emit an osi.preflight/1 compliance report via figsmith preflight-report fig2.figsmith --preset nature-2col --json.',
          'Commit the canonical sorted-key .figsmith file to Git for 1-line label diffs.',
        ],
        agent: [
          'Invoke the figsmith-data-schematic and figsmith-upgrade-draft skills.',
          'Pass empirical CSV/TSV rows as series points to add_data_plot without redrawing points.',
          'Verify 100/100 PASS with run_reviewer_audit and export_figure.',
        ],
      },
      cliCmd: 'figsmith preflight-report fig2.figsmith --preset nature-2col --json',
      mcpCmd:
        '{\n' +
        '  "tool": "add_data_plot",\n' +
        '  "arguments": {\n' +
        '    "documentId": "fig2_fusion",\n' +
        '    "rev": 1,\n' +
        '    "nodeId": "plot_volcano_b",\n' +
        '    "layerId": "main",\n' +
        '    "originMm": [96, 12],\n' +
        '    "widthMm": 78,\n' +
        '    "heightMm": 64,\n' +
        '    "plotKind": "volcano",\n' +
        '    "series": [\n' +
        '      { "id": "enriched", "label": "Enriched", "color": "#D55E00", "points": [{ "x": 3.18, "y": 7.12, "label": "IFNGR1", "highlight": true }] },\n' +
        '      { "id": "depleted", "label": "Depleted", "color": "#0072B2", "points": [{ "x": -2.98, "y": 6.82, "label": "TP53", "highlight": true }] }\n' +
        '    ]\n' +
        '  }\n' +
        '}',
    },
    protein: {
      title: 'Pure-Rust 3D AlphaFold / PDB Vector Protein Projection',
      summary: 'Load PDB or mmCIF coordinates, orbit to the optimal catalytic pocket angle, switch Ribbon / Goodsell / pLDDT coloring, and export crisp SVG/PDF vectors.',
      preset: 'science-2col (121 mm) or nature-2col (183 mm)',
      templateId: 'v3_struct_cryoem_to_atomic_model',
      templateLabel: 'Cryo-EM to Atomic Model Pipeline',
      walkthroughId: 'wt-protein-3d',
      steps: {
        studio: [
          'Import a local .pdb or .cif structure onto the artboard to create a parametric 3D Protein node.',
          'Orbit yaw/pitch, toggle CartoonRibbon, GoodsellSilhouette, or AlphaFold pLDDT confidence coloring.',
          'Annotate active-site residues with Arimo + STIX Two Math callouts and export pure vector SVG/PDF.',
        ],
        cli: [
          'Keep protein projection angles stored declaratively inside .figsmith JSON for reproducible re-renders.',
          'Audit print stroke weights (FIG-008) and font floors (FIG-001) via figsmith audit protein_fig.figsmith --json.',
          'Render 600 DPI PNG (transparent or white) or Type-42 PDF via figsmith export.',
        ],
        agent: [
          'Call add_protein with inline PDB/mmCIF coordinates (pdbOrCif), cameraQuat, and goodsell_silhouette or bfactor_plddt render options.',
          'Pair with add_text_label for residue callouts and align_distribute to seat beside a schematic panel.',
          'Check contrast and overlaps with run_reviewer_audit before export_figure.',
        ],
      },
      cliCmd: 'figsmith export protein_fig.figsmith --format pdf --out protein_fig.pdf',
      mcpCmd:
        '{\n' +
        '  "tool": "add_protein",\n' +
        '  "arguments": {\n' +
        '    "documentId": "fig_protein",\n' +
        '    "rev": 1,\n' +
        '    "nodeId": "prot_tp53",\n' +
        '    "layerId": "main",\n' +
        '    "originMm": [10, 12],\n' +
        '    "widthMm": 58,\n' +
        '    "heightMm": 54,\n' +
        '    "pdbOrCif": "data_tp53_dbd\\n_atom_site.id 1",\n' +
        '    "format": "mmcif",\n' +
        '    "renderStyle": "goodsell_silhouette",\n' +
        '    "colorMode": "secondary_structure",\n' +
        '    "cameraQuat": [0.15, 0.21, 0.03, 0.97]\n' +
        '  }\n' +
        '}',
    },
    microscopy: {
      title: 'Microscopy & Blot Preflight + PLOS-PACE Lossless TIFF',
      summary: 'Link calibrated microscopy PNGs from Pixelogy or disk, attach verified µm scale bars, screen whole-panel D4 duplicates (FIG-013), and export PLOS-PACE TIFFs.',
      preset: 'plos-pace (66.8–190.5 mm · <= 10 MB LZW TIFF)',
      templateId: 'v3_spatial_proteomics_tme_plate',
      templateLabel: 'Spatial Proteomics TME Plate',
      walkthroughId: 'wt-illustrator-export',
      steps: {
        studio: [
          'Link calibrated microscopy panels from Pixelogy (:47851) or local PNG/TIFF with umPerPx metadata.',
          'Attach calibrated scale bars (clears FIG-009) and switch fluorescence channels away from red+green (clears FIG-004).',
          'Run Reviewer #2 (Cmd+Shift+R) to confirm >= 300 DPI (FIG-003) and zero D4 duplicates (FIG-013), then export PLOS TIFF.',
        ],
        cli: [
          'Run figsmith verify-handoff ./vault-panel --strict-clean-sha256 to validate upstream hashes.',
          'Run figsmith audit plate.figsmith --format tiff --json to verify DPI, scale bars, and D4 integrity.',
          'Export lossless RGB LZW + Predictor-2 sRGB TIFF with automatic DPI step-down via figsmith export plate.figsmith --format tiff --out plate_plos.tif.',
        ],
        agent: [
          'Enable FIGSMITH_PRIVACY_TIER=metrics_only_redaction when working on unpublished microscopy.',
          'Link verified files via link_biosuite_panel and attach bars via add_scale_bar.',
          'Run run_reviewer_audit (numeric diagnostics only; pixels stay redacted) before local export_figure.',
        ],
      },
      cliCmd: 'figsmith audit microscopy.figsmith --format tiff --json && figsmith export microscopy.figsmith --format tiff --out fig4_plos.tif',
      mcpCmd:
        '{\n' +
        '  "tool": "add_scale_bar",\n' +
        '  "arguments": {\n' +
        '    "documentId": "fig4_microscopy",\n' +
        '    "rev": 2,\n' +
        '    "nodeId": "bar_confocal_c",\n' +
        '    "layerId": "main",\n' +
        '    "panelId": "panel_confocal_c",\n' +
        '    "lengthUm": 20,\n' +
        '    "unit": "µm",\n' +
        '    "corner": "br",\n' +
        '    "insetMm": [2, 2],\n' +
        '    "ink": "#FFFFFF",\n' +
        '    "strokePt": 1.5,\n' +
        '    "fontPt": 6\n' +
        '  }\n' +
        '}',
    },
    plate: {
      title: 'ANSI/SLAS 6- to 384-Well Microplates & OKLab Heatmaps',
      summary: 'Bind real assay CSV or SigCurve tables directly to exact 6-, 12-, 24-, 48-, 96-, or 384-well plates with perceptual continuous or Okabe-Ito categorical fills.',
      preset: 'nature-2col (183 mm) or nih-r01 (190.5 mm)',
      templateId: 'preclinical_oncology_efficacy_plate',
      templateLabel: 'Preclinical Assay & Efficacy Plate',
      walkthroughId: 'wt-pubchem-plates',
      steps: {
        studio: [
          'Insert a Microplate node and pick 6, 12, 24, 48, 96, or 384 wells.',
          'Bind a CSV/TSV matrix or live SigCurve (:47841) plate snapshot — missing or overflow wells render cleanly without crashing.',
          'Choose perceptual OKLab continuous or Okabe-Ito categorical coloring so FIG-004 passes with 0 warnings.',
        ],
        cli: [
          'Generate reproducible screening plates directly from PubChem or assay CSV exports.',
          'Verify continuous ramp monotonicity and CVD separation with figsmith audit plate96.figsmith --json.',
          'Export vector SVG/PDF or 600 DPI PNG alongside attribution sidecars.',
        ],
        agent: [
          'Call create_microplate with well format (6..384) and inline well values or a bound SigCurve snapshot.',
          'Pair beside a dose-response curve via add_data_plot and align_distribute.',
          'Audit with run_reviewer_audit and export_figure.',
        ],
      },
      cliCmd: 'figsmith audit assay_96well.figsmith --json && figsmith export assay_96well.figsmith --format pdf --out assay_96well.pdf',
      mcpCmd:
        '{\n' +
        '  "tool": "create_microplate",\n' +
        '  "arguments": {\n' +
        '    "documentId": "fig_assay",\n' +
        '    "rev": 1,\n' +
        '    "nodeId": "plate_g9a",\n' +
        '    "layerId": "main",\n' +
        '    "originMm": [10, 14],\n' +
        '    "widthMm": 127.76,\n' +
        '    "format": 96,\n' +
        '    "wells": [],\n' +
        '    "binding": { "app": "sigcurve", "file": "assays/aid504332.sigcurve", "kind": "plate", "key": "plate_96" }\n' +
        '  }\n' +
        '}',
    },
    motion: {
      title: 'Non-Destructive Motion Studio & Video Abstracts',
      summary: 'Attach a declarative motion timeline inside your .figsmith JSON so the print PDF stays untouched while beats, camera pans, and spotlights render crisp MP4/WebP.',
      preset: 'journal-abstract-16x9 · talk-slide-16x9 · reel-9x16',
      templateId: 'v3_motion_cart_synapse_killing_abstract',
      templateLabel: 'CAR-T Immune Synapse Video Abstract',
      walkthroughId: 'wt-motion-studio',
      steps: {
        studio: [
          'Open any finished static figure and switch to the Motion Studio timeline.',
          'Start with one of 4 zero-AI offline recipes (Pathway Walkthrough, Panel-by-Panel Reveal, Zoom Spotlight Tour, Looping Abstract).',
          'Preview timing and export MP4, WebP, GIF, or WebM at 30–60 fps with optional citation lower-thirds.',
        ],
        cli: [
          'Validate declarative timeline continuity and CC-BY credit counts with figsmith motion validate abstract.figsmith --json.',
          'Version both static print layout and animation beats together in one canonical .figsmith file.',
          'Keep static PDF exports bit-identical while iterating on conference talk timing.',
        ],
        agent: [
          'Use the figsmith-graphical-abstract skill with list_motion_presets and configure_motion.',
          'Add narrative beats via add_motion_beat and node reveals via animate_nodes.',
          'Verify timing and seamless repeat continuity with validate_motion.',
        ],
      },
      cliCmd: 'figsmith motion validate car_t_abstract.figsmith --json',
      mcpCmd:
        '{\n' +
        '  "tool": "configure_motion",\n' +
        '  "arguments": {\n' +
        '    "documentId": "car_t_abstract",\n' +
        '    "rev": 2,\n' +
        '    "preset": "journal-abstract-16x9",\n' +
        '    "durationS": 18,\n' +
        '    "seamlessLoop": true,\n' +
        '    "backdrop": "paper",\n' +
        '    "citation": null\n' +
        '  }\n' +
        '}',
    },
  };

  /* --------------------------------------------------------------------------
     4. 10 Worked Interactive Walkthroughs (FLIP Grid -> Reader Drawer)
     -------------------------------------------------------------------------- */
  var WALKTHROUGHS = [
    {
      id: 'wt-bilayer-gpcr',
      category: 'Bio-Primitives',
      preset: 'nature-2col · 183 mm',
      time: '4 min',
      title: 'Curvature-Consistent Lipid Bilayer & 7-TM GPCR Docking',
      summary: 'Offset outer and inner leaflets along the exact unit normal with curvature cusp guarding, then dock a transmembrane receptor with automatic lipid exclusion.',
      templateId: 'v3_drug_gpcr_biased_signaling',
      thumbKind: 'bilayer',
      steps: [
        {
          title: 'Sketch the membrane spine in physical mm',
          desc: 'Press M to activate the Membrane Brush and sketch an open curve, S-bend, or closed vesicle. FigSmith computes both leaflets at P(t) ± h_eff·N(t) with h_eff = min(h, 0.82 / |k|) so inner leaflets never crush or invert on tight bends.',
          note: 'Headgroups space evenly along each leaflet’s own arc length, so outer curves naturally carry more lipids than concave inner curves.',
          modes: {
            studio: { lang: 'shell', code: '# Studio shortcuts\n# M          → Lipid Bilayer Membrane Brush\n# Shift-drag → Constrain tangent handles to 45°\n# Cmd+Shift+B → Break Apart into editable vector paths (1-step Undo)' },
            cli: { lang: 'shell', code: '# Validate bilayer geometry and print stroke floor (>= 0.5 pt)\nfigsmith audit gpcr_membrane.figsmith --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "draw_membrane",\n  "arguments": {\n    "documentId": "fig1_gpcr",\n    "rev": 1,\n    "nodeId": "mem_plasma",\n    "layerId": "main",\n    "originMm": [10, 56],\n    "spine": { "start": [0, 0], "segments": [{ "c1": [48, -20], "c2": [106, 12], "end": [162, -4] }], "closed": false },\n    "thicknessMm": 9,\n    "headRadiusMm": 1.1,\n    "spacingMm": 2.4,\n    "head": "slot1",\n    "tail": "stroke"\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "mem_plasma",\n  "type": "parametric_membrane",\n  "originMm": [10, 56],\n  "spine": { "start": [0, 0], "segments": [{ "c1": [48, -20], "c2": [106, 12], "end": [162, -4] }], "closed": false },\n  "thicknessMm": 9,\n  "headRadiusMm": 1.1,\n  "spacingMm": 2.4,\n  "head": "slot1",\n  "tail": "stroke",\n  "docks": []\n}' },
          },
        },
        {
          title: 'Search & dock a 7-TM GPCR receptor',
          desc: 'Press Cmd+I to search the 76,934-icon web library (83,341 entries across 8 packs) for "GPCR" or "7-TM receptor". Drop the icon onto the bilayer spine to carve clean hydrophobic exclusion gaps on both open runs and closed-vesicle seams.',
          modes: {
            studio: { lang: 'shell', code: '# Studio icon search\n# Cmd+I      → Search 76,934 icons by name, ontology (CL/GO/MeSH), or Hill formula\n# Toggle Zero-Attribution Mode to filter strictly to CC0-1.0 / US-Gov-PD (75,816 web icons)' },
            cli: { lang: 'shell', code: 'figsmith search "GPCR 7-TM receptor" --zero-only --limit 10 --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "dock_receptor",\n  "arguments": {\n    "documentId": "fig1_gpcr",\n    "rev": 2,\n    "membraneId": "mem_plasma",\n    "iconId": "ic_gpcr_01",\n    "t": 0.68,\n    "gapMm": 9,\n    "side": "left"\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "mem_plasma",\n  "type": "parametric_membrane",\n  "docks": [{ "iconId": "ic_gpcr_01", "t": 0.68, "gapMm": 9, "side": "left" }]\n}' },
          },
        },
        {
          title: 'Connect SBGN signaling & export Type-42 PDF',
          desc: 'Use L to draw magnetic port-snapping SBGN activation (→), inhibition T-bar (⊣ with 2 px clearance), and catalysis connectors, then press Cmd+Shift+R to run Reviewer #2 before exporting.',
          modes: {
            studio: { lang: 'shell', code: '# L          → SBGN Pathway Connector\n# Cmd+Shift+R → Reviewer #2 Preflight (FIG-001..FIG-015)\n# Cmd+Shift+E → Export Type-42 PDF / Named-Layer SVG / 600 DPI PNG' },
            cli: { lang: 'shell', code: 'figsmith audit gpcr_membrane.figsmith --fix && figsmith export gpcr_membrane.figsmith --format pdf --out fig1_gpcr.pdf' },
            mcp: { lang: 'json', code: '{\n  "tool": "connect_nodes",\n  "arguments": {\n    "documentId": "fig1_gpcr",\n    "rev": 3,\n    "nodeId": "conn_gpcr_g",\n    "layerId": "main",\n    "from": { "nodeId": "ic_gpcr_01", "port": "intracellular" },\n    "to": { "nodeId": "ic_gprotein_alpha", "port": "north" },\n    "kind": "activation",\n    "route": "curve",\n    "stroke": "stroke",\n    "strokePt": 0.75\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "conn_gpcr_g",\n  "type": "connector",\n  "kind": "activation",\n  "route": "curve",\n  "from": { "nodeId": "ic_gpcr_01", "port": "intracellular" },\n  "to": { "nodeId": "ic_gprotein_alpha", "port": "north" },\n  "stroke": "stroke",\n  "strokePt": 0.75\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-bdna-rna',
      category: 'Bio-Primitives',
      preset: 'nature-1col · 89 mm',
      time: '3 min',
      title: 'Right-Handed 130° B-DNA Helix & RNA Hairpin',
      summary: 'Generate right-handed B-DNA at 10.5 bp/turn with canonical 230° major and 130° minor groove asymmetry plus depth-ordered strand crossings along any curve.',
      templateId: 'v3_genome_prime_base_editing',
      thumbKind: 'dna',
      steps: [
        {
          title: 'Draw B-DNA along an arbitrary curved spine',
          desc: 'Press D and drag a straight or curved genomic axis. Unlike symmetric sinusoidal clipart, crates/figsmith-bio/src/nucleic.rs offsets the two antiparallel backbones by 130° and paints back strand, base-pair rungs, then front strand with white crossing halos.',
          modes: {
            studio: { lang: 'shell', code: '# D          → Right-Handed 130° B-DNA Brush (10.5 bp/turn)\n# Inspector  → Tune pitchMm, amplitudeMm, base-pair rungs, and strand paints' },
            cli: { lang: 'shell', code: 'figsmith audit dna_editing.figsmith --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "draw_dna",\n  "arguments": {\n    "documentId": "fig2_dna",\n    "rev": 1,\n    "nodeId": "dna_locus",\n    "layerId": "main",\n    "originMm": [8, 46],\n    "spine": { "start": [0, 0], "segments": [{ "c1": [24, -12], "c2": [48, -12], "end": [73, 0] }], "closed": false },\n    "pitchMm": 31,\n    "amplitudeMm": 8,\n    "rungs": true,\n    "strands": ["slot1", "slot3"]\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "dna_locus",\n  "type": "parametric_dna",\n  "pitchMm": 31,\n  "amplitudeMm": 8,\n  "phaseDeg": 130,\n  "bpPerTurn": 10.5,\n  "rungs": true,\n  "strands": ["slot1", "slot3"]\n}' },
          },
        },
        {
          title: 'Typeset 5′/3′ labels & Greek cleavage notation',
          desc: 'Bundled Arimo + STIX Two Math ensures prime marks (5′, 3′), Cas9 nick arrows, and Greek letters shape cleanly via pure-Rust HarfRust with zero missing-glyph tofu boxes (FIG-002).',
          note: 'Validated in Track 2 across 32 real RNA dot-bracket structures (30 single-branch passed; 2 multi-branch RNAs gracefully return UnsupportedTopology with zero panics).',
          modes: {
            studio: { lang: 'shell', code: '# T          → Add rich scientific text label\n# Cmd+1      → Inspect at true 100% physical print scale (89 mm column)' },
            cli: { lang: 'shell', code: 'figsmith export dna_editing.figsmith --format pdf --out fig2_editing.pdf' },
            mcp: { lang: 'json', code: '{\n  "tool": "add_text_label",\n  "arguments": {\n    "documentId": "fig2_dna",\n    "rev": 2,\n    "nodeId": "lbl_cas9",\n    "layerId": "main",\n    "originMm": [10, 62],\n    "fontPt": 7,\n    "align": "left",\n    "runs": [{ "text": "5′–GGCAGAUCUGA–3′ (Cas9 HNH)", "bold": false, "italic": false, "baseline": "normal", "ink": "#171614" }]\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "lbl_cas9",\n  "type": "text",\n  "align": "left",\n  "fontPt": 7,\n  "originMm": [10, 62],\n  "runs": [{ "baseline": "normal", "bold": false, "ink": "#171614", "italic": false, "text": "5′–GGCAGAUCUGA–3′" }]\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-protein-3d',
      category: 'Bio-Primitives',
      preset: 'science-2col · 121 mm',
      time: '4 min',
      title: 'Pure-Rust 3D AlphaFold / PDB Protein Projection',
      summary: 'Project atomic PDB or mmCIF structures directly into crisp, depth-sorted SVG and Type-42 PDF vector ribbons, Goodsell silhouettes, or AlphaFold pLDDT confidence tracks.',
      templateId: 'v3_struct_cryoem_to_atomic_model',
      thumbKind: 'protein',
      steps: [
        {
          title: 'Load PDB/mmCIF and choose render mode',
          desc: 'Drop a .pdb or .cif file onto the artboard (or call add_protein over MCP). Rotate interactively with pointer drag or arrow keys, then pick CartoonRibbon, GoodsellSilhouette, or pLDDT confidence coloring.',
          modes: {
            studio: { lang: 'shell', code: '# Drag .pdb or .cif file straight onto the canvas\n# Switch Ribbon / Goodsell / pLDDT in Inspector\n# Arrow keys orbit yaw/pitch deterministically' },
            cli: { lang: 'shell', code: 'figsmith audit protein_plate.figsmith --json && figsmith export protein_plate.figsmith --format svg --out protein_plate.svg' },
            mcp: { lang: 'json', code: '{\n  "tool": "add_protein",\n  "arguments": {\n    "documentId": "fig_protein",\n    "rev": 1,\n    "nodeId": "prot_tp53",\n    "layerId": "main",\n    "originMm": [10, 12],\n    "widthMm": 58,\n    "heightMm": 54,\n    "pdbOrCif": "data_tp53_dbd\\n_atom_site.id 1",\n    "format": "mmcif",\n    "renderStyle": "goodsell_silhouette",\n    "colorMode": "secondary_structure",\n    "cameraQuat": [0.15, 0.21, 0.03, 0.97]\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "prot_tp53",\n  "type": "parametric_protein",\n  "widthMm": 58,\n  "heightMm": 54,\n  "format": "mmcif",\n  "renderStyle": "goodsell_silhouette",\n  "colorMode": "secondary_structure",\n  "cameraQuat": [0.15, 0.21, 0.03, 0.97]\n}' },
          },
        },
        {
          title: 'Verify CVD separation & stroke floors',
          desc: 'Toggle Deuteranopia simulation before exporting so pLDDT confidence or secondary-structure hues stay distinguishable at print size without failing FIG-004 or FIG-008.',
          modes: {
            studio: { lang: 'shell', code: '# Inspector → CVD Preview (Normal / Protan / Deutan / Tritan / Grayscale)\n# Cmd+Shift+R → Confirm 0E · 0W · 100 PASS' },
            cli: { lang: 'shell', code: 'figsmith preflight-report protein_plate.figsmith --preset science-2col --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "simulate_cvd_preview",\n  "arguments": {\n    "documentId": "fig_protein",\n    "rev": 2,\n    "maxDim": 768,\n    "mode": "deuteranopia"\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "documentId": "fig_protein",\n  "rev": 2,\n  "preset": "science-2col",\n  "target": { "format": "svg", "dpi": null },\n  "errors": [],\n  "warnings": [],\n  "info": [],\n  "score": 100,\n  "status": "pass"\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-data-fusion',
      category: 'Plates & Data',
      preset: 'nature-2col · 183 mm',
      time: '5 min',
      title: 'Data + Schematic CNS Fusion Plate (0.00 mm Drift)',
      summary: 'Combine native DataBoundPlotNode charts (volcano, Kaplan-Meier, scatter, bar-points, dose-response) with illustrated schematics under strict DataCoordinateLock.',
      templateId: 'v4_fusion_simpson_cell_subtypes',
      thumbKind: 'fusion',
      steps: [
        {
          title: 'Bind empirical CSV/TSV rows to DataBoundPlotNode',
          desc: 'FigSmith renders quantitative plots natively in physical mm inside the scene graph. Upgrading an R or Python draft strips chartjunk grids, applies Okabe-Ito colors, and italicizes species-aware gene symbols (TP53 vs Trp53) while guaranteeing 0.000 mm coordinate drift.',
          modes: {
            studio: { lang: 'shell', code: '# Open any V4 Fusion template:\n#   ?template=v4_fusion_simpson_cell_subtypes\n#   ?template=v4_fusion_crispr_screen_volcano\n#   ?template=v4_fusion_cart_survival_km' },
            cli: { lang: 'shell', code: 'figsmith render figures/ --format pdf,svg,png --strict-audit' },
            mcp: { lang: 'json', code: '{\n  "tool": "add_data_plot",\n  "arguments": {\n    "documentId": "fig2_fusion",\n    "rev": 1,\n    "nodeId": "plot_volcano_b",\n    "layerId": "main",\n    "originMm": [96, 12],\n    "widthMm": 78,\n    "heightMm": 64,\n    "plotKind": "volcano",\n    "series": [\n      { "id": "enriched", "label": "Enriched", "color": "#D55E00", "points": [{ "x": 3.18, "y": 7.12, "label": "IFNGR1", "highlight": true }] }\n    ]\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "plot_volcano_b",\n  "type": "data_plot",\n  "plotKind": "volcano",\n  "widthMm": 78,\n  "heightMm": 64,\n  "series": [{ "id": "enriched", "label": "Enriched", "color": "#D55E00", "points": [{ "x": 3.18, "y": 7.12, "label": "IFNGR1", "highlight": true }] }]\n}' },
          },
        },
        {
          title: 'Align multi-panel gutters & run Reviewer #2',
          desc: 'Seat schematic panel a beside quantitative panels b and c with 5 mm gutters and bold 8 pt lowercase Nature panel letters. Audit via CLI with exit code 4 gating.',
          modes: {
            studio: { lang: 'shell', code: '# F          → Panel Frame / Multi-panel Grid\n# Cmd+R      → Toggle Millimeter Rulers & Guides\n# Cmd+Shift+R → Reviewer #2 Preflight' },
            cli: { lang: 'shell', code: 'figsmith audit fig2_fusion.figsmith --json\nfigsmith export fig2_fusion.figsmith --format pdf --out fig2_fusion.pdf' },
            mcp: { lang: 'json', code: '{\n  "tool": "run_reviewer_audit",\n  "arguments": {\n    "documentId": "fig2_fusion",\n    "rev": 4,\n    "target": { "format": "pdf", "dpi": null }\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "documentId": "fig2_fusion",\n  "rev": 4,\n  "preset": "nature-2col",\n  "target": { "format": "pdf", "dpi": null },\n  "errors": [],\n  "warnings": [],\n  "info": [],\n  "score": 100,\n  "status": "pass"\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-pubchem-plates',
      category: 'Plates & Data',
      preset: 'nature-2col · 183 mm',
      time: '4 min',
      title: 'PubChem 6- to 384-Well Microplates & OKLab Heatmaps',
      summary: 'Render ANSI/SLAS 6-, 12-, 24-, 48-, 96-, and 384-well plates directly from screening tables with perceptual continuous OKLab ramps or Okabe-Ito hit categories.',
      templateId: 'preclinical_oncology_efficacy_plate',
      thumbKind: 'plate',
      steps: [
        {
          title: 'Bind screening values to an ANSI/SLAS well grid',
          desc: 'Validated in Track 3 across 6 live PubChem PUG-REST BioAssay AIDs (504332, 2551, 651635, 1996, 1409585, 1508612) covering all 6 plate formats (6 to 384 wells), including missing and undetermined wells.',
          modes: {
            studio: { lang: 'shell', code: '# Insert → Microplate (6 / 12 / 24 / 48 / 96 / 384 wells)\n# Drop CSV plate table or pull live snapshot from SigCurve (:47841)' },
            cli: { lang: 'shell', code: 'figsmith audit pubchem_aid504332_96well.figsmith --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "create_microplate",\n  "arguments": {\n    "documentId": "pubchem_aid504332",\n    "rev": 1,\n    "nodeId": "plate_g9a",\n    "layerId": "main",\n    "originMm": [10, 14],\n    "widthMm": 127.76,\n    "format": 96,\n    "wells": [],\n    "binding": { "app": "sigcurve", "file": "assays/aid504332.sigcurve", "kind": "plate", "key": "plate_96" }\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "plate_g9a",\n  "type": "microplate",\n  "format": 96,\n  "widthMm": 127.76,\n  "colorEncoding": "continuous",\n  "colorRamp": { "low": "#440154", "high": "#FDE725" },\n  "sourceId": "plate_g9a"\n}' },
          },
        },
        {
          title: 'Catch corrupted ramps & red/green adjacent traps',
          desc: 'Reviewer #2 rule FIG-004 inspects both continuous perceptual monotonicity and adjacent categorical well contrast so red-vs-green hit maps never slip into publication. Set journalPreset: "plos-pace" when exporting <= 10 MB auto-step-down PLOS TIFFs.',
          modes: {
            studio: { lang: 'shell', code: '# Palette switcher → Viridis / Cividis (continuous) or Okabe-Ito (categorical)\n# Cmd+Shift+R → Verify FIG-004: 0 findings' },
            cli: { lang: 'shell', code: '# Use journalPreset: "plos-pace" for <= 10 MB PLOS-PACE auto DPI step-down\nfigsmith export pubchem_aid504332_96well.figsmith --format tiff --out aid504332_plate.tif' },
            mcp: { lang: 'json', code: '{\n  "tool": "apply_theme",\n  "arguments": {\n    "documentId": "pubchem_aid504332",\n    "rev": 2,\n    "paletteId": "okabe-ito"\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "documentId": "pubchem_aid504332",\n  "rev": 3,\n  "preset": "nature-2col",\n  "target": { "format": "tiff", "dpi": 600 },\n  "errors": [],\n  "warnings": [],\n  "info": [],\n  "score": 100,\n  "status": "pass"\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-journal-presets',
      category: 'Plates & Data',
      preset: '18 journal & card presets',
      time: '4 min',
      title: '18 Physical-mm Journal Presets & Panel Grid Reflow',
      summary: 'Switch between Nature, Science, Cell, PNAS, eLife, PLOS PACE, NIH R01, Graphical Abstracts, Poster, and social cards while keeping print type locked at true point size.',
      templateId: 'ed01_nature_in_vivo_crispr_lnp',
      thumbKind: 'grid',
      steps: [
        {
          title: 'Lock true print dimensions from minute one',
          desc: 'Every preset encodes exact widthMm, maxHeightMm, safeHeightMm, minFontPt (5–18 pt), panel label case (lowercase a,b,c for Nature; uppercase A,B,C for Science/Cell/PLOS), and DPI/size ceilings.',
          note: 'All 16 journal presets passed Track 4 PDF MediaBox verification with 0.0 pt error, and all 95 starter templates exported cleanly to PDF and SVG.',
          modes: {
            studio: { lang: 'shell', code: '# Cmd+N → Pick from 18 presets (Nature, Science, Cell, PNAS, eLife, PLOS, NIH R01, Cards)\n# Cmd+1 → True 100% physical print scale\n# Cmd+0 → Fit artboard to window' },
            cli: { lang: 'shell', code: 'figsmith preflight-report fig1.figsmith --preset nature-2col --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "create_journal_plate",\n  "arguments": {\n    "documentId": "fig1_nature",\n    "title": "Figure 1",\n    "preset": "nature-2col",\n    "heightMm": 110,\n    "rows": 2,\n    "cols": 2,\n    "marginMm": 4,\n    "gapMm": 5\n  }\n}' },
            json: { lang: 'json', code: '{\n  "artboard": {\n    "backgroundHex": "#FFFFFF",\n    "bleedMm": 0,\n    "heightMm": 110,\n    "unit": "mm",\n    "widthMm": 183\n  },\n  "journalPreset": "nature-2col",\n  "schemaVersion": "figsmith-v1.0.0"\n}' },
          },
        },
        {
          title: 'Reflow instead of shrinking type',
          desc: 'Moving from nature-2col (183 mm) to nature-1col (89 mm) re-lays panels at the new column width while holding labels at 6–7 pt instead of scaling them down below the 5 pt print floor.',
          modes: {
            studio: { lang: 'shell', code: '# Document Inspector → Switch preset to nature-1col (89 mm)\n# Reviewer #2 automatically checks FIG-001 effective scaled fontPt' },
            cli: { lang: 'shell', code: 'figsmith audit fig1_1col.figsmith --fix --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "list_journal_presets",\n  "arguments": {}\n}' },
            json: { lang: 'json', code: '{\n  "id": "nature-1col",\n  "widthMm": 89,\n  "maxHeightMm": 247,\n  "safeHeightMm": 170,\n  "minFontPt": 5,\n  "bodyPt": 7,\n  "labelCase": "lower",\n  "labelPt": 8\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-biosuite-links',
      category: 'Interop & Export',
      preset: '127.0.0.1:47821–:47861',
      time: '4 min',
      title: 'BioSuite Live Panel Links & SHA-256 Provenance',
      summary: 'Pull live vector maps, flow gates, dose-response curves, and calibrated microscopy from pStash, FlowCyto, SigCurve, and Pixelogy without static screenshot drift.',
      templateId: 'ed03_science_single_cell_multiome',
      thumbKind: 'biosuite',
      steps: [
        {
          title: 'Link panels over authenticated 127.0.0.1 discovery',
          desc: 'Desktop apps advertise owner-only 0600 runtime files on localhost ports :47821 (pStash), :47831 (FlowCyto), :47841 (SigCurve), :47851 (Pixelogy), and :47861 (FigSmith). Every transfer records sourceSha256, rawInputSha256s, umPerPx calibration, and upstream audit status.',
          modes: {
            studio: { lang: 'shell', code: '# Insert → Link BioSuite Panel (auto-discovers running local apps)\n# Click Refresh All whenever an upstream gate, IC50 fit, or blot crop changes' },
            cli: { lang: 'shell', code: 'figsmith doctor --json\nfigsmith verify-handoff ./handoff_panel --strict-clean-sha256 --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "link_biosuite_panel",\n  "arguments": {\n    "documentId": "manuscript_fig3",\n    "rev": 2,\n    "nodeId": "panel_c",\n    "layerId": "main",\n    "originMm": [10, 12],\n    "widthMm": 62,\n    "heightMm": 48,\n    "selector": { "app": "pixelogy", "file": "microscopy/panel_c.png", "kind": "panel", "key": "panel_c" },\n    "dpi": 300,\n    "format": "png"\n  }\n}' },
            json: { lang: 'json', code: '{\n  "node": { "id": "panel_c", "type": "linked_panel", "sourceId": "panel_c", "widthMm": 62, "heightMm": 48 },\n  "provenance": {\n    "selector": { "app": "pixelogy", "file": "microscopy/panel_c.png", "kind": "panel", "key": "panel_c" },\n    "history": [{ "modality": "fluorescence", "sourceSha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "media": { "mime": "image/png", "umPerPx": 0.325 } }]\n  }\n}' },
          },
        },
        {
          title: '3-tier refresh cascade with integrity stop rule',
          desc: 'Refresh falls back cleanly from Live HTTP → Allowlisted Local CLI (zero shell expansion) → Verified Offline Cache (.figsmith-cache or .figsmithz), while stopping immediately on any tampered SHA-256 hash (FIG-011).',
          modes: {
            studio: { lang: 'shell', code: '# File → Export Portable Bundle (.figsmithz) to archive verified panel snapshots\n# Reviewer #2 FIG-011 & FIG-012 verify freshness and upstream audit rollups' },
            cli: { lang: 'shell', code: 'figsmith audit manuscript_fig3.figsmithz --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "refresh_linked_panels",\n  "arguments": {\n    "documentId": "manuscript_fig3",\n    "rev": 3,\n    "nodeIds": null\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "documentId": "manuscript_fig3",\n  "rev": 4,\n  "data": {\n    "items": [{ "nodeId": "panel_c", "state": "live", "before": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "after": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" }]\n  }\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-illustrator-export',
      category: 'Interop & Export',
      preset: 'PDF-1.7 · SVG · PLOS TIFF',
      time: '4 min',
      title: 'Illustrator, Artcraft, Inkscape & PLOS-PACE Export',
      summary: 'Move figures cleanly both ways between FigSmith and Adobe Illustrator, Artcraft, or Inkscape with named layers, Type-42 live text, and 100% PLOS-PACE compliant TIFFs (requires journalPreset: "plos-pace" for <= 10 MB auto DPI step-down).',
      templateId: 'ed02_nature_car_t_solid_tumor',
      thumbKind: 'export',
      steps: [
        {
          title: 'Copy as editable SVG or export named layers',
          desc: 'Press Cmd+Shift+C to copy clean named-layer SVG (data-name for Illustrator/Artcraft, inkscape:label for Inkscape/Affinity) without dumping raw XML into plain text. Exported Type-42 PDFs embed subsetted Arimo + STIX Two Math outlines so labels stay searchable and editable. For PLOS-PACE <= 10 MB auto DPI step-down, set journalPreset: "plos-pace".',
          modes: {
            studio: { lang: 'shell', code: '# Cmd+Shift+C → Copy as Editable SVG (Illustrator / Artcraft / Inkscape)\n# Cmd+C       → Native vector PDF + 300 DPI PNG (Keynote / PowerPoint)\n# Cmd+Shift+E → Export Hub (PDF, SVG, 300/600 DPI PNG, PLOS TIFF, EPS, PPTX)' },
            cli: { lang: 'shell', code: 'figsmith export fig4.figsmith --format svg --out fig4_illustrator.svg\nfigsmith export fig4.figsmith --format pdf --out fig4_nature.pdf\n# Set journalPreset: "plos-pace" for <= 10 MB PLOS-PACE auto DPI step-down\nfigsmith export fig4_plos.figsmith --format tiff --out fig4_plos.tif' },
            mcp: { lang: 'json', code: '{\n  "tool": "export_figure",\n  "arguments": {\n    "documentId": "fig4_plos",\n    "rev": 5,\n    "file": "exports/fig4_plos.tif",\n    "target": { "format": "tiff", "dpi": 600 },\n    "allowWarnings": false\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "documentId": "fig4_plos",\n  "rev": 5,\n  "preset": "plos-pace",\n  "target": { "format": "tiff", "dpi": 450 },\n  "errors": [],\n  "warnings": [{ "rule": "FIG-014", "severity": "warning", "code": "STEPPED_DOWN", "nodeIds": [], "boundsMm": null, "metrics": [{ "name": "bytes", "value": 9400568, "unit": "bytes", "relation": "observed", "limit": 10000000 }], "fix": null }],\n  "info": [],\n  "score": 98,\n  "status": "review"\n}' },
          },
        },
        {
          title: 'Bring custom Illustrator or Artcraft SVGs back safely',
          desc: 'Drop any custom .svg onto the canvas or paste with Cmd+V. FigSmith’s OWASP SVG firewall strips scripts, event handlers, foreignObject, and remote URIs while preserving original artist colors verbatim (style: "original").',
          modes: {
            studio: { lang: 'shell', code: '# Drag .svg from Finder/Explorer or paste with Cmd+V\n# Inspector → Switch between Original Artist Colors and Studio Harmonized' },
            cli: { lang: 'shell', code: '# External SVG QC confirms mm viewBox, valid XML, and 0 forbidden tags\nfigsmith audit fig4_custom_art.figsmith --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "generate_attribution_credit",\n  "arguments": {\n    "documentId": "fig4_custom_art",\n    "rev": 2\n  }\n}' },
            json: { lang: 'json', code: '{\n  "id": "custom_art_01",\n  "spdx": "CC0-1.0",\n  "zero_attribution_eligible": true,\n  "normalization_tier": "PreserveVerbatimSanitized"\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-motion-studio',
      category: 'Motion',
      preset: '16:9 · 1:1 · 9:16 · 30–60 fps',
      time: '4 min',
      title: 'Motion Studio Timelines & Video Abstracts',
      summary: 'Turn any static manuscript plate into a narrated talk movie or journal video abstract without altering a single millimeter of the underlying print artwork.',
      templateId: 'v3_motion_cart_synapse_killing_abstract',
      thumbKind: 'motion',
      steps: [
        {
          title: 'Apply a zero-AI auto-animate recipe or beat timeline',
          desc: 'Motion Studio writes a declarative top-level motion block into your .figsmith JSON. Pick from 4 offline recipes (Pathway Walkthrough, Panel-by-Panel Reveal, Zoom Spotlight Tour, Looping Abstract) or author individual beats with camera pans and connector draw-ons.',
          modes: {
            studio: { lang: 'shell', code: '# Motion Studio tab → Auto-Animate (4 offline recipes)\n# Presets: journal-abstract-16x9, talk-slide-16x9, tweet-16x9, social-square-1x1, reel-9x16' },
            cli: { lang: 'shell', code: 'figsmith audit car_t_abstract.figsmith --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "add_motion_beat",\n  "arguments": {\n    "documentId": "car_t_abstract",\n    "rev": 3,\n    "beat": {\n      "id": "b2_synapse",\n      "title": "Dual-antigen CAR recognition",\n      "caption": "CAR-T engages target tumor antigen.",\n      "startS": 3.5,\n      "endS": 8,\n      "camera": null,\n      "spotlight": { "nodeIds": ["car_t_cell", "tumor_target"], "dimOpacity": 0.25 }\n    }\n  }\n}' },
            json: { lang: 'json', code: '{\n  "motion": {\n    "version": 1,\n    "preset": "journal-abstract-16x9",\n    "durationS": 18,\n    "seamlessLoop": true,\n    "backdrop": "paper",\n    "citation": null,\n    "beats": [{ "id": "b2_synapse", "title": "Dual-antigen CAR recognition", "caption": "CAR-T engages target tumor antigen.", "startS": 3.5, "endS": 8, "camera": null, "spotlight": { "nodeIds": ["car_t_cell", "tumor_target"], "dimOpacity": 0.25 } }],\n    "tracks": []\n  }\n}' },
          },
        },
        {
          title: 'Validate continuity & export MP4 / WebP / GIF / WebM',
          desc: 'Run validate_motion to verify beat timing, seamless repeat continuity, safe margins, and CC-BY attribution lower-thirds before rendering.',
          modes: {
            studio: { lang: 'shell', code: '# Export Motion → MP4 (BT.709), Animated WebP, GIF, or WebM\n# Underlying print PDF export remains 100% static and untouched' },
            cli: { lang: 'shell', code: 'figsmith motion validate car_t_abstract.figsmith --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "validate_motion",\n  "arguments": {\n    "documentId": "car_t_abstract",\n    "rev": 4\n  }\n}' },
            json: { lang: 'json', code: '{\n  "valid": true,\n  "frameCount": 540,\n  "durationS": 18,\n  "creditCount": 0,\n  "issues": []\n}' },
          },
        },
      ],
    },
    {
      id: 'wt-ai-mcp-privacy',
      category: 'AI & MCP',
      preset: '38 MCP Tools · R-18 Shield',
      time: '5 min',
      title: 'BYO AI Copilot, 38 MCP Tools & 3-Tier Privacy Shield',
      summary: 'Connect Claude Code, Codex, Gemini CLI, Cursor, or offline Ollama over localhost MCP with $0 AI markup, proposal-branch review, and server-side pixel redaction.',
      templateId: 'ed04_cell_protac_ubiquitin_degradation',
      thumbKind: 'mcp',
      steps: [
        {
          title: 'Register MCP & install all 9 coding-agent skills',
          desc: 'One dry-run-first command registers FigSmith’s pure-Rust MCP server (38 tools, 7 prompts, 8 resources) with safe .bak backups. Pair with npx skills@latest add jameshyojaelee/FigSmith for all 9 modular agent skills.',
          modes: {
            studio: { lang: 'shell', code: '# Desktop Toolbar → Privacy Shield (Open Local / Metrics-Only / Air-Gapped)\n# Desktop HTTP MCP listens on http://127.0.0.1:47861/mcp with bearer auth' },
            cli: { lang: 'shell', code: 'npx @figsmith/cli install-agent --host all --dry-run\nnpx @figsmith/cli install-agent --host all\nnpx skills@latest add jameshyojaelee/FigSmith' },
            mcp: { lang: 'json', code: '{\n  "tool": "get_scene_summary",\n  "arguments": {\n    "documentId": "fig_protac",\n    "rev": 3\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "documentId": "fig_protac",\n  "rev": 3,\n  "data": {\n    "preset": "cell-2col",\n    "privacy": "open_local_default",\n    "zeroOnly": false,\n    "nodes": [{ "id": "panel_a", "type": "group", "bounds": { "x": 4, "y": 4, "w": 80, "h": 60 }, "link": null }]\n  }\n}' },
          },
        },
        {
          title: 'Enforce R-18 Privacy Shield for unpublished data',
          desc: 'Set FIGSMITH_PRIVACY_TIER=metrics_only_redaction to hard-block render_preview_png and simulate_cvd_preview (returning PRIVACY_PIXEL_REDACTED) whenever rasters or linked panels exist, or airgapped_local_only to block all cloud CLIs and allow only isolated local Ollama.',
          note: 'Security decisions are logged as metadata-only lines (zero pixels, zero user strings, zero absolute paths) to 0600 ~/.figsmith/privacy-audit.jsonl.',
          modes: {
            studio: { lang: 'shell', code: '# Proposal Branch workflow in Desktop Studio:\n# Inspect dashed AI bounds → Accept (1 atomic undo) or Reject' },
            cli: { lang: 'shell', code: 'FIGSMITH_PRIVACY_TIER=metrics_only_redaction figsmith mcp stdio\nFIGSMITH_PRIVACY_TIER=airgapped_local_only figsmith copilot detect --json' },
            mcp: { lang: 'json', code: '{\n  "tool": "run_reviewer_audit",\n  "arguments": {\n    "documentId": "fig_protac",\n    "rev": 3,\n    "target": { "format": "pdf", "dpi": null }\n  }\n}' },
            json: { lang: 'json', code: '{\n  "v": 1,\n  "error": {\n    "code": "PRIVACY_PIXEL_REDACTED",\n    "pointer": "",\n    "currentRev": 3\n  },\n  "report": null,\n  "suggestions": []\n}' },
          },
        },
      ],
    },
  ];

  /* --------------------------------------------------------------------------
     5. 8-Track Audited Public Validation Explorer (docs/public_validation_metrics.json)
     -------------------------------------------------------------------------- */
  var VALIDATION_TRACKS = [
    {
      id: 'track1',
      num: '01',
      short: 'Open-SVG Corpus & Firewall',
      badge: '15/15 BLOCKED',
      headline: '99.9% corpus · 100% blocked',
      bar: 0.9992,
      summary: 'Processed 1,271 real SVGs (1,200 catalog + 56 live unseen from PhyloPic v2, Reactome v99, Wikimedia Commons + 15 adversarial security/license/trademark attacks) plus 880 multi-theme harmonization passes at 14.4 SVGs/sec.',
      facts: [
        { k: 'Catalog pass rate', v: '1,199 / 1,200 (99.9%)' },
        { k: 'Unseen public SVGs', v: '56 / 56 (100%)' },
        { k: 'Adversarial bombs blocked', v: '15 / 15 (100%)' },
        { k: 'Median silhouette IoU', v: '1.000 (p10 0.994)' },
        { k: 'Themed runs passed', v: '880 / 880' },
        { k: 'Median before-recall', v: '1.000' },
      ],
    },
    {
      id: 'track2',
      num: '02',
      short: 'Bio-Geometry Stress',
      badge: '67/67 PASS',
      headline: '67 / 67 bio-geometry cases',
      bar: 1.0,
      summary: 'Stress-tested pure-Rust figsmith-bio primitives across 32 real RNA dot-bracket topologies (HIV-1 TAR, SARS-CoV-2 5′-UTR, SpCas9 sgRNA, pri-miRNAs), 20 real gene/plasmid loci (pUC19, AAV2, CAR-T, TP53), and 15 curved/closed lipid vesicles (r = 12–200 mm) with seam-spanning receptors.',
      facts: [
        { k: 'RNA single-branch', v: '30 / 30 passed' },
        { k: 'RNA multi-branch', v: '2 graceful UnsupportedTopology' },
        { k: 'Gene / plasmid tracks', v: '20 / 20 passed' },
        { k: 'Curved / closed vesicles', v: '15 / 15 passed' },
        { k: 'Panics / NaN / Inf', v: '0' },
        { k: 'External PDF & PNG QC', v: '22 PDFs · 22 PNGs' },
      ],
    },
    {
      id: 'track3',
      num: '03',
      short: 'PubChem BioAssay Plates',
      badge: '6/6 FORMATS',
      headline: '6 / 6 SBS formats (6–384w)',
      bar: 1.0,
      summary: 'Fetched 6 live PubChem PUG-REST BioAssays spanning 6-, 12-, 24-, 48-, 96-, and 384-well plates (AIDs 504332, 2551, 651635, 1996, 1409585, 1508612). Both continuous OKLab and categorical Okabe-Ito plates scored 100/100 with 0 FIG-004 findings, while both injected color traps were caught.',
      facts: [
        { k: 'SBS plate formats', v: '6, 12, 24, 48, 96, 384' },
        { k: 'Continuous OKLab gate', v: '6 / 6 pass (score 100)' },
        { k: 'Categorical Okabe-Ito', v: '6 / 6 pass (score 100)' },
        { k: 'Corrupted ramp trap', v: 'Caught (FIG-004)' },
        { k: 'Red/green adjacent trap', v: 'Caught (FIG-004)' },
        { k: 'Verified outputs', v: 'SVG, PDF, PNG (all 6)' },
      ],
    },
    {
      id: 'track4',
      num: '04',
      short: 'Reactome, Presets & Templates',
      badge: '95/95 PDF OK',
      headline: '10 pathways · 16 presets · 95 templates',
      bar: 1.0,
      summary: 'Composed 10 live Reactome pathways (TCR, RAF/MAPK, AKT, Apoptosis, Glycolysis, Cell Cycle, TLR4, IFN, DSB Repair, SARS-CoV-2), verified exact PDF MediaBox dimensions across all 16 journal presets, guarded 48×36 in poster raster memory, and exported all 95 starter templates cleanly.',
      facts: [
        { k: 'Reactome pathways', v: '10 / 10 (0 errors, score 100)' },
        { k: 'Journal presets MediaBox', v: '16 / 16 (0.0 pt error)' },
        { k: 'Starter templates PDF/SVG', v: '95 / 95 ok · 0 blocked' },
        { k: '48×36 Poster 600 DPI guard', v: 'Triggered cleanly (LIMIT)' },
        { k: 'Workflow & plate macros', v: 'Pass' },
        { k: 'Total validation time', v: '360.14 s · 1.8 GB repo' },
      ],
    },
    {
      id: 'track5',
      num: '05',
      short: 'Microscopy & External QC',
      badge: '8/8 TRAPS',
      headline: '8 / 8 traps · PLOS TIFF verified',
      bar: 1.0,
      summary: 'Tested 14 live CC0/PD Wikimedia microscopy/blot images across L, RGB, and RGBA modes with independent pypdf PDF-1.7, Clean SVG, and Pillow PLOS-PACE TIFF inspection, plus 8 injected failure traps including ZIP path traversal and D4 panel duplication.',
      facts: [
        { k: 'pypdf PDF-1.7 & MediaBox', v: '0.0 pt error · Arimo embedded' },
        { k: 'PLOS-PACE TIFF IFD', v: 'LZW(5) · Pred 2 · RGB · sRGB ICC' },
        { k: 'Auto DPI step-down', v: '450 DPI · 9.40 MB (<= 10 MB)' },
        { k: 'Clean SVG XML & mm box', v: 'Pass · 0 forbidden tags' },
        { k: 'Injected traps caught', v: '8 / 8 (FIG-001/3/4/6/9/10/13 + ZIP)' },
        { k: 'Color modes verified', v: 'L, RGB, RGBA' },
      ],
    },
    {
      id: 'track6',
      num: '06',
      short: 'PubMed Unicode Typography',
      badge: '65/65 PMIDS',
      headline: '65 / 65 selectable PubMed PDFs',
      bar: 1.0,
      summary: 'Rendered 65 live NCBI PubMed titles plus 12 wet-lab Unicode expressions (IC₅₀, ΔΔCt, µM, °C, CO₂, α-SMA⁺/CD8⁺, ⇌, →, ⊣, ±, ≥, ×10⁶ cells·mL⁻¹) through pure-Rust HarfRust shaping and verified text extraction via pypdf.',
      facts: [
        { k: 'PubMed PMIDs extracted', v: '65 / 65 via pypdf' },
        { k: 'Wet-lab Unicode tokens', v: '12 / 12 verified' },
        { k: 'Embedded fonts', v: 'Arimo + STIX Two Math' },
        { k: 'Unexpected FIG-002 hits', v: '0' },
        { k: 'CJK & emoji glyph traps', v: '2 / 2 caught (FIG-002)' },
        { k: 'Exported PDF sheets', v: '4' },
      ],
    },
    {
      id: 'track7',
      num: '07',
      short: 'Ontology & Wet-Lab Search',
      badge: '100% HIT · 0 LEAKS',
      headline: '98.0% P@1 · 0.629 ms p50',
      bar: 0.98,
      summary: 'Benchmarked 293 real Cell Ontology (CL), GO, MeSH, and wet-lab queries across all 8 packs (83,341 entries) and the 56,934-icon core hero pack, auditing 12 commercial brand terms for zero trademark leakage.',
      facts: [
        { k: 'All 8 packs (83,341)', v: '293 / 293 hits (100.0%)' },
        { k: 'Gold P@1 / Hit@5 / P@5', v: '98.0% / 98.0% / 98.0%' },
        { k: 'Latency (all 8 packs)', v: 'p50 0.629 ms · p99 12.015 ms' },
        { k: 'Core hero (56,934)', v: '98.0% hit · p50 0.186 ms' },
        { k: 'Brand terms audited', v: '12 commercial names' },
        { k: 'Trademark leaks', v: '0' },
      ],
    },
    {
      id: 'track8',
      num: '08',
      short: '38-Tool MCP, Privacy & Git',
      badge: '38/38 TOOLS',
      headline: '38 / 38 live MCP · 1-line diff',
      bar: 1.0,
      summary: 'Executed all 38 STDIO MCP tools, 7 prompts, and 8 resources end-to-end against real public data, verified .figsmithz stored ZIP round-tripping, proved 1-line git diff on a label edit, and confirmed both R-18 Privacy Shield boundaries.',
      facts: [
        { k: 'MCP tools executed', v: '38 / 38 unique' },
        { k: 'Prompts & resources', v: '7 / 7 prompts · 8 / 8 resources' },
        { k: 'Git diff (1 label edit)', v: '1 ins, 1 del (1-line diff)' },
        { k: 'Portable .figsmithz ZIP', v: 'Stored ZIP ok (4 entries)' },
        { k: 'Metrics-only redaction', v: 'PRIVACY_PIXEL_REDACTED' },
        { k: 'Air-gapped local only', v: 'PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED' },
      ],
    },
  ];

  /* --------------------------------------------------------------------------
     6. Searchable Reference Catalog (CLI | 38 MCP | 18 Presets | FIG Rules | Shortcuts)
     -------------------------------------------------------------------------- */
  var REFERENCE = {
    cli: [
      { sig: 'figsmith audit <file> [--format pdf|svg|png|tiff] [--fix] [--allow-resequence] [--json]', tag: 'Exit 4 gate', desc: 'Run deterministic Reviewer #2 preflight (FIG-001–FIG-015). Exits 4 on blocking errors or incomplete checks. --fix runs up to 2 bounded native auto-repair rounds.' },
      { sig: 'figsmith export <file> --out <path> [--format pdf|svg|ai-svg|png|tiff|eps|pptx|jpeg|webp] [--dpi N] [--cmyk] [--allow-warnings]', tag: 'Print output', desc: 'Export publication Type-42 PDF, Illustrator named-layer SVG (ai-svg), 300/600 DPI PNG, lossless PLOS-PACE TIFF, CMYK EPS/JPEG, or PPTX.' },
      { sig: 'figsmith render <dir-or-file> --format pdf,svg,png [--out-dir <dir>] [--prose <file>] [--strict-audit] [--depfile <path>] [--watch]', tag: 'Figures-as-Code', desc: 'Batch/incremental renderer for Quarto, Typst, LaTeX, and CI pipelines with strict Reviewer #2 gating.' },
      { sig: 'figsmith preflight-report <file> [--preset <slug>] [--require-handoff-v2] [--out report.json]', tag: 'osi.preflight/1', desc: 'Emit structured journal column preflight report (Nature, Science, Cell, PLOS bounds, DPI, font floor, CVD, handoff provenance). Exits 4 on failure.' },
      { sig: 'figsmith search <query> [--zero-only] [--limit 20] [--json]', tag: '83,341 entries', desc: 'Search installed .fspack icon catalogs by name, Hill molecular formula, or CL/GO/MeSH CURIEs.' },
      { sig: 'figsmith compose plate|pathway|workflow -i <req.json|-> [-o out.figsmith]', tag: 'Semantic macro', desc: 'Generate structured plates, pathways, or experimental workflows from closed JSON specifications.' },
      { sig: 'figsmith harness compose|repairs [args]', tag: 'Figure harness', desc: 'Run end-to-end figure harness composition and structured Reviewer #2 repair passes from the CLI.' },
      { sig: 'figsmith mcp stdio | figsmith mcp http [--port 47862] [--token-file <path>]', tag: '38 tools', desc: 'Run the pure-Rust MCP server over STDIO or authenticated localhost HTTP (:47862 fallback when Desktop holds :47861).' },
      { sig: 'figsmith install-agent --host all [--dry-run] [--json]', tag: 'MCP setup', desc: 'Register FigSmith MCP + SKILL.md across Claude Code, Claude Desktop, Codex, Cursor, Gemini CLI, Windsurf, VS Code, Antigravity, and Ollama with .bak backups.' },
      { sig: 'figsmith motion validate <file> [--json]', tag: 'Motion Studio', desc: 'Validate declarative motion timeline structure, beat timing, repeat continuity, and CC-BY attribution readiness.' },
      { sig: 'figsmith verify-handoff <dir> [--strict-clean-sha256] [--no-receipt]', tag: 'BioSuite v2', desc: 'Verify an osi-handoff-v2 Vault panel directory and print its cryptographic integrity summary.' },
      { sig: 'figsmith git-init [dir]', tag: 'Git diffs', desc: 'Configure .gitignore (.figsmith-cache/) and .gitattributes for clean 1-line .figsmith JSON diffs.' },
      { sig: 'figsmith copilot detect | run --provider <name> --prompt <text>', tag: 'BYO AI', desc: 'Detect local AI CLIs (claude, codex, gemini, ollama) and enforce R-18 Privacy Shield tier boundaries.' },
      { sig: 'figsmith doctor [--json] · figsmith info [--json]', tag: 'Diagnostics', desc: 'Verify bundled Arimo/STIX Two Math fonts, verified .fspack archives, BioSuite localhost peers, and build metadata.' },
    ],
    mcp: [
      { sig: 'search_icons', tag: 'R·I · V1', desc: 'Search verified icon packs by title, ontology CURIE (CL/GO/MeSH), or Hill formula; honors session zeroOnly lock.' },
      { sig: 'list_journal_presets', tag: 'R·I · V1', desc: 'Return all 18 immutable JournalSpec presets (including card-16x10 and card-4x5) in canonical order.' },
      { sig: 'create_journal_plate', tag: 'Write · V1', desc: 'Scaffold a new multi-panel plate (1..16 rows×cols) at exact physical journal millimeters.' },
      { sig: 'open_document', tag: 'Idem · V1', desc: 'Open a .figsmith or portable .figsmithz document under an explicit local read grant.' },
      { sig: 'get_scene_summary', tag: 'R·I · V1', desc: 'Return preorder node list, world millimeter AABBs, artboard spec, privacy tier, and linked panel states.' },
      { sig: 'save_document', tag: 'Write · V1', desc: 'Atomically write canonical .figsmith JSON or self-contained .figsmithz archive.' },
      { sig: 'place_icon', tag: 'Write · V1', desc: 'Place a verified catalog icon preserving aspect ratio, studio/original style, and inherited credit ledger.' },
      { sig: 'draw_membrane', tag: 'Write · V1', desc: 'Create a curvature-adaptive lipid bilayer along a cubic Bézier spine (1..256 segments).' },
      { sig: 'dock_receptor', tag: 'Write · V1', desc: 'Dock a sibling icon carrying a membrane_mid port at t ∈ [0, 1] with 0.1–20 mm lipid exclusion gap.' },
      { sig: 'draw_dna', tag: 'Write · V1', desc: 'Create a right-handed 130° major/minor-groove, 10.5 bp/turn B-DNA helix along an open cubic spine.' },
      { sig: 'create_microplate', tag: 'Write · V1', desc: 'Create an ANSI/SLAS 6/12/24/48/96/384-well microplate from inline wells or a bound SigCurve snapshot.' },
      { sig: 'draw_labware', tag: 'Write · V1', desc: 'Place generic unbranded tube, flask, beaker, syringe, or dish with fill fraction ∈ [0, 1].' },
      { sig: 'draw_shape', tag: 'Write · V1', desc: 'Place closed primitive rect, ellipse, or line using resolved theme Paint tokens.' },
      { sig: 'add_text_label', tag: 'Write · V1', desc: 'Add styled text runs (bold, italic, sub/super) shaped with bundled Arimo + STIX Two Math.' },
      { sig: 'connect_nodes', tag: 'Write · V1', desc: 'Route SBGN activation, inhibition (T-bar), catalysis, transport, binding, or bidirectional connectors between ports.' },
      { sig: 'add_scale_bar', tag: 'Write · V1', desc: 'Attach a calibrated nm/µm/mm scale bar to a verified LinkedPanelNode with umPerPx metadata.' },
      { sig: 'link_biosuite_panel', tag: 'Write · V1', desc: 'Link a granted pStash, FlowCyto, SigCurve, Pixelogy, or local evidence panel with SHA-256 verification.' },
      { sig: 'refresh_linked_panels', tag: 'Write · V1', desc: 'Execute the 3-tier refresh cascade (Live → Local CLI → Verified Cache) for bound panels.' },
      { sig: 'update_node', tag: 'Idem · V1', desc: 'Update one unlocked property (originMm, rotationDeg, scale, opacity, runs, fontPt, visible).' },
      { sig: 'delete_nodes', tag: 'Destr · V1', desc: 'Delete scene nodes (requires cascade: true for dependent connectors/bars; never deletes source files).' },
      { sig: 'align_distribute', tag: 'Idem · V1', desc: 'Align (>= 2) or distribute (>= 3) unlocked sibling nodes along union AABBs without negative gaps.' },
      { sig: 'apply_theme', tag: 'Idem · V1', desc: 'Harmonize figure across 7 Oklab palettes while protecting scientific colormaps and linked artwork.' },
      { sig: 'run_reviewer_audit', tag: 'R·I · V1', desc: 'Run all 15 deterministic Reviewer #2 checks (FIG-001–FIG-015) for the requested target export format.' },
      { sig: 'apply_audit_fixes', tag: 'Write · V1', desc: 'Apply safe native auto-fixes (font_floor, stroke_floor, resequence, isotropic) by exact fixId and re-audit.' },
      { sig: 'render_preview_png', tag: 'R·I · R-18', desc: 'Render 512–1024 px PNG preview (none/bounds/audit_highlights/grid) — hard-blocked under metrics_only_redaction.' },
      { sig: 'simulate_cvd_preview', tag: 'R·I · R-18', desc: 'Render Viénot/Brettel Protan/Deutan/Tritan or grayscale preview — hard-blocked under metrics_only_redaction.' },
      { sig: 'export_figure', tag: 'Write · V1', desc: 'Enforce final Reviewer #2 preflight and write SVG/PDF/PNG/TIFF + ATTRIBUTION.md locally.' },
      { sig: 'generate_attribution_credit', tag: 'R·I · V1', desc: 'Return deduplicated sorted credit lines and strictBanner flag for CC-BY-3.0 assets.' },
      { sig: 'list_motion_presets', tag: 'R·I · Motion', desc: 'List the 5 immutable Motion Studio video output presets (dimensions, fps, safe margins).' },
      { sig: 'configure_motion', tag: 'Idem · Motion', desc: 'Configure document motion preset, duration, repeat mode, backdrop, and optional citation lower-third.' },
      { sig: 'add_motion_beat', tag: 'Idem · Motion', desc: 'Upsert a narrative beat (start/end time, title, caption, camera frame, and spotlight target IDs).' },
      { sig: 'animate_nodes', tag: 'Idem · Motion', desc: 'Atomically assign declarative entrance, emphasis, or draw-on motion tracks to existing scene nodes.' },
      { sig: 'clear_motion', tag: 'Destr · Motion', desc: 'Remove the document motion timeline or selected node animation tracks without affecting static print layout.' },
      { sig: 'validate_motion', tag: 'R·I · Motion', desc: 'Validate motion beat structure, timing, repeat continuity, safe margins, and attribution readiness.' },
      { sig: 'preflight_report', tag: 'Idem · Preflight', desc: 'Evaluate and optionally write a structured osi.preflight/1 report for Nature, Science, Cell, or PLOS.' },
      { sig: 'add_data_plot', tag: 'Write · V4', desc: 'Insert a live DataBoundPlotNode (scatter, volcano, dot_plot, violin_box, kaplan_meier, dose_response, bar_points).' },
      { sig: 'add_protein', tag: 'Write · V4', desc: 'Insert a parametric 3D protein projection node from PDB or mmCIF coordinates (Ribbon, Goodsell, pLDDT).' },
      { sig: 'add_vector_path', tag: 'Write · V4', desc: 'Insert a cubic Bézier vector path with dash pattern, markers, variable width profile, or calligraphic nib.' },
    ],
    presets: [
      { sig: 'nature-1col', tag: '89 × 247 mm', desc: 'Nature single column · safe H 170 mm · min 5 pt / body 7 pt · lowercase bold 8 pt (a, b, c) · 300–600 DPI.' },
      { sig: 'nature-2col', tag: '183 × 247 mm', desc: 'Nature double column · safe H 170 mm · min 5 pt / body 7 pt · lowercase bold 8 pt (a, b, c) · 300–600 DPI.' },
      { sig: 'science-1col', tag: '57 × 225 mm', desc: 'Science single column · safe H 220 mm · min 5 pt / body 7 pt · uppercase bold 9 pt (A, B, C) · 300–600 DPI.' },
      { sig: 'science-compact-1col', tag: '55 × 225 mm', desc: 'Science compact single column · safe H 220 mm · min 5 pt / body 7 pt · uppercase bold 9 pt.' },
      { sig: 'science-2col', tag: '121 × 225 mm', desc: 'Science two column · safe H 220 mm · min 5 pt / body 7 pt · uppercase bold 9 pt (A, B, C).' },
      { sig: 'science-3col', tag: '184 × 225 mm', desc: 'Science full three column · safe H 220 mm · min 5 pt / body 7 pt · uppercase bold 9 pt (A, B, C).' },
      { sig: 'cell-1col', tag: '85 × 234 mm', desc: 'Cell single column · safe H 200 mm · min 6 pt / body 7 pt · uppercase bold 12 pt (A, B, C).' },
      { sig: 'cell-2col', tag: '174 × 234 mm', desc: 'Cell double column · safe H 200 mm · min 6 pt / body 7 pt · uppercase bold 12 pt (A, B, C).' },
      { sig: 'cell-graphical-abstract', tag: '101.6 × 101.6 mm', desc: 'Cell graphical abstract · fixed 1200×1200 px at 300 DPI · min 6 pt · uppercase 12 pt.' },
      { sig: 'elsevier-graphical-abstract', tag: '112.4 × 45.0 mm', desc: 'Elsevier graphical abstract banner · fixed 1328×531 px at 300 DPI · min 6 pt · uppercase 10 pt.' },
      { sig: 'pnas', tag: '178 × 225 mm', desc: 'PNAS two-column figure · min 6 pt / body 8 pt · uppercase bold 10 pt · 300–600 DPI.' },
      { sig: 'elife', tag: '180 × 200 mm', desc: 'eLife full-width figure · min 6 pt / body 7 pt · uppercase bold 10 pt · 300–600 DPI.' },
      { sig: 'plos-pace', tag: '66.8–190.5 × 222.3 mm', desc: 'PLOS PACE · default 132.1 mm (range 66.8–190.5 mm) · min 8 pt / body 10 pt · 300–600 DPI · <= 10 MB lossless white RGB TIFF.' },
      { sig: 'nih-r01', tag: '190.5 × 254.0 mm', desc: 'NIH R01 grant figure (7.5 × 10 in) · min 7 pt / body 9 pt · uppercase 10 pt · 300 DPI.' },
      { sig: 'biorxiv', tag: '180 × 230 mm', desc: 'bioRxiv / medRxiv preprint figure · min 6 pt / body 7 pt · uppercase 9 pt · 300–600 DPI.' },
      { sig: 'poster-48x36', tag: '1219.2 × 914.4 mm', desc: 'Conference poster (48 × 36 in) · min 18 pt / body 30 pt · uppercase 36 pt · 150–300 DPI (with 600 DPI memory guard).' },
      { sig: 'card-16x10', tag: '180 × 112.5 mm', desc: 'Widescreen launch & talk card (16:10) · min 8 pt / body 12 pt · uppercase 18 pt · 150–254 DPI.' },
      { sig: 'card-4x5', tag: '120 × 150 mm', desc: 'Portrait visual summary card (4:5) · min 8 pt / body 12 pt · uppercase 18 pt · 150–254 DPI.' },
    ],
    rules: [
      { sig: 'FIG-001 · Effective type size', tag: 'Auto --fix (font_floor)', desc: 'Checks true scaled print size (fontPt × worldScale) against journal floor (5–8 pt), including text inside linked SVGs.' },
      { sig: 'FIG-002 · Glyph coverage', tag: 'Author action', desc: 'Verifies every Unicode character against bundled Arimo + STIX Two Math via pure-Rust HarfRust shaping.' },
      { sig: 'FIG-003 · Raster resolution & stretch', tag: 'Author (DPI) / isotropic', desc: 'Checks effective print DPI of microscopy/gel rasters (>= 300 DPI) and flags non-isotropic aspect stretching.' },
      { sig: 'FIG-004 · Color-vision safety', tag: 'Theme swap (author)', desc: 'Computes CIEDE2000 ΔE under Protanopia, Deuteranopia, and Tritanopia simulation plus red/green adjacency.' },
      { sig: 'FIG-005 · Label overlap & clipping', tag: 'Author layout', desc: 'Detects shaped text bounding-box collisions, obscured labels, and clipped text near panel margins.' },
      { sig: 'FIG-006 · Journal page geometry', tag: 'Author layout', desc: 'Checks artboard width, maximum height ceiling, bleed bounds, and out-of-page geometry.' },
      { sig: 'FIG-007 · Panel letters & grid', tag: 'Opt-in --allow-resequence', desc: 'Audits row-major panel sequence (a,b,c vs A,B,C), badge pt size, and sub-millimeter column/row jitter.' },
      { sig: 'FIG-008 · Line weight & contrast', tag: 'Auto --fix (stroke_floor)', desc: 'Flags < 0.25 pt hairline errors and < 0.5 pt thin-stroke warnings (lifted to 0.5 pt by --fix) plus low-contrast labels on tinted backgrounds.' },
      { sig: 'FIG-009 · Microscopy scale bars', tag: 'Author action', desc: 'Ensures fluorescence, histology, and EM panels carry calibrated µm/nm scale bars (never invents calibration from DPI).' },
      { sig: 'FIG-010 · Licenses & credits', tag: 'Credit ledger (no --fix)', desc: 'Audits visible and hidden placements across the credit ledger and enforces CC-BY-3.0 strict attribution notices.' },
      { sig: 'FIG-011 · Linked media integrity', tag: 'Refresh link', desc: 'Verifies SHA-256 digests and flags stale or missing upstream BioSuite and local evidence panels.' },
      { sig: 'FIG-012 · Upstream audit rollup', tag: 'Source sync', desc: 'Rolls up audit findings emitted by upstream pStash, FlowCyto, SigCurve, and Pixelogy panels.' },
      { sig: 'FIG-013 · Image integrity scan', tag: 'Author review', desc: 'Pure-Rust whole-panel exact SHA-256 and 8-orientation dihedral (D4) near-duplicate screening across rasters.' },
      { sig: 'FIG-014 · Target format compliance', tag: 'Target step-down', desc: 'Verifies format-specific rules: lossless white RGB PLOS TIFF <= 10 MB, Type-42 text, zero foreignObject.' },
      { sig: 'FIG-015 · Distortion, crossings & caption', tag: 'Route / edit', desc: 'Checks plot aspect distortion (> 3%), excessive connector crossings (> 4/panel), and caption letter completeness.' },
    ],
    shortcuts: [
      { sig: 'Cmd+I / Cmd+Shift+I', tag: 'Library', desc: 'Search 76,934 web icons (name, ontology, Hill formula) / expand 6-column full catalog browser.' },
      { sig: 'M / D / L / F', tag: 'Bio-Primitives', desc: 'Lipid Bilayer brush (M), Right-handed 130° B-DNA brush (D), SBGN Connector (L), Panel Frame (F).' },
      { sig: 'V / A / P / B / I', tag: 'Vector Craft', desc: 'Select (V), Direct Select anchors (A), Bézier Pen (P), Freehand Brush (B), Style Eyedropper (I).' },
      { sig: 'R / O / T', tag: 'Shapes & Text', desc: 'Rounded Rectangle (R), Ellipse (O), Scientific Text label (T).' },
      { sig: 'Cmd+Shift+B', tag: 'Expand', desc: 'Non-destructive Break Apart / Expand any icon, bilayer, B-DNA, or microplate into editable paths.' },
      { sig: 'Cmd+G / Cmd+Shift+G / Cmd+D', tag: 'Arrange', desc: 'Group, Ungroup, and Duplicate selection with exact physical millimeter offsets.' },
      { sig: 'Cmd+1 / Cmd+0 / Cmd+R', tag: 'Scale & Guides', desc: 'True 100% physical print scale (Cmd+1), Zoom to Fit (Cmd+0), Toggle millimeter rulers & guides (Cmd+R).' },
      { sig: 'Arrows / Shift+Arrows / Alt+Arrows', tag: 'Nudge', desc: 'Nudge 0.1 mm (Arrows), 1.0 mm (Shift+Arrows), or 0.01 mm micro-nudge (Alt+Arrows).' },
      { sig: 'Cmd+Shift+R / Cmd+Shift+E', tag: 'Preflight & Export', desc: 'Run Reviewer #2 preflight (FIG-001–FIG-015) / open Export Hub (PDF, SVG, PNG, PLOS TIFF).' },
      { sig: 'Cmd+Shift+C / Cmd+C', tag: 'Vector Copy', desc: 'Copy Editable Named-Layer SVG (Illustrator/Inkscape) / Native Vector PDF + 300 DPI PNG (Keynote/PPT).' },
      { sig: 'Cmd+K / Cmd+N / Cmd+Z', tag: 'Core', desc: 'Open Command Palette (Cmd+K), New Figure with journal preset (Cmd+N), Atomic Undo/Redo (Cmd+Z / Cmd+Shift+Z).' },
    ],
  };

  /* --------------------------------------------------------------------------
     7. Honest "When to Use Something Else" + Migration Table + FAQ
     -------------------------------------------------------------------------- */
  var ALTERNATIVES = [
    {
      title: 'Painterly journal cover art & airbrush illustration',
      body: 'Use Adobe Illustrator, Artcraft, Inkscape, or Procreate for freehand painterly shading and cover art — then paste clean SVG straight back into FigSmith for journal plates and preflight.',
    },
    {
      title: 'Atomic molecular dynamics & cryo-EM map fitting',
      body: 'Use ChimeraX or PyMOL for density map fitting, electrostatics, and docking trajectories. FigSmith’s 3D Protein node is built for crisp publication vector ribbons, Goodsell silhouettes, and pLDDT callouts.',
    },
    {
      title: 'Heavy statistical modeling & raw FCS/plate analysis',
      body: 'Run differential expression, gating, curve fitting, and image quantification in R, Python, FlowCyto, SigCurve, or Pixelogy — then bind the resulting CSVs or live panels into FigSmith at 0.000 mm drift.',
    },
    {
      title: 'Freeform team whiteboarding',
      body: 'Use Excalidraw or Miro for loose brainstorming. Switch to FigSmith once a diagram needs physical millimeters, vetted scientific icons, and Reviewer #2 print guarantees.',
    },
  ];

  var MIGRATIONS = [
    {
      from: 'BioRender',
      pain: 'Subscription export lock-in, opaque cloud files, license restrictions on free tiers, manual font/DPI checks.',
      move: 'Open MIT Desktop/Web Studio with 76,934 web icons (83,341 across 8 packs), toggle Zero-Attribution CC0 mode (75,816 web icons), version canonical .figsmith JSON in Git, and run deterministic Reviewer #2 preflight.',
    },
    {
      from: 'Adobe Illustrator',
      pain: 'Manual lipid/DNA drawing, no biological preflight rules, tedious multi-panel re-numbering when columns change.',
      move: 'Keep Illustrator for bespoke cover art — use FigSmith for parametric bilayers, 130° B-DNA, live BioSuite/CSV plots, and Reviewer #2, then hand off via Cmd+Shift+C or named-layer SVG/Type-42 PDF.',
    },
    {
      from: 'Inkscape / Affinity',
      pain: 'No built-in vetted biomedical icon catalog, manual journal column specs, manual CVD & PLOS-PACE TIFF prep.',
      move: 'Export SVG carrying inkscape:groupmode="layer" and inkscape:label natively, or import existing Inkscape SVGs through FigSmith’s OWASP sanitizer with original colors preserved.',
    },
    {
      from: 'PowerPoint / Keynote',
      pain: 'Slide-pixel scaling shrinks labels below 5 pt in print, lossy raster screenshots, broken Greek symbols in PDF.',
      move: 'Draft directly in physical millimeters with Arimo + STIX Two Math Type-42 PDF, and paste crisp vector slides back into Keynote/PowerPoint via Cmd+C or export editable PPTX.',
    },
  ];

  var FAQS = [
    {
      q: 'How does FigSmith prevent AI-hallucinated organelles and panel-to-panel drift?',
      a: 'FigSmith’s AI copilot never generates pixels or raw SVG markup. It operates strictly through 38 closed-schema MCP tools inside the deterministic Rust vector engine: parametric bio-primitives (bilayers, 130° B-DNA, microplates), SHA-256-pinned catalog icons from the 76,934-icon web library (83,341 across 8 packs), live data plots, and 3D protein projections. Every edit stages on an isolated proposal branch for human review.',
    },
    {
      q: 'What does figsmith audit --fix repair automatically versus what needs the author?',
      a: 'By design, --fix repairs only safe, deterministic mechanical rules automatically: raising editable undersized labels to minFontPt + 1 pt (FIG-001), restoring non-isotropic raster aspect stretch (FIG-003 isotropic, never upscaling low DPI), lifting hairline strokes to 0.5 pt (FIG-008), and optionally resequencing panel letters with --allow-resequence (FIG-007). Scientific integrity decisions — relinking a 72 DPI microscopy scan at >= 300 DPI (FIG-003), choosing a colorblind-safe palette (FIG-004), calibrating a µm scale bar (FIG-009), or resolving duplicate microscopy panels (FIG-013) — require explicit author action.',
    },
    {
      q: 'How are the 41,000 chemical structures & inorganic schematics validated?',
      a: 'The chemistry collection pairs 39,400 RDKit-depicted IUPAC 2006 organic/biochemical SMILES structures (100.0% valid SMILES, strict CIP R/S and E/Z stereochemistry, Fixed-H constitutional and IUPAC GR-2.1.2 explicit heteroatom H, 0 duplicates) with 1,600 typed inorganic and coordination schematics (including 120 18-π metalloporphyrins), all searchable by name or Hill molecular formula.',
    },
    {
      q: 'Why does macOS show a warning on the unsigned open-source DMG?',
      a: 'MIT releases are reproducible open-source builds verified via SHA256SUMS.txt. Install via curl -fsSL https://jameshyojaelee.github.io/FigSmith/install.sh | sh, or after dragging FigSmith.app to /Applications run xattr -cr /Applications/FigSmith.app (or System Settings → Privacy & Security → Open Anyway).',
    },
    {
      q: 'Can I publish commercially or file patents without attribution obligations?',
      a: 'Yes. FigSmith software is MIT-licensed (0% GPL/LGPL/AGPL/NC/SA in core crates), and 55,816 of the 56,934 core hero icons plus all 20,000 V3 icons are CC0-1.0 or US-Gov-PD. Turn on Zero-Attribution Mode in the Icons bar to restrict search, templates, and MCP placements strictly to zero-attribution assets. When CC-BY-3.0 Servier icons are used, Reviewer #2 generates the exact credit line automatically.',
    },
    {
      q: 'Why does Web Studio mark some Reviewer #2 rules as incomplete instead of pass?',
      a: 'FigSmith never fakes a passing check. If a rule requires native local-filesystem hashing or HarfRust font inspection unavailable inside a browser sandbox, Reviewer #2 reports status: incomplete with the exact reason. Run Desktop Studio or figsmith audit figure.figsmith --json before final submission.',
    },
  ];

  NS.data = {
    MEDIA_REELS: MEDIA_REELS,
    QUICKSTART_SURFACES: QUICKSTART_SURFACES,
    CHOOSER_GOALS: CHOOSER_GOALS,
    CHOOSER_SURFACES: CHOOSER_SURFACES,
    CHOOSER_ROUTES: CHOOSER_ROUTES,
    WALKTHROUGHS: WALKTHROUGHS,
    VALIDATION_TRACKS: VALIDATION_TRACKS,
    REFERENCE: REFERENCE,
    ALTERNATIVES: ALTERNATIVES,
    MIGRATIONS: MIGRATIONS,
    FAQS: FAQS,
  };
})();
