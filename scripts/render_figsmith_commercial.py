#!/usr/bin/env python3
"""Render the README hero reel and its still poster.

Writes two files to assets/:

    figsmith-commercial.webp          960 x 540, seamless loop, lit first frame
    figsmith-commercial-poster.png    1920 x 1080, the same opening frame

Needs Pillow with animated WebP, NumPy and Matplotlib (for its bundled mono
face). Drawing primitives come from render_figsmith_guide_media.py.

    python3 scripts/render_figsmith_commercial.py
    python3 scripts/render_figsmith_commercial.py --still 0,4.2 --qa out/qa
    python3 scripts/render_figsmith_commercial.py --contact out/qa/contact.png

The reel is one long drafting table. Six sheets sit side by side under a
continuous millimetre rule and the camera racks from one to the next. The last
rack runs off the end of the table and back onto the first sheet, so the loop
has no cut. Counts on screen are checked against the repository before drawing.
Figures are illustrative drawings, not experimental data.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import struct
import sys
import tempfile
from functools import lru_cache
from multiprocessing import Pool, get_context
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_figsmith_guide_media as kit  # noqa: E402
from render_figsmith_guide_media import (  # noqa: E402
    H, ROOT, TAU, W, Pen, Spine, bilayer, clamp, ease, helix, lerp, mix, nib, ramp, receptor, rgb, smooth,
)

kit.SS = 3
WEBP = ROOT / "assets" / "figsmith-commercial.webp"
POSTER = ROOT / "assets" / "figsmith-commercial-poster.png"
WEBP_CAP = 4 * 1024 * 1024
WEBP_GOAL = int(3.5 * 1024 * 1024)
QUALITIES = (80, 74, 68, 62)
HOLD_MS, RACK_MS = 60, 40

# Warm drafting paper and warm obsidian, each with its own accent weights.
PAPER, WHITE, INK, INK2, INK3 = "#faf9f5", "#ffffff", "#171614", "#55514a", "#736e65"
HAIR, TICK = "#dcd7cb", "#a9a294"
NIGHT, NIGHT2, CREAM, CREAM2, CREAM3 = "#171614", "#201e1b", "#f4f1ea", "#c2bcb2", "#98928a"
NHAIR, NTICK = "#3a362f", "#6c665c"
TERRA, TERRA_L = "#c85a3a", "#de7454"
COBALT, COBALT_L = "#2f5878", "#6794b8"
SAGE, SAGE_L = "#29715a", "#52a386"
RED, RED_L = "#b83a3a", "#e06c68"


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------
@lru_cache(None)
def facts() -> dict:
    """Counts shown on screen. Stops if any of them no longer matches the repo."""
    f = dict(kit.facts())
    readme = (ROOT / "README.md").read_text()
    for s in ("41,000 chemistry records", "39,400 RDKit", "1,600 typed inorganic", "`FIG-001`–`FIG-015`"):
        if s not in readme:
            raise SystemExit(f"README no longer states: {s}")
    hosts = (ROOT / "crates/figsmith-cli/src/install_agent.rs").read_text()
    f["hosts"] = re.findall(r'Self::\w+ => "([a-z-]+)"', hosts)
    if "ALL: [AgentHost; 9]" not in hosts or len(f["hosts"]) != 9:
        raise SystemExit("install-agent no longer lists 9 hosts.")
    src = (ROOT / "apps/web/src/scene/registry.ts").read_text()
    src = src[src.index("JOURNAL_SPECS"):src.index("PRESET_IDS")]
    size = {"nature": 247, "science": 225, "cell": 234}
    rows = [(m[0], float(m[2]), size[m[1]]) for m in re.findall(r'"([\w-]+)": (nature|science|cell)\("[\w-]+", (\d+)\)', src)]
    rows += [(a, float(b), float(c)) for a, b, c in re.findall(r'id: "([\w-]+)", widthMm: ([\d.]+), maxHeightMm: ([\d.]+)', src)]
    if len(rows) != f["presets"]:
        raise SystemExit(f"Preset registry has {len(rows)} rows, expected {f['presets']}.")
    f["preset_rows"] = rows
    return f


# ---------------------------------------------------------------------------
# Shared drawing
# ---------------------------------------------------------------------------
def tight(p, s, x, y, size, color, track=-0.028, kind="b"):
    """Display type with negative tracking. Returns the end x."""
    for a, b in zip(s, s[1:] + " "):
        p.text(a, x, y, size, color, kind)
        x += p.width(a + b, size, kind) - p.width(b, size, kind) + track * size
    return x


def board(p, x, y, w, h, fill=WHITE, edge=HAIR):
    p.box(x, y, w, h, 0, fill, edge, 1)


def paper_sheet(p, x, y, w, h):
    """Replaces the guide's dark-bench sheet, whose shadow is too heavy on paper."""
    p.box(x, y, w, h, 0, WHITE, HAIR, 1)


kit.sheet = paper_sheet


SHEET_MM = 366  # one 960 px sheet, so the 480 px title artboard measures 183 mm
PX_MM = W / SHEET_MM


