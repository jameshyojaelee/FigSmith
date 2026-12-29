---
name: figsmith-attribution-repro
description: Prepare FigSmith attribution, CC0-only artwork, portable .figsmithz archives and reproducible Quarto or Typst manuscript builds. Use for source integrity and publication handoff.
---

# Credits, archive and rebuild

## Check rights and provenance

Start with `figsmith search "neuron" --zero-only --json` or `search_icons` with `zeroOnly` enabled. The zero-attribution filter also permits eligible public-domain assets. For strictly CC0 work, require `spdx` equal to `CC0-1.0` on every artwork record, including hidden placements. Review external media separately. Preserve all existing notices until a replacement has been approved and verified.

Match each placed icon to its credit record. Retain ID, source URL, author, SPDX license, `sha256_raw`, `sha256_norm`, `sha256_verbatim`, `modifications_history` and notice. Verify each digest against the corresponding bytes when available. Record missing originals explicitly. Check linked source and rendition hashes separately.

Run `generate_attribution_credit`. Preserve required CC-BY notices, the CC-BY-3.0 banner, modification history and embedded credits. Check FIG-010 through FIG-012. For a credited export verify that the sidecar exists and is nonempty.

```sh
figsmith export fig1.figsmith --format pdf --out fig1.pdf --json
```

Compare `fig1.pdf.ATTRIBUTION.md` with the ledger when credit text is present. A successful export receipt alone cannot verify the sidecar.

## Archive the accepted revision

Use `save_document` with current `documentId` and `rev`, a granted new `file` ending in `.figsmithz` and `portable` true. Keep the editable `.figsmith`, source data, scripts and permissions alongside the archive as appropriate. Do not assume the bundle includes upstream raw data. Reopen the archive in an isolated authorized workspace, check for unresolved resources and compare the rebuilt figure with the accepted output.

```sh
figsmith render fig1.figsmithz --format pdf --strict-audit --out-dir proof --json
```

## Rebuild the manuscript

Use the source checkout for the integrations. A skills-only install may lack those files. Resolve the actual project paths before running a build.

- **Quarto**. The shipped filter is in `plugins/quarto`. If vendoring it under `extensions/quarto/figsmith`, verify `_extension.yml` and `figsmith.lua` there. Install both in the manuscript's `_extensions/figsmith/`, enable `filters: [figsmith]`, reference the scene in a Markdown image and keep strict auditing enabled. Check the rendered caption, alternative text and panel references.
- **Typst**. The shipped helper is `plugins/typst/lib.typ`. If vendored into `packages/typst/figsmith`, adjust the import to the actual file. Precompile SVG with `figsmith render` (`--out-dir build/figures` when setting `out-dir: "build/figures"`, or beside the source when `out-dir` is omitted) and use `#import "plugins/typst/lib.typ": figsmith-figure` with `#figsmith-figure("figures/fig1.figsmith", format: "svg", out-dir: "build/figures")` in a project rooted at the checkout. Confirm the sidecar resolves inside that project.

```sh
figsmith render figures/ --format pdf,svg --strict-audit --prose manuscript.qmd --depfile build/figures.d --out-dir build --json
figsmith render figures/ --format svg --strict-audit --prose manuscript.typ --out-dir build/figures --json
```

Run the applicable command with the real manuscript, then compile it in its native toolchain. Fail the build on nonzero exit. Record the CLI version, pack hashes, input and output SHA-256 values, build manifest, credits and archive reopen result. Report any difference on a clean rebuild.
