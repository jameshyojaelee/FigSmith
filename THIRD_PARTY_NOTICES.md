# Third-Party Notices & Attributions — FigSmith

FigSmith's source code is licensed under the **MIT License** ([`LICENSE`](LICENSE)).
In strict compliance with **Rulings R-01, R-02, R-04, and R-17**, FigSmith bundles zero GPL, LGPL, AGPL, CC-BY-NC, or CC-BY-SA code or assets, and isolates all upstream Tauri v2 desktop shell crates under a two-tier `cargo-deny` policy.

---

## 1. Bundled Unmodified Open Fonts (`SIL OFL-1.1`, Ruling R-04)

FigSmith bundles **exactly two unmodified `SIL OFL-1.1` font families** (never subsetted and never renamed, preserving all copyright notices and Reserved Font Names verbatim):

1. **Arimo** (`Regular`, `Bold`, `Italic`, `BoldItalic`)
   - **Location:** `assets/fonts/arimo/` (`Arimo-Regular.ttf`, `Arimo-Bold.ttf`, `Arimo-Italic.ttf`, `Arimo-BoldItalic.ttf`)
   - **Upstream:** <https://github.com/googlefonts/Arimo> (`fonts/ttf/`)
   - **License:** SIL Open Font License, Version 1.1 (verbatim copy at [`assets/fonts/arimo/OFL.txt`](assets/fonts/arimo/OFL.txt))
   - **Reserved Font Names (RFN):** None
   - **Verbatim Copyright Notice:** `Copyright 2026 The Arimo Project Authors (https://github.com/googlefonts/Arimo)`

2. **STIX Two Math** (`Regular`)
   - **Location:** `assets/fonts/stix-two-math/` (`STIXTwoMath-Regular.ttf`)
   - **Upstream:** <https://github.com/stipub/stixfonts> (release `v2.13b171`, `fonts/static_ttf/STIXTwoMath-Regular.ttf`)
   - **License:** SIL Open Font License, Version 1.1 (verbatim copy at [`assets/fonts/stix-two-math/OFL.txt`](assets/fonts/stix-two-math/OFL.txt))
   - **Reserved Font Name (RFN):** `"TM Math"` (preserved unmodified; file is neither subsetted nor renamed)
   - **Verbatim Copyright Notice:** `Copyright 2001-2021 The STIX Fonts Project Authors (https://github.com/stipub/stixfonts), with Reserved Font Name "TM Math". STIX Fonts™ is a trademark of The Institute of Electrical and Electronics Engineers, Inc.`

---

## 2. Core Rust Dependencies & Internal `usvg 0.51 → krilla 0.8.2` Bridge (Rulings R-01, R-02)

