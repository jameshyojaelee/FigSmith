#!/usr/bin/env python3
"""Render the animated demos and the walkthrough video for the FigSmith guide.

Writes five files to assets/guide-demos/:

    demo-bioprimitives-icons.webp     960 x 540, 15 fps
    demo-journal-plate-handoff.webp   960 x 540, 15 fps
    demo-reviewer2-autofix.webp       960 x 540, 15 fps
    demo-motion-studio-export.webp    960 x 540, 15 fps
    figsmith-guide-walkthrough.mp4    1280 x 720, 30 fps, H.264 bt709

Needs Pillow with animated WebP, NumPy, Matplotlib (for its bundled mono face)
and an FFmpeg with libx264 on PATH for the video.

    python3 scripts/render_figsmith_guide_media.py
    python3 scripts/render_figsmith_guide_media.py --only reviewer --contacts out/qa

Membrane and helix geometry follow crates/figsmith-bio. Every product number on
screen is read from, or checked against, a file in this repository. The figures
themselves are illustrative drawings, not experimental data.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "guide-demos"
FONTS = ROOT / "apps" / "web" / "public" / "fonts"
GUIDE = ROOT / "docs" / "site" / "guide" / "assets"

W, H = 960, 540
FPS = 15
SS = 2
TAU = math.tau
WEBP_CAP = int(2.5 * 1024 * 1024)
MP4_CAP = 6 * 1024 * 1024

WELL, PANEL, LIFT = "#141311", "#1c1a17", "#25221e"
TEXT, SUB, MUTED = "#f4f1ea", "#c2bcb2", "#8c867c"
RIM, GRID = "#3d3932", "#1d1b18"
ACCENT, BLUE, GREEN, AMBER, RED = "#de7454", "#6794b8", "#52a386", "#d99b43", "#e06c68"
PAPER, INK, SOFT, RULE = "#ffffff", "#171614", "#5a564f", "#dedad2"
SAFE = ("#56B4E9", "#E69F00")
TRAP = ("#00C800", "#E00000")


# ---------------------------------------------------------------------------
# Facts
# ---------------------------------------------------------------------------
@lru_cache(None)
def facts() -> dict:
    """Load the counts shown on screen and stop if the repository disagrees."""
    manifest = json.loads((ROOT / "apps/web/public/packs/packs-manifest.json").read_text())
    templates = json.loads((ROOT / "apps/web/public/templates/index.json").read_text())
    metrics = json.loads((ROOT / "docs/public_validation_metrics.json").read_text())
    readme = (ROOT / "README.md").read_text()
    packs = metrics["track7_search_benchmark"]["all_packs"]
    f = {
        "web_icons": manifest["total_icons"],
        "entries": packs["entry_count"],
        "packs": packs["pack_count"],
        "templates": len(templates["templates"]),
        "tools": metrics["track8_mcp_privacy_git"]["mcp_tools_advertised"],
        "presets": 18,
    }
    want = {"web_icons": 76934, "entries": 83341, "packs": 8, "templates": 95, "tools": 38, "presets": 18}
    if f != want:
        raise SystemExit(f"Counts changed; update the on-screen copy first: {f} != {want}")
    if "18 journal and card presets" not in readme:
        raise SystemExit("README no longer states 18 journal and card presets.")
    return f


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------
def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    return 1 - (1 - clamp(t)) ** 3


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ramp(t, start, length):
    """0 before start, 1 after start + length, eased between."""
    return ease((t - start) / length)


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(c)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(round(lerp(x, y, clamp(t))) for x, y in zip(a, b))


@lru_cache(None)
def mono_dir():
    import matplotlib
    return Path(matplotlib.get_data_path()) / "fonts" / "ttf"


@lru_cache(512)
def font(kind, px):
    path = {
        "r": FONTS / "Arimo-Regular.ttf",
        "b": FONTS / "Arimo-Bold.ttf",
        "i": FONTS / "Arimo-Italic.ttf",
        "m": mono_dir() / "DejaVuSansMono.ttf",
        "mb": mono_dir() / "DejaVuSansMono-Bold.ttf",
    }[kind]
    return ImageFont.truetype(str(path), px)


class Pen:
    """Anti-aliased drawing in logical pixels, with an offset and a scale."""

    def __init__(self, w=W, h=H, bg=WELL):
        self.size = (w, h)
        self.img = Image.new("RGB", (w * SS, h * SS), rgb(bg))
        self.d = ImageDraw.Draw(self.img)
        self.ox = self.oy = 0.0
        self.k = 1.0

    def at(self, ox, oy, k=1.0):
        p = object.__new__(Pen)
        p.__dict__.update(self.__dict__)
        p.ox, p.oy, p.k = self.ox + ox * self.k, self.oy + oy * self.k, self.k * k
        return p

    def xy(self, x, y):
        return ((self.ox + x * self.k) * SS, (self.oy + y * self.k) * SS)

    def line(self, pts, color, width=1.0, cap=True):
        if len(pts) < 2:
            return
        q = [self.xy(*p) for p in pts]
        w = max(1, round(width * self.k * SS))
        self.d.line(q, fill=rgb(color), width=w, joint="curve")
        if cap and w > 2:
            r = w / 2 - 0.5
            for x, y in (q[0], q[-1]):
                self.d.ellipse((x - r, y - r, x + r, y + r), fill=rgb(color))

    def dash(self, a, b, color, width=1.0, on=5, off=4):
        length = math.dist(a, b)
        s = 0.0
        while s < length:
            e = min(length, s + on)
            self.line([(lerp(a[0], b[0], s / length), lerp(a[1], b[1], s / length)),
                       (lerp(a[0], b[0], e / length), lerp(a[1], b[1], e / length))], color, width, cap=False)
            s += on + off

    def disc(self, x, y, r, fill=None, stroke=None, width=1.0):
        if r <= 0:
            return
        cx, cy = self.xy(x, y)
        q = r * self.k * SS
        self.d.ellipse((cx - q, cy - q, cx + q, cy + q), fill=rgb(fill) if fill else None,
                       outline=rgb(stroke) if stroke else None, width=max(1, round(width * self.k * SS)))

    def box(self, x, y, w, h, r=0, fill=None, stroke=None, width=1.0):
        if w <= 0 or h <= 0:
            return
        x0, y0 = self.xy(x, y)
        x1, y1 = self.xy(x + w, y + h)
        x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
        self.d.rounded_rectangle((x0, y0, x1 - 1, y1 - 1), radius=r * self.k * SS, fill=rgb(fill) if fill else None,
                                 outline=rgb(stroke) if stroke else None, width=max(1, round(width * self.k * SS)))

    def poly(self, pts, fill, stroke=None, width=1.0):
        q = [self.xy(*p) for p in pts]
        self.d.polygon(q, fill=rgb(fill))
        if stroke:
            self.line(list(pts) + [pts[0]], stroke, width)

    def ellipse(self, x, y, rx, ry, angle, fill, stroke=None, width=1.0):
        c, s = math.cos(angle), math.sin(angle)
        pts = []
        for i in range(48):
            a = TAU * i / 48
            u, v = rx * math.cos(a), ry * math.sin(a)
            pts.append((x + u * c - v * s, y + u * s + v * c))
        self.poly(pts, fill, stroke, width)

    def text(self, s, x, y, size, color=TEXT, kind="r", anchor="ls"):
        px = max(6, round(size * self.k * SS))
        self.d.text(self.xy(x, y), s, font=font(kind, px), fill=rgb(color), anchor=anchor)

    def width(self, s, size, kind="r"):
        px = max(6, round(size * self.k * SS))
        return font(kind, px).getlength(s) / (self.k * SS)

    def vtext(self, s, x, y, size, color=INK, bg=PAPER):
        """Text reading upward, centred on (x, y)."""
        px = max(6, round(size * self.k * SS))
        f = font("r", px)
        w = int(f.getlength(s)) + 4
        tile = Image.new("RGB", (w, int(px * 1.3)), rgb(bg))
        ImageDraw.Draw(tile).text((w / 2, px * 0.65), s, font=f, fill=rgb(color), anchor="mm")
        tile = tile.rotate(90, expand=True)
        cx, cy = self.xy(x, y)
        self.img.paste(tile, (round(cx - tile.width / 2), round(cy - tile.height / 2)))

    def paste(self, img, x, y, w, h, alpha=1.0):
        x0, y0 = self.xy(x, y)
        x1, y1 = self.xy(x + w, y + h)
        size = (max(1, round(x1 - x0)), max(1, round(y1 - y0)))
        im = img.resize(size, Image.LANCZOS if img.width >= size[0] * 0.6 else Image.NEAREST)
        pos = (round(x0), round(y0))
        if alpha >= 0.999:
            self.img.paste(im, pos)
        elif alpha > 0.001:
            self.img.paste(im, pos, Image.new("L", size, round(255 * alpha)))

    def check(self, x, y, size, color):
        self.line([(x - size * 0.42, y), (x - size * 0.1, y + size * 0.34), (x + size * 0.46, y - size * 0.38)], color, size * 0.2)

    def done(self):
        return self.img.reduce(SS)


def bench(p, title, note, w=W, h=H):
    """Obsidian bench: ruled ground, title, side note."""
    for x in range(0, w, 20):
        p.line([(x + 0.5, 0), (x + 0.5, h)], GRID, 0.5, cap=False)
    for y in range(0, h, 20):
        p.line([(0, y + 0.5), (w, y + 0.5)], GRID, 0.5, cap=False)
    nib(p, 38, 29, 0.5)
    p.text(title, 62, 36, 19, TEXT, "b")
    p.text(note, w - 24, 35, 13, SUB, "m", "rs")


def nib(p, x, y, k):
    """The FigSmith mark: pen nib under a control arc."""
    q = p.at(x - 32 * k, y - 31 * k, k)
    arc = [(lerp(11.5, 52.5, t / 24), 20 - 10.5 * math.sin(math.pi * t / 24)) for t in range(25)]
    q.line(arc, BLUE, 2.4)
    q.disc(11.5, 20, 3, BLUE)
    q.disc(52.5, 20, 3, BLUE)
    q.poly([(32, 13), (48, 35), (40.5, 49), (23.5, 49), (16, 35)], "#2c221d", TEXT, 2.6)
    q.line([(32, 14), (32, 31)], TEXT, 2.2)
    q.disc(32, 35.5, 5.4, ACCENT)
    q.line([(22.5, 54), (41.5, 54)], TEXT, 2.6)


def sheet(p, x, y, w, h):
    p.box(x + 3, y + 4, w, h, 1, "#0b0a09")
    p.box(x, y, w, h, 1, PAPER)


def rulers(p, x, y, w, h, mm_w, mm_h):
    """Millimetre ticks along the top and left of a sheet."""
    s = w / mm_w
    for m in range(0, int(mm_w) + 1):
        if s < 2.4 and m % 5:
            continue
        t = 8 if m % 10 == 0 else 5 if m % 5 == 0 else 3
        p.line([(x + m * s, y - 4), (x + m * s, y - 4 - t)], MUTED, 0.7, cap=False)
    for m in range(0, int(mm_h) + 1):
        if s < 2.4 and m % 5:
            continue
        t = 8 if m % 10 == 0 else 5 if m % 5 == 0 else 3
        p.line([(x - 4, y + m * s), (x - 4 - t, y + m * s)], MUTED, 0.7, cap=False)


# ---------------------------------------------------------------------------
# Bio-primitives
# ---------------------------------------------------------------------------
class Spine:
    """A sampled curve with arc length, upward normals and curvature."""

    def __init__(self, fn, x0, x1, n=420):
        x = np.linspace(x0, x1, n)
        y = np.array([fn(v) for v in x])
        self.p = np.stack([x, y], 1)
        d = np.gradient(self.p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        self.t = d
        self.n = np.stack([d[:, 1], -d[:, 0]], 1)
        step = np.linalg.norm(np.diff(self.p, axis=0), axis=1)
        self.s = np.concatenate([[0], np.cumsum(step)])
        self.length = self.s[-1]
        self.k = -(np.gradient(self.n, axis=0) * self.t).sum(1) / np.gradient(self.s)

    def frame(self, s):
        g = lambda a: np.interp(s, self.s, a)
        return (np.array([g(self.p[:, 0]), g(self.p[:, 1])]), np.array([g(self.t[:, 0]), g(self.t[:, 1])]),
                np.array([g(self.n[:, 0]), g(self.n[:, 1])]))


def half_thickness(h, sigma, k):
    """Cusp guard: the concave leaflet never passes the centre of curvature."""
    kk = sigma * k
    return np.where(kk > 1e-9, np.minimum(h, 0.82 / np.maximum(kk, 1e-9)), h)


def bilayer(p, sp, h, r, gap=None, grow=1.0):
    edge = sp.length * grow * 1.12
    ranges = [(0, gap[0]), (gap[1], sp.length)] if gap else [(0, sp.length)]
    band = "#f1ece1"
    tail = "#a0988a"
    for a, b in ranges:
        m = (sp.s >= a) & (sp.s <= min(b, edge))
        if m.sum() < 2:
            continue
        up = sp.p[m] + sp.n[m] * half_thickness(h, 1, sp.k[m])[:, None]
        dn = sp.p[m] - sp.n[m] * half_thickness(h, -1, sp.k[m])[:, None]
        p.poly([tuple(v) for v in np.concatenate([up, dn[::-1]])], band)
    heads = []
    for sigma in (1, -1):
        for a, b in ranges:
            m = (sp.s >= a) & (sp.s <= b)
            he = half_thickness(h, sigma, sp.k[m])
            q = sp.p[m] + sp.n[m] * (sigma * he)[:, None]
            arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
            n = max(1, round((arc[-1] - 2 * r) / (2.16 * r)))
            for i in range(n + 1):
                v = r + (arc[-1] - 2 * r) * i / n
                s = np.interp(v, arc, sp.s[m])
                if s > edge:
                    continue
                _, t, nn = sp.frame(s)
                c = np.array([np.interp(v, arc, q[:, 0]), np.interp(v, arc, q[:, 1])])
                length = 0.88 * np.interp(v, arc, he) - 0.85 * r
                sway = (((i * 7919) % 13) / 13 - 0.5) * r * 0.5
                for side in (-0.42, 0.42):
                    a0 = c + t * r * side - nn * sigma * r * 0.8
                    a1 = a0 - nn * sigma * length * 0.55 + t * (sway + side * r * 0.5)
                    a2 = a0 - nn * sigma * length
                    p.line([tuple(a0), tuple(a1), tuple(a2)], tail, r * 0.26, cap=False)
                heads.append((c, clamp((edge - s) / (r * 8)) if grow < 1 else 1))
    for c, pop in heads:
        p.disc(c[0], c[1], r * ease(pop), "#6794b8", "#2c4a63", r * 0.2)


def receptor(p, sp, s, h, k, lift=0.0, ligand=1.0):
    """Seven rigid helices. N-terminus faces out, C-terminus faces the cytosol."""
    o, t, n = sp.frame(s)
    o = o + n * lift
    to = lambda x, y: tuple(o + t * x - n * y)
    hh, pitch = h + 1.7 * k, 2.35 * k
    turn = "#6b4a1c"

    def bez(a, b, c, d):
        pts = []
        for i in range(13):
            u = i / 12
            v = [(1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3]
            pts.append(to(sum(w * q[0] for w, q in zip(v, (a, b, c, d))), sum(w * q[1] for w, q in zip(v, (a, b, c, d)))))
        return pts

    for i in range(6):
        up = -1 if i % 2 else 1
        x, d = (i - 2.5) * pitch, up * hh
        bow = up * (4.6 if i == 4 else 2.5) * k
        p.line(bez((x - pitch / 2, d), (x - pitch / 2, d + bow), (x + pitch / 2, d + bow), (x + pitch / 2, d)), turn, 0.42 * k)
    p.line(bez((-3 * pitch, -hh), (-3 * pitch, -hh - 3 * k), (-3.9 * pitch, -hh - 2.2 * k), (-3.7 * pitch, -hh - 4.6 * k)), turn, 0.42 * k)
    p.line(bez((3 * pitch, hh), (3 * pitch, hh + 2.4 * k), (3.5 * pitch, hh + 2 * k), (4.5 * pitch, hh + 2.1 * k)), turn, 0.42 * k)
    for i in range(7):
        x, tilt = (i - 3) * pitch, (1 if i % 2 else -1) * 0.055 * hh
        a, b = to(x + tilt, -hh + 0.8 * k), to(x - tilt, hh - 0.8 * k)
        p.line([a, b], "#6b4a1c", 1.9 * k)
        p.line([a, b], "#d9a24e", 1.4 * k)
        p.line([to(x + tilt - 0.3 * k, -hh + 1.6 * k), to(x - tilt - 0.3 * k, hh - 1.6 * k)], "#f0d3a0", 0.3 * k)
    if ligand > 0:
        y = -hh - 4.4 * k - (1 - ligand) * 12 * k
        pts = [to(0.4 * k + 1.9 * k * math.cos(TAU * i / 6), y + 1.9 * k * math.sin(TAU * i / 6)) for i in range(6)]
        p.poly(pts, ACCENT, "#7c3320", 0.3 * k)


def helix(p, sp, amp, pitch, width, phase, grow=1.0):
    """Right-handed B-DNA: 130 degree strand offset, 10.5 bp per turn."""
    off = math.radians(130)
    shown = sp.length * clamp(grow)

    def at(s, ph):
        o, _, n = sp.frame(s)
        a = TAU * s / pitch + phase + ph
        # Normal points up and z toward the viewer, so the near strand descends.
        return o - n * amp * math.sin(a), math.cos(a)

    strands = [("#de7454", "#8a3a24", "#eab7a5", 0), ("#6794b8", "#2c4a63", "#a9c3d7", off)]
    samples = np.arange(0, shown + 0.01, pitch / 60)

    def layer(front):
        for near, edge, far, ph in strands:
            run = []
            runs = []
            for s in samples:
                q, z = at(s, ph)
                if (z >= 0) == front:
                    run.append(tuple(q))
                elif run:
                    run.append(tuple(q))
                    runs.append(run)
                    run = []
            if run:
                runs.append(run)
            for pts in runs:
                if front:
                    p.line(pts, PAPER, width * 1.9)
                p.line(pts, edge, width * (1.28 if front else 1.0))
                p.line(pts, near if front else far, width * (0.86 if front else 0.62))

    layer(False)
    rung = pitch / 10.5
    for i, s in enumerate(np.arange(rung / 2, shown, rung)):
        a, b = at(s, 0)[0], at(s, off)[0]
        m = (a + b) / 2
        gc = (i * 5 + 1) % 3 == 0
        p.line([tuple(a), tuple(m)], "#8c867c" if gc else "#d9a24e", width * 0.5, cap=False)
        p.line([tuple(m), tuple(b)], "#3e6b8e" if gc else "#c9bfae", width * 0.5, cap=False)
    layer(True)


# ---------------------------------------------------------------------------
# Raster panels and plots
# ---------------------------------------------------------------------------
@lru_cache(64)
def confocal(seed, a, b, w=640, h=300):
    """Additive two-channel field. The lower-right corner stays dark for the bar."""
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ch = np.zeros((2, h, w), np.float32)
    u = w / 100
    cells = []
    for _ in range(900):
        c = (r.uniform(0, 100), r.uniform(0, 100 * h / w), r.uniform(8, 12), r.uniform(0, math.pi))
        if c[0] > 64 and c[1] > 72 * h / w:
            continue
        if all(math.hypot(c[0] - q[0], c[1] - q[1]) > (c[2] + q[2]) for q in cells):
            cells.append(c)
        if len(cells) >= 11:
            break
    for i, (cx, cy, cr, ang) in enumerate(cells):
        dx, dy = xx / u - cx, yy / u - cy
        ca, sa = math.cos(ang), math.sin(ang)
        q = np.hypot((dx * ca + dy * sa) / (cr * 1.22), (-dx * sa + dy * ca) / (cr * 0.95))
        body = np.clip((1.02 - q) * 7, 0, 1)
        th = np.arctan2(dy, dx)
        weave = 0.5 + 0.5 * np.sin(th * 23 + q * 7 + i) * np.sin(th * 9 - q * 11)
        ch[0] += body * (0.2 + 0.5 * weave * np.clip(q * 1.3, 0, 1))
        ch[1] += np.clip((0.44 - q) * 12, 0, 1) * 0.62
        for _ in range(20 if i % 3 == 0 else 9):
            t, d = r.uniform(0, TAU), cr * r.uniform(0.5, 0.95)
            rr = np.hypot(dx - math.cos(t) * d, dy - math.sin(t) * d * 0.85)
            ch[1] += np.clip((r.uniform(0.6, 1.1) - rr) * 3, 0, 1) * 0.95
    col = np.array([rgb(a), rgb(b)], np.float32) / 255
    img = np.clip(ch.transpose(1, 2, 0), 0, 1) @ col
    return Image.fromarray((np.clip(img, 0.022, 1) * 255).astype(np.uint8))


@lru_cache(8)
def histology(px, ratio=2.13):
    k = 3
    im = Image.new("RGB", (px * k, round(px * k / ratio)), "#f3dde6")
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(88)
    u = px * k / 100
    for j in range(int(100 / ratio / 7) + 2):
        for i in range(15):
            x, y = (i * 7.3 + (j % 2) * 3.6 + r.uniform(-1, 1)) * u, (j * 7 + r.uniform(-1, 1)) * u
            a, b = r.uniform(3.4, 4.1) * u, r.uniform(3.1, 3.7) * u
            d.ellipse((x - a, y - b, x + a, y + b), fill=["#e3a9c2", "#dc9ab8", "#e9b9cd"][r.integers(3)], outline="#c47a9d", width=max(1, int(0.3 * u)))
            n = r.uniform(1.3, 1.9) * u
            x, y = x + r.uniform(-0.5, 0.5) * u, y + r.uniform(-0.5, 0.5) * u
            d.ellipse((x - n, y - n * 0.86, x + n, y + n * 0.86), fill="#5b4590" if r.random() > 0.25 else "#43306f")
    return im.reduce(k)


def panel_title(p, b, letter, title, letter_px=15, size=12.5):
    p.text(letter, b[0], b[1] + 11, letter_px, INK, "b")
    if title:
        p.text(title, b[0] + p.width(letter, letter_px, "b") + 7, b[1] + 11, size, INK)


def dose_panel(p, b, letter, size=12.5, letter_px=15, title="Dose response"):
    x, y, w, h = b
    ax, ay = x + size * 1.5 + 8, y + 24
    aw, ah = x + w - ax - 4, y + h - size * 1.6 - 5 - ay
    p.line([(ax, ay), (ax, ay + ah), (ax + aw, ay + ah)], INK, 1)
    p.text("Dose (log₁₀ µM)", ax + aw / 2, ay + ah + size * 1.45, size, INK, anchor="ms")
    p.vtext("Response (%)", x + size * 0.62, ay + ah / 2, size)
    for i, (mid, col, name, top) in enumerate([(0.62, "#0072B2", "Vehicle", 0.34), (0.4, "#D55E00", "Drug", 0.9)]):
        f = lambda t: ay + ah * (1 - 0.06 - top * 0.86 / (1 + math.exp(-(t - mid) * 13)))
        p.line([(ax + t / 50 * aw, f(t / 50)) for t in range(1, 50)], col, 1.8)
        for t in np.arange(0.08, 1, 0.14):
            p.disc(ax + t * aw, f(t), 3, col)
        p.text(name, ax + 7, ay + 2 + size * (1 + i * 1.3), size, col, "b")
    panel_title(p, b, letter, title, letter_px)


def bar_panel(p, b, letter, letter_px=15, grow=1.0):
    x, y, w, h = b
    size = 12.5
    ax, ay = x + size * 1.5 + 8, y + 24
    aw, ah = x + w - ax - 4, y + h - size * 1.6 - 5 - ay
    r = np.random.default_rng(7)
    for i, (name, v, col) in enumerate([("Mock", 0.24, "#d8d2c6"), ("CAR", 0.46, "#a9c3d7"), ("AND", 0.88, "#0072B2")]):
        cx, bw = ax + aw * (i + 0.6) / 3.2, aw / 5
        bh = ah * v * grow
        p.box(cx - bw / 2, ay + ah - bh, bw, bh, 0, col, INK, 0.9)
        for j in range(4):
            p.disc(cx + (j - 1.5) * bw * 0.2, ay + ah - bh + r.uniform(-6, 6), 2.6, PAPER, INK, 0.9)
        p.text(name, cx, ay + ah + size * 1.3, size, INK, anchor="ms")
    p.line([(ax, ay), (ax, ay + ah), (ax + aw, ay + ah)], INK, 1)
    p.vtext("Lysis (%)", x + size * 0.62, ay + ah / 2, size)
    panel_title(p, b, letter, "Cytotoxicity", letter_px)


def scope_panel(p, b, letter, letter_px=15, title="Confocal", seed=12, channels=SAFE, bar=1.0):
    x, y, w, h = b
    im = confocal(seed, *channels)
    ih = h - 20
    crop = im.crop((0, 0, min(im.width, round(im.height * w / ih)), im.height)) if w / ih < im.width / im.height else im.crop((0, im.height - round(im.width * ih / w), im.width, im.height))
    p.paste(crop, x, y + 20, w, ih)
    if bar > 0:
        p.box(x + w - 12 - 44 * bar, y + h - 11, 44 * bar, 3, 0, PAPER)
        if bar > 0.7:
            p.text("20 µm", x + w - 34, y + h - 15, 11.5, PAPER, anchor="ms")
    panel_title(p, b, letter, title, letter_px)


def membrane_panel(p, b, letter, letter_px=15, k=None, title="Receptor docking"):
    x, y, w, h = b
    k = k or clamp(w / 82, 1.6, 3.3)
    cy = y + h * 0.58
    sp = Spine(lambda v: cy - 7 * math.sin((v - x) / w * math.pi), x + 4, x + w - 4, 260)
    s = sp.length * 0.58
    bilayer(p, sp, 4.1 * k, 1.05 * k, (s - 8.9 * k, s + 8.9 * k))
    receptor(p, sp, s, 4.1 * k, k)
    panel_title(p, b, letter, title, letter_px)


def map_panel(p, b, letter, letter_px=15):
    """Circular construct map with four annotated features."""
    x, y, w, h = b
    cx, cy, r = x + w / 2, y + 20 + (h - 20) / 2, min(w * 0.3, (h - 46) / 2)
    ring = lambda a0, a1, q: [(cx + q * math.cos(a), cy + q * math.sin(a)) for a in np.linspace(a0, a1, 40)]
    p.line(ring(0, TAU, r), INK, 1.4)
    for a0, a1, col in [(-2.2, -0.7, "#8fb0a2"), (-0.45, 0.75, "#d9a24e"), (1.1, 2.2, "#6794b8"), (2.6, 3.7, "#de7454")]:
        p.poly(ring(a0, a1, r + 4) + ring(a1, a0, r - 4), col)
    p.text("pCAR", cx, cy, 13, INK, "b", "ms")
    p.text("8.4 kb", cx, cy + 16, 12, SOFT, anchor="ms")
    panel_title(p, b, letter, "Construct", letter_px)


# ---------------------------------------------------------------------------
# Demo 1: bio-primitives and the icon library
# ---------------------------------------------------------------------------
@lru_cache(4)
def icon_cells(name):
    im = Image.open(GUIDE / f"{name}-library-sample.png").convert("RGB")
    return [im.crop((c * 200 + 8, r * 228 + 4, c * 200 + 192, r * 228 + 188)) for r in range(4) for c in range(6)]


BIO_PICK = [0, 4, 11, 9, 13, 12, 16, 10, 18, 20, 19, 5]
CHEM_PICK = [0, 9, 8, 12, 16, 21, 11, 10, 18, 7, 2, 23]


def scene_bioprimitives(p, t):
    """t runs 0 to 1 and meets itself at the ends."""
    f = facts()
    bench(p, "Membranes and DNA from equations", "crates/figsmith-bio")
    sheet(p, 24, 58, 578, 458)
    bend = 40 * math.sin(TAU * t)
    cy = 168
    sp = Spine(lambda x: cy + 8 * math.sin(x / 92) - bend * math.exp(-((x - 205) / 62) ** 2), 44, 582, 460)
    s = float(np.interp(440, sp.p[:, 0], sp.s))
    k = 3.5
    bilayer(p, sp, 15.5, 3.85, (s - 32.5, s + 32.5))
    receptor(p, sp, s, 15.5, k)
    p.text("a", 40, 82, 16, INK, "b")
    p.text("Lipid bilayer, 7-TM receptor docked", 58, 82, 14, INK)
    i = int(np.argmin(np.abs(sp.p[:, 0] - 205)))
    rad = 1 / max(abs(sp.k[i]), 1e-4)
    p.text("nearly flat" if rad > 400 else f"bend radius {rad / 3.16:.0f} mm", 586, 82, 12.5, "#a8452a", "m", "rs")
    p.line([(40, 268), (586, 268)], RULE, 1)
    p.text("b", 40, 292, 16, INK, "b")
    p.text("Right-handed B-DNA", 58, 292, 14, INK)
    p.text("10.5 bp per turn", 586, 292, 12.5, "#2f5878", "m", "rs")
    dna = Spine(lambda x: 392 + 9 * math.sin(TAU * t + x / 150), 44, 582, 300)
    helix(p, dna, 42, 168, 6.2, -TAU * t)
    p.text("130° strand offset: one wide groove, one narrow", 313, 494, 13, SOFT, anchor="ms")

    x0, y0 = 626, 58
    p.text(f"{f['web_icons']:,}", x0, y0 + 27, 34, TEXT, "b")
    p.text("web icons, biology and chemistry", x0, y0 + 50, 14.5, SUB)
    bio, chem = icon_cells("bio"), icon_cells("chem")
    size, gap = 96, 11
    for n in range(12):
        x, y = x0 + (n % 3) * (size + gap), y0 + 66 + (n // 3) * 92
        d = (n % 3 + n // 3) * 0.018
        a = smooth((t - 0.3 - d) / 0.07) - smooth((t - 0.8 - d) / 0.07)
        p.box(x, y, size, 82, 5, PAPER)
        for im, alpha in ((bio[BIO_PICK[n]], 1 - a), (chem[CHEM_PICK[n]], a)):
            if alpha > 0.01:
                p.paste(im, x + 10, y + 3, 76, 76, alpha if a not in (0, 1) else 1)
    p.text(f"{f['entries']:,} entries across {f['packs']} packs", x0, 514, 14.5, SUB)


# ---------------------------------------------------------------------------
# Demo 2: companion apps to journal plate
# ---------------------------------------------------------------------------
APPS = [("pStash", "Construct map", "#8fb0a2"), ("SigCurve", "Dose response", "#D55E00"),
        ("FlowCyto", "Lysis gates", "#0072B2"), ("Pixelogy", "Confocal panel", "#E69F00")]
PRESETS = [("nature-2col", 183, 247, "abcd", 15), ("science-3col", 184, 225, "ABCD", 17), ("cell-2col", 174, 234, "ABCD", 20)]
DRAW = [lambda p, b, l, s: map_panel(p, b, l, s), lambda p, b, l, s: dose_panel(p, b, l, 12.5, s),
        lambda p, b, l, s: bar_panel(p, b, l, s), lambda p, b, l, s: scope_panel(p, b, l, s)]


def scene_plate(p, t):
    sec = t * 9.0
    bench(p, "Linked panels on a journal grid", "positions in mm")
    k = smooth((sec - 4.3) / 0.45) + smooth((sec - 6.1) / 0.45)
    lo, hi = PRESETS[int(k)], PRESETS[min(2, int(k) + 1)]
    u = k - int(k)
    mm = lerp(lo[1], hi[1], u)
    name = (hi if u > 0.5 else lo)
    fade = 1 - smooth((sec - 8.45) / 0.5)
    s = 660 / 184
    px, py, pw, ph = 262, 92, mm * s, 404
    sheet(p, px, py, pw, ph)
    rulers(p, px, py, pw, ph, mm, ph / s)
    m = 5 * s
    cw, ch = (pw - 3 * m) / 2, (ph - 3 * m) / 2
    slots = [(px + m + (i % 2) * (cw + m), py + m + (i // 2) * (ch + m), cw, ch) for i in range(4)]
    for b in slots:
        p.box(*b, 2, None, "#d9d4c9", 1)
    p.text("Companion apps", 24, 84, 14.5, TEXT, "b")
    moving = []
    for i, (app, what, col) in enumerate(APPS):
        y = 98 + i * 101
        start = 0.35 + i * 0.72
        fly = smooth((sec - start) / 0.62)
        on = fly > 0.02 and fade > 0.5
        p.box(24, y, 202, 88, 6, LIFT if on else PANEL, ACCENT if 0.02 < fly < 0.99 else RIM, 1.2)
        p.disc(44, y + 24, 6, col)
        p.text(app, 58, y + 29, 15.5, TEXT, "b")
        p.text(what, 38, y + 51, 13.5, SUB)
        if fly > 0.98 and fade > 0.5:
            p.check(44, y + 69, 11, GREEN)
            p.text("linked", 56, y + 73.5, 13, GREEN, "m")
        else:
            p.text("vector panel", 38, y + 73.5, 13, MUTED, "m")
        if fly > 0:
            b = slots[i]
            sx, sy = 40, y + 8
            q = lerp(0.3, 1, fly)
            moving.append((i, fly, lerp(sx, b[0], fly), lerp(sy, b[1], fly) - 26 * math.sin(math.pi * fly), q, b))
    letters, letter_px = name[3], name[4]
    for i, fly, x, y, q, b in moving:
        layer = p.at(x, y, q)
        if fly < 1:
            layer.box(-8, -6, b[2] + 16, b[3] + 12, 4, PAPER, ACCENT, 2)
        else:
            layer.box(-1, -1, b[2] + 2, b[3] + 2, 0, PAPER)
        DRAW[i](layer, (0, 0, b[2], b[3]), letters[i], letter_px)
        snap = clamp((sec - (0.35 + i * 0.72 + 0.62)) / 0.5)
        if 0 < snap < 1:
            p.box(b[0] - 3, b[1] - 3, b[2] + 6, b[3] + 6, 3, None, mix(ACCENT, PAPER, snap), 2.4)
    if fade < 1:
        veil = Image.new("RGB", p.img.size, rgb(PAPER))
        x0, y0 = [round(v) for v in p.xy(px, py)]
        x1, y1 = [round(v) for v in p.xy(px + pw, py + ph)]
        p.img.paste(veil.crop((x0, y0, x1, y1)), (x0, y0), Image.new("L", (x1 - x0, y1 - y0), round(255 * (1 - fade))))
        for b in slots:
            p.box(*b, 2, None, mix("#d9d4c9", PAPER, fade), 1)
    p.text(f"{name[0]}  ·  {round(mm)} mm", px, 74, 14, TEXT, "mb")
    case = "lowercase" if name[3][0] == "a" else "uppercase"
    p.text(f"5 mm gutters, {case} letters", 936, 74, 13, SUB, "m", "rs")
    p.text("Panels stay linked to their source files. Changing the preset lays the plate out again.", 262, 522, 13, SUB)


# ---------------------------------------------------------------------------
# Demo 3: preflight
# ---------------------------------------------------------------------------
# rule, on-screen problem, how it clears, whether audit --fix does it unaided
FINDINGS = [
    ("FIG-001", "Labels at 3.2 pt", "--fix set 6.0 pt", True),
    ("FIG-003", "Inset at 72 DPI", "relinked at 300 DPI", False),
    ("FIG-004", "Red and green channels", "okabe-ito theme", False),
    ("FIG-009", "No scale bar", "bar calibrated", False),
    ("FIG-013", "Panels c and d match", "correct field linked", False),
]
FIX_AT = [4.5, 5.5, 6.2, 6.9, 7.6]


def tag(p, x, y, label, color, right=False):
    w = p.width(label, 12.5, "b") + 14
    x = x - w if right else x
    p.box(x, y, w, 21, 3, color)
    p.text(label, x + 7, y + 15, 12.5, PAPER, "b")


def scene_reviewer(p, t):
    sec = t * 10.5
    bench(p, "Reviewer #2 preflight", "FIG-001 to FIG-015")
    flag = [ramp(sec, 0.5 + i * 0.45, 0.25) for i in range(5)]
    done = [smooth((sec - a) / 0.35) for a in FIX_AT]
    clear = smooth((sec - 9.9) / 0.5)
    sx, sy, sw, sh = 24, 58, 600, 400
    sheet(p, sx, sy, sw, sh)
    cw, ch = 274, 178
    P = [(sx + 17 + (i % 2) * (cw + 18), sy + 13 + (i // 2) * (ch + 16), cw, ch) for i in range(4)]

    size = lerp(5.6, 12.5, done[0])
    dose_panel(p, P[0], "a", size)
    x, y, w, h = P[1]
    low, high = histology(84), histology(700)
    for im, a in ((low, 1), (high, done[1])):
        p.paste(im.resize((im.width * 9, im.height * 9), Image.NEAREST) if im.width < 200 else im, x, y + 20, w, h - 20, a)
    for im, a in ((low, 1), (high, done[1])):
        q = im.crop((round(im.width * 0.3), round(im.height * 0.3), round(im.width * 0.3) + max(4, im.width // 16), round(im.height * 0.3) + max(4, im.width // 16)))
        p.paste(q.resize((q.width * 30, q.height * 30), Image.NEAREST) if q.width < 20 else q, x + w - 72, y + h - 72, 66, 66, a)
    p.box(x + w - 73, y + h - 73, 68, 68, 0, None, PAPER, 2.2)
    p.box(x + w - 73, y + h - 73, 25, 21, 0, PAPER)
    p.text("4×", x + w - 68, y + h - 57, 13, INK, "b")
    panel_title(p, P[1], "b", "Histology")
    for i, (letter, name) in enumerate((("c", "Vehicle"), ("d", "Drug"))):
        b = P[2 + i]
        scope_panel(p, b, letter, title=name, channels=TRAP, bar=0)
        bb = (b[0], b[1] + 20, b[2], b[3] - 20)
        crop = lambda im: im.crop((0, im.height - round(im.width * bb[3] / bb[2]), im.width, im.height)) if im.width / im.height < bb[2] / bb[3] else im.crop((0, 0, round(im.height * bb[2] / bb[3]), im.height))
        p.paste(crop(confocal(12, *SAFE)), *bb, done[2])
        if i:
            p.paste(crop(confocal(57, *SAFE)), *bb, done[4])
        if done[3] > 0:
            p.box(b[0] + b[2] - 12 - 44 * done[3], b[1] + b[3] - 11, 44 * done[3], 3, 0, PAPER)
            if done[3] > 0.7:
                p.text("20 µm", b[0] + b[2] - 34, b[1] + b[3] - 15, 11.5, PAPER, anchor="ms")

    def mark(i, r, tx, ty, right=False):
        fresh = clamp(1 - (sec - FIX_AT[i] - 1.1) / 0.4) if done[i] > 0.5 else 1
        if flag[i] <= 0.3 or fresh <= 0.3 or clear > 0.5:
            return
        ok = done[i] > 0.5
        c = "#2d7a5f" if ok else "#b83a3a"
        pop = (1 - flag[i]) * 8
        p.box(r[0] - pop, r[1] - pop, r[2] + 2 * pop, r[3] + 2 * pop, 3, None, c, 2.4)
        tag(p, tx, ty, FINDINGS[i][0], c, right)

    a, b, c, d = P
    mark(0, (a[0] - 4, a[1] + a[3] - 26, a[2] + 4, 30), a[0] + a[2], a[1] + a[3] - 50, True)
    mark(1, (b[0], b[1] + 20, b[2], b[3] - 20), b[0] + 7, b[1] + 27)
    mark(2, (c[0], c[1] + 20, c[2], c[3] - 20), c[0] + 7, c[1] + 27)
    mark(3, (c[0] + c[2] - 64, c[1] + c[3] - 32, 58, 27), c[0] + c[2] - 6, c[1] + c[3] - 57, True)
    mark(4, (d[0], d[1] + 20, d[2], d[3] - 20), d[0] + 7, d[1] + 27)

    # Findings column and score
    x0 = 646
    open_now = sum(1 for i in range(5) if flag[i] > 0.5 and done[i] <= 0.5) if clear < 0.5 else 0
    score = 100 - 10 * open_now
    ran = flag[0] > 0.5 and clear < 0.5
    good = ran and open_now == 0
    col = GREEN if good else RED if ran else MUTED
    p.box(x0, 58, 290, 84, 7, mix(col, WELL, 0.86), mix(col, WELL, 0.45), 1.4)
    if ran:
        p.text(f"{score}", x0 + 18, 117, 46, TEXT, "b")
        p.text("/ 100", x0 + 26 + p.width(f"{score}", 46, "b"), 117, 19, SUB)
        p.text("PASS" if good else "BLOCKED", x0 + 272, 117, 21, col, "b", "rs")
    else:
        p.text("Checking", x0 + 18, 109, 24, SUB, "b")
    for i, (rule, bad, fixed, auto) in enumerate(FINDINGS):
        y = 154 + i * 61
        if flag[i] <= 0.02 or clear > 0.5:
            p.box(x0, y, 290, 53, 6, None, "#2a2722", 1)
            p.text(rule, x0 + 34, y + 32, 14, "#5b564e", "mb")
            p.disc(x0 + 18, y + 27, 4, "#3a362f")
            continue
        ok = done[i] > 0.5
        c = GREEN if ok else RED
        p.box(x0, y, 290, 53, 6, mix(c, WELL, lerp(0.9, 0.84, flag[i])), mix(c, WELL, 0.5), 1.2)
        if ok:
            p.check(x0 + 18, y + 26, 13, GREEN)
        else:
            p.disc(x0 + 18, y + 26, 5, RED)
        p.text(rule, x0 + 34, y + 22, 14, TEXT, "mb")
        p.text(("automatic" if auto else "author") if ok else "", x0 + 278, y + 22, 12.5, MUTED if not auto else GREEN, "m", "rs")
        p.text(fixed if ok else bad, x0 + 34, y + 42, 14, SUB)

    # Command line
    cmd = "figsmith audit figure2.figsmith --fix"
    p.box(24, 474, 912, 44, 6, "#0f0e0d", RIM, 1.2)
    p.text("$", 40, 501, 15, ACCENT, "mb")
    typed = cmd[:int(clamp((sec - 3.0) / 1.1) * len(cmd))] if clear < 0.5 else ""
    p.text(typed, 58, 501, 15, TEXT, "m")
    if sec < 4.4 and int(sec * 3) % 2 == 0:
        cx = 58 + p.width(typed, 15, "m")
        p.box(cx + 2, 488, 8, 17, 0, SUB)
    if sec > 4.75 and clear < 0.5:
        msg = "5 checks clear" if good else ("1 fixed, author resolves the rest")
        p.text(msg, 922, 501, 14, GREEN if good else AMBER, "m", "rs")


# ---------------------------------------------------------------------------
# Demo 4: Motion Studio
# ---------------------------------------------------------------------------
TRACKS = [("Camera", [0.02, 0.3, 0.92], SUB), ("Agonist", [0.06, 0.24], ACCENT), ("Receptor", [0.24, 0.36], "#d9a24e"),
          ("Cascade", [0.36, 0.5, 0.62], BLUE), ("Transcript", [0.64, 0.84], GREEN)]


def stage(p, x, y, w, h, q):
    """A receptor-to-nucleus mechanism at timeline position q."""
    sheet(p, x, y, w, h)
    bind, act, go, rna = ramp(q, 0.06, 0.18), ramp(q, 0.24, 0.12), clamp((q - 0.36) / 0.26), clamp((q - 0.64) / 0.2)
    sp = Spine(lambda v: y + 82 - 9 * math.sin((v - x) / w * math.pi), x + 8, x + w - 8, 380)
    k = 2.7
    s = float(np.interp(x + 150, sp.p[:, 0], sp.s))
    bilayer(p, sp, 11, 2.85, (s - 25, s + 25))
    receptor(p, sp, s, 11, k, ligand=clamp(0.15 + 0.85 * bind) if q > 0.02 else 0.15)
    p.text("Extracellular", x + 14, y + 22, 12.5, SOFT)
    p.text("Agonist", x + 166, y + 44 - (1 - bind) * 22, 13, INK)
    gx, gy = x + 150, y + 126
    p.ellipse(gx + 22, gy + 5, 14, 11, 0, "#c9d9d1", "#2c5a48", 1)
    p.ellipse(gx, gy, 20, 13, -0.12, mix("#c3d2de", "#3e6b8e", act), "#22405a", 1)
    p.text("Gα", gx, gy + 5, 13, mix(INK, PAPER, act), "b", "ms")
    nodes = [(x + 238, y + 152, "AC"), (x + 306, y + 176, "PKA"), (x + 376, y + 200, "CREB")]
    prev = (gx + 38, gy + 9)
    for i, (nx, ny, name) in enumerate(nodes):
        local = clamp(go * 3 - i)
        tip = (nx - 27, ny - 5)
        if local > 0:
            head = (lerp(prev[0], tip[0], local), lerp(prev[1], tip[1], local))
            p.line([prev, head], INK, 1.7)
            ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
            p.poly([(head[0] + 7 * math.cos(ang), head[1] + 7 * math.sin(ang)), (head[0] + 5 * math.cos(ang + 2.3), head[1] + 5 * math.sin(ang + 2.3)), (head[0] + 5 * math.cos(ang - 2.3), head[1] + 5 * math.sin(ang - 2.3))], INK)
        lit = smooth((go * 3 - i - 0.8) / 0.2)
        p.box(nx - 24, ny - 14, 48, 28, 14, mix("#ece7dc", "#de7454", lit), mix("#a0988a", "#7c3320", lit), 1.2)
        p.text(name, nx, ny + 5, 13, mix(SOFT, "#1b0f0a", lit), "b", "ms")
        prev = (nx + 25, ny + 5)
    nxc, nyc = x + w - 92, y + h - 56
    p.ellipse(nxc, nyc, 84, 49, 0, "#edf2f6", "#3e6b8e", 1.6)
    p.text("Nucleus", nxc, nyc - 58, 12.5, "#2f5878")
    dna = Spine(lambda v: nyc + 6, nxc - 66, nxc + 66, 120)
    helix(p, dna, 9, 44, 2.3, 0.6)
    if go >= 1:
        p.line([(nodes[-1][0] + 25, nodes[-1][1] + 4), (nxc - 76, nyc + 2)], INK, 1.7)
    if rna > 0:
        pts = [(nxc - 20 + v * 1.5, nyc - 10 - 4 * math.sin(v / 5.0)) for v in range(0, int(50 * rna) + 1, 2)]
        p.line(pts, GREEN, 2.4)
        if rna > 0.6:
            p.text("mRNA", nxc + 4, nyc - 21, 13, "#2d6a4f", "b", "ms")
    p.text("Cytosol", x + 14, y + h - 14, 12.5, SOFT)


def scene_motion(p, t):
    sec = t * 9.0
    q = clamp(sec / 5.2)
    bench(p, "Motion Studio", "one file, still and animated")
    stage(p, 24, 58, 600, 278, q if sec < 8.5 else lerp(1, 0, smooth((sec - 8.5) / 0.5)))
    tx, ty, tw = 124, 364, 500
    p.box(24, 350, 600, 166, 7, PANEL, RIM, 1.2)
    for i in range(0, 9):
        x = tx + tw * i / 8 - (16 if i == 8 else 0)
        if i < 8:
            p.text(f"{i}s", x, ty + 7, 12, MUTED, "m")
    back = smooth((sec - 8.5) / 0.5)
    head = q * (1 - back)
    for i, (name, keys, col) in enumerate(TRACKS):
        y = ty + 28 + i * 25
        p.text(name, 38, y + 5, 13.5, SUB)
        p.line([(tx, y), (tx + tw - 18, y)], "#37332c", 1.2)
        span = tw - 18
        p.line([(tx + keys[0] * span, y), (tx + keys[-1] * span, y)], mix(col, PANEL, 0.45), 5)
        for key in keys:
            kx = tx + key * span
            hot = head >= key
            r = 6.4 if abs(head - key) < 0.02 else 5.2
            p.poly([(kx, y - r), (kx + r, y), (kx, y + r), (kx - r, y)], col if hot else PANEL, col, 1.5)
    hx = tx + head * (tw - 18)
    p.line([(hx, ty + 10), (hx, 508)], ACCENT, 1.8)
    p.poly([(hx - 6, ty + 8), (hx + 6, ty + 8), (hx, ty + 17)], ACCENT)

    x0 = 646
    p.text("From the timeline", x0, 74, 15.5, TEXT, "b")
    rows = [("MP4", "talk, 16:9", 5.3, 1.4), ("WebP", "web page", 5.5, 1.5), ("GIF", "social, 1:1", 5.7, 1.6)]
    still = [("PDF", "183 mm, Type 42", 6.4, 0.9), ("TIFF", "300 to 600 DPI", 6.6, 1.0)]
    show = 1 - back

    def row(y, name, what, start, length):
        v = smooth((sec - start) / length) * (1 if back < 0.5 else 0)
        p.box(x0, y, 290, 58, 6, PANEL, mix(GREEN, WELL, 0.45) if v >= 1 else RIM, 1.2)
        p.text(name, x0 + 16, y + 27, 17, TEXT, "b")
        p.text(what, x0 + 80, y + 26, 14, SUB)
        p.box(x0 + 16, y + 40, 258, 5, 2.5, "#37332c")
        if v > 0.02:
            p.box(x0 + 16, y + 40, 258 * v, 5, 2.5, GREEN if v >= 1 else ACCENT)
        if v >= 1 and show > 0.5:
            p.check(x0 + 264, y + 22, 13, GREEN)

    for i, r in enumerate(rows):
        row(88 + i * 66, *r)
    p.text("From the still figure", x0, 316, 15.5, TEXT, "b")
    for i, r in enumerate(still):
        row(330 + i * 66, *r)
    p.text("Animating never changes the printed page.", x0, 484, 13.5, SUB)
    p.text("WebM export is also available.", x0, 505, 13.5, MUTED)


# ---------------------------------------------------------------------------
# Walkthrough video: title, four demos, close. Drawn at 960 x 540, scaled 4/3.
# ---------------------------------------------------------------------------
VIDEO_FPS = 30
SEGMENTS = [  # start, end, scene, from t, to t
    (0.0, 2.4, "title", 0.0, 1.0),
    (2.4, 5.3, "bioprimitives", 0.08, 0.50),
    (5.3, 9.0, "plate", 0.05, 0.78),
    (9.0, 13.6, "reviewer", 0.20, 0.90),
    (13.6, 17.0, "motion", 0.20, 0.93),
    (17.0, 19.6, "close", 0.0, 1.0),
]
VIDEO_LENGTH = SEGMENTS[-1][1]
DISSOLVE = 0.3


def dark_bench(p):
    for x in range(0, W, 20):
        p.line([(x + 0.5, 0), (x + 0.5, H)], GRID, 0.5, cap=False)
    for y in range(0, H, 20):
        p.line([(0, y + 0.5), (W, y + 0.5)], GRID, 0.5, cap=False)


def scene_title(p, t):
    dark_bench(p)
    p.box(60, 64, 54, 54, 12, "#1d1b18", "#332f2a", 1.2)
    nib(p, 87, 91, 0.72)
    p.text("FigSmith", 57, 212, 76, TEXT, "b")
    p.text("Biology figures, drawn", 60, 266, 28, TEXT)
    p.text("at print size.", 60, 300, 28, TEXT)
    p.text("Guide walkthrough", 60, 470, 15.5, SUB)
    x0, y0, w, h = 462, 48, 450, 444
    sheet(p, x0, y0, w, h)
    rulers(p, x0, y0, w, h, w / 3.6, h / 3.6)
    a = 0.55 + 1.1 * t
    sp = Spine(lambda x: 168 - 30 * math.sin((x - x0) / 76 + a), x0 + 20, x0 + w - 20, 380)
    s = float(np.interp(x0 + 178, sp.p[:, 0], sp.s))
    bilayer(p, sp, 13.5, 3.5, (s - 29, s + 29))
    receptor(p, sp, s, 13.5, 3.1)
    helix(p, Spine(lambda x: 372, x0 + 26, x0 + w - 26, 200), 35, 132, 5, -TAU * 0.4 * t)
    p.text("7-TM receptor in a curved bilayer", x0 + w / 2, 262, 14, SOFT, anchor="ms")
    p.text("B-DNA, 10.5 bp per turn", x0 + w / 2, 446, 14, SOFT, anchor="ms")


def scene_close(p, t):
    f = facts()
    dark_bench(p)
    nib(p, 92, 92, 0.9)
    p.text("FigSmith", 134, 110, 46, TEXT, "b")
    cells = [(f"{f['web_icons']:,}", "web icons"), (str(f["templates"]), "templates"), (str(f["presets"]), "journal and card presets"),
             (str(f["tools"]), "MCP tools"), ("15", "preflight checks, FIG-001 to FIG-015"), (f"{f['entries']:,}", f"entries across {f['packs']} packs")]
    for i, (big, small) in enumerate(cells):
        x, y = 62 + (i % 3) * 290, 164 + (i // 3) * 134
        v = ramp(t, 0.03 + i * 0.045, 0.16)
        p.line([(x, y), (x + 258 * v, y)], ACCENT, 2)
        p.text(big, x, y + 58, 46, mix(WELL, TEXT, v), "b")
        p.text(small, x, y + 86, 15.5, mix(WELL, SUB, v))
    p.text("Desktop, browser and command line. MIT licensed. Works offline.", 62, 470, 18, TEXT)


SCENES = {"bioprimitives": scene_bioprimitives, "plate": scene_plate, "reviewer": scene_reviewer,
          "motion": scene_motion, "title": scene_title, "close": scene_close}


def render(job):
    name, t, scale = job
    p = Pen(round(W * scale), round(H * scale))
    SCENES[name](p.at(0, 0, scale), t)
    return p.done()


def video_frame(i):
    now = i / VIDEO_FPS
    k = next((n for n, s in enumerate(SEGMENTS) if now < s[1]), len(SEGMENTS) - 1)

    def shot(n):
        a, b, name, t0, t1 = SEGMENTS[n]
        return render((name, lerp(t0, t1, clamp((now - a) / (b - a))), 4 / 3))

    im = shot(k)
    if k and now - SEGMENTS[k][0] < DISSOLVE:
        im = Image.blend(shot(k - 1), im, smooth((now - SEGMENTS[k][0]) / DISSOLVE))
    return im


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
DEMOS = {
    "bioprimitives": ("demo-bioprimitives-icons.webp", 8.0),
    "plate": ("demo-journal-plate-handoff.webp", 9.0),
    "reviewer": ("demo-reviewer2-autofix.webp", 10.5),
    "motion": ("demo-motion-studio-export.webp", 9.0),
}


def contact(frames, labels, path, cols=3):
    w, h = 640, 360
    rows = math.ceil(len(frames) / cols)
    board = Image.new("RGB", (cols * (w + 8) + 8, rows * (h + 30) + 8), "#4a463f")
    d = ImageDraw.Draw(board)
    for i, (im, label) in enumerate(zip(frames, labels)):
        x, y = 8 + (i % cols) * (w + 8), 8 + (i // cols) * (h + 30)
        board.paste(im.resize((w, h), Image.LANCZOS), (x, y))
        d.text((x + 2, y + h + 4), label, font=font("m", 15), fill="#f4f1ea")
    board.save(path)


def write_webp(name, frames, path):
    """Lossy WebP, stepping quality down only if the file passes the cap."""
    for quality in (84, 76, 68, 58):
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=round(1000 / FPS), quality=quality, method=4, minimize_size=False)
        if path.stat().st_size <= WEBP_CAP:
            return quality
    raise SystemExit(f"{name}: over {WEBP_CAP} bytes at the lowest quality")


def build_demo(args):
    name, out, contacts = args
    file, seconds = DEMOS[name]
    n = round(seconds * FPS)
    frames = [render((name, i / n, 1.0)) for i in range(n)]
    path = out / file
    quality = write_webp(name, frames, path)
    if contacts:
        # Decode the shipped file. Pillow stores runs of identical frames once.
        got, at, now = [], [], 0
        with Image.open(path) as im:
            for i in range(im.n_frames):
                im.seek(i)
                im.load()
                now += im.info["duration"]
                while len(got) < 9 and now > (len(got) + 0.5) * seconds * 1000 / 9:
                    at.append((len(got) + 0.5) * seconds / 9)
                    got.append(im.convert("RGB"))
        contact(got, [f"{v:.1f} s" for v in at], contacts / f"{Path(file).stem}_contact.png")
    return f"{file}: {n} frames, {path.stat().st_size:,} bytes, quality {quality}"


def build_video(pool, out, contacts):
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg with libx264 is required for the walkthrough video.")
    path = out / "figsmith-guide-walkthrough.mp4"
    n = round(VIDEO_LENGTH * VIDEO_FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1280x720", "-r", str(VIDEO_FPS), "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
           "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-movflags", "+faststart", "-an", str(path)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for im in pool.imap(video_frame, range(n), chunksize=4):
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise SystemExit("ffmpeg failed")
    size = path.stat().st_size
    if size > MP4_CAP:
        raise SystemExit(f"{path.name}: {size:,} bytes is over the {MP4_CAP:,} cap")
    if contacts:
        pick = [0, 50] + [round((i + 0.5) * (n - 60) / 13) + 60 for i in range(13)]
        got = []
        for i in pick:
            raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{i / VIDEO_FPS:.4f}", "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 check=True, capture_output=True).stdout
            got.append(Image.frombytes("RGB", (1280, 720), raw))
        contact(got, [f"{i / VIDEO_FPS:.1f} s" for i in pick], contacts / "figsmith-guide-walkthrough_contact.png")
    return f"{path.name}: {n} frames, {size:,} bytes"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", choices=[*DEMOS, "video"], action="append", help="render a subset")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--contacts", type=Path, help="also write contact sheets to this folder")
    ap.add_argument("--still", metavar="SCENE@T", action="append", help="write single frames to --contacts and stop")
    ap.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    a = ap.parse_args()
    facts()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.contacts:
        a.contacts.mkdir(parents=True, exist_ok=True)
    if a.still:
        for s in a.still:
            name, t = s.split("@")
            render((name, float(t), 4 / 3)).save((a.contacts or a.out) / f"still_{name}_{t}.png")
        return
    want = a.only or [*DEMOS, "video"]
    with Pool(a.jobs) as pool:
        demos = pool.map_async(build_demo, [(n, a.out, a.contacts) for n in DEMOS if n in want], chunksize=1)
        if "video" in want:
            print(build_video(pool, a.out, a.contacts), flush=True)
        for line in demos.get():
            print(line, flush=True)


if __name__ == "__main__":
    sys.exit(main())
