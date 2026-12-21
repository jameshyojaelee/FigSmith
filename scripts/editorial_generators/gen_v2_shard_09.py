#!/usr/bin/env python3
"""FigSmith V2 Expansion Shard 09: Ecology, Marine Biology, Evolution, Phylogenetics & Paleobiology.

Generates 800 scientifically accurate CC0-1.0 Editorial Flat-Scientific icons (`fs_ed_eco2_*`)
across 40 distinct geometric archetype renderers (20 icons per archetype), strictly validated
through `svg_kit.write_v2_shard` into `corpus/editorial_scientific/expansion_50k/shard_v2_09.jsonl.zst`.
"""
from __future__ import annotations

import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from svg_kit import (
    PALETTES,
    TISSUE_HEXES,
    WHITE_LUMEN,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lipid_bilayer,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
    write_v2_shard,
)

# ---------------------------------------------------------------------------
# Geometry helpers (strictly bounded within [15, 113] for [14, 114] safety)
# ---------------------------------------------------------------------------

PAL_ORDER = ("sage_teal", "slate_blue", "terracotta", "muted_ochre", "dusty_plum", "lab_graphite")


def clamp(v: float, lo: float = 15.0, hi: float = 113.0) -> float:
    return max(lo, min(hi, v))


def sec_pal(pal_name: str, offset: int = 1) -> Dict[str, str]:
    idx = PAL_ORDER.index(pal_name) if pal_name in PAL_ORDER else 0
    return PALETTES[PAL_ORDER[(idx + offset) % len(PAL_ORDER)]]