All crates in the root workspace (`crates/*`) are strictly verified under `/deny.toml` to use permissive licenses only (`MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `ISC`, `Zlib`, `CC0-1.0`, `Unicode-3.0`, `BSL-1.0`, `Unlicense`):

- **`usvg` (`0.51`) & `resvg` (`0.51`)** — `Apache-2.0 OR MIT` (<https://github.com/linebender/resvg>)
- **`fontdb` (`0.24`, `default-features = false`)** — `MIT` (<https://github.com/linebender/resvg>)
- **`krilla` (`0.8.2`, `default-features = false, features = ["raster-images"]`)** — `MIT OR Apache-2.0` (<https://github.com/LaurenzV/krilla>). `crates/figsmith-pdf` implements a lean internal `usvg 0.51 → krilla 0.8.2` bridge derived from `krilla-svg 0.8.1` (`MIT OR Apache-2.0`, author Laurenz Stampfl & contributors) while avoiding `usvg 0.47` and `memmap2`.
- **`ruzstd` (`0.9.1`)** — `MIT` (<https://github.com/KillingSpark/zstd-rs>) — pure-Rust Zstandard decompression for `.fspack` archives across Desktop, CLI, and Web Studio WASM.
- **`kurbo` (`0.13`)** — `Apache-2.0 OR MIT` (<https://github.com/linebender/kurbo>)
- **`rstar` (`0.14`)** — `MIT OR Apache-2.0` (<https://github.com/georust/rstar>)

### Upstream License Notice — `krilla-svg 0.8.1` (`crates/figsmith-pdf`)

`crates/figsmith-pdf` is derived from `krilla-svg 0.8.1` (<https://github.com/LaurenzV/krilla/tree/main/crates/krilla-svg>), dual-licensed under the MIT License or the Apache License, Version 2.0, at your option:

#### MIT License

```text
Copyright (c) Laurenz Stampfl and contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

#### Apache License, Version 2.0 Notice

```text
Copyright Laurenz Stampfl and contributors

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```

---

## 3. Desktop Shell Two-Tier License Isolation (Ruling R-02)

The standalone Tauri v2 desktop wrapper in `apps/desktop/src-tauri/` is audited separately by `apps/desktop/src-tauri/deny.toml`. It permits only the five audited upstream `tauri` / `wry` / `dirs` transitive `MPL-2.0` crates (`cssparser`, `cssparser-macros`, `dtoa-short`, `selectors`, `option-ext`) under MPL-2.0 §3.3 Larger Work compatibility with MIT, plus Linux platform GTK bindings when targeting Linux. Zero `MPL-2.0` or copyleft crates exist in the core Rust workspace or Web Studio WASM bundle.

---

## 4. Frontend Dependencies (Web Studio & Desktop UI)

Production JavaScript dependencies bundled into `apps/web/dist` (verified via `package-lock.json`; `0%` GPL, LGPL, AGPL, CC-BY-NC, or CC-BY-SA):

- **`react` (`^19.1.0`) & `react-dom` (`^19.1.0`)** — `MIT` (<https://github.com/facebook/react>, Copyright © Meta Platforms, Inc. and affiliates)
- **`lucide-react` (`^0.545.0`)** — `ISC` (<https://github.com/lucide-icons/lucide>, Copyright © Lucide Contributors)

---

## 5. Open Biological SVG Icon Corpus (Rulings R-05, R-17)

V1.0 icon packs (`.fspack`) strictly enforce a fail-closed license firewall (`0%` `CC-BY-NC`, `CC-BY-SA`, `ND`, `GPL`, or trademarked hardware/software logos) and preserve append-only `modifications_history` per CC-BY 4.0 §3(a)(1)(B):

- **NIH NIAID BioArt** (<https://bioart.niaid.nih.gov>, NIAID Visual & Medical Arts) — Collection 1: `US-Gov-PD` (US Government Public Domain, zero-attribution eligible); Collection 2 (Human Reference Atlas): `CC-BY-4.0` (<https://creativecommons.org/licenses/by/4.0/>; strictly separated and never tagged zero-attribution eligible).
- **Reactome v99 Icon Library** (<https://reactome.org/icon-lib>, Reactome Consortium) — `CC-BY-4.0` (<https://creativecommons.org/licenses/by/4.0/>).
- **Health Icons** (<https://github.com/resolvetosavelives/healthicons>, Resolve to Save Lives / Health Icons contributors) — icon assets licensed `CC0-1.0` (<https://creativecommons.org/publicdomain/zero/1.0/>; zero-attribution eligible).
- **SciDraw** (<https://scidraw.io>, Federico Claudi & SciDraw contributors) — vector SVG drawings licensed `CC0-1.0` or `CC-BY-4.0` (<https://creativecommons.org/licenses/by/4.0/>; raster-only entries excluded).
- **Bioicons (Firewall-Filtered)** (<https://bioicons.com>, <https://github.com/duerrsimon/bioicons>, Simon Dürr & community contributors) — permissive subset (`MIT`, `CC0-1.0`, `CC-BY-4.0`, `CC-BY-3.0`), including **Servier Medical Art** (<https://smart.servier.com>) licensed under `CC-BY-3.0` (<https://creativecommons.org/licenses/by/3.0/>; triggers FigSmith's non-dismissible attribution warning because CC-BY 3.0 has no 30-day automatic cure period) and `CC-BY-4.0`. All `CC-BY-SA` assets, embedded raster payloads, and trademarked logos are rejected at ingestion.
