# FigSmith 1080p60 Cinema Commercial — Visual Language, Hero Motion & Shader Architecture Spec

**Document Type:** Implementation-Ready Graphics & Motion Systems Specification  
**Target Renderer:** `scripts/render-figsmith-commercial.mjs`  
**Suite:** Open Science Infra / Bio for Humanity (`BondSmith` · `Pixelogy` · **`FigSmith`**)  
**Master Output:** `1920 × 1080`, `60 fps`, `28.0 s` (`1,680` frames), BT.709 H.264 High@4.2 + Direct-RGB Full-Keyframe Animated WebP (`<= 7.0 MB`)  
**Execution Model:** Headless Chrome (`--use-angle=metal --enable-gpu --force-color-profile=srgb`) running a strictly deterministic pure function `renderFrame(frame)` of integer frame index `frame ∈ [0, 1679]`.

---

## 1. Unique FigSmith Visual Identity

### 1.1 Open Science Infra Suite Coherence Matrix

FigSmith sits cleanly between **BondSmith**'s Swiss editorial drafting table and **Pixelogy**'s luminous optical microscope stage. It inherits their shared typography (`Plus Jakarta Sans` + `Geist Mono`), quiet instrument restraint, and deterministic 60 Hz craft while owning a distinct **Architectural Biological Vector + Live Studio** visual signature:

| Suite Pillar | Reference Renderer | Signature Accent | Surface World | Rendering Paradigm | Core Visual Metaphor |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BondSmith** | `BondSmith/scripts/render-bondsmith-commercial.mjs` | Drafting Crimson (`#c81e32` / `#ed4051`) | Night `#0c0d10` + Warm Paper `#f7f6f2` | 2× Supersampled Canvas2D (`3840×2160` → `1920×1080`) | Swiss CAD blueprint, caliper precision, real RDKit SVG & Bruker NMR traces |
| **Pixelogy** | `Pixelogy/scripts/render-pixelogy-commercial.mjs` | Optical Cyan (`#38bdf8`) + Excitation Amber (`#fbbf24`) | Obsidian `#05070b` | WebGL2 `RGBA16F` 3D perspective planes + half-float optical bloom | Floating 3D confocal Z-stack glass prism, laser wipes, Airy-disk aperture rings |
| **FigSmith** | `FigSmith/scripts/render-figsmith-commercial.mjs` *(this spec)* | **Faceted Emerald** (`#0aac80 → #34d399 → #6ee7b7`) + MCP Cyan (`#38bdf8`) + Audit Amber (`#f59e0b`) | **Obsidian Studio** (`#07090d` / `#0c0f15`) + **Warm Editorial Paper** (`#f8f7f3` / `#ffffff`) | **Hybrid 2× Supersampled Canvas2D + WebGL2 `RGBA16F` Selective-Bloom Compositor** | Parametric biological drafting (bilayers, B-DNA, Bezier handles), print-caliper dual style, live MCP photon assembly & Reviewer #2 laser preflight |

### 1.2 Signature Color System

