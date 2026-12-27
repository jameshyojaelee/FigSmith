---
name: figsmith-graphical-abstract
description: Create a single-comparison FigSmith graphical abstract for Cell, Nature or Science, then optionally animate the approved scene in Motion Studio for wide, square or vertical output.
---

# Graphical abstract and motion

Write one supported comparison in a sentence. Identify the reference, change and observed outcome. Give both conditions the same scale, orientation and visual treatment. Reserve the focal accent for the difference. Use direct labels and keep hypotheses distinct from measured outcomes.

## Verify the still

Query `list_journal_presets` for the exact target. FigSmith's `cell-graphical-abstract` is **1200 × 1200 px at 300 DPI**, or 101.6 × 101.6 mm. For Nature or Science, obtain the explicit abstract dimensions for the article type. Their column presets do not define graphical abstract dimensions. Never reuse another journal's pixel preset by default.

Convert each requested pixel dimension to mm with `px × 25.4 / 300`. For a 300 DPI PNG use the matching canvas and inspect the actual output dimensions. If the requested canvas cannot be represented exactly, report the mismatch before delivery.

```sh
figsmith audit abstract.figsmith --format png --dpi 300 --json
figsmith export abstract.figsmith --out abstract.png --format png --dpi 300 --json
```

Check the smallest labels, single reading order, contrast, credits and edges at final size. Preserve the accepted still separately.

## Add optional Motion Studio beats

1. On a copy, inspect `get_scene_summary` and `list_motion_presets`. Select `journal-abstract-16x9` for 16:9, `social-square-1x1` for 1:1 or `reel-9x16` for 9:16. Use the preset's safe margins.
2. Call `configure_motion` with the current `documentId` and `rev`, preset, duration (1 to 120 seconds), loop choice, backdrop and a verified citation or null. Use the latest revision after every change.
3. Use `add_motion_beat` for ordered, non-overlapping intervals showing context, comparison and outcome. With `animate_nodes` provide complete tracks for existing node IDs. Reveal or highlight the measured result without inventing intermediate data, kinetics or causality. Keep scale bars attached, the base art unchanged and credits visible.
4. Run `validate_motion`. Save the motion copy and run `figsmith motion validate abstract-motion.figsmith --json`. Confirm a timeline exists and review timing, cropping, loop continuity and credits in Studio. Use Studio for video export. The CLI command validates the timeline only.

Report the still's measured pixels and DPI, selected motion preset, duration, validation status and which files were actually exported.