def rule(p, station, tick, label, x0=0):
    """This sheet's stretch of the table-long rule: 5 mm ticks, 50 mm labels."""
    start = station * SHEET_MM
    for mm in range(-(-start // 5) * 5, start + SHEET_MM, 5):
        x = (mm - start) * PX_MM + 0.5
        if x < x0:
            continue
        long = mm % 50 == 0
        p.line([(x, 24), (x, 24 - (14 if long else 8 if mm % 10 == 0 else 4.5))], tick, 0.9 if long else 0.7, cap=False)
        if long and x < W - 28:
            p.text(str(mm), x + 4, 13, 10.5, label, "m")


def ground(p, station, dark):
    """Sheet ground and rule."""
    base, hair, tick, label = (NIGHT, NHAIR, NTICK, CREAM3) if dark else (PAPER, HAIR, TICK, INK3)
    p.box(0, 0, W, H, 0, base)
    p.line([(0, 24), (W, 24)], hair, 1, cap=False)
    rule(p, station, tick, label)


def arrow_dim(p, a, b, label, color, bg, size=13):
    """Dimension line between two points on one axis, label set into the line."""
    p.line([a, b], color, 1.1, cap=False)
    flat = a[1] == b[1]
    for q, s in ((a, 1), (b, -1)):
        if flat:
            p.poly([q, (q[0] + 8 * s, q[1] - 2.8), (q[0] + 8 * s, q[1] + 2.8)], color)
            p.line([(q[0], q[1] - 6), (q[0], q[1] + 6)], color, 1.1, cap=False)
        else:
            p.poly([q, (q[0] - 2.8, q[1] + 8 * s), (q[0] + 2.8, q[1] + 8 * s)], color)
            p.line([(q[0] - 6, q[1]), (q[0] + 6, q[1])], color, 1.1, cap=False)
    if label:
        w = p.width(label, size, "m") + 16
        cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        p.box(cx - w / 2, cy - size * 0.7, w, size * 1.4, 0, bg)
        p.text(label, cx, cy + size * 0.35, size, color, "m", "ms")


def handles(p, x, y, w, h, color=COBALT_L):
    p.box(x, y, w, h, 0, None, color, 1.3)
    for hx in (x, x + w / 2, x + w):
        for hy in (y, y + h / 2, y + h):
            if (hx, hy) != (x + w / 2, y + h / 2):
                p.box(hx - 3.2, hy - 3.2, 6.4, 6.4, 0, WHITE, color, 1.3)


# ---------------------------------------------------------------------------
# Protein: four-helix bundle from ideal alpha-helix geometry
# ---------------------------------------------------------------------------
@lru_cache(1)
def bundle():
    """Atoms as (xyz, radius, chain, shade). 3.6 residues per turn, 1.5 A rise."""
    atoms = [(1.55, -28, -0.9, 1.65, -0.05), (2.28, 0, 0, 1.85, 0.05), (1.68, 26, 1.1, 1.85, 0.05),
             (2.0, 23, 2.3, 1.5, -0.13), (3.3, -18, -0.5, 1.9, 0.05), (4.6, -10, -0.9, 1.9, 0.08), (5.7, -20, -0.2, 1.75, -0.02)]
    rng = np.random.default_rng(4)
    pos, rad, chain, shade = [], [], [], []
    n = 23
    ends = []
    for c in range(4):
        corner = math.radians(45 + 90 * c)
        axis = np.array([math.cos(corner), math.sin(corner), 0]) * 7.3
        up = 1 if c % 2 == 0 else -1
        tilt = math.radians(17)
        d = np.array([-math.sin(corner) * math.sin(tilt), math.cos(corner) * math.sin(tilt), math.cos(tilt)]) * up
        u = np.cross(d, [1.0, 0.2, 0])
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        ends.append((axis - d * n * 0.75, axis + d * n * 0.75))
        for i in range(n):
            for j, (r, ang, rise, vdw, s) in enumerate(atoms):
                if j == 6 and rng.random() < 0.4:
                    continue
                a = math.radians(100 * i + ang) + c
                pos.append(axis + u * r * math.cos(a) + v * r * math.sin(a) + d * ((i - n / 2) * 1.5 + rise))
                rad.append(vdw)
                chain.append(c)
                shade.append(s)
    for c in range(3):  # connecting loops
        a, b = ends[c][1], ends[c + 1][0]
        out = np.array([0, 0, 1 if c % 2 == 0 else -1]) * 7
        for t in np.linspace(0.06, 0.94, 12):
            pos.append(a * (1 - t) + b * t + out * math.sin(math.pi * t) + rng.normal(0, 0.5, 3))
            rad.append(1.85)
            chain.append(c)
            shade.append(0.03)
    return np.array(pos), np.array(rad), np.array(chain), np.array(shade)


CHAINS = ["#de8a6e", "#7fa6c6", "#7fb5a0", "#e4bd78"]


@lru_cache(64)
def protein(px, yaw, bg):
    """Flat space-filling projection with ink where depth jumps, after Goodsell."""
    pos, rad, chain, shade = bundle()
    lean, c, s = math.radians(24), math.cos(yaw), math.sin(yaw)
    q = pos[:, [0, 2, 1]] @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]).T
    q = q @ np.array([[math.cos(lean), -math.sin(lean), 0], [math.sin(lean), math.cos(lean), 0], [0, 0, 1]]).T
    k = px / 60
    z = np.full((px, px), -99.0, np.float32)
    who = np.full((px, px), -1, np.int32)
    for i, (v, r) in enumerate(zip(q, rad)):
        cx, cy, rr = px / 2 + v[0] * k, px / 2 - v[1] * k, r * k
        x0, x1, y0, y1 = max(0, int(cx - rr)), min(px, int(cx + rr) + 2), max(0, int(cy - rr)), min(px, int(cy + rr) + 2)
        if x0 >= x1 or y0 >= y1:
            continue
        yy, xx = np.ogrid[y0:y1, x0:x1]
        d = rr * rr - (xx - cx) ** 2 - (yy - cy) ** 2
        depth = v[2] + np.sqrt(np.maximum(d, 0)) / k
        hit = (d > 0) & (depth > z[y0:y1, x0:x1])
        z[y0:y1, x0:x1][hit] = depth[hit]
        who[y0:y1, x0:x1][hit] = i

    def jump(w):
        m = z.copy()
        for a in range(12):
            dx, dy = round(w * math.cos(TAU * a / 12)), round(w * math.sin(TAU * a / 12))
            m = np.maximum(m, np.roll(z, (dy, dx), (0, 1)))
        return m - z

    base = np.array([rgb(v) for v in CHAINS], np.float32)
    ground_rgb = np.array(rgb(bg), np.float32)
    on = who >= 0
    img = np.tile(ground_rgb, (px, px, 1))
    col = base[chain[who[on]]]
    sh = shade[who[on]][:, None]
    col = np.where(sh > 0, col + (255 - col) * sh, col * (1 + sh))
    fog = np.clip((14 - z[on]) / 60, 0, 0.42)[:, None]
    img[on] = col + (ground_rgb - col) * fog
    fine, bold = jump(max(1, 0.16 * k)), jump(max(1.5, 0.36 * k))
    crease = on & (fine > 0.75)
    img[crease] = img[crease] * 0.74
    img[bold > 3.2] = rgb("#2b2622")
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def put_protein(p, cx, cy, size, yaw, bg):
    """Composite so the square never cuts into its neighbours."""
    px = round(size * p.k * kit.SS)
    im = protein(px, round(yaw, 4), bg)
    x, y = p.xy(cx - size / 2, cy - size / 2)
    a = np.asarray(im).astype(np.int16)
    m = (np.abs(a - np.array(rgb(bg))).max(2) > 2).astype(np.uint8) * 255
    p.img.paste(im, (round(x), round(y)), Image.fromarray(m))


