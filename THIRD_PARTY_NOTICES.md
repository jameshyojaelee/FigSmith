# Third-Party Notices & Attributions — FigSmith

FigSmith's source code is licensed under the **MIT License** ([`LICENSE`](LICENSE)).
In strict compliance with **Rulings R-01, R-02, R-04, and R-17**, FigSmith bundles zero GPL, LGPL, AGPL, CC-BY-NC, or CC-BY-SA code or assets, and isolates all upstream Tauri v2 desktop shell crates under a two-tier `cargo-deny` policy.

---

## 1. Bundled Unmodified Open Fonts (`SIL OFL-1.1`, Ruling R-04)

FigSmith bundles **exactly two unmodified `SIL OFL-1.1` font families** (never subsetted and never renamed, preserving all copyright notices and Reserved Font Names verbatim):

1. **Arimo** (`Regular`, `Bold`, `Italic`, `BoldItalic`)
   - **Location:** `assets/fonts/arimo/`
   - **Upstream:** <https://github.com/googlefonts/Arimo> (`fonts/ttf/`)
   - **License:** SIL Open Font License, Version 1.1 (`assets/fonts/arimo/OFL.txt`)
   - **Reserved Font Names (RFN):** None
   - **Copyright:** Copyright 2020–2026 The Arimo Project Authors

2. **STIX Two Math** (`Regular`)
   - **Location:** `assets/fonts/stix-two-math/`
   - **Upstream:** <https://github.com/stipub/stixfonts> (release `v2.13b171`, `fonts/static_ttf/STIXTwoMath-Regular.ttf`)
   - **License:** SIL Open Font License, Version 1.1 (`assets/fonts/stix-two-math/OFL.txt`)
   - **Reserved Font Name (RFN):** `"TM Math"` (preserved unmodified; file is neither subsetted nor renamed)
   - **Copyright:** Copyright 2001–2021 The STIX Fonts Project Authors. STIX Fonts™ is a trademark of The Institute of Electrical and Electronics Engineers, Inc.

---

## 2. Core Rust Dependencies & Internal `usvg 0.51 → krilla 0.8.2` Bridge (Rulings R-01, R-02)

All crates in the root workspace (`crates/*`) are strictly verified under `/deny.toml` to use permissive licenses only (`MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Zlib`, `CC0-1.0`, `Unicode-3.0`, `BSL-1.0`, `Unlicense`):

- **`usvg` (`0.51`) & `resvg` (`0.51`)** — `Apache-2.0 OR MIT` (<https://github.com/linebender/resvg>)
- **`fontdb` (`0.24`, `default-features = false`)** — `MIT` (<https://github.com/linebender/resvg>)
- **`krilla` (`0.8.2`, `default-features = false, features = ["raster-images"]`)** — `MIT OR Apache-2.0` (<https://github.com/LaurenzV/krilla>). `crates/figsmith-pdf` implements a lean internal `usvg 0.51 → krilla 0.8.2` bridge inspired by upstream `krilla-svg` (`MIT OR Apache-2.0`, Copyright Laurenz Stampfl & contributors) while avoiding `usvg 0.47` and `memmap2`.
- **`ruzstd` (`0.9.1`)** — `MIT` (<https://github.com/KillingSpark/zstd-rs>) — pure-Rust Zstandard decompression for `.fspack` archives across Desktop, CLI, and Web Studio WASM.
- **`kurbo` (`0.13`)** — `Apache-2.0 OR MIT` (<https://github.com/linebender/kurbo>)
- **`rstar` (`0.14`)** — `MIT OR Apache-2.0` (<https://github.com/georust/rstar>)

---

## 3. Desktop Shell Two-Tier License Isolation (Ruling R-02)

The standalone Tauri v2 desktop wrapper in `apps/desktop/src-tauri/` is audited separately by `apps/desktop/src-tauri/deny.toml`. It permits only the five audited upstream `tauri` / `wry` / `dirs` transitive `MPL-2.0` crates (`cssparser`, `cssparser-macros`, `dtoa-short`, `selectors`, `option-ext`) under MPL-2.0 §3.3 Larger Work compatibility with MIT, plus Linux platform GTK bindings when targeting Linux. Zero `MPL-2.0` or copyleft crates exist in the core Rust workspace or Web Studio WASM bundle.

---

## 4. Open Biological SVG Icon Corpus (Rulings R-05, R-17)

V1.0 icon packs (`.fspack`) strictly enforce a fail-closed license firewall (`0%` `CC-BY-NC`, `CC-BY-SA`, `ND`, `GPL`, or trademarked hardware/software logos) and preserve append-only `modifications_history` per CC-BY 4.0 §3(a)(1)(B):

- **NIH NIAID BioArt** — Collection 1: `Public Domain` (US Government work, zero-attribution eligible); Collection 2 (Human Reference Atlas): `CC-BY-4.0` (strictly separated; never tagged zero-attribution eligible).
- **Reactome v99 Icon Library** — `CC-BY-4.0` (<https://reactome.org/icon-lib>).
- **Health Icons** — `CC0-1.0` (<https://github.com/resolvetosavelives/healthicons>).
- **SciDraw** — `CC0-1.0` and `CC-BY-4.0` vector drawings only (<https://scidraw.io>).
- **Bioicons (Firewall-Filtered)** — Permissive subset (`MIT`, `CC0-1.0`, `CC-BY-3.0`, `CC-BY-4.0`; Servier Medical Art `CC-BY-3.0` / `CC-BY-4.0` with non-dismissible attribution flags for `CC-BY-3.0`). All `CC-BY-SA` assets and trademarked logos are rejected at ingestion.
