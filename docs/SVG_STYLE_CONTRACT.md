# FigSmith — SVG Style Contract & Security Firewall (v1.0)

**Status:** Binding Specification (Enforces Adversarial Rulings `R-02`, `R-05`, `R-16`, `R-17`)  
**Applies To:** `crates/figsmith-svg`, `crates/figsmith-ingest`, all `.fspack` icon packs, and runtime third-party SVG imports.

---

## 1. Fail-Closed Legal & Provenance Gate (`R-17`)

Every ingested icon MUST carry a verified SPDX identifier before entering the pipeline.

### 1.1 SPDX Allowlist vs. Hard Denylist
- **Zero-Attribution Tier (`zero_attribution_eligible: true`):** `CC0-1.0`, `PDM-1.0`, `US-Gov-PD` (NIH NIAID BioArt Collection 1 ONLY — **943** assets; never Collection 2 HRA!).
- **Permissive Attribution Tier (`zero_attribution_eligible: false`):** `MIT`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-4.0` (includes Reactome v99, SciDraw CC-BY, NIH BioArt Collection 2 HRA — 28 assets, Servier SMART official), `CC-BY-3.0` (Bioicons Servier subset — triggers **non-dismissible UI attribution warning** because CC-BY 3.0 has no 30-day cure period!).
- **Hard-Rejected (Zero Exceptions):** `CC-BY-SA-3.0`, `CC-BY-SA-4.0`, `CC-BY-NC-*`, `CC-BY-ND-*`, `GPL-*`, `LGPL-*`, `AGPL-*`, `MPL-*`, `Proprietary`, `Unknown`.

### 1.2 Trademark & Brand Hardware Denylist (`trademark_denylist.toml`)
Reject any icon depicting software/corporate logos (`PyTorch`, `TensorFlow`, `Jupyter`, `Python`, `Rust`, `R`, `Keras`, `Colab`, `Julia`, `Galaxy`, `PubChem`, `GEO`, `nf-core`, `OpenMM`, `NVIDIA`, `GitHub`, `Docker`) or branded lab-instrument trade dress (`10x Chromium`, `Illumina`, `MiSeq`, `NovaSeq`, `PacBio`, `Nanopore`, `MinION`, `Eppendorf`, `BD FACSAria`, `Fortessa`, `CytoFLEX`, `Agilent`, `QuantStudio`, `NanoDrop`, `Zeiss`, `Leica`, `Nikon`, `Olympus`, `Bio-Rad`, `Tecan`). Brand terms may exist strictly as **invisible search synonyms** mapped to clean generic unbranded labware SVGs.

### 1.3 Append-Only Provenance Schema (`manifest.v1.json`)
To satisfy **CC-BY 4.0 Section 3(a)(1)(B)** (*retain an indication of any previous modifications*), modifications MUST be stored as an append-only array, never overwritten:
```json
{
  "id": "bioart_000010_t_cell",
  "title": "T Cell",
  "source": "niaid_bioart",
  "source_url": "https://bioart.niaid.nih.gov/bioart/10",
  "author": "NIAID Visual & Medical Arts",
  "spdx": "US-Gov-PD",
  "zero_attribution_eligible": true,
  "normalization_tier": "HarmonizePreserveShading",
  "sha256_raw": "...",
  "sha256_norm": "...",
  "modifications_history": [
    "Ingested verbatim from NIAID BioArt source",
    "FigSmith v1.0: stripped XML metadata, normalized viewBox to 128x128, tokenized semantic palette"
  ],
  "tags": ["t-cell", "lymphocyte", "immune-cell", "CL:0000084"]
}
```

---

## 2. Untrusted SVG Security Firewall (`R-16`)

Executed in pure Rust (`roxmltree 0.21`) **BEFORE** `usvg 0.51` touches any bytes:

| Check | Hard Limit / Rule | Failure Action |
| :--- | :--- | :--- |
| Decompressed raw size | `<= 2 MiB` (zip/svgz bomb guard `<= 25 MiB` stream cap) | Reject (`RawSizeExceeded`) |
| XML DTD / Entity declarations | `<!DOCTYPE`, `<!ENTITY` | Reject (`DtdDisallowed`) |
| XML nesting depth | `<= 64` | Reject (`DepthExceeded`) |
| Total raw XML elements | `<= 8,000` (after stripping `<metadata>` / Adobe/Inkscape editor nodes) | Reject (`NodeCountExceeded`) |
| **SVG `<use>` Billion-Laughs DAG Guard** | Traverse `<use href/xlink:href="#id">` graph; detect any cycle, chain depth **`> 4`**, or transitive expanded node count **`> 2,000`** | Reject (`UseExpansionBomb`) |
| Active / scriptable tags | `<script>`, `<foreignObject>`, `<iframe/object/embed/audio/video>`, `<animate*>`, `<set>` | Reject (`ForbiddenElement`) |
| Event handlers & unsafe URIs | Any `on*` attribute; `javascript:` / `vbscript:` (after stripping CSS `/*...*/` comments & whitespace); external `http(s)://` or `file://` `href`/`url(...)` | Reject (`UnsafeUriOrHandler`) |
| Embedded rasters | `<image>` elements with `data:image/*` base64 PNG/JPEG | Reject by default (`EmbeddedRasterDisallowed`) |
| `usvg::Options` sandbox | `resources_dir: None`, disabled `image_href_resolver`, `default-features = false` | Compile-time enforced |

---

## 3. Canonical Geometry & Coordinate Grid (`R-05`)