# ---------------------------------------------------------------------------
# Sheet 1: title
# ---------------------------------------------------------------------------
def sheet_title(p, t):
    """At t <= 0 everything rests, so the last rack lands on the first frame."""
    f = facts()
    ground(p, 0, False)
    swing = smooth(t / 1.15)
    turn = smooth((t - 1.05) / 1.3)
    p.box(46, 62, 56, 56, 12, NIGHT)
    nib(p, 74, 90.5, 0.72)
    tight(p, "FigSmith", 43, 206, 84, INK, -0.035)
    p.text("Biology figures, drawn", 47, 261, 27, INK)
    p.text("and checked at print size.", 47, 294, 27, INK)
    for i, (n, what) in enumerate([(f"{f['web_icons']:,}", "illustrations"), (str(f["presets"]), "journal and card presets"),
                                   (str(f["tools"]), "local MCP tools")]):
        y = 352 + i * 42
        p.line([(47, y), (388, y)], HAIR, 1, cap=False)
        p.text(n, 47, y + 29, 22, TERRA, "mb")
        p.text(what, 152, y + 28, 18, INK)
    p.line([(47, 478), (388, 478)], HAIR, 1, cap=False)
    p.text("Free and open source, MIT", 47, 503, 14.5, INK2)

    x, y, w, h = 440, 78, 480, 424
    arrow_dim(p, (x, 54), (x + w, 54), "nature-2col, 183 mm", COBALT, PAPER)
    board(p, x, y, w, h)
    # a. membrane with a docked receptor
    phase = 0.5 + TAU * 0.5 * swing
    sp = Spine(lambda v: y + 124 - 24 * math.sin((v - x) / 82 + phase), x + 14, x + w - 14, 420)
    s = float(np.interp(x + 176, sp.p[:, 0], sp.s))
    bilayer(p, sp, 15.5, 3.9, (s - 32.5, s + 32.5))
    receptor(p, sp, s, 15.5, 3.5)
    p.text("a", x + 14, y + 27, 17, INK, "b")
    p.text("Receptor docked in a curved bilayer", x + 33, y + 27, 14.5, INK)
    o = sp.frame(s)[0]
    handles(p, o[0] - 47, o[1] - 47, 94, 92)
    # a path handle on the far side of the membrane
    q, tan, _ = sp.frame(float(np.interp(x + 352, sp.p[:, 0], sp.s)))
    a, b = q - tan * 44, q + tan * 44
    p.line([tuple(a), tuple(b)], TERRA, 1.4)
    for v in (a, b):
        p.disc(v[0], v[1], 4, WHITE, TERRA, 1.6)
    p.box(q[0] - 4, q[1] - 4, 8, 8, 0, TERRA)
    # b. B-DNA
    p.text("b", x + 14, y + 236, 17, INK, "b")
    p.text("B-DNA", x + 33, y + 236, 14.5, INK)
    helix(p, Spine(lambda v: y + 314, x + 16, x + 277, 200), 41, 146, 5.6, 0.75 - TAU * 0.5 * turn)
    p.text("130° offset, 10.5 bp per turn", x + 15, y + 402, 13, INK2, "m")
    # c. protein
    p.text("c", x + 312, y + 236, 17, INK, "b")
    p.text("Protein", x + 331, y + 236, 14.5, INK)
    put_protein(p, x + 393, y + 324, 174, 0.35 + 0.9 * turn, WHITE)


# ---------------------------------------------------------------------------
# Sheet 2: library
# ---------------------------------------------------------------------------
BIO = [0, 2, 5, 9, 11, 16, 18, 4, 10, 12, 13, 17, 19, 1]
CHEM = [0, 9, 8, 6, 12, 21, 16, 23, 11, 1, 14, 18, 2, 7, 22, 13]
WALL = [("bio", BIO[:6]), ("chem", CHEM[:6]), ("bio", BIO[6:12]), ("chem", CHEM[6:12]), ("mix", None)]