Chrome stays neutral and quiet (echoing [`apps/web/src/styles.css`](file:///Users/hyojaelee/Projects/FigSmith/apps/web/src/styles.css) and [`docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md`](file:///Users/hyojaelee/Projects/FigSmith/docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md)). Color carries semantic meaning only—never decorative neon soup:

| Semantic Role | Token | Hex | GLSL `vec3` (sRGB `[0..1]`) | Usage & Restraint Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Obsidian Studio Well** | `--fs-obsidian` | `#07090d` | `vec3(0.0275, 0.0353, 0.0510)` | Master dark stage background (Acts 1, 3, 4); deepest neutral shadow well |
| **Obsidian Studio Panel** | `--fs-panel` | `#0c0f15` | `vec3(0.0471, 0.0588, 0.0824)` | Copilot drawer, Studio chrome rails, floating card substrate |
| **Obsidian Lift / Rim** | `--fs-lift` / `--fs-rim` | `#161b24` / `#27303f` | `vec3(0.0863, 0.1059, 0.1412)` | Inactive pills, subtle `1 px` borders, hairline blueprint grid (`#141b24`) |
| **Warm Editorial Desk** | `--fs-paper-warm` | `#f8f7f3` | `vec3(0.9725, 0.9686, 0.9529)` | Act 2 light-stage editorial surround (echoes BondSmith `#f7f6f2`, slightly crisper) |
| **Print Artboard White** | `--fs-paper-pure` | `#ffffff` | `vec3(1.0000, 1.0000, 1.0000)` | Live `Nature` / `Science` / `Cell` figure paper in Acts 2 & 3; **never blooms** |
| **Print Editorial Ink** | `--fs-ink` | `#111214` | `vec3(0.0667, 0.0706, 0.0784)` | Primary typography & vector stroke ink on paper (`#233044` for subtle biological labels) |
| **Studio Primary Text** | `--fs-white` | `#f3f6fa` | `vec3(0.9529, 0.9647, 0.9804)` | Hero headlines, active Copilot prompts, high-contrast dark-stage copy |
| **Studio Secondary Text** | `--fs-fog` | `#a9b7c8` | `vec3(0.6627, 0.7176, 0.7843)` | Subheads, telemetry captions, mono metadata (`>= 8.7:1` on `#07090d`) |
| **Paper Secondary Text** | `--fs-graphite` | `#4c5460` | `vec3(0.2980, 0.3294, 0.3765)` | Captions and caliper sub-labels on `#f8f7f3` (`>= 7.1:1`) |
| **Faceted Emerald Deep** | `--fs-em-deep` | `#0aac80` | `vec3(0.0392, 0.6745, 0.5020)` | Emblem shadow facet, light-paper emerald caliper / pass ink (`#057a5a` for text on white) |
| **Faceted Emerald Mid** | `--fs-em-mid` | `#34d399` | `vec3(0.2039, 0.8275, 0.6000)` | Primary brand emerald: Bezier handles, live dot, settled MCP nodes, `✓ 100 PASS` badge |
| **Faceted Emerald Specular** | `--fs-em-hi` | `#6ee7b7` | `vec3(0.4314, 0.9059, 0.7176)` | Emblem leading edge, active handle core, headline gradient highlight, optical rings |
| **Precision MCP Cyan** | `--fs-cyan` | `#38bdf8` | `vec3(0.2196, 0.7412, 0.9725)` | Copilot focus ring, MCP `:47861` tool-call launch photons, active packet arc origin |
| **Reviewer #2 Audit Amber** | `--fs-amber` | `#f59e0b` | `vec3(0.9608, 0.6196, 0.0431)` | Reviewer #2 preflight laser wake, scanning state badge, measurement inspection ticks |
| **Swiss Caliper Accent** | `--fs-caliper` | `#059669` / `#e11d48` | `vec3(0.0196, 0.5882, 0.4118)` | Emerald primary caliper on light paper (`#059669`); subtle crimson hairline (`#e11d48`) only for tolerance/error callout ticks when contrasted against emerald pass |

### 1.3 Brand Emblem Geometry (`apps/web/public/favicon.svg`)

Preserve the exact faceted geometry from [`apps/web/public/favicon.svg`](file:///Users/hyojaelee/Projects/FigSmith/apps/web/public/favicon.svg) (`viewBox="0 0 24 24"`, center `(12, 12)`):

- **Upper blade (outer sweep):** `M1 16C1 7.7 5.7 2 14 2H22L16.25 7.75H12C6 7.75 3 11 1 16Z` — `linearGradient(3,14 → 15,1)`: `#0AAC80` (`0%`) → `#34D399` (`60%`) → `#6EE7B7` (`100%`).
- **Upper blade (inner facet cut):** `M1 16Q5 3 22 2L16.25 7.75H12C6 7.75 3 11 1 16Z` — `linearGradient(6,11 → 22,2)`: `#00946E` (`0%`) → `#08B17F` (`67%`) → `#10B981` (`100%`).
- **Lower blade:** Identical pair rotated `180°` around `(12, 12)`.
- **Central pivot node:** Circle at `(12, 12)`, `r = 2.55` — `linearGradient(0,0 → 0.35,1)`: `#4EE7AC` (`0%`) → `#10B981` (`100%`).
- **Emissive extraction:** Rasterize the SVG twice at `512 × 512` during `init()`:
  1. `emblemColorTex`: Full crisp RGBA mark (alpha premultiplied).
  2. `emblemGlowTex`: Only the `#6EE7B7` outer blade edge + central `r = 2.55` node at `1.35×` HDR intensity, drawn into the dedicated `emissive` FBO so the blades catch a refined gem-like halo without turning the whole icon into a fuzzy blob.

---

## 2. Hybrid 2× Canvas2D + WebGL2 Half-Float Compositor Architecture

### 2.1 Architectural Decision & Engineering Rationale

**Recommendation: Hybrid 2× Supersampled Canvas2D + WebGL2 `RGBA16F` Selective-Bloom Compositor.**

| Requirement | Pure 2× Canvas2D (BondSmith) | Pure WebGL2 + Glyph Cache (Pixelogy) | **Hybrid 2× Canvas2D + WebGL2 `RGBA16F` (FigSmith)** |
| :--- | :--- | :--- | :--- |
| Razor-sharp `Arimo` / `STIX` / `Plus Jakarta Sans` print typography & `0.5 pt` hairlines | **Excellent** (native Skia 2× supersampling) | **Hard** (requires manual SDF or per-string texture caching; complex UI layouts tedious) | **Excellent** (rendered natively on `3840×2160` 2× Canvas2D, downsampled with `LINEAR_MIPMAP_LINEAR` / 2× box filter in WebGL2) |
| Parametric phospholipid bilayer, B-DNA crossings, SBGN arrows, real SVG plates & live Copilot UI | **Excellent** (direct `Path2D`, `ctx.clip()`, dashed strokes, real SVG rendering) | **Poor** (tessellating hundreds of curved dashed vector paths + SVG `<defs>` gradients in GLSL is brittle) | **Excellent** (reuses exact Canvas2D vector geometry matching `apps/web/src/bio/primitives.ts`) |
| Half-float optical bloom, glowing MCP photon arcs, 3D perspective stage, Reviewer #2 laser, loupe lens | **Missing** (`ctx.filter = blur()` is 8-bit sRGB, slow, bands heavily, no HDR knee) | **Excellent** (real `RGBA16F` pyramid, 3D perspective matrix, highlight shoulder) | **Excellent** (dedicated WebGL2 `RGBA16F` `emissive` FBO + 3-tier optical bloom + perspective `planeVS` + analytical shaders) |
| **Pure-White Journal Paper without Bloom Halos** | N/A | **Broken with luminance-threshold bloom** (`#ffffff` paper triggers global bloom washout) | **Solved by design** (dual-FBO selective bloom isolates SDR matte paper from HDR optical emitters) |

### 2.2 Render-Graph & Framebuffer Topology

```mermaid
flowchart LR
    C2D_A["Canvas2D 2x Base Layer (3840x2160 RGBA8)"] -->|texSubImage2D| TEX_A["texBase (LINEAR)"]
    C2D_B["Canvas2D 2x Artboard / Loupe (2240x1600 RGBA8)"] -->|texSubImage2D| TEX_B["texPlate (LINEAR_MIPMAP)"]
    SVG["Preloaded Verified SVGs & Emblem (512px)"] --> TEX_S["Static GPU Textures"]

    BG["stageBg Shader (Obsidian / Grid / Rings)"] --> SCENE["scene FBO (3840x2160 RGBA16F)"]
    TEX_A --> COMP["composite2d / paperPlate Shaders (SDR <= 1.0)"]
    TEX_B --> COMP
    TEX_S --> COMP
    COMP --> SCENE

    EMIT["HDR Optical Emitters (Handles, MCP Arcs, Laser, Emblem Rim, Rings)"] --> EMIS["emissive FBO (960x540 RGBA16F)"]
    EMIS -->|"9-tap Tent Downsample"| B1["bloom1 (480x270 RGBA16F)"]
    B1 -->|"9-tap Tent Downsample"| B2["bloom2 (240x135 RGBA16F)"]
    B2 -->|"9-tap Tent Downsample"| B3["bloom3 (120x68 RGBA16F)"]

    SCENE --> FIN["finish Shader (2x Downsample + Selective Bloom Add + Shoulder + IGN Dither)"]
    B1 --> FIN
    B2 --> FIN
    B3 --> FIN
    FIN --> OUT["Default Backbuffer (1920x1080 RGBA8) -> gl.readPixels"]
```

**Framebuffer Allocation Table (exact GPU footprint ~142 MB VRAM — trivial on Apple Silicon Metal):**

| Surface | Resolution | Internal Format | Purpose |
| :--- | :--- | :--- | :--- |
| `scene` | `3840 × 2160` | `RGBA16F` (`HALF_FLOAT`) | 2× supersampled full-precision master scene (procedural background + 2× Canvas2D layers + 3D perspective plates + optical loupe) |
| `emissive` | `960 × 540` | `RGBA16F` (`HALF_FLOAT`) | Dedicated selective-bloom emission buffer (black clear `vec4(0)` every frame; receives ONLY optical light sources) |
| `bloom1` | `480 × 270` | `RGBA16F` (`HALF_FLOAT`) | Tight halo bloom tier (`r ≈ 6–12 px` at 1080p) |
| `bloom2` | `240 × 135` | `RGBA16F` (`HALF_FLOAT`) | Medium atmospheric bloom tier (`r ≈ 22–40 px` at 1080p) |
| `bloom3` | `120 × 68` | `RGBA16F` (`HALF_FLOAT`) | Wide cinema veil tier (`r ≈ 70–110 px` at 1080p) |
| `backbuffer` | `1920 × 1080` | `RGBA8` (`UNSIGNED_BYTE`) | Final tone-mapped, 2× downsampled, IGN-dithered sRGB output read via `gl.readPixels` |

### 2.3 Paper-Safe Selective Bloom Isolation

Why this matters: In Acts 2 and 3, pure white `#ffffff` journal paper (`vec3(1.0)`) sits on screen simultaneously with glowing emerald Bezier handles, cyan-emerald MCP photon arcs, and an amber-emerald Reviewer #2 laser.

1. **SDR Matte Layer (`scene` FBO):** Every Canvas2D paper plate, typography run, and UI chrome element stays strictly in `[0.0, 1.0]` inside `scene` and **never writes to `emissive`**.
2. **HDR Emissive Layer (`emissive` FBO):** Only intentional optical light emitters (Bezier handles, MCP packet arcs, photon sparks, Reviewer #2 laser bar, emblem rim glint, finale aperture rings) are rendered into BOTH `scene` (at crisp 2× resolution for sharp cores) AND `emissive` (for optical bloom spread).
3. **Adaptive Paper-Aware Bloom Attenuation in `finish`:** When compositing `bloom` onto `scene`, apply a gentle luminance-preserving blend `c += bloom * mix(1.0, 0.42, smoothstep(0.75, 0.98, luma(c)))` so an MCP landing spark or Reviewer #2 laser visibly glows across pure `#ffffff` paper with crisp saturated color (rather than clipping to blown-out white) while maintaining full lush halo spread over `#07090d` obsidian dark!

### 2.4 Zero-Allocation Texture Streaming & Performance Budget

Never call `gl.texImage2D` or `document.createElement('canvas')` inside `renderFrame(frame)`:

1. **Preallocate Persistent Offscreen Canvases in `init()`:**
   - `c2dFull` (`3840 × 2160`, `ctx.scale(2, 2)`) → preallocated `texFull` (`RGBA8`, `LINEAR`, `CLAMP_TO_EDGE`, premultiplied).
   - `c2dLoupe` (`1024 × 1024`, rendered at `3×` vector scale in Act 2 only) → preallocated `texLoupe`.
   - `c2dArtboard` (`2240 × 1500`, `2×` backing for the `1120 × 750` `Nature 2-col` artboard in Act 3) → preallocated `texArtboard`.
2. **Fast Per-Frame Upload:** Call `ctx.clearRect(0, 0, W, H)` → draw only the active act's 2D vector elements → `gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true)` → `gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, c2dFull)` (on Apple Silicon unified memory + Metal ANGLE, `texSubImage2D` for `3840×2160` takes `~1.8 ms`).
3. **Flip-Y Convention:** Because `gl.readPixels` returns bottom-up rows whereas Canvas2D and raw FFmpeg `rgba` expect top-down rows, handle Y inversion directly in `finish` (`vec2 sampleUv = vec2(uv.x, 1.0 - uv.y)`) and set `gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)` uniformly across all Canvas2D uploads! Wait—verify consistency with Pixelogy: in Pixelogy, `planeVS` maps `gl_Position.y` with top-down `center.y` via `1. - ...` or uses standard OpenGL Y; for maximal clarity and zero inverted text bugs, use:
   - **Canonical Top-Down Screen Coordinates `(0,0) = Top-Left, (1920,1080) = Bottom-Right`** for ALL JS & uniform coordinates (`center`, `focus`, `p0..p2`, `scanY`).
   - In `planeVS`: convert `(x, y)` to NDC via `ndc.x = (x / res.x) * 2.0 - 1.0`, `ndc.y = 1.0 - (y / res.y) * 2.0`.
   - In `stageBg`, `emissiveArc`, `laserSweep`: compute top-down pixel coordinates `vec2 p = vec2(uv.x, 1.0 - uv.y) * res;`.
   - In `finish` (writing to default backbuffer for `gl.readPixels`): flip output vertically via `vec2 srcUv = vec2(uv.x, 1.0 - uv.y)` so row `0` of `gl.readPixels` is row `0` (top edge) of the video frame—zero CPU row-reversal copy needed!

---

### 2.5 Implementation-Ready GLSL ES 3.00 Shader Suite

#### Shared Prelude (`pre`) & Fullscreen Triangle Vertex Shader (`fullVS`)

```glsl
#version 300 es
precision highp float;
const vec2 res = vec2(1920.0, 1080.0);
const float PI = 3.14159265359;
float sat(float x) { return clamp(x, 0.0, 1.0); }
float bell(float x) { return exp(-x * x); }
float radial(vec2 v) { return exp(-dot(v, v)); }
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
```

```glsl
// fullVS (draw 3 vertices: gl.drawArrays(gl.TRIANGLES, 0, 3))
out vec2 uv;
void main() {
  uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); // (0,0), (2,0), (0,2)
  gl_Position = vec4(2.0 * uv - 1.0, 0.0, 1.0);
}
```

#### Perspective Plane Vertex Shader (`planeVS` — Top-Down Screen Coords)

```glsl
// planeVS (draw 4 vertices: gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4))
uniform vec2 center, size; // px in 1920x1080 top-down coordinates
uniform vec3 angles;       // (yaw, pitch, roll) in radians
uniform float pad, zShift; // shadow/glow padding in px, depth offset in px
out vec2 q;                // local quad offset in px (top-down +Y)

void main() {
  vec2 corner = vec2(float(gl_VertexID & 1), float(gl_VertexID >> 1)); // (0,0)..(1,1)
  q = (corner - 0.5) * (size + 2.0 * pad);
  vec3 p = vec3(q.x, -q.y, zShift); // right-handed 3D space (+Y up)
  p.xz = rot(-angles.x) * p.xz;
  p.yz = rot(angles.y) * p.yz;
  p.xy = rot(angles.z) * p.xy;
  float w = 1.0 - p.z / 2200.0;
  vec2 ndcCenter = vec2(center.x * 2.0 / res.x - 1.0, 1.0 - center.y * 2.0 / res.y);
  vec2 ndcOffset = vec2(2.0 * p.x / res.x, 2.0 * p.y / res.y);
  gl_Position = vec4(ndcCenter * w + ndcOffset, 0.0, w);
}
```

#### Shader 1: `stageBg` (Obsidian Studio / Warm Paper / Blueprint Grid / Emerald Optical Rings)

Uniforms:
- `t` (`float`): seconds `frame / 60`
- `paperMix` (`float` `0..1`): `0` = Obsidian `#07090d`, `1` = Warm Editorial Paper `#f8f7f3`
- `gridAmt` (`float` `0..1`): hairline millimeter drafting grid intensity
- `ringsAmt` (`float` `0..1`): concentric faceted-emerald optical rings (Act 1 & Act 4)
- `finale` (`float` `0..1`): clears inner title disk (`r < 220 px`) on Act 4 endcard
- `focus` (`vec2`): focal origin in top-down `px` (e.g. `(1360, 540)` in Act 1, `(960, 540)` in Act 4)
- `colA`, `colB` (`vec3`): primary/secondary stage tint (`#34d399`, `#38bdf8`)

```glsl
in vec2 uv;
uniform float t, paperMix, gridAmt, ringsAmt, finale;
uniform vec2 focus;
uniform vec3 colA, colB;
out vec4 frag;

void main() {
  vec2 p = vec2(uv.x, 1.0 - uv.y) * res; // top-down pixel coordinate
  vec2 d = p - focus;

  // Obsidian Studio base with restrained emerald/cyan studio atmosphere
  vec3 dark = vec3(0.0275, 0.0353, 0.0510);
  dark += radial(d / vec2(700.0, 560.0)) * (colA * 0.055 + vec3(0.002, 0.009, 0.008));
  dark += radial((d - vec2(-280.0, 190.0)) / vec2(520.0, 420.0)) * colB * 0.032;

  // Warm Editorial Journal Paper base (clean, subtle radial desk vignette)
  vec3 warmPaper = vec3(0.9725, 0.9686, 0.9529);
  float deskVig = 1.0 - 0.022 * dot((p - res * 0.5) / (res * 0.6), (p - res * 0.5) / (res * 0.6));
  warmPaper *= deskVig;

  vec3 c = mix(dark, warmPaper, paperMix);

  // Precision Millimeter Blueprint Grid (dark stage only, fades smoothly near edges)
  if (gridAmt > 0.001 && paperMix < 0.99) {
    float pitch = 48.0; // 1920 / 48 = 40 cols; aligns cleanly with 96 px safe zone (2 * 48)
    vec2 g = mod(p + pitch * 0.5, pitch) - pitch * 0.5;
    float minorLine = max(bell(g.x / 0.55), bell(g.y / 0.55));
    vec2 gMaj = mod(p + pitch * 4.0 * 0.5, pitch * 4.0) - pitch * 4.0 * 0.5;
    float majorLine = max(bell(gMaj.x / 0.72), bell(gMaj.y / 0.72));
    float crossPip = radial(gMaj / 1.85);
    float vig = smoothstep(1.18, 0.16, length(d / vec2(960.0, 540.0)));
    c += (1.0 - paperMix) * gridAmt * vig * (
      vec3(0.055, 0.090, 0.105) * minorLine * 0.24 +
      vec3(0.080, 0.145, 0.150) * majorLine * 0.34 +
      colA * crossPip * 0.22
    );
  }

  // Faceted Emerald Optical Rings & Blueprint Reticle (Act 1 & Act 4)
  if (ringsAmt > 0.001) {
    float r = length(d);
    float ang = atan(d.y, d.x);
    float sweep = 0.55 + 0.45 * cos(ang * 2.0 - t * 0.75);
    float rings =
      bell((r - 235.0) / 1.05) * 0.38 +
      bell((r - 355.0) / 1.15) * 0.56 * (0.58 + 0.42 * sin(ang - t * 0.55)) +
      bell((r - 475.0) / 1.05) * 0.30 +
      bell((r - 600.0) / 1.25) * 0.16;
    float aura = bell((r - 355.0) / 38.0) * 0.075 * sweep + bell((r - 235.0) / 24.0) * 0.048;
    // 48 precision vernier ticks on the r = 355 ring
    float tickAng = mod(ang + PI, PI / 24.0) - PI / 48.0;
    float ticks = bell(tickAng / 0.005) * smoothstep(344.0, 347.0, r) * (1.0 - smoothstep(363.0, 366.0, r));
    // Blueprint crosshairs cleared inside center zone
    float gap = smoothstep(150.0, 225.0, r) * (1.0 - smoothstep(515.0, 660.0, r));
    float crossHair = (bell(d.x / 0.75) + bell(d.y / 0.75)) * gap * 0.14;
    float centerClear = mix(1.0, smoothstep(195.0, 335.0, r), finale);
    vec3 ringCol = mix(vec3(0.0392, 0.6745, 0.5020), vec3(0.4314, 0.9059, 0.7176), 0.5 + 0.5 * sin(ang + t * 0.40));
    c += ringsAmt * centerClear * (ringCol * (rings * 0.44 + ticks * 0.28 + aura) + vec3(0.55, 0.74, 0.70) * crossHair);
  }

  frag = vec4(c, 1.0);
}
```

#### Shader 2: `composite2d` (Crisp 2× Canvas2D Premultiplied Overlay into `scene` FBO)

```glsl
in vec2 uv;
uniform sampler2D tex0;
uniform float opacity;
out vec4 frag;
void main() {
  // Sample top-down Canvas2D texture aligned to top-down FBO space
  vec4 s = texture(tex0, vec2(uv.x, 1.0 - uv.y));
  frag = s * opacity; // GL_ONE, GL_ONE_MINUS_SRC_ALPHA premultiplied blend
}
```

#### Shader 3: `paperPlate` (3D/2D Journal Artboard Sheet with Soft Studio Shadow & Diagonal Style-Switch Sheen)

Used in Act 2 (Editorial Flat ↔ Studio 3D style wipe) and Act 3 (pure-white `Nature 2-col` paper artboard framed inside Obsidian Studio). Renders strictly in SDR `[0, 1]` inside `scene` (never leaks into `emissive`):

```glsl
in vec2 q;
uniform sampler2D tex0; // Style A (Editorial Flat) or Live Act 3 Artboard
uniform sampler2D tex1; // Style B (Studio 3D) for Act 2 wipe
uniform vec2 size;
uniform float opacity, wipe, radius, shadowAmt;
uniform vec3 laserCol;  // #34d399 emerald wipe edge
out vec4 frag;

float sdRoundBox(vec2 p, vec2 b, float r) {
  vec2 d = abs(p) - b + r;
  return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
}

void main() {
  vec2 uv = q / size + 0.5;
  float d = sdRoundBox(q, size * 0.5, radius);

  // Subtle architectural drop shadow (matching FigSmith --paper-shadow)
  float sh = sdRoundBox(q - vec2(0.0, 14.0), size * 0.5, radius + 4.0);
  float shA = shadowAmt * (0.44 * bell(max(0.0, sh) / 34.0) + 0.14 * bell(max(0.0, sh) / 76.0));
  vec3 col = vec3(0.0) * shA;
  float alpha = shA;

  // Crisp 1 px hairline bezel
  float rimMask = 1.0 - smoothstep(-0.7, 0.7, d - 1.0);
  float inside = 1.0 - smoothstep(-0.6, 0.6, d);

  vec3 s0 = texture(tex0, uv).rgb;
  vec3 s1 = texture(tex1, uv).rgb;
  // Diagonal Editorial Flat <-> Studio 3D transition wipe (wipe in [-0.2, 1.35])
  float cut = uv.x + 0.12 * uv.y - wipe;
  float blend = 1.0 - smoothstep(-0.012, 0.012, cut);
  vec3 plate = mix(s0, s1, blend);

  // Crisp emerald transition glint strictly when wipe is active inside the card
  float wipeActive = step(-0.08, wipe) * step(wipe, 1.20);
  plate += wipeActive * laserCol * (bell(cut / 0.0028) * 0.55 + bell(cut / 0.032) * 0.10);

  vec3 borderCol = vec3(0.18, 0.22, 0.27);
  col = mix(col, borderCol, rimMask);
  alpha = mix(alpha, 1.0, rimMask);
  col = mix(col, min(plate, vec3(1.0)), inside);
  alpha = mix(alpha, 1.0, inside);

  frag = vec4(col, alpha) * opacity;
}
```

#### Shader 4: `emissiveArc` (Motif C — Glowing Emerald-Cyan MCP Packet Arcs & Landing Ripple)

Rendered additively (`GL_ONE, GL_ONE`) into **both** `scene` (`2×` crisp filament) and `emissive` (optical bloom source). Draws an exact analytical quadratic Bézier curve `A(s) = (1-s)² P0 + 2(1-s)s P1 + s² P2` evaluated by solving the 1D distance field via 16-segment piecewise analytical capsule projection (fast, zero tessellation artifacts, exact anti-aliased subpixel width):

```glsl
in vec2 uv;
uniform vec2 p0, p1, p2;   // Top-down px: Copilot tool pill -> elevated arch -> artboard target
uniform float headS;       // Photon head parameter s in [0.0, 1.35] (overshoots to let tail finish)
uniform float impactT;     // Seconds since photon reached p2 (negative before arrival)
uniform float opacity;
uniform vec3 colStart, colEnd; // #38bdf8 -> #34d399
out vec4 frag;

vec2 bez(float s) {
  float u = 1.0 - s;
  return u * u * p0 + 2.0 * u * s * p1 + s * s * p2;
}

void main() {
  vec2 p = vec2(uv.x, 1.0 - uv.y) * res;

  // Closest distance & parameter s along quadratic Bezier (24 uniform chords)
  float minD2 = 1e9;
  float bestS = 0.0;
  vec2 a = p0;
  const int N = 24;
  for (int i = 1; i <= N; i++) {
    float s1 = float(i) / float(N);
    vec2 b = bez(s1);
    vec2 ab = b - a;
    float h = sat(dot(p - a, ab) / max(dot(ab, ab), 1e-5));
    vec2 diff = p - (a + ab * h);
    float d2 = dot(diff, diff);
    if (d2 < minD2) {
      minD2 = d2;
      bestS = mix(float(i - 1) / float(N), s1, h);
    }
    a = b;
  }
  float d = sqrt(minD2);

  // Subtle persistent guide filament + bright travelling photon head & comet tail
  float drawnMask = 1.0 - smoothstep(headS - 0.015, headS + 0.015, bestS);
  float trail = exp(-max(0.0, headS - bestS) / 0.24) * drawnMask;
  float head = bell((bestS - min(headS, 1.0)) / 0.045) * step(headS, 1.08);
  float core = bell(d / 1.85) * (0.28 * trail + 1.45 * head);
  float halo = bell(d / 11.0) * (0.22 * trail + 0.62 * head);

  vec3 arcCol = mix(colStart, colEnd, sat(bestS));
  vec3 col = arcCol * (core + halo) + vec3(0.88, 1.0, 0.96) * bell(d / 1.35) * head * 1.15;

  // Concentric Emerald Landing Ripple at p2 once photon lands
  if (impactT > 0.0 && impactT < 0.75) {
    float r = length(p - p2);
    float ringR = 10.0 + 78.0 * (1.0 - pow(1.0 - sat(impactT / 0.65), 3.0));
    float ringA = (1.0 - smoothstep(0.0, 0.68, impactT)) * smoothstep(0.0, 0.04, impactT);
    float ripple = bell((r - ringR) / 2.2) * 0.95 + radial((p - p2) / 20.0) * (1.0 - smoothstep(0.0, 0.28, impactT)) * 0.9;
    col += colEnd * ripple * ringA * 1.45;
  }

  frag = vec4(col * opacity, 0.0);
}
```

#### Shader 5: `laserSweep` (Motif C — Reviewer #2 Top-to-Bottom Preflight Laser)

Bounded strictly to the `Nature 2-col` artboard rect `rect = (x0, y0, x1, y1)`, rendered additively into both `scene` and `emissive`:

```glsl
in vec2 uv;
uniform vec4 rect;     // (x0, y0, x1, y1) top-down px bounds of white artboard
uniform float scanY;   // current laser Y coordinate in px
uniform float opacity; // smooth fade-in at y0 and fade-out at y1
uniform vec3 colCore, colWake; // #34d399 emerald core, #f59e0b amber wake
out vec4 frag;

void main() {
  vec2 p = vec2(uv.x, 1.0 - uv.y) * res;
  float insideX = smoothstep(rect.x - 1.0, rect.x + 2.0, p.x) * (1.0 - smoothstep(rect.z - 2.0, rect.z + 1.0, p.x));
  float insideY = smoothstep(rect.y - 1.0, rect.y + 2.0, p.y) * (1.0 - smoothstep(rect.w - 2.0, rect.w + 1.0, p.y));
  float mask = insideX * insideY;
  if (mask < 0.001) discard;

  float dy = p.y - scanY; // negative = trailing wake above bar; positive = ahead
  float core = bell(dy / 1.9);
  float wake = step(dy, 0.0) * exp(dy / 34.0) * 0.42; // 34 px trailing amber-emerald wake
  float lead = step(0.0, dy) * exp(-dy / 8.0) * 0.16;

  // Subtle horizontal optical modulation across artboard width
  float xFrac = (p.x - rect.x) / max(rect.z - rect.x, 1.0);
  float shimmer = 0.88 + 0.12 * cos(xFrac * 18.85);
  vec3 bar = vec3(1.0, 0.98, 0.92) * core * 1.55 +
             mix(colCore, colWake, 0.55) * (bell(dy / 7.5) * 0.65 + lead) +
             colWake * wake * shimmer;

  frag = vec4(bar * mask * opacity, 0.0);
}
```

#### Shader 6: `loupeGlass` (Motif B — 3× Crisp Vector Magnifier Loupe)

Renders the pre-drawn `3×` true-vector `texLoupe` inside a circular precision lens (`radius = 185 px` at 1080p) with an ultra-subtle `1.5%` barrel glass edge highlight, hairline emerald/graphite metallic bezel, and zero pixelation:

```glsl
in vec2 q;
uniform sampler2D tex0; // 1024x1024 Canvas2D rendered at TRUE 3x vector scale
uniform float radius, opacity;
uniform vec3 accent;    // #0aac80 emerald accent ring
out vec4 frag;

void main() {
  float r = length(q);
  if (r > radius + 34.0) discard;

  // Soft elevation shadow beneath loupe
  float sh = length(q - vec2(0.0, 12.0)) - radius;
  float shA = 0.36 * bell(max(0.0, sh) / 22.0);
  vec3 col = vec3(0.0) * shA;
  float alpha = shA;

  // Crisp optical glass interior (zero radial distortion on text center; subtle glass rim sheen)
  vec2 lensUv = q / (radius * 2.0) + 0.5;
  vec3 art = texture(tex0, lensUv).rgb;
  float rimSheen = smoothstep(0.76, 0.99, r / radius) * 0.06 * (0.5 + 0.5 * (-q.x - q.y) / max(r, 1.0));
  vec3 glassCol = min(art + vec3(rimSheen), vec3(1.0));

  float inside = 1.0 - smoothstep(radius - 0.8, radius + 0.8, r);
  // Dual metallic + emerald precision reticle bezel
  float outerBezel = bell((r - (radius + 2.2)) / 2.2);
  float accentRing = bell((r - (radius + 5.2)) / 1.1);
  vec3 bezelCol = vec3(0.11, 0.13, 0.16) * outerBezel + accent * accentRing * 0.9;
  float bezelA = sat(outerBezel * 0.96 + accentRing * 0.85);

  col = mix(col, glassCol, inside);
  alpha = mix(alpha, 1.0, inside);
  col = mix(col, bezelCol, bezelA);
  alpha = max(alpha, bezelA);

  frag = vec4(col, alpha) * opacity;
}
```

#### Shader 7 & 8: `blurDown` (3-Tier Half-Float Tent Pyramid) & `finish` (2× Box Downsample + Paper-Safe Selective Bloom + Soft Shoulder + Stationary IGN Dither)

```glsl
// blurDown: 9-tap 1-2-1 weighted tent filter (identical stability to Pixelogy, run across 3 mip tiers)
in vec2 uv;
uniform sampler2D tex0;
uniform vec2 delta;
out vec4 frag;
void main() {
  vec3 s = vec3(0.0);
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      float w = (i == 0 ? 2.0 : 1.0) * (j == 0 ? 2.0 : 1.0);
      s += texture(tex0, uv + vec2(float(i), float(j)) * delta).rgb * w;
    }
  }
  frag = vec4(s / 16.0, 1.0);
}
```

```glsl
// finish: Runs at 1920x1080 default backbuffer.
// Flips Y cleanly so gl.readPixels row 0 == top of frame.
in vec2 uv;
uniform sampler2D tex0; // scene (3840x2160 RGBA16F)
uniform sampler2D tex1; // bloom1 (480x270 RGBA16F)
uniform sampler2D tex2; // bloom2 (240x135 RGBA16F)
uniform sampler2D tex3; // bloom3 (120x68 RGBA16F)
uniform float fade;     // global opening/closing envelope into #07090d
out vec4 frag;

void main() {
  // Flip Y for top-down readPixels transport
  vec2 suv = vec2(uv.x, 1.0 - uv.y);

  // Exact 4-tap rotated 2x supersample resolve from 3840x2160 -> 1920x1080
  vec2 px = vec2(0.25 / 1920.0, 0.25 / 1080.0);
  vec3 c = 0.25 * (
    texture(tex0, suv + vec2(-px.x, -px.y)).rgb +
    texture(tex0, suv + vec2( px.x, -px.y)).rgb +
    texture(tex0, suv + vec2(-px.x,  px.y)).rgb +
    texture(tex0, suv + vec2( px.x,  px.y)).rgb
  );

  // Multi-tier selective optical bloom from isolated emissive pyramid
  vec3 bloom = vec3(0.0);
  for (int i = 0; i < 8; i++) {
    float a = float(i) * 0.78539816;
    vec2 dir = vec2(cos(a), sin(a));
    bloom += 0.048 * texture(tex1, suv + dir * vec2(0.0022, 0.0039)).rgb;
    bloom += 0.036 * texture(tex2, suv + dir * vec2(0.0075, 0.0133)).rgb;
    bloom += 0.022 * texture(tex3, suv + dir * vec2(0.0190, 0.0338)).rgb;
  }

  // Paper-safe selective attenuation: full lush bloom on obsidian, crisp non-washout glow on white paper
  float paperProtection = mix(1.0, 0.42, smoothstep(0.75, 0.98, luma(c)));
  c += bloom * 0.85 * paperProtection;

  // Soft optical highlight shoulder (preserves 0.0..0.86 linear fidelity, prevents harsh clipping)
  vec3 knee = max(c - 0.86, 0.0);
  c = min(c, 0.86) + 0.14 * (1.0 - exp(-knee * 7.5));

  // Stationary Interleaved Gradient Noise (IGN) dither — eliminates 8-bit obsidian banding
  // Zero time dependence -> zero inter-frame H.264/WebP compression noise!
  float ign = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5;
  c += ign * (0.60 / 255.0);

  vec3 obsidian = vec3(0.0275, 0.0353, 0.0510);
  frag = vec4(clamp(mix(obsidian, c, fade), 0.0, 1.0), 1.0);
}
```

---

## 3. Master Timeline & Deterministic Motion Primitives

### 3.1 28.0 s (1,680-Frame) Beat Sheet & QC Checkpoints

| Act | Motif | Window (`t` in sec) | Frames | Stage Surface | Hero Visual & Narrative Beat |
| :---: | :--- | :---: | :---: | :--- | :--- |
| **1** | **Motif A — Biological Blueprint Stage** | `0.00 – 5.20` | `0 – 311` | Obsidian `#07090d` | Curved phospholipid bilayer + B-DNA helix assembling under live glowing emerald Bézier handles, registration crosshairs, faceted emerald emblem, `"Publication figures. Built as vectors."` |
| **2** | **Motif B — Style Switch & Journal Caliper** | `5.20 – 12.20` | `312 – 731` | Warm Paper `#f8f7f3` + `#ffffff` | Shutter wipe → `Editorial Flat` ↔ `Studio 3D` pill toggle + diagonal sheen wipe → Swiss mm column caliper (`183 mm Nature 2-col` ↔ `184 mm Science 3-col` ↔ `174 mm Cell 2-col`) → `3×` true-vector loupe (`0.50 pt`, `Arimo / STIX`, `100% vector`) |
| **3** | **Motif C — AI Copilot + Live MCP Assembly** | `12.20 – 22.40` | `732 – 1343` | Obsidian Studio Split + `#ffffff` `Nature 2-col` | **Showstopper:** Left Copilot drawer (`Claude Code · Sonnet · Open Local · MCP :47861`) types prompt & fires 6 MCP tools → glowing emerald-cyan photon arcs fly into right white artboard → 5 verified CRISPRi icons spring-settle → 4 dashed SBGN arrows draw `east→west` → 6 bold labels settle → emerald-amber Reviewer #2 laser sweeps top-to-bottom → **`✓ 100 PASS · 0 ERRORS`** |
| **4** | **Motif D — Clean Finale & Loop Seam** | `22.40 – 28.00` | `1344 – 1679` | Obsidian `#07090d` | Beat 4A (`22.40–24.90`): **`$0. Forever.`** → **`Free. Local. Open source.`**; Beat 4B (`24.90–28.00`): Concentric emerald optical rings + cleared center + `FigSmith` emblem & lockup + clean obsidian loop boundary |

**16-Frame 4×4 QC Contact Sheet Timestamps (`checks`):**

```js
const checks = [
  0.85,  2.40,  4.20,  5.65,  // Act 1 blueprint build, emblem & shutter into paper
  6.80,  8.30,  9.70, 11.45,  // Act 2 Editorial Flat, Studio 3D wipe, Cell 174mm caliper, 3x loupe
 13.30, 15.10, 17.00, 18.85,  // Act 3 prompt typing, MCP arcs + icons, SBGN connectors, labels
 20.35, 21.65, 23.80, 26.60,  // Act 3 Reviewer #2 laser, ✓ 100 PASS, Act 4 climax & finale lockup
];
// Poster hero frame: POSTER_FRAME = Math.round(18.85 * 60) = 1131 (or 2.40s = 144 for dark blueprint poster)
```

### 3.2 Pure Deterministic Math Primitives

Every animation state is computed strictly from `t = frame / 60` with zero accumulated mutable state (guarantees identical pixels during `--proof` single-frame jumps and full 1,680-frame renders):

```js
const unit = (x) => Math.max(0, Math.min(1, x));
const lerp = (a, b, u) => a + (b - a) * u;
const ease = (u) => { const q = unit(u); return q * q * (3 - 2 * q); };
const S = (a, b, t) => ease((t - a) / (b - a));
const arrival = (u) => 1 - (1 - unit(u)) ** 4;          // crisp ease-out quartic (zero overshoot)
const depart = (u) => unit(u) ** 3;                     // crisp ease-in cubic

// Analytical underdamped spring (zeta = 0.58, wn = 26 rad/s -> ~10.6% crisp overshoot, settles in 0.35s)
function springSettle(tau, zeta = 0.58, wn = 26.0) {
  if (tau <= 0) return 0;
  if (tau >= 0.70) return 1;
  const wd = wn * Math.sqrt(1 - zeta * zeta);
  const env = Math.exp(-zeta * wn * tau);
  return 1 - env * (Math.cos(wd * tau) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * tau));
}

// Deterministic Cubic Bezier Evaluator + Arc-Length Lookup Table (256 samples)
function cubicPoint(P, u) {
  const m = 1 - u;
  return [
    m*m*m*P[0][0] + 3*m*m*u*P[1][0] + 3*m*u*u*P[2][0] + u*u*u*P[3][0],
    m*m*m*P[0][1] + 3*m*m*u*P[1][1] + 3*m*u*u*P[2][1] + u*u*u*P[3][1],
  ];
}
function cubicTangent(P, u) {
  const m = 1 - u;
  const dx = 3*m*m*(P[1][0]-P[0][0]) + 6*m*u*(P[2][0]-P[1][0]) + 3*u*u*(P[3][0]-P[2][0]);
  const dy = 3*m*m*(P[1][1]-P[0][1]) + 6*m*u*(P[2][1]-P[1][1]) + 3*u*u*(P[3][1]-P[2][1]);
  const len = Math.hypot(dx, dy) || 1;
  return [dx / len, dy / len];
}
function buildArcLut(P, samples = 256) {
  const s = new Float64Array(samples + 1);
  let prev = cubicPoint(P, 0);
  for (let i = 1; i <= samples; i++) {
    const cur = cubicPoint(P, i / samples);
    s[i] = s[i - 1] + Math.hypot(cur[0] - prev[0], cur[1] - prev[1]);
    prev = cur;
  }
  return { s, total: s[samples], uAt(dist) {
    const d = Math.max(0, Math.min(s[samples], dist));
    let lo = 0, hi = samples;
    while (lo + 1 < hi) { const mid = (lo + hi) >> 1; if (s[mid] < d) lo = mid; else hi = mid; }
    const span = s[hi] - s[lo] || 1;
    return (lo + (d - s[lo]) / span) / samples;
  }};
}
```

---

## 4. Signature Hero Motion Motifs

### 4.1 Motif A (`0.00 – 5.20 s`) — Opening Biological Blueprint Stage

**Composition:** Left column (`x ∈ [96, 860]`) holds the faceted emerald emblem, mono eyebrow (`FIGSMITH · OPEN SCIENCE INFRA`), display lockup (`"Publication figures."` / `"Built as vectors."`), and calm mono spec line (`"Rust + SVG/PDF · 2,020+ Verified Icons · 16 Journal Presets"`). Right architectural blueprint stage (`x ∈ [920, 1824]`, `y ∈ [96, 984]`, framed with precision millimeter ticks every `24 px`, major ticks every `96 px`, and corner registration crosshairs at `(920, 96)`, `(1824, 96)`, `(920, 984)`, `(1824, 984)`) renders the live parametric biological geometry.

#### A.1 Curved Phospholipid Bilayer + Animated Bezier Drafting Handles

Matches FigSmith's real parametric bilayer (`apps/web/src/bio/primitives.ts`: `5 mm` thickness, `0.55 mm` head radius, `1.3 mm` spacing) scaled at `10.5 px/mm` on the right stage:

- **Time-varying cubic spine `P_mem(t)`** (gentle sculptural flex proving parametric editing, NOT static clip art):
  - `flex(t) = 38 * Math.sin(PI * S(1.40, 4.40, t))`
  - `P0 = [968, 412]`
  - `P1 = [1190, 206 - flex(t)]`
  - `P2 = [1545, 598 + flex(t) * 0.85]`
  - `P3 = [1776, 372]`
- **Progressive assembly envelope:** `drawU(t) = S(0.18, 2.35, t)`, total arc length `L = lut.total`, head pitch `Δs = 13.65 px` (`1.3 mm × 10.5`), bilayer half-thickness `h = 26.25 px` (`2.5 mm × 10.5`), head radius `r_h = 5.78 px` (`0.55 mm × 10.5`).
- **Continuous hydrophobic core ribbon:** Build upper/lower offset polylines `C_±(s) = B(u) ± N(u) · (h - r_h * 0.5)` for `s ∈ [0, drawU(t) · L]` where `N(u) = [-T_y(u), T_x(u)]`. Fill core with `rgba(52, 211, 153, 0.08)` (blueprint emerald-slate tint) before tails.
- **Individual lipid monomers (`k = 0..K-1`, `s_k = (k + 0.5) * Δs`):**
  - Per-head arrival: `a_k = arrival((drawU(t) * L - s_k) / 48.0)`. Skip if `a_k <= 0.01`.
  - For both leaflets `side ∈ {-1, +1}`:
    - Head center `H = B(u_k) + side · N(u_k) · h`.
    - Two inward S-curved tails offset laterally by `±0.42 · r_h · T(u_k)`, spanning from `H - side · N(u_k) · r_h` to `B(u_k) + side · N(u_k) · 3.2` with cubic wave offset `±2.1 px · T(u_k)` (`stroke = rgba(169, 183, 200, 0.58 * a_k)`, `lineWidth = 1.45 px → 0.75 px`).
    - Head circle of radius `r_h * (0.35 + 0.65 * a_k)`: fill radial gradient `(32%, 28%)` `#6ee7b7 → #10b981 → #065f46`, hairline `1.1 px` `#a7f3d0` rim on active frontier (`a_k < 0.98`).
- **Glowing Emerald Bezier Drafting Handles (Canvas2D crisp strokes + WebGL2 `emissive` FBO):**
  - Appear cleanly at `hVis(t) = S(0.45, 1.05, t) * (1 - S(4.55, 5.05, t))`.
  - Draw dashed emerald tangent struts `P0—P1` and `P2—P3` (`#34d399`, `1.5 px`, dash `[6, 5]`), square anchor nodes at `P0, P3` (`10 × 10 px`), circular Bezier handle knobs at `P1, P2` (`r = 6.5 px`, white core + `#34d399` ring).
  - Stamp `28 px` radial `#34d399` halos (`intensity = 1.40`) into the `emissive` FBO at `P1(t)` and `P2(t)` plus a travelling cyan-emerald tangent highlight pulse along `P0—P1` while `flex(t)` moves (`1.40 – 4.40 s`), with subtle mono coordinate readout beside `P1`: `B₁ (1190, 168) · κ = 0.042 mm⁻¹`.

#### A.2 Parametric B-DNA Double Helix (`130°` Groove Phase, `10.5 bp/turn`, Depth-Sorted Crossings)

Anchored cleanly across the lower-right blueprint bay (`y ∈ [660, 860]`) so it never collides with the upper bilayer:

- **Spine:** Gently arched open cubic `Q0 = [988, 792]`, `Q1 = [1250, 718]`, `Q2 = [1510, 842]`, `Q3 = [1766, 744]`.
- **Helix parameters (matching `apps/web/src/bio/primitives.ts`):**
  - Wavelength `λ = 168 px` (`16 mm × 10.5`), amplitude `A = 33.6 px` (`3.2 mm × 10.5`), wavenumber `ω = 2π / λ`, major/minor groove phase shift `Δφ = 130° = 2.26893 rad`, gentle phase drift `φ_0(t) = 0.65 * t` (slow optical rotation), progressive reveal `u_dna(t) = S(0.55, 2.70, t)`.
- **Strand equations at arc length `s ∈ [0, u_dna(t) · L_dna]`:**
  - `y_1(s) = A · sin(ω s + φ_0)`, depth `z_1(s) = cos(ω s + φ_0)`
  - `y_2(s) = A · sin(ω s + φ_0 + Δφ)`, depth `z_2(s) = cos(ω s + φ_0 + Δφ)`
  - Screen positions: `R_i(s) = Q(u(s)) + N(u(s)) · y_i(s)` for `i ∈ {1, 2}`.
- **Exact Depth-Sorted Crossing Order (never draw one whole strand last!):**
  - Sample spine at `Δs = 4 px` segments. For each micro-segment `[s_m, s_{m+1}]`, evaluate `z_1, z_2` at midpoint:
    1. Draw the **rear** strand (`min(z_1, z_2)`) first (`#1e3a4c` outer `6.2 px`, `#38bdf8` body `4.2 px` at `72%` opacity).
    2. For base-pair rungs placed every `λ / 10.5 = 16.0 px`: draw paired rounded half-rungs from `R_1(s)` to midpoint minus `3.0 px` gap, and `R_2(s)` to midpoint plus `3.0 px` gap (`#6ee7b7` / `#94a3b8`, `2.6 px` round cap).
    3. Draw a `10 px` obsidian knockout halo (`#07090d`, `85%` alpha) under crossing zones (`|y_1 - y_2| < 12 px`) right before painting the **front** strand (`max(z_1, z_2)`): `#0a2a24` contour `6.4 px`, `#34d399` emerald body `4.4 px`, `#a7f3d0` upper-left specular highlight `1.2 px`.

#### A.3 Faceted Emerald Emblem Rotation & Bloom

- Anchored at `(126, 252)` (`size = 64 px` beside `FIGSMITH · OPEN SCIENCE INFRA` eyebrow):
  - Entry `e = arrival((t - 0.12) / 0.80)`.
  - Rotation `θ(t) = (1 - e) * 0.314 + 0.045 * Math.sin(t * 0.9)` (`18° → 0°` settle + calm breath).
  - Specular highlight angle sweeps cleanly across the facets over `t ∈ [1.10, 2.80]` while `emblemGlowTex` stamps at `opacity = 0.72 * e` into `emissive`.
- **Shutter Transition into Act 2 (`5.00 – 5.36 s`):** Crisp vertical paper wipe from `x = 1920 → 0` with `q = S(5.00, 5.36, t)` and a `3 px` emerald leading laser edge (`#34d399` in `emissive`), cleanly revealing Warm Editorial Paper with zero translucent blending of dark & light text.

---

### 4.2 Motif B (`5.20 – 12.20 s`) — Style Switch & Journal Caliper Reveal

**Composition:** Warm Editorial Paper desk (`#f8f7f3`), top header row (`y ∈ [96, 198]`, separated by `1.5 px` `#111214` rule at `y = 212`), central pure-white `#ffffff` journal artboard specimen (`y ∈ [264, 868]`), and clean bottom proof strip (`y ∈ [906, 984]`).

#### B.1 Tactile `Editorial Flat` ↔ `Studio 3D` Pill Toggle & Diagonal Sheen Wipe

- **Segmented Pill Geometry** (`x = 1236, y = 104, w = 588, h = 68, r = 34`, aligned cleanly to right margin `1824`):
  - Track: `#ffffff` fill, `1.5 px` `#cfd4dc` stroke.
  - Active sliding thumb (`w = 290, h = 60, r = 30`, `4 px` inset): `#111214` solid fill with a `6 px` `#34d399` live emerald dot next to the active label.
  - Slide parameter `u_style(t)`:
    - `5.20 – 7.35 s`: `u_style = 0.0` (**`Editorial Flat`** — matte *Nature Reviews* vector paper, zero gradients, white DNA crossing knockouts, crisp `fs_ed_*` icons: `fs_ed_cas9_rnp`, `fs_ed_lnp_cutaway`, `fs_ed_mitochondrion_cutaway`).
    - `7.35 – 7.85 s`: `u_style = S(7.35, 7.85, t)` sliding smoothly `0 → 1` into **`Studio 3D`** (`fs_studio_spcas9_r_loop`, `fs_studio_lipid_nanoparticle_cutaway`, `fs_studio_mitochondrion_cutaway`, radial-shaded bilayer heads, glossy 3-layer B-DNA with 14% clipped crossing shadows).
    - `9.65 – 10.10 s`: `u_style = 1 - S(9.65, 10.10, t)` snapping cleanly back to **`Editorial Flat`** right before the `3×` vector hairline loupe!
  - **Inverted Label Clipping (BondSmith technique):** Render both labels (`Editorial Flat` at `x = 1383`, `Studio 3D` at `x = 1677`, `24 px Geist Mono 500`) in `#111214`, then clip to the sliding thumb rounded-rect `x_thumb = 1240 + 290 * u_style` and redraw both labels in `#ffffff`!
  - **Synchronized Shader Wipe:** Drive `paperPlate`'s `wipe` uniform linearly with `u_style`: `wipe = lerp(-0.18, 1.32, u_style)` (and reverse `lerp(1.32, -0.18, 1 - u_style)` on return), emitting the `3 px` emerald optical sheen line in `emissive` as matte flat geometry transforms seamlessly into shaded 3D anatomy across the exact same vector anchor coordinates!

#### B.2 Swiss Millimeter Journal Column Caliper (`183 mm` ↔ `184 mm` ↔ `174 mm`)

Anchored immediately above the specimen artboard (`y = 248`), measuring true physical column width at fixed `pxPerMm = 6.20 px/mm` (`183 mm = 1134.6 px`, `184 mm = 1140.8 px`, `174 mm = 1078.8 px`, centered at `x_c = 710` on the left-center stage while the right panel hosts the loupe/specs):

- **Exact Journal Preset Schedule (grounded in `crates/figsmith-core/src/schema.rs`):**
  - `5.20 – 7.95 s`: **`Nature 2-col`** — `183.0 mm`, panel letter `a` (`8 pt` lowercase bold), min body `5 pt` / `7 pt` default.
  - `7.95 – 8.40 s` → holds to `9.45 s`: **`Science 3-col`** — `184.0 mm`, panel letter `A` (`9 pt` uppercase bold), min body `5 pt` / `7 pt` default.
  - `9.45 – 9.90 s` → holds to `12.20 s`: **`Cell 2-col`** — `174.0 mm`, panel letter `A` (`12 pt` uppercase bold), min body `6 pt` / `7 pt` default.
- **Deterministic Caliper Width Equation:**
  - `w_mm(t) = lerp(lerp(183.0, 184.0, S(7.95, 8.40, t)), 174.0, S(9.45, 9.90, t))`
  - `halfW(t) = 0.5 * w_mm(t) * 6.20`
  - Draw horizontal Swiss dimension line from `x_c - halfW` to `x_c + halfW` at `y = 250` (`#059669`, `2.0 px`), vertical end-stop ticks `y ∈ [236, 264]` (`2.2 px`), minor `10 mm` scale hash marks along the bar, and a clean `#f8f7f3` pill knockout centered at `(x_c, 250)` displaying `${w_mm.toFixed(1)} mm  ·  ${presetLabel}` in `22 px Geist Mono 500` (`#057a5a`) — with subtle red tolerance ticks (`#e11d48`) pulsing briefly (`0.25 s`) when `Cell 2-col` tightens from `184 mm → 174 mm` and the artboard cleanly reflows with zero text overlap!

#### B.3 `3×` True-Vector Magnifier Loupe (`10.15 – 12.20 s`)

- **Purpose:** Visually prove that FigSmith exports real resolution-independent vector geometry (`0.50 pt` hairlines, crisp `Arimo` + `STIX Two Math` math runs like `ΔG° = −12.4 kcal·mol⁻¹` and `50 µm`), never blurry raster clip art.
- **Entry & Glide Path:**
  - `lIn = springSettle(t - 10.15, 0.72, 20.0)` (scale `0.78 → 1.0`, opacity `S(10.15, 10.42, t)`).
  - Target point on artboard: `T_art(t) = [lerp(820, 960, S(10.50, 11.75, t)), lerp(560, 515, S(10.50, 11.75, t))]`, centered directly on a crisp `0.50 pt` vector leader junction and `Arimo / STIX Two Math` annotation.
  - Loupe center on screen: `L_pos = [1496, 540]`, `radius = 188 px`, connected to a `62 × 62 px` emerald target reticle on the artboard via two fine `1.4 px` `#059669` tangent leader lines.
- **True `3×` Vector Rendering (NEVER upscaled bitmap):**
  - Render the exact underlying SVG/Canvas2D scene graph directly into `c2dLoupe` (`1024 × 1024`) with transform `ctx.translate(512, 512); ctx.scale(3.0 * (1024 / 376), 3.0 * (1024 / 376)); ctx.translate(-T_art.x, -T_art.y)`.
  - Pass `texLoupe` into `loupeGlass` shader (Section 2.5).
  - Below the loupe (`y = 772`), display three aligned mono verification chips (`21 px Geist Mono`):
    `3× LOUPE  ·  0.50 pt HAIRLINE` / `Arimo + STIX Two Math  ·  100% VECTOR`

---

### 4.3 Motif C (`12.20 – 22.40 s`) — In-App AI Copilot + Live MCP Assembly (THE SHOWSTOPPER BEAT)

**Shutter Entry (`12.02 – 12.36 s`):** Clean horizontal obsidian Studio wipe (`#07090d`) with a `3 px` cyan-emerald leading edge (`#38bdf8 → #34d399`), transitioning from light paper into the signature split-screen Studio workspace.

#### C.1 Exact Split-Screen Studio Layout (`1920 × 1080`, `96 px` Outer Safe Zone)

| Region | Bounds `(x, y, w, h)` | Surface | Contents |
| :--- | :--- | :--- | :--- |
| **Top Studio Bar** | `(96, 76, 1728, 52)` | `#0c0f15` (`1 px #27303f` bottom rule) | Left: `24 px` FigSmith emblem + `FigSmith Studio` + `crispri-screen.figsmith`; Right: Live `6 px` `#34d399` dot + **`Claude Code · Sonnet · Open Local · MCP :47861`** + Reviewer #2 status badge |
| **Left Copilot & MCP Drawer** | `(96, 148, 560, 836)` | `#0c0f15`, `r = 14 px`, `1 px #27303f` border | Prompt input card (`y = 172..312`) + Live MCP Tool-Call Stream (`6` sequential pills, `y = 336..876`, `86 px` row pitch) + bottom privacy badge (`Tier 1: Open Local · 127.0.0.1:47861`) |
| **Bridge Gutter** | `(656, 148, 48, 836)` | `#07090d` | Clean negative space traversed by glowing emerald-cyan WebGL2 MCP packet arcs |
| **Right Artboard Well** | `(704, 148, 1120, 836)` | `#0a0d13` well (`1 px #1f2733` frame) | Header caption `Nature 2-col  ·  183 × 104 mm  ·  Editorial Flat` + centered pure-white `#ffffff` **Artboard Sheet** at **`(744, 212, 1040, 592)`** (`5.683 px/mm`) + bottom live audit telemetry bar (`y = 836..956`) |

#### C.2 Prompt Typing & Blinking Emerald Cursor (`12.35 – 14.05 s`)

- **Prompt string (72 chars, fits cleanly in 3 lines at `24 px Plus Jakarta Sans 500` inside `512 px` inner width):**
  `"Build a Nature 2-col CRISPRi screening workflow with Reviewer #2 check."`
- **Deterministic character count:**
  - `u_type = unit((t - 12.40) / 1.45)`
  - `nChars = Math.floor(u_type * prompt.length)`
  - Caret blink (`2 Hz` square wave during idle, solid while actively typing):
    `caretAlpha = (u_type < 1.0) ? 1.0 : (Math.floor((t - 13.85) * 4.0) % 2 === 0 ? 1.0 : 0.15)`
  - Draw `10 × 26 px` `#34d399` emerald block cursor right after the last typed character, with a soft `18 px` emerald glow in `emissive`.

#### C.3 Six Sequential MCP Tool-Call Pills & Exact Choreography

Every tool name matches [`docs/AGENT_INTEGRATION.md`](file:///Users/hyojaelee/Projects/FigSmith/docs/AGENT_INTEGRATION.md) verbatim:

| # | Tool Call Pill Label | Payload Subtitle (Mono `18 px`) | Start `t_0` | Arc Flight `Δt_arc` | Complete `t_done` | Pill Anchor `P_src` `(x, y)` |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: |
| 1 | `search_icons` | `crispri · plasmid · lenti · facs · ngs` | `14.05 s` | `0.38 s` | `14.55 s` | `(636, 374)` |
| 2 | `create_journal_plate` | `nature-2col · 183 × 104 mm` | `14.55 s` | `0.42 s` | `15.10 s` | `(636, 460)` |
| 3 | `place_icon ×5` | `5 verified fs_ed_* CRISPRi icons` | `15.10 s` | `5 × 0.34 s` (stagger `0.34 s`) | `17.35 s` | `(636, 546)` |
| 4 | `connect_nodes ×4` | `east → west · SBGN transport dashed` | `17.35 s` | `4 × 0.28 s` (stagger `0.24 s`) | `18.65 s` | `(636, 632)` |
| 5 | `add_text_label ×6` | `Arimo Bold · 7 pt · zero-overlap` | `18.65 s` | `0.40 s` | `19.65 s` | `(636, 718)` |
| 6 | `run_reviewer_audit` | `FIG-001..FIG-015 · print preflight` | `19.65 s` | `0.35 s` + `1.35 s` laser | `21.45 s` | `(636, 804)` |

- **Pill Visual States (deterministic function of `t`):**
  - `t < t_0`: Hidden (`alpha = 0`).
  - `t ∈ [t_0, t_done)`: Slides up `14 px` with `arrival((t - t_0) / 0.22)`; `#121824` fill, animated `#38bdf8 → #34d399` cyan-emerald border (`1.5 px`), pulsing `8 px` cyan dot, live monotonic ms counter (`Math.round(lerp(2, latencyMs, unit((t - t_0)/(t_done - t_0)))) + ' ms'`).
  - `t >= t_done`: Settles to calm `#0f151d` fill, subtle `1 px` `rgba(52, 211, 153, 0.35)` border, crisp emerald checkmark `✓` on right, fixed verified latency (`12 ms`, `6 ms`, `28 ms`, `11 ms`, `9 ms`, `18 ms`).

#### C.4 Glowing Emerald-Cyan MCP Packet Arcs (WebGL2 `emissiveArc` Shader)

For every packet emission `(P_src, P_dst, t_launch, dur)`:
- Control point `P_mid = [0.5 * (P_src.x + P_dst.x), Math.min(P_src.y, P_dst.y) - 96 - 0.10 * Math.abs(P_dst.x - P_src.x)]` (clean upward architectural arch across the Studio gutter).
- `headS = ((t - t_launch) / dur) * 1.32` (reaches `1.0` at `t_hit = t_launch + dur / 1.32`, then comet tail drains smoothly to `1.32`).
- `impactT = t - t_hit`.
- `opacity = smoothstep(0.0, 0.06, t - t_launch) * (1.0 - smoothstep(dur * 0.95, dur + 0.55, t - t_launch))`.
- Colors: `colStart = vec3(0.2196, 0.7412, 0.9725)` (`#38bdf8`) → `colEnd = vec3(0.2039, 0.8275, 0.6000)` (`#34d399`).

#### C.5 Five Verified CRISPRi Icons, Four Dashed SBGN Connectors & Six Non-Overlapping Labels

Inside the pure-white `Nature 2-col` artboard `(x0 = 744, y0 = 212, w = 1040, h = 592)`:

- **5 Verified FigSmith Catalog Icons** (loaded directly from `apps/web/public/packs/core-web-catalog.json` / normalized SVGs; `118 × 118 px` render box centered along `y_row = 468`, horizontal centers evenly spaced at `x_i = 856 + i * 204` for `i = 0..4`, guaranteeing `86 px` clear arrow span between adjacent bounding boxes):
  1. `i = 0` (`x = 856`): **`fs_ed_plasmid_vector`** — *1. sgRNA Plasmid* (`t_hit = 15.38 s`)
  2. `i = 1` (`x = 1060`): **`fs_ed_lentivirus_vector`** — *2. Lentivirus Prep* (`t_hit = 15.72 s`)
  3. `i = 2` (`x = 1264`): **`fs_ed_cas9_rnp`** *(composited inside clean editorial cell membrane outline, or `fs_studio_epigenetic_dcas9_effectors`)* — *3. dCas9-KRAB Cells* (`t_hit = 16.06 s`)
  4. `i = 3` (`x = 1468`): **`fs_ed_flow_cytometer`** — *4. FACS Sorter* (`t_hit = 16.40 s`)
  5. `i = 4` (`x = 1672`): **`fs_ed_sequencing_flowcell`** — *5. NGS Flowcell* (`t_hit = 16.74 s`)
- **Crisp Overshoot Spring Settle (`i = 0..4`):**
  - `s_i = springSettle(t - t_hit_i, 0.58, 26.0)`
  - Draw icon `i` at `(x_i, y_row + 14 * (1 - s_i))` with scale `0.62 + 0.38 * s_i` and `alpha = unit((t - t_hit_i) / 0.14)`.
  - Brief `0.32 s` dashed emerald selection bounding box (`rgba(52, 211, 153, 0.65)`) + 4 corner snap handles flash around icon `i` as it settles, visually echoing FigSmith's live MCP hit-test!
- **4 Dashed SBGN `east → west` Connectors (`i = 0..3`):**
  - Launch times `t_conn_i = 17.42 + i * 0.24`, draw duration `0.34 s`.
  - Exact port coordinates: `E_i = (x_i + 64, y_row)` → `W_{i+1} = (x_{i+1} - 66, y_row)` (span `74 px`, crisp `6 px` port clearance).
  - Progress `u_c = S(t_conn_i, t_conn_i + 0.34, t)`.
  - Shaft: `#233044`, `2.6 px` (`0.65 pt` physical equivalent at `5.68 px/mm`), `setLineDash([7, 5])`, animated from `E_i` to `lerp(E_i.x, W_{i+1}.x - 10, u_c)`.
  - Tapered SBGN arrowhead (`12.5 × 8.5 px` matching FigSmith's `2.2 × 1.5 mm` spec) translates with the growing tip and locks cleanly onto `W_{i+1}` with a `0.25 s` cyan-emerald port snap pip (`r = 4 px`).
- **6 Crisp Bold Labels (`Arimo Bold`, zero overlap mathematically guaranteed):**
  - Panel header (`t_lbl_0 = 18.72 s`): `a` (`30 px Arimo Bold`, `#111214`) + `Pooled CRISPRi perturbation screen` (`26 px Arimo Bold`, `#111214`) anchored at `(784, 266)` — `54 px` top inset, `142 px` clear above icons.
  - 5 Numbered step captions (`t_lbl_{i+1} = 18.82 + i * 0.13`, `i = 0..4`):
    - Numbered pill badge (`22 × 22 px` `#111214` circle with `#ffffff` bold numeral `1..5`) + 2-line max `Arimo Bold 22 px` `#111214` label centered at `(x_i, 578)` (max width `176 px` inside `204 px` column pitch → guaranteed `>= 28 px` horizontal whitespace gap between neighboring labels!).
    - Secondary `Arimo Regular 18 px` `#4c5460` sub-caption at `(x_i, 636)` (`sgRNA library`, `MOI 0.3`, `dCas9–KRAB`, `Top/bottom 15%`, `sgRNA counts`), fading up `8 px` via `arrival((t - t_lbl) / 0.32)`.

#### C.6 Reviewer #2 Preflight Laser Sweep & `✓ 100 PASS · 0 ERRORS` Flip (`20.00 – 22.40 s`)

- **Top-to-Bottom Laser Sweep (`20.00 – 21.35 s`):**
  - `u_scan = S(20.00, 21.35, t)`
  - `scanY = lerp(212, 804, u_scan)` inside artboard rect `(744, 212, 1784, 804)` via `laserSweep` shader (`colCore = #34d399`, `colWake = #f59e0b`).
  - `opacity = smoothstep(0.0, 0.08, u_scan) * (1.0 - smoothstep(0.90, 1.0, u_scan))`.
- **Live Passing Micro-Callouts Triggered as `scanY` Crosses Each Band:**
  - `scanY >= 266`: Margin & panel-letter tick (`5 mm safe · Nature 'a'` — amber flash `0.18 s` → `#059669` green check).
  - `scanY >= 468`: Icon provenance & stroke tick (`5/5 CC0/OFL · >= 0.50 pt` — amber → green).
  - `scanY >= 578`: Typography & overlap tick (`Arimo 7 pt · 0 overlaps` — amber → green).
  - `scanY >= 720`: CVD Okabe-Ito & export tick (`CVD-safe · PDF/SVG ready` — amber → green).
- **Badge Flip (`21.35 – 21.65 s`):**
  - Top-right Reviewer #2 pill (at `(1488, 84, 336, 38)`) and mirrored prominent pill inside bottom telemetry bar (`(1340, 868, 444, 56)`):
  - Flip parameter `f = S(21.35, 21.65, t)`. Scale Y vertically by `|cos(f * PI)|` (`1 → 0 → 1`) to execute a razor-crisp kinetic flip:
    - `f < 0.5`: Amber pill (`rgba(245, 158, 11, 0.16)` fill, `#f59e0b` border & text): `● REVIEWER #2 · AUDITING 15/15`
    - `f >= 0.5`: Emerald pill (`rgba(10, 172, 128, 0.22)` fill, `#34d399` border, `#6ee7b7` text): **`✓ 100 PASS · 0 ERRORS`**
  - Emit a single clean `0.55 s` radial emerald bloom pulse (`intensity = 1.35`) in `emissive` centered on the flipped badge at `t = 21.50 s`, then hold crisp and still through `22.40 s` so viewers read the completed publication figure effortlessly!

---

### 4.4 Motif D (`22.40 – 28.00 s`) — Clean Finale, Seamless Loop & Encoding Guardrails

#### D.1 Climax & Endcard Choreography

- **Beat 4A (`22.40 – 24.95 s`) — Statement Climax on Obsidian `#07090d` (`gridAmt = 0.72`):**
  - `22.40 – 23.60 s`: Centered **`$0. Forever.`** (`126 px Plus Jakarta Sans 700`, gradient `#fef3c7 → #6ee7b7`, `arrival((t - 22.48) / 0.55)`) + emerald scanning hairline rule (`y = 588`, width `920 px`) + mono subhead (`"No $468/yr seats · No cloud lock-in · No watermarks"`, `26 px Geist Mono`, `#a9b7c8`).
  - `23.60 – 24.95 s`: Crisp vertical swap (`-28 px` out, `+36 px` in) into **`Free. Local. Open source.`** (`116 px Plus Jakarta Sans 700`, `#f3f6fa → #6ee7b7`) + mono spec (`"2,020+ Verified Icons · 16 Journal Presets · 28 MCP Tools · MIT"`, `25 px Geist Mono`, `#bfd2e6`).
- **Beat 4B (`24.95 – 28.00 s`) — Emerald Optical Rings Finale Lockup (`ringsAmt = 0.95`, `finale = 1.0`):**
  - `stageBg` centers concentric faceted emerald aperture rings & blueprint reticle at `(960, 540)` with `centerClear = smoothstep(195., 335., r)` keeping the inner wordmark crystal clear.
  - Faceted emerald emblem at `(960, 344)`, `size = 148 px * zoom` (`zoom = 1 + 0.025 * S(24.95, 27.60, t)`), rotating `14° → 0°` on entry (`arrival((t - 24.98) / 0.78)`), paired with `emblemGlowTex` in `emissive`.
  - Wordmark **`FigSmith`** (`122 px Plus Jakarta Sans 700`, `#f3f6fa → #d1fae5`) centered at `(960, 566)` with a diagonal optical specular gloss sweep over `t ∈ [25.55, 27.15]`.
  - URL & Suite line: `github.com/jameshyojaelee/FigSmith` (`32 px Geist Mono 500`, `#6ee7b7` → `#38bdf8`, `y = 664`) and `Open Science Infra  ·  Bio for Humanity` (`23 px Geist Mono 500`, `#a9b7c8`, `y = 716`).

#### D.2 Seamless Loop Architecture

- **Global Fade Envelope:** `fade(t) = S(0.00, 0.42, t) * (1.0 - S(27.45, 27.98, t))`.
- Both Frame `0` (`t = 0.000 s`) and Frame `1679` (`t = 27.983 s`) converge cleanly to pure `#07090d` obsidian (`fade = 0.0`).
- **Exact Loop Parity Option (for MP4 infinite social loops, matching BondSmith):** Either rely on the zero-energy `#07090d` bookends (which loop invisibly with zero jump), OR reuse Frame `0`'s IDR packet verbatim via FFmpeg `concat` demuxer as the closing frame and verify decoded equality with `ffmpeg -vf 'select=eq(n\,0)+eq(n\,1679)' -f framemd5 -`.

#### D.3 Exact Anti-Smudge Direct-RGB WebP & BT.709 H.264 Guardrails

Inherit and harden every color-management lesson proven in `Pixelogy` and `BondSmith`:

1. **Chrome Launch Flags (mandatory sRGB lock):**
   ```
   --headless --no-first-run --no-default-browser-check
   --use-angle=metal --enable-gpu --force-color-profile=srgb
   --disable-background-timer-throttling --disable-background-networking
   ```
2. **Master 1080p60 BT.709 H.264 Pipe (zero color shift on Safari/QuickTime/X/Chrome):**
   ```bash
   # Pass 1 — Encode straight from raw RGBA WebGL2 frames
   ffmpeg -loglevel error -y \
     -f rawvideo -s 1920x1080 -pixel_format rgba -framerate 60 -i pipe:0 -an \
     -vf "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p" \
     -c:v libx264 -profile:v high -level:v 4.2 -crf 15 -preset slow \
     -maxrate 4800k -bufsize 19200k \
     -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
     raw-master.mp4

   # Pass 2 — Pin H.264 VUI metadata explicitly + faststart moov atom
   ffmpeg -loglevel error -y -i raw-master.mp4 -c:v copy \
     -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:sample_aspect_ratio=1/1 \
     -movflags +faststart figsmith-commercial.mp4
   ```
3. **Anti-Smudge Direct-RGB Full-Keyframe Animated WebP (README & Docs hero):**
   - **Rule 1 — Never transcode H.264 → WebP.** Tap every `4th` rendered `60 Hz` frame (`WEBP_STRIDE = 4` → `15 fps`, `420` frames) directly from `gl.readPixels` into uncompressed `rgb24` PNGs (`compression_level = 2`).
   - **Rule 2 — Pure Full-Frame Keyframes (`minimize_size=False, kmin=0, kmax=1`).** Disabling libwebp inter-frame delta-bbox cropping eliminates dark-obsidian rectangular chroma smudges and left-edge seam glitches completely.
   - **Rule 3 — Deterministic Size Ladder (`<= 7.0 MB` target):**
     `[(1024, 576, 15.0, 82), (960, 540, 15.0, 82), (1024, 576, 12.0, 84), (960, 540, 12.0, 84)]` using `Image.Resampling.LANCZOS`, `method=5`, `loop=0`.
4. **Stationary Dither Anti-Banding:** The `finish` shader adds `±0.60 / 255` spatial-only IGN dither (zero `t` term). This breaks `yuv420p` 8-bit contour steps across dark `#07090d` emerald radial gradients without introducing frame-to-frame shimmer or inflating H.264/WebP bitrates.
5. **Color-Accurate Contact Sheet QC Extraction:** When extracting verification PNGs from `figsmith-commercial.mp4`, always apply:
   ```
   scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24,setparams=color_trc=iec61966-2-1:color_primaries=bt709:colorspace=gbr
   ```
   so FFmpeg does not embed a darkening BT.709 `gAMA` chunk into browser-viewed PNGs.
6. **Mandatory `ffprobe` Automated QC Gate:** Assert `width == 1920`, `height == 1080`, `codec_name == 'h264'`, `profile == 'High'`, `level == 42`, `pix_fmt == 'yuv420p'`, `avg_frame_rate == '60/1'`, `nb_frames == 1680`, `color_space == color_primaries == color_transfer == 'bt709'`, `sample_aspect_ratio == '1:1'`, and `moov < mdat`.

---

## 5. Typography, Safe-Zone & Readability Guardrails

### 5.1 Font Stack & Deterministic Loading

Load and verify all fonts via `new FontFace(...).load()` + `document.fonts.check(...)` before frame `0` (zero fallback to system Arial/Helvetica):

| Font Family | Weights | Source | Usage |
| :--- | :---: | :--- | :--- |
| **Plus Jakarta Sans** | `500`, `600`, `700` | Cached Google Fonts TTF (`/tmp/osi-commercial-work/`) | Commercial hero headlines, act titles, Copilot UI prompts, endcard lockup (tracking `-0.042em` display / `-0.02em` body) |
| **Geist Mono** | `500` | Cached Google Fonts TTF | Swiss calipers, MCP `:47861` telemetry, tool-call pills, Reviewer #2 badges, URLs (`+0.02em..+0.08em`, tabular numerals) |
| **Arimo** | `400`, `700` | Local bundled [`apps/web/public/fonts/Arimo-*.ttf`](file:///Users/hyojaelee/Projects/FigSmith/apps/web/public/fonts) | Authentic journal figure typography on white `Nature` / `Science` / `Cell` artboards (Acts 2 & 3) |
| **STIX Two Math** | `400` | Local bundled [`apps/web/public/fonts/STIXTwoMath-Regular.ttf`](file:///Users/hyojaelee/Projects/FigSmith/apps/web/public/fonts) | Greek/math glyphs (`ΔG°`, `µm`, `κ`, `−`) inside the Act 2 `3×` loupe and Act 3 labels |

### 5.2 Minimum Font-Size Matrix (1080p Master → 540p WebP → Phone X/Twitter Feed)

Every on-screen string MUST meet its floor at `1920 × 1080` so it remains effortlessly readable at `960 × 540` (`0.5×` README WebP) and `~390 px` wide mobile X/Twitter timelines (`~0.20×` CSS px, `~0.60×` Retina):

| Text Tier | Min Size @ 1080p | Effective @ 540p WebP | Weight / Font | Tracking | Max Lines |
| :--- | :---: | :---: | :--- | :---: | :---: |
| **Hero Display / Climax** | **`102 – 126 px`** | `51 – 63 px` | `700` Plus Jakarta Sans | `-0.042 em` | 2 lines |
| **Act Header / Section Title** | **`68 – 78 px`** | `34 – 39 px` | `700` Plus Jakarta Sans | `-0.040 em` | 1 line |
| **Subhead / Value Prop** | **`32 – 40 px`** | `16 – 20 px` | `500` Plus Jakarta Sans | `-0.018 em` | 2 lines |
| **Copilot Prompt & Active Status** | **`24 – 26 px`** | `12 – 13 px` | `500` Plus Jakarta Sans | `-0.012 em` | 3 lines |
| **Artboard Panel Title / Step Labels** | **`22 – 26 px`** | `11 – 13 px` | `700` Arimo | `-0.010 em` | 2 lines |
| **Tool-Call Pills / Caliper / Badges** | **`20 – 22 px`** | `10 – 11 px` | `500` Geist Mono | `+0.015 em` | 1 line |
| **Secondary Mono Sub-Captions (Hard Floor)** | **`18 px`** *(never `< 18 px`!)* | `9 px` | `500` Geist Mono / `400` Arimo | `+0.015 em` | 1 line |

> **Hard Floor Rule:** Zero readable copy below **`18 px`** at `1920 × 1080` (except purely decorative micro-tick numerals inside the `3×` unmagnified artboard before the loupe magnifies them to `54 px`!).

### 5.3 Safe Zones, Column Grids & Contrast Floors

- **Outer Safe Zone (`96 px` all four edges):** All meaningful typography, badges, emblems, artboards, and UI drawers stay inside **`x ∈ [96, 1824]`** (`1728 px` live width) and **`y ∈ [96, 984]`** (`888 px` live height) — except full-bleed ambient stage grids, optical rings, and shutter wipes. (Act 3's compact top Studio bar may start at `y = 76` strictly within `x ∈ [96, 1824]`, keeping all copy `>= 82 px` from the top edge.)
- **Contrast Ratio Floors (verified in sRGB):**
  - Primary copy (`#f3f6fa` on `#07090d` = **`18.1:1`**; `#111214` on `#ffffff` = **`18.7:1`**; `#111214` on `#f8f7f3` = **`17.5:1`**) — strictly **`>= 12:1`**.
  - Secondary mono & captions (`#a9b7c8` on `#07090d` = **`9.6:1`**; `#a9b7c8` on `#0c0f15` = **`9.0:1`**; `#4c5460` on `#f8f7f3` = **`7.2:1`**) — strictly **`>= 7.0:1`** (WCAG AAA).
  - Emerald & accent text:
    - On Obsidian `#0c0f15`: use `#6ee7b7` (`13.1:1`) or `#34d399` (`10.2:1`) and cyan `#38bdf8` (`9.4:1`).
    - On Paper `#f8f7f3` / `#ffffff`: **never** use `#34d399` or `#6ee7b7` for text! Always darken to **`#057a5a`** (`5.2:1` on `#f8f7f3`, `5.5:1` on `#ffffff`) or `#065f46` (`7.6:1`) for caliper labels and pass badges.

### 5.4 Anti-Clutter & Visual Craft Guardrails

1. **One Dominant Focal Action per Second:** Never animate typography, caliper width, and loupe magnification simultaneously; stagger every motion beat by `>= 0.25 s` so the viewer's eye tracks effortlessly.
2. **Whitespace Floor (`>= 32%`):** Every frame retains at least one-third quiet obsidian or warm-paper breathing space. No dense 4-column feature grids, floating tooltip clouds, or stacked marketing stickers.
3. **Zero Label Overlap (Build-Time Assertion):** Every Canvas2D text call inside Acts 2 and 3 runs through a lightweight AABB overlap check during `--proof` mode; any label-to-label or label-to-icon collision throws immediately rather than shipping a cramped frame.
4. **Zero Muddy Dark↔Light Crossfades:** Transitions between Obsidian (`#07090d`) and Warm Paper (`#f8f7f3`) ALWAYS use crisp architectural shutter wipes (`0.34–0.36 s` with a `3 px` emerald/cyan leading hairline), never translucent `alpha` crossfades that turn paper gray.
5. **Authentic Product Grounding Only:** Every icon (`fs_ed_*` / `fs_studio_*`), journal width (`183 / 184 / 174 mm`), MCP tool name (`search_icons`, `create_journal_plate`, `place_icon`, `connect_nodes`, `add_text_label`, `run_reviewer_audit`), port (`:47861`), and font (`Arimo` / `STIX Two Math`) depicted in the commercial matches FigSmith's real shipping codebase byte-for-byte.
