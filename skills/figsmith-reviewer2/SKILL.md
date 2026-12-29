---
name: figsmith-reviewer2
description: "Run FigSmith Reviewer #2 preflight on a manuscript figure, interpret FIG-001 through FIG-015, repair eligible findings and enforce strict CI output."
---

# Reviewer #2

Use the saved revision and exact export target. Confirm the document preset with `list_journal_presets`. Nature, Cell, Science and PLOS PACE have native presets. For NEJM or Lancet, record the supplied journal requirements separately unless the installed registry exposes an exact preset. Disclose any proxy preset and unresolved checks.

```sh
figsmith audit fig1.figsmith --format pdf --json
```

For SVG/PDF omit DPI. For raster use the requested integer DPI, for example `figsmith audit fig1.figsmith --format tiff --dpi 600 --json`. The MCP equivalent is `run_reviewer_audit` with `documentId`, current `rev` and `target` such as `{"format":"pdf","dpi":null}`.

## Verify the report

Match document, revision, preset and target. Require each rule exactly once in `checks`. Separate `complete`, `not_applicable` and `incomplete` from the findings in `errors`, `warnings` and `info`. A completed check can still have errors.

| Rules in order | Inspect |
| --- | --- |
| FIG-001 to FIG-004 | Type size, glyph coverage, raster DPI/aspect, categorical color |
| FIG-005 to FIG-008 | Text overlap/clipping, page bounds, panel letters/grid, strokes/contrast |
| FIG-009 to FIG-012 | Calibrated bars, credits, source integrity, upstream audits |
| FIG-013 to FIG-015 | Whole-panel exact & D4 near-duplicate screening, target/size budget, distortion/connectors/caption |

An audit exits 4 for `blocked` or `incomplete` and 0 for both `review` and `pass`. Treat any other nonzero exit as a failed invocation. Never infer success from a score, absent output or missing scanner. Independently trace labels, plotted values, scale and scientific claims to the supplied evidence.

## Repair and recheck

Only with edit authorization, use an expendable plain copy beside the source so relative links survive. `figsmith audit candidate.figsmith --format pdf --fix --json` attempts up to two rounds and may overwrite the copy (pass `--allow-resequence` only if panel letter resequencing is explicitly authorized). Portable archives are not rewritten. Reopen and audit the on-disk copy without `--fix`.

For selective MCP repairs, pass only current finding fix IDs to `apply_audit_fixes`. Supported actions are `font_floor`, `stroke_floor`, `resequence` and `isotropic`. Check locks, panel references and data geometry first. Discard stale IDs after each change. Stop after two rounds, a regression, no improvement or a missing source.

```sh
figsmith render fig1.figsmith --format pdf --strict-audit --prose manuscript.qmd --out-dir build --json
```

Use the accepted file and actual manuscript. Strict rendering also fails on warnings. Exit 4 means the audit or prose gate failed. Reject any nonzero build, even if an older output exists. Report each remaining rule, affected IDs, measured value, threshold and required evidence. Only mark a visual check done if the proof was actually inspected.