def sheet_library(p, t):
    f = facts()
    ground(p, 1, True)
    size, step = 106, 114
    for c, (kind, pick) in enumerate(WALL):
        drift = (1 - ease((t + 0.45) / 1.45)) * (210 if c % 2 else -210)
        x = 402 + c * step
        names = [(kind, i) for i in pick] if pick else [("bio", BIO[12]), ("chem", CHEM[12]), ("chem", CHEM[13]), ("bio", BIO[13]), ("chem", CHEM[14]), ("chem", CHEM[15])]
        for r in range(6):
            y = -24 + (c % 2) * -56 + r * step + drift
            y = (y + 120) % (6 * step) - 120
            if y > H or y + size < 25:
                continue
            k, i = names[r]
            p.box(x, y, size, size, 5, WHITE)
            p.paste(kit.icon_cells(k)[i], x + 9, y + 9, size - 18, size - 18)
    # the rule stays on top of the wall
    p.box(396, 0, W - 396, 24, 0, NIGHT)
    rule(p, 1, NTICK, CREAM3, 396)
    p.line([(0, 24), (W, 24)], NHAIR, 1, cap=False)

    tight(p, f"{f['web_icons']:,}", 42, 148, 88, CREAM, -0.045)
    p.text("illustrations", 47, 197, 30, CREAM)
    p.text("Biology, anatomy, lab equipment", 47, 232, 17.5, CREAM2)
    p.text("and chemistry, ready to edit.", 47, 255, 17.5, CREAM2)
    g = ramp(t, 0.1, 0.8)
    full = 318
    part = full * 41000 / f["web_icons"]
    p.text("41,000", 47, 325, 24, TERRA_L, "mb")
    p.text("chemistry records", 142, 324, 17.5, CREAM)
    p.box(47, 338, full, 10, 0, NHAIR)
    p.box(47, 338, part * g, 10, 0, TERRA_L)
    p.text("39,400 organic, drawn by RDKit", 47, 373, 15, CREAM2)
    p.text("1,600 inorganic and coordination", 47, 395, 15, CREAM2)
    p.line([(47, 446), (365, 446)], NHAIR, 1, cap=False)
    p.text(str(f["templates"]), 47, 478, 22, COBALT_L, "mb")
    p.text("starter templates", 142, 477, 17.5, CREAM)
    p.text(f"{f['entries']:,} entries in {f['packs']} packs", 47, 506, 14, CREAM3, "m")


# ---------------------------------------------------------------------------
# Sheet 3: parametric primitives
# ---------------------------------------------------------------------------
def sheet_primitives(p, t):
    ground(p, 2, False)
    tight(p, "Parametric bio-primitives", 46, 78, 34, INK, -0.025)
    p.text("Change a number and the drawing follows.", 47, 106, 17.5, INK2)
    bend = lerp(14, 74, smooth((t + 0.1) / 1.25))
    sp = Spine(lambda x: 236 + 7 * math.sin(x / 120) - bend * math.exp(-((x - 640) / 84) ** 2), -30, W + 30, 760)
    s = float(np.interp(230, sp.p[:, 0], sp.s))
    bilayer(p, sp, 21, 5.3, (s - 45, s + 45))
    receptor(p, sp, s, 21, 4.85, ligand=ramp(t, -0.2, 1.0))
    i = int(np.argmin(sp.p[:, 1] + np.abs(sp.p[:, 0] - 640) * 0.02))
    rad = 1 / abs(sp.k[i])
    crest = sp.p[i]
    foot = min(rad, 270 - crest[1])
    p.line([tuple(crest), (crest[0], crest[1] + foot)], TERRA, 1.5, cap=False)
    p.disc(crest[0], crest[1], 4.2, TERRA)
    if rad <= foot:
        p.line([(crest[0] - 6, crest[1] + rad), (crest[0] + 6, crest[1] + rad)], TERRA, 1.5, cap=False)
        p.line([(crest[0], crest[1] + rad - 6), (crest[0], crest[1] + rad + 6)], TERRA, 1.5, cap=False)
    p.text(f"bend radius {rad / PX_MM:.0f} mm", crest[0], 293, 15, TERRA, "mb", "ms")
    p.text("7-TM receptor, docked", 306, 190, 15.5, INK)
    p.line([(300, 185), (271, 205)], INK2, 1.1)

    p.line([(47, 316), (560, 316)], HAIR, 1, cap=False)
    kit_paper, kit.PAPER = kit.PAPER, PAPER
    helix(p, Spine(lambda x: 404, 47, 560, 300), 48, 176, 6.8, 0.62 - TAU * 0.4 * smooth((t - 1.0) / 1.5))
    kit.PAPER = kit_paper
    p.text("Right-handed B-DNA", 47, 506, 17, INK, "b")
    p.text("130° strand offset", 560, 506, 15, COBALT, "m", "rs")

    put_protein(p, 706, 413, 226, 0.2 + 1.1 * smooth((t - 1.0) / 1.5), PAPER)
    p.text("3D protein", 822, 392, 17, INK, "b")
    p.text("Goodsell style", 822, 415, 15.5, INK2)
    p.text("PDB, mmCIF", 822, 438, 14, COBALT, "m")


# ---------------------------------------------------------------------------
# Sheet 4: presets, then preflight
# ---------------------------------------------------------------------------
STEPS = ["science-3col", "cell-2col", "pnas", "elife", "plos-pace", "nih-r01", "card-16x10", "card-4x5", "nature-2col"]
FLAG, FIX = 2.15, [2.75, 3.0, 3.25, 3.5, 3.75]


