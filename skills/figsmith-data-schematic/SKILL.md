---
name: figsmith-data-schematic
description: Combine empirical plots and verified biomedical artwork in FigSmith. Use for source-linked data, individual observations, CC0 schematics and PDB, mmCIF or AlphaFold projections.
---

# Data and schematic panels

Keep the empirical panel, explanatory schematic and structural model separately labeled. Establish the measured endpoint, units, independent sampling unit, exclusions, transformations and plotted denominator. Preserve source files and scripts.

## Choose the representation

Check the installed scene schema and MCP tool registry before using `DataBoundPlotNode`, `ParametricProteinNode`, or `VectorPathNode`. The 38-tool MCP server exposes `add_data_plot`, `add_protein`, and `add_vector_path` alongside the 35 core static and motion tools. Use the following plot names as design choices. Only serialize node types and plot identifiers the installed schema accepts.

| Plot | Required checks |
| --- | --- |
| `scatter` | Paired rows, x/y units, scale and missing pairs |
| `volcano` | Effect direction, log base, raw versus adjusted probability, zero handling and thresholds |
| `dot_plot` | Separate legends for size and color, including denominators |
| `violin_box` | Group counts, distribution settings, quartiles, whiskers and observations |
| `kaplan_meier` | Time origin, event code, censoring, risk counts and interval definition |
| `dose_response` | Dose units, replicates, controls and source of any fitted curve |
| `bar_points` | Individual observations, summary statistic, error definition and independent n |

Where native binding is unavailable, keep an approved upstream plot via `link_biosuite_panel` for a supported source, or import its verified vector rendition as static artwork. Identify which route was used. Never describe an imported path as live data. Do not synthesize points from aggregates or fit a curve silently.

For linked evidence, reconcile `sourceSha256` to the source artifact, `rawInputSha256s` to input files, `reproScriptSha256` to the script when present and `media.sha256` to the rendition. For static imports keep equivalent provenance alongside the scene. Stop on mismatches. Recompute representative plotted values from the data and reconcile all group counts.

## Add the schematic and structure

```sh
figsmith search "ribosome" --zero-only --limit 10 --json
```

For CC0-only artwork, check each result's `spdx` equals `CC0-1.0`. Use only returned IDs with the correct organism, state, compartment and orientation. Place via `place_icon`. Distinguish measured relationships from proposed mechanisms.

Use `add_protein` (MCP) or Studio's `parametric_protein` node for pure-Rust projection of supplied PDB or mmCIF coordinates, including AlphaFold predictions. Record the structure ID, version, file hash, chain, residue numbering and model provenance. Preserve the camera quaternion, zoom and pinned residues. Use `alphafold_plddt` only when the supplied values encode prediction confidence. Never interpret experimental temperature factors as pLDDT or imply binding from projected proximity.

Run `figsmith audit fig1.figsmith --format pdf --json`. Compare the final axes, individual marks, legends and residue labels to the sources. Report static versus live panels, source hashes, unmatched records and unverified claims.