- **Canonical ViewBox:** Tight rendered bounding box computed from `usvg 0.51` transformed cubic paths (`tiny_skia_path::Path::compute_tight_bounds()`, expanded by half stroke width) — **NEVER trusting sloppy upstream `viewBox` attributes!**
- **Canonical Sizing:**
  - Standard aspect (`0.5 <= w/h <= 2.0`): inscribed inside **`116 × 116`** safe box centered in **`viewBox="0 0 128 128"`** (`pad = 6.0` on all sides).
  - Elongated aspect (receptors, syringes, linear chromosomes, DNA segments): minor axis normalized so major axis caps at **`256`** while keeping safe margin `6.0` (e.g., `256 × 128` or `128 × 256`) so elongated icons never shrink to unreadable slivers.
- **Namespace & ID Isolation:** Strip XML namespace prefixes (`<ns0:svg>` → `<svg>`), strip Adobe/Inkscape/Sodipodi `<metadata>`/`<namedview>` bloat, and namespace all `<defs>` IDs (`clipPath`, `linearGradient`, `radialGradient`, `mask`) with a deterministic 8-hex prefix (`fs_<hash8>_<id>`) so pasting 200 icons onto one canvas never collides `#a` or `#SVGID_1_`.

---

## 4. Four-Tier Non-Destructive Visual Cohesion Engine (`R-16`)

To avoid mangling complex shaded organs, CPK chemistry, or translucent labware, every icon is classified deterministically into one of **4 Normalization Tiers** (and FigSmith always preserves the clean sanitized vector so users can toggle `Studio Harmonized` vs. `Original Artist Style` non-destructively):

| Tier | Trigger Criteria | Geometry & Stroke Rules | Color & Shading Rules |
| :--- | :--- | :--- | :--- |
| **`HarmonizeFull`** | Clean flat/semi-flat icons (`<= 120` paths, `<= 3` hue clusters, no CPK/anatomy preserve tag, no translucent glass) | Unified optical stroke target **`1.55 px`** (band `1.25–2.0 px` on 128-grid via power-law compression `γ = 0.45`). Eligible opaque unstroked silhouettes (`opacity >= 0.75`, `<= 8` islands, area `>= 25 px²`) may receive a subtle dark contour keyline. | Full Oklab Hue-Dominant Clustering ($d = \sqrt{0.20\Delta L^2 + \Delta a^2 + \Delta b^2}$) into semantic tokens (`--bio-fill-primary`, `--bio-fill-secondary`, `--bio-fill-accent`, `--bio-stroke`) preserving relative luminance deltas $(\Delta L_i)$ for 1-click theme recoloring. |
| **`HarmonizePreserveShading`** | Detailed organs, cells, or models with intentional anatomical gradients/shading (e.g., Servier hearts/cells, NIAID shaded cells) | Canonical `128×128` tight bbox + stroke floor normalization (fixes Servier `0.116 px` hairline collapse up to **`>= 0.9 px`** while preserving hierarchy). **NO `i_overlay` outer keyline on gradients/glass/halos.** | Preserves original gradient geometry (decimating redundant stops `> 8` via 1D-RDP) while mapping gradient stop base hues into semantic palette tokens so icons shift harmoniously across themes without losing 3D anatomical cues. |
| **`CompositeMultiSlot`** | Rich multi-organelle or pathway scenes (`> 120` paths or `4–6` distinct hue clusters) | Tight canonical bbox + stroke floor `>= 0.85 px` + `<defs>` ID namespacing. | Expands palette to `k <= 6` semantic slots (`--bio-slot-1..6`) so distinct organelles remain visually distinguishable. |
| **`PreserveVerbatimSanitized`** | CPK chemical structures, arterial/venous red-blue anatomy, stippled textures, high-complexity illustrations (`> 400` paths), OR any icon tripped by the Vision-QA / SSIM Kill Switch | Tight canonical `128×128` bbox + security firewall + metadata strip + `<defs>` ID namespacing ONLY. | Preserves exact scientifically meaningful colors verbatim (`recolorable: false` default, opt-in hue shift only). |

### Automated Before-vs-After Kill Switch
1. Render **Before** (sanitized verbatim at `256×256` on `#FFFFFF` and `#111827`) and **After** (normalized at `256×256` on `#FFFFFF` and `#111827`) using `resvg 0.51.0`.
2. Compute structural silhouette IoU (`alpha > 0.1` overlap `>= 0.94`) and luminance SSIM (within tier bounds: `>= 0.88` for `HarmonizePreserveShading`, `>= 0.97` for `PreserveVerbatimSanitized`).
3. If geometry clips, vanishes, loses >6% silhouette IoU, or fails dark/light contrast readability (`< 3%` visible ink pixels), **automatically downgrade the icon to `PreserveVerbatimSanitized`** and flag it on the contact sheet for Vision-QA review!

---

## 5. Journal Color Themes & Smart Anchor Ports

- **Built-In Oklab Themes:** `FigSmith Editorial` (`editorial`), `Classic` (`classic`), `Nature Pastel` (`nature-pastel`), `Cell Vibrant` (`cell-vibrant`), `Okabe-Ito CVD-Safe` (`okabe-ito`, verified under Viénot/Brettel simulation), `Monochrome Print` (`monochrome`), and `Dark Presentation` (`dark-presentation`).
- **Smart Anchor Ports:** Every normalized icon records 4–8 deterministic snap ports in `manifest.v1.json` (cardinal bbox contacts `N/S/E/W` projected onto actual opaque path boundaries via raycast, plus optional domain-specific `membrane_mid`, `extracellular`, `intracellular` ports for transmembrane receptors).

---

<sub><strong>License:</strong> MIT (core workspace: `0%` GPL, LGPL, AGPL, MPL-2.0, CC-BY-NC, CC-BY-SA). All third-party product names are trademarks of their respective owners. FigSmith is an independent open-source project and is not affiliated with or endorsed by any commercial vendor.</sub>