@lru_cache(64)
def seen(mode, hexcol):
    """Dichromat simulation with the constants in apps/web/src/color/color.ts."""
    v = np.array(rgb(hexcol)) / 255
    v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    m = {"Protan": [0.152286, 1.052583, -0.204868, 0.114503, 0.786281, 0.099216, -0.003882, -0.048116, 1.051998],
         "Deutan": [0.367322, 0.860646, -0.227968, 0.280085, 0.672501, 0.047413, -0.01182, 0.04294, 0.968881],
         "Tritan": [1.01354, 0.14268, -0.15622, -0.01181, 0.87561, 0.13619, 0.07707, 0.81208, 0.11085]
         if 0.34478 * v[0] - 0.24645 * v[1] - 0.09833 * v[2] >= 0 else
         [0.93337, 0.19999, -0.13336, 0.05809, 0.82565, 0.11626, -0.37923, 1.13825, 0.24098]}[mode]
    v = np.clip(np.array(m).reshape(3, 3) @ v, 0, 1)
    v = np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)
    return tuple(int(round(c * 255)) for c in v)


def fade_box(p, box, draw, alpha, bg):
    """Draw into the region, then veil it toward the ground."""
    draw()
    if alpha < 1:
        x0, y0 = [round(v) for v in p.xy(box[0], box[1])]
        x1, y1 = [round(v) for v in p.xy(box[0] + box[2], box[1] + box[3])]
        x0, y0 = max(0, x0), max(0, y0)
        p.img.paste(rgb(bg), (x0, y0, x1, y1), Image.new("L", (x1 - x0, y1 - y0), round(255 * (1 - alpha))))