def pts_to_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    head = f"M {fmt(clamp(pts[0][0]))} {fmt(clamp(pts[0][1]))}"
    body = " ".join(f"L {fmt(clamp(x))} {fmt(clamp(y))}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if closed else ''}"


def arrow_head(
    x: float,
    y: float,
    ang_rad: float,
    size: float = 4.2,
    *,
    fill: str,
    stroke: str = "none",
    sw: float = 1.0,
) -> str:
    x, y = clamp(x), clamp(y)
    a1 = ang_rad + math.radians(150.0)
    a2 = ang_rad - math.radians(150.0)
    p1 = (clamp(x + size * math.cos(a1)), clamp(y + size * math.sin(a1)))
    p2 = (clamp(x + size * math.cos(a2)), clamp(y + size * math.sin(a2)))
    return polygon([(x, y), p1, p2], fill=fill, stroke=stroke, sw=sw, role="detail")


def curved_arrow(
    x1: float,
    y1: float,
    cx: float,
    cy: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    sw: float = 1.25,
    dash: str | None = None,
    head_size: float = 4.0,
) -> List[str]:
    x1, y1, cx, cy, x2, y2 = clamp(x1), clamp(y1), clamp(cx), clamp(cy), clamp(x2), clamp(y2)
    d = f"M {fmt(x1)} {fmt(y1)} Q {fmt(cx)} {fmt(cy)} {fmt(x2)} {fmt(y2)}"
    ang = math.atan2(y2 - cy, x2 - cx)
    return [
        path(d, fill="none", stroke=stroke, sw=sw, role="detail", dash=dash),
        arrow_head(x2, y2, ang, head_size, fill=stroke),
    ]


def axes_frame(
    x0: float = 20.0,
    y0: float = 104.0,
    x1: float = 108.0,
    y1: float = 22.0,
    *,
    stroke: str,
    ticks: int = 4,
) -> List[str]:
    els: List[str] = [
        path(
            f"M {fmt(x0)} {fmt(y1)} L {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y0)}",
            fill="none",
            stroke=stroke,
            sw=1.35,
            role="contour",
        )
    ]
    tick_cmds: List[str] = []
    for i in range(1, ticks + 1):
        u = i / (ticks + 0.5)
        tx = x0 + u * (x1 - x0)
        ty = y0 - u * (y0 - y1)
        tick_cmds.append(f"M {fmt(tx)} {fmt(y0)} L {fmt(tx)} {fmt(y0 + 2.8)}")
        tick_cmds.append(f"M {fmt(x0 - 2.8)} {fmt(ty)} L {fmt(x0)} {fmt(ty)}")
    els.append(path(" ".join(tick_cmds), fill="none", stroke=stroke, sw=1.0, role="detail"))
    return els


def log_spiral_pts(
    cx: float,
    cy: float,
    r0: float,
    b: float,
    t_start: float,
    t_end: float,
    steps: int = 48,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        t = t_start + (t_end - t_start) * i / steps
        r = r0 * math.exp(b * t)
        pts.append((clamp(cx + r * math.cos(t)), clamp(cy + r * math.sin(t))))
    return pts


def _make_record(
    slug: str,
    title: str,
    category: str,
    palette: str,
    tags: Sequence[str],
    ontology: Sequence[str],
    elements: Sequence[str],
    collection: str = "Ecology, Marine Biology & Evolution",
) -> Dict[str, Any]:
    iid = f"fs_ed_eco2_{slug}"
    svg = svg_doc(f"{title} ({iid})", elements)
    return {
        "id": iid,
        "title": title,
        "category": category,
        "collection": collection,
        "palette": palette,
        "tags": list(tags),
        "ontology": list(ontology),
        "svg": svg,
    }


# ===========================================================================
# DOMAIN A: PHYLOGENETICS & TREE THINKING (Archetypes 01-08)
# ===========================================================================

def render_01_phylo_rooted_rect(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Rooted rectangular phylogram/cladogram with variable branch lengths, clades & bootstrap nodes."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    n_tips = prm.get("tips", 5 + (idx % 4))
    ultrametric = prm.get("ultrametric", idx % 2 == 0)
    highlight_clade = prm.get("highlight", True)
    show_outgroup = prm.get("outgroup", idx % 3 == 0)
    ys = [22.0 + i * (84.0 / max(1, n_tips - 1)) for i in range(n_tips)]
    root_x = 18.0 + (idx % 3) * 2.5

    els: List[str] = []
    # Optional clade background highlight box
    if highlight_clade:
        c0 = 0 if not show_outgroup else 1
        c1 = min(n_tips - 1, c0 + max(1, (n_tips // 2) - (idx % 2)))
        els.append(
            rect(
                44.0 + (idx % 4) * 3.0,
                ys[c0] - 4.5,
                62.0 - (idx % 4) * 3.0,
                (ys[c1] - ys[c0]) + 9.0,
                rx=3.0,
                fill=p["tint"],
                stroke=p["base"],
                sw=0.95,
                role="detail",
            )
        )

    # Build deterministic bifurcating rectangular tree from bottom-up merging
    nodes: List[Tuple[float, float]] = []
    for i, y in enumerate(ys):
        tx = 104.0 if ultrametric else (84.0 + ((i * 13 + idx * 7) % 22))
        nodes.append((tx, y))

    # Draw tip leaves
    tip_xs = [nx for nx, _ in nodes]
    # Recursive pairwise clustering with varied imbalance (pectinate vs balanced)
    pectinate = prm.get("pectinate", idx % 4 == 1)
    active = list(range(len(nodes)))
    internal_pts: List[Tuple[float, float]] = []
    branch_cmds: List[str] = []
    level = 0
    while len(active) > 1:
        next_active: List[int] = []
        if pectinate:
            a, b = active[0], active[1]
            xa, ya = nodes[a]
            xb, yb = nodes[b]
            px = max(root_x + 6.0, min(xa, xb) - (14.0 - min(level, 3) * 1.5))
            py = 0.5 * (ya + yb)
            branch_cmds.append(f"M {fmt(px)} {fmt(ya)} L {fmt(xa)} {fmt(ya)}")
            branch_cmds.append(f"M {fmt(px)} {fmt(yb)} L {fmt(xb)} {fmt(yb)}")
            branch_cmds.append(f"M {fmt(px)} {fmt(ya)} L {fmt(px)} {fmt(yb)}")
            nodes.append((px, py))
            internal_pts.append((px, py))
            next_active = [len(nodes) - 1] + active[2:]
        else:
            i = 0
            while i < len(active):
                if i + 1 < len(active):
                    a, b = active[i], active[i + 1]
                    xa, ya = nodes[a]
                    xb, yb = nodes[b]
                    step = 18.0 + ((level * 5 + idx * 3 + i) % 9)
                    px = max(root_x + 5.0, min(xa, xb) - step)
                    py = 0.5 * (ya + yb)
                    branch_cmds.append(f"M {fmt(px)} {fmt(ya)} L {fmt(xa)} {fmt(ya)}")
                    branch_cmds.append(f"M {fmt(px)} {fmt(yb)} L {fmt(xb)} {fmt(yb)}")
                    branch_cmds.append(f"M {fmt(px)} {fmt(ya)} L {fmt(px)} {fmt(yb)}")
                    nodes.append((px, py))
                    internal_pts.append((px, py))
                    next_active.append(len(nodes) - 1)
                    i += 2
                else:
                    next_active.append(active[i])
                    i += 1
        active = next_active
        level += 1

    rx_f, ry_f = nodes[active[0]]
    branch_cmds.append(f"M {fmt(root_x)} {fmt(ry_f)} L {fmt(rx_f)} {fmt(ry_f)}")
    els.append(path(" ".join(branch_cmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Root marker
    els.append(rect(root_x - 2.2, ry_f - 2.2, 4.4, 4.4, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Internal bootstrap / support nodes
    for k, (ix, iy) in enumerate(internal_pts[:6]):
        col = p2["base"] if (k + idx) % 3 == 0 else p["base"]
        els.append(circle(ix, iy, 2.2, fill=col, stroke=p["stroke"], sw=0.95, role="detail"))

    # Tip terminal nodes
    for i, (tx, ty) in enumerate(zip(tip_xs, ys)):
        col = p2["base"] if (show_outgroup and i == n_tips - 1) else p["base"]
        els.append(circle(tx, ty, 2.6, fill=col, stroke=p["stroke"], sw=1.0, role="detail"))

    # Scale bar at bottom
    sb_y = 111.0
    sb_len = 18.0 + (idx % 4) * 4.0
    els.append(line(20.0, sb_y, 20.0 + sb_len, sb_y, stroke=p["shade"], sw=1.15, role="detail"))
    els.append(line(20.0, sb_y - 2.0, 20.0, sb_y + 2.0, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(line(20.0 + sb_len, sb_y - 2.0, 20.0 + sb_len, sb_y + 2.0, stroke=p["shade"], sw=1.0, role="detail"))
    return els


def render_02_phylo_unrooted_radial(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Unrooted radial / split-network phylogenetic tree with central internal edges & clade clusters."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    p3 = sec_pal(pal, 2)
    n_clades = prm.get("clades", 3 + (idx % 3))
    rot0 = (idx * 23) % 360
    cx, cy = 64.0, 64.0

    els: List[str] = []
    # Central internal backbone (either star hub or split edge)
    split_edge = prm.get("split", idx % 2 == 0)
    hubs: List[Tuple[float, float]] = []
    if split_edge:
        ang = math.radians(rot0)
        d = 9.0 + (idx % 4) * 2.0
        h1 = (cx - d * math.cos(ang), cy - d * math.sin(ang))
        h2 = (cx + d * math.cos(ang), cy + d * math.sin(ang))
        hubs = [h1, h2]
        els.append(line(h1[0], h1[1], h2[0], h2[1], stroke=p["stroke"], sw=1.5, role="contour"))
    else:
        hubs = [(cx, cy)]

    branch_cmds: List[str] = []
    tip_dots: List[Tuple[float, float, str]] = []
    clade_cols = [p["base"], p2["base"], p3["base"], p["shade"], p2["shade"]]

    for c in range(n_clades):
        base_ang = math.radians(rot0 + c * (360.0 / n_clades))
        hx, hy = hubs[c % len(hubs)]
        r_mid = 19.0 + ((c * 5 + idx * 3) % 10)
        mx = clamp(hx + r_mid * math.cos(base_ang))
        my = clamp(hy + r_mid * math.sin(base_ang))
        branch_cmds.append(f"M {fmt(hx)} {fmt(hy)} L {fmt(mx)} {fmt(my)}")

        # Clade halo ellipse
        els.append(
            circle(
                clamp(hx + (r_mid + 12.0) * math.cos(base_ang), 24.0, 104.0),
                clamp(hy + (r_mid + 12.0) * math.sin(base_ang), 24.0, 104.0),
                11.0 + (idx % 3) * 1.5,
                fill=p["tint"] if c % 2 == 0 else p2["tint"],
                stroke="none",
            )
        )

        # Sub-branches per clade
        sub_n = 2 + ((c + idx) % 3)
        spread = math.radians(28.0 + (idx % 3) * 8.0)
        for s in range(sub_n):
            frac = (s / max(1, sub_n - 1)) - 0.5
            sa = base_ang + frac * spread
            r_tip = 15.0 + ((s * 7 + c * 4 + idx * 2) % 11)
            tx = clamp(mx + r_tip * math.cos(sa))
            ty = clamp(my + r_tip * math.sin(sa))
            branch_cmds.append(f"M {fmt(mx)} {fmt(my)} L {fmt(tx)} {fmt(ty)}")
            tip_dots.append((tx, ty, clade_cols[c % len(clade_cols)]))

    els.append(path(" ".join(branch_cmds), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    for hx, hy in hubs:
        els.append(circle(hx, hy, 2.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    for tx, ty, col in tip_dots:
        els.append(circle(tx, ty, 2.5, fill=col, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_03_phylo_circular_fan(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Circular fan / radial cladogram with concentric rings, arc-linked clades & outer tip ring."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    cx, cy = 64.0, 64.0
    n_tips = prm.get("tips", 8 + (idx % 5))
    sweep = prm.get("sweep", 280.0 + (idx % 4) * 18.0)
    start_deg = -90.0 - sweep * 0.5 + (idx * 11) % 40

    els: List[str] = []
    # Concentric phylogenetic distance rings
    for r in (16.0, 30.0, 44.0):
        els.append(circle(cx, cy, r, fill="none", stroke=p["tint"], sw=1.0, role="detail"))

    # Outer clade arc segments
    n_sectors = 3
    for s in range(n_sectors):
        a1 = math.radians(start_deg + s * (sweep / n_sectors) + 3.0)
        a2 = math.radians(start_deg + (s + 1) * (sweep / n_sectors) - 3.0)
        r_out = 46.5
        x1, y1 = cx + r_out * math.cos(a1), cy + r_out * math.sin(a1)
        x2, y2 = cx + r_out * math.cos(a2), cy + r_out * math.sin(a2)
        large = 1 if (a2 - a1) > math.pi else 0
        col = p["base"] if s % 2 == 0 else p2["base"]
        els.append(
            path(
                f"M {fmt(x1)} {fmt(y1)} A {fmt(r_out)} {fmt(r_out)} 0 {large} 1 {fmt(x2)} {fmt(y2)}",
                fill="none",
                stroke=col,
                sw=1.6,
                role="contour",
            )
        )

    # Radial branches & internal circular arcs
    angs = [math.radians(start_deg + i * (sweep / max(1, n_tips - 1))) for i in range(n_tips)]
    branch_cmds: List[str] = []
    # Pairwise internal joins at r=26, then group joins at r=14
    mid_angs: List[float] = []
    for i in range(0, n_tips, 2):
        if i + 1 < n_tips:
            r_in = 24.0 + ((i + idx) % 3) * 4.0
            a1, a2 = angs[i], angs[i + 1]
            for a in (a1, a2):
                branch_cmds.append(
                    f"M {fmt(cx + r_in * math.cos(a))} {fmt(cy + r_in * math.sin(a))} "
                    f"L {fmt(cx + 42.0 * math.cos(a))} {fmt(cy + 42.0 * math.sin(a))}"
                )
            branch_cmds.append(
                f"M {fmt(cx + r_in * math.cos(a1))} {fmt(cy + r_in * math.sin(a1))} "
                f"A {fmt(r_in)} {fmt(r_in)} 0 0 1 {fmt(cx + r_in * math.cos(a2))} {fmt(cy + r_in * math.sin(a2))}"
            )
            ma = 0.5 * (a1 + a2)
            mid_angs.append(ma)
            branch_cmds.append(
                f"M {fmt(cx + 12.0 * math.cos(ma))} {fmt(cy + 12.0 * math.sin(ma))} "
                f"L {fmt(cx + r_in * math.cos(ma))} {fmt(cy + r_in * math.sin(ma))}"
            )
        else:
            a = angs[i]
            mid_angs.append(a)
            branch_cmds.append(
                f"M {fmt(cx + 12.0 * math.cos(a))} {fmt(cy + 12.0 * math.sin(a))} "
                f"L {fmt(cx + 42.0 * math.cos(a))} {fmt(cy + 42.0 * math.sin(a))}"
            )

    if len(mid_angs) >= 2:
        a1, a2 = mid_angs[0], mid_angs[-1]
        large = 1 if (a2 - a1) > math.pi else 0
        branch_cmds.append(
            f"M {fmt(cx + 12.0 * math.cos(a1))} {fmt(cy + 12.0 * math.sin(a1))} "
            f"A 12 12 0 {large} 1 {fmt(cx + 12.0 * math.cos(a2))} {fmt(cy + 12.0 * math.sin(a2))}"
        )

    els.append(path(" ".join(branch_cmds), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(cx, cy, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    for i, a in enumerate(angs):
        tx = cx + 42.0 * math.cos(a)
        ty = cy + 42.0 * math.sin(a)
        col = p["base"] if (i % 3 != 0) else p2["base"]
        els.append(circle(tx, ty, 2.2, fill=col, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_04_phylo_timetree(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Dated molecular clock timetree with epoch bands, 95% HPD node bars, fossil calibration & B-DNA."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    els: List[str] = []

    # Vertical geological epoch bands
    n_bands = 3 + (idx % 2)
    bw = 84.0 / n_bands
    for b in range(n_bands):
        if b % 2 == 0:
            els.append(rect(22.0 + b * bw, 18.0, bw, 68.0, fill=p["tint"], stroke="none"))

    # Dated ultrametric tree (4-5 tips)
    tips_y = [24.0, 40.0, 56.0, 72.0] if idx % 2 == 0 else [22.0, 35.0, 49.0, 63.0, 77.0]
    n1_x = 64.0 + (idx % 7) * 2.2
    n2_x = 42.0 + (idx % 5) * 3.1
    n3_x = 26.0 + (idx % 4) * 2.3

    cmds = [
        f"M {fmt(n1_x)} {fmt(tips_y[0])} L 104 {fmt(tips_y[0])}",
        f"M {fmt(n1_x)} {fmt(tips_y[1])} L 104 {fmt(tips_y[1])}",
        f"M {fmt(n1_x)} {fmt(tips_y[0])} L {fmt(n1_x)} {fmt(tips_y[1])}",
        f"M {fmt(n2_x)} {fmt(0.5*(tips_y[0]+tips_y[1]))} L {fmt(n1_x)} {fmt(0.5*(tips_y[0]+tips_y[1]))}",
        f"M {fmt(n2_x)} {fmt(tips_y[2])} L 104 {fmt(tips_y[2])}",
        f"M {fmt(n2_x)} {fmt(0.5*(tips_y[0]+tips_y[1]))} L {fmt(n2_x)} {fmt(tips_y[2])}",
        f"M {fmt(n3_x)} {fmt(0.5*(0.5*(tips_y[0]+tips_y[1])+tips_y[2]))} L {fmt(n2_x)} {fmt(0.5*(0.5*(tips_y[0]+tips_y[1])+tips_y[2]))}",
        f"M {fmt(n3_x)} {fmt(tips_y[-1])} L 104 {fmt(tips_y[-1])}",
        f"M {fmt(n3_x)} {fmt(0.5*(0.5*(tips_y[0]+tips_y[1])+tips_y[2]))} L {fmt(n3_x)} {fmt(tips_y[-1])}",
        f"M 20 {fmt(0.5*(0.5*(0.5*(tips_y[0]+tips_y[1])+tips_y[2])+tips_y[-1]))} L {fmt(n3_x)} {fmt(0.5*(0.5*(0.5*(tips_y[0]+tips_y[1])+tips_y[2])+tips_y[-1]))}",
    ]
    if len(tips_y) == 5:
        nx4 = 78.0 - (idx % 3) * 3.0
        cmds.append(f"M {fmt(nx4)} {fmt(tips_y[3])} L 104 {fmt(tips_y[3])}")
        cmds.append(f"M {fmt(nx4)} {fmt(tips_y[3])} L {fmt(nx4)} {fmt(tips_y[4])}")
    els.append(path(" ".join(cmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # 95% HPD confidence interval bars on divergence nodes
    hpd_nodes = [
        (n1_x, 0.5 * (tips_y[0] + tips_y[1]), 9.0),
        (n2_x, 0.5 * (0.5 * (tips_y[0] + tips_y[1]) + tips_y[2]), 11.0),
        (n3_x, 0.5 * (0.5 * (0.5 * (tips_y[0] + tips_y[1]) + tips_y[2]) + tips_y[-1]), 8.0),
    ]
    for hx, hy, hw in hpd_nodes:
        els.append(rect(hx - hw * 0.5, hy - 2.3, hw, 4.6, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    # Fossil calibration diamond
    cal_x, cal_y, _ = hpd_nodes[idx % 2]
    els.append(
        polygon(
            [(cal_x, cal_y - 5.0), (cal_x + 4.0, cal_y), (cal_x, cal_y + 5.0), (cal_x - 4.0, cal_y)],
            fill=WHITE_LUMEN,
            stroke=p["stroke"],
            sw=1.1,
            role="detail",
        )
    )

    # Time axis & molecular clock B-DNA helix strip at bottom
    els.append(line(20.0, 88.0, 108.0, 88.0, stroke=p["stroke"], sw=1.25, role="contour"))
    els.extend(bdna_helix(22.0, 101.0, 106.0, 101.0, amp=5.0 + (idx % 3) * 0.6, turns=2.6 + (idx % 3) * 0.4, p=p, n_rungs=9, sw=1.2))
    return els


def render_05_phylo_coalescent(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Gene-tree-in-species-tree coalescent & incomplete lineage sorting (ILS)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    ils = prm.get("ils", idx % 2 == 0)
    els: List[str] = []

    # Thick species-tree tube polygon (3 species A, B, C from top to bottom or bottom to top)
    shift = (idx - 9.5) * 0.55
    tube_d = (
        f"M {fmt(54 + shift)} 108 L {fmt(54 + shift)} 74 L 24 22 L 42 22 L 60 54 "
        f"L 68 42 L 58 22 L 74 22 L 80 34 L 90 22 L 106 22 L {fmt(74 + shift)} 74 L {fmt(74 + shift)} 108 Z"
    )
    els.append(path(tube_d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Internal species divergence dashed boundary
    els.append(line(44.0, 74.0, 84.0, 74.0, stroke=p["base"], sw=1.0, role="detail", dash="3 2.5"))
    els.append(line(62.0, 42.0, 92.0, 42.0, stroke=p["base"], sw=1.0, role="detail", dash="3 2.5"))

    # Embedded gene tree lineages (A at x=33, B at x=66, C at x=98)
    ax, bx, cx = 33.0, 66.0, 98.0
    if ils:
        # Deep coalescence: A and C coalesce deeper than species split, discordant with ((B,C),A)
        coal1_y = 82.0 + (idx % 3) * 3.5
        coal2_y = 95.0 + (idx % 2) * 3.0
        g_cmds = [
            f"M {fmt(ax)} 24 L 58 74 L 58 {fmt(coal1_y)}",
            f"M {fmt(bx)} 24 L 70 42 L 64 74 L 64 {fmt(coal2_y)}",
            f"M {fmt(cx)} 24 L 84 42 L 70 74 L 70 {fmt(coal1_y)}",
            f"M 58 {fmt(coal1_y)} L 70 {fmt(coal1_y)}",
            f"M 64 {fmt(coal1_y)} L 64 106",
            f"M 64 {fmt(coal2_y)} L 60 {fmt(coal2_y)}",
        ]
        coal_pts = [(64.0, coal1_y), (64.0, coal2_y)]
    else:
        # Concordant coalescence: B and C coalesce inside their sister branch
        coal1_y = 52.0 + (idx % 3) * 3.0
        coal2_y = 88.0 + (idx % 3) * 3.0
        g_cmds = [
            f"M {fmt(bx)} 24 L 74 {fmt(coal1_y)}",
            f"M {fmt(cx)} 24 L 74 {fmt(coal1_y)}",
            f"M 74 {fmt(coal1_y)} L 66 {fmt(coal2_y)}",
            f"M {fmt(ax)} 24 L 56 74 L 66 {fmt(coal2_y)}",
            f"M 66 {fmt(coal2_y)} L 66 106",
        ]
        coal_pts = [(74.0, coal1_y), (66.0, coal2_y)]

    els.append(path(" ".join(g_cmds), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    for tx in (ax, bx, cx):
        els.append(circle(tx, 24.0, 2.7, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    for cx_p, cy_p in coal_pts:
        els.append(circle(cx_p, cy_p, 3.0, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.2, role="detail"))
    return els


def render_06_phylo_reticulate_hgt(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Horizontal gene transfer (HGT) / introgression reticulate network with B-DNA donor motif."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    els: List[str] = []

    # Base vertical/horizontal phylogenetic tree with 4 lineages
    ys = [24.0, 44.0, 64.0, 84.0]
    tree_d = (
        f"M 20 54 L 34 54 M 34 34 L 34 74 "
        f"M 34 34 L 54 34 M 54 {fmt(ys[0])} L 54 {fmt(ys[1])} "
        f"M 54 {fmt(ys[0])} L 106 {fmt(ys[0])} M 54 {fmt(ys[1])} L 106 {fmt(ys[1])} "
        f"M 34 74 L 58 74 M 58 {fmt(ys[2])} L 58 {fmt(ys[3])} "
        f"M 58 {fmt(ys[2])} L 106 {fmt(ys[2])} M 58 {fmt(ys[3])} L 106 {fmt(ys[3])}"
    )
    els.append(path(tree_d, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Reticulate HGT / introgression curved transfer arrows
    n_hgt = 1 + (idx % 3)
    ox = (idx - 9.5) * 0.7
    hgt_specs = [
        (72.0 + ox, ys[0], 86.0 + ox, 44.0, 78.0 + ox, ys[2]),
        (84.0 - ox, ys[3], 96.0 - ox * 0.5, 54.0, 88.0 - ox, ys[1]),
        (66.0 + ox, ys[2], 52.0 + ox, 44.0, 68.0 + ox, ys[0]),
    ]
    for k in range(n_hgt):
        x1, y1, cx, cy, x2, y2 = hgt_specs[(k + idx) % len(hgt_specs)]
        els.extend(curved_arrow(x1, y1, cx, cy, x2, y2, stroke=p2["stroke"], sw=1.35, dash="3.5 2.5" if k % 2 else None))

    # Tip circles
    for i, y in enumerate(ys):
        col = p2["base"] if i in ((idx % 4), (idx + 2) % 4) else p["base"]
        els.append(circle(106.0, y, 2.8, fill=col, stroke=p["stroke"], sw=1.0, role="detail"))

    # Transferred B-DNA segment motif along bottom
    els.extend(bdna_helix(24.0, 102.0, 102.0, 102.0, amp=4.8, turns=2.4 + (idx % 3) * 0.4, p=p2, n_rungs=8, sw=1.2))
    return els


def render_07_phylo_clade_types(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Cladistic groups: monophyletic, paraphyletic, polyphyletic & synapomorphy character ticks."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    mode = prm.get("mode", ("mono", "para", "poly", "synapo")[idx % 4])
    els: List[str] = []

    # Diagonal cladogram V-tree with 5 tips at top (x=22, 43, 64, 85, 106; y=26)
    xs = [22.0, 43.0, 64.0, 85.0, 106.0]
    root = (64.0, 104.0)
    n1 = (48.0, 80.0)
    n2 = (32.5, 54.0)
    n3 = (84.0, 74.0)
    n4 = (95.5, 50.0)

    # Highlight region depending on cladistic grouping mode
    if mode == "mono":
        els.append(
            polygon([(54.0, 20.0), (112.0, 20.0), (112.0, 56.0), (84.0, 82.0), (54.0, 44.0)], fill=p["tint"], stroke=p["base"], sw=1.1, role="detail")
        )
    elif mode == "para":
        els.append(
            polygon([(16.0, 20.0), (92.0, 20.0), (92.0, 50.0), (74.0, 84.0), (16.0, 60.0)], fill=p["tint"], stroke=p["base"], sw=1.1, role="detail")
        )
        els.append(circle(106.0, 26.0, 6.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    elif mode == "poly":
        els.append(ellipse(32.5, 26.0, 16.0, 8.5, fill=p2["tint"], stroke=p2["base"], sw=1.1, role="detail"))
        els.append(ellipse(95.5, 26.0, 16.0, 8.5, fill=p2["tint"], stroke=p2["base"], sw=1.1, role="detail"))
    else:
        # Synapomorphy highlight band
        els.append(rect(18.0, 18.0, 92.0, 18.0, rx=4.0, fill=p["tint"], stroke="none"))

    # Cladogram edges
    edges = [
        (root, n1), (n1, n2), (n2, (xs[0], 26.0)), (n2, (xs[1], 26.0)),
        (n1, (xs[2], 26.0)), (root, n3), (n3, (xs[2] + 8.0 if idx % 3 == 0 else xs[3], 26.0) if False else n4),
        (n3, (xs[2], 26.0)) if False else (n4, (xs[3], 26.0)),
        (n4, (xs[4], 26.0)),
    ]
    # Clean 5-tip bifurcating diagonal cladogram
    d = (
        f"M {fmt(root[0])} {fmt(root[1])} L {fmt(n1[0])} {fmt(n1[1])} L {fmt(n2[0])} {fmt(n2[1])} "
        f"L {fmt(xs[0])} 26 M {fmt(n2[0])} {fmt(n2[1])} L {fmt(xs[1])} 26 "
        f"M {fmt(n1[0])} {fmt(n1[1])} L {fmt(xs[2])} 26 "
        f"M {fmt(root[0])} {fmt(root[1])} L {fmt(n4[0])} {fmt(n4[1])} L {fmt(xs[3])} 26 "
        f"M {fmt(n4[0])} {fmt(n4[1])} L {fmt(xs[4])} 26"
    )
    els.append(path(d, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))

    # Character state / synapomorphy tick bars on branches
    tick_locs = [(56.0, 92.0), (40.0, 67.0), (80.0, 77.0), (90.0, 38.0)]
    for k in range(1 + (idx % 3)):
        tx, ty = tick_locs[(k + idx) % len(tick_locs)]
        els.append(line(tx - 4.5, ty - 2.0, tx + 4.5, ty + 2.0, stroke=p2["stroke"], sw=1.6, role="contour"))

    # Tips colored by clade membership
    for i, x in enumerate(xs):
        in_grp = (
            (mode == "mono" and i >= 3)
            or (mode == "para" and i < 4)
            or (mode == "poly" and i in (0, 4))
            or (mode == "synapo" and i in (1, 2, 3))
        )
        els.append(circle(x, 26.0, 3.2, fill=p2["base"] if in_grp else WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(circle(root[0], root[1], 2.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_08_phylo_phylogeography(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Phylogeographic dispersal / vicariance schematic with landmass polygons, migration arcs & haplotype nodes."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    els: List[str] = []

    # Ocean backdrop frame
    els.append(rect(16.0, 18.0, 96.0, 92.0, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))

    # 3 Landmass / island polygons with variant shifts
    dx = (idx % 4) * 2.5 - 3.0
    dy = ((idx // 4) % 3) * 2.0 - 2.0
    land1 = [(22, 32 + dy), (44, 26), (52, 44), (40, 56 + dy), (24, 52)]
    land2 = [(72 + dx, 26), (98, 30 + dy), (104, 48), (88 + dx, 56), (70 + dx, 42)]
    land3 = [(44, 72 + dy), (76 + dx, 70), (84, 94), (58, 102), (36, 92)]
    for poly_pts in (land1, land2, land3):
        els.append(polygon(poly_pts, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.15, role="contour"))

    # Optional vicariance barrier dashed line
    if idx % 2 == 0:
        els.append(line(60.0 + dx * 0.5, 22.0, 62.0 - dx * 0.5, 64.0, stroke=p2["stroke"], sw=1.2, role="detail", dash="3.5 2.5"))

    # Migration / dispersal arcs between populations
    arcs = [
        (44, 42, 62, 24, 76 + dx, 38),
        (86 + dx, 50, 94, 74, 74, 82),
        (48, 84, 28, 72, 34, 50),
    ]
    for k in range(2 + (idx % 2)):
        a = arcs[(k + idx) % len(arcs)]
        els.extend(curved_arrow(*a, stroke=p2["stroke"], sw=1.3))

    # Haplotype frequency nodes on each landmass
    nodes = [(36.0, 42.0, p["base"]), (86.0 + dx, 40.0, p2["base"]), (60.0, 84.0, p3["base"])]
    for nx, ny, col in nodes:
        els.append(circle(nx, ny, 5.2, fill=col, stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(path(f"M {fmt(nx)} {fmt(ny)} L {fmt(nx)} {fmt(ny - 5.2)} A 5.2 5.2 0 0 1 {fmt(nx + 5.2)} {fmt(ny)} Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# DOMAIN B: POPULATION GENETICS & MICROEVOLUTION (Archetypes 09-16)
# ===========================================================================

def render_09_popgen_hardy_weinberg(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Hardy-Weinberg equilibrium genotype curves (p^2, 2pq, q^2) with inbreeding/selection deviations."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    f_inbreed = prm.get("F", ((idx % 5) - 2) * 0.14)  # F=0 exact HWE, >0 inbreeding, <0 het excess
    els = axes_frame(20.0, 102.0, 108.0, 22.0, stroke=p["stroke"], ticks=4)

    # Sample p in [0, 1] -> x in [20, 108], freq in [0, 1] -> y in [102, 22]
    p2_pts, het_pts, q2_pts = [], [], []
    for i in range(25):
        pv = i / 24.0
        qv = 1.0 - pv
        f_aa = clamp(pv * pv + f_inbreed * pv * qv, 0.0, 1.0)
        f_ab = clamp(2.0 * pv * qv * (1.0 - f_inbreed), 0.0, 1.0)
        f_bb = clamp(qv * qv + f_inbreed * pv * qv, 0.0, 1.0)
        x = 20.0 + pv * 88.0
        p2_pts.append((x, 102.0 - f_aa * 78.0))
        het_pts.append((x, 102.0 - f_ab * 78.0))
        q2_pts.append((x, 102.0 - f_bb * 78.0))

    # Shaded heterozygote dome
    dome_pts = het_pts + [(108.0, 102.0), (20.0, 102.0)]
    els.append(path(pts_to_d(dome_pts, closed=True), fill=p["tint"], stroke="none"))
    els.append(path(pts_to_d(p2_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path(pts_to_d(q2_pts), fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
    els.append(path(pts_to_d(het_pts), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))

    # Sampled allele frequency vertical probe line & genotype dots
    probe_p = 0.16 + idx * 0.036
    px = 20.0 + probe_p * 88.0
    els.append(line(px, 24.0, px, 102.0, stroke=p["shade"], sw=1.0, role="detail", dash="3 2.5"))
    qv = 1.0 - probe_p
    for fv, col in (
        (probe_p * probe_p + f_inbreed * probe_p * qv, p["base"]),
        (2.0 * probe_p * qv * (1.0 - f_inbreed), p2["base"]),
        (qv * qv + f_inbreed * probe_p * qv, p3["base"]),
    ):
        fy = 102.0 - clamp(fv, 0.0, 1.0) * 78.0
        els.append(circle(px, fy, 2.8, fill=col, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_10_popgen_drift_bottleneck(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Genetic drift Wright-Fisher allele trajectories OR population bottleneck/founder hourglass."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    mode = prm.get("mode", "bottleneck" if idx % 2 == 0 else "wf")
    els: List[str] = []

    if mode == "bottleneck":
        # Hourglass demographic constriction with colored allele dots before/during/after
        neck_w = 5.5 + (idx % 7) * 1.15
        neck_x = 54.0 + idx * 0.65
        outline = (
            f"M 18 24 C 38 24, {fmt(neck_x - 14)} {fmt(64 - neck_w)}, {fmt(neck_x)} {fmt(64 - neck_w)} "
            f"C {fmt(neck_x + 14)} {fmt(64 - neck_w)}, 88 26, 110 26 "
            f"L 110 102 C 88 102, {fmt(neck_x + 14)} {fmt(64 + neck_w)}, {fmt(neck_x)} {fmt(64 + neck_w)} "
            f"C {fmt(neck_x - 14)} {fmt(64 + neck_w)}, 38 104, 18 104 Z"
        )
        els.append(path(outline, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Diverse source alleles (left)
        src_pts = [(26, 38), (34, 48), (25, 58), (36, 66), (26, 78), (35, 88), (44, 56), (44, 72)]
        cols = [p["base"], p2["base"], p3["base"], p["shade"]]
        for k, (ax, ay) in enumerate(src_pts):
            els.append(circle(ax, ay, 3.0, fill=cols[(k + idx) % len(cols)], stroke=p["stroke"], sw=0.95, role="detail"))
        # Bottleneck survivors (neck)
        els.append(circle(neck_x - 2.0, 62.0, 2.8, fill=p2["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(neck_x + 4.0, 66.0, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Post-bottleneck recovered population (dominated by surviving alleles)
        post_pts = [(84, 44), (96, 38), (92, 54), (102, 62), (86, 68), (98, 78), (88, 86), (100, 90)]
        for k, (ax, ay) in enumerate(post_pts):
            col = p2["base"] if k % 3 != 0 else p["base"]
            els.append(circle(ax, ay, 3.0, fill=col, stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Wright-Fisher stochastic allele frequency trajectories to fixation (1) or loss (0)
        els.extend(axes_frame(20.0, 102.0, 108.0, 22.0, stroke=p["stroke"], ticks=4))
        els.append(line(20.0, 22.0, 108.0, 22.0, stroke=p["base"], sw=0.95, role="detail", dash="3 2.5"))
        n_paths = 4 + (idx % 2)
        strokes = [p["stroke"], p2["stroke"], p3["stroke"], p["shade"], p2["base"]]
        for k in range(n_paths):
            pts: List[Tuple[float, float]] = []
            y = 62.0
            for s in range(17):
                x = 20.0 + s * (88.0 / 16.0)
                if s > 0:
                    step = math.sin((s + 1) * (k + 1.7) + idx * 1.3) * 9.5 + (2.8 if k % 2 == 0 else -2.8)
                    y = clamp(y + step, 22.0, 102.0)
                    if y <= 23.5:
                        y = 22.0
                    elif y >= 100.5:
                        y = 102.0
                pts.append((x, y))
            els.append(path(pts_to_d(pts), fill="none", stroke=strokes[k % len(strokes)], sw=1.3, role="contour"))
            els.append(circle(pts[-1][0], pts[-1][1], 2.5, fill=strokes[k % len(strokes)], stroke="none"))
    return els


def render_11_popgen_selective_sweep(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Selective sweep nucleotide diversity valley (or balancing selection peak) + B-DNA haplotype locus."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    balancing = prm.get("balancing", idx % 5 == 4)
    soft = prm.get("soft", idx % 4 == 1)
    els = axes_frame(20.0, 78.0, 108.0, 20.0, stroke=p["stroke"], ticks=4)

    # Diversity curve pi(x) along chromosome
    center = 64.0 + ((idx % 5) - 2) * 5.0
    width = 14.0 if soft else 9.0
    pts: List[Tuple[float, float]] = []
    for i in range(37):
        x = 20.0 + i * (88.0 / 36.0)
        d2 = ((x - center) / width) ** 2
        if balancing:
            y = 58.0 - 30.0 * math.exp(-d2) + 2.5 * math.sin(i * 0.9 + idx)
        else:
            depth = 28.0 if soft else 42.0
            y = 32.0 + depth * math.exp(-d2) + 2.2 * math.cos(i * 0.8 + idx)
        pts.append((x, clamp(y, 22.0, 76.0)))

    fill_pts = pts + [(108.0, 78.0), (20.0, 78.0)]
    els.append(path(pts_to_d(fill_pts, closed=True), fill=p["tint"], stroke="none"))
    els.append(path(pts_to_d(pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))

    # Selected allele vertical marker & star/diamond
    els.append(line(center, 20.0, center, 78.0, stroke=p2["stroke"], sw=1.15, role="detail", dash="3 2.5"))
    peak_y = 28.0 if balancing else (60.0 if soft else 74.0)
    els.append(circle(center, peak_y, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Underlying B-DNA chromosome segment
    els.extend(bdna_helix(22.0, 98.0, 106.0, 98.0, amp=5.2, turns=2.8 + (idx % 3) * 0.3, p=p, n_rungs=9, sw=1.25))
    els.append(circle(center, 98.0, 3.6, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
    return els


def render_12_popgen_fitness_landscape(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Adaptive fitness landscape topographic contour peaks, valleys & evolutionary ascent trajectory."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    els: List[str] = []

    # Landscape frame
    els.append(rect(18.0, 18.0, 92.0, 92.0, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Two or three adaptive peaks with nested topographic contour ellipses
    p1x, p1y = 44.0 + (idx % 3) * 3.0, 44.0 + ((idx // 3) % 3) * 2.5
    p2x, p2y = 84.0 - (idx % 3) * 3.0, 76.0 - ((idx // 2) % 3) * 3.0
    for rx, ry, fill in ((24.0, 20.0, WHITE_LUMEN), (16.0, 13.0, p["tint"]), (8.5, 7.0, p["base"])):
        els.append(ellipse(p1x, p1y, rx, ry, fill=fill, stroke=p["shade"], sw=1.0, role="detail", transform=f"rotate({-15 + (idx % 4)*8} {fmt(p1x)} {fmt(p1y)})"))
    for rx, ry, fill in ((21.0, 17.0, WHITE_LUMEN), (13.5, 11.0, p2["tint"]), (6.8, 5.5, p2["base"])):
        els.append(ellipse(p2x, p2y, rx, ry, fill=fill, stroke=p2["shade"], sw=1.0, role="detail", transform=f"rotate({18 - (idx % 3)*9} {fmt(p2x)} {fmt(p2y)})"))

    # Adaptive valley crossing / hill-climbing trajectory
    els.extend(curved_arrow(28.0, 92.0, 36.0, 68.0, p1x - 2.0, p1y + 4.0, stroke=p["stroke"], sw=1.4))
    if idx % 2 == 0:
        els.extend(curved_arrow(p1x + 5.0, p1y + 3.0, 64.0, 52.0, p2x - 4.0, p2y - 3.0, stroke=p2["stroke"], sw=1.3, dash="3 2.5"))
    # Peak markers
    els.append(circle(p1x, p1y, 2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(p2x, p2y, 2.5, fill=WHITE_LUMEN, stroke=p2["stroke"], sw=1.0, role="detail"))
    return els


def render_13_popgen_muller_ratchet(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Muller's ratchet: mutation-load class histogram with stochastic loss of k=0 class & ratchet clicks."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    els = axes_frame(18.0, 100.0, 110.0, 24.0, stroke=p["stroke"], ticks=5)

    # Mutation load classes k=0..6
    n_bars = 6 + (idx % 2)
    bw = 74.0 / n_bars
    lost_k = 1 + (idx % 2)
    heights = [16, 36, 58, 66, 52, 32, 18][:n_bars]
    shift = idx % 3
    for k in range(n_bars):
        bx = 24.0 + k * (bw + 2.0)
        bh = clamp(heights[(k + shift) % n_bars] + ((idx * 3.1 + k * 5.0) % 13.0) - 6.0 + idx * 0.25, 12.0, 72.0)
        by = 100.0 - bh
        is_lost = k < lost_k
        els.append(
            rect(
                bx,
                by,
                bw - 1.5,
                bh,
                rx=1.5,
                fill=p2["tint"] if is_lost else p["base"],
                stroke=p2["stroke"] if is_lost else p["stroke"],
                sw=1.15,
                role="contour",
            )
        )
        if is_lost:
            # Cross-out X over extinct least-loaded class
            els.append(line(bx + 2.0, by + 2.0, bx + bw - 3.5, 98.0, stroke=p2["stroke"], sw=1.15, role="detail"))
            els.append(line(bx + bw - 3.5, by + 2.0, bx + 2.0, 98.0, stroke=p2["stroke"], sw=1.15, role="detail"))

    # Irreversible ratchet click arc across top
    els.extend(curved_arrow(30.0, 32.0, 56.0, 16.0, 82.0, 30.0, stroke=p2["stroke"], sw=1.45))
    # Ratchet gear pawl tooth
    els.append(polygon([(52, 22), (60, 19), (58, 27)], fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    return els


def render_14_popgen_admixture_bars(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Population structure / admixture stacked ancestry barplot across individuals (K=2..4)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    p3 = sec_pal(pal, 2)
    p4 = sec_pal(pal, 3)
    k_pops = prm.get("K", 2 + (idx % 3))
    n_ind = 8 + (idx % 3)
    els: List[str] = []

    # Frame
    els.append(rect(18.0, 24.0, 92.0, 76.0, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))

    cols = [p["base"], p2["base"], p3["base"], p4["base"]]
    bw = 90.0 / n_ind
    for i in range(n_ind):
        u = i / max(1, n_ind - 1)
        bx = 19.0 + i * bw
        # Smooth cline + admixture proportions
        if k_pops == 2:
            f1 = clamp(0.92 - 0.84 * u + 0.08 * math.sin(i * 1.7 + idx), 0.05, 0.95)
            fracs = [f1, 1.0 - f1]
        elif k_pops == 3:
            w1 = max(0.04, 1.0 - 2.0 * u)
            w2 = max(0.04, 1.0 - abs(2.0 * u - 1.0))
            w3 = max(0.04, 2.0 * u - 1.0)
            s = w1 + w2 + w3
            fracs = [w1 / s, w2 / s, w3 / s]
        else:
            w = [max(0.04, math.exp(-((u - c / 3.0) ** 2) / 0.09)) for c in range(4)]
            s = sum(w)
            fracs = [v / s for v in w]

        cy = 25.0
        for c, fr in enumerate(fracs):
            h = fr * 74.0
            if h >= 1.2:
                els.append(rect(bx + 0.6, cy, bw - 1.2, h, fill=cols[c], stroke="none"))
            cy += h

    # Deme separator vertical lines
    for sep in range(1, k_pops):
        sx = 19.0 + sep * (90.0 / k_pops)
        els.append(line(sx, 24.0, sx, 100.0, stroke=p["stroke"], sw=1.1, role="detail"))

    # Bottom ancestry legend pills
    for c in range(k_pops):
        lx = 24.0 + c * 22.0
        els.append(rect(lx, 105.0, 14.0, 5.0, rx=2.0, fill=cols[c], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_15_speciation_modes(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Speciation modes: allopatric barrier, peripatric isolate, parapatric hybrid zone, sympatric niche."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    mode = prm.get("mode", ("allopatric", "peripatric", "parapatric", "sympatric")[idx % 4])
    els: List[str] = []

    # Ancestral population oval at top
    dv = (idx - 9.5) * 0.35
    els.append(ellipse(64.0, 30.0, 27.0 + abs(dv), 10.5 + (idx % 3) * 0.6, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    for dx in (-14, -4, 6, 15):
        els.append(circle(64.0 + dx + dv * 0.4, 30.0 + ((dx + idx) % 5) - 2.0, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Downward evolutionary time arrow
    els.extend(curved_arrow(64.0, 42.0, 64.0, 50.0, 64.0, 58.0, stroke=p["stroke"], sw=1.3))

    if mode == "allopatric":
        # Two separated ranges with geographic barrier (mountain/river) in middle
        els.append(ellipse(37.0, 84.0, 19.0, 16.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(91.0, 84.0, 19.0, 16.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Barrier ridge
        els.append(polygon([(60, 106), (64, 62), (68, 106)], fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.2, role="contour"))
    elif mode == "peripatric":
        # Large mainland + small peripheral isolate
        els.append(ellipse(46.0, 84.0, 26.0, 17.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(96.0, 84.0, 11.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.extend(curved_arrow(70.0, 76.0, 82.0, 66.0, 89.0, 75.0, stroke=p2["stroke"], sw=1.2, dash="3 2"))
    elif mode == "parapatric":
        # Adjacent ranges meeting along a hybrid zone cline
        els.append(rect(20.0, 66.0, 44.0, 36.0, rx=10.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(64.0, 66.0, 44.0, 36.0, rx=10.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(rect(58.0, 66.0, 12.0, 36.0, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.0, role="detail"))
    else:
        # Sympatric: nested niche polymorphism inside same range
        els.append(ellipse(64.0, 84.0, 38.0, 20.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64.0, 84.0, 17.0, 11.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Divergent species dots in lower populations
    for x, y, col in ((36, 84, p["base"]), (44, 78, p["base"]), (88, 84, p2["base"]), (96, 88, p2["base"])):
        if mode == "sympatric":
            x = 42 if col == p["base"] else 64
        els.append(circle(x, y, 2.8, fill=col, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_16_macroevo_homolog_beaks(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Macroevolution: Darwin finch beak radiation, homologous tetrapod limbs, endosymbiosis."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    sub = prm.get("sub", ("finch", "limb", "endo", "convergent")[idx % 4])
    els: List[str] = []

    if sub == "finch":
        # Adaptive radiation: central ancestral finch head -> 3 divergent beak morphologies
        dv = (idx - 9.5) * 0.35
        els.append(circle(64.0, 64.0, 11.5 + abs(dv) * 0.3, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(67.0, 62.0, 2.0, fill=p["stroke"], stroke="none"))
        # 3 specialized beaks around periphery (crushing heavy, probing slender, grasping curved)
        heads = [
            (32.0 + dv, 32.0, [(40 + dv, 27), (53 + dv, 32), (40 + dv, 38)], p2["base"]),
            (94.0 - dv, 32.0, [(84 - dv, 30), (68 - dv, 33), (84 - dv, 35)], p3["base"]),
            (64.0 + dv, 96.0, [(72 + dv, 92), (88 + dv, 95), (72 + dv, 100)], p["base"]),
        ]
        for hx, hy, bk, col in heads:
            els.append(circle(hx, hy, 9.5, fill=col, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(polygon(bk, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(circle(hx + (3.0 if hx < 70 else -3.0), hy - 2.0, 1.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
            els.extend(curved_arrow(64.0 + (hx - 64.0) * 0.25, 64.0 + (hy - 64.0) * 0.25, 64.0 + (hx - 64.0) * 0.5, 64.0 + (hy - 64.0) * 0.5, hx - (hx - 64.0) * 0.35, hy - (hy - 64.0) * 0.35, stroke=p["shade"], sw=1.15))
    elif sub == "limb":
        # Homologous tetrapod pentadactyl limb comparison (humerus, radius/ulna, carpals, phalanges)
        for col_i, x0 in enumerate((30.0, 64.0, 98.0)):
            # Humerus
            h_len = (21.0 + (idx % 5) * 0.8) if col_i == 0 else ((15.5 + (idx % 4) * 0.7) if col_i == 1 else (25.0 + (idx % 3) * 0.8))
            els.append(rect(x0 - 4.0, 20.0, 8.0, h_len, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            # Radius & Ulna
            y2 = 22.0 + h_len
            ru_len = 23.0 if col_i == 0 else (14.0 if col_i == 1 else 27.0)
            els.append(rect(x0 - 5.5, y2, 4.5, ru_len, rx=2.0, fill=p2["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(rect(x0 + 1.0, y2, 4.5, ru_len, rx=2.0, fill=p2["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            # Carpals
            y3 = y2 + ru_len + 2.0
            els.append(rect(x0 - 6.0, y3, 12.0, 7.0, rx=2.5, fill=p3["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            # Phalanges fan (3-5 digits)
            y4 = y3 + 9.0
            for d in (-6, 0, 6):
                els.append(line(x0 + d * 0.7, y4, x0 + d * (1.3 if col_i == 1 else 1.0), min(108.0, y4 + (20.0 if col_i == 1 else 15.0)), stroke=p["stroke"], sw=1.3, role="contour"))
    elif sub == "endo":
        # Endosymbiosis: host eukaryote engulfing alpha-proteobacterium / cyanobacterium -> double membrane organelle
        dv = (idx - 9.5) * 0.4
        els.append(ellipse(64.0, 64.0, 44.0, 35.0 + (idx % 3), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Host nucleus + nucleolus
        els.append(circle(44.0 + dv * 0.4, 56.0, 12.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(44.0 + dv * 0.4, 56.0, 4.0, fill=p["shade"], stroke="none"))
        # Engulfed endosymbiont with double membrane (outer phagosomal + inner bacterial)
        ex, ey = 80.0 - dv * 0.3, 68.0 + dv * 0.3
        els.append(ellipse(ex, ey, 17.0, 11.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(ex, ey, 13.0, 8.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
        # Circular endosymbiont genome plasmid + cristae/thylakoid folds
        els.append(circle(ex, ey, 3.8, fill="none", stroke=WHITE_LUMEN, sw=1.1, role="detail"))
        els.append(circle(36.0, 78.0, 3.2, fill=p3["tint"], stroke=p3["stroke"], sw=0.95, role="detail"))
        els.append(circle(52.0, 84.0, 2.8, fill=p3["tint"], stroke=p3["stroke"], sw=0.95, role="detail"))
        # Gene transfer arrow from endosymbiont to host nucleus
        els.extend(curved_arrow(ex - 10.0, ey - 8.0, 62.0, 46.0, 55.0, 52.0, stroke=p3["stroke"], sw=1.25, dash="3 2"))
    else:
        # Convergent evolution: 3 distantly related fusiform aquatic vertebrates (shark, ichthyosaur, dolphin)
        for k, y in enumerate((32.0, 64.0, 96.0)):
            col = (p["base"], p2["base"], p3["base"])[k]
            body = f"M 24 {fmt(y)} Q 54 {fmt(y - 11)} 92 {fmt(y)} Q 54 {fmt(y + 11)} 24 {fmt(y)} Z"
            tail = f"M 90 {fmt(y)} L 106 {fmt(y - 9)} L 100 {fmt(y)} L 106 {fmt(y + 9)} Z"
            dorsal = f"M 52 {fmt(y - 7)} L 60 {fmt(y - 15)} L 66 {fmt(y - 6)} Z"
            els.append(path(body, fill=col, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(path(tail, fill=col, stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path(dorsal, fill=col, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(34.0, y - 1.5, 1.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# DOMAIN C: ECOLOGICAL DYNAMICS & COMMUNITY ECOLOGY (Archetypes 17-23)
# ===========================================================================

def render_17_eco_lotka_volterra(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Lotka-Volterra predator-prey oscillations (time series) or closed phase-plane limit cycle."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    phase = prm.get("phase", idx % 2 == 1)
    els = axes_frame(20.0, 102.0, 108.0, 22.0, stroke=p["stroke"], ticks=4)

    if phase:
        # Phase plane nested closed limit cycles + nullclines
        cx, cy = 60.0 + idx * 0.45, 64.0 - idx * 0.35
        els.append(line(cx, 24.0, cx, 102.0, stroke=p["base"], sw=1.0, role="detail", dash="3 2.5"))
        els.append(line(20.0, cy, 106.0, cy, stroke=p2["base"], sw=1.0, role="detail", dash="3 2.5"))
        for rx, ry, sw in ((33.0, 27.0, 1.45), (21.5, 17.5, 1.25), (10.5, 8.5, 1.1)):
            els.append(ellipse(cx, cy, rx, ry, fill="none", stroke=p["stroke"], sw=sw, role="contour"))
        # Direction arrows on outer orbit
        els.append(arrow_head(cx, cy - 27.0, 0.0, 4.5, fill=p2["stroke"]))
        els.append(arrow_head(cx, cy + 27.0, math.pi, 4.5, fill=p2["stroke"]))
        els.append(circle(cx, cy, 3.2, fill=p2["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Coupled phase-lagged predator-prey oscillations
        freq = 1.65 + idx * 0.06
        damp = 0.0 if idx % 4 != 2 else 0.35
        prey_pts, pred_pts = [], []
        for i in range(41):
            u = i / 40.0
            x = 20.0 + u * 88.0
            env = math.exp(-damp * u)
            y_prey = 62.0 - 28.0 * env * math.sin(2.0 * math.pi * freq * u)
            y_pred = 66.0 - 24.0 * env * math.sin(2.0 * math.pi * freq * u - 1.25)
            prey_pts.append((x, y_prey))
            pred_pts.append((x, y_pred))
        els.append(path(pts_to_d(prey_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(pts_to_d(pred_pts), fill="none", stroke=p2["stroke"], sw=1.45, role="contour", dash="4 2.5" if idx % 3 == 0 else None))
        # Highlight phase lag arrow
        els.extend(curved_arrow(36.0, 26.0, 44.0, 20.0, 52.0, 26.0, stroke=p2["stroke"], sw=1.15))
        els.append(circle(prey_pts[-1][0], prey_pts[-1][1], 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(pred_pts[-1][0], pred_pts[-1][1], 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    return els


def render_18_eco_growth_carrying_k(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Logistic carrying capacity K vs. exponential J-curve, Allee effect & overshoot."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    els = axes_frame(20.0, 102.0, 108.0, 22.0, stroke=p["stroke"], ticks=4)

    ky = 32.0 + idx * 0.65
    # Carrying capacity K dashed asymptote
    els.append(line(20.0, ky, 108.0, ky, stroke=p2["stroke"], sw=1.2, role="detail", dash="4 3"))

    # Exponential r-growth J-curve
    exp_pts = [(20.0 + i * 2.2, clamp(100.0 - 3.5 * math.exp(i * 0.14), 22.0, 100.0)) for i in range(26)]
    els.append(path(pts_to_d(exp_pts), fill="none", stroke=p2["base"], sw=1.35, role="detail", dash="3 2.5"))

    # Logistic S-curve (or damped overshoot)
    overshoot = prm.get("overshoot", idx % 3 == 1)
    log_pts = []
    mid_u = 0.33 + (idx % 5) * 0.02
    for i in range(37):
        u = i / 36.0
        x = 20.0 + u * 88.0
        s = 1.0 / (1.0 + math.exp(-10.0 * (u - mid_u)))
        if overshoot and u > mid_u + 0.06:
            s += 0.22 * math.exp(-4.5 * (u - mid_u - 0.06)) * math.sin(18.0 * (u - mid_u - 0.06))
        y = 100.0 - s * (100.0 - ky)
        log_pts.append((x, clamp(y, 20.0, 101.0)))

    els.append(path(pts_to_d(log_pts), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    # Inflection point (K/2 max growth rate dN/dt) + reference lines
    inf_x = 20.0 + mid_u * 88.0
    inf_y = 0.5 * (100.0 + ky)
    els.append(line(20.0, inf_y, inf_x, inf_y, stroke=p["base"], sw=0.95, role="detail", dash="2.5 2"))
    els.append(line(inf_x, inf_y, inf_x, 102.0, stroke=p["base"], sw=0.95, role="detail", dash="2.5 2"))
    els.append(circle(inf_x, inf_y, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(106.0, ky, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    els.append(circle(20.0, 99.0, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_19_eco_trophic_pyramid(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Trophic energy/biomass/numbers pyramid (upright 10% rule or inverted marine pyramid)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    p3 = sec_pal(pal, 2)
    inverted = prm.get("inverted", idx % 5 == 4)
    n_tiers = prm.get("tiers", 4 + (idx % 2))
    els: List[str] = []

    cols = [p["base"], p2["base"], p3["base"], p["shade"], p2["shade"]]
    tier_h = 82.0 / n_tiers
    w_scale = 64.0 + idx * 0.75
    for t in range(n_tiers):
        frac = (t + 1) / n_tiers if not inverted else (n_tiers - t) / n_tiers
        w_bot = 14.0 + frac * w_scale
        w_top = max(8.0, w_bot - (w_scale / n_tiers) * (0.85 if not inverted else -0.85))
        if inverted:
            w_bot, w_top = w_top, w_bot
        y_top = 20.0 + t * tier_h
        y_bot = y_top + tier_h - 2.0
        pts = [
            (64.0 - w_top * 0.5, y_top),
            (64.0 + w_top * 0.5, y_top),
            (64.0 + w_bot * 0.5, y_bot),
            (64.0 - w_bot * 0.5, y_bot),
        ]
        els.append(polygon(pts, fill=cols[t % len(cols)], stroke=p["stroke"], sw=1.35, role="contour"))

    # Upward 10% energy transfer arrow on left & heat dissipation arrows on right
    els.extend(curved_arrow(18.0, 96.0, 16.0, 62.0, 22.0, 26.0, stroke=p["stroke"], sw=1.3))
    for k in range(3):
        hy = 34.0 + k * 24.0
        els.extend(curved_arrow(86.0 + k * 4.0, hy, 98.0, hy - 4.0, 108.0, hy - 8.0, stroke=p3["stroke"], sw=1.1, dash="2.5 2"))
    return els


def render_20_eco_food_web_cascade(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Food web & keystone species trophic cascade interaction network."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    cascade = prm.get("cascade", idx % 2 == 0)
    els: List[str] = []

    dv = (idx - 9.5) * 0.45
    if cascade:
        # 4-level linear/branched keystone trophic cascade
        nodes = [(64.0 + dv * 0.3, 24.0, p2["base"], 8.5 + (idx % 3) * 0.4), (44.0 + dv, 52.0, p["base"], 7.0), (84.0 - dv, 52.0, p["base"], 7.0), (64.0 - dv * 0.3, 80.0, p3["base"], 8.0), (64.0, 104.0, p["tint"], 6.5)]
        edges = [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4)]
        for a, b in edges:
            x1, y1, _, r1 = nodes[a]
            x2, y2, _, r2 = nodes[b]
            ang = math.atan2(y2 - y1, x2 - x1)
            sx, sy = x1 + r1 * math.cos(ang), y1 + r1 * math.sin(ang)
            ex, ey = x2 - (r2 + 2.0) * math.cos(ang), y2 - (r2 + 2.0) * math.sin(ang)
            els.extend(curved_arrow(sx, sy, 0.5 * (sx + ex), 0.5 * (sy + ey), ex, ey, stroke=p["stroke"], sw=1.3))
        # Indirect positive cascade arc on side
        els.extend(curved_arrow(74.0, 26.0, 108.0, 52.0, 74.0, 80.0, stroke=p2["stroke"], sw=1.25, dash="3.5 2.5"))
        for k, (nx, ny, col, r) in enumerate(nodes):
            els.append(circle(nx, ny, r, fill=col, stroke=p["stroke"], sw=1.35 if k == 0 else 1.2, role="contour"))
    else:
        # Complex multi-trophic food web graph
        nodes = [
            (64.0 + dv * 0.4, 24.0, p2["base"], 7.5),
            (34.0 + dv * 0.5, 48.0, p["base"], 6.5),
            (64.0 - dv * 0.3, 50.0, p["base"], 6.5),
            (94.0 - dv * 0.5, 48.0, p["base"], 6.5),
            (28.0 + dv * 0.3, 80.0, p3["base"], 6.0),
            (54.0, 82.0 + dv * 0.3, p3["base"], 6.0),
            (76.0, 82.0 - dv * 0.3, p3["base"], 6.0),
            (100.0 - dv * 0.3, 80.0, p3["base"], 6.0),
            (64.0, 104.0, p["tint"], 6.5),
        ]
        links = [(4, 1), (4, 2), (5, 1), (5, 2), (6, 2), (6, 3), (7, 3), (1, 0), (2, 0), (3, 0), (8, 4), (8, 5), (8, 6), (8, 7)]
        if idx % 3 == 0:
            links.append((5, 3))
        for a, b in links:
            x1, y1, _, _ = nodes[a]
            x2, y2, _, _ = nodes[b]
            els.append(line(x1, y1, x2, y2, stroke=p["shade"], sw=1.1, role="detail"))
        for nx, ny, col, r in nodes:
            els.append(circle(nx, ny, r, fill=col, stroke=p["stroke"], sw=1.25, role="contour"))
    return els


# ===========================================================================
# SPECS FOR ARCHETYPES 01-20 (400 icons)
# ===========================================================================

SPECS_PART1: List[Tuple[Callable[..., List[str]], List[Tuple[str, str, str, str, List[str], List[str], Dict[str, Any]]]]] = [
    (render_01_phylo_rooted_rect, [
        ("phylo_rooted_phylogram", "Rooted Rectangular Phylogram", "signaling-arrows", "slate_blue", ["phylogeny", "tree", "phylogram", "evolution"], ["EDAM:topic_3293", "CDAO:0000012"], {"tips": 6, "ultrametric": False}),
        ("phylo_rooted_cladogram", "Rooted Rectangular Cladogram", "signaling-arrows", "sage_teal", ["cladogram", "phylogeny", "evolution"], ["EDAM:topic_3293"], {"tips": 6, "ultrametric": True}),
        ("phylo_outgroup_rooting", "Outgroup Rooted Phylogenetic Tree", "signaling-arrows", "terracotta", ["outgroup", "rooting", "phylogeny"], ["EDAM:topic_3293"], {"tips": 5, "outgroup": True}),
        ("phylo_pectinate_ladder", "Pectinate Ladderized Phylogeny", "signaling-arrows", "dusty_plum", ["pectinate", "ladderized", "tree"], ["EDAM:topic_3293"], {"tips": 6, "pectinate": True}),
        ("phylo_balanced_bifurcating", "Balanced Bifurcating Tree", "signaling-arrows", "muted_ochre", ["bifurcating", "balanced", "phylogeny"], ["EDAM:topic_3293"], {"tips": 8, "ultrametric": True}),
        ("phylo_bootstrap_support", "Bootstrap Node Support Tree", "signaling-arrows", "slate_blue", ["bootstrap", "node_support", "phylogenetics"], ["EDAM:topic_3293"], {"tips": 7, "ultrametric": False}),
        ("phylo_bayesian_posterior", "Bayesian Posterior Probability Tree", "signaling-arrows", "dusty_plum", ["bayesian", "posterior", "phylogeny"], ["EDAM:topic_3293"], {"tips": 5, "ultrametric": True}),
        ("phylo_maximum_likelihood", "Maximum Likelihood Phylogram", "signaling-arrows", "sage_teal", ["maximum_likelihood", "branch_length", "phylogeny"], ["EDAM:topic_3293"], {"tips": 7, "ultrametric": False, "highlight": False}),
        ("phylo_parsimony_tree", "Maximum Parsimony Cladogram", "signaling-arrows", "lab_graphite", ["parsimony", "cladistics", "phylogeny"], ["EDAM:topic_3293"], {"tips": 6, "ultrametric": True, "highlight": False}),
        ("phylo_sister_taxa", "Sister Taxa Divergence Clade", "signaling-arrows", "terracotta", ["sister_taxa", "clade", "phylogeny"], ["EDAM:topic_3293"], {"tips": 5, "highlight": True}),
        ("phylo_basal_lineage", "Basal Lineage Divergence Tree", "signaling-arrows", "muted_ochre", ["basal_lineage", "early_branching", "phylogeny"], ["EDAM:topic_3293"], {"tips": 6, "pectinate": True, "outgroup": True}),
        ("phylo_long_branch_attraction", "Long Branch Attraction Phylogram", "signaling-arrows", "terracotta", ["long_branch_attraction", "artifact", "phylogenetics"], ["EDAM:topic_3293"], {"tips": 5, "ultrametric": False}),
        ("phylo_crown_group_clade", "Crown Group Clade Highlight", "signaling-arrows", "sage_teal", ["crown_group", "clade", "paleobiology"], ["EDAM:topic_3293"], {"tips": 7, "highlight": True, "ultrametric": True}),
        ("phylo_stem_group_tree", "Stem Group Phylogenetic Tree", "signaling-arrows", "lab_graphite", ["stem_group", "fossil", "phylogeny"], ["EDAM:topic_3293"], {"tips": 6, "pectinate": True, "highlight": False}),
        ("phylo_supertree_consensus", "Majority Rule Consensus Tree", "signaling-arrows", "slate_blue", ["consensus_tree", "supertree", "phylogenetics"], ["EDAM:topic_3293"], {"tips": 8, "ultrametric": False}),
        ("phylo_ortholog_gene_tree", "Orthologous Gene Family Tree", "dna-rna-crispr", "dusty_plum", ["ortholog", "gene_tree", "comparative_genomics"], ["SO:0000704"], {"tips": 6, "ultrametric": False}),
        ("phylo_paralog_duplication", "Paralogous Gene Duplication Tree", "dna-rna-crispr", "terracotta", ["paralog", "gene_duplication", "evolution"], ["SO:0000704"], {"tips": 7, "outgroup": True}),
        ("phylo_viral_transmission", "Pathogen Transmission Phylogram", "viruses-microbes", "terracotta", ["phylodynamics", "transmission", "epidemiology"], ["EDAM:topic_3293"], {"tips": 8, "pectinate": True}),
        ("phylo_microbiome_16s", "Microbial Ribosomal Phylogeny", "viruses-microbes", "sage_teal", ["16s_rrna", "microbiome", "phylogeny"], ["EDAM:topic_3293"], {"tips": 7, "ultrametric": True}),
        ("phylo_species_delimitation", "Molecular Species Delimitation Tree", "signaling-arrows", "muted_ochre", ["species_delimitation", "barcoding", "taxonomy"], ["EDAM:topic_3293"], {"tips": 6, "highlight": True, "outgroup": False}),
    ]),
    (render_02_phylo_unrooted_radial, [
        ("phylo_unrooted_tree", "Unrooted Radial Phylogenetic Tree", "signaling-arrows", "slate_blue", ["unrooted_tree", "radial", "phylogeny"], ["EDAM:topic_3293"], {"clades": 4, "split": True}),
        ("phylo_star_phylogeny", "Star Radiation Phylogeny", "signaling-arrows", "muted_ochre", ["star_phylogeny", "polytomy", "radiation"], ["EDAM:topic_3293"], {"clades": 5, "split": False}),
        ("phylo_split_network", "Phylogenetic Split Network", "signaling-arrows", "dusty_plum", ["split_network", "reticulation", "phylogeny"], ["EDAM:topic_3293"], {"clades": 4, "split": True}),
        ("phylo_three_domains", "Three Domains of Life Unrooted Tree", "viruses-microbes", "sage_teal", ["archaea", "bacteria", "eukarya", "tree_of_life"], ["NCBITaxon:131567"], {"clades": 3, "split": True}),
        ("phylo_haplotype_network", "Mitochondrial Haplotype Network", "dna-rna-crispr", "terracotta", ["haplotype_network", "popgen", "phylogeography"], ["EDAM:topic_3293"], {"clades": 5, "split": False}),
        ("phylo_neighbor_joining", "Neighbor Joining Radial Tree", "signaling-arrows", "lab_graphite", ["neighbor_joining", "distance_matrix", "phylogeny"], ["EDAM:topic_3293"], {"clades": 4, "split": True}),
        ("phylo_protein_superfamily", "Protein Superfamily Radial Tree", "proteins-molecules", "slate_blue", ["protein_family", "homologs", "evolution"], ["EDAM:topic_3293"], {"clades": 5, "split": True}),
        ("phylo_adaptive_clade_star", "Rapid Adaptive Radiation Star", "signaling-arrows", "sage_teal", ["adaptive_radiation", "explosive", "evolution"], ["EDAM:topic_3293"], {"clades": 6, "split": False}),
        ("phylo_viral_clade_radial", "Viral Strain Radial Phylogeny", "viruses-microbes", "terracotta", ["viral_clade", "strain", "phylodynamics"], ["EDAM:topic_3293"], {"clades": 4, "split": False}),
        ("phylo_quartet_topology", "Four-Taxon Quartet Tree", "signaling-arrows", "dusty_plum", ["quartet", "unrooted", "topology"], ["EDAM:topic_3293"], {"clades": 4, "split": True}),
        ("phylo_metagenome_bins", "Metagenomic Clade Cluster Tree", "viruses-microbes", "sage_teal", ["metagenomics", "mag", "phylogeny"], ["EDAM:topic_3293"], {"clades": 5, "split": True}),
        ("phylo_gpcr_evolution", "Receptor Family Radial Phylogeny", "receptors-membranes", "slate_blue", ["receptor_evolution", "radial", "phylogeny"], ["EDAM:topic_3293"], {"clades": 5, "split": False}),
        ("phylo_metazoan_phyla", "Metazoan Phyla Unrooted Tree", "animals-anatomy", "muted_ochre", ["metazoa", "phyla", "evolution"], ["NCBITaxon:33208"], {"clades": 5, "split": True}),
        ("phylo_fungal_lineages", "Fungal Division Radial Tree", "viruses-microbes", "terracotta", ["fungi", "mycology", "phylogeny"], ["NCBITaxon:4751"], {"clades": 4, "split": False}),
        ("phylo_angiosperm_clades", "Angiosperm Clade Radial Tree", "signaling-arrows", "sage_teal", ["angiosperms", "botany", "phylogeny"], ["NCBITaxon:3398"], {"clades": 5, "split": True}),
        ("phylo_marine_protists", "Marine Eukaryote Protist Tree", "viruses-microbes", "slate_blue", ["protists", "sar_supergroup", "marine"], ["EDAM:topic_3293"], {"clades": 6, "split": True}),
        ("phylo_unrooted_distance", "Evolutionary Distance Radial Graph", "signaling-arrows", "lab_graphite", ["genetic_distance", "unrooted", "phylogeny"], ["EDAM:topic_3293"], {"clades": 3, "split": False}),
        ("phylo_clonal_complex", "Bacterial Clonal Complex Network", "viruses-microbes", "dusty_plum", ["clonal_complex", "mlst", "microbiology"], ["EDAM:topic_3293"], {"clades": 4, "split": False}),
        ("phylo_gene_cluster_net", "Biosynthetic Gene Cluster Tree", "dna-rna-crispr", "muted_ochre", ["bgc", "secondary_metabolite", "evolution"], ["EDAM:topic_3293"], {"clades": 5, "split": True}),
        ("phylo_immune_repertoire", "Clonal Lineage B-Cell Radial Tree", "cells-immune", "terracotta", ["clonal_lineage", "affinity_maturation", "evolution"], ["GO:0002376"], {"clades": 4, "split": True}),
    ]),
    (render_03_phylo_circular_fan, [
        ("phylo_circular_fan", "Circular Fan Cladogram", "signaling-arrows", "slate_blue", ["circular_tree", "fan_cladogram", "phylogeny"], ["EDAM:topic_3293"], {"tips": 10, "sweep": 300.0}),
        ("phylo_tree_of_life_ring", "Circular Tree of Life Ring", "signaling-arrows", "sage_teal", ["tree_of_life", "biodiversity", "circular"], ["EDAM:topic_3293"], {"tips": 12, "sweep": 330.0}),
        ("phylo_taxonomic_wheel", "Taxonomic Hierarchy Wheel", "signaling-arrows", "muted_ochre", ["taxonomy", "hierarchy", "systematics"], ["EDAM:topic_3293"], {"tips": 9, "sweep": 310.0}),
        ("phylo_microbiome_cladogram", "Microbiome Abundance Cladogram", "viruses-microbes", "sage_teal", ["microbiome", "lefse", "cladogram"], ["EDAM:topic_3293"], {"tips": 12, "sweep": 340.0}),
        ("phylo_vertebrate_fan", "Vertebrate Orders Circular Tree", "animals-anatomy", "terracotta", ["vertebrates", "orders", "phylogeny"], ["NCBITaxon:7742"], {"tips": 10, "sweep": 290.0}),
        ("phylo_insect_orders_fan", "Insect Orders Circular Phylogeny", "animals-anatomy", "muted_ochre", ["insects", "hexapoda", "phylogeny"], ["NCBITaxon:50557"], {"tips": 11, "sweep": 320.0}),
        ("phylo_marine_fish_fan", "Teleost Fish Circular Phylogeny", "animals-anatomy", "slate_blue", ["teleost", "ichthyology", "marine"], ["NCBITaxon:32443"], {"tips": 10, "sweep": 315.0}),
        ("phylo_bird_radiation_fan", "Avian Neoaves Circular Fan Tree", "animals-anatomy", "dusty_plum", ["aves", "ornithology", "radiation"], ["NCBITaxon:8782"], {"tips": 12, "sweep": 335.0}),
        ("phylo_mammal_orders_fan", "Placental Mammal Circular Tree", "animals-anatomy", "terracotta", ["mammalia", "eutheria", "phylogeny"], ["NCBITaxon:40674"], {"tips": 9, "sweep": 285.0}),
        ("phylo_plant_families_fan", "Vascular Plant Circular Phylogeny", "signaling-arrows", "sage_teal", ["tracheophyta", "botany", "circular"], ["NCBITaxon:58023"], {"tips": 11, "sweep": 310.0}),
        ("phylo_coral_clades_fan", "Scleractinian Coral Circular Tree", "animals-anatomy", "terracotta", ["scleractinia", "coral", "marine"], ["NCBITaxon:6125"], {"tips": 8, "sweep": 275.0}),
        ("phylo_archaea_fan", "Archaeal Superphyla Circular Tree", "viruses-microbes", "dusty_plum", ["archaea", "asgard", "phylogeny"], ["NCBITaxon:2157"], {"tips": 10, "sweep": 305.0}),
        ("phylo_phage_diversity_fan", "Bacteriophage Diversity Fan Tree", "viruses-microbes", "lab_graphite", ["bacteriophage", "virome", "phylogeny"], ["NCBITaxon:10239"], {"tips": 12, "sweep": 325.0}),
        ("phylo_diatom_clades_fan", "Diatom Lineages Circular Tree", "viruses-microbes", "slate_blue", ["bacillariophyta", "diatom", "marine"], ["NCBITaxon:2836"], {"tips": 9, "sweep": 295.0}),
        ("phylo_amphibian_fan", "Amphibian Clades Circular Tree", "animals-anatomy", "sage_teal", ["amphibia", "herpetology", "phylogeny"], ["NCBITaxon:8292"], {"tips": 8, "sweep": 280.0}),
        ("phylo_mollusk_fan", "Molluscan Classes Circular Tree", "animals-anatomy", "muted_ochre", ["mollusca", "marine", "phylogeny"], ["NCBITaxon:6447"], {"tips": 10, "sweep": 300.0}),
        ("phylo_crustacean_fan", "Crustacean Circular Phylogeny", "animals-anatomy", "terracotta", ["crustacea", "arthropoda", "marine"], ["NCBITaxon:6657"], {"tips": 11, "sweep": 318.0}),
        ("phylo_echinoderm_fan", "Echinoderm Classes Circular Tree", "animals-anatomy", "dusty_plum", ["echinodermata", "marine", "phylogeny"], ["NCBITaxon:7586"], {"tips": 8, "sweep": 290.0}),
        ("phylo_pangenome_fan", "Bacterial Pangenome Circular Tree", "dna-rna-crispr", "slate_blue", ["pangenome", "comparative_genomics", "circular"], ["EDAM:topic_3293"], {"tips": 12, "sweep": 345.0}),
        ("phylo_biodiversity_arc", "Phylogenetic Diversity Arc Index", "signaling-arrows", "lab_graphite", ["phylogenetic_diversity", "conservation", "ecology"], ["PCO:0000001"], {"tips": 9, "sweep": 270.0}),
    ]),
    (render_04_phylo_timetree, [
        ("phylo_dated_timetree", "Dated Molecular Clock Timetree", "dna-rna-crispr", "slate_blue", ["molecular_clock", "timetree", "divergence_time"], ["EDAM:topic_3293"], {}),
        ("phylo_fossil_calibrated_tree", "Fossil-Calibrated Divergence Tree", "dna-rna-crispr", "muted_ochre", ["fossil_calibration", "node_dating", "paleobiology"], ["EDAM:topic_3293"], {}),
        ("phylo_relaxed_clock", "Relaxed Molecular Clock Tree", "dna-rna-crispr", "dusty_plum", ["relaxed_clock", "rate_heterogeneity", "evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_strict_clock", "Strict Molecular Clock Ultrametric Tree", "dna-rna-crispr", "sage_teal", ["strict_clock", "ultrametric", "molecular_evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_hpd_confidence_bars", "Divergence Time 95 Percent HPD Bars", "dna-rna-crispr", "terracotta", ["hpd_interval", "bayesian_dating", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_tip_dating_tree", "Fossilized Birth-Death Tip Dating", "dna-rna-crispr", "lab_graphite", ["tip_dating", "fbd_process", "paleobiology"], ["EDAM:topic_3293"], {}),
        ("phylo_cambrian_explosion_clock", "Cambrian Explosion Molecular Clock", "dna-rna-crispr", "muted_ochre", ["cambrian", "metazoa", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_kpg_radiation_clock", "Post-Cretaceous Mammal Timetree", "dna-rna-crispr", "terracotta", ["kpg_boundary", "mammals", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_angiosperm_timetree", "Angiosperm Origin Molecular Clock", "dna-rna-crispr", "sage_teal", ["angiosperm", "cretaceous", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_hominin_divergence", "Primate Molecular Clock Timetree", "dna-rna-crispr", "slate_blue", ["primate", "divergence", "molecular_clock"], ["EDAM:topic_3293"], {}),
        ("phylo_viral_molecular_clock", "RNA Virus Root-to-Tip Clock Tree", "viruses-microbes", "terracotta", ["viral_clock", "phylodynamics", "mutation_rate"], ["EDAM:topic_3293"], {}),
        ("phylo_mitochondrial_clock", "Mitochondrial Substitution Clock", "dna-rna-crispr", "dusty_plum", ["mtdna", "molecular_clock", "evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_chloroplast_timetree", "Plastid Genome Dated Timetree", "dna-rna-crispr", "sage_teal", ["chloroplast", "plastid", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_substitution_saturation", "Molecular Substitution Rate Tree", "dna-rna-crispr", "lab_graphite", ["substitution_rate", "dn_ds", "evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_neutral_clock", "Neutral Theory Molecular Clock", "dna-rna-crispr", "slate_blue", ["neutral_theory", "kimura", "molecular_clock"], ["EDAM:topic_3293"], {}),
        ("phylo_diversification_rate", "Lineage-Through-Time Dated Tree", "signaling-arrows", "muted_ochre", ["diversification", "speciation_rate", "macroevolution"], ["EDAM:topic_3293"], {}),
        ("phylo_cenozoic_cooling_tree", "Cenozoic Climate Epoch Timetree", "signaling-arrows", "slate_blue", ["cenozoic", "paleoclimate", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_coral_reef_timetree", "Marine Reef Fauna Dated Timetree", "animals-anatomy", "sage_teal", ["reef", "marine_evolution", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_deep_sea_colonization", "Deep-Sea Colonization Timetree", "animals-anatomy", "dusty_plum", ["deep_sea", "colonization", "timetree"], ["EDAM:topic_3293"], {}),
        ("phylo_ancient_dna_clock", "Ancient DNA Tip-Calibrated Clock", "dna-rna-crispr", "terracotta", ["ancient_dna", "paleogenomics", "molecular_clock"], ["EDAM:topic_3293"], {}),
    ]),
    (render_05_phylo_coalescent, [
        ("phylo_gene_in_species_tree", "Gene Tree in Species Tree", "dna-rna-crispr", "slate_blue", ["coalescent", "gene_tree", "species_tree"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_incomplete_lineage_sorting", "Incomplete Lineage Sorting (ILS)", "dna-rna-crispr", "terracotta", ["ils", "deep_coalescence", "phylogenomics"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_multispecies_coalescent", "Multispecies Coalescent Model", "dna-rna-crispr", "sage_teal", ["msc", "coalescent", "species_tree"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_deep_coalescence", "Deep Coalescence Discordance", "dna-rna-crispr", "dusty_plum", ["deep_coalescence", "discordance", "phylogeny"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_anomaly_zone", "Phylogenetic Anomaly Zone Tree", "dna-rna-crispr", "muted_ochre", ["anomaly_zone", "short_internode", "ils"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_hemiplasy_trait", "Hemiplasy Trait Discordance", "dna-rna-crispr", "terracotta", ["hemiplasy", "ils", "trait_evolution"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_concordant_gene_tree", "Concordant Gene-Species Coalescent", "dna-rna-crispr", "sage_teal", ["concordance", "gene_tree", "coalescent"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_ancestral_polymorphism", "Ancestral Polymorphism Retention", "dna-rna-crispr", "slate_blue", ["ancestral_polymorphism", "trans_species", "popgen"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_effective_pop_size_coal", "Effective Population Size Coalescent", "dna-rna-crispr", "lab_graphite", ["ne", "effective_population_size", "coalescent"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_kingman_coalescent", "Kingman Coalescent Genealogy", "dna-rna-crispr", "dusty_plum", ["kingman_coalescent", "genealogy", "popgen"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_tmrca_genealogy", "Time to Most Recent Common Ancestor", "dna-rna-crispr", "muted_ochre", ["tmrca", "mrca", "coalescent"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_short_internal_branch", "Rapid Speciation Short Internode", "dna-rna-crispr", "terracotta", ["rapid_radiation", "short_branch", "ils"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_gene_tree_conflict", "Phylogenomic Gene Tree Conflict", "dna-rna-crispr", "slate_blue", ["phylogenomics", "gene_conflict", "ils"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_concordance_factor", "Gene Concordance Factor Schematic", "dna-rna-crispr", "sage_teal", ["gcf", "concordance_factor", "phylogenomics"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_structured_coalescent", "Structured Deme Coalescent Model", "dna-rna-crispr", "dusty_plum", ["structured_coalescent", "migration", "popgen"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_sex_chromosome_coal", "Sex Chromosome Coalescent Rate", "dna-rna-crispr", "terracotta", ["sex_chromosome", "coalescent", "evolution"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_mitonuclear_discordance", "Mitonuclear Discordance Coalescent", "dna-rna-crispr", "muted_ochre", ["mitonuclear", "discordance", "phylogenetics"], ["EDAM:topic_3293"], {"ils": True}),
        ("phylo_bottleneck_coalescence", "Bottleneck Accelerated Coalescence", "dna-rna-crispr", "lab_graphite", ["bottleneck", "coalescence", "demography"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_haploid_organelle_coal", "Organelle Haploid Coalescent Tree", "organelles", "sage_teal", ["organelle", "haploid", "coalescent"], ["EDAM:topic_3293"], {"ils": False}),
        ("phylo_arg_recombination_coal", "Ancestral Recombination Coalescent", "dna-rna-crispr", "slate_blue", ["arg", "recombination", "coalescent"], ["EDAM:topic_3293"], {"ils": True}),
    ]),
    (render_06_phylo_reticulate_hgt, [
        ("phylo_horizontal_gene_transfer", "Horizontal Gene Transfer (HGT) Network", "dna-rna-crispr", "slate_blue", ["hgt", "lateral_gene_transfer", "reticulate"], ["GO:0009292"], {}),
        ("phylo_introgression_network", "Adaptive Introgression Network", "dna-rna-crispr", "terracotta", ["introgression", "hybridization", "gene_flow"], ["EDAM:topic_3293"], {}),
        ("phylo_hybrid_speciation", "Homoploid Hybrid Speciation Network", "dna-rna-crispr", "sage_teal", ["hybrid_speciation", "reticulate", "evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_allopolyploidy_net", "Allopolyploid Reticulate Evolution", "dna-rna-crispr", "dusty_plum", ["allopolyploidy", "whole_genome_duplication", "plants"], ["EDAM:topic_3293"], {}),
        ("phylo_bacterial_plasmid_hgt", "Bacterial Plasmid Transfer Network", "viruses-microbes", "muted_ochre", ["plasmid", "conjugation", "hgt"], ["GO:0009292"], {}),
        ("phylo_endosymbiotic_gene_transfer", "Endosymbiotic Gene Transfer (EGT)", "dna-rna-crispr", "sage_teal", ["egt", "endosymbiosis", "organelle_evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_abba_baba_introgression", "ABBA-BABA D-Statistic Introgression", "dna-rna-crispr", "terracotta", ["abba_baba", "d_statistic", "introgression"], ["EDAM:topic_3293"], {}),
        ("phylo_ghost_introgression", "Ghost Lineage Introgression Network", "dna-rna-crispr", "lab_graphite", ["ghost_lineage", "archaic_admixture", "introgression"], ["EDAM:topic_3293"], {}),
        ("phylo_viral_reassortment_net", "Viral Segment Reassortment Network", "viruses-microbes", "terracotta", ["reassortment", "segmented_virus", "reticulate"], ["EDAM:topic_3293"], {}),
        ("phylo_phage_transduction_hgt", "Phage-Mediated Transduction HGT", "viruses-microbes", "dusty_plum", ["transduction", "bacteriophage", "hgt"], ["GO:0009292"], {}),
        ("phylo_amr_gene_transfer", "Antimicrobial Resistance Gene Transfer", "viruses-microbes", "terracotta", ["amr", "resistance_gene", "hgt"], ["GO:0009292"], {}),
        ("phylo_transposon_horizontal", "Horizontal Transposon Transfer", "dna-rna-crispr", "muted_ochre", ["transposon", "mobile_element", "hgt"], ["SO:0000101"], {}),
        ("phylo_chloroplast_capture", "Chloroplast Capture Introgression", "dna-rna-crispr", "sage_teal", ["chloroplast_capture", "cytonuclear", "plants"], ["EDAM:topic_3293"], {}),
        ("phylo_archaic_hominin_flow", "Archaic Admixture Gene Flow Tree", "dna-rna-crispr", "slate_blue", ["archaic_admixture", "introgression", "genomics"], ["EDAM:topic_3293"], {}),
        ("phylo_symbiotic_metabolic_hgt", "Metabolic Pathway HGT Network", "dna-rna-crispr", "sage_teal", ["metabolic_hgt", "adaptation", "microbes"], ["GO:0009292"], {}),
        ("phylo_bidirectional_gene_flow", "Bidirectional Hybrid Zone Gene Flow", "dna-rna-crispr", "dusty_plum", ["gene_flow", "hybrid_zone", "introgression"], ["EDAM:topic_3293"], {}),
        ("phylo_reticulate_web_of_life", "Reticulate Web of Life Network", "signaling-arrows", "slate_blue", ["web_of_life", "reticulate_evolution", "phylogeny"], ["EDAM:topic_3293"], {}),
        ("phylo_coral_reticulate", "Marine Coral Reticulate Hybridization", "animals-anatomy", "terracotta", ["coral", "reticulate", "marine_evolution"], ["EDAM:topic_3293"], {}),
        ("phylo_cichlid_introgression", "Cichlid Adaptive Introgression", "animals-anatomy", "muted_ochre", ["cichlid", "adaptive_radiation", "introgression"], ["EDAM:topic_3293"], {}),
        ("phylo_fungal_hgt_cluster", "Fungal Gene Cluster Horizontal Transfer", "viruses-microbes", "lab_graphite", ["fungal_hgt", "gene_cluster", "evolution"], ["GO:0009292"], {}),
    ]),
    (render_07_phylo_clade_types, [
        ("phylo_monophyletic_clade", "Monophyletic (Holophyletic) Clade", "signaling-arrows", "sage_teal", ["monophyletic", "clade", "cladistics"], ["EDAM:topic_3293"], {"mode": "mono"}),
        ("phylo_paraphyletic_grade", "Paraphyletic Evolutionary Grade", "signaling-arrows", "muted_ochre", ["paraphyletic", "grade", "cladistics"], ["EDAM:topic_3293"], {"mode": "para"}),
        ("phylo_polyphyletic_group", "Polyphyletic Convergent Grouping", "signaling-arrows", "terracotta", ["polyphyletic", "homoplasy", "cladistics"], ["EDAM:topic_3293"], {"mode": "poly"}),
        ("phylo_synapomorphy_trait", "Synapomorphy Shared Derived Trait", "signaling-arrows", "slate_blue", ["synapomorphy", "derived_character", "cladistics"], ["EDAM:topic_3293"], {"mode": "synapo"}),
        ("phylo_symplesiomorphy_trait", "Symplesiomorphy Ancestral Trait", "signaling-arrows", "lab_graphite", ["symplesiomorphy", "ancestral_state", "cladistics"], ["EDAM:topic_3293"], {"mode": "para"}),
        ("phylo_autapomorphy_trait", "Autapomorphy Unique Derived Trait", "signaling-arrows", "dusty_plum", ["autapomorphy", "character_state", "cladistics"], ["EDAM:topic_3293"], {"mode": "synapo"}),
        ("phylo_homoplasy_convergence", "Homoplasy Convergent Trait Gain", "signaling-arrows", "terracotta", ["homoplasy", "convergence", "character_evolution"], ["EDAM:topic_3293"], {"mode": "poly"}),
        ("phylo_character_reversal", "Evolutionary Character Reversal", "signaling-arrows", "muted_ochre", ["reversal", "trait_loss", "cladistics"], ["EDAM:topic_3293"], {"mode": "para"}),
        ("phylo_ancestral_state_recon", "Ancestral State Reconstruction Tree", "signaling-arrows", "slate_blue", ["asr", "ancestral_state", "phylogenetics"], ["EDAM:topic_3293"], {"mode": "mono"}),
        ("phylo_cladistic_polarity", "Character State Polarity Outgroup", "signaling-arrows", "sage_teal", ["polarity", "cladistics", "systematics"], ["EDAM:topic_3293"], {"mode": "synapo"}),
        ("phylo_nested_clades", "Nested Monophyletic Hierarchy", "signaling-arrows", "slate_blue", ["nested_clades", "monophyly", "taxonomy"], ["EDAM:topic_3293"], {"mode": "mono"}),
        ("phylo_reptilia_paraphyly", "Traditional Paraphyletic Taxon", "animals-anatomy", "muted_ochre", ["paraphyly", "taxonomy", "vertebrates"], ["EDAM:topic_3293"], {"mode": "para"}),
        ("phylo_winged_polyphyly", "Convergent Flight Polyphyletic Group", "animals-anatomy", "terracotta", ["polyphyly", "flight", "convergence"], ["EDAM:topic_3293"], {"mode": "poly"}),
        ("phylo_key_innovation_node", "Key Innovation Clade Radiation", "signaling-arrows", "dusty_plum", ["key_innovation", "synapomorphy", "macroevolution"], ["EDAM:topic_3293"], {"mode": "synapo"}),
        ("phylo_morphological_matrix", "Morphological Cladistic Character Tree", "signaling-arrows", "lab_graphite", ["morphology", "cladistics", "paleobiology"], ["EDAM:topic_3293"], {"mode": "mono"}),
        ("phylo_discrete_trait_map", "Discrete Trait Mapping on Phylogeny", "signaling-arrows", "sage_teal", ["trait_mapping", "comparative_method", "evolution"], ["EDAM:topic_3293"], {"mode": "para"}),
        ("phylo_parallel_evolution", "Parallel Evolution Sister Clades", "signaling-arrows", "terracotta", ["parallel_evolution", "homoplasy", "evolution"], ["EDAM:topic_3293"], {"mode": "poly"}),
        ("phylo_trait_coevolution", "Correlated Trait Evolution Tree", "signaling-arrows", "slate_blue", ["coevolution", "correlated_traits", "phylogeny"], ["EDAM:topic_3293"], {"mode": "synapo"}),
        ("phylo_clade_crown_stem", "Monophyletic Crown Clade Diagnosis", "signaling-arrows", "muted_ochre", ["crown_clade", "diagnosis", "systematics"], ["EDAM:topic_3293"], {"mode": "mono"}),
        ("phylo_phylogenetic_signal", "Phylogenetic Signal Clade Clustering", "signaling-arrows", "dusty_plum", ["phylogenetic_signal", "pagels_lambda", "ecology"], ["EDAM:topic_3293"], {"mode": "synapo"}),
    ]),
    (render_08_phylo_phylogeography, [
        ("phylo_phylogeography_map", "Phylogeographic Dispersal Map", "signaling-arrows", "slate_blue", ["phylogeography", "dispersal", "biogeography"], ["ENVO:00000428"], {}),
        ("phylo_vicariance_barrier", "Vicariance Geographic Barrier Split", "signaling-arrows", "terracotta", ["vicariance", "biogeography", "speciation"], ["ENVO:00000428"], {}),
        ("phylo_island_hopping", "Archipelago Stepping-Stone Dispersal", "signaling-arrows", "sage_teal", ["stepping_stone", "island_biogeography", "dispersal"], ["ENVO:00000098"], {}),
        ("phylo_glacial_refugia", "Pleistocene Glacial Refugia Expansion", "signaling-arrows", "slate_blue", ["refugia", "pleistocene", "phylogeography"], ["ENVO:00000428"], {}),
        ("phylo_wallace_line_biogeog", "Biogeographic Faunal Boundary Line", "signaling-arrows", "muted_ochre", ["biogeographic_realm", "faunal_boundary", "ecology"], ["ENVO:00000428"], {}),
        ("phylo_transoceanic_rafting", "Transoceanic Rafting Dispersal", "signaling-arrows", "sage_teal", ["rafting", "long_distance_dispersal", "marine"], ["ENVO:00000447"], {}),
        ("phylo_land_bridge_migration", "Intercontinental Land Bridge Migration", "signaling-arrows", "terracotta", ["land_bridge", "biotic_interchange", "paleobiology"], ["ENVO:00000428"], {}),
        ("phylo_marine_larval_dispersal", "Pelagic Larval Connectivity Currents", "signaling-arrows", "slate_blue", ["larval_dispersal", "connectivity", "marine_ecology"], ["ENVO:00000447"], {}),
        ("phylo_isolation_by_distance", "Isolation by Distance Haplotype Map", "signaling-arrows", "dusty_plum", ["ibd", "spatial_genetics", "popgen"], ["EDAM:topic_3293"], {}),
        ("phylo_suture_zone_contact", "Secondary Contact Suture Zone", "signaling-arrows", "terracotta", ["suture_zone", "secondary_contact", "phylogeography"], ["EDAM:topic_3293"], {}),
        ("phylo_founder_colonization", "Island Founder Colonization Waves", "signaling-arrows", "muted_ochre", ["founder_effect", "colonization", "islands"], ["ENVO:00000098"], {}),
        ("phylo_invasive_range_shift", "Invasive Species Range Expansion", "signaling-arrows", "terracotta", ["invasive_species", "range_expansion", "ecology"], ["PCO:0000001"], {}),
        ("phylo_climate_range_shift", "Poleward Climate Range Shift", "signaling-arrows", "sage_teal", ["range_shift", "climate_change", "biogeography"], ["ENVO:00000428"], {}),
        ("phylo_corridor_connectivity", "Wildlife Habitat Corridor Connectivity", "signaling-arrows", "sage_teal", ["habitat_corridor", "conservation", "landscape_ecology"], ["ENVO:00000428"], {}),
        ("phylo_metapopulation_patches", "Metapopulation Source-Sink Patches", "signaling-arrows", "slate_blue", ["metapopulation", "source_sink", "ecology"], ["PCO:0000018"], {}),
        ("phylo_gondwana_vicariance", "Continental Drift Gondwanan Vicariance", "signaling-arrows", "muted_ochre", ["plate_tectonics", "gondwana", "paleobiogeography"], ["ENVO:00000428"], {}),
        ("phylo_endemic_hotspot", "Endemic Biodiversity Hotspot Map", "signaling-arrows", "dusty_plum", ["endemism", "biodiversity_hotspot", "conservation"], ["ENVO:00000428"], {}),
        ("phylo_estuary_salinity_cline", "Estuarine Genetic Connectivity Cline", "signaling-arrows", "slate_blue", ["estuary", "salinity_gradient", "marine"], ["ENVO:00000045"], {}),
        ("phylo_seamount_stepping_stone", "Deep-Sea Seamount Stepping Stones", "signaling-arrows", "lab_graphite", ["seamount", "deep_sea", "biogeography"], ["ENVO:00000264"], {}),
        ("phylo_avian_flyway_migration", "Migratory Flyway Population Connectivity", "signaling-arrows", "sage_teal", ["flyway", "migration", "ornithology"], ["PCO:0000001"], {}),
    ]),
    (render_09_popgen_hardy_weinberg, [
        ("popgen_hardy_weinberg_eq", "Hardy-Weinberg Equilibrium Curves", "dna-rna-crispr", "slate_blue", ["hardy_weinberg", "allele_frequency", "popgen"], ["EDAM:topic_3056"], {"F": 0.0}),
        ("popgen_inbreeding_deficit", "Inbreeding Heterozygote Deficit (F>0)", "dna-rna-crispr", "terracotta", ["inbreeding", "fis", "homozygosity"], ["EDAM:topic_3056"], {"F": 0.28}),
        ("popgen_heterozygote_excess", "Outbreeding Heterozygote Excess (F<0)", "dna-rna-crispr", "sage_teal", ["heterozygote_excess", "outbreeding", "popgen"], ["EDAM:topic_3056"], {"F": -0.25}),
        ("popgen_wahlund_effect", "Wahlund Effect Population Substructure", "dna-rna-crispr", "dusty_plum", ["wahlund_effect", "substructure", "popgen"], ["EDAM:topic_3056"], {"F": 0.22}),
        ("popgen_overdominance_eq", "Heterozygote Advantage Overdominance", "dna-rna-crispr", "muted_ochre", ["overdominance", "balancing_selection", "popgen"], ["EDAM:topic_3056"], {"F": -0.18}),
        ("popgen_underdominance_eq", "Heterozygote Disadvantage Underdominance", "dna-rna-crispr", "terracotta", ["underdominance", "hybrid_zone", "popgen"], ["EDAM:topic_3056"], {"F": 0.18}),
        ("popgen_assortative_mating", "Positive Assortative Mating Curves", "dna-rna-crispr", "slate_blue", ["assortative_mating", "nonrandom_mating", "popgen"], ["EDAM:topic_3056"], {"F": 0.24}),
        ("popgen_disassortative_mating", "Disassortative Mating Heterozygosity", "dna-rna-crispr", "sage_teal", ["disassortative_mating", "mhc", "popgen"], ["EDAM:topic_3056"], {"F": -0.2}),
        ("popgen_recessive_carrier_freq", "Recessive Allele Carrier Frequency (2pq)", "dna-rna-crispr", "dusty_plum", ["carrier_frequency", "recessive", "genetics"], ["EDAM:topic_3056"], {"F": 0.0}),
        ("popgen_mutation_selection_bal", "Mutation-Selection Balance Frequency", "dna-rna-crispr", "lab_graphite", ["mutation_selection", "equilibrium", "popgen"], ["EDAM:topic_3056"], {"F": 0.05}),
        ("popgen_selfing_homozygosity", "Self-Fertilization Homozygosity Shift", "dna-rna-crispr", "muted_ochre", ["selfing", "plant_genetics", "inbreeding"], ["EDAM:topic_3056"], {"F": 0.32}),
        ("popgen_fst_fixation_index", "Wright Fixation Index (Fst) Divergence", "dna-rna-crispr", "slate_blue", ["fst", "fixation_index", "popgen"], ["EDAM:topic_3056"], {"F": 0.15}),
        ("popgen_directional_selection_p", "Directional Selection Allele Shift", "dna-rna-crispr", "terracotta", ["directional_selection", "allele_frequency", "evolution"], ["EDAM:topic_3056"], {"F": 0.0}),
        ("popgen_dominant_allele_freq", "Dominant Phenotype Frequency (p2+2pq)", "dna-rna-crispr", "sage_teal", ["dominant_allele", "genotype", "popgen"], ["EDAM:topic_3056"], {"F": 0.0}),
        ("popgen_expected_heterozygosity", "Expected Heterozygosity (He) Curve", "dna-rna-crispr", "dusty_plum", ["heterozygosity", "genetic_diversity", "popgen"], ["EDAM:topic_3056"], {"F": 0.0}),
        ("popgen_inbreeding_depression", "Inbreeding Depression Fitness Load", "dna-rna-crispr", "terracotta", ["inbreeding_depression", "conservation_genetics", "popgen"], ["EDAM:topic_3056"], {"F": 0.3}),
        ("popgen_genetic_rescue", "Genetic Rescue Outcrossing Curve", "dna-rna-crispr", "sage_teal", ["genetic_rescue", "conservation", "heterozygosity"], ["EDAM:topic_3056"], {"F": -0.15}),
        ("popgen_x_linked_hwe", "Sex-Linked Allele Frequency Equilibrium", "dna-rna-crispr", "slate_blue", ["x_linked", "sex_chromosome", "hardy_weinberg"], ["EDAM:topic_3056"], {"F": 0.04}),
        ("popgen_polyploid_hwe", "Autotetraploid Allele Frequency Curve", "dna-rna-crispr", "muted_ochre", ["polyploidy", "tetraploid", "popgen"], ["EDAM:topic_3056"], {"F": -0.08}),
        ("popgen_minor_allele_spectrum", "Minor Allele Genotype Distribution", "dna-rna-crispr", "lab_graphite", ["maf", "snp", "popgen"], ["EDAM:topic_3056"], {"F": 0.0}),
    ]),
    (render_10_popgen_drift_bottleneck, [
        ("popgen_genetic_bottleneck", "Population Genetic Bottleneck", "dna-rna-crispr", "terracotta", ["bottleneck", "genetic_drift", "demography"], ["EDAM:topic_3056"], {"mode": "bottleneck"}),
        ("popgen_wright_fisher_drift", "Wright-Fisher Genetic Drift Trajectories", "dna-rna-crispr", "slate_blue", ["wright_fisher", "genetic_drift", "fixation"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_founder_effect", "Founder Effect Colonization Bottleneck", "dna-rna-crispr", "muted_ochre", ["founder_effect", "island", "genetic_drift"], ["EDAM:topic_3056"], {"mode": "bottleneck"}),
        ("popgen_allele_fixation_loss", "Stochastic Allele Fixation and Loss", "dna-rna-crispr", "sage_teal", ["fixation", "allele_loss", "drift"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_extinction_vortex", "Small Population Extinction Vortex", "dna-rna-crispr", "terracotta", ["extinction_vortex", "conservation", "bottleneck"], ["PCO:0000001"], {"mode": "bottleneck"}),
        ("popgen_neutral_drift_walk", "Neutral Allele Random Walk", "dna-rna-crispr", "dusty_plum", ["neutral_drift", "random_walk", "popgen"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_serial_founder", "Serial Founder Effect Expansion", "dna-rna-crispr", "slate_blue", ["serial_founder", "range_expansion", "bottleneck"], ["EDAM:topic_3056"], {"mode": "bottleneck"}),
        ("popgen_moran_process_drift", "Moran Model Overlapping Drift", "dna-rna-crispr", "lab_graphite", ["moran_model", "stochastic", "popgen"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_domestication_bottleneck", "Crop Domestication Genetic Bottleneck", "dna-rna-crispr", "muted_ochre", ["domestication", "bottleneck", "diversity_loss"], ["EDAM:topic_3056"], {"mode": "bottleneck"}),
        ("popgen_genetic_surfing", "Range-Front Allele Surfing Drift", "dna-rna-crispr", "sage_teal", ["allele_surfing", "expansion", "drift"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_viral_transmission_bn", "Viral Transmission Bottleneck", "viruses-microbes", "terracotta", ["viral_bottleneck", "quasispecies", "transmission"], ["EDAM:topic_3056"], {"mode": "bottleneck"}),
        ("popgen_effective_size_drift", "Small Effective Population Drift", "dna-rna-crispr", "dusty_plum", ["ne", "small_population", "drift"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_mt_bottleneck_oocyte", "Mitochondrial Germline Bottleneck", "organelles", "slate_blue", ["mtdna_bottleneck", "heteroplasmy", "germline"], ["GO:0005739"], {"mode": "bottleneck"}),
        ("popgen_drift_selection_thresh", "Nearly Neutral Drift-Selection Boundary", "dna-rna-crispr", "muted_ochre", ["nearly_neutral", "ohta", "drift"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_harvest_bottleneck", "Overfishing Demographic Bottleneck", "animals-anatomy", "slate_blue", ["overfishing", "marine_conservation", "bottleneck"], ["PCO:0000001"], {"mode": "bottleneck"}),
        ("popgen_clonal_interference", "Clonal Trajectory Drift Dynamics", "viruses-microbes", "sage_teal", ["clonal_dynamics", "experimental_evolution", "drift"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_cheetah_low_diversity", "Post-Bottleneck Diversity Recovery", "dna-rna-crispr", "terracotta", ["diversity_loss", "recovery", "conservation"], ["EDAM:topic_3056"], {"mode": "bottleneck"}),
        ("popgen_sojourn_time_drift", "Allele Sojourn Time Distribution", "dna-rna-crispr", "lab_graphite", ["sojourn_time", "fixation_time", "popgen"], ["EDAM:topic_3056"], {"mode": "wf"}),
        ("popgen_reef_bleaching_bn", "Coral Bleaching Genetic Bottleneck", "animals-anatomy", "terracotta", ["coral_bleaching", "bottleneck", "marine"], ["ENVO:01000029"], {"mode": "bottleneck"}),
        ("popgen_haploid_drift_paths", "Haploid Population Drift Paths", "dna-rna-crispr", "dusty_plum", ["haploid", "drift", "popgen"], ["EDAM:topic_3056"], {"mode": "wf"}),
    ]),
    (render_11_popgen_selective_sweep, [
        ("popgen_hard_selective_sweep", "Hard Selective Sweep Diversity Valley", "dna-rna-crispr", "terracotta", ["hard_sweep", "positive_selection", "hitchhiking"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_soft_selective_sweep", "Soft Selective Sweep Standing Variation", "dna-rna-crispr", "muted_ochre", ["soft_sweep", "standing_variation", "selection"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_balancing_selection_peak", "Balancing Selection Diversity Peak", "dna-rna-crispr", "sage_teal", ["balancing_selection", "mhc", "diversity_peak"], ["EDAM:topic_3056"], {"balancing": True}),
        ("popgen_genetic_hitchhiking", "Genetic Hitchhiking Linked Valley", "dna-rna-crispr", "slate_blue", ["hitchhiking", "linkage_disequilibrium", "sweep"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_background_selection", "Background Purifying Selection Dip", "dna-rna-crispr", "lab_graphite", ["background_selection", "purifying_selection", "pi"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_tajimas_d_valley", "Tajima's D Selective Sweep Trough", "dna-rna-crispr", "dusty_plum", ["tajimas_d", "sfs", "selection_scan"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_ehh_haplotype_sweep", "Extended Haplotype Homozygosity Sweep", "dna-rna-crispr", "terracotta", ["ehh", "ihs", "haplotype"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_adaptive_introgression_sw", "Introgressed Adaptive Sweep Locus", "dna-rna-crispr", "sage_teal", ["adaptive_introgression", "sweep", "evolution"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_frequency_dependent_bal", "Negative Frequency-Dependent Selection", "dna-rna-crispr", "dusty_plum", ["nfds", "balancing_selection", "polymorphism"], ["EDAM:topic_3056"], {"balancing": True}),
        ("popgen_incomplete_sweep", "Incomplete Ongoing Selective Sweep", "dna-rna-crispr", "muted_ochre", ["incomplete_sweep", "partial_sweep", "popgen"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_fst_outlier_peak", "Local Adaptation Fst Outlier Peak", "dna-rna-crispr", "terracotta", ["fst_outlier", "local_adaptation", "genomics"], ["EDAM:topic_3056"], {"balancing": True}),
        ("popgen_recombination_coldspot", "Low Recombination Sweep Trough", "dna-rna-crispr", "slate_blue", ["recombination_rate", "linked_selection", "genomics"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_lactase_persistence_sw", "Recent Positive Selection Sweep", "dna-rna-crispr", "sage_teal", ["positive_selection", "adaptation", "sweep"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_drug_resistance_sweep", "Antimicrobial Resistance Soft Sweep", "viruses-microbes", "terracotta", ["drug_resistance", "soft_sweep", "microbes"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_mhc_diversity_peak", "MHC Trans-Species Balancing Peak", "cells-immune", "dusty_plum", ["mhc", "balancing_selection", "immunogenetics"], ["EDAM:topic_3056"], {"balancing": True}),
        ("popgen_domestication_sweep", "Domestication Trait Selective Sweep", "dna-rna-crispr", "muted_ochre", ["domestication", "selective_sweep", "genomics"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
        ("popgen_hill_robertson_effect", "Hill-Robertson Linked Interference", "dna-rna-crispr", "lab_graphite", ["hill_robertson", "linkage", "selection"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_inversion_supergene", "Chromosomal Inversion Supergene Peak", "dna-rna-crispr", "slate_blue", ["supergene", "inversion", "balancing_selection"], ["EDAM:topic_3056"], {"balancing": True}),
        ("popgen_polygenic_adaptation", "Polygenic Adaptation Subtle Shift", "dna-rna-crispr", "sage_teal", ["polygenic", "adaptation", "quantitative_genetics"], ["EDAM:topic_3056"], {"soft": True, "balancing": False}),
        ("popgen_nucleotide_diversity_pi", "Nucleotide Diversity Window Scan", "dna-rna-crispr", "slate_blue", ["nucleotide_diversity", "sliding_window", "popgen"], ["EDAM:topic_3056"], {"soft": False, "balancing": False}),
    ]),
    (render_12_popgen_fitness_landscape, [
        ("popgen_fitness_landscape", "Adaptive Fitness Landscape Peaks", "signaling-arrows", "sage_teal", ["fitness_landscape", "wright", "adaptive_peak"], ["EDAM:topic_3299"], {}),
        ("popgen_rugged_nk_landscape", "Rugged Epistatic Fitness Landscape", "signaling-arrows", "terracotta", ["epistasis", "nk_model", "fitness_landscape"], ["EDAM:topic_3299"], {}),
        ("popgen_peak_shift_valley", "Adaptive Valley Crossing Peak Shift", "signaling-arrows", "dusty_plum", ["shifting_balance", "valley_crossing", "evolution"], ["EDAM:topic_3299"], {}),
        ("popgen_hill_climbing_ascent", "Directional Adaptive Hill Climbing", "signaling-arrows", "slate_blue", ["adaptive_walk", "natural_selection", "landscape"], ["EDAM:topic_3299"], {}),
        ("popgen_seascape_dynamic", "Dynamic Fitness Seascape Shift", "signaling-arrows", "sage_teal", ["fitness_seascape", "fluctuating_selection", "evolution"], ["EDAM:topic_3299"], {}),
        ("popgen_sign_epistasis_saddle", "Sign Epistasis Fitness Saddle", "signaling-arrows", "muted_ochre", ["sign_epistasis", "saddle_point", "genetics"], ["EDAM:topic_3299"], {}),
        ("popgen_neutral_ridge_network", "Neutral Fitness Ridge Network", "signaling-arrows", "lab_graphite", ["neutral_network", "holey_landscape", "evolution"], ["EDAM:topic_3299"], {}),
        ("popgen_protein_fitness_map", "Protein Sequence Fitness Landscape", "proteins-molecules", "slate_blue", ["protein_evolution", "dms", "fitness_landscape"], ["EDAM:topic_3299"], {}),
        ("popgen_coevolutionary_landscape", "Coevolutionary Coupled Landscape", "signaling-arrows", "terracotta", ["red_queen", "coevolution", "landscape"], ["EDAM:topic_3299"], {}),
        ("popgen_stabilizing_peak", "Stabilizing Selection Single Peak", "signaling-arrows", "sage_teal", ["stabilizing_selection", "optimum", "phenotype"], ["EDAM:topic_3299"], {}),
        ("popgen_disruptive_bimodal", "Disruptive Selection Bimodal Peaks", "signaling-arrows", "dusty_plum", ["disruptive_selection", "bimodal", "speciation"], ["EDAM:topic_3299"], {}),
        ("popgen_ecological_speciation_pk", "Ecological Adaptive Peak Divergence", "signaling-arrows", "muted_ochre", ["ecological_speciation", "adaptive_peaks", "ecology"], ["EDAM:topic_3299"], {}),
        ("popgen_antibiotic_landscape", "Antibiotic Resistance Fitness Map", "viruses-microbes", "terracotta", ["amr_evolution", "fitness_landscape", "microbes"], ["EDAM:topic_3299"], {}),
        ("popgen_viral_escape_landscape", "Viral Immune Escape Landscape", "viruses-microbes", "dusty_plum", ["antigenic_escape", "viral_evolution", "landscape"], ["EDAM:topic_3299"], {}),
        ("popgen_developmental_constraint", "Developmental Constraint Ridge", "signaling-arrows", "lab_graphite", ["evo_devo", "constraint", "morphospace"], ["EDAM:topic_3299"], {}),
        ("popgen_morphospace_contour", "Phenotypic Morphospace Contours", "signaling-arrows", "slate_blue", ["morphospace", "macroevolution", "paleobiology"], ["EDAM:topic_3299"], {}),
        ("popgen_pareto_front_tradeoff", "Evolutionary Trade-Off Pareto Front", "signaling-arrows", "sage_teal", ["trade_off", "pareto_optimality", "evolution"], ["EDAM:topic_3299"], {}),
        ("popgen_local_optimum_trap", "Suboptimal Local Fitness Trap", "signaling-arrows", "terracotta", ["local_optimum", "constraint", "evolution"], ["EDAM:topic_3299"], {}),
        ("popgen_canalization_basin", "Genetic Canalization Stability Basin", "signaling-arrows", "muted_ochre", ["canalization", "waddington", "robustness"], ["EDAM:topic_3299"], {}),
        ("popgen_niche_fitness_surface", "Ecological Niche Fitness Surface", "signaling-arrows", "slate_blue", ["niche_surface", "adaptation", "ecology"], ["EDAM:topic_3299"], {}),
    ]),
    (render_13_popgen_muller_ratchet, [
        ("popgen_mullers_ratchet", "Muller's Ratchet Mutation Accumulation", "dna-rna-crispr", "terracotta", ["mullers_ratchet", "asexual", "deleterious_mutations"], ["EDAM:topic_3056"], {}),
        ("popgen_least_loaded_loss", "Loss of Least-Loaded Mutation Class", "dna-rna-crispr", "muted_ochre", ["least_loaded_class", "ratchet_click", "popgen"], ["EDAM:topic_3056"], {}),
        ("popgen_mutational_meltdown", "Mutational Meltdown Extinction", "dna-rna-crispr", "terracotta", ["mutational_meltdown", "small_population", "extinction"], ["EDAM:topic_3056"], {}),
        ("popgen_y_chromosome_decay", "Non-Recombining Y-Chromosome Decay", "dna-rna-crispr", "dusty_plum", ["y_chromosome", "degeneration", "mullers_ratchet"], ["EDAM:topic_3056"], {}),
        ("popgen_endosymbiont_decay", "Obligate Endosymbiont Genome Decay", "viruses-microbes", "sage_teal", ["genome_reduction", "endosymbiont", "ratchet"], ["EDAM:topic_3056"], {}),
        ("popgen_asexual_mutation_load", "Asexual Lineage Genetic Load", "dna-rna-crispr", "slate_blue", ["asexual_evolution", "genetic_load", "popgen"], ["EDAM:topic_3056"], {}),
        ("popgen_recombination_rescue", "Sexual Recombination Ratchet Halting", "dna-rna-crispr", "sage_teal", ["recombination", "evolution_of_sex", "ratchet"], ["EDAM:topic_3056"], {}),
        ("popgen_poisson_mutation_dist", "Poisson Mutation Load Distribution", "dna-rna-crispr", "lab_graphite", ["poisson", "mutation_load", "popgen"], ["EDAM:topic_3056"], {}),
        ("popgen_error_catastrophe", "Viral Quasispecies Error Catastrophe", "viruses-microbes", "terracotta", ["error_catastrophe", "lethal_mutagenesis", "virology"], ["EDAM:topic_3056"], {}),
        ("popgen_mtdna_ratchet", "Mitochondrial Genome Muller's Ratchet", "organelles", "dusty_plum", ["mtdna", "maternal_inheritance", "ratchet"], ["GO:0005739"], {}),
        ("popgen_synergistic_epistasis", "Synergistic Epistasis Load Purging", "dna-rna-crispr", "slate_blue", ["epistasis", "purging", "genetic_load"], ["EDAM:topic_3056"], {}),
        ("popgen_inbreeding_purging", "Genetic Load Purging Dynamics", "dna-rna-crispr", "muted_ochre", ["purging", "recessive_load", "conservation"], ["EDAM:topic_3056"], {}),
        ("popgen_clonal_senescence", "Clonal Lineage Senescence Ratchet", "viruses-microbes", "lab_graphite", ["clonal", "mutation_accumulation", "microbes"], ["EDAM:topic_3056"], {}),
        ("popgen_fitness_erosion_bars", "Stepwise Fitness Erosion Classes", "dna-rna-crispr", "terracotta", ["fitness_erosion", "ratchet", "evolution"], ["EDAM:topic_3056"], {}),
        ("popgen_small_ne_load", "Small Population Deleterious Load", "dna-rna-crispr", "dusty_plum", ["genetic_load", "conservation_genetics", "popgen"], ["EDAM:topic_3056"], {}),
        ("popgen_background_ratchet", "Linked Background Selection Ratchet", "dna-rna-crispr", "slate_blue", ["linked_selection", "ratchet", "genomics"], ["EDAM:topic_3056"], {}),
        ("popgen_bdelloid_hgt_escape", "Asexual HGT Ratchet Escape", "animals-anatomy", "sage_teal", ["bdelloid", "asexual", "hgt"], ["EDAM:topic_3056"], {}),
        ("popgen_supergene_load", "Non-Recombining Supergene Load", "dna-rna-crispr", "muted_ochre", ["supergene", "sheltered_load", "evolution"], ["EDAM:topic_3056"], {}),
        ("popgen_island_endemic_load", "Island Endemic Mutation Load", "dna-rna-crispr", "terracotta", ["island_endemic", "genetic_load", "conservation"], ["EDAM:topic_3056"], {}),
        ("popgen_compensatory_mutation", "Compensatory Mutation Load Offset", "dna-rna-crispr", "sage_teal", ["compensatory_mutation", "epistasis", "popgen"], ["EDAM:topic_3056"], {}),
    ]),
    (render_14_popgen_admixture_bars, [
        ("popgen_admixture_k2", "Population Structure Admixture (K=2)", "dna-rna-crispr", "slate_blue", ["admixture", "structure", "ancestry"], ["EDAM:topic_3056"], {"K": 2}),
        ("popgen_admixture_k3", "Population Structure Admixture (K=3)", "dna-rna-crispr", "sage_teal", ["admixture", "ancestry_bars", "popgen"], ["EDAM:topic_3056"], {"K": 3}),
        ("popgen_admixture_k4", "Population Structure Admixture (K=4)", "dna-rna-crispr", "terracotta", ["admixture", "population_structure", "genomics"], ["EDAM:topic_3056"], {"K": 4}),
        ("popgen_hybrid_zone_cline", "Hybrid Zone Ancestry Cline Bars", "dna-rna-crispr", "dusty_plum", ["hybrid_zone", "cline", "introgression"], ["EDAM:topic_3056"], {"K": 2}),
        ("popgen_f1_f2_backcross", "Hybrid F1 and Backcross Ancestry", "dna-rna-crispr", "muted_ochre", ["backcross", "hybridization", "admixture"], ["EDAM:topic_3056"], {"K": 2}),
        ("popgen_conservation_units", "Evolutionarily Significant Units (ESU)", "dna-rna-crispr", "sage_teal", ["esu", "conservation_genetics", "structure"], ["PCO:0000001"], {"K": 3}),
        ("popgen_marine_stock_structure", "Marine Fishery Stock Structure Bars", "animals-anatomy", "slate_blue", ["fisheries", "stock_structure", "marine"], ["PCO:0000001"], {"K": 3}),
        ("popgen_crop_landrace_admix", "Crop Landrace Ancestry Structure", "dna-rna-crispr", "muted_ochre", ["landrace", "plant_breeding", "admixture"], ["EDAM:topic_3056"], {"K": 4}),
        ("popgen_island_admixture", "Island-Mainland Admixture Gradient", "dna-rna-crispr", "terracotta", ["island_genetics", "gene_flow", "admixture"], ["EDAM:topic_3056"], {"K": 2}),
        ("popgen_elevation_cline_bars", "Altitudinal Ecotype Ancestry Bars", "dna-rna-crispr", "sage_teal", ["ecotype", "altitudinal_cline", "adaptation"], ["EDAM:topic_3056"], {"K": 3}),
        ("popgen_latitudinal_cline", "Latitudinal Population Structure", "dna-rna-crispr", "slate_blue", ["latitudinal_cline", "biogeography", "popgen"], ["EDAM:topic_3056"], {"K": 3}),
        ("popgen_cryptic_species_bars", "Cryptic Species Genetic Clustering", "dna-rna-crispr", "dusty_plum", ["cryptic_species", "delimitation", "structure"], ["EDAM:topic_3056"], {"K": 4}),
        ("popgen_local_ancestry_tracts", "Local Ancestry Admixture Proportions", "dna-rna-crispr", "terracotta", ["local_ancestry", "admixture", "genomics"], ["EDAM:topic_3056"], {"K": 3}),
        ("popgen_microbial_strain_mix", "Microbial Subspecies Strain Mixture", "viruses-microbes", "lab_graphite", ["strain_structure", "microbiome", "admixture"], ["EDAM:topic_3056"], {"K": 4}),
        ("popgen_migratory_divide", "Migratory Divide Genetic Structure", "animals-anatomy", "sage_teal", ["migratory_divide", "ornithology", "popgen"], ["EDAM:topic_3056"], {"K": 2}),
        ("popgen_coral_ecotype_admix", "Depth-Stratified Coral Ecotypes", "animals-anatomy", "terracotta", ["coral_ecotype", "depth_gradient", "marine"], ["ENVO:01000029"], {"K": 2}),
        ("popgen_wolf_coyote_admix", "Canid Introgression Admixture Bars", "animals-anatomy", "muted_ochre", ["introgression", "wildlife_genetics", "admixture"], ["EDAM:topic_3056"], {"K": 3}),
        ("popgen_salmon_ecotype_bars", "Anadromous vs Resident Ecotype Bars", "animals-anatomy", "slate_blue", ["salmonid", "ecotype", "popgen"], ["EDAM:topic_3056"], {"K": 2}),
        ("popgen_forest_fragment_struct", "Fragmented Forest Population Structure", "dna-rna-crispr", "sage_teal", ["habitat_fragmentation", "landscape_genetics", "structure"], ["ENVO:00000111"], {"K": 4}),
        ("popgen_ancient_modern_admix", "Ancient-to-Modern Ancestry Transition", "dna-rna-crispr", "dusty_plum", ["paleogenomics", "admixture", "ancestry"], ["EDAM:topic_3056"], {"K": 3}),
    ]),
    (render_15_speciation_modes, [
        ("evo_allopatric_speciation", "Allopatric Geographic Speciation", "signaling-arrows", "slate_blue", ["allopatric", "speciation", "vicariance"], ["EDAM:topic_3299"], {"mode": "allopatric"}),
        ("evo_peripatric_speciation", "Peripatric Peripheral Isolate Speciation", "signaling-arrows", "muted_ochre", ["peripatric", "founder_speciation", "evolution"], ["EDAM:topic_3299"], {"mode": "peripatric"}),
        ("evo_parapatric_speciation", "Parapatric Hybrid Zone Speciation", "signaling-arrows", "terracotta", ["parapatric", "cline", "speciation"], ["EDAM:topic_3299"], {"mode": "parapatric"}),
        ("evo_sympatric_speciation", "Sympatric Niche-Shift Speciation", "signaling-arrows", "sage_teal", ["sympatric", "ecological_speciation", "evolution"], ["EDAM:topic_3299"], {"mode": "sympatric"}),
        ("evo_reinforcement_selection", "Reinforcement Premating Isolation", "signaling-arrows", "dusty_plum", ["reinforcement", "reproductive_isolation", "speciation"], ["EDAM:topic_3299"], {"mode": "parapatric"}),
        ("evo_ring_species_divergence", "Ring Species Circular Divergence", "signaling-arrows", "slate_blue", ["ring_species", "biogeography", "speciation"], ["EDAM:topic_3299"], {"mode": "parapatric"}),
        ("evo_ecological_speciation", "Divergent Ecological Speciation", "signaling-arrows", "sage_teal", ["ecological_speciation", "niche", "adaptation"], ["EDAM:topic_3299"], {"mode": "sympatric"}),
        ("evo_polyploid_speciation", "Instantaneous Polyploid Speciation", "dna-rna-crispr", "dusty_plum", ["polyploidy", "sympatric", "plant_speciation"], ["EDAM:topic_3299"], {"mode": "sympatric"}),
        ("evo_host_race_speciation", "Insect Host-Plant Race Speciation", "animals-anatomy", "muted_ochre", ["host_race", "sympatric", "entomology"], ["EDAM:topic_3299"], {"mode": "sympatric"}),
        ("evo_isthmus_vicariance", "Marine Isthmus Geminate Speciation", "animals-anatomy", "slate_blue", ["geminate_species", "allopatric", "marine"], ["EDAM:topic_3299"], {"mode": "allopatric"}),
        ("evo_island_founder_spec", "Oceanic Island Founder Speciation", "signaling-arrows", "sage_teal", ["island_speciation", "peripatric", "biogeography"], ["ENVO:00000098"], {"mode": "peripatric"}),
        ("evo_crater_lake_sympatric", "Crater Lake Cichlid Sympatric Speciation", "animals-anatomy", "terracotta", ["crater_lake", "sympatric", "cichlid"], ["EDAM:topic_3299"], {"mode": "sympatric"}),
        ("evo_dobzhansky_muller", "Dobzhansky-Muller Incompatibility", "dna-rna-crispr", "terracotta", ["dmi", "postzygotic_isolation", "speciation"], ["EDAM:topic_3299"], {"mode": "allopatric"}),
        ("evo_prezygotic_barrier", "Prezygotic Behavioral Isolation", "signaling-arrows", "dusty_plum", ["prezygotic", "sexual_selection", "speciation"], ["EDAM:topic_3299"], {"mode": "parapatric"}),
        ("evo_postzygotic_sterility", "Postzygotic Hybrid Sterility Barrier", "signaling-arrows", "lab_graphite", ["postzygotic", "haldanes_rule", "speciation"], ["EDAM:topic_3299"], {"mode": "parapatric"}),
        ("evo_mountain_barrier_allo", "Orogenic Mountain Barrier Speciation", "signaling-arrows", "muted_ochre", ["orogeny", "allopatric", "biogeography"], ["ENVO:00000081"], {"mode": "allopatric"}),
        ("evo_cave_troglobite_peri", "Cave Troglobite Peripatric Speciation", "animals-anatomy", "lab_graphite", ["cave_biology", "peripatric", "adaptation"], ["ENVO:00000067"], {"mode": "peripatric"}),
        ("evo_soil_edaphic_para", "Serpentine Soil Edaphic Speciation", "signaling-arrows", "sage_teal", ["edaphic", "parapatric", "botany"], ["ENVO:00001998"], {"mode": "parapatric"}),
        ("evo_depth_allochronic", "Allochronic Breeding-Time Speciation", "signaling-arrows", "slate_blue", ["allochronic", "temporal_isolation", "speciation"], ["EDAM:topic_3299"], {"mode": "sympatric"}),
        ("evo_riverine_barrier_allo", "Riverine Barrier Allopatric Split", "signaling-arrows", "terracotta", ["riverine_barrier", "amazonia", "allopatric"], ["ENVO:00000022"], {"mode": "allopatric"}),
    ]),
    (render_16_macroevo_homolog_beaks, [
        ("evo_darwin_finch_radiation", "Darwin's Finch Beak Adaptive Radiation", "animals-anatomy", "muted_ochre", ["darwin_finches", "adaptive_radiation", "beak_morphology"], ["NCBITaxon:48881"], {"sub": "finch"}),
        ("evo_homologous_tetrapod_limbs", "Homologous Tetrapod Pentadactyl Limbs", "animals-anatomy", "slate_blue", ["homology", "pentadactyl", "comparative_anatomy"], ["UBERON:0002101"], {"sub": "limb"}),
        ("evo_primary_endosymbiosis", "Primary Endosymbiosis Organelle Origin", "organelles", "sage_teal", ["endosymbiosis", "mitochondria", "chloroplast"], ["GO:0005739"], {"sub": "endo"}),
        ("evo_convergent_fusiform", "Convergent Aquatic Fusiform Evolution", "animals-anatomy", "slate_blue", ["convergent_evolution", "hydrodynamics", "marine"], ["EDAM:topic_3299"], {"sub": "convergent"}),
        ("evo_secondary_endosymbiosis", "Secondary Plastid Endosymbiosis", "organelles", "dusty_plum", ["secondary_endosymbiosis", "algae", "plastid"], ["GO:0009536"], {"sub": "endo"}),
        ("evo_honeycreeper_beaks", "Hawaiian Honeycreeper Beak Radiation", "animals-anatomy", "terracotta", ["honeycreeper", "adaptive_radiation", "islands"], ["NCBITaxon:8782"], {"sub": "finch"}),
        ("evo_forelimb_wing_flipper", "Forelimb Wing-Flipper-Hand Homology", "animals-anatomy", "sage_teal", ["forelimb", "homology", "macroevolution"], ["UBERON:0002102"], {"sub": "limb"}),
        ("evo_mitochondria_origin", "Alphaproteobacterial Mitochondria Origin", "organelles", "terracotta", ["mitochondria", "alphaproteobacteria", "endosymbiosis"], ["GO:0005739"], {"sub": "endo"}),
        ("evo_analogous_streamlining", "Analogous Marine Body Streamlining", "animals-anatomy", "muted_ochre", ["analogy", "convergence", "biomechanics"], ["EDAM:topic_3299"], {"sub": "convergent"}),
        ("evo_cyanobacterial_plastid", "Cyanobacterial Chloroplast Symbiogenesis", "organelles", "sage_teal", ["cyanobacteria", "chloroplast", "symbiogenesis"], ["GO:0009507"], {"sub": "endo"}),
        ("evo_trophic_beak_morphospace", "Avian Trophic Beak Morphospace", "animals-anatomy", "slate_blue", ["beak_shape", "feeding_ecology", "radiation"], ["NCBITaxon:8782"], {"sub": "finch"}),
        ("evo_fin_to_limb_transition", "Fish Fin to Tetrapod Limb Transition", "animals-anatomy", "muted_ochre", ["tiktaalik", "fin_to_limb", "paleobiology"], ["UBERON:0002101"], {"sub": "limb"}),
        ("evo_cetacean_flipper_homol", "Cetacean Flipper Pentadactyl Homology", "animals-anatomy", "slate_blue", ["cetacea", "flipper", "homology"], ["UBERON:0002102"], {"sub": "limb"}),
        ("evo_bat_wing_homology", "Chiropteran Wing Phalangeal Homology", "animals-anatomy", "dusty_plum", ["bat_wing", "homology", "mammals"], ["UBERON:0002102"], {"sub": "limb"}),
        ("evo_character_displacement_bk", "Beak Size Character Displacement", "animals-anatomy", "terracotta", ["character_displacement", "competition", "finches"], ["EDAM:topic_3299"], {"sub": "finch"}),
        ("evo_ichthyosaur_dolphin_conv", "Ichthyosaur-Dolphin Convergent Form", "animals-anatomy", "lab_graphite", ["ichthyosaur", "dolphin", "convergence"], ["EDAM:topic_3299"], {"sub": "convergent"}),
        ("evo_tuna_shark_convergence", "Lamnid Shark-Tuna Convergent Swim", "animals-anatomy", "sage_teal", ["convergence", "pelagic", "biomechanics"], ["EDAM:topic_3299"], {"sub": "convergent"}),
        ("evo_serial_endosymbiosis", "Serial Endosymbiotic Theory Diagram", "organelles", "slate_blue", ["symbiogenesis", "eukaryogenesis", "organelles"], ["GO:0043226"], {"sub": "endo"}),
        ("evo_cichlid_jaw_radiation", "Trophic Jaw Adaptive Radiation", "animals-anatomy", "dusty_plum", ["adaptive_radiation", "trophic_morphology", "evolution"], ["EDAM:topic_3299"], {"sub": "finch"}),
        ("evo_vestigial_limb_reduction", "Vestigial Tetrapod Limb Reduction", "animals-anatomy", "terracotta", ["vestigial", "limb_loss", "evo_devo"], ["UBERON:0002101"], {"sub": "limb"}),
    ]),
    (render_17_eco_lotka_volterra, [
        ("eco_lotka_volterra_osc", "Lotka-Volterra Predator-Prey Oscillations", "signaling-arrows", "slate_blue", ["lotka_volterra", "predator_prey", "population_cycles"], ["PCO:0000001"], {"phase": False}),
        ("eco_lotka_volterra_phase", "Predator-Prey Phase Plane Limit Cycle", "signaling-arrows", "terracotta", ["phase_plane", "limit_cycle", "nullcline"], ["PCO:0000001"], {"phase": True}),
        ("eco_lynx_hare_cycle", "Boreal Lynx-Hare Population Cycle", "signaling-arrows", "sage_teal", ["lynx_hare", "trophic_cycle", "ecology"], ["PCO:0000001"], {"phase": False}),
        ("eco_damped_predator_prey", "Damped Predator-Prey Equilibrium", "signaling-arrows", "dusty_plum", ["damped_oscillation", "stability", "ecology"], ["PCO:0000001"], {"phase": False}),
        ("eco_holling_limit_cycle", "Rosenzweig-MacArthur Limit Cycle", "signaling-arrows", "muted_ochre", ["functional_response", "limit_cycle", "ecology"], ["PCO:0000001"], {"phase": True}),
        ("eco_paradox_enrichment", "Paradox of Enrichment Instability", "signaling-arrows", "terracotta", ["paradox_enrichment", "eutrophication", "ecology"], ["PCO:0000001"], {"phase": True}),
        ("eco_host_parasitoid_cycle", "Host-Parasitoid Coupled Oscillations", "signaling-arrows", "sage_teal", ["host_parasitoid", "nicholson_bailey", "ecology"], ["PCO:0000001"], {"phase": False}),
        ("eco_phytoplankton_zoo_cycle", "Phytoplankton-Zooplankton Bloom Cycle", "signaling-arrows", "slate_blue", ["plankton_bloom", "grazing", "marine_ecology"], ["ENVO:01000061"], {"phase": False}),
        ("eco_phage_bacteria_cycle", "Phage-Bacteria Kill-the-Winner Cycle", "viruses-microbes", "dusty_plum", ["kill_the_winner", "phage_ecology", "microbes"], ["PCO:0000001"], {"phase": False}),
        ("eco_nullcline_isocline", "Lotka-Volterra Zero-Growth Isoclines", "signaling-arrows", "lab_graphite", ["isocline", "nullcline", "dynamical_systems"], ["PCO:0000001"], {"phase": True}),
        ("eco_prey_refuge_stability", "Prey Refuge Stabilized Phase Orbit", "signaling-arrows", "sage_teal", ["prey_refuge", "stabilization", "ecology"], ["PCO:0000001"], {"phase": True}),
        ("eco_herbivore_plant_cycle", "Plant-Herbivore Grazing Cycle", "signaling-arrows", "muted_ochre", ["herbivory", "plant_defense", "cycles"], ["PCO:0000001"], {"phase": False}),
        ("eco_consumer_resource_osc", "Consumer-Resource Oscillatory Dynamics", "signaling-arrows", "slate_blue", ["consumer_resource", "dynamics", "ecology"], ["PCO:0000001"], {"phase": False}),
        ("eco_mutualism_phase_plane", "Facultative Mutualism Phase Plane", "signaling-arrows", "sage_teal", ["mutualism", "phase_plane", "ecology"], ["PCO:0000001"], {"phase": True}),
        ("eco_competition_phase_plane", "Lotka-Volterra Competition Isoclines", "signaling-arrows", "terracotta", ["interspecific_competition", "isoclines", "ecology"], ["PCO:0000001"], {"phase": True}),
        ("eco_eco_evo_feedback_cycle", "Eco-Evolutionary Feedback Oscillations", "signaling-arrows", "dusty_plum", ["eco_evo_feedback", "rapid_evolution", "cycles"], ["PCO:0000001"], {"phase": False}),
        ("eco_sir_epidemic_cycle", "Endemic Wildlife Pathogen Oscillations", "viruses-microbes", "terracotta", ["disease_ecology", "epidemic_cycle", "wildlife"], ["PCO:0000001"], {"phase": False}),
        ("eco_seasonal_forcing_cycle", "Seasonally Forced Plankton Cycle", "signaling-arrows", "slate_blue", ["seasonality", "phenology", "marine_ecology"], ["PCO:0000001"], {"phase": False}),
        ("eco_tritrophic_phase_orbit", "Tritrophic Chaos Phase Trajectory", "signaling-arrows", "lab_graphite", ["tritrophic", "nonlinear", "ecology"], ["PCO:0000001"], {"phase": True}),
        ("eco_bistable_ecosystem_phase", "Alternative Stable States Phase Plane", "signaling-arrows", "muted_ochre", ["regime_shift", "bistability", "ecology"], ["PCO:0000001"], {"phase": True}),
    ]),
    (render_18_eco_growth_carrying_k, [
        ("eco_logistic_vs_exponential", "Logistic Carrying Capacity K vs Exponential r", "signaling-arrows", "sage_teal", ["logistic_growth", "carrying_capacity", "exponential"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_carrying_capacity_overshoot", "Carrying Capacity Overshoot & Damping", "signaling-arrows", "terracotta", ["overshoot", "time_lag", "carrying_capacity"], ["PCO:0000001"], {"overshoot": True}),
        ("eco_r_vs_k_selection", "r-Selected vs K-Selected Growth Curves", "signaling-arrows", "slate_blue", ["r_k_selection", "life_history", "ecology"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_msy_inflection_k2", "Maximum Sustainable Yield (K/2) Curve", "signaling-arrows", "muted_ochre", ["msy", "fisheries", "logistic"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_allee_effect_threshold", "Allee Effect Growth Threshold Curve", "signaling-arrows", "dusty_plum", ["allee_effect", "conservation", "population_growth"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_density_dependent_reg", "Density-Dependent Population Regulation", "signaling-arrows", "sage_teal", ["density_dependence", "carrying_capacity", "ecology"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_microbial_batch_growth", "Microbial Sigmoidal Batch Growth Curve", "viruses-microbes", "slate_blue", ["bacterial_growth", "stationary_phase", "microbiology"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_invasive_lag_expansion", "Invasive Species Lag & Logistic Growth", "signaling-arrows", "terracotta", ["invasion_ecology", "lag_phase", "logistic"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_delayed_logistic_hutch", "Hutchinson Time-Lag Logistic Overshoot", "signaling-arrows", "muted_ochre", ["time_delay", "overshoot", "population_dynamics"], ["PCO:0000001"], {"overshoot": True}),
        ("eco_boom_bust_irruption", "Boom-and-Bust Irruptive Population", "signaling-arrows", "terracotta", ["boom_bust", "irruption", "ecology"], ["PCO:0000001"], {"overshoot": True}),
        ("eco_verhulst_growth_curve", "Verhulst Logistic Differential Curve", "signaling-arrows", "lab_graphite", ["verhulst", "logistic_equation", "ecology"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_resource_depletion_k", "Resource-Limited Carrying Capacity", "signaling-arrows", "sage_teal", ["resource_limitation", "carrying_capacity", "ecology"], ["PCO:0000001"], {"overshoot": True}),
        ("eco_fishery_recovery_curve", "Marine Fishery Stock Recovery Curve", "animals-anatomy", "slate_blue", ["stock_recovery", "marine_conservation", "logistic"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_algal_bloom_saturation", "Eutrophic Algal Bloom Saturation", "viruses-microbes", "sage_teal", ["algal_bloom", "eutrophication", "aquatic"], ["ENVO:01000061"], {"overshoot": True}),
        ("eco_forest_biomass_accum", "Secondary Succession Biomass Curve", "signaling-arrows", "muted_ochre", ["succession", "biomass", "forest_ecology"], ["ENVO:00000111"], {"overshoot": False}),
        ("eco_reintroduction_growth", "Wildlife Reintroduction Growth Curve", "signaling-arrows", "dusty_plum", ["reintroduction", "conservation", "population"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_carrying_capacity_shift", "Climate-Shifted Carrying Capacity K", "signaling-arrows", "terracotta", ["climate_impact", "carrying_capacity", "ecology"], ["PCO:0000001"], {"overshoot": True}),
        ("eco_gompertz_growth_curve", "Gompertz Asymmetric Population Growth", "signaling-arrows", "lab_graphite", ["gompertz", "population_growth", "ecology"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_chemostat_steady_state", "Chemostat Steady-State Population", "labware-assays", "slate_blue", ["chemostat", "steady_state", "microbial_ecology"], ["PCO:0000001"], {"overshoot": False}),
        ("eco_metapopulation_occupancy", "Levins Metapopulation Patch Occupancy", "signaling-arrows", "sage_teal", ["levins_model", "metapopulation", "occupancy"], ["PCO:0000018"], {"overshoot": False}),
    ]),
    (render_19_eco_trophic_pyramid, [
        ("eco_trophic_energy_pyramid", "Trophic Energy Pyramid (10 Percent Rule)", "signaling-arrows", "sage_teal", ["trophic_pyramid", "energy_transfer", "ecology"], ["PCO:0000002"], {"inverted": False, "tiers": 4}),
        ("eco_biomass_pyramid_terr", "Terrestrial Ecosystem Biomass Pyramid", "signaling-arrows", "muted_ochre", ["biomass_pyramid", "terrestrial", "trophic"], ["PCO:0000002"], {"inverted": False, "tiers": 4}),
        ("eco_inverted_marine_pyramid", "Inverted Marine Plankton Biomass Pyramid", "signaling-arrows", "slate_blue", ["inverted_pyramid", "marine_ecology", "plankton"], ["ENVO:00000447"], {"inverted": True, "tiers": 4}),
        ("eco_five_tier_apex_pyramid", "Five-Tier Apex Predator Trophic Pyramid", "signaling-arrows", "terracotta", ["apex_predator", "trophic_levels", "food_chain"], ["PCO:0000002"], {"inverted": False, "tiers": 5}),
        ("eco_biomagnification_pyramid", "Pollutant Biomagnification Inverted Pyramid", "signaling-arrows", "terracotta", ["biomagnification", "ecotoxicology", "mercury"], ["PCO:0000002"], {"inverted": True, "tiers": 4}),
        ("eco_numbers_pyramid", "Ecological Pyramid of Numbers", "signaling-arrows", "dusty_plum", ["pyramid_of_numbers", "eltonian", "ecology"], ["PCO:0000002"], {"inverted": False, "tiers": 4}),
        ("eco_coral_reef_pyramid", "Pristine Coral Reef Inverted Biomass", "signaling-arrows", "slate_blue", ["coral_reef", "trophic_biomass", "marine"], ["ENVO:01000029"], {"inverted": True, "tiers": 4}),
        ("eco_primary_productivity_pyr", "Net Primary Productivity Energy Base", "signaling-arrows", "sage_teal", ["npp", "primary_producers", "energy_flow"], ["GO:0015979"], {"inverted": False, "tiers": 4}),
        ("eco_detrital_energy_pyramid", "Detrital Food Chain Energy Pyramid", "signaling-arrows", "lab_graphite", ["detritivores", "decomposers", "energy_flow"], ["PCO:0000002"], {"inverted": False, "tiers": 5}),
        ("eco_pelagic_food_chain_pyr", "Open Ocean Pelagic Trophic Pyramid", "signaling-arrows", "slate_blue", ["pelagic", "marine_trophic", "fisheries"], ["ENVO:00000447"], {"inverted": False, "tiers": 5}),
        ("eco_grassland_trophic_pyr", "Savanna Grassland Trophic Pyramid", "signaling-arrows", "muted_ochre", ["grassland", "savanna", "trophic_pyramid"], ["ENVO:00000106"], {"inverted": False, "tiers": 4}),
        ("eco_tundra_short_pyramid", "Arctic Tundra Short Trophic Pyramid", "signaling-arrows", "slate_blue", ["tundra", "arctic", "trophic_levels"], ["ENVO:00000112"], {"inverted": False, "tiers": 4}),
        ("eco_freshwater_lake_pyr", "Freshwater Lake Trophic Pyramid", "signaling-arrows", "sage_teal", ["limnology", "freshwater", "trophic"], ["ENVO:00000020"], {"inverted": False, "tiers": 4}),
        ("eco_parasite_inverted_pyr", "Host-Parasite Inverted Numbers Pyramid", "viruses-microbes", "dusty_plum", ["parasitism", "inverted_pyramid", "ecology"], ["PCO:0000002"], {"inverted": True, "tiers": 4}),
        ("eco_microbial_loop_pyramid", "Marine Microbial Loop Energy Pyramid", "viruses-microbes", "sage_teal", ["microbial_loop", "dom", "marine_ecology"], ["ENVO:00000447"], {"inverted": False, "tiers": 5}),
        ("eco_kelp_forest_pyramid", "Kelp Forest Trophic Energy Pyramid", "signaling-arrows", "sage_teal", ["kelp_forest", "marine", "trophic"], ["ENVO:01000053"], {"inverted": False, "tiers": 4}),
        ("eco_lindeman_efficiency", "Lindeman Trophic Efficiency Pyramid", "signaling-arrows", "muted_ochre", ["lindeman", "trophic_efficiency", "energetics"], ["PCO:0000002"], {"inverted": False, "tiers": 4}),
        ("eco_fishing_down_food_web", "Fishing Down Marine Food Web Pyramid", "signaling-arrows", "terracotta", ["overfishing", "trophic_level", "marine"], ["PCO:0000002"], {"inverted": False, "tiers": 5}),
        ("eco_chemosynthetic_vent_pyr", "Hydrothermal Vent Trophic Pyramid", "signaling-arrows", "lab_graphite", ["chemosynthesis", "hydrothermal_vent", "trophic"], ["ENVO:00000215"], {"inverted": False, "tiers": 4}),
        ("eco_microplastic_bioaccum", "Microplastic Trophic Bioaccumulation", "signaling-arrows", "dusty_plum", ["microplastics", "bioaccumulation", "marine"], ["PCO:0000002"], {"inverted": True, "tiers": 5}),
    ]),
    (render_20_eco_food_web_cascade, [
        ("eco_keystone_trophic_cascade", "Keystone Predator Trophic Cascade", "signaling-arrows", "terracotta", ["keystone_species", "trophic_cascade", "top_down"], ["PCO:0000002"], {"cascade": True}),
        ("eco_complex_food_web", "Multi-Trophic Ecological Food Web", "signaling-arrows", "sage_teal", ["food_web", "community_ecology", "network"], ["PCO:0000002"], {"cascade": False}),
        ("eco_sea_otter_kelp_cascade", "Sea Otter-Urchin-Kelp Trophic Cascade", "signaling-arrows", "slate_blue", ["sea_otter", "kelp_forest", "trophic_cascade"], ["ENVO:01000053"], {"cascade": True}),
        ("eco_wolf_elk_willow_cascade", "Apex Carnivore Riparian Cascade", "signaling-arrows", "muted_ochre", ["apex_predator", "riparian", "trophic_cascade"], ["PCO:0000002"], {"cascade": True}),
        ("eco_marine_pelagic_web", "Pelagic Marine Food Web Network", "signaling-arrows", "slate_blue", ["pelagic_web", "marine_ecology", "trophic"], ["ENVO:00000447"], {"cascade": False}),
        ("eco_soil_detrital_web", "Soil Microbiome & Detrital Food Web", "signaling-arrows", "muted_ochre", ["soil_food_web", "rhizosphere", "decomposers"], ["ENVO:00001998"], {"cascade": False}),
        ("eco_bottom_up_control", "Bottom-Up Nutrient Control Cascade", "signaling-arrows", "sage_teal", ["bottom_up", "nutrients", "primary_production"], ["PCO:0000002"], {"cascade": True}),
        ("eco_mesopredator_release", "Mesopredator Release Trophic Cascade", "signaling-arrows", "terracotta", ["mesopredator_release", "apex_loss", "ecology"], ["PCO:0000002"], {"cascade": True}),
        ("eco_coral_reef_food_web", "Coral Reef Community Food Web", "signaling-arrows", "terracotta", ["coral_reef", "food_web", "marine"], ["ENVO:01000029"], {"cascade": False}),
        ("eco_estuarine_food_web", "Estuarine Coastal Food Web", "signaling-arrows", "sage_teal", ["estuary", "coastal", "food_web"], ["ENVO:00000045"], {"cascade": False}),
        ("eco_pisaster_intertidal_cas", "Intertidal Sea Star Keystone Cascade", "signaling-arrows", "dusty_plum", ["intertidal", "keystone", "paine"], ["ENVO:01000047"], {"cascade": True}),
        ("eco_freshwater_biomanip", "Lake Piscivore Biomanipulation Cascade", "signaling-arrows", "slate_blue", ["limnology", "biomanipulation", "trophic_cascade"], ["ENVO:00000020"], {"cascade": True}),
        ("eco_omnivory_food_web", "Omnivory Stabilized Food Web", "signaling-arrows", "lab_graphite", ["omnivory", "food_web_stability", "ecology"], ["PCO:0000002"], {"cascade": False}),
        ("eco_connectance_network", "Ecological Network Connectance Graph", "signaling-arrows", "dusty_plum", ["connectance", "network_ecology", "complexity"], ["PCO:0000002"], {"cascade": False}),
        ("eco_parasite_food_web", "Parasite-Inclusive Food Web", "viruses-microbes", "terracotta", ["parasite_ecology", "food_web", "trophic"], ["PCO:0000002"], {"cascade": False}),
        ("eco_trait_mediated_cascade", "Ecology of Fear Behavioral Cascade", "signaling-arrows", "muted_ochre", ["trait_mediated", "ecology_of_fear", "cascade"], ["PCO:0000002"], {"cascade": True}),
        ("eco_arctic_marine_web", "Arctic Sea-Ice Marine Food Web", "signaling-arrows", "slate_blue", ["arctic", "sea_ice", "food_web"], ["ENVO:00000447"], {"cascade": False}),
        ("eco_subsidy_cross_ecosystem", "Allochthonous Cross-Ecosystem Subsidy", "signaling-arrows", "sage_teal", ["spatial_subsidy", "riparian", "food_web"], ["PCO:0000002"], {"cascade": True}),
        ("eco_secondary_extinction", "Co-Extinction Food Web Collapse", "signaling-arrows", "terracotta", ["secondary_extinction", "network_robustness", "ecology"], ["PCO:0000002"], {"cascade": False}),
        ("eco_wasp_waist_ecosystem", "Wasp-Waist Pelagic Upwelling Web", "signaling-arrows", "lab_graphite", ["wasp_waist", "upwelling", "marine_ecology"], ["ENVO:00000447"], {"cascade": True}),
    ]),
]


# ===========================================================================
# DOMAIN C (cont.): ISLAND BIOGEOGRAPHY, NICHE & BIOGEOCHEMICAL CYCLES (21-23)
# ===========================================================================

def render_21_eco_island_biogeog(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """MacArthur-Wilson island biogeography equilibrium curves OR species-area power law S=cA^z."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    sar = prm.get("sar", idx % 3 == 2)
    els = axes_frame(20.0, 102.0, 108.0, 22.0, stroke=p["stroke"], ticks=4)

    if sar:
        # Species-Area Relationship S = c * A^z (multiple z-slope curves: mainland vs island)
        z1 = 0.22 + (idx % 4) * 0.04
        z2 = 0.42 + (idx % 3) * 0.05
        for z, stroke, dash in ((z1, p["stroke"], None), (z2, p2["stroke"], "4 2.5")):
            pts = []
            for i in range(29):
                u = i / 28.0
                x = 20.0 + u * 86.0
                y = 102.0 - 74.0 * (u ** z)
                pts.append((x, clamp(y, 22.0, 102.0)))
            els.append(path(pts_to_d(pts), fill="none", stroke=stroke, sw=1.5, role="contour", dash=dash))
        # Sampled data points along primary SAR curve
        for k in range(5):
            u = 0.14 + k * 0.19
            x = 20.0 + u * 86.0
            y = 102.0 - 74.0 * (u ** z1) + ((k + idx) % 3 - 1) * 2.5
            els.append(circle(x, clamp(y, 24.0, 100.0), 2.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # MacArthur-Wilson Immigration (I) vs Extinction (E) curves intersecting at S*
        near_shift = idx * 0.85
        large_shift = (idx % 5) * 2.2
        # Immigration curves (decreasing convex)
        imm_pts = [(22.0 + i * 3.0, clamp(24.0 + near_shift + 72.0 * ((i / 28.0) ** 0.72), 22.0, 100.0)) for i in range(29)]
        # Extinction curves (increasing concave)
        ext_pts = [(22.0 + i * 3.0, clamp(100.0 - 74.0 * ((i / 28.0) ** (1.42 + large_shift * 0.03)), 22.0, 100.0)) for i in range(29)]
        els.append(path(pts_to_d(imm_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path(pts_to_d(ext_pts), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))

        # Secondary far/small dashed curve
        imm2 = [(22.0 + i * 3.0, clamp(40.0 + near_shift * 0.5 + 58.0 * ((i / 28.0) ** 0.72), 24.0, 100.0)) for i in range(29)]
        els.append(path(pts_to_d(imm2), fill="none", stroke=p["base"], sw=1.15, role="detail", dash="3.5 2.5"))

        # Find approximate intersection S*
        best_i = min(range(len(imm_pts)), key=lambda i: abs(imm_pts[i][1] - ext_pts[i][1]))
        sx, sy = imm_pts[best_i]
        els.append(line(sx, sy, sx, 102.0, stroke=p3["stroke"], sw=1.1, role="detail", dash="3 2"))
        els.append(line(20.0, sy, sx, sy, stroke=p3["base"], sw=1.0, role="detail", dash="2.5 2"))
        els.append(circle(sx, sy, 3.4, fill=p3["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(sx, 102.0, 2.3, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_22_eco_niche_competition(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Resource utilization Gaussian niche curves: competitive exclusion, niche partitioning & displacement."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    overlap = prm.get("overlap", idx % 2 == 0)
    els = axes_frame(18.0, 102.0, 110.0, 24.0, stroke=p["stroke"], ticks=4)

    sep = (13.0 + idx * 0.45) if overlap else (26.0 + idx * 0.55)
    c1, c2 = 64.0 - sep * 0.5, 64.0 + sep * 0.5
    sig1 = 11.5 + (idx % 5) * 1.1
    sig2 = 11.0 + ((idx + 2) % 5) * 1.1

    g1, g2 = [], []
    for i in range(45):
        x = 20.0 + i * (88.0 / 44.0)
        y1 = 102.0 - 66.0 * math.exp(-0.5 * ((x - c1) / sig1) ** 2)
        y2 = 102.0 - 60.0 * math.exp(-0.5 * ((x - c2) / sig2) ** 2)
        g1.append((x, y1))
        g2.append((x, y2))

    els.append(path(pts_to_d(g1 + [(108.0, 102.0), (20.0, 102.0)], closed=True), fill=p["tint"], stroke="none"))
    els.append(path(pts_to_d(g2 + [(108.0, 102.0), (20.0, 102.0)], closed=True), fill=p2["tint"], stroke="none"))
    els.append(path(pts_to_d(g1), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path(pts_to_d(g2), fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))

    # Third specialist niche or character displacement divergence arrows
    if not overlap:
        els.extend(curved_arrow(56.0, 32.0, 48.0, 24.0, 38.0, 30.0, stroke=p["stroke"], sw=1.2))
        els.extend(curved_arrow(72.0, 32.0, 80.0, 24.0, 90.0, 30.0, stroke=p2["stroke"], sw=1.2))
    else:
        # Highlight competition overlap zone
        ov_pts = [(g1[i][0], max(g1[i][1], g2[i][1])) for i in range(len(g1))]
        els.append(path(pts_to_d(ov_pts + [(108.0, 102.0), (20.0, 102.0)], closed=True), fill=p3["base"], stroke="none"))
        els.append(line(64.0, 36.0, 64.0, 102.0, stroke=p3["stroke"], sw=1.0, role="detail", dash="2.5 2"))
    return els


def render_23_eco_biogeochem_cycle(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Biogeochemical cycles (C, N, P, S, H2O, ocean biological pump & rhizosphere mycorrhizae)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    p3 = sec_pal(pal, 2)
    sub = prm.get("sub", ("cycle", "ocean_pump", "rhizosphere")[idx % 3])
    els: List[str] = []

    if sub == "ocean_pump":
        # Ocean biological carbon pump: atmosphere -> euphotic phytoplankton -> sinking marine snow -> deep ocean sediment
        els.append(rect(18.0, 36.0, 92.0, 24.0, fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
        els.append(rect(18.0, 60.0, 92.0, 36.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(18.0, 96.0, 92.0, 12.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.2, role="contour"))
        # Surface wave
        els.append(path("M 18 36 Q 30 32 42 36 T 66 36 T 90 36 T 110 36", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # CO2 drawdown & outgassing arrows
        els.extend(curved_arrow(38.0, 18.0, 38.0, 26.0, 38.0, 34.0, stroke=p2["stroke"], sw=1.35))
        els.extend(curved_arrow(86.0, 34.0, 86.0, 26.0, 86.0, 18.0, stroke=p3["stroke"], sw=1.25, dash="3 2"))
        # Sinking POC marine snow flux arrow + particles
        sx = 48.0 + idx * 0.9
        els.extend(curved_arrow(sx, 48.0, sx, 72.0, sx, 94.0, stroke=WHITE_LUMEN, sw=1.45))
        for k in range(5):
            els.append(circle(sx - 8.0 + (k % 3) * 8.0, 52.0 + k * 9.0, 2.2, fill=p2["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif sub == "rhizosphere":
        # Plant stem/leaves above soil + root system + mycorrhizal fungal hyphae network
        els.append(rect(18.0, 54.0, 92.0, 54.0, rx=3.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.25, role="contour"))
        # Stem & leaves
        els.append(line(64.0, 54.0, 64.0, 24.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 64 38 Q 48 26 42 34 Q 50 44 64 42 Z", fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 64 34 Q 80 22 86 30 Q 78 40 64 38 Z", fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Branching roots
        root_d = "M 64 54 L 64 82 M 64 62 L 46 78 M 64 66 L 82 80 M 64 74 L 54 96 M 64 74 L 74 96"
        els.append(path(root_d, fill="none", stroke=p3["stroke"], sw=1.45, role="contour"))
        # Fine mycorrhizal fungal hyphae radiating outward + nitrogen-fixing nodules
        hyphae = "M 46 78 L 28 84 M 46 78 L 32 94 M 82 80 L 100 86 M 82 80 L 96 96 M 54 96 L 40 104 M 74 96 L 88 104"
        els.append(path(hyphae, fill="none", stroke=p2["stroke"], sw=1.0, role="detail", dash="2.5 2"))
        for nx, ny in ((52, 72), (76, 74), (64, 86)):
            els.append(circle(nx + (idx - 9.5) * 0.4, ny + (idx % 3) - 1.0, 3.0, fill=p2["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # 4-reservoir circular biogeochemical cycle (Atmosphere, Biosphere, Lithosphere, Hydrosphere)
        n_res = 4 if idx % 2 == 0 else 3
        cx, cy, R = 64.0, 64.0, 34.0
        rot0 = -90.0 + idx * 9.5
        cols = [p["base"], p2["base"], p3["base"], TISSUE_HEXES[1]]
        pts = []
        for k in range(n_res):
            a = math.radians(rot0 + k * (360.0 / n_res))
            pts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
        # Circular cycle arrows between reservoirs
        for k in range(n_res):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % n_res]
            mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
            # Push control point slightly outward
            vx, vy = mx - cx, my - cy
            d = max(1e-5, math.hypot(vx, vy))
            cpx, cpy = mx + 9.0 * vx / d, my + 9.0 * vy / d
            # Trim start/end from reservoir circles
            dx, dy = x2 - x1, y2 - y1
            dl = max(1e-5, math.hypot(dx, dy))
            els.extend(curved_arrow(x1 + 12.0 * dx / dl, y1 + 12.0 * dy / dl, cpx, cpy, x2 - 13.0 * dx / dl, y2 - 13.0 * dy / dl, stroke=p["stroke"], sw=1.35))
        # Central biogeochemical pool ring
        els.append(circle(cx, cy, 10.0, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
        for k, (rx, ry) in enumerate(pts):
            els.append(circle(rx, ry, 10.5, fill=cols[k % len(cols)], stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# ===========================================================================
# DOMAIN D: MARINE & AQUATIC BIOLOGY (Archetypes 24-33)
# ===========================================================================

def render_24_marine_diatom(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Diatoms: centric radial frustules with areolae symmetry & pennate boat-shaped frustules with raphe."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    centric = prm.get("centric", idx % 2 == 0)
    els: List[str] = []

    if centric:
        cx, cy = 64.0, 64.0
        n_rays = 8 + (idx % 5) * 2
        # Outer silica frustule valve + girdle band
        els.append(circle(cx, cy, 44.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy, 38.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(circle(cx, cy, 14.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Radial silica costae / striae batched into one path
        ray_cmds = []
        for i in range(n_rays):
            a = 2.0 * math.pi * i / n_rays + (idx * 0.15)
            x1, y1 = cx + 15.0 * math.cos(a), cy + 15.0 * math.sin(a)
            x2, y2 = cx + 38.0 * math.cos(a), cy + 38.0 * math.sin(a)
            ray_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        els.append(path(" ".join(ray_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Concentric areolae pore ring
        for i in range(min(12, n_rays)):
            a = 2.0 * math.pi * (i + 0.5) / min(12, n_rays)
            els.append(circle(cx + 27.0 * math.cos(a), cy + 27.0 * math.sin(a), 2.0, fill=p2["base"], stroke="none"))
        els.append(circle(cx, cy, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Pennate bilateral boat-shaped diatom frustule (Navicula / Pinnularia / Nitzschia)
        rot = -32.0 + (idx % 5) * 14.0
        w_rx = 44.0
        w_ry = 15.0 + (idx % 4) * 2.5
        tf = f"rotate({fmt(rot)} 64 64)"
        # Outer & inner frustule valve
        els.append(ellipse(64.0, 64.0, w_rx, w_ry, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour", transform=tf))
        els.append(ellipse(64.0, 64.0, w_rx - 5.0, w_ry - 4.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.05, role="detail", transform=tf))
        # Central raphe slit + central & polar nodules
        rad = math.radians(rot)
        ca, sa = math.cos(rad), math.sin(rad)
        def rpt(lx: float, ly: float) -> Tuple[float, float]:
            return (clamp(64.0 + lx * ca - ly * sa), clamp(64.0 + lx * sa + ly * ca))
        p_l, p_r = rpt(-34.0, 0.0), rpt(34.0, 0.0)
        els.append(line(p_l[0], p_l[1], p_r[0], p_r[1], stroke=p["stroke"], sw=1.35, role="contour"))
        # Bilateral transverse striae costae
        stria_cmds = []
        n_s = 7 + (idx % 3)
        for k in range(-n_s, n_s + 1):
            if k == 0:
                continue
            lx = k * (32.0 / n_s)
            ly_max = (w_ry - 5.0) * math.sqrt(max(0.05, 1.0 - (lx / (w_rx - 4.0)) ** 2))
            a1, a2 = rpt(lx, 3.0), rpt(lx, ly_max)
            b1, b2 = rpt(lx, -3.0), rpt(lx, -ly_max)
            stria_cmds.append(f"M {fmt(a1[0])} {fmt(a1[1])} L {fmt(a2[0])} {fmt(a2[1])}")
            stria_cmds.append(f"M {fmt(b1[0])} {fmt(b1[1])} L {fmt(b2[0])} {fmt(b2[1])}")
        els.append(path(" ".join(stria_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        # Central & polar nodules + paired chloroplast plastids
        for lx in (-34.0, 0.0, 34.0):
            nx, ny = rpt(lx, 0.0)
            els.append(circle(nx, ny, 2.8 if lx == 0 else 2.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        for side in (-1.0, 1.0):
            px, py = rpt(side * 15.0, side * 5.0)
            els.append(circle(px, py, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.append(ellipse(64.0, 64.0, w_rx - 2.2, w_ry - 1.8, fill="none", stroke=p["shade"], sw=0.9, role="detail", transform=tf))
    return els


def render_25_marine_microplankton(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Coccolithophores, armored dinoflagellates, chambered foraminifera & spiny radiolarians."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    sub = prm.get("sub", ("coccolith", "dino", "foram", "radio")[idx % 4])
    els: List[str] = []

    if sub == "coccolith":
        # Coccolithophore coccosphere tiled with overlapping circular calcified coccolith plates
        els.append(circle(64.0, 64.0, 36.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        n_plates = 8 + (idx % 3)
        for i in range(n_plates):
            a = 2.0 * math.pi * i / n_plates + idx * 0.2
            px = 64.0 + 24.0 * math.cos(a)
            py = 64.0 + 24.0 * math.sin(a)
            els.append(circle(px, py, 11.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(px, py, 5.0, fill=p["base"], stroke=p["shade"], sw=0.9, role="detail"))
        els.append(circle(64.0, 64.0, 12.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 64.0, 5.5, fill=p2["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif sub == "dino":
        # Armored dinoflagellate (Ceratium / Alexandrium) with apical horn, antapical horns, cingulum & flagella
        body = (
            "M 64 18 L 72 44 L 90 56 L 84 68 L 96 100 L 76 80 L 64 84 L 52 80 L 32 100 L 44 68 L 38 56 L 56 44 Z"
        )
        els.append(path(body, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Transverse cingulum groove & longitudinal sulcus
        els.append(path("M 40 58 Q 64 66 88 58", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 42 63 Q 64 71 86 63", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(line(64.0, 64.0, 64.0, 84.0, stroke=p["shade"], sw=1.1, role="detail"))
        # Thecal plates, dinokaryon nucleus, chloroplasts & eyespot stigma
        els.append(circle(64.0, 52.0, 6.2 + (idx % 4) * 0.4, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(53.0, 72.0, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.append(circle(75.0, 72.0, 3.2, fill=p2["tint"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.append(circle(64.0, 62.0, 2.0, fill=p2["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Transverse & trailing longitudinal flagella
        els.append(path(f"M 40 60 Q 26 {fmt(58 + (idx % 5)*2)} 20 68", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
        els.append(path(f"M 64 84 Q {fmt(52 + (idx % 7)*3.5)} 98 66 111", fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    elif sub == "foram":
        # Planispiral/trochospiral chambered Foraminifera calcareous test (Globigerina / Ammonia)
        cx, cy = 64.0, 64.0
        n_ch = 7 + (idx % 3)
        for k in range(n_ch):
            t = k * 0.85 + idx * 0.15
            r_orbit = 8.0 + k * 3.8
            r_ch = 5.5 + k * 1.45
            x = clamp(cx + r_orbit * math.cos(t), 24.0, 104.0)
            y = clamp(cy + r_orbit * math.sin(t), 24.0, 104.0)
            els.append(circle(x, y, r_ch, fill=p["tint"] if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(x - r_ch * 0.25, y - r_ch * 0.25, 1.5, fill=WHITE_LUMEN, stroke="none"))
    else:
        # Spiny siliceous Radiolarian (Acantharea / Polycystina) with concentric porous lattice & radial axopodia
        cx, cy = 64.0, 64.0
        n_sp = 8 + (idx % 3) * 2
        sp_cmds = []
        for i in range(n_sp):
            a = 2.0 * math.pi * i / n_sp + idx * 0.12
            sp_cmds.append(f"M {fmt(cx + 18*math.cos(a))} {fmt(cy + 18*math.sin(a))} L {fmt(cx + 48*math.cos(a))} {fmt(cy + 48*math.sin(a))}")
        els.append(path(" ".join(sp_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, 26.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, 15.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        for i in range(6):
            a = 2.0 * math.pi * i / 6.0 + 0.3
            els.append(circle(cx + 20.0 * math.cos(a), cy + 20.0 * math.sin(a), 3.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(circle(cx, cy, 6.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_26_marine_coral_symbiosis(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Coral polyp on aragonite calice with tentacles, Symbiodinium zooxanthellae & thermal bleaching."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    bleached = prm.get("bleached", idx % 3 == 2)
    els: List[str] = []

    # Calcium carbonate aragonite skeleton calice cup at base
    els.append(path("M 26 106 L 34 74 L 94 74 L 102 106 Z", fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 42 106 L 46 80 M 64 106 L 64 78 M 86 106 L 82 80", fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    # Polyp soft-tissue column & gastrovascular cavity
    body_fill = WHITE_LUMEN if bleached else p["tint"]
    els.append(path("M 38 78 L 42 46 Q 64 52 86 46 L 90 78 Q 64 84 38 78 Z", fill=body_fill, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path("M 52 76 L 54 54 Q 64 58 74 54 L 76 76 Z", fill=WHITE_LUMEN if bleached else p["base"], stroke=p["shade"], sw=1.0, role="detail"))

    # Crown of undulating coral tentacles (6-8 tentacles)
    n_t = 6 + (idx % 3)
    for k in range(n_t):
        u = k / max(1, n_t - 1)
        bx = 42.0 + u * 44.0
        tx = 24.0 + u * 80.0
        ty = 24.0 + abs(u - 0.5) * 18.0 + ((k + idx) % 2) * 3.0
        cx_t = 0.5 * (bx + tx) + (-5.0 if u < 0.5 else 5.0)
        els.append(path(f"M {fmt(bx)} 48 Q {fmt(cx_t)} 34 {fmt(tx)} {fmt(ty)}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(tx, ty, 2.3, fill=WHITE_LUMEN if bleached else p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Intracellular Symbiodinium zooxanthellae (inside tissue when healthy, expelled upward when bleached)
    if bleached:
        for k, (zx, zy) in enumerate(((46, 22), (62, 18), (78, 22), (94, 28))):
            els.append(circle(zx, zy, 2.6, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.extend(curved_arrow(64.0, 44.0, 64.0, 34.0, 64.0, 26.0, stroke=p2["stroke"], sw=1.2, dash="2.5 2"))
    else:
        for zx, zy in ((46, 62), (48, 70), (80, 62), (82, 70), (60, 66), (68, 66)):
            els.append(circle(zx, zy, 2.4, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    return els


def render_27_marine_cnidarian_jelly(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Jellyfish medusa (bell umbrella, radial canals, oral arms, tentacles) & benthic scyphistoma polyp."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    polyp = prm.get("polyp", idx % 4 == 3)
    els: List[str] = []

    if polyp:
        # Benthic strobilating scyphistoma / hydroid polyp attached to substrate
        els.append(rect(22.0, 98.0, 84.0, 10.0, rx=3.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 54 98 Q 58 76 52 54 L 76 54 Q 70 76 74 98 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Strobilation ephyra segments
        for sy in (62.0, 70.0, 78.0):
            els.append(line(53.0, sy, 75.0, sy, stroke=p["shade"], sw=1.1, role="detail"))
        # Tentacle crown
        for k in range(7):
            u = k / 6.0
            bx = 52.0 + u * 24.0
            tx = 28.0 + u * 72.0
            ty = 22.0 + abs(u - 0.5) * 24.0 + (idx % 5) * 1.1
            els.append(path(f"M {fmt(bx)} 54 Q {fmt(0.5*(bx+tx))} 36 {fmt(tx)} {fmt(ty)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    else:
        # Swimming medusa bell umbrella
        bell_w = 31.0 + idx * 0.45
        bell_d = (
            f"M {fmt(64 - bell_w)} 54 C {fmt(64 - bell_w)} 20, {fmt(64 + bell_w)} 20, {fmt(64 + bell_w)} 54 "
            f"Q 80 48 64 54 Q 48 48 {fmt(64 - bell_w)} 54 Z"
        )
        els.append(path(bell_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Four horseshoe gonads & radial canals inside umbrella
        for gx in (50.0, 64.0, 78.0):
            els.append(ellipse(gx, 40.0, 5.0, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Frilled central oral arms
        for ox, phase in ((58.0, -5.0), (70.0, 5.0)):
            els.append(path(f"M {fmt(ox)} 52 Q {fmt(ox + phase)} 68 {fmt(ox - phase)} 82 T {fmt(ox + phase*0.5)} 104", fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
        # Marginal trailing tentacles
        n_mt = 5 + (idx % 3)
        for k in range(n_mt):
            u = k / max(1, n_mt - 1)
            mx = (64.0 - bell_w + 6.0) + u * (2.0 * bell_w - 12.0)
            wiggle = 5.0 if (k + idx) % 2 == 0 else -5.0
            els.append(path(f"M {fmt(mx)} 54 Q {fmt(mx + wiggle)} 74 {fmt(mx - wiggle)} 92 T {fmt(mx)} 108", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    return els


def render_28_marine_cephalopod(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Squid (torpedo mantle, lateral fins, 8 arms + 2 tentacular clubs) & Octopus (globular mantle, 8 arms)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    squid = prm.get("squid", idx % 2 == 0)
    els: List[str] = []

    if squid:
        # Torpedo squid mantle + diamond lateral fins
        els.append(polygon([(64, 18), (86, 36), (76, 46), (52, 46), (42, 36)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 64 18 Q 78 36 74 66 L 54 66 Q 50 36 64 18 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Head & large camera eyes
        els.append(ellipse(64.0, 72.0, 11.0, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(56.0, 72.0, 3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(72.0, 72.0, 3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # 6 visible arms + 2 longer tentacular clubs
        for dx, tip_y in ((-9, 98), (-5, 102), (0, 100), (5, 102), (9, 98)):
            els.append(path(f"M {fmt(64 + dx*0.7)} 78 Q {fmt(64 + dx*1.4)} 90 {fmt(64 + dx*1.2)} {fmt(tip_y)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        for side in (-1.0, 1.0):
            cx_t = 64.0 + side * (20.0 + idx * 0.5)
            els.append(path(f"M {fmt(64 + side*8)} 77 Q {fmt(cx_t)} 92 {fmt(64 + side*18)} 107", fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
            els.append(ellipse(64.0 + side * 18.0, 107.0, 3.2, 4.5, fill=p2["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Octopus globular mantle, eyes, siphon & 8 sweeping arms with suckers
        els.append(ellipse(64.0, 42.0, 20.5 + idx * 0.25, 23.0 + (idx % 4) * 0.6, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(58.0, 36.0, 7.0, 9.0, fill=p["tint"], stroke="none"))
        # Eyes
        els.append(circle(54.0, 58.0, 4.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(74.0, 58.0, 4.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(54.0, 58.0, 1.6, fill=p["stroke"], stroke="none"))
        els.append(circle(74.0, 58.0, 1.6, fill=p["stroke"], stroke="none"))
        # 8 curved arms radiating downward/outward
        arm_specs = [
            (48, 64, 24, 66, 20, 82), (52, 66, 30, 80, 26, 98), (57, 68, 42, 88, 40, 108), (62, 68, 56, 92, 56, 108),
            (66, 68, 72, 92, 72, 108), (71, 68, 86, 88, 88, 108), (76, 66, 98, 80, 102, 98), (80, 64, 104, 66, 108, 82),
        ]
        for x1, y1, cx_a, cy_a, x2, y2 in arm_specs:
            els.append(path(f"M {x1} {y1} Q {cx_a} {cy_a} {x2} {y2}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    return els


def render_29_marine_nautilus_spiral(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Chambered Nautilus logarithmic equiangular spiral shell with curved septa & central siphuncle."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    cx, cy = 62.0, 64.0
    b = 0.158 + idx * 0.0014
    t_end = 3.9 * math.pi + (idx % 5) * 0.14
    els: List[str] = []

    # Outer shell logarithmic spiral fill + contour
    outer_pts = log_spiral_pts(cx, cy, 3.8, b, 0.0, t_end, steps=54)
    els.append(path(pts_to_d(outer_pts, closed=True), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))

    # Inner siphuncle spiral tube
    siph_pts = log_spiral_pts(cx, cy, 2.2, b, 0.5, t_end - 0.6, steps=36)
    els.append(path(pts_to_d(siph_pts), fill="none", stroke=p2["stroke"], sw=1.15, role="detail", dash="3 2"))

    # Curved camerae septa dividing the logarithmic chambers
    n_septa = 9 + (idx % 4)
    septa_cmds = []
    for k in range(n_septa):
        t = 1.6 * math.pi + k * ((t_end - 2.0 * math.pi) / n_septa)
        r_out = 3.8 * math.exp(b * t)
        r_in = 3.8 * math.exp(b * max(0.0, t - 2.0 * math.pi))
        x1, y1 = clamp(cx + r_in * math.cos(t)), clamp(cy + r_in * math.sin(t))
        x2, y2 = clamp(cx + r_out * math.cos(t)), clamp(cy + r_out * math.sin(t))
        r_mid = 0.5 * (r_in + r_out)
        mx, my = clamp(cx + r_mid * math.cos(t - 0.18)), clamp(cy + r_mid * math.sin(t - 0.18))
        septa_cmds.append(f"M {fmt(x1)} {fmt(y1)} Q {fmt(mx)} {fmt(my)} {fmt(x2)} {fmt(y2)}")
    els.append(path(" ".join(septa_cmds), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    # Living body chamber eye, hood & cirri tentacles at aperture
    ex, ey = outer_pts[-1]
    eye_x, eye_y = clamp(ex - 6.0, 20.0, 104.0), clamp(ey - 6.0, 20.0, 104.0)
    els.append(circle(eye_x, eye_y, 3.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(eye_x, eye_y, 1.4, fill=p["stroke"], stroke="none"))
    # Aperture cirri tentacles
    for c_i in range(3):
        els.append(path(f"M {fmt(clamp(ex - 2.0, 18.0, 108.0))} {fmt(clamp(ey + c_i*3.0 - 3.0, 18.0, 108.0))} Q {fmt(clamp(ex + 6.0, 18.0, 110.0))} {fmt(clamp(ey + c_i*4.0, 18.0, 110.0))} {fmt(clamp(ex + 9.0, 18.0, 112.0))} {fmt(clamp(ey + c_i*5.0 - 2.0, 18.0, 112.0))}", fill="none", stroke=p2["stroke"], sw=1.15, role="detail"))
    els.append(circle(cx, cy, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(cx, cy, 1.8, fill=WHITE_LUMEN, stroke="none"))
    return els


def render_30_marine_echinoderm(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Pentaradial echinoderms: sea star (5-fold arms + ambulacral grooves) & sea urchin test + spines."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    urchin = prm.get("urchin", idx % 2 == 1)
    cx, cy = 64.0, 64.0
    rot0 = -90.0 + (idx % 5) * 14.0
    els: List[str] = []

    if urchin:
        # Pentamerous sea urchin test with radiating calcite spines
        n_spines = 15 + (idx % 3) * 5
        sp_cmds = []
        for i in range(n_spines):
            a = math.radians(rot0 + i * (360.0 / n_spines))
            r_end = 47.0 if i % 2 == 0 else 40.0
            sp_cmds.append(f"M {fmt(cx + 24*math.cos(a))} {fmt(cy + 24*math.sin(a))} L {fmt(cx + r_end*math.cos(a))} {fmt(cy + r_end*math.sin(a))}")
        els.append(path(" ".join(sp_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, 26.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # 5-fold ambulacral petaloid rays
        for k in range(5):
            a = math.radians(rot0 + k * 72.0)
            els.append(line(cx, cy, cx + 24.0 * math.cos(a), cy + 24.0 * math.sin(a), stroke=p["tint"], sw=1.3, role="detail"))
            els.append(circle(cx + 15.0 * math.cos(a), cy + 15.0 * math.sin(a), 2.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(cx, cy, 6.5, fill=p2["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Pentaradial sea star (or 6/7-arm sunstar variant)
        n_arms = 5 if idx % 5 != 4 else 6
        r_out = 46.0
        r_in = 17.0 + (idx % 3) * 2.0
        pts = []
        for i in range(2 * n_arms):
            a = math.radians(rot0 + i * (180.0 / n_arms))
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        els.append(polygon(pts, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Central disc + ambulacral groove ribs along each arm
        groove_cmds = []
        for k in range(n_arms):
            a = math.radians(rot0 + k * (360.0 / n_arms))
            groove_cmds.append(f"M {fmt(cx)} {fmt(cy)} L {fmt(cx + (r_out - 7.0)*math.cos(a))} {fmt(cy + (r_out - 7.0)*math.sin(a))}")
            els.append(circle(cx + 26.0 * math.cos(a), cy + 26.0 * math.sin(a), 2.1, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(path(" ".join(groove_cmds), fill="none", stroke=p["tint"], sw=1.25, role="detail"))
        # Madreporite off-center button
        els.append(circle(cx, cy, 7.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(cx + 3.2, cy - 2.5, 2.0, fill=p2["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_31_marine_bivalve_copepod(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Ribbed bivalve shell (umbo, hinge, radial ribs, growth rings) & pelagic copepod (antennae, egg sacs)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    copepod = prm.get("copepod", idx % 2 == 1)
    els: List[str] = []

    if copepod:
        # Pelagic copepod (Calanus): oval prosome, segmented urosome, sweeping first antennae, caudal rami & egg sacs
        els.append(ellipse(64.0, 48.0, 12.0, 22.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Prosome segmentation lines
        for sy in (42.0, 50.0, 58.0):
            els.append(line(53.0, sy, 75.0, sy, stroke=p["stroke"], sw=1.0, role="detail"))
        # Naupliar red eye
        els.append(circle(64.0, 32.0, 2.4, fill=p2["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Long sweeping first antennae (antennules)
        ant_y = 22.0 + idx * 0.65
        els.append(path(f"M 56 32 Q 36 {fmt(ant_y)} 18 {fmt(ant_y + 18)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(f"M 72 32 Q 92 {fmt(ant_y)} 110 {fmt(ant_y + 18)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Urosome tail & forked caudal rami with setae
        els.append(rect(60.5, 70.0, 7.0, 22.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 62 92 L 54 108 M 66 92 L 74 108 M 64 92 L 64 109", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        # Paired brooding egg sacs
        if idx % 3 != 0:
            els.append(ellipse(50.0, 76.0, 6.5, 9.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
            els.append(ellipse(78.0, 76.0, 6.5, 9.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
    else:
        # Scallop / clam ribbed bivalve shell with umbo, auricles & radial costae
        els.append(polygon([(48, 92), (56, 86), (72, 86), (80, 92), (76, 102), (52, 102)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        shell_d = "M 64 92 L 22 62 C 18 32, 42 20, 64 20 C 86 20, 110 32, 106 62 Z"
        els.append(path(shell_d, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Radial costae ribs fanning from umbo (64, 92)
        n_ribs = 7 + (idx % 5) * 2
        rib_cmds = []
        for i in range(n_ribs):
            a = math.radians(-148.0 + i * (116.0 / max(1, n_ribs - 1)))
            rx = clamp(64.0 + 62.0 * math.cos(a), 24.0, 104.0)
            ry = clamp(92.0 + 68.0 * math.sin(a), 22.0, 90.0)
            rib_cmds.append(f"M 64 92 L {fmt(rx)} {fmt(ry)}")
        els.append(path(" ".join(rib_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        # Concentric growth lines + adductor muscle scars + hinge teeth
        els.append(path(f"M 32 {fmt(60 + (idx % 4))} Q 64 36 96 {fmt(60 + (idx % 4))}", fill="none", stroke=p["base"], sw=1.0, role="detail", dash="3 2"))
        els.append(path(f"M 42 {fmt(72 + (idx % 3))} Q 64 56 86 {fmt(72 + (idx % 3))}", fill="none", stroke=p["base"], sw=0.95, role="detail"))
        els.append(circle(48.0, 62.0, 3.2, fill=p2["tint"], stroke=p["shade"], sw=0.9, role="detail"))
        els.append(circle(80.0, 62.0, 3.2, fill=p2["tint"], stroke=p["shade"], sw=0.9, role="detail"))
        els.append(circle(64.0, 92.0, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(52.0, 96.0, 76.0, 96.0, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_32_marine_kelp_ecosystem(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Kelp forest macroalgae (holdfast, flexible stipe, gas pneumatocysts, undulating blades)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    els: List[str] = []

    # Benthic rock reef substrate + water surface line
    els.append(path("M 18 24 Q 34 20 50 24 T 82 24 T 110 24", fill="none", stroke=p2["base"], sw=1.25, role="detail"))
    els.append(path("M 18 106 Q 42 96 64 102 T 110 106 L 110 110 L 18 110 Z", fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.35, role="contour"))

    # 2 or 3 kelp fronds rising from holdfasts
    n_stipes = 2 + (idx % 2)
    stipe_xs = [44.0, 82.0] if n_stipes == 2 else [34.0, 64.0, 94.0]
    for s_i, sx in enumerate(stipe_xs):
        sway = (4.5 + idx * 0.25) if (s_i + idx) % 2 == 0 else -(4.5 + idx * 0.25)
        # Holdfast root-like haptera
        els.append(path(f"M {fmt(sx - 8)} 104 Q {fmt(sx)} 94 {fmt(sx + 8)} 104 Z", fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Flexible stipe
        els.append(path(f"M {fmt(sx)} 100 Q {fmt(sx + sway)} 66 {fmt(sx - sway*0.5)} 30", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Pneumatocyst gas bladders + serrated blades along stipe
        for b_i, by in enumerate((78.0, 58.0, 40.0)):
            side = -1.0 if (b_i + s_i) % 2 == 0 else 1.0
            bx = sx + sway * 0.35
            els.append(circle(bx + side * 4.5, by, 3.0, fill=p2["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            blade_d = f"M {fmt(bx + side*7)} {fmt(by)} Q {fmt(bx + side*20)} {fmt(by - 10)} {fmt(bx + side*22)} {fmt(by - 16)} Q {fmt(bx + side*12)} {fmt(by - 4)} {fmt(bx + side*7)} {fmt(by + 3)} Z"
            els.append(path(blade_d, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


def render_33_marine_hydrothermal_vent(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Deep-sea hydrothermal black smoker vent chimney with mineral plume & Riftia giant tube worms."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    els: List[str] = []

    # Rising superheated mineral plume clouds
    drift = (idx - 9.5) * 0.75
    for px, py, r in ((54 + drift, 42, 9.0), (60 + drift, 31, 11.5), (50 + drift, 24, 8.5), (68 + drift, 24, 9.5)):
        els.append(circle(px, py, r, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))

    # Basalt hydrothermal chimney spire
    chimney = "M 32 108 L 44 52 L 58 52 L 68 108 Z"
    els.append(path(chimney, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path("M 22 108 L 32 76 L 40 76 L 44 108 Z", fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Vent orifice glow
    els.append(ellipse(51.0, 52.0, 7.0, 2.5, fill=p2["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Riftia pachyptila giant tube worm cluster on right flank (chitinous white tubes + crimson branchial plumes)
    worms = [(74, 106, 80, 68), (84, 106, 94, 62), (94, 106, 104, 74)]
    for x1, y1, x2, y2 in worms:
        els.append(path(f"M {x1} {y1} Q {fmt(0.5*(x1+x2) - 4)} {fmt(0.5*(y1+y2))} {x2} {y2}", fill="none", stroke=WHITE_LUMEN, sw=1.8, role="contour"))
        els.append(path(f"M {x1} {y1} Q {fmt(0.5*(x1+x2) - 4)} {fmt(0.5*(y1+y2))} {x2} {y2}", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        # Branchial hemoglobin plume
        els.append(ellipse(x2 + 1.0, y2 - 5.0, 4.5, 6.5, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="contour"))

    # Seafloor basalt base
    els.append(line(18.0, 108.0, 110.0, 108.0, stroke=p["stroke"], sw=1.5, role="contour"))
    return els


# ===========================================================================
# DOMAIN E: TERRESTRIAL ECOLOGY, POLLINATION & PALEOBIOLOGY (Archetypes 34-40)
# ===========================================================================

def render_34_terr_canopy_soil(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Forest canopy vertical strata (emergent, canopy, understory, floor) OR soil horizon O-A-E-B-C-R."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    soil = prm.get("soil", idx % 2 == 1)
    els: List[str] = []

    if soil:
        # Soil horizon cross-section profile (O, A, B, C, R bedrock) with roots
        layers = [
            (28.0, 8.0, p["shade"]),
            (36.0, 16.0, p["base"]),
            (52.0, 20.0, TISSUE_HEXES[1]),
            (72.0, 18.0, TISSUE_HEXES[0]),
            (90.0, 18.0, p2["tint"]),
        ]
        for y, h, col in layers:
            els.append(rect(22.0, y, 84.0, h, fill=col, stroke=p["stroke"], sw=1.2, role="contour"))
        # Surface grass tufts
        for gx in (34.0, 56.0, 76.0, 92.0):
            els.append(path(f"M {fmt(gx)} 28 L {fmt(gx - 3)} 19 M {fmt(gx)} 28 L {fmt(gx + 3)} 20", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        # Penetrating roots into A and B horizons
        els.append(path("M 56 28 L 54 64 M 56 40 L 44 54 M 56 44 L 68 58 M 76 28 L 78 52", fill="none", stroke=WHITE_LUMEN, sw=1.2, role="detail"))
        # Pebbles in C horizon
        for rx in (34, 52, 74, 92):
            els.append(ellipse(rx + (idx - 9.5) * 0.35, 81.0 + (idx % 3) - 1.0, 4.5, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Forest vertical canopy stratification (emergent, canopy, understory, shrub, floor)
        # Dashed horizontal stratum guides
        for sy in (34.0, 56.0, 78.0):
            els.append(line(18.0, sy, 110.0, sy, stroke=p["base"], sw=0.95, role="detail", dash="3 2.5"))
        # Forest floor
        els.append(rect(18.0, 98.0, 92.0, 10.0, rx=2.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.25, role="contour"))
        # Emergent giant tree
        ex = 42.0 + idx * 1.1
        els.append(rect(ex - 3.5, 34.0, 7.0, 64.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(ex, 28.0, 22.0, 12.0, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Main canopy trees
        for cx_t in (28.0, 82.0):
            els.append(rect(cx_t - 2.5, 56.0, 5.0, 42.0, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(ellipse(cx_t, 52.0, 15.0, 12.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Understory & shrub layer
        els.append(ellipse(64.0, 76.0, 12.0, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(96.0, 88.0, 10.0, 7.5, fill=p2["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


def render_35_terr_pollinator_network(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Pollinator-flower bipartite mutualistic network OR floral pollination anatomy."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    p3 = sec_pal(pal, 3)
    bipartite = prm.get("bipartite", idx % 2 == 0)
    els: List[str] = []

    if bipartite:
        # Bipartite mutualistic pollinator-plant interaction network (nestedness / modularity)
        n_top = 4 + (idx % 2)
        n_bot = 4 + ((idx + 1) % 2)
        top_xs = [24.0 + i * (80.0 / max(1, n_top - 1)) for i in range(n_top)]
        bot_xs = [24.0 + i * (80.0 / max(1, n_bot - 1)) for i in range(n_bot)]
        # Nested interaction links
        for i, tx in enumerate(top_xs):
            for j, bx in enumerate(bot_xs):
                if i + j <= n_top - 1 or (i == 0 and j == n_bot - 1):
                    sw = 1.4 if (i == 0 or j == 0) else 1.0
                    els.append(line(tx, 32.0, bx, 96.0, stroke=p["shade"], sw=sw, role="detail"))
        # Top pollinator nodes (hexagons/diamonds) & bottom flower nodes (circles)
        y_off = (idx - 9.5) * 0.35
        for tx in top_xs:
            els.append(polygon(regular_polygon_pts(tx, 32.0 + y_off, 6.5, 6), fill=p2["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for bx in bot_xs:
            els.append(circle(bx, 96.0 - y_off, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(bx, 96.0 - y_off, 2.2, fill=p3["tint"], stroke="none"))
    else:
        # Floral pollination syndrome cross-section: petals, carpel/stigma, stamens/anthers, pollen transfer
        n_petals = 5 + (idx % 4)
        rot_p = -90.0 + idx * 7.5
        for k in range(n_petals):
            a = math.radians(rot_p + k * (360.0 / n_petals))
            px = 64.0 + 22.0 * math.cos(a)
            py = 64.0 + 22.0 * math.sin(a)
            els.append(ellipse(px, py, 14.0, 10.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour", transform=f"rotate({fmt(rot_p + k*(360/n_petals))} {fmt(px)} {fmt(py)})"))
        # Stamens & pollen-bearing anthers
        for k in range(4):
            a = math.radians(-45.0 + k * 90.0)
            ax, ay = 64.0 + 18.0 * math.cos(a), 64.0 + 18.0 * math.sin(a)
            els.append(line(64.0, 64.0, ax, ay, stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(circle(ax, ay, 3.2, fill=p3["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Central stigma / ovary
        els.append(circle(64.0, 64.0, 9.5, fill=p2["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 64.0, 3.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_36_terr_metamorphosis(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Insect metamorphosis life-cycle wheel: holometabolous (4-stage) vs hemimetabolous (3-stage)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 1)
    p3 = sec_pal(pal, 2)
    holo = prm.get("holo", idx % 2 == 0)
    cx, cy, R = 64.0, 64.0, 34.0
    n_stages = 4 if holo else 3
    els: List[str] = []

    # Cycle ring arrows
    R = 30.5 + idx * 0.24
    for k in range(n_stages):
        a1 = math.radians(-90.0 + k * (360.0 / n_stages) + 24.0)
        a2 = math.radians(-90.0 + (k + 1) * (360.0 / n_stages) - 24.0)
        am = 0.5 * (a1 + a2)
        els.extend(curved_arrow(
            cx + R * math.cos(a1), cy + R * math.sin(a1),
            cx + (R + 6.0) * math.cos(am), cy + (R + 6.0) * math.sin(am),
            cx + R * math.cos(a2), cy + R * math.sin(a2),
            stroke=p["stroke"], sw=1.35,
        ))

    # Stage 0 (top): Egg cluster
    els.append(circle(64.0, 30.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    for ex, ey in ((61, 29), (67, 29), (64, 33)):
        els.append(ellipse(ex, ey, 2.5, 3.3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))

    if holo:
        # Stage 1 (right): Segmented caterpillar larva
        els.append(circle(98.0, 64.0, 11.0, fill=p2["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        for lx in (92, 96, 100, 104):
            els.append(circle(lx, 64.0 + ((lx + idx) % 3) - 1.0, 2.6, fill=p2["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Stage 2 (bottom): Chrysalis / Pupa
        els.append(circle(64.0, 98.0, 11.0, fill=p3["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(64.0, 98.0, 4.5, 7.5, fill=p3["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Stage 3 (left): Winged Imago Adult
        els.append(circle(30.0, 64.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(25.0, 62.0, 4.5, 6.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(35.0, 62.0, 4.5, 6.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(30.0, 58.0, 30.0, 70.0, stroke=p["stroke"], sw=1.3, role="contour"))
    else:
        # Stage 1 (bottom-right): Nymph instar
        nx, ny = cx + R * math.cos(math.radians(30.0)), cy + R * math.sin(math.radians(30.0))
        els.append(circle(nx, ny, 11.5, fill=p2["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(nx, ny, 4.0, 6.5, fill=p2["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Stage 2 (bottom-left): Winged Adult
        ax, ay = cx + R * math.cos(math.radians(150.0)), cy + R * math.sin(math.radians(150.0))
        els.append(circle(ax, ay, 11.5, fill=p3["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(ax - 4.0, ay, 4.0, 6.5, fill=p3["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(ellipse(ax + 4.0, ay, 4.0, 6.5, fill=p3["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_37_terr_insects(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Ecologically key insects: honeybee, ant, butterfly & beetle (anatomical dorsal views)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    sub = prm.get("sub", ("bee", "ant", "butterfly", "beetle")[idx % 4])
    els: List[str] = []

    dv = (idx - 9.5) * 0.35
    if sub == "bee":
        # Honeybee: venated wings, thorax, striped abdomen, antennae
        els.append(ellipse(42.0, 54.0, 17.5 + abs(dv) * 0.3, 9.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", transform=f"rotate({fmt(-24 - dv)} 42 54)"))
        els.append(ellipse(86.0, 54.0, 17.5 + abs(dv) * 0.3, 9.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", transform=f"rotate({fmt(24 + dv)} 86 54)"))
        els.append(ellipse(64.0, 78.0, 12.5, 20.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        for sy in (70.0, 78.0, 86.0):
            els.append(line(53.0, sy, 75.0, sy, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64.0, 52.0, 10.5, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 36.0, 7.5, fill=p["stroke"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 60 30 Q 52 20 46 22 M 68 30 Q 76 20 82 22", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    elif sub == "ant":
        # Ant: head with elbowed antennae + mandibles, narrow thorax, petiole node, gaster, 6 legs
        for side in (-1.0, 1.0):
            for ly, dy in ((52, -10), (60, 0), (68, 12)):
                els.append(path(f"M {fmt(64 + side*6)} {ly} L {fmt(64 + side*18)} {ly + dy*0.4} L {fmt(64 + side*26)} {ly + dy}", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(ellipse(64.0, 88.0, 12.0 + abs(dv) * 0.3, 15.5 + (idx % 3) * 0.5, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 70.0, 3.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(ellipse(64.0, 56.0, 7.0, 11.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64.0, 36.0, 9.0, 10.0, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 58 28 L 48 22 L 42 28 M 70 28 L 80 22 L 86 28", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    elif sub == "butterfly":
        # Symmetrical butterfly forewings & hindwings with eyespot ocelli + clubbed antennae
        els.append(path("M 62 56 C 42 22, 16 26, 20 54 C 24 68, 44 68, 62 64 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 66 56 C 86 22, 112 26, 108 54 C 104 68, 84 68, 66 64 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 62 64 C 44 68, 24 78, 32 96 C 40 108, 56 96, 62 76 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 66 64 C 84 68, 104 78, 96 96 C 88 108, 72 96, 66 76 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Eyespot ocelli
        for ex, ey in ((36, 48), (92, 48), (44, 84), (84, 84)):
            els.append(circle(ex, ey, 4.0 + (idx % 4) * 0.35, fill=p2["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(64.0, 64.0, 3.8, 22.0, fill=p["stroke"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 62 42 Q 52 26 46 24 M 66 42 Q 76 26 82 24", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    else:
        # Beetle: hardened domed elytra with midline suture, pronotum shield, head & 6 legs
        for side in (-1.0, 1.0):
            for ly, dy in ((48, -8), (64, 0), (80, 12)):
                els.append(path(f"M {fmt(64 + side*16)} {ly} L {fmt(64 + side*28)} {ly + dy*0.5} L {fmt(64 + side*34)} {ly + dy}", fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(ellipse(64.0, 74.0, 22.0, 30.0, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(line(64.0, 46.0, 64.0, 104.0, stroke=p["stroke"], sw=1.4, role="contour"))
        # Pronotum & head
        els.append(path("M 44 48 Q 64 34 84 48 L 80 56 Q 64 50 48 56 Z", fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, 34.0, 8.5, fill=p["stroke"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Elytra spots
        for sx, sy in ((54, 68), (74, 68), (56, 86), (72, 86)):
            els.append(circle(sx, sy + dv * 0.5, 2.8 + (idx % 3) * 0.3, fill=p["tint"], stroke="none"))
    return els


def render_38_paleo_stratigraphy(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Geological stratigraphic column with distinct lithological beds, index fossils & K-Pg boundary."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    els: List[str] = []

    # 5 stratigraphic rock layers (youngest top -> oldest bottom)
    h_vars = [14.0 + (idx % 5) * 0.7, 19.0 - (idx % 4) * 0.6, 16.0 + (idx % 3) * 0.6, 20.0 - (idx % 5) * 0.5, 19.0]
    shift = idx % 5
    fills = [p["tint"], TISSUE_HEXES[0], p["base"], TISSUE_HEXES[1], p["shade"]]
    cy = 18.0
    kpg_y = 52.0
    for i in range(5):
        h = h_vars[(i + shift) % 5]
        els.append(rect(24.0, cy, 62.0, h, fill=fills[i], stroke=p["stroke"], sw=1.3, role="contour"))
        # Lithology texture (sandstone dots, limestone bricks, shale dashes)
        if i == 1:
            els.append(line(44.0, cy, 44.0, cy + h, stroke=p["shade"], sw=0.95, role="detail"))
            els.append(line(66.0, cy, 66.0, cy + h, stroke=p["shade"], sw=0.95, role="detail"))
        elif i == 3:
            for dx in (34, 48, 62, 76):
                els.append(circle(dx, cy + h * 0.5, 1.4, fill=p["stroke"], stroke="none"))
        if i == 2:
            kpg_y = cy
        # Index fossil marker in margin
        els.append(circle(98.0, cy + h * 0.5, 5.5, fill=p2["tint"] if i == 2 else WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(86.0, cy + h * 0.5, 92.5, cy + h * 0.5, stroke=p["shade"], sw=1.0, role="detail"))
        cy += h

    # Prominent K-Pg / iridium mass-extinction boundary line
    els.append(line(18.0, kpg_y, 108.0, kpg_y, stroke=p2["stroke"], sw=1.6, role="contour", dash="4 2"))
    return els


def render_39_paleo_trilobite_ammonite(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Iconic fossils: Trilobite (cephalon, glabella, tripartite thorax, pygidium) & Ammonite (ribbed spiral)."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    ammonite = prm.get("ammonite", idx % 2 == 1)
    els: List[str] = []

    if ammonite:
        # Planispiral ribbed Ammonite shell with complex ammonitic suture arcs & aperture
        cx, cy = 64.0, 64.0
        b = 0.138 + idx * 0.0012
        pts = log_spiral_pts(cx, cy, 4.5, b, 0.0, 4.3 * math.pi, steps=56)
        els.append(path(pts_to_d(pts, closed=True), fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.55, role="contour"))
        # Radial costae ribs around outer whorl
        n_ribs = 14 + (idx % 5) * 2
        rib_cmds = []
        for k in range(n_ribs):
            t = 2.0 * math.pi + k * (2.3 * math.pi / n_ribs)
            r_out = 4.5 * math.exp(b * t)
            r_in = 4.5 * math.exp(b * (t - 2.0 * math.pi))
            x1, y1 = clamp(cx + r_in * math.cos(t)), clamp(cy + r_in * math.sin(t))
            x2, y2 = clamp(cx + r_out * math.cos(t)), clamp(cy + r_out * math.sin(t))
            rib_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        els.append(path(" ".join(rib_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        # Complex ammonitic sinuous suture bands along outer whorl
        for s_k in range(5):
            t = 2.3 * math.pi + s_k * 0.42 * math.pi
            r_m = 4.5 * math.exp(b * t) * 0.8
            sx, sy = clamp(cx + r_m * math.cos(t)), clamp(cy + r_m * math.sin(t))
            els.append(circle(sx, sy, 2.2, fill=p2["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(cx, cy, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(cx, cy, 2.2, fill=WHITE_LUMEN, stroke="none"))
    else:
        # Trilobite dorsal exoskeleton: semicircular cephalon + genal spines, tripartite segmented thorax, pygidium
        dv = (idx - 9.5) * 0.25
        ceph = f"M 32 50 C 32 {fmt(22 + dv)}, 96 {fmt(22 + dv)}, 96 50 L 102 62 L 90 52 L 38 52 L 26 62 Z"
        els.append(path(ceph, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Glabella & compound schizochroal eyes
        els.append(ellipse(64.0, 38.0, 8.5, 11.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(48.0, 40.0, 3.5, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(80.0, 40.0, 3.5, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # Segmented tripartite thorax (axial lobe + left/right pleural lobes)
        n_seg = 6 + (idx % 2)
        for s in range(n_seg):
            sy = 52.0 + s * 6.5
            w = 56.0 - s * 3.2
            els.append(rect(64.0 - w * 0.5, sy, w, 6.2, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(rect(64.0 - 9.0 + s * 0.4, sy, 18.0 - s * 0.8, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Pygidium tail shield
        pyg_y = 52.0 + n_seg * 6.5
        els.append(path(f"M 46 {fmt(pyg_y)} L 82 {fmt(pyg_y)} Q 64 {fmt(min(110.0, pyg_y + 18.0))} 46 {fmt(pyg_y)} Z", fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
    return els


def render_40_paleo_macro_fossils(pal: str, idx: int, prm: Dict[str, Any]) -> List[str]:
    """Phanerozoic diversity curve (Big Five mass extinctions) & Archaeopteryx/theropod fossil transition."""
    p = PALETTES[pal]
    p2 = sec_pal(pal, 2)
    curve = prm.get("curve", idx % 2 == 0)
    els: List[str] = []

    if curve:
        # Sepkoski Phanerozoic marine genus diversity curve with Big Five mass extinction drops
        els.extend(axes_frame(18.0, 102.0, 110.0, 22.0, stroke=p["stroke"], ticks=5))
        # Iconic silhouette: Cambrian rise -> O-S drop -> Devonian drop -> P-Tr huge drop -> Tr-J drop -> K-Pg drop -> Cenozoic peak
        pts = [
            (20, 98), (28, 74), (34, 62), (37, 76),  # End-Ordovician
            (45, 60), (49, 70),                       # Late Devonian
            (58, 56), (63, 88),                       # End-Permian (Great Dying)
            (72, 66), (76, 76),                       # End-Triassic
            (88, 42), (92, 60),                       # End-Cretaceous (K-Pg)
            (102, 30), (108, 22 + idx * 0.55),   # Cenozoic radiation
        ]
        fill_pts = pts + [(108.0, 102.0), (20.0, 102.0)]
        els.append(path(pts_to_d(fill_pts, closed=True), fill=p["tint"], stroke="none"))
        els.append(path(pts_to_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Highlight Big Five extinction vertical markers
        for ex, ey in ((37, 76), (49, 70), (63, 88), (76, 76), (92, 60)):
            els.append(line(ex, 22.0, ex, ey, stroke=p2["base"], sw=0.95, role="detail", dash="2.5 2"))
            els.append(circle(ex, ey, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    else:
        # Archaeopteryx / feathered theropod transitional fossil slab (wing feathers + clawed digits + bony tail)
        els.append(rect(18.0, 18.0, 92.0, 92.0, rx=6.0, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.35, role="contour"))
        # Asymmetric flight feather fan on wing
        for k in range(6):
            a = math.radians(-155.0 + k * 14.0 + (idx - 9.5) * 0.6)
            fx, fy = 56.0 + 34.0 * math.cos(a), 54.0 + 34.0 * math.sin(a)
            els.append(line(56.0, 54.0, clamp(fx), clamp(fy), stroke=p["base"], sw=1.6, role="contour"))
        # Skeletal wing arm + 3 theropod wing claws
        els.append(path("M 64 66 L 56 54 L 44 46", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 44 46 L 36 40 M 44 46 L 38 48 M 44 46 L 42 54", fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        # Skull with toothed jaw & long bony theropod tail with rectrices
        els.append(path("M 64 66 L 76 48 L 88 44 L 84 52 L 76 52", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 64 66 Q 76 82 96 98", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Tail feather plumes
        for t_i in range(4):
            tx, ty = 72.0 + t_i * 7.0, 76.0 + t_i * 6.0
            els.append(line(tx, ty, tx + 7.0, ty - 4.0, stroke=p["shade"], sw=1.1, role="detail"))
            els.append(line(tx, ty, tx - 5.0, ty + 6.0, stroke=p["shade"], sw=1.1, role="detail"))
    return els


# ===========================================================================
# SPECS FOR ARCHETYPES 21-40 (400 icons)
# ===========================================================================

SPECS_PART2: List[Tuple[Callable[..., List[str]], List[Tuple[str, str, str, str, List[str], List[str], Dict[str, Any]]]]] = [
    (render_21_eco_island_biogeog, [
        ("eco_island_biogeog_eq", "MacArthur-Wilson Island Biogeography Equilibrium", "signaling-arrows", "slate_blue", ["island_biogeography", "macarthur_wilson", "equilibrium"], ["ENVO:00000098"], {"sar": False}),
        ("eco_species_area_power_law", "Species-Area Power Law Curve (S=cAz)", "signaling-arrows", "sage_teal", ["species_area", "biodiversity", "macroecology"], ["PCO:0000001"], {"sar": True}),
        ("eco_near_vs_far_island", "Near vs Far Island Immigration Curves", "signaling-arrows", "terracotta", ["immigration_rate", "isolation", "island_biogeography"], ["ENVO:00000098"], {"sar": False}),
        ("eco_large_vs_small_island", "Large vs Small Island Extinction Curves", "signaling-arrows", "muted_ochre", ["extinction_rate", "island_area", "biogeography"], ["ENVO:00000098"], {"sar": False}),
        ("eco_habitat_fragment_sar", "Habitat Fragmentation Species-Area Loss", "signaling-arrows", "terracotta", ["habitat_fragmentation", "extinction_debt", "sar"], ["PCO:0000001"], {"sar": True}),
        ("eco_reserve_design_sloss", "Conservation Reserve SLOSS Biogeography", "signaling-arrows", "sage_teal", ["sloss", "reserve_design", "conservation"], ["PCO:0000001"], {"sar": False}),
        ("eco_species_turnover_rate", "Island Species Turnover Rate (T*)", "signaling-arrows", "dusty_plum", ["turnover_rate", "equilibrium", "biogeography"], ["ENVO:00000098"], {"sar": False}),
        ("eco_sky_island_biogeog", "Montane Sky Island Biogeography", "signaling-arrows", "slate_blue", ["sky_island", "alpine", "biogeography"], ["ENVO:00000081"], {"sar": False}),
        ("eco_oceanic_archipelago_sar", "Oceanic Archipelago Species-Area Curve", "signaling-arrows", "slate_blue", ["archipelago", "sar", "marine_islands"], ["ENVO:00000098"], {"sar": True}),
        ("eco_rescue_effect_biogeog", "Brown-Kodric-Brown Rescue Effect Curve", "signaling-arrows", "sage_teal", ["rescue_effect", "immigration", "biogeography"], ["ENVO:00000098"], {"sar": False}),
        ("eco_target_area_effect", "Island Target Area Colonization Curve", "signaling-arrows", "muted_ochre", ["target_effect", "colonization", "islands"], ["ENVO:00000098"], {"sar": False}),
        ("eco_coral_patch_reef_sar", "Coral Patch Reef Species-Area Curve", "animals-anatomy", "terracotta", ["patch_reef", "sar", "coral_ecology"], ["ENVO:01000029"], {"sar": True}),
        ("eco_deep_sea_vent_island", "Hydrothermal Vent Island Biogeography", "signaling-arrows", "lab_graphite", ["vent_biogeography", "deep_sea", "islands"], ["ENVO:00000215"], {"sar": False}),
        ("eco_urban_park_island", "Urban Green-Space Island Biogeography", "signaling-arrows", "sage_teal", ["urban_ecology", "habitat_island", "biogeography"], ["PCO:0000001"], {"sar": False}),
        ("eco_microbial_taxa_area", "Microbial Taxa-Area Relationship", "viruses-microbes", "dusty_plum", ["microbial_biogeography", "tar", "sar"], ["PCO:0000001"], {"sar": True}),
        ("eco_lake_island_biogeog", "Freshwater Lake Island Biogeography", "signaling-arrows", "slate_blue", ["limnology", "lake_biogeography", "ecology"], ["ENVO:00000020"], {"sar": False}),
        ("eco_extinction_debt_curve", "Delayed Extinction Debt Relaxation", "signaling-arrows", "terracotta", ["extinction_debt", "relaxation", "conservation"], ["PCO:0000001"], {"sar": False}),
        ("eco_mainland_vs_island_z", "Mainland vs Island SAR Slope Comparison", "signaling-arrows", "muted_ochre", ["z_slope", "species_area", "macroecology"], ["PCO:0000001"], {"sar": True}),
        ("eco_trophic_island_biogeog", "Trophic Island Biogeography Equilibrium", "signaling-arrows", "dusty_plum", ["trophic_biogeography", "food_web", "islands"], ["ENVO:00000098"], {"sar": False}),
        ("eco_general_dynamic_model", "Volcanic Island Ontogeny Biogeography", "signaling-arrows", "lab_graphite", ["island_ontogeny", "biogeography", "evolution"], ["ENVO:00000098"], {"sar": False}),
    ]),
    (render_22_eco_niche_competition, [
        ("eco_niche_partitioning", "Resource Niche Partitioning Curves", "signaling-arrows", "sage_teal", ["niche_partitioning", "coexistence", "ecology"], ["PCO:0000002"], {"overlap": False}),
        ("eco_competitive_exclusion", "Gause Competitive Exclusion Overlap", "signaling-arrows", "terracotta", ["competitive_exclusion", "gause", "competition"], ["PCO:0000002"], {"overlap": True}),
        ("eco_character_displacement", "Ecological Character Displacement", "signaling-arrows", "slate_blue", ["character_displacement", "divergence", "niche"], ["PCO:0000002"], {"overlap": False}),
        ("eco_fundamental_vs_realized", "Fundamental vs Realized Niche Curves", "signaling-arrows", "dusty_plum", ["fundamental_niche", "realized_niche", "hutchinson"], ["PCO:0000002"], {"overlap": True}),
        ("eco_limiting_similarity", "MacArthur-Levins Limiting Similarity", "signaling-arrows", "muted_ochre", ["limiting_similarity", "coexistence", "niche"], ["PCO:0000002"], {"overlap": True}),
        ("eco_thermal_niche_curve", "Thermal Performance Niche Breadth", "signaling-arrows", "terracotta", ["thermal_niche", "ecophysiology", "climate"], ["PCO:0000002"], {"overlap": False}),
        ("eco_specialist_vs_generalist", "Specialist vs Generalist Niche Width", "signaling-arrows", "sage_teal", ["specialist", "generalist", "niche_breadth"], ["PCO:0000002"], {"overlap": True}),
        ("eco_spatial_niche_segreg", "Microhabitat Spatial Niche Segregation", "signaling-arrows", "slate_blue", ["microhabitat", "niche_segregation", "ecology"], ["PCO:0000002"], {"overlap": False}),
        ("eco_temporal_niche_part", "Diel Temporal Niche Partitioning", "signaling-arrows", "dusty_plum", ["temporal_niche", "nocturnal_diurnal", "coexistence"], ["PCO:0000002"], {"overlap": False}),
        ("eco_prey_size_niche_part", "Prey-Size Trophic Niche Partitioning", "signaling-arrows", "muted_ochre", ["trophic_niche", "foraging", "competition"], ["PCO:0000002"], {"overlap": False}),
        ("eco_invasive_niche_overlap", "Invasive Species Niche Displacement", "signaling-arrows", "terracotta", ["invasive_competition", "niche_overlap", "ecology"], ["PCO:0000002"], {"overlap": True}),
        ("eco_niche_conservatism", "Phylogenetic Niche Conservatism", "signaling-arrows", "slate_blue", ["niche_conservatism", "macroecology", "evolution"], ["PCO:0000002"], {"overlap": True}),
        ("eco_niche_expansion_release", "Ecological Release Niche Expansion", "signaling-arrows", "sage_teal", ["ecological_release", "island_ecology", "niche"], ["PCO:0000002"], {"overlap": False}),
        ("eco_r_star_resource_comp", "Tilman R-Star Resource Competition", "signaling-arrows", "lab_graphite", ["tilman_r_star", "resource_competition", "ecology"], ["PCO:0000002"], {"overlap": True}),
        ("eco_microbial_cross_feeding", "Microbial Metabolic Niche Partitioning", "viruses-microbes", "sage_teal", ["metabolic_niche", "cross_feeding", "microbiome"], ["PCO:0000002"], {"overlap": False}),
        ("eco_phytoplankton_light_niche", "Phytoplankton Spectral Light Niches", "viruses-microbes", "slate_blue", ["spectral_niche", "phytoplankton", "marine"], ["ENVO:01000061"], {"overlap": False}),
        ("eco_plant_root_depth_niche", "Plant Rooting-Depth Niche Partitioning", "signaling-arrows", "muted_ochre", ["root_niche", "water_uptake", "plant_ecology"], ["ENVO:00001998"], {"overlap": False}),
        ("eco_coral_depth_zonation", "Reef Depth-Light Niche Zonation", "animals-anatomy", "terracotta", ["depth_zonation", "coral_reef", "niche"], ["ENVO:01000029"], {"overlap": False}),
        ("eco_isotopic_niche_width", "Stable Isotope Trophic Niche Curves", "labware-assays", "dusty_plum", ["stable_isotopes", "delta13c", "trophic_niche"], ["PCO:0000002"], {"overlap": True}),
        ("eco_coexistence_stabilizing", "Chesson Stabilizing Niche Differences", "signaling-arrows", "lab_graphite", ["modern_coexistence", "stabilizing", "ecology"], ["PCO:0000002"], {"overlap": False}),
    ]),
    (render_23_eco_biogeochem_cycle, [
        ("eco_carbon_cycle_global", "Global Biogeochemical Carbon Cycle", "signaling-arrows", "slate_blue", ["carbon_cycle", "biogeochemistry", "climate"], ["ENVO:01000254"], {"sub": "cycle"}),
        ("eco_ocean_biological_pump", "Ocean Biological Carbon Pump", "signaling-arrows", "slate_blue", ["biological_pump", "marine_snow", "carbon_sequestration"], ["ENVO:00000447"], {"sub": "ocean_pump"}),
        ("eco_rhizosphere_mycorrhiza", "Rhizosphere Mycorrhizal Fungal Symbiosis", "viruses-microbes", "sage_teal", ["mycorrhiza", "rhizosphere", "symbiosis"], ["ENVO:00005801"], {"sub": "rhizosphere"}),
        ("eco_nitrogen_cycle", "Biogeochemical Nitrogen Cycle", "signaling-arrows", "sage_teal", ["nitrogen_cycle", "nitrification", "denitrification"], ["GO:0006807"], {"sub": "cycle"}),
        ("eco_nitrogen_fixation_nodule", "Legume Rhizobia Nitrogen Fixation", "viruses-microbes", "muted_ochre", ["nitrogen_fixation", "rhizobia", "root_nodule"], ["GO:0009399"], {"sub": "rhizosphere"}),
        ("eco_phosphorus_cycle", "Sedimentary Phosphorus Cycle", "signaling-arrows", "terracotta", ["phosphorus_cycle", "weathering", "biogeochemistry"], ["ENVO:01000254"], {"sub": "cycle"}),
        ("eco_sulfur_cycle", "Biogeochemical Sulfur Cycle", "signaling-arrows", "muted_ochre", ["sulfur_cycle", "sulfate_reduction", "biogeochemistry"], ["GO:0006790"], {"sub": "cycle"}),
        ("eco_hydrologic_water_cycle", "Hydrologic Water Cycle Fluxes", "signaling-arrows", "slate_blue", ["water_cycle", "evapotranspiration", "hydrology"], ["ENVO:01000254"], {"sub": "cycle"}),
        ("eco_marine_solubility_pump", "Oceanic Carbon Solubility Pump", "signaling-arrows", "sage_teal", ["solubility_pump", "ocean_acidification", "carbon"], ["ENVO:00000447"], {"sub": "ocean_pump"}),
        ("eco_anammox_nitrogen_flux", "Marine Anammox Nitrogen Removal", "viruses-microbes", "dusty_plum", ["anammox", "nitrogen_cycle", "marine_microbes"], ["GO:0006807"], {"sub": "ocean_pump"}),
        ("eco_arbuscular_mycorrhiza", "Arbuscular Mycorrhizal Nutrient Exchange", "viruses-microbes", "sage_teal", ["amf", "phosphorus_uptake", "mycorrhiza"], ["ENVO:00005801"], {"sub": "rhizosphere"}),
        ("eco_ectomycorrhiza_forest", "Forest Ectomycorrhizal Wood-Wide Web", "viruses-microbes", "muted_ochre", ["ectomycorrhiza", "forest_soil", "carbon_transfer"], ["ENVO:00005801"], {"sub": "rhizosphere"}),
        ("eco_iron_fertilization_pump", "Marine Iron-Limited Biological Pump", "signaling-arrows", "terracotta", ["iron_cycle", "hncl", "biological_pump"], ["ENVO:00000447"], {"sub": "ocean_pump"}),
        ("eco_silica_ocean_cycle", "Marine Biogenic Silica Opal Cycle", "signaling-arrows", "lab_graphite", ["silica_cycle", "diatoms", "oceanography"], ["ENVO:00000447"], {"sub": "ocean_pump"}),
        ("eco_methane_wetland_cycle", "Wetland Methanogenesis Carbon Cycle", "viruses-microbes", "dusty_plum", ["methane_cycle", "methanogens", "wetland"], ["ENVO:00000043"], {"sub": "cycle"}),
        ("eco_coastal_upwelling_nutr", "Coastal Upwelling Nutrient Pump", "signaling-arrows", "slate_blue", ["upwelling", "nutrients", "marine_productivity"], ["ENVO:00000447"], {"sub": "ocean_pump"}),
        ("eco_soil_carbon_sequestr", "Root Exudate Soil Carbon Sequestration", "signaling-arrows", "terracotta", ["soil_carbon", "rhizosphere", "sequestration"], ["ENVO:00001998"], {"sub": "rhizosphere"}),
        ("eco_denitrification_flux", "Soil Denitrification Nitrous Oxide Flux", "viruses-microbes", "terracotta", ["denitrification", "nitrogen_cycle", "soil"], ["GO:0019333"], {"sub": "cycle"}),
        ("eco_oxygen_photosynth_cycle", "Atmospheric Oxygen Biogeochemical Cycle", "signaling-arrows", "sage_teal", ["oxygen_cycle", "photosynthesis", "respiration"], ["GO:0015979"], {"sub": "cycle"}),
        ("eco_blue_carbon_seagrass", "Coastal Blue Carbon Sediment Burial", "signaling-arrows", "slate_blue", ["blue_carbon", "seagrass", "carbon_burial"], ["ENVO:00000447"], {"sub": "ocean_pump"}),
    ]),
    (render_24_marine_diatom, [
        ("marine_centric_diatom", "Centric Diatom Radial Silica Frustule", "viruses-microbes", "sage_teal", ["diatom", "centric", "frustule", "phytoplankton"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_pennate_diatom", "Pennate Diatom Bilateral Raphe Frustule", "viruses-microbes", "slate_blue", ["diatom", "pennate", "raphe", "phytoplankton"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_coscinodiscus_diatom", "Coscinodiscus Radial Areolae Diatom", "viruses-microbes", "muted_ochre", ["coscinodiscus", "centric_diatom", "marine"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_navicula_diatom", "Navicula Boat-Shaped Pennate Diatom", "viruses-microbes", "sage_teal", ["navicula", "pennate_diatom", "benthic"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_thalassiosira_diatom", "Thalassiosira Pelagic Centric Diatom", "viruses-microbes", "slate_blue", ["thalassiosira", "marine_plankton", "diatom"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_pinnularia_diatom", "Pinnularia Costate Pennate Diatom", "viruses-microbes", "dusty_plum", ["pinnularia", "freshwater_diatom", "frustule"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_arachnoidiscus_diatom", "Arachnoidiscus Wheel-Spoke Diatom", "viruses-microbes", "terracotta", ["arachnoidiscus", "centric_diatom", "silica"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_pseudo_nitzschia", "Needle-Shaped Pennate Bloom Diatom", "viruses-microbes", "terracotta", ["harmful_algal_bloom", "domoic_acid", "diatom"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_actinoptychus_diatom", "Actinoptychus Sector-Valve Diatom", "viruses-microbes", "lab_graphite", ["actinoptychus", "centric_diatom", "opal"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_phaedactylum_diatom", "Fusiform Model Pennate Diatom", "viruses-microbes", "sage_teal", ["phaeodactylum", "model_diatom", "marine"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_cyclotella_diatom", "Cyclotella Concentric Ring Diatom", "viruses-microbes", "slate_blue", ["cyclotella", "centric_diatom", "limnology"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_cymbella_diatom", "Cymbella Asymmetric Pennate Diatom", "viruses-microbes", "muted_ochre", ["cymbella", "pennate_diatom", "bioindicator"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_stephanodiscus_diatom", "Stephanodiscus Spiny Rim Diatom", "viruses-microbes", "dusty_plum", ["stephanodiscus", "centric_diatom", "eutrophic"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_gomphonema_diatom", "Gomphonema Wedge Pennate Diatom", "viruses-microbes", "lab_graphite", ["gomphonema", "pennate_diatom", "periphyton"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_melosira_diatom", "Melosira Filamentous Centric Diatom", "viruses-microbes", "sage_teal", ["melosira", "centric_diatom", "marine"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_surirella_diatom", "Surirella Winged-Keel Pennate Diatom", "viruses-microbes", "slate_blue", ["surirella", "pennate_diatom", "benthic"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_diatom_silica_pore", "Diatom Nanoporous Biosilica Valve", "viruses-microbes", "muted_ochre", ["biosilica", "nanopores", "diatom"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_ice_alga_diatom", "Sea-Ice Sympagic Pennate Diatom", "viruses-microbes", "slate_blue", ["sea_ice_algae", "polar_marine", "diatom"], ["NCBITaxon:2836"], {"centric": False}),
        ("marine_diatom_bloom_valve", "Spring Upwelling Centric Diatom", "viruses-microbes", "sage_teal", ["spring_bloom", "primary_producer", "diatom"], ["NCBITaxon:2836"], {"centric": True}),
        ("marine_fossil_diatomite", "Fossil Diatomaceous Earth Frustule", "viruses-microbes", "terracotta", ["diatomite", "microfossil", "paleoceanography"], ["NCBITaxon:2836"], {"centric": False}),
    ]),
    (render_25_marine_microplankton, [
        ("marine_coccolithophore", "Coccolithophore Calcified Coccosphere", "viruses-microbes", "slate_blue", ["coccolithophore", "emiliania", "calcite", "plankton"], ["NCBITaxon:2830"], {"sub": "coccolith"}),
        ("marine_dinoflagellate", "Armored Dinoflagellate Theca & Flagella", "viruses-microbes", "terracotta", ["dinoflagellate", "ceratium", "phytoplankton"], ["NCBITaxon:2864"], {"sub": "dino"}),
        ("marine_foraminifera_test", "Chambered Foraminifera Calcareous Test", "viruses-microbes", "muted_ochre", ["foraminifera", "microfossil", "paleoclimate"], ["NCBITaxon:29178"], {"sub": "foram"}),
        ("marine_radiolarian_lattice", "Spiny Siliceous Radiolarian Skeleton", "viruses-microbes", "dusty_plum", ["radiolarian", "polycystina", "silica", "plankton"], ["NCBITaxon:65574"], {"sub": "radio"}),
        ("marine_emiliania_bloom", "Coccolithophore Ocean Bloom Cell", "viruses-microbes", "sage_teal", ["haptophyte", "albedo", "coccolithophore"], ["NCBITaxon:2830"], {"sub": "coccolith"}),
        ("marine_biolum_dinoflag", "Bioluminescent Marine Dinoflagellate", "viruses-microbes", "slate_blue", ["bioluminescence", "dinoflagellate", "marine"], ["NCBITaxon:2864"], {"sub": "dino"}),
        ("marine_globigerina_foram", "Planktonic Globigerina Foraminiferan", "viruses-microbes", "terracotta", ["globigerina", "ooze", "foraminifera"], ["NCBITaxon:29178"], {"sub": "foram"}),
        ("marine_acantharea_radio", "Strontium-Sulfate Acantharean Plankton", "viruses-microbes", "lab_graphite", ["acantharea", "radiolarian", "marine_protist"], ["NCBITaxon:65574"], {"sub": "radio"}),
        ("marine_acidif_coccolith", "Ocean-Acidified Thin Coccolithophore", "viruses-microbes", "terracotta", ["ocean_acidification", "calcification", "coccolith"], ["NCBITaxon:2830"], {"sub": "coccolith"}),
        ("marine_red_tide_dinoflag", "Red Tide Harmful Bloom Dinoflagellate", "viruses-microbes", "terracotta", ["red_tide", "hab", "dinoflagellate"], ["NCBITaxon:2864"], {"sub": "dino"}),
        ("marine_benthic_foram", "Benthic Sediment Foraminifera Test", "viruses-microbes", "sage_teal", ["benthic_foram", "isotope_proxy", "paleobiology"], ["NCBITaxon:29178"], {"sub": "foram"}),
        ("marine_spumellaria_radio", "Spumellarian Concentric Radiolarian", "viruses-microbes", "slate_blue", ["spumellaria", "radiolarian", "opal"], ["NCBITaxon:65574"], {"sub": "radio"}),
        ("marine_gephyrocapsa_cocco", "Gephyrocapsa Bridged Coccolithophore", "viruses-microbes", "dusty_plum", ["gephyrocapsa", "nannofossil", "coccolithophore"], ["NCBITaxon:2830"], {"sub": "coccolith"}),
        ("marine_mixotroph_dino", "Mixotrophic Grazing Dinoflagellate", "viruses-microbes", "sage_teal", ["mixotrophy", "dinoflagellate", "food_web"], ["NCBITaxon:2864"], {"sub": "dino"}),
        ("marine_foram_oxygen_proxy", "Foraminifera Oxygen-18 Climate Proxy", "viruses-microbes", "slate_blue", ["delta18o", "paleothermometry", "foraminifera"], ["NCBITaxon:29178"], {"sub": "foram"}),
        ("marine_nassellaria_radio", "Deep-Sea Siliceous Radiolarian", "viruses-microbes", "muted_ochre", ["radiolarian", "zooplankton", "microfossil"], ["NCBITaxon:65574"], {"sub": "radio"}),
        ("marine_chalk_nannofossil", "Cretaceous Chalk Coccolith Plate", "viruses-microbes", "lab_graphite", ["chalk", "nannofossil", "paleobiology"], ["NCBITaxon:2830"], {"sub": "coccolith"}),
        ("marine_symbiodinium_free", "Free-Living Symbiodinium Dinoflagellate", "viruses-microbes", "muted_ochre", ["symbiodinium", "zooxanthellae", "coral_symbiont"], ["NCBITaxon:2949"], {"sub": "dino"}),
        ("marine_foram_pseudopodia", "Reticulopodial Foraminifera Cell", "viruses-microbes", "dusty_plum", ["foraminifera", "protist", "marine"], ["NCBITaxon:29178"], {"sub": "foram"}),
        ("marine_holoplankton_radio", "Symbiont-Bearing Radiolarian Cell", "viruses-microbes", "sage_teal", ["radiolarian", "photosymbiosis", "pelagic"], ["NCBITaxon:65574"], {"sub": "radio"}),
    ]),
    (render_26_marine_coral_symbiosis, [
        ("marine_coral_polyp_holobiont", "Coral Polyp & Symbiodinium Holobiont", "animals-anatomy", "terracotta", ["coral_polyp", "symbiodinium", "holobiont", "reef"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_thermal_bleach", "Thermal Coral Bleaching Symbiont Loss", "animals-anatomy", "terracotta", ["coral_bleaching", "thermal_stress", "climate_change"], ["ENVO:01000029"], {"bleached": True}),
        ("marine_scleractinian_calice", "Scleractinian Aragonite Calice Polyp", "animals-anatomy", "sage_teal", ["scleractinia", "aragonite", "calcification"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_zooxanthellae_expel", "Heat-Induced Zooxanthellae Expulsion", "animals-anatomy", "muted_ochre", ["zooxanthellae", "bleaching", "ros_stress"], ["ENVO:01000029"], {"bleached": True}),
        ("marine_acropora_polyp", "Branching Acropora Coral Polyp", "animals-anatomy", "dusty_plum", ["acropora", "staghorn_coral", "reef"], ["NCBITaxon:6127"], {"bleached": False}),
        ("marine_porites_polyp", "Massive Porites Coral Polyp", "animals-anatomy", "muted_ochre", ["porites", "reef_builder", "coral"], ["NCBITaxon:104760"], {"bleached": False}),
        ("marine_deep_sea_cold_coral", "Azooxanthellate Deep-Sea Coral Polyp", "animals-anatomy", "slate_blue", ["cold_water_coral", "lophelia", "deep_sea"], ["NCBITaxon:6125"], {"bleached": True}),
        ("marine_coral_nematocyst", "Coral Tentacle Nematocyst Feeding", "animals-anatomy", "sage_teal", ["nematocyst", "cnidocyte", "coral_polyp"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_acidification", "Acidification-Weakened Coral Calice", "animals-anatomy", "lab_graphite", ["ocean_acidification", "aragonite", "coral"], ["ENVO:01000029"], {"bleached": True}),
        ("marine_coral_nutrient_swap", "Coral-Algal Photosynthate Exchange", "animals-anatomy", "sage_teal", ["photosymbiosis", "mutualism", "coral_reef"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_spawning_polyp", "Broadcast-Spawning Coral Polyp", "animals-anatomy", "terracotta", ["coral_spawning", "reproduction", "reef"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_microbiome", "Coral Mucus Microbiome Holobiont", "animals-anatomy", "slate_blue", ["coral_microbiome", "holobiont", "mucus"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_heat_tolerant", "Thermotolerant Clade-D Coral Holobiont", "animals-anatomy", "muted_ochre", ["durusdinium", "thermal_tolerance", "coral"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_bleached_skeleton", "Post-Bleaching Bare Coral Skeleton", "animals-anatomy", "lab_graphite", ["bleaching_mortality", "reef_decline", "coral"], ["ENVO:01000029"], {"bleached": True}),
        ("marine_octocoral_polyp", "Eight-Tentacle Octocoral Soft Polyp", "animals-anatomy", "dusty_plum", ["octocorallia", "gorgonian", "soft_coral"], ["NCBITaxon:47473"], {"bleached": False}),
        ("marine_sea_anemone_polyp", "Benthic Sea Anemone Symbiotic Polyp", "animals-anatomy", "terracotta", ["actiniaria", "sea_anemone", "cnidaria"], ["NCBITaxon:6103"], {"bleached": False}),
        ("marine_coral_recruitment", "Recruited Juvenile Coral Primary Polyp", "animals-anatomy", "sage_teal", ["coral_recruitment", "planula", "reef_restoration"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_fluorescence", "GFP-Fluorescent Reef Coral Polyp", "animals-anatomy", "sage_teal", ["coral_gfp", "photoprotection", "reef"], ["NCBITaxon:6125"], {"bleached": False}),
        ("marine_coral_disease_lesion", "Tissue-Loss Stressed Coral Polyp", "animals-anatomy", "terracotta", ["coral_disease", "reef_health", "marine"], ["ENVO:01000029"], {"bleached": True}),
        ("marine_mesophotic_coral", "Mesophotic Twilight-Zone Coral Polyp", "animals-anatomy", "slate_blue", ["mesophotic_reef", "low_light", "coral"], ["NCBITaxon:6125"], {"bleached": False}),
    ]),
    (render_27_marine_cnidarian_jelly, [
        ("marine_jellyfish_medusa", "Scyphozoan Jellyfish Medusa Bell", "animals-anatomy", "slate_blue", ["jellyfish", "medusa", "scyphozoa", "cnidaria"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_scyphistoma_polyp", "Benthic Strobilating Scyphistoma Polyp", "animals-anatomy", "sage_teal", ["scyphistoma", "strobilation", "cnidaria"], ["NCBITaxon:6142"], {"polyp": True}),
        ("marine_aurelia_moon_jelly", "Moon Jellyfish Four-Gonad Medusa", "animals-anatomy", "dusty_plum", ["aurelia", "moon_jelly", "pelagic"], ["NCBITaxon:6145"], {"polyp": False}),
        ("marine_chrysaora_sea_nettle", "Sea Nettle Trailing-Tentacle Medusa", "animals-anatomy", "terracotta", ["chrysaora", "sea_nettle", "jellyfish"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_box_jellyfish_cubo", "Cubozoan Box Jellyfish Medusa", "animals-anatomy", "muted_ochre", ["cubozoa", "box_jellyfish", "venom"], ["NCBITaxon:6137"], {"polyp": False}),
        ("marine_hydroid_polyp_stage", "Hydrozoan Benthic Polyp Stage", "animals-anatomy", "slate_blue", ["hydrozoa", "polyp", "alternation_of_generations"], ["NCBITaxon:6074"], {"polyp": True}),
        ("marine_immortal_turritopsis", "Transdifferentiating Hydrozoan Medusa", "animals-anatomy", "sage_teal", ["turritopsis", "regeneration", "medusa"], ["NCBITaxon:6074"], {"polyp": False}),
        ("marine_deep_sea_coronate", "Bathypelagic Crown Jellyfish Medusa", "animals-anatomy", "terracotta", ["coronatae", "deep_sea", "bioluminescence"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_jellyfish_bloom", "Eutrophic Pelagic Jellyfish Bloom", "animals-anatomy", "dusty_plum", ["jellyfish_bloom", "pelagic_ecology", "cnidaria"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_ephyra_strobilation", "Polyp-to-Ephyra Strobilation Stack", "animals-anatomy", "terracotta", ["ephyra", "strobilation", "life_cycle"], ["NCBITaxon:6142"], {"polyp": True}),
        ("marine_rhizostome_medusa", "Rhizostome Oral-Arm Jellyfish", "animals-anatomy", "muted_ochre", ["rhizostomeae", "jellyfish", "marine"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_upside_down_cassiopea", "Symbiotic Upside-Down Jellyfish", "animals-anatomy", "sage_teal", ["cassiopea", "mangrove", "photosymbiosis"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_pelagia_noctiluca", "Bioluminescent Pelagic Mauve Stinger", "animals-anatomy", "dusty_plum", ["pelagia", "bioluminescent", "medusa"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_hydra_freshwater", "Freshwater Hydra Budding Polyp", "animals-anatomy", "sage_teal", ["hydra", "regeneration", "freshwater"], ["NCBITaxon:6085"], {"polyp": True}),
        ("marine_aequorea_gfp_jelly", "Bioluminescent Crystal Jellyfish", "animals-anatomy", "slate_blue", ["aequorea", "gfp", "hydrozoa"], ["NCBITaxon:6100"], {"polyp": False}),
        ("marine_ctenophore_comb_like", "Gelatinous Pelagic Zooplankton Bell", "animals-anatomy", "lab_graphite", ["gelatinous_plankton", "pelagic", "marine"], ["NCBITaxon:6073"], {"polyp": False}),
        ("marine_nomura_giant_jelly", "Giant Pelagic Scyphozoan Medusa", "animals-anatomy", "terracotta", ["giant_jellyfish", "pelagic", "scyphozoa"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_colonial_obelia_polyp", "Obelia Marine Hydroid Polyp", "animals-anatomy", "muted_ochre", ["obelia", "hydrozoa", "benthic"], ["NCBITaxon:6074"], {"polyp": True}),
        ("marine_arctic_lions_mane", "Cold-Water Trailing-Tentacle Medusa", "animals-anatomy", "terracotta", ["cyanea", "arctic_marine", "jellyfish"], ["NCBITaxon:6142"], {"polyp": False}),
        ("marine_medusa_jet_propuls", "Medusa Bell Jet-Propulsion Vortex", "animals-anatomy", "slate_blue", ["jet_propulsion", "biomechanics", "jellyfish"], ["NCBITaxon:6142"], {"polyp": False}),
    ]),
    (render_28_marine_cephalopod, [
        ("marine_pelagic_squid", "Pelagic Decapod Squid (10-Limb)", "animals-anatomy", "slate_blue", ["squid", "cephalopod", "teuthida", "marine"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_benthic_octopus", "Benthic Eight-Arm Octopus", "animals-anatomy", "terracotta", ["octopus", "cephalopod", "octopoda", "marine"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_loligo_axon_squid", "Longfin Squid Giant-Axon Model", "animals-anatomy", "dusty_plum", ["loligo", "giant_axon", "neurobiology"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_camouflage_octopus", "Chromatophore Camouflage Octopus", "animals-anatomy", "sage_teal", ["chromatophore", "camouflage", "octopus"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_bobtail_squid_vibrio", "Hawaiian Bobtail Symbiotic Squid", "animals-anatomy", "muted_ochre", ["euprymna", "bioluminescence", "symbiosis"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_blue_ringed_octopus", "Venomous Reef Octopod Cephalopod", "animals-anatomy", "muted_ochre", ["tetrodotoxin", "reef_octopus", "marine"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_giant_deep_squid", "Bathypelagic Giant Architeuthis Squid", "animals-anatomy", "terracotta", ["giant_squid", "deep_sea", "cephalopod"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_dumbo_deep_octopus", "Deep-Sea Cirrate Benthic Octopus", "animals-anatomy", "slate_blue", ["deep_sea_octopus", "abyssal", "cephalopod"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_humboldt_squid", "Upwelling Pelagic Humboldt Squid", "animals-anatomy", "terracotta", ["dosidicus", "pelagic_predator", "squid"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_mimic_octopus", "Behavioral Mimicry Benthic Octopus", "animals-anatomy", "dusty_plum", ["mimicry", "behavior", "octopus"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_glass_squid_pelagic", "Mesopelagic Transparent Glass Squid", "animals-anatomy", "lab_graphite", ["cranchiidae", "mesopelagic", "squid"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_octopus_intelligence", "Cephalopod Distributed Nervous Octopus", "animals-anatomy", "sage_teal", ["neurobiology", "cognition", "octopus"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_firefly_squid", "Photophore Bioluminescent Squid", "animals-anatomy", "slate_blue", ["photophore", "bioluminescence", "squid"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_octopus_brooding", "Deep-Sea Thermal Vent Brooding Octopus", "animals-anatomy", "muted_ochre", ["brooding", "life_history", "octopus"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_cuttlefish_sepia", "Coastal Sepioid Cuttlefish Cephalopod", "animals-anatomy", "sage_teal", ["cuttlefish", "sepia", "cephalopod"], ["NCBITaxon:6610"], {"squid": True}),
        ("marine_argonaut_pelagic_oct", "Pelagic Paper-Nautilus Octopod", "animals-anatomy", "slate_blue", ["argonauta", "pelagic_octopus", "marine"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_vampire_squid", "Oxygen-Minimum-Zone Detritivore Squid", "animals-anatomy", "dusty_plum", ["vampyroteuthis", "omz", "deep_sea"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_giant_pacific_oct", "Cold-Water Giant Pacific Octopus", "animals-anatomy", "terracotta", ["enteroctopus", "kelp_forest", "octopus"], ["NCBITaxon:6643"], {"squid": False}),
        ("marine_squid_jet_siphon", "Squid Mantle-Siphon Jet Propulsion", "animals-anatomy", "lab_graphite", ["jet_propulsion", "biomechanics", "squid"], ["NCBITaxon:6618"], {"squid": True}),
        ("marine_octopus_rna_editing", "Cephalopod Neural RNA-Editing Octopus", "animals-anatomy", "dusty_plum", ["rna_editing", "cephalopod_genomics", "octopus"], ["NCBITaxon:6643"], {"squid": False}),
    ]),
    (render_29_marine_nautilus_spiral, [
        ("marine_nautilus_log_spiral", "Chambered Nautilus Logarithmic Spiral", "animals-anatomy", "muted_ochre", ["nautilus", "logarithmic_spiral", "cephalopod"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_siphuncle", "Nautilus Buoyancy Siphuncle Chambers", "animals-anatomy", "slate_blue", ["siphuncle", "buoyancy", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_septa_geom", "Equiangular Growth Septa Cross-Section", "animals-anatomy", "terracotta", ["equiangular_spiral", "morphogenesis", "mollusk"], ["NCBITaxon:34572"], {}),
        ("marine_living_fossil_naut", "Living Fossil Nautiloid Cephalopod", "animals-anatomy", "sage_teal", ["living_fossil", "stasis", "paleobiology"], ["NCBITaxon:34572"], {}),
        ("marine_allonautilus_shell", "Allonautilus Umbilicate Spiral Shell", "animals-anatomy", "dusty_plum", ["allonautilus", "nautilidae", "marine"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_pinhole_eye", "Nautilus Pinhole-Camera Eye Anatomy", "animals-anatomy", "lab_graphite", ["pinhole_eye", "eye_evolution", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_spirula_internal", "Mesopelagic Spirula Coiled Shell", "animals-anatomy", "slate_blue", ["spirula", "ramshorn_squid", "buoyancy"], ["NCBITaxon:6605"], {}),
        ("marine_gastropod_log_spiral", "Marine Gastropod Coiled Shell Geometry", "animals-anatomy", "muted_ochre", ["gastropod", "raup_morphospace", "spiral"], ["NCBITaxon:6448"], {}),
        ("marine_nautilus_cameral_gas", "Osmotic Cameral Liquid-Gas Chamber", "animals-anatomy", "sage_teal", ["cameral_fluid", "osmosis", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_deep_fore_reef_naut", "Deep Fore-Reef Slope Nautilus", "animals-anatomy", "slate_blue", ["fore_reef", "bathyal", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_aragonite", "Nacreous Aragonite Shell Microstructure", "animals-anatomy", "terracotta", ["nacre", "biomineralization", "aragonite"], ["NCBITaxon:34572"], {}),
        ("marine_raup_coiling_model", "Raup Theoretical Shell Coiling Morphospace", "signaling-arrows", "dusty_plum", ["raup_cube", "theoretical_morphology", "paleobiology"], ["EDAM:topic_3299"], {}),
        ("marine_nautilus_cirri_feed", "Nautilus Chemosensory Cirri Tentacles", "animals-anatomy", "muted_ochre", ["cirri", "scavenger", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_paleozoic_nautiloid", "Paleozoic Coiled Nautiloid Shell", "animals-anatomy", "lab_graphite", ["nautiloidea", "paleozoic", "fossil"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_implosion", "Hydrostatic Shell Implosion Depth", "animals-anatomy", "slate_blue", ["hydrostatic_pressure", "biomechanics", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_isotope_gr", "Nautilus Septal Growth Isotope Bands", "animals-anatomy", "sage_teal", ["sclerochronology", "isotopes", "nautilus"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_hood_oper", "Nautilus Protective Leathery Hood", "animals-anatomy", "terracotta", ["defense", "nautilus", "cephalopod"], ["NCBITaxon:34572"], {}),
        ("marine_fibonacci_shell_bio", "Logarithmic Self-Similar Bio-Spiral", "signaling-arrows", "muted_ochre", ["self_similarity", "allometry", "morphogenesis"], ["EDAM:topic_3299"], {}),
        ("marine_nautilus_conservation", "CITES-Protected Indo-Pacific Nautilus", "animals-anatomy", "dusty_plum", ["marine_conservation", "nautilus", "overharvest"], ["NCBITaxon:34572"], {}),
        ("marine_nautilus_vertical_mig", "Diel Vertical Migration Nautilus", "animals-anatomy", "slate_blue", ["vertical_migration", "pelagic", "nautilus"], ["NCBITaxon:34572"], {}),
    ]),
    (render_30_marine_echinoderm, [
        ("marine_sea_star_pentaradial", "Pentaradial Sea Star (Asteroidea)", "animals-anatomy", "terracotta", ["sea_star", "pentaradial", "echinoderm"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_sea_urchin_test", "Pentamerous Sea Urchin Test & Spines", "animals-anatomy", "dusty_plum", ["sea_urchin", "echinoidea", "pentaradial"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_pisaster_keystone", "Ochre Sea Star Intertidal Keystone", "animals-anatomy", "muted_ochre", ["pisaster", "keystone_predator", "intertidal"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_purple_urchin_kelp", "Purple Sea Urchin Kelp Grazer", "animals-anatomy", "dusty_plum", ["strongylocentrotus", "urchin_barren", "kelp"], ["NCBITaxon:7668"], {"urchin": True}),
        ("marine_crown_of_thorns", "Crown-of-Thorns Coral-Eating Star", "animals-anatomy", "terracotta", ["acanthaster", "coral_predator", "reef"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_diadema_long_spine", "Long-Spined Reef Herbivore Urchin", "animals-anatomy", "lab_graphite", ["diadema", "reef_grazer", "echinoderm"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_sea_star_regen", "Autotomy & Arm-Regenerating Sea Star", "animals-anatomy", "sage_teal", ["regeneration", "autotomy", "asteroidea"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_urchin_dev_model", "Sea Urchin Developmental Biology Model", "animals-anatomy", "slate_blue", ["strongylocentrotus", "deuterostome", "embryology"], ["NCBITaxon:7668"], {"urchin": True}),
        ("marine_brittle_star_ophiur", "Pentaradial Brittle Star (Ophiuroidea)", "animals-anatomy", "muted_ochre", ["ophiuroidea", "brittle_star", "benthic"], ["NCBITaxon:7618"], {"urchin": False}),
        ("marine_sand_dollar_test", "Flattened Sand Dollar Petaloid Test", "animals-anatomy", "sage_teal", ["clypeasteroida", "sand_dollar", "echinoderm"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_sunflower_sea_star", "Multi-Arm Predatory Sunflower Star", "animals-anatomy", "terracotta", ["pycnopodia", "kelp_forest", "sea_star"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_aristotles_lantern", "Sea Urchin Grazing Lantern Pentamery", "animals-anatomy", "muted_ochre", ["aristotles_lantern", "grazing", "urchin"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_water_vascular_star", "Water Vascular System Madreporite Star", "animals-anatomy", "slate_blue", ["water_vascular", "tube_feet", "echinoderm"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_pencil_urchin_reef", "Thick-Spined Reef Pencil Urchin", "animals-anatomy", "terracotta", ["cidaroida", "pencil_urchin", "marine"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_bat_star_intertidal", "Webbed Intertidal Bat Star", "animals-anatomy", "sage_teal", ["patiria", "intertidal", "asteroidea"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_heart_urchin_burrow", "Burrowing Bioturbator Heart Urchin", "animals-anatomy", "lab_graphite", ["spatangoida", "bioturbation", "sediment"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_arctic_blood_star", "Cold-Water Boreal Sea Star", "animals-anatomy", "terracotta", ["henricia", "subtidal", "echinoderm"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_urchin_acidification", "Ocean Acidification Urchin Calcification", "animals-anatomy", "slate_blue", ["calcification", "ocean_acidification", "urchin"], ["NCBITaxon:7625"], {"urchin": True}),
        ("marine_cushion_sea_star", "Pentagonal Reef Cushion Star", "animals-anatomy", "muted_ochre", ["culcita", "coral_reef", "asteroidea"], ["NCBITaxon:7588"], {"urchin": False}),
        ("marine_deep_sea_echinoid", "Abyssal Benthic Sea Urchin", "animals-anatomy", "dusty_plum", ["abyssal", "echinoidea", "deep_sea"], ["NCBITaxon:7625"], {"urchin": True}),
    ]),
    (render_31_marine_bivalve_copepod, [
        ("marine_scallop_bivalve", "Ribbed Pectinid Scallop Bivalve Shell", "animals-anatomy", "muted_ochre", ["bivalve", "scallop", "mollusk", "marine"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_calanus_copepod", "Pelagic Calanoid Copepod Zooplankton", "animals-anatomy", "slate_blue", ["copepod", "calanus", "zooplankton", "marine"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_oyster_reef_bivalve", "Reef-Building Filter-Feeder Bivalve", "animals-anatomy", "lab_graphite", ["oyster", "filter_feeder", "estuary"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_cyclopoid_copepod", "Egg-Sac Brooding Cyclopoid Copepod", "animals-anatomy", "sage_teal", ["cyclopoida", "copepod", "freshwater"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_giant_clam_tridacna", "Photosymbiotic Giant Clam Bivalve", "animals-anatomy", "sage_teal", ["tridacna", "coral_reef", "symbiosis"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_copepod_vertical_mig", "Diel Vertically Migrating Copepod", "animals-anatomy", "dusty_plum", ["dvm", "biological_pump", "copepod"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_mussel_byssus_shell", "Intertidal Mussel Bed Bivalve", "animals-anatomy", "slate_blue", ["mytilus", "intertidal", "bivalve"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_arctic_lipid_copepod", "Lipid-Rich Polar Calanus Copepod", "animals-anatomy", "muted_ochre", ["arctic_web", "wax_esters", "copepod"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_vent_bathymodiolus", "Chemosynthetic Hydrothermal Vent Mussel", "animals-anatomy", "terracotta", ["bathymodiolus", "chemosynthesis", "vent"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_harpacticoid_copepod", "Benthic Meiofaunal Copepod", "animals-anatomy", "terracotta", ["harpacticoida", "meiofauna", "sediment"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_arctica_longevity", "Centenarian Ocean Quahog Bivalve", "animals-anatomy", "dusty_plum", ["arctica_islandica", "sclerochronology", "bivalve"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_copepod_escape_jump", "Hydrodynamic Escape-Jump Copepod", "animals-anatomy", "slate_blue", ["biomechanics", "mechanoreception", "copepod"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_cockle_radial_ribs", "Cardiid Radial-Ribbed Cockle Shell", "animals-anatomy", "terracotta", ["cardiidae", "bivalve", "coastal"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_parasitic_sea_louse", "Ectoparasitic Marine Copepod", "animals-anatomy", "lab_graphite", ["sea_louse", "parasite", "aquaculture"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_freshwater_unionid", "Endangered Freshwater Mussel Bivalve", "animals-anatomy", "sage_teal", ["unionidae", "freshwater_conservation", "bivalve"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_biolum_copepod", "Bioluminescent Mesopelagic Copepod", "animals-anatomy", "sage_teal", ["bioluminescence", "mesopelagic", "copepod"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_bivalve_calcif_loss", "Acidification-Stressed Bivalve Larva", "animals-anatomy", "slate_blue", ["ocean_acidification", "shellfish", "bivalve"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_copepod_nauplius", "Pelagic Copepod Grazing Crustacean", "animals-anatomy", "muted_ochre", ["zooplankton", "grazing", "copepod"], ["NCBITaxon:6830"], {"copepod": True}),
        ("marine_pearl_oyster_nacre", "Nacre-Secreting Pteriid Bivalve", "animals-anatomy", "dusty_plum", ["nacre", "biomineralization", "bivalve"], ["NCBITaxon:6544"], {"copepod": False}),
        ("marine_microplastic_copepod", "Microplastic-Ingesting Zooplankton", "animals-anatomy", "terracotta", ["microplastics", "ecotoxicology", "copepod"], ["NCBITaxon:6830"], {"copepod": True}),
    ]),
    (render_32_marine_kelp_ecosystem, [
        ("marine_giant_kelp_forest", "Giant Kelp Forest (Macrocystis) Fronds", "animals-anatomy", "sage_teal", ["kelp_forest", "macrocystis", "pneumatocyst"], ["ENVO:01000053"], {}),
        ("marine_bull_kelp_nereocystis", "Bull Kelp Canopy Pneumatocyst", "animals-anatomy", "muted_ochre", ["bull_kelp", "brown_algae", "coastal"], ["ENVO:01000053"], {}),
        ("marine_kelp_holdfast_reef", "Kelp Holdfast Benthic Reef Habitat", "animals-anatomy", "slate_blue", ["holdfast", "benthic_habitat", "kelp"], ["ENVO:01000053"], {}),
        ("marine_sargassum_pelagic", "Pelagic Sargassum Floating Macroalgae", "animals-anatomy", "muted_ochre", ["sargassum", "pelagic_mat", "brown_algae"], ["NCBITaxon:2870"], {}),
        ("marine_laminaria_subtidal", "Subtidal Laminaria Kelp Bed", "animals-anatomy", "sage_teal", ["laminaria", "cold_temperate", "kelp"], ["ENVO:01000053"], {}),
        ("marine_seagrass_meadow", "Coastal Zostera Seagrass Meadow", "animals-anatomy", "sage_teal", ["seagrass", "blue_carbon", "estuary"], ["ENVO:01000051"], {}),
        ("marine_kelp_carbon_export", "Kelp Detritus Deep-Sea Carbon Export", "signaling-arrows", "slate_blue", ["blue_carbon", "kelp_export", "biogeochemistry"], ["ENVO:01000053"], {}),
        ("marine_kelp_wave_damping", "Coastal Kelp Wave-Energy Attenuation", "signaling-arrows", "slate_blue", ["coastal_protection", "kelp_forest", "ecology"], ["ENVO:01000053"], {}),
        ("marine_kelp_nursery_habitat", "Juvenile Fish Kelp Canopy Nursery", "animals-anatomy", "sage_teal", ["nursery_habitat", "kelp_forest", "fisheries"], ["ENVO:01000053"], {}),
        ("marine_warm_water_kelp_loss", "Marine Heatwave Kelp Canopy Decline", "animals-anatomy", "terracotta", ["marine_heatwave", "kelp_loss", "climate"], ["ENVO:01000053"], {}),
        ("marine_mangrove_prop_roots", "Estuarine Mangrove Submerged Roots", "animals-anatomy", "muted_ochre", ["mangrove", "estuary", "coastal_ecology"], ["ENVO:01000181"], {}),
        ("marine_red_algae_coralline", "Subtidal Red Macroalgae Fronds", "animals-anatomy", "terracotta", ["rhodophyta", "red_algae", "reef"], ["NCBITaxon:2763"], {}),
        ("marine_ulva_green_tide", "Eutrophic Coastal Green Macroalgae", "animals-anatomy", "sage_teal", ["ulva", "green_tide", "eutrophication"], ["NCBITaxon:3119"], {}),
        ("marine_fucus_intertidal", "Intertidal Bladderwrack Rockweed", "animals-anatomy", "muted_ochre", ["fucus", "intertidal", "pneumatocyst"], ["NCBITaxon:2870"], {}),
        ("marine_kelp_aquaculture", "Restorative Seaweed Kelp Aquaculture", "labware-assays", "sage_teal", ["seaweed_farming", "aquaculture", "carbon"], ["ENVO:01000053"], {}),
        ("marine_kelp_grazing_edge", "Urchin-Barren Kelp Forest Boundary", "animals-anatomy", "dusty_plum", ["urchin_barren", "regime_shift", "kelp"], ["ENVO:01000053"], {}),
        ("marine_posidonia_meadow", "Mediterranean Posidonia Seagrass Bed", "animals-anatomy", "sage_teal", ["posidonia", "seagrass", "carbon_sink"], ["ENVO:01000051"], {}),
        ("marine_kelp_epiphyte_zone", "Kelp Blade Bryozoan Epiphyte Zone", "animals-anatomy", "lab_graphite", ["epiphyte", "kelp_ecology", "marine"], ["ENVO:01000053"], {}),
        ("marine_salt_marsh_cordgrass", "Intertidal Salt Marsh Cordgrass", "animals-anatomy", "muted_ochre", ["salt_marsh", "spartina", "blue_carbon"], ["ENVO:00000054"], {}),
        ("marine_kelp_sporangia_sorus", "Kelp Alternation-of-Generations Frond", "animals-anatomy", "slate_blue", ["sporophyte", "kelp_life_cycle", "phycology"], ["ENVO:01000053"], {}),
    ]),
    (render_33_marine_hydrothermal_vent, [
        ("marine_black_smoker_vent", "Hydrothermal Black Smoker Vent & Riftia", "animals-anatomy", "lab_graphite", ["hydrothermal_vent", "black_smoker", "riftia", "deep_sea"], ["ENVO:00000215"], {}),
        ("marine_riftia_tube_worms", "Riftia Giant Tube Worm Chemosynthesis", "animals-anatomy", "terracotta", ["riftia_pachyptila", "trophosome", "chemosynthesis"], ["NCBITaxon:6426"], {}),
        ("marine_white_smoker_vent", "Alkaline White Smoker Hydrothermal Chimney", "signaling-arrows", "slate_blue", ["white_smoker", "serpentinization", "vent"], ["ENVO:00000215"], {}),
        ("marine_lost_city_alkaline", "Serpentinite Alkaline Vent Origin of Life", "signaling-arrows", "sage_teal", ["alkaline_vent", "abiogenesis", "deep_sea"], ["ENVO:00000215"], {}),
        ("marine_sulfide_plume_vent", "Hydrogen Sulfide Chemosynthetic Plume", "signaling-arrows", "muted_ochre", ["h2s", "chemoautotrophy", "hydrothermal"], ["ENVO:00000215"], {}),
        ("marine_vent_microbial_mat", "Sulfur-Oxidizing Vent Bacterial Mat", "viruses-microbes", "sage_teal", ["beggiatoa", "chemosynthesis", "deep_sea"], ["ENVO:00000215"], {}),
        ("marine_cold_seep_methane", "Deep-Sea Methane Cold Seep Tube Worms", "animals-anatomy", "dusty_plum", ["cold_seep", "lamellibrachia", "methane"], ["ENVO:00000215"], {}),
        ("marine_mid_ocean_ridge_vent", "Mid-Ocean Ridge Spreading Vent Field", "signaling-arrows", "lab_graphite", ["mid_ocean_ridge", "tectonics", "hydrothermal"], ["ENVO:00000215"], {}),
        ("marine_vent_shrimp_swarm", "Deep-Sea Vent Ecosystem Chimney", "animals-anatomy", "terracotta", ["rimicaris", "vent_fauna", "deep_sea"], ["ENVO:00000215"], {}),
        ("marine_whale_fall_sulfophilic", "Abyssal Whale-Fall Sulfophilic Stage", "animals-anatomy", "slate_blue", ["whale_fall", "chemosynthesis", "abyssal"], ["ENVO:00000215"], {}),
        ("marine_hyperthermophile_vent", "Hyperthermophilic Archaeal Vent Wall", "viruses-microbes", "terracotta", ["hyperthermophile", "archaea", "vent"], ["NCBITaxon:2157"], {}),
        ("marine_vent_iron_sulfide", "Polymetal Sulfide Chimney Precipitation", "signaling-arrows", "muted_ochre", ["iron_sulfide", "mineral_plume", "hydrothermal"], ["ENVO:00000215"], {}),
        ("marine_vent_yeti_crab_zone", "Vent Margin Epibiont Grazing Zone", "animals-anatomy", "lab_graphite", ["kiwa", "vent_ecology", "deep_sea"], ["ENVO:00000215"], {}),
        ("marine_pompeii_worm_chimney", "Thermotolerant Chimney Tube Worm", "animals-anatomy", "terracotta", ["alvinella", "thermophile", "hydrothermal"], ["ENVO:00000215"], {}),
        ("marine_vent_plume_iron_flux", "Hydrothermal Iron Fertilization Plume", "signaling-arrows", "slate_blue", ["hydrothermal_iron", "ocean_biogeochemistry", "vent"], ["ENVO:00000215"], {}),
        ("marine_back_arc_basin_vent", "Back-Arc Basin Deep Hydrothermal Vent", "signaling-arrows", "dusty_plum", ["back_arc_vent", "deep_sea", "geobiology"], ["ENVO:00000215"], {}),
        ("marine_vent_endemic_fauna", "Endemic Hydrothermal Vent Community", "animals-anatomy", "sage_teal", ["vent_endemism", "deep_sea", "biogeography"], ["ENVO:00000215"], {}),
        ("marine_vent_larval_plume", "Vent Plume Larval Dispersal Buoyancy", "signaling-arrows", "slate_blue", ["larval_dispersal", "hydrothermal_plume", "marine"], ["ENVO:00000215"], {}),
        ("marine_abyssal_mining_impact", "Deep-Sea Vent Conservation Impact", "signaling-arrows", "terracotta", ["deep_sea_conservation", "vent_protection", "ecology"], ["ENVO:00000215"], {}),
        ("marine_archean_vent_fossil", "Archean Hydrothermal Vent Biosignature", "viruses-microbes", "muted_ochre", ["astrobiology", "early_life", "hydrothermal"], ["ENVO:00000215"], {}),
    ]),
    (render_34_terr_canopy_soil, [
        ("terr_forest_canopy_strata", "Tropical Forest Vertical Canopy Strata", "signaling-arrows", "sage_teal", ["canopy_strata", "rainforest", "emergent", "understory"], ["ENVO:01000228"], {"soil": False}),
        ("terr_soil_horizon_profile", "Soil Horizon Cross-Section (O-A-B-C-R)", "signaling-arrows", "muted_ochre", ["soil_horizon", "pedology", "humus", "bedrock"], ["ENVO:00001998"], {"soil": True}),
        ("terr_temperate_deciduous", "Temperate Deciduous Forest Strata", "signaling-arrows", "muted_ochre", ["temperate_forest", "stratification", "ecology"], ["ENVO:01000220"], {"soil": False}),
        ("terr_mollisol_prairie_soil", "Grassland Mollisol Carbon-Rich Soil", "signaling-arrows", "terracotta", ["mollisol", "topsoil", "carbon_storage"], ["ENVO:00001998"], {"soil": True}),
        ("terr_boreal_taiga_canopy", "Boreal Coniferous Taiga Forest Strata", "signaling-arrows", "slate_blue", ["boreal_forest", "taiga", "canopy"], ["ENVO:01000250"], {"soil": False}),
        ("terr_podzol_forest_soil", "Leached Boreal Podzol Soil Horizon", "signaling-arrows", "lab_graphite", ["podzol", "eluviation", "soil_science"], ["ENVO:00001998"], {"soil": True}),
        ("terr_light_attenuation_can", "Canopy Beer-Lambert Light Attenuation", "signaling-arrows", "sage_teal", ["light_gradient", "lai", "forest_ecology"], ["ENVO:00000111"], {"soil": False}),
        ("terr_permafrost_active_lay", "Arctic Permafrost Active Layer Soil", "signaling-arrows", "slate_blue", ["permafrost", "tundra_soil", "climate"], ["ENVO:00000134"], {"soil": True}),
        ("terr_cloud_forest_epiphyte", "Montane Cloud Forest Epiphyte Strata", "signaling-arrows", "dusty_plum", ["cloud_forest", "epiphytes", "canopy"], ["ENVO:01000228"], {"soil": False}),
        ("terr_oxisol_tropical_soil", "Weathered Tropical Oxisol Soil Profile", "signaling-arrows", "terracotta", ["oxisol", "laterite", "tropical_soil"], ["ENVO:00001998"], {"soil": True}),
        ("terr_gap_dynamics_forest", "Forest Treefall Gap Succession Strata", "signaling-arrows", "sage_teal", ["gap_dynamics", "succession", "forest"], ["ENVO:00000111"], {"soil": False}),
        ("terr_peatland_histosol", "Carbon-Dense Peatland Histosol Profile", "signaling-arrows", "dusty_plum", ["peatland", "histosol", "carbon_sink"], ["ENVO:00000044"], {"soil": True}),
        ("terr_savanna_woodland_str", "Savanna Open-Canopy Grass-Tree Strata", "signaling-arrows", "muted_ochre", ["savanna", "woodland", "biome"], ["ENVO:00000106"], {"soil": False}),
        ("terr_bioturbation_earthworm", "Earthworm Bioturbation Soil Horizons", "animals-anatomy", "sage_teal", ["bioturbation", "soil_fauna", "pedology"], ["ENVO:00001998"], {"soil": True}),
        ("terr_old_growth_complexity", "Old-Growth Multi-Age Forest Structure", "signaling-arrows", "sage_teal", ["old_growth", "biodiversity", "forestry"], ["ENVO:00000111"], {"soil": False}),
        ("terr_rhizosphere_root_zone", "Deep-Rooting Soil Water Profile", "signaling-arrows", "muted_ochre", ["root_zone", "vadose_zone", "hydrology"], ["ENVO:00001998"], {"soil": True}),
        ("terr_edge_effect_microclim", "Forest Edge-Effect Microclimate Strata", "signaling-arrows", "terracotta", ["edge_effect", "fragmentation", "forest"], ["ENVO:00000111"], {"soil": False}),
        ("terr_desert_aridisol_calic", "Arid Desert Caliche Soil Horizon", "signaling-arrows", "muted_ochre", ["aridisol", "caliche", "desert_ecology"], ["ENVO:00001998"], {"soil": True}),
        ("terr_riparian_buffer_can", "Riparian Buffer Zone Forest Strata", "signaling-arrows", "slate_blue", ["riparian_zone", "watershed", "ecology"], ["ENVO:00000111"], {"soil": False}),
        ("terr_biochar_soil_amend", "Regenerative Organic Topsoil Horizon", "signaling-arrows", "lab_graphite", ["soil_health", "organic_matter", "agroecology"], ["ENVO:00001998"], {"soil": True}),
    ]),
    (render_35_terr_pollinator_network, [
        ("terr_pollinator_bipartite", "Pollinator-Flower Mutualistic Network", "signaling-arrows", "sage_teal", ["pollination_network", "bipartite", "mutualism"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_floral_pollination", "Angiosperm Floral Pollination Anatomy", "animals-anatomy", "terracotta", ["flower", "stigma", "anther", "pollination"], ["PO:0009046"], {"bipartite": False}),
        ("terr_nested_mutualism_net", "Nested Plant-Pollinator Network", "signaling-arrows", "slate_blue", ["nestedness", "network_stability", "pollination"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_bee_pollination_synd", "Melittophily Bee-Pollinated Blossom", "animals-anatomy", "muted_ochre", ["melittophily", "nectar_guides", "pollination"], ["PO:0009046"], {"bipartite": False}),
        ("terr_modular_pollination", "Modular Coevolutionary Pollinator Web", "signaling-arrows", "dusty_plum", ["modularity", "coevolution", "mutualism"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_hummingbird_flower", "Ornithophily Bird-Pollinated Flower", "animals-anatomy", "terracotta", ["ornithophily", "pollination_syndrome", "botany"], ["PO:0009046"], {"bipartite": False}),
        ("terr_phenological_mismatch", "Climate Phenological Pollinator Mismatch", "signaling-arrows", "terracotta", ["phenology", "mismatch", "pollination_network"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_nocturnal_moth_flower", "Sphingophily Nocturnal Moth Blossom", "animals-anatomy", "dusty_plum", ["sphingophily", "nocturnal_pollination", "flower"], ["PO:0009046"], {"bipartite": False}),
        ("terr_seed_dispersal_net", "Frugivore Seed-Dispersal Bipartite Web", "signaling-arrows", "muted_ochre", ["seed_dispersal", "frugivory", "mutualism"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_buzz_pollination_fl", "Poricidal Buzz-Pollination Anthers", "animals-anatomy", "sage_teal", ["buzz_pollination", "sonication", "botany"], ["PO:0009046"], {"bipartite": False}),
        ("terr_mycorrhizal_bipartite", "Plant-Mycorrhizal Bipartite Network", "viruses-microbes", "sage_teal", ["mycorrhizal_network", "bipartite", "symbiosis"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_bat_pollination_fl", "Chiropterophily Bat-Pollinated Flower", "animals-anatomy", "lab_graphite", ["chiropterophily", "pollination", "tropical"], ["PO:0009046"], {"bipartite": False}),
        ("terr_specialist_pollinator", "Obligate Specialist Pollination Web", "signaling-arrows", "slate_blue", ["obligate_mutualism", "coevolution", "network"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_cross_pollination_fl", "Outcrossing Heterostyly Flower Anatomy", "animals-anatomy", "slate_blue", ["heterostyly", "outcrossing", "botany"], ["PO:0009046"], {"bipartite": False}),
        ("terr_invasive_pollinator", "Invasive Generalist Network Rewiring", "signaling-arrows", "terracotta", ["network_rewiring", "invasive_species", "pollination"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_nectary_pollen_grain", "Floral Nectary & Pollen Transfer", "animals-anatomy", "muted_ochre", ["nectar", "pollen", "mutualism"], ["PO:0009046"], {"bipartite": False}),
        ("terr_ant_plant_mutualism", "Ant-Plant Myrmecophyte Bipartite Web", "signaling-arrows", "dusty_plum", ["myrmecophyte", "mutualism", "network"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_wind_anemophily_fl", "Reduced Wind-Pollinated Floral Structure", "animals-anatomy", "lab_graphite", ["anemophily", "wind_pollination", "botany"], ["PO:0009046"], {"bipartite": False}),
        ("terr_pollinator_decline_net", "Pollinator Loss Co-Extinction Network", "signaling-arrows", "terracotta", ["pollinator_decline", "conservation", "network"], ["PCO:0000002"], {"bipartite": True}),
        ("terr_orchid_deceptive_fl", "Mimetic Orchid Pollination Anatomy", "animals-anatomy", "dusty_plum", ["orchid", "deceptive_pollination", "coevolution"], ["PO:0009046"], {"bipartite": False}),
    ]),
    (render_36_terr_metamorphosis, [
        ("terr_complete_metamorphosis", "Holometabolous Complete Metamorphosis", "animals-anatomy", "sage_teal", ["holometabolous", "metamorphosis", "egg_larva_pupa_adult"], ["GO:0007552"], {"holo": True}),
        ("terr_incomplete_metamorph", "Hemimetabolous Incomplete Metamorphosis", "animals-anatomy", "muted_ochre", ["hemimetabolous", "nymph", "instar", "metamorphosis"], ["GO:0007552"], {"holo": False}),
        ("terr_lepidoptera_lifecycle", "Butterfly Egg-Caterpillar-Chrysalis Cycle", "animals-anatomy", "dusty_plum", ["lepidoptera", "chrysalis", "life_cycle"], ["NCBITaxon:7088"], {"holo": True}),
        ("terr_grasshopper_instars", "Orthopteran Nymphal Instar Molt Cycle", "animals-anatomy", "sage_teal", ["orthoptera", "hemimetabolous", "molting"], ["NCBITaxon:6993"], {"holo": False}),
        ("terr_coleoptera_lifecycle", "Beetle Grub-to-Pupa Complete Cycle", "animals-anatomy", "terracotta", ["coleoptera", "holometabolous", "entomology"], ["NCBITaxon:7041"], {"holo": True}),
        ("terr_dragonfly_naiad_cycle", "Aquatic Dragonfly Naiad Metamorphosis", "animals-anatomy", "slate_blue", ["odonata", "naiad", "hemimetabolous"], ["NCBITaxon:6961"], {"holo": False}),
        ("terr_diptera_drosophila_cyc", "Dipteran Maggot-Puparium-Fly Cycle", "animals-anatomy", "slate_blue", ["diptera", "drosophila", "metamorphosis"], ["NCBITaxon:7147"], {"holo": True}),
        ("terr_cicada_nymph_cycle", "Periodical Cicada Underground Nymph Cycle", "animals-anatomy", "muted_ochre", ["hemiptera", "cicada", "hemimetabolous"], ["NCBITaxon:7524"], {"holo": False}),
        ("terr_hymenoptera_brood_cyc", "Honeybee Brood Complete Metamorphosis", "animals-anatomy", "muted_ochre", ["hymenoptera", "brood", "holometabolous"], ["NCBITaxon:7399"], {"holo": True}),
        ("terr_mayfly_subimago_cycle", "Mayfly Aquatic Nymph-to-Adult Cycle", "animals-anatomy", "slate_blue", ["ephemeroptera", "aquatic_insect", "metamorphosis"], ["NCBITaxon:30073"], {"holo": False}),
        ("terr_mosquito_aquatic_cyc", "Mosquito Aquatic Larva-Pupa-Adult Cycle", "animals-anatomy", "terracotta", ["culicidae", "vector_ecology", "metamorphosis"], ["NCBITaxon:7157"], {"holo": True}),
        ("terr_mantis_ootheca_cycle", "Mantodean Ootheca-to-Nymph Life Cycle", "animals-anatomy", "sage_teal", ["mantodea", "hemimetabolous", "entomology"], ["NCBITaxon:7504"], {"holo": False}),
        ("terr_ecdysone_juvenile_cyc", "Ecdysone-Juvenile Hormone Molt Cycle", "signaling-arrows", "dusty_plum", ["ecdysone", "juvenile_hormone", "metamorphosis"], ["GO:0007552"], {"holo": True}),
        ("terr_aphid_parthenogen_cyc", "Hemipteran Aphid Nymphal Cycle", "animals-anatomy", "sage_teal", ["aphididae", "hemimetabolous", "ecology"], ["NCBITaxon:7524"], {"holo": False}),
        ("terr_caddisfly_case_cycle", "Aquatic Caddisfly Larva-Pupa Cycle", "animals-anatomy", "slate_blue", ["trichoptera", "freshwater_bioindicator", "holometabolous"], ["NCBITaxon:30263"], {"holo": True}),
        ("terr_stonefly_stream_cycle", "Cold-Stream Stonefly Nymph Cycle", "animals-anatomy", "lab_graphite", ["plecoptera", "stream_ecology", "hemimetabolous"], ["NCBITaxon:50622"], {"holo": False}),
        ("terr_diapause_overwinter", "Overwintering Pupal Diapause Cycle", "animals-anatomy", "slate_blue", ["diapause", "phenology", "metamorphosis"], ["GO:0007552"], {"holo": True}),
        ("terr_locust_gregarious_cyc", "Locust Solitarious-Gregarious Nymph Cycle", "animals-anatomy", "terracotta", ["phase_polyphenism", "locust", "hemimetabolous"], ["NCBITaxon:6993"], {"holo": False}),
        ("terr_silkworm_cocoon_cycle", "Moth Silk-Cocoon Pupation Cycle", "animals-anatomy", "lab_graphite", ["bombyx", "cocoon", "holometabolous"], ["NCBITaxon:7088"], {"holo": True}),
        ("terr_true_bug_instar_cycle", "Heteropteran True Bug Instar Cycle", "animals-anatomy", "dusty_plum", ["heteroptera", "instar", "hemimetabolous"], ["NCBITaxon:7524"], {"holo": False}),
    ]),
    (render_37_terr_insects, [
        ("terr_honeybee_pollinator", "Eusocial Honeybee (Apis) Pollinator", "animals-anatomy", "muted_ochre", ["honeybee", "pollinator", "hymenoptera", "eusocial"], ["NCBITaxon:7460"], {"sub": "bee"}),
        ("terr_eusocial_ant_worker", "Eusocial Ant Worker (Formicidae)", "animals-anatomy", "terracotta", ["ant", "formicidae", "eusocial", "ecology"], ["NCBITaxon:36668"], {"sub": "ant"}),
        ("terr_monarch_butterfly", "Migratory Butterfly (Lepidoptera)", "animals-anatomy", "terracotta", ["butterfly", "lepidoptera", "pollination", "migration"], ["NCBITaxon:7088"], {"sub": "butterfly"}),
        ("terr_coleoptera_beetle", "Armored Elytra Beetle (Coleoptera)", "animals-anatomy", "sage_teal", ["beetle", "coleoptera", "elytra", "biodiversity"], ["NCBITaxon:7041"], {"sub": "beetle"}),
        ("terr_bumblebee_bombus", "Cold-Adapted Bumblebee Pollinator", "animals-anatomy", "muted_ochre", ["bumblebee", "bombus", "buzz_pollination"], ["NCBITaxon:28641"], {"sub": "bee"}),
        ("terr_leafcutter_ant_fungus", "Fungus-Farming Leafcutter Ant", "animals-anatomy", "sage_teal", ["leafcutter_ant", "atta", "mutualism"], ["NCBITaxon:36668"], {"sub": "ant"}),
        ("terr_batesian_mimic_butt", "Batesian-Mullerian Mimicry Butterfly", "animals-anatomy", "dusty_plum", ["heliconius", "mimicry", "aposematism"], ["NCBITaxon:7088"], {"sub": "butterfly"}),
        ("terr_dung_beetle_recycler", "Nutrient-Recycling Dung Beetle", "animals-anatomy", "lab_graphite", ["scarabaeidae", "nutrient_cycling", "beetle"], ["NCBITaxon:7041"], {"sub": "beetle"}),
        ("terr_solitary_mason_bee", "Solitary Native Mason Bee", "animals-anatomy", "slate_blue", ["solitary_bee", "native_pollinator", "ecology"], ["NCBITaxon:7399"], {"sub": "bee"}),
        ("terr_army_ant_keystone", "Tropical Army Ant Swarm Predator", "animals-anatomy", "terracotta", ["army_ant", "eciton", "rainforest"], ["NCBITaxon:36668"], {"sub": "ant"}),
        ("terr_morpho_structural_col", "Structural-Color Tropical Butterfly", "animals-anatomy", "slate_blue", ["morpho", "structural_color", "lepidoptera"], ["NCBITaxon:7088"], {"sub": "butterfly"}),
        ("terr_ladybird_biocontrol", "Aphid-Predating Ladybird Beetle", "animals-anatomy", "terracotta", ["coccinellidae", "biocontrol", "beetle"], ["NCBITaxon:7041"], {"sub": "beetle"}),
        ("terr_waggle_dance_bee", "Foraging Waggle-Dance Honeybee", "animals-anatomy", "muted_ochre", ["waggle_dance", "foraging", "behavioral_ecology"], ["NCBITaxon:7460"], {"sub": "bee"}),
        ("terr_acacia_guard_ant", "Myrmecophyte Acacia-Defending Ant", "animals-anatomy", "muted_ochre", ["pseudomyrmex", "plant_defense", "mutualism"], ["NCBITaxon:36668"], {"sub": "ant"}),
        ("terr_swallowtail_pollinator", "Papilionid Swallowtail Butterfly", "animals-anatomy", "muted_ochre", ["papilionidae", "pollinator", "butterfly"], ["NCBITaxon:7088"], {"sub": "butterfly"}),
        ("terr_bark_beetle_forest", "Forest Disturbance Bark Beetle", "animals-anatomy", "dusty_plum", ["scolytinae", "forest_ecology", "beetle"], ["NCBITaxon:7041"], {"sub": "beetle"}),
        ("terr_stingless_meliponini", "Tropical Stingless Meliponine Bee", "animals-anatomy", "sage_teal", ["meliponini", "tropical_pollination", "bee"], ["NCBITaxon:7399"], {"sub": "bee"}),
        ("terr_seed_dispersing_ant", "Myrmecochory Seed-Dispersing Ant", "animals-anatomy", "dusty_plum", ["myrmecochory", "elaiosome", "ant"], ["NCBITaxon:36668"], {"sub": "ant"}),
        ("terr_peppered_moth_melan", "Industrial Melanism Moth-Butterfly", "animals-anatomy", "lab_graphite", ["natural_selection", "melanism", "lepidoptera"], ["NCBITaxon:7088"], {"sub": "butterfly"}),
        ("terr_biolum_firefly_beetle", "Bioluminescent Lampyrid Firefly Beetle", "animals-anatomy", "slate_blue", ["lampyridae", "bioluminescence", "beetle"], ["NCBITaxon:7041"], {"sub": "beetle"}),
    ]),
    (render_38_paleo_stratigraphy, [
        ("paleo_stratigraphic_column", "Geological Stratigraphic Column & Index Fossils", "labware-assays", "muted_ochre", ["stratigraphy", "index_fossil", "geology", "paleobiology"], ["ENVO:00001995"], {}),
        ("paleo_kpg_iridium_boundary", "Cretaceous-Paleogene (K-Pg) Iridium Boundary", "labware-assays", "terracotta", ["kpg_boundary", "iridium", "mass_extinction"], ["ENVO:00001995"], {}),
        ("paleo_biostratigraphy_zone", "Biostratigraphic Faunal Succession Zones", "labware-assays", "slate_blue", ["biostratigraphy", "faunal_succession", "fossils"], ["ENVO:00001995"], {}),
        ("paleo_permian_triassic_bed", "Permian-Triassic Extinction Stratigraphy", "labware-assays", "terracotta", ["permian_triassic", "great_dying", "stratigraphy"], ["ENVO:00001995"], {}),
        ("paleo_cambrian_burgess_bed", "Cambrian Lagerstatte Shale Stratigraphy", "labware-assays", "lab_graphite", ["lagerstatte", "cambrian", "shale"], ["ENVO:00001995"], {}),
        ("paleo_radiometric_ash_bed", "Volcanic Tuff Radiometric Dating Bed", "labware-assays", "dusty_plum", ["radiometric_dating", "zircon", "stratigraphy"], ["ENVO:00001995"], {}),
        ("paleo_marine_sediment_core", "Deep-Sea Paleoceanography Sediment Core", "labware-assays", "slate_blue", ["sediment_core", "paleoclimate", "marine"], ["ENVO:00002007"], {}),
        ("paleo_unconformity_hiatus", "Stratigraphic Unconformity Time Hiatus", "labware-assays", "muted_ochre", ["unconformity", "geology", "stratigraphy"], ["ENVO:00001995"], {}),
        ("paleo_petm_carbon_excursion", "Paleocene-Eocene Thermal Maximum Core", "labware-assays", "terracotta", ["petm", "carbon_excursion", "paleoclimate"], ["ENVO:00001995"], {}),
        ("paleo_ediacaran_cambrian", "Ediacaran-Cambrian Trace Fossil Boundary", "labware-assays", "sage_teal", ["ediacaran", "cambrian_boundary", "paleobiology"], ["ENVO:00001995"], {}),
        ("paleo_ice_core_climate_lay", "Antarctic Ice-Core Paleoclimate Strata", "labware-assays", "slate_blue", ["ice_core", "paleoclimate", "co2_bubbles"], ["ENVO:00000133"], {}),
        ("paleo_magnetostratigraphy", "Geomagnetic Polarity Reversal Column", "labware-assays", "lab_graphite", ["magnetostratigraphy", "paleomagnetism", "geology"], ["ENVO:00001995"], {}),
        ("paleo_lake_varve_sediment", "Annual Lacustrine Varve Sediment Column", "labware-assays", "sage_teal", ["varves", "paleolimnology", "chronology"], ["ENVO:00002007"], {}),
        ("paleo_banded_iron_formation", "Great Oxidation Banded Iron Formation", "labware-assays", "terracotta", ["bif", "great_oxidation", "precambrian"], ["ENVO:00001995"], {}),
        ("paleo_snowball_earth_cap", "Cryogenian Glacial Cap Carbonate Strata", "labware-assays", "slate_blue", ["snowball_earth", "cryogenian", "stratigraphy"], ["ENVO:00001995"], {}),
        ("paleo_oceanic_anoxic_event", "Cretaceous Oceanic Anoxic Black Shale", "labware-assays", "lab_graphite", ["oae", "black_shale", "paleoceanography"], ["ENVO:00001995"], {}),
        ("paleo_chemostratigraphy", "Carbon-Isotope Chemostratigraphic Column", "labware-assays", "dusty_plum", ["chemostratigraphy", "delta13c", "geology"], ["ENVO:00001995"], {}),
        ("paleo_coal_forest_cyclothem", "Carboniferous Coal Swamp Cyclothem Beds", "labware-assays", "sage_teal", ["carboniferous", "coal_measures", "paleobotany"], ["ENVO:00001995"], {}),
        ("paleo_anthropocene_marker", "Holocene-Anthropocene Stratigraphic Core", "labware-assays", "muted_ochre", ["anthropocene", "holocene", "stratigraphy"], ["ENVO:00001995"], {}),
        ("paleo_taphonomy_burial_bed", "Fossil Taphonomy & Diagenesis Strata", "labware-assays", "muted_ochre", ["taphonomy", "fossilization", "paleobiology"], ["ENVO:00001995"], {}),
    ]),
    (render_39_paleo_trilobite_ammonite, [
        ("paleo_trilobite_fossil", "Paleozoic Tripartite Trilobite Fossil", "animals-anatomy", "muted_ochre", ["trilobite", "paleozoic", "arthropod", "index_fossil"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_ammonite_fossil", "Mesozoic Planispiral Ammonite Fossil", "animals-anatomy", "slate_blue", ["ammonite", "mesozoic", "cephalopod", "index_fossil"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_phacops_trilobite", "Devonian Compound-Eye Phacops Trilobite", "animals-anatomy", "lab_graphite", ["phacops", "devonian", "trilobite"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_dactylioceras_ammon", "Jurassic Ribbed Dactylioceras Ammonite", "animals-anatomy", "muted_ochre", ["jurassic", "ammonite", "biostratigraphy"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_olenellus_cambrian", "Early Cambrian Index Trilobite Fossil", "animals-anatomy", "terracotta", ["olenellus", "cambrian", "trilobite"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_cretaceous_ammonite", "Late Cretaceous Giant Ammonite Shell", "animals-anatomy", "sage_teal", ["cretaceous", "ammonite", "kpg_extinction"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_elrathia_trilobite", "Middle Cambrian Elrathia Shale Trilobite", "animals-anatomy", "slate_blue", ["elrathia", "cambrian", "trilobite"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_goniatite_devonian", "Paleozoic Goniatite Ancestral Ammonoid", "animals-anatomy", "dusty_plum", ["goniatite", "ammonoidea", "paleozoic"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_ordovician_trilobite", "Ordovician Benthic Trilobite Exoskeleton", "animals-anatomy", "sage_teal", ["ordovician", "trilobite", "calcite_eye"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_ceratite_triassic", "Triassic Ceratite Ammonoid Index Fossil", "animals-anatomy", "terracotta", ["ceratite", "triassic", "ammonoid"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_trilobite_enrollment", "Silurian Calymene Trilobite Exoskeleton", "animals-anatomy", "dusty_plum", ["silurian", "trilobite", "defense"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_ammonite_suture_shell", "Fractal Ammonitic Suture Spiral Fossil", "animals-anatomy", "lab_graphite", ["ammonitic_suture", "biomechanics", "ammonite"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_spiny_trilobite", "Devonian Spiny Defensive Trilobite", "animals-anatomy", "terracotta", ["spiny_trilobite", "predation", "paleozoic"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_pyritized_ammonite", "Pyritized Golden Ammonite Fossil", "animals-anatomy", "muted_ochre", ["pyritization", "taphonomy", "ammonite"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_pelagic_trilobite", "Large-Eyed Pelagic Ordovician Trilobite", "animals-anatomy", "slate_blue", ["pelagic_trilobite", "vision", "paleobiology"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_opalized_ammonite", "Iridescent Ammolite Fossil Shell", "animals-anatomy", "sage_teal", ["ammolite", "nacre", "ammonite"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_permian_last_trilo", "Late Permian Terminal Trilobite Fossil", "animals-anatomy", "lab_graphite", ["permian", "extinction", "trilobite"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_ammonite_dimorphism", "Macroconch-Microconch Ammonite Fossil", "animals-anatomy", "dusty_plum", ["sexual_dimorphism", "ammonite", "paleobiology"], ["NCBITaxon:6605"], {"ammonite": True}),
        ("paleo_trilobite_molt_exuv", "Trilobite Ecdysis Molt Fossil Slab", "animals-anatomy", "muted_ochre", ["ecdysis", "trilobite", "paleobiology"], ["NCBITaxon:6656"], {"ammonite": False}),
        ("paleo_ammonite_aptychus", "Operculate Jurassic Ammonite Fossil", "animals-anatomy", "slate_blue", ["aptychus", "ammonite", "mesozoic"], ["NCBITaxon:6605"], {"ammonite": True}),
    ]),
    (render_40_paleo_macro_fossils, [
        ("paleo_sepkoski_diversity", "Phanerozoic Marine Diversity & Big Five Extinctions", "signaling-arrows", "slate_blue", ["sepkoski_curve", "big_five", "mass_extinction", "paleobiology"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_archaeopteryx_fossil", "Archaeopteryx Feathered Theropod Transition", "animals-anatomy", "muted_ochre", ["archaeopteryx", "transitional_fossil", "theropod", "avian_origin"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_end_permian_drop", "End-Permian Great Dying Diversity Crash", "signaling-arrows", "terracotta", ["permian_triassic", "mass_extinction", "diversity_curve"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_feathered_dinosaur", "Pennaceous Feathered Maniraptoran Wing", "animals-anatomy", "terracotta", ["feathered_dinosaur", "exaptation", "macroevolution"], ["NCBITaxon:8457"], {"curve": False}),
        ("paleo_kpg_extinction_drop", "End-Cretaceous (K-Pg) Mass Extinction Curve", "signaling-arrows", "dusty_plum", ["kpg_extinction", "chicxulub", "diversity_curve"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_solnhofen_limestone", "Solnhofen Limestone Bird-Dinosaur Slab", "animals-anatomy", "lab_graphite", ["solnhofen", "lagerstatte", "archaeopteryx"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_ordovician_extinct", "End-Ordovician Glaciation Extinction Curve", "signaling-arrows", "slate_blue", ["ordovician_extinction", "paleoclimate", "diversity"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_flight_feather_orig", "Asymmetric Flight Feather Evolution", "animals-anatomy", "sage_teal", ["flight_evolution", "feathers", "paleobiology"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_cambrian_fauna_rise", "Cambrian-Paleozoic-Modern Evolutionary Faunas", "signaling-arrows", "sage_teal", ["evolutionary_faunas", "cambrian", "sepkoski"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_wing_claw_transition", "Theropod Clawed-Wing Mosaic Evolution", "animals-anatomy", "dusty_plum", ["mosaic_evolution", "transitional_fossil", "theropod"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_late_devonian_drop", "Late Devonian Reef-Collapse Diversity Dip", "signaling-arrows", "muted_ochre", ["devonian_extinction", "reef_crisis", "diversity"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_microraptor_glider", "Four-Winged Feathered Theropod Fossil", "animals-anatomy", "slate_blue", ["microraptor", "gliding", "feathered_theropod"], ["NCBITaxon:8457"], {"curve": False}),
        ("paleo_triassic_jurassic_cr", "End-Triassic CAMP Volcanism Extinction", "signaling-arrows", "terracotta", ["triassic_jurassic", "volcanism", "mass_extinction"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_bony_tail_pygostyle", "Long Bony Tail to Pygostyle Transition", "animals-anatomy", "muted_ochre", ["pygostyle", "avian_evolution", "paleobiology"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_post_extinct_recovery", "Post-Extinction Adaptive Radiation Recovery", "signaling-arrows", "sage_teal", ["biotic_recovery", "adaptive_radiation", "macroevolution"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_jehol_biota_bird", "Early Cretaceous Jehol Feathered Fossil", "animals-anatomy", "sage_teal", ["jehol_biota", "early_birds", "lagerstatte"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_background_extinction", "Background vs Mass Extinction Rate Curve", "signaling-arrows", "lab_graphite", ["background_extinction", "raup_sepkoski", "paleobiology"], ["EDAM:topic_3299"], {"curve": True}),
        ("paleo_toothed_beak_trans", "Toothed Jaw to Keratinous Beak Transition", "animals-anatomy", "terracotta", ["beak_evolution", "transitional_fossil", "aves"], ["NCBITaxon:8782"], {"curve": False}),
        ("paleo_sixth_extinction_risk", "Anthropocene Biodiversity Decline Curve", "signaling-arrows", "terracotta", ["sixth_extinction", "conservation", "biodiversity"], ["PCO:0000001"], {"curve": True}),
        ("paleo_key_innovation_flight", "Origin of Powered Avian Flight Fossil", "animals-anatomy", "dusty_plum", ["key_innovation", "powered_flight", "paleobiology"], ["NCBITaxon:8782"], {"curve": False}),
    ]),
]


def _check_prim_and_bounds(svg_str: str, iid: str) -> None:
    """Verify 8..50 primitives per icon."""
    root = ET.fromstring(svg_str)
    prims = [e for e in root.iter() if e.tag.split("}")[-1] in ("path", "circle", "ellipse", "rect", "line", "polygon", "polyline")]
    if not (8 <= len(prims) <= 50):
        raise AssertionError(f"{iid}: primitive count {len(prims)} outside [8, 50]")


def build_all() -> List[Dict[str, Any]]:
    all_groups = SPECS_PART1 + SPECS_PART2
    assert len(all_groups) == 40, f"Expected 40 archetypes, got {len(all_groups)}"
    records: List[Dict[str, Any]] = []
    for arch_idx, (renderer, specs) in enumerate(all_groups):
        assert len(specs) == 20, f"Archetype {arch_idx+1} has {len(specs)} specs != 20"
        for var_idx, (slug, title, category, palette, tags, ontology, params) in enumerate(specs):
            elements = renderer(palette, var_idx, params)
            rec = _make_record(slug, title, category, palette, tags, ontology, elements)
            _check_prim_and_bounds(rec["svg"], rec["id"])
            records.append(rec)
    return records


def main() -> None:
    records = build_all()
    summary = write_v2_shard(
        9,
        records,
        "fs_ed_eco2_",
        800,
        "Ecology, Marine Biology & Evolution",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
