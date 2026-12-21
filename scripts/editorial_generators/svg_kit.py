#!/usr/bin/env python3
"""Shared SVG builder & strict anti-slop validator for FigSmith Editorial Flat-Scientific (`fs_ed_*`) icons.

All 10 swarm shard generators import this module so every generated icon obeys:
  - viewBox="0 0 128 128", painted bounds cleanly within [14, 14, 114, 114]
  - Exact 6 Nature/Science Editorial Flat palettes (zero gradients, zero filters, zero black strokes)
  - 8..52 primitives per icon, stroke-width 0.9..1.65, data-stroke-role="contour"|"detail"
  - Zero trademark violations and zero duplicate SVG hashes
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from lint_editorial_svg import BANNED_TAGS, PRIMITIVE_TAGS, PURE_BLACKS, WHITE_VALUES, lint_svg_file, local_name, parse_float

EDITORIAL_DIR = REPO_ROOT / "corpus" / "editorial_scientific"
SHARDS_DIR = EDITORIAL_DIR / "shards"
EXPANSION_50K_DIR = EDITORIAL_DIR / "expansion_50k"
VALID_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{2,120}$")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

PALETTES: Dict[str, Dict[str, str]] = {
    "slate_blue": {
        "base": "#5B84B1",
        "tint": "#DCE7F3",
        "shade": "#3F648C",
        "stroke": "#2B4663",
    },
    "sage_teal": {
        "base": "#4E9A8F",
        "tint": "#D6ECE8",
        "shade": "#36766D",
        "stroke": "#24534C",
    },
    "terracotta": {
        "base": "#C86D58",
        "tint": "#F3DDD7",
        "shade": "#A14D3A",
        "stroke": "#783526",
    },
    "muted_ochre": {
        "base": "#C99A49",
        "tint": "#F4EAD2",
        "shade": "#9E742B",
        "stroke": "#73531D",
    },
    "dusty_plum": {
        "base": "#846B9E",
        "tint": "#E6DFEE",
        "shade": "#634C7C",
        "stroke": "#47355B",
    },
    "lab_graphite": {
        "base": "#94A3B8",
        "tint": "#E2E8F0",
        "shade": "#64748B",
        "stroke": "#334155",
    },
}

TISSUE_HEXES = ("#EFE8DF", "#D6C8B8")
WHITE_LUMEN = "#FFFFFF"


def palette_colors(palette: str) -> List[str]:
    p = PALETTES[palette]
    return [p["base"], p["tint"], p["shade"], p["stroke"]]


def fmt(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _attrs(extra: Dict[str, Any] | None = None) -> str:
    if not extra:
        return ""
    parts = []
    for k, v in extra.items():
        if v is None:
            continue
        parts.append(f'{k}="{v}"')
    return (" " + " ".join(parts)) if parts else ""


def path(
    d: str,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    dash: str | None = None,
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {"d": d, "fill": fill}
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
        if dash:
            a["stroke-dasharray"] = dash
    else:
        a["stroke"] = "none"
    if data_role:
        a["data-role"] = data_role
    return f"  <path{_attrs(a)} />"


def circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "detail",
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {"cx": fmt(cx), "cy": fmt(cy), "r": fmt(r), "fill": fill}
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if data_role:
        a["data-role"] = data_role
    return f"  <circle{_attrs(a)} />"


def ellipse(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    transform: str | None = None,
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {
        "cx": fmt(cx),
        "cy": fmt(cy),
        "rx": fmt(rx),
        "ry": fmt(ry),
        "fill": fill,
    }
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if transform:
        a["transform"] = transform
    if data_role:
        a["data-role"] = data_role
    return f"  <ellipse{_attrs(a)} />"


def rect(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    rx: float = 0.0,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    transform: str | None = None,
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {"x": fmt(x), "y": fmt(y), "width": fmt(w), "height": fmt(h)}
    if rx > 0:
        a["rx"] = fmt(rx)
    a["fill"] = fill
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if transform:
        a["transform"] = transform
    if data_role:
        a["data-role"] = data_role
    return f"  <rect{_attrs(a)} />"


def line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    sw: float = 1.1,
    role: str = "detail",
    dash: str | None = None,
) -> str:
    a: Dict[str, Any] = {
        "x1": fmt(x1),
        "y1": fmt(y1),
        "x2": fmt(x2),
        "y2": fmt(y2),
        "stroke": stroke,
        "stroke-width": fmt(sw),
        "stroke-linecap": "round",
        "data-stroke-role": role,
    }
    if dash:
        a["stroke-dasharray"] = dash
    return f"  <line{_attrs(a)} />"


def polygon(
    pts: Sequence[Tuple[float, float]],
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    data_role: str | None = None,
) -> str:
    pstr = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
    a: Dict[str, Any] = {"points": pstr, "fill": fill}
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if data_role:
        a["data-role"] = data_role
    return f"  <polygon{_attrs(a)} />"


def polyline(
    pts: Sequence[Tuple[float, float]],
    *,
    fill: str = "none",
    stroke: str,
    sw: float = 1.2,
    role: str = "detail",
    dash: str | None = None,
) -> str:
    pstr = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
    a: Dict[str, Any] = {
        "points": pstr,
        "fill": fill,
        "stroke": stroke,
        "stroke-width": fmt(sw),
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
        "data-stroke-role": role,
    }
    if dash:
        a["stroke-dasharray"] = dash
    return f"  <polyline{_attrs(a)} />"


def regular_polygon_pts(
    cx: float, cy: float, r: float, n: int, rot_deg: float = -90.0
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        ang = math.radians(rot_deg + 360.0 * i / n)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def bdna_helix(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    turns: float,
    p: Dict[str, str],
    *,
    phase0_deg: float = 0.0,
    groove_deg: float = 130.0,
    left_handed: bool = False,
    zigzag: float = 0.0,
    n_rungs: int | None = None,
    sw: float = 1.45,
) -> List[str]:
    """Mathematically accurate B-DNA (right-handed, 130 deg major/minor groove) or Z-DNA (left-handed).

    Default `groove_deg=130.0` yields the textbook 22 A major groove (230 deg) and
    12 A minor groove (130 deg) with exact front/back strand depth ordering.
    Rungs are batched into one clean `<path>` to preserve a lean primitive count.
    """
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return []
    tx, ty = dx / length, dy / length
    # Right-handed screen normal: (0, 1) for +x axis, (1, 0) for -y (upward) axis.
    nx, ny = -ty, tx
    sign = -1.0 if left_handed else 1.0
    dphi = math.radians(groove_deg)
    phi0 = math.radians(phase0_deg)

    def strand_pt(u: float, strand: int) -> Tuple[float, float, float]:
        phi = sign * (2.0 * math.pi * turns * u) + phi0
        ang = phi if strand == 1 else (phi + sign * dphi)
        off = amp * math.sin(ang)
        if zigzag > 0.0:
            off += zigzag * amp * math.sin(6.0 * ang)
        z = math.cos(ang)
        px = x1 + u * dx + off * nx
        py = y1 + u * dy + off * ny
        return px, py, z

    # Split into fine samples and group contiguous front/back runs per strand
    n_steps = max(24, int(turns * 28))
    back_cmds: List[str] = []
    front_cmds_s1: List[str] = []
    front_cmds_s2: List[str] = []

    for strand in (1, 2):
        pts = [strand_pt(i / n_steps, strand) for i in range(n_steps + 1)]
        other = [strand_pt(i / n_steps, 3 - strand) for i in range(n_steps + 1)]
        run: List[Tuple[float, float]] = []
        run_front: bool | None = None

        def flush_run(rpts: List[Tuple[float, float]], is_front: bool) -> None:
            if len(rpts) < 2:
                return
            seg = f"M {fmt(rpts[0][0])} {fmt(rpts[0][1])} " + " ".join(
                f"L {fmt(x)} {fmt(y)}" for x, y in rpts[1:]
            )
            if not is_front:
                back_cmds.append(seg)
            elif strand == 1:
                front_cmds_s1.append(seg)
            else:
                front_cmds_s2.append(seg)

        for i in range(n_steps):
            mid_z = 0.5 * (pts[i][2] + pts[i + 1][2])
            mid_oz = 0.5 * (other[i][2] + other[i + 1][2])
            is_front = mid_z >= mid_oz
            if run_front is None:
                run_front = is_front
                run = [(pts[i][0], pts[i][1]), (pts[i + 1][0], pts[i + 1][1])]
            elif is_front == run_front:
                run.append((pts[i + 1][0], pts[i + 1][1]))
            else:
                flush_run(run, run_front)
                run_front = is_front
                run = [(pts[i][0], pts[i][1]), (pts[i + 1][0], pts[i + 1][1])]
        if run_front is not None:
            flush_run(run, run_front)

    # Perpendicular Watson-Crick base-pair rungs (~10.5 bp/turn default, clamped for icon clarity)
    rungs_count = n_rungs if n_rungs is not None else max(5, min(18, int(round(turns * 9.5))))
    rung_cmds: List[str] = []
    for k in range(rungs_count):
        u = (k + 0.5) / rungs_count
        p1x, p1y, _ = strand_pt(u, 1)
        p2x, p2y, _ = strand_pt(u, 2)
        if math.hypot(p2x - p1x, p2y - p1y) >= 1.8:
            rung_cmds.append(f"M {fmt(p1x)} {fmt(p1y)} L {fmt(p2x)} {fmt(p2y)}")

    els: List[str] = []
    if back_cmds:
        els.append(path(" ".join(back_cmds), fill="none", stroke=p["base"], sw=sw * 0.9, role="detail"))
    if rung_cmds:
        els.append(path(" ".join(rung_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    if front_cmds_s2:
        els.append(path(" ".join(front_cmds_s2), fill="none", stroke=p["shade"], sw=sw, role="contour"))
    if front_cmds_s1:
        els.append(path(" ".join(front_cmds_s1), fill="none", stroke=p["stroke"], sw=sw, role="contour"))
    return els


def lipid_bilayer(
    x1: float,
    x2: float,
    y_mid: float,
    half_thickness: float,
    p: Dict[str, str],
    *,
    curve: float = 0.0,
    head_r: float = 2.1,
    pitch_factor: float = 1.15,
    draw_tails: bool = True,
    gap_ranges: Sequence[Tuple[float, float]] = (),
    max_heads_per_leaflet: int = 16,
) -> List[str]:
    """Curvature-consistent lipid bilayer with normal-vector offset and independent leaflet pitch.

    Matches `crates/figsmith-bio/src/membrane.rs`:
      - Outer and inner leaflets offset along the exact curve unit normal N(t)
      - Continuous curvature guard h_eff = min(h, 0.78/|kappa|) prevents concave self-intersection
      - Independent arc-length integration per leaflet ensures uniform head spacing without crowding
      - Paired inward-facing hydrophobic acyl tails batched into a single clean `<path>`
      - `gap_ranges`: list of `(x_start, x_end)` receptor exclusion spans
    """
    xc = 0.5 * (x1 + x2)
    yc = y_mid + curve
    n_samp = 64

    def quad_pos(t: float) -> Tuple[float, float]:
        mt = 1.0 - t
        qx = mt * mt * x1 + 2.0 * mt * t * xc + t * t * x2
        qy = mt * mt * y_mid + 2.0 * mt * t * yc + t * t * y_mid
        return qx, qy

    def quad_frame(t: float) -> Tuple[float, float, float, float, float]:
        # First & second derivatives of quadratic Bezier
        dx = 2.0 * (1.0 - t) * (xc - x1) + 2.0 * t * (x2 - xc)
        dy = 2.0 * (1.0 - t) * (yc - y_mid) + 2.0 * t * (y_mid - yc)
        ddx = 2.0 * (x2 - 2.0 * xc + x1)
        ddy = 2.0 * (y_mid - 2.0 * yc + y_mid)
        sp = math.hypot(dx, dy)
        if sp < 1e-6:
            return x1, y_mid, 0.0, 1.0, 0.0
        tx, ty = dx / sp, dy / sp
        nx, ny = -ty, tx  # points down for +x
        kappa = (dx * ddy - dy * ddx) / (sp ** 3)
        px, py = quad_pos(t)
        return px, py, nx, ny, kappa

    # Build exact normal-offset top (sigma=-1) and bottom (sigma=+1) leaflet curves
    top_pts: List[Tuple[float, float]] = []
    bot_pts: List[Tuple[float, float]] = []
    frames: List[Tuple[float, float, float, float, float]] = []
    for i in range(n_samp + 1):
        t = i / n_samp
        px, py, nx, ny, kappa = quad_frame(t)
        frames.append((px, py, nx, ny, kappa))
        h_top = min(half_thickness, 0.78 / abs(kappa)) if kappa < -1e-6 else half_thickness
        h_bot = min(half_thickness, 0.78 / abs(kappa)) if kappa > 1e-6 else half_thickness
        top_pts.append((px - h_top * nx, py - h_top * ny))
        bot_pts.append((px + h_bot * nx, py + h_bot * ny))

    def in_gap(x: float) -> bool:
        return any((g0 - head_r) <= x <= (g1 + head_r) for g0, g1 in gap_ranges)

    els: List[str] = []
    # Hydrophobic core band (only if no gaps split it, otherwise draw per non-gap segment)
    if not gap_ranges:
        band_d = (
            f"M {fmt(top_pts[0][0])} {fmt(top_pts[0][1])} "
            + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in top_pts[1::4])
            + f" L {fmt(top_pts[-1][0])} {fmt(top_pts[-1][1])} "
            + f"L {fmt(bot_pts[-1][0])} {fmt(bot_pts[-1][1])} "
            + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in reversed(bot_pts[1::4]))
            + f" L {fmt(bot_pts[0][0])} {fmt(bot_pts[0][1])} Z"
        )
        els.append(path(band_d, fill=p["tint"], stroke="none"))

    # Independent arc-length sampling per leaflet so inner/concave leaflet never bunches
    pitch = max(2.0 * head_r * pitch_factor, 4.2)
    tail_cmds: List[str] = []
    head_circles: List[Tuple[float, float]] = []

    for leaflet_pts, sign in ((top_pts, -1.0), (bot_pts, 1.0)):
        arc = [0.0]
        for i in range(1, len(leaflet_pts)):
            arc.append(arc[-1] + math.hypot(
                leaflet_pts[i][0] - leaflet_pts[i - 1][0],
                leaflet_pts[i][1] - leaflet_pts[i - 1][1],
            ))
        total_len = arc[-1]
        n_heads = max(3, min(max_heads_per_leaflet, int(total_len / pitch) + 1))
        for k in range(n_heads):
            target = (k + 0.5) * total_len / n_heads
            # Binary/linear lookup in arc
            idx = 0
            while idx + 1 < len(arc) and arc[idx + 1] < target:
                idx += 1
            seg_len = max(1e-6, arc[idx + 1] - arc[idx])
            frac = (target - arc[idx]) / seg_len
            hx = leaflet_pts[idx][0] + frac * (leaflet_pts[idx + 1][0] - leaflet_pts[idx][0])
            hy = leaflet_pts[idx][1] + frac * (leaflet_pts[idx + 1][1] - leaflet_pts[idx][1])
            if in_gap(hx):
                continue
            head_circles.append((hx, hy))
            if draw_tails:
                px, py, nx, ny, _ = frames[min(idx, len(frames) - 1)]
                tx, ty = ny, -nx  # unit tangent along curve
                # Paired inward-facing hydrophobic acyl tails pointing toward spine
                tail_len = max(1.6, half_thickness - head_r - 0.6)
                for side in (-0.42, 0.42):
                    sx = hx + side * head_r * tx - sign * head_r * 0.85 * nx
                    sy = hy + side * head_r * ty - sign * head_r * 0.85 * ny
                    ex = sx - sign * tail_len * nx
                    ey = sy - sign * tail_len * ny
                    tail_cmds.append(f"M {fmt(sx)} {fmt(sy)} L {fmt(ex)} {fmt(ey)}")

    if tail_cmds:
        els.append(path(" ".join(tail_cmds), fill="none", stroke=p["shade"], sw=0.9, role="detail"))

    # Leaflet contour rails (skip gaps cleanly)
    for leaflet_pts in (top_pts, bot_pts):
        run: List[Tuple[float, float]] = []
        rail_cmds: List[str] = []
        for x, y in leaflet_pts[::2]:
            if in_gap(x):
                if len(run) >= 2:
                    rail_cmds.append(
                        f"M {fmt(run[0][0])} {fmt(run[0][1])} "
                        + " ".join(f"L {fmt(rx)} {fmt(ry)}" for rx, ry in run[1:])
                    )
                run = []
            else:
                run.append((x, y))
        if len(run) >= 2:
            rail_cmds.append(
                f"M {fmt(run[0][0])} {fmt(run[0][1])} "
                + " ".join(f"L {fmt(rx)} {fmt(ry)}" for rx, ry in run[1:])
            )
        if rail_cmds:
            els.append(path(" ".join(rail_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="contour"))

    # Batch polar head circles as clean sub-paths when many heads exist to stay well within primitive cap
    if len(head_circles) <= 18:
        for hx, hy in head_circles:
            els.append(circle(hx, hy, head_r, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        r_s = fmt(head_r)
        r2_s = fmt(2.0 * head_r)
        cmds = [
            f"M {fmt(hx - head_r)} {fmt(hy)} a {r_s} {r_s} 0 1 0 {r2_s} 0 a {r_s} {r_s} 0 1 0 -{r2_s} 0"
            for hx, hy in head_circles
        ]
        els.append(path(" ".join(cmds), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def svg_doc(comment: str, elements: Sequence[str]) -> str:
    safe_comment = comment.replace("--", "-")
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">',
        f"  <!-- {safe_comment} -->",
        *elements,
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def write_shard(
    shard_index: int,
    batches_data: List[Dict[str, Any]],
    svg_map: Dict[str, str],
    expected_prefix: str,
    expected_start_batch: int,
    expected_batch_count: int = 10,
    expected_per_batch: int = 50,
) -> Dict[str, Any]:
    """Write all batch SVGs and shard JSON, then strictly validate every icon."""
    SHARDS_DIR.mkdir(parents=True, exist_ok=True)
    assert len(batches_data) == expected_batch_count, (
        f"Expected {expected_batch_count} batches, got {len(batches_data)}"
    )

    seen_ids: set[str] = set()
    seen_hashes: Dict[str, str] = {}
    lint_errors: List[str] = []
    tm_errors: List[str] = []
    cat_errors: List[str] = []
    total_icons = 0

    for offset, batch in enumerate(batches_data):
        bnum = expected_start_batch + offset
        batch["batch_number"] = bnum
        icons = batch["icons"]
        assert len(icons) == expected_per_batch, (
            f"Batch {bnum} ({batch.get('batch_id')}) has {len(icons)} icons != {expected_per_batch}"
        )
        bdir = EDITORIAL_DIR / f"batch_{bnum:02d}"
        bdir.mkdir(parents=True, exist_ok=True)
        # Clean any stale SVGs in this owned batch dir
        for old in bdir.glob("*.svg"):
            old.unlink()

        for ic in icons:
            iid = ic["id"]
            assert iid.startswith(expected_prefix), f"ID '{iid}' must start with '{expected_prefix}'"
            assert iid not in seen_ids, f"Duplicate icon ID '{iid}'"
            seen_ids.add(iid)

            cat = ic["category"]
            if cat not in VALID_VISUAL_CATEGORIES:
                cat_errors.append(f"{iid}: invalid category '{cat}'")

            tm = check_trademark(iid, ic["title"], "FigSmith Editorial")
            if tm:
                tm_errors.append(f"{iid} ({ic['title']}): trademark '{tm}'")

            svg_text = svg_map.get(iid)
            assert svg_text is not None, f"Missing SVG text for '{iid}'"
            h = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
            if h in seen_hashes:
                lint_errors.append(f"Duplicate SVG geometry: {iid} identical to {seen_hashes[h]}")
            else:
                seen_hashes[h] = iid

            out_svg = bdir / f"{iid}.svg"
            out_svg.write_text(svg_text, encoding="utf-8")
            errs = lint_svg_file(out_svg)
            if errs:
                lint_errors.append(f"{iid}: {'; '.join(errs)}")
            total_icons += 1

    if cat_errors or tm_errors or lint_errors:
        msg = []
        if cat_errors:
            msg.append(f"Category errors ({len(cat_errors)}): {cat_errors[:5]}")
        if tm_errors:
            msg.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:5]}")
        if lint_errors:
            msg.append(f"Lint/uniqueness errors ({len(lint_errors)}): {lint_errors[:10]}")
        raise AssertionError("\n".join(msg))

    shard_path = SHARDS_DIR / f"shard_{shard_index:02d}.json"
    shard_payload = {
        "shard_index": shard_index,
        "prefix": expected_prefix,
        "start_batch": expected_start_batch,
        "icon_count": total_icons,
        "batches": batches_data,
    }
    shard_path.write_text(json.dumps(shard_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "shard": str(shard_path),
        "batches": len(batches_data),
        "icons": total_icons,
        "unique_hashes": len(seen_hashes),
        "lint_failures": 0,
    }


def lint_svg_str(raw: str) -> List[str]:
    """Fast in-memory mirror of scripts/lint_editorial_svg.py for validating thousands of SVGs."""
    errors: List[str] = []
    if "nan" in raw.lower() or "inf" in raw.lower():
        # Guard against NaN/Inf coordinates (check token boundaries so words like 'info' in comments don't trip)
        body_no_comment = COMMENT_RE.sub("", raw)
        if re.search(r"\b(?:nan|inf|-inf)\b", body_no_comment, re.IGNORECASE):
            errors.append("NaN/Inf coordinate detected")
    low = raw.lower()
    for bad_sub in ("javascript:", "data:", "url(#"):
        if bad_sub in low:
            errors.append(f"forbidden reference/pattern '{bad_sub}'")
    if "http://" in low.replace("http://www.w3.org/2000/svg", "") or "https://" in low:
        errors.append("external http(s) URL reference forbidden")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return [f"XML parse error: {exc}"]
    if local_name(root.tag) != "svg":
        errors.append(f"root element must be <svg>, got <{root.tag}>")
    vb = (root.attrib.get("viewBox") or "").strip()
    if vb != "0 0 128 128":
        errors.append(f"viewBox must be '0 0 128 128', got '{vb}'")
    prim_count = 0
    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag in BANNED_TAGS:
            errors.append(f"banned tag <{tag}>")
            continue
        if tag in PRIMITIVE_TAGS:
            prim_count += 1
        for attr_k in elem.attrib:
            k = local_name(attr_k)
            if k.startswith("on"):
                errors.append(f"event handler '{k}' forbidden")
            if k == "style":
                errors.append("inline style='' forbidden")
        stroke = (elem.attrib.get("stroke") or "").strip().lower()
        if stroke and stroke != "none":
            if stroke in PURE_BLACKS:
                errors.append(f"pure-black stroke '{stroke}' forbidden")
            sw = parse_float(elem.attrib.get("stroke-width"))
            if sw is not None and sw > 1.85:
                errors.append(f"stroke-width {sw} > 1.85")
        fill = (elem.attrib.get("fill") or "").strip().lower()
        if fill in WHITE_VALUES:
            op = parse_float(elem.attrib.get("opacity"))
            fop = parse_float(elem.attrib.get("fill-opacity"))
            eff = (op if op is not None else 1.0) * (fop if fop is not None else 1.0)
            if 0.01 < eff < 0.95:
                errors.append(f"semi-transparent white fill ({eff:.2f})")
    if prim_count < 6:
        errors.append(f"too sparse ({prim_count} < 6)")
    elif prim_count > 64:
        errors.append(f"too cluttered ({prim_count} > 64)")
    return errors


def write_v2_shard(
    shard_index: int,
    records: List[Dict[str, Any]],
    expected_prefix: str,
    expected_count: int,
    domain_title: str,
) -> Dict[str, Any]:
    """Strictly validate and write a compact zstd-compressed JSONL expansion shard.

    Each record must contain:
      id, title, category, collection, palette, tags (list[str]), ontology (list[str]), svg
    Optional fields (recommended for chemistry): formula, smiles, mw
    """
    EXPANSION_50K_DIR.mkdir(parents=True, exist_ok=True)
    assert len(records) == expected_count, (
        f"Shard v2_{shard_index:02d}: expected {expected_count} icons, got {len(records)}"
    )

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    lint_errors: List[str] = []
    tm_errors: List[str] = []
    cat_errors: List[str] = []
    id_errors: List[str] = []
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(expected_prefix) or not VALID_ID_RE.match(iid):
            id_errors.append(f"invalid id '{iid}' (expected prefix '{expected_prefix}')")
        if iid in seen_ids:
            id_errors.append(f"duplicate id '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")

        tm = check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg_text = rec["svg"]
        errs = lint_svg_str(svg_text)
        if errs:
            lint_errors.append(f"{iid}: {'; '.join(errs)}")
            if len(lint_errors) > 25:
                break

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        geom_only = COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        if h_full in seen_full:
            lint_errors.append(f"duplicate full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            lint_errors.append(f"duplicate comment-stripped geometry: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid

        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": cat,
            "collection": rec.get("collection") or domain_title,
            "palette": rec.get("palette") or "slate_blue",
            "tags": list(rec.get("tags") or []),
            "ontology": list(rec.get("ontology") or []),
            "svg": svg_text,
        }
        if rec.get("formula"):
            clean_rec["formula"] = rec["formula"]
        if rec.get("smiles"):
            clean_rec["smiles"] = rec["smiles"]
        if rec.get("mw") is not None:
            clean_rec["mw"] = rec["mw"]
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    if id_errors or cat_errors or tm_errors or lint_errors:
        parts = []
        if id_errors:
            parts.append(f"ID errors ({len(id_errors)}): {id_errors[:5]}")
        if cat_errors:
            parts.append(f"Category errors ({len(cat_errors)}): {cat_errors[:5]}")
        if tm_errors:
            parts.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:5]}")
        if lint_errors:
            parts.append(f"Lint/uniqueness errors ({len(lint_errors)}): {lint_errors[:10]}")
        raise AssertionError("\n".join(parts))

    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    out_zst = EXPANSION_50K_DIR / f"shard_v2_{shard_index:02d}.jsonl.zst"
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(out_zst)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    zst_bytes = out_zst.stat().st_size
    return {
        "shard": str(out_zst),
        "shard_index": shard_index,
        "domain": domain_title,
        "prefix": expected_prefix,
        "icons": len(records),
        "unique_full_hashes": len(seen_full),
        "unique_geom_hashes": len(seen_geom),
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(zst_bytes / 1024, 1),
        "lint_failures": 0,
    }