def preset_chart(p, t, out):
    """Every preset drawn to one scale from a shared corner."""
    rows = facts()["preset_rows"]
    k = 1.7
    ox, oy = 48, 506
    now = STEPS[int(clamp((t + 0.1) / 0.14, 0, len(STEPS) - 1))]
    keep = 1 - out
    for name, w, h in sorted(rows, key=lambda r: -r[1] * r[2]):
        if name != now:
            p.line([(ox, max(25, oy - h * k)), (min(ox + w * k, 404), max(25, oy - h * k))] if h < 300 else [(ox, oy), (ox, 25)], mix(NIGHT, "#827b70", keep), 1, cap=False)
            if h < 300:
                p.line([(ox + w * k, oy - h * k), (ox + w * k, oy)], mix(NIGHT, "#827b70", keep), 1, cap=False)
    p.line([(ox, 25), (ox, oy), (404, oy)], mix(NIGHT, "#827b70", keep), 1, cap=False)
    _, w, h = next(r for r in rows if r[0] == now)
    if out <= 0:
        p.box(ox, oy - h * k, w * k, h * k, 0, mix(NIGHT, TERRA_L, 0.14), TERRA_L, 2.2)
        p.text(f"{round(w, 1):g} × {round(h, 1):g} mm", ox + w * k / 2, oy - h * k / 2 + 6, 17, CREAM, "mb", "ms")

    def listing():
        p.text("18 journal and card presets", 438, 78, 26, CREAM, "b")
        for i, (name, w, h) in enumerate(rows):
            x, y = 438 + (i // 9) * 262, 122 + (i % 9) * 44
            on = name == now
            p.disc(x + 4, y - 5, 4, TERRA_L if on else NTICK)
            p.text(name, x + 18, y, 14, TERRA_L if on else CREAM, "mb" if on else "m")
            p.text(f"{round(w, 1):g} × {round(h, 1):g} mm", x + 18, y + 17, 12.5, CREAM2 if on else CREAM3, "m")
    if keep > 0:
        fade_box(p, (420, 30, 540, 510), listing, keep, NIGHT)


def figure_plate(p, sx, sy, done, flag, now):
    """Four-panel plate with five faults that clear one at a time."""
    cw, ch = 262, 170
    P = [(sx + 16 + (i % 2) * (cw + 20), sy + 13 + (i // 2) * (ch + 18), cw, ch) for i in range(4)]
    kit.dose_panel(p, P[0], "a", lerp(5.6, 13, done[0]))
    x, y, w, h = P[1]
    for im, a in ((kit.histology(84, 1.75), 1), (kit.histology(700, 1.75), done[1])):
        big = im.resize((im.width * 9, im.height * 9), Image.NEAREST) if im.width < 200 else im
        p.paste(big, x, y + 20, w, h - 20, a)
    kit.panel_title(p, P[1], "b", "Histology")
    for i, (letter, name) in enumerate((("c", "Vehicle"), ("d", "Drug"))):
        b = P[2 + i]
        bb = (b[0], b[1] + 20, b[2], b[3] - 20)

        def crop(im):
            want = bb[2] / bb[3]
            if im.width / im.height < want:
                return im.crop((0, im.height - round(im.width / want), im.width, im.height))
            return im.crop((0, 0, round(im.height * want), im.height))
        p.paste(crop(kit.confocal(12, *kit.TRAP)), *bb)
        p.paste(crop(kit.confocal(12, *kit.SAFE)), *bb, done[2])
        if i:
            p.paste(crop(kit.confocal(57, *kit.SAFE)), *bb, done[4])
        kit.panel_title(p, b, letter, name)
        if done[3] > 0:
            p.box(b[0] + b[2] - 12 - 44 * done[3], b[1] + b[3] - 11, 44 * done[3], 3, 0, WHITE)
            if done[3] > 0.7:
                p.text("20 µm", b[0] + b[2] - 34, b[1] + b[3] - 16, 12, WHITE, anchor="ms")

    def mark(i, r, tx, ty, right=False):
        fresh = clamp(1 - (now - FIX[i] - 0.7) / 0.25) if done[i] > 0.5 else 1
        if flag[i] <= 0.3 or fresh <= 0.3:
            return
        c = SAGE if done[i] > 0.5 else RED
        pop = (1 - flag[i]) * 8
        p.box(r[0] - pop, r[1] - pop, r[2] + 2 * pop, r[3] + 2 * pop, 2, None, c, 2.6)
        kit.tag(p, tx, ty, kit.FINDINGS[i][0], c, right)

    a, b, c, d = P
    mark(0, (a[0] - 4, a[1] + a[3] - 27, a[2] + 6, 31), a[0] + a[2] + 2, a[1] + a[3] - 52, True)
    mark(1, (b[0], b[1] + 20, b[2], b[3] - 20), b[0] + 7, b[1] + 27)
    mark(2, (c[0], c[1] + 20, c[2], c[3] - 20), c[0] + 7, c[1] + 27)
    mark(3, (c[0] + c[2] - 64, c[1] + c[3] - 33, 58, 28), c[0] + c[2] - 6, c[1] + c[3] - 59, True)
    mark(4, (d[0], d[1] + 20, d[2], d[3] - 20), d[0] + 7, d[1] + 27)


def sheet_preflight(p, t):
    ground(p, 3, True)
    turn = smooth((t - 1.35) / 0.5)
    if turn < 1:
        preset_chart(p, t, smooth((t - 1.3) / 0.3))
    if turn <= 0:
        return
    # nature-2col grows from the chart into the working sheet
    k0, k1 = 1.7, 576 / 183
    x0, y0, w0, h0 = 48, 506 - 247 * k0, 183 * k0, 247 * k0
    sx, sy, sw, sh = 40, 50, 576, 122 * k1
    x, y, w, h = lerp(x0, sx, turn), lerp(y0, sy, turn), lerp(w0, sw, turn), lerp(h0, sh, turn)
    p.box(x, y, w, h, 0, mix(mix(NIGHT, TERRA_L, 0.14), WHITE, turn), TERRA_L if turn < 1 else None, 2.2)
    if turn < 1:
        return
    flag = [ramp(t, FLAG + i * 0.05, 0.2) for i in range(5)]
    done = [smooth((t - a) / 0.22) for a in FIX]
    arrive = smooth((t - 1.85) / 0.2)
    fade_box(p, (sx, sy, sw, sh), lambda: figure_plate(p, sx, sy, done, flag, t), arrive, WHITE)
    cmd = "figsmith audit figure2.figsmith --fix"
    p.text("$", 40, 480, 16, TERRA_L, "mb")
    p.text(cmd[:int(clamp((t - 2.0) / 0.5) * len(cmd))], 58, 480, 16, CREAM, "m")
    p.text("Checks what prints: nature-2col, 5 pt type floor", 40, 508, 14.5, CREAM3)

    col = 646
    tight(p, "Reviewer #2 preflight", col, 72, 25, CREAM, -0.02)
    open_now = sum(1 for i in range(5) if done[i] <= 0.5)
    score = 100 - 10 * open_now
    good = open_now == 0
    tone = SAGE_L if good else RED_L
    live = flag[0] > 0.5
    p.box(col, 88, 274, 82, 0, mix(NIGHT, tone if live else NTICK, 0.16))
    if live:
        end = tight(p, str(score), col + 20, 148, 58, CREAM, -0.03)
        p.text("/ 100", end + 8, 148, 18, CREAM2)
        p.text("PASS" if good else "BLOCKED", col + 260, 148, 21, tone, "b", "rs")
    else:
        p.text("Checking 15 rules", col + 20, 136, 21, CREAM2)
    fixed = ["--fix set 6.0 pt", "relinked at 300 DPI", "okabe-ito theme", "scale bar added", "correct field linked"]
    bad = ["labels at 2.6 pt", "panel at 72 DPI", "red with green", "no scale bar", "c and d match"]
    for i in range(5):
        y = 199 + i * 35
        ok = done[i] > 0.5
        on = flag[i] > 0.4
        if on and ok:
            p.check(col + 9, y - 5, 13, SAGE_L)
        else:
            p.disc(col + 9, y - 5, 4.5, RED_L if on else NTICK)
        p.text(kit.FINDINGS[i][0], col + 26, y, 14.5, CREAM if on else CREAM3, "mb")
        if on:
            p.text(fixed[i] if ok else bad[i], col + 98, y, 15, CREAM if ok else CREAM2)
        p.line([(col, y + 12), (col + 274, y + 12)], NHAIR, 1, cap=False)
    p.text("Color vision", col, 392, 15, CREAM, "b")
    p.text("FIG-004", col + 274, 392, 13.5, CREAM3, "m", "rs")
    for i, mode in enumerate(("Deutan", "Protan", "Tritan")):
        x = col + i * 95
        for j in (0, 1):
            p.box(x + j * 42, 404, 42, 46, 0, mix(seen(mode, kit.TRAP[j]), seen(mode, kit.SAFE[j]), done[2]))
        p.text(mode, x, 469, 14, CREAM2)
    p.text("Credits tracked for every CC-BY asset", col, 508, 14.5, CREAM3)


# ---------------------------------------------------------------------------
# Sheet 5: Motion Studio and MCP
# ---------------------------------------------------------------------------
def sheet_motion(p, t):
    f = facts()
    ground(p, 4, False)
    tight(p, "Motion Studio", 39, 72, 32, INK, -0.025)
    p.text("Animate the same file you print.", 640, 71, 16.5, INK2, anchor="rs")
    q = smooth((t + 0.1) / 2.5) * 0.9 + 0.06
    kit.stage(p, 40, 88, 600, 278, q)
    if q >= 0.62:  # head for the arrow into the nucleus
        p.poly([(474, 313), (463.5, 311.5), (468.5, 304)], INK)
    tx, tw = 128, 500
    for i, (name, keys, _) in enumerate(kit.TRACKS):
        c = [INK3, TERRA, "#b57f27", COBALT, SAGE][i]
        y = 390 + i * 20
        p.text(name, 40, y + 5, 14, INK2)
        p.line([(tx, y), (tx + tw, y)], HAIR, 1.1, cap=False)
        p.line([(tx + keys[0] * tw, y), (tx + keys[-1] * tw, y)], mix(c, PAPER, 0.62), 5)
        for key in keys:
            x, r = tx + key * tw, 5.2
            p.poly([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], c if q >= key else PAPER, c, 1.4)
    hx = tx + q * tw
    p.line([(hx, 378), (hx, 479)], TERRA, 1.9, cap=False)
    p.poly([(hx - 6, 371), (hx + 6, 371), (hx, 380)], TERRA)
    for i, name in enumerate(("MP4", "WebP", "GIF", "WebM")):
        p.box(40 + i * 72, 489, 64, 25, 0, INK)
        p.text(name, 72 + i * 72, 507, 15, PAPER, "b", "ms")
    p.text("or a still: PDF, SVG, PNG, TIFF", 640, 507, 15, INK2, anchor="rs")

    x0 = 670
    tight(p, str(f["tools"]), x0 - 4, 126, 88, TERRA, -0.045)
    p.text("local MCP tools", x0 + 106, 98, 19, INK, "b")
    p.text("for your AI assistant", x0 + 106, 122, 16, INK2)
    lit = clamp((t + 0.1) / 1.3) * f["tools"]
    groups = [(29, TERRA, "figure tools"), (6, COBALT, "motion tools"), (3, SAGE, "plots, proteins, paths")]
    n, y = 0, 148
    for count, c, _ in groups:
        for i in range(count):
            p.box(x0 + (i % 10) * 25.4, y + (i // 10) * 25, 20, 19, 0, mix(mix(c, PAPER, 0.82), c, clamp(lit - n)))
            n += 1
        y += math.ceil(count / 10) * 25 + 6
    p.text("6 for motion", x0 + 6 * 25.4 + 6, 243, 14, COBALT)
    p.text("3 for plots, proteins, paths", x0 + 3 * 25.4 + 6, 274, 14, SAGE)
    p.line([(x0, 306), (920, 306)], HAIR, 1, cap=False)
    p.text("9 AI hosts, one command", x0, 335, 19, INK, "b")
    p.text("figsmith install-agent --host all", x0, 361, 12.3, COBALT, "m")
    for i, h in enumerate(f["hosts"]):
        x, y = x0 + (i % 2) * 124, 396 + (i // 2) * 28
        on = smooth((t - 0.5 - i * 0.07) / 0.2)
        p.box(x, y - 10, 9, 9, 0, mix(HAIR, SAGE, on))
        p.text(h, x + 15, y, 13, mix(INK3, INK, on), "m")


# ---------------------------------------------------------------------------
# Sheet 6: the drawing's title block
# ---------------------------------------------------------------------------
def sheet_block(p, t):
    f = facts()
    ground(p, 5, True)
    x0, y0, x1, y1 = 40, 54, 920, 508
    line = lambda a, b: p.line([a, b], "#5b554b", 1.2, cap=False)
    p.box(x0, y0, x1 - x0, y1 - y0, 0, NIGHT2, "#5b554b", 1.2)
    nib(p, 116, 142, 1.35)
    tight(p, "FigSmith", 182, 167, 84, CREAM, -0.035)
    p.text("Runs on your computer,", 626, 120, 19, CREAM)
    p.text("in a browser, or from", 626, 145, 19, CREAM)
    p.text("the command line.", 626, 170, 19, CREAM)
    line((x0, 230), (x1, 230))
    line((x0, 372), (x1, 372))
    cells = [(40, 340, f"{f['web_icons']:,}", "illustrations", TERRA_L), (340, 490, str(f["templates"]), "templates", CREAM),
             (490, 706, str(f["presets"]), "journal and card presets", CREAM), (706, 920, "15", "preflight rules", CREAM)]
    for a, b, big, small, c in cells:
        tight(p, big, a + 19, 308, 60, c, -0.04)
        p.text(small, a + 22, 343, 17, CREAM2)
        if b < x1:
            line((b, 230), (b, 372))
    line((340, 372), (340, y1))
    line((706, 372), (706, y1))
    end = tight(p, str(f["tools"]), 59, 447, 60, CREAM, -0.04)
    p.text("local MCP tools", end + 14, 424, 17, CREAM2)
    p.text("for 9 AI hosts", end + 14, 447, 17, CREAM2)
    p.text("Editable PDF, Illustrator SVG", 362, 414, 17, CREAM)
    p.text("600 DPI PNG, TIFF for PLOS", 362, 440, 17, CREAM)
    p.text("MP4, WebP, GIF, WebM", 362, 466, 17, CREAM)
    p.text("MIT license", 728, 426, 21, CREAM, "b")
    p.text("Free and open source", 728, 452, 17, CREAM2)
    p.line([(x0, y1), (lerp(x0, x1, ramp(t, -0.1, 1.1)), y1)], TERRA_L, 4, cap=False)


# ---------------------------------------------------------------------------
# Camera
# ---------------------------------------------------------------------------
SHEETS = [(sheet_title, 2.3), (sheet_library, 1.98), (sheet_primitives, 2.4), (sheet_preflight, 4.62), (sheet_motion, 2.58), (sheet_block, 1.5)]
RACK = 0.44


def timeline():
    """Frames as (sheet, local seconds, rack progress or None, duration ms)."""
    out = []
    for i, (_, hold) in enumerate(SHEETS):
        n = round(hold * 1000 / HOLD_MS)
        out += [(i, k * HOLD_MS / 1000, None, HOLD_MS) for k in range(n)]
        m = round(RACK * 1000 / RACK_MS)
        out += [(i, n * HOLD_MS / 1000 + k * RACK_MS / 1000, (k + 1) / (m + 1), RACK_MS) for k in range(m)]
    return out


def draw(i, t, scale=1.0):
    p = Pen(round(W * scale), round(H * scale), NIGHT)
    SHEETS[i][0](p.at(0, 0, scale), t)
    return p.done()


def rack_ease(u):
    return u * u * u * (u * (6 * u - 15) + 10)


def rack(i, t, u):
    """Slide to the next sheet with a 180-degree shutter."""
    j = (i + 1) % len(SHEETS)
    strip = np.concatenate([np.asarray(draw(i, t)), np.asarray(draw(j, (u - 1) * RACK if j else 0.0))], 1).astype(np.float32)
    half = 0.25 * RACK_MS / 1000 / RACK
    a, b = rack_ease(clamp(u - half)) * W, rack_ease(clamp(u + half)) * W
    shots = max(1, math.ceil(b - a))
    acc = np.zeros((H, W, 3), np.float32)
    for s in range(shots):
        x = min(W, round(lerp(a, b, (s + 0.5) / shots)))
        acc += strip[:, x:x + W]
    return Image.fromarray((acc / shots + 0.5).astype(np.uint8))


def frame(job):
    i, t, u, _ = job
    return draw(i, t) if u is None else rack(i, t, u)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def chunks(path):
    """RIFF chunk names in a WebP file, including those inside each frame."""
    data, at, names = path.read_bytes(), 12, []
    while at + 8 <= len(data):
        names.append(data[at:at + 4].decode("latin1"))
        at += 8 + struct.unpack("<I", data[at + 4:at + 8])[0]
        at += at & 1
    return names


REEL = []


def encode_one(job):
    ms, quality, path = job
    REEL[0].save(path, save_all=True, append_images=REEL[1:], duration=ms, loop=0, quality=quality, method=4)
    return path.stat().st_size


def encode(frames, ms):
    """Encode each quality at once and ship the best that meets the size goal.

    Forked processes, not threads: Pillow keeps save options on the image.
    """
    REEL[:] = frames
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(ms, q, Path(tmp) / f"{q}.webp") for q in QUALITIES]
        with get_context("fork").Pool(len(jobs)) as pool:
            sizes = pool.map(encode_one, jobs, chunksize=1)
        for (_, q, _), n in zip(jobs, sizes):
            print(f"  quality {q}: {n:,} bytes")
        best = next((j for j, n in zip(jobs, sizes) if n <= WEBP_GOAL), jobs[-1])
        shutil.copyfile(best[2], WEBP)
    return best[1]


def check(path, want_ms):
    """Read the shipped file back and stop on anything the README cannot use."""
    size = path.stat().st_size
    kinds = set(chunks(path))
    with Image.open(path) as im:
        n, dims, total = im.n_frames, im.size, 0
        first = np.asarray(im.convert("L"), np.float32)
        for k in range(n):
            im.seek(k)
            im.load()
            total += im.info["duration"]
    bright, lit = first.mean(), (first > 24).mean()
    print(f"{path.name}: {dims[0]}x{dims[1]}, {n} stored frames, {total / 1000:.2f} s, {size:,} bytes")
    print(f"  first frame mean luminance {bright:.1f}/255, non-black {lit:.1%}, chunks {sorted(kinds)}")
    if size > WEBP_CAP or dims != (W, H) or kinds != {"VP8X", "ANIM", "ANMF"} or bright < 150 or lit < 0.9 or total != want_ms:
        raise SystemExit("Reel failed its checks.")


def contact(path, out, cols=4, rows=4):
    """Evenly spaced frames decoded from the shipped file."""
    shots, now = [], 0
    with Image.open(path) as im:
        ends = []
        for k in range(im.n_frames):
            im.seek(k)
            im.load()
            now += im.info["duration"]
            ends.append(now)
            shots.append(im.convert("RGB"))
    n = cols * rows
    sheet = Image.new("RGB", (cols * 648 + 8, rows * 392 + 8), "#4a463f")
    d = ImageDraw.Draw(sheet)
    for c in range(n):
        at = now * c / n
        k = next(i for i, e in enumerate(ends) if at < e)
        x, y = 8 + c % cols * 648, 8 + c // cols * 392
        sheet.paste(shots[k].resize((640, 360), Image.LANCZOS), (x, y))
        d.text((x + 2, y + 364), f"{at / 1000:.2f} s", font=kit.font("m", 16), fill="#f4f1ea")
    sheet.save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--still", help="comma-separated seconds to draw into --qa, then stop")
    ap.add_argument("--qa", type=Path, default=ROOT / "out" / "qa")
    ap.add_argument("--contact", type=Path, help="also write a 4 x 4 contact sheet here")
    ap.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 1))
    a = ap.parse_args()
    facts()
    plan = timeline()
    length = sum(f[3] for f in plan)
    if a.still:
        a.qa.mkdir(parents=True, exist_ok=True)
        starts = np.cumsum([0] + [f[3] for f in plan])
        want = [float(s) for s in a.still.split(",")]
        picks = [plan[int(np.searchsorted(starts, s * 1000, "right")) - 1] for s in want]
        with Pool(a.jobs) as pool:
            for s, im in zip(want, pool.map(frame, picks, chunksize=1)):
                im.save(a.qa / f"still_{s:05.2f}.png")
        return
    with Pool(a.jobs) as pool:
        poster = pool.apply_async(draw, (0, 0.0, 2.0))
        frames = pool.map(frame, plan, chunksize=2)
        poster.get().save(POSTER, optimize=True)
    print(f"{len(plan)} frames drawn; {POSTER.name}: {POSTER.stat().st_size:,} bytes", flush=True)
    quality = encode(frames, [f[3] for f in plan])
    print(f"quality {quality}")
    check(WEBP, length)
    if a.contact:
        contact(WEBP, a.contact)


if __name__ == "__main__":
    sys.exit(main())
