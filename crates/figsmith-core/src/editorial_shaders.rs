//! 100% Filter-Free Pure-Vector Medical-Illustrator Shaders.
//!
//! Every shader compiles deterministically into pure SVG `<path>`, `<clipPath>`, and
//! `<= 2`-stop `<linearGradient>` geometry with **zero** `<filter>`, `<feGaussianBlur>`, or
//! `<feDropShadow>` tags—preserving crisp CMYK RIP output and clean Illustrator editability.

use std::fmt::Write as _;

use serde::{Deserialize, Serialize};

use crate::outline::{ellipse, line, num, polyline, rect, rounded_rect, svg_d, Seg, P};
use crate::schema::{BoxMm, MM_PER_PT};

/// Canonical top-left key-light travel angle in SVG y-down coordinates (`45°`).
pub const DEFAULT_LIGHT_ANGLE_DEG: f64 = 45.0;
/// Warm slate tint used for pure-vector ambient contact shadows.
pub const WARM_SLATE_SHADOW_HEX: &str = "#2E3540";
/// Three concentric ambient shadow opacity tiers (innermost contact umbra to soft outer halo).
pub const AMBIENT_SHADOW_OPACITIES: [f64; 3] = [0.12, 0.07, 0.035];
/// Default sunlit inner highlight hex for directional rim bevels.
pub const RIM_HIGHLIGHT_HEX: &str = "#FFFFFF";
/// Default sunlit highlight opacity, clamped so white text over focal `#0072B2` preserves WCAG >= 4.5:1.
pub const RIM_HIGHLIGHT_OPACITY: f64 = 0.07;
/// Maximum sunlit highlight opacity enforced on SVG emission to protect white-on-focal text contrast.
pub const RIM_HIGHLIGHT_MAX_OPACITY: f64 = 0.07;
/// Default lower-right core shadow crescent hex.
pub const RIM_SHADOW_HEX: &str = "#1E293B";
/// Default lower-right core shadow crescent opacity.
pub const RIM_SHADOW_OPACITY: f64 = 0.16;

/// Default zoom frustum knockout halo width (`1.8 pt` in mm).
pub const ZOOM_KNOCKOUT_WIDTH_MM: f64 = 1.8 * MM_PER_PT;
/// Default zoom frustum outer tangent rail width (`0.6 pt` in mm).
pub const ZOOM_RAIL_WIDTH_MM: f64 = 0.6 * MM_PER_PT;

const MAX_STIPPLE_DOTS: usize = 20_000;

fn sanitize_box(b: BoxMm) -> BoxMm {
    BoxMm {
        x: if b.x.is_finite() { b.x } else { 0.0 },
        y: if b.y.is_finite() { b.y } else { 0.0 },
        w: if b.w.is_finite() && b.w > 0.0 { b.w } else { 0.0 },
        h: if b.h.is_finite() && b.h > 0.0 { b.h } else { 0.0 },
    }
}

fn xml_escape_attr(raw: &str) -> String {
    let mut out = String::with_capacity(raw.len());
    for c in raw.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&apos;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            _ => out.push(c),
        }
    }
    out
}

// ---------------------------------------------------------------------------------------------
// 1. Ambient Contact Shadow (3-step pure-vector concentric umbra)
// ---------------------------------------------------------------------------------------------

/// One translucent pure-vector shadow ring inside an [`AmbientContactShadow`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ShadowRing {
    /// Ring tier index: `0` = tightest contact umbra (`0.12`), `1` = mid (`0.07`), `2` = outer (`0.035`).
    pub tier: u8,
    pub bounds: BoxMm,
    pub radius_mm: f64,
    pub opacity: f64,
    pub fill_hex: String,
    #[serde(skip)]
    pub path: Vec<Seg>,
}

/// 3-step concentric translucent pure-vector contact occlusion shadow (zero `<filter>`).
#[derive(Debug, Clone, PartialEq)]
pub struct AmbientContactShadow {
    pub source_bounds: BoxMm,
    pub elevation_mm: f64,
    /// Ordered inner-to-outer (`[0.12, 0.07, 0.035]`).
    pub rings: [ShadowRing; 3],
}

impl AmbientContactShadow {
    /// Emit pure filter-free SVG `<g>` painting outermost ring first and tightest umbra last.
    pub fn to_svg(&self) -> String {
        let mut out = String::from("<g data-shader=\"ambient-contact-shadow\">");
        for ring in self.rings.iter().rev() {
            let fill = xml_escape_attr(&ring.fill_hex);
            let op = if ring.opacity.is_finite() {
                ring.opacity.clamp(0.0, 1.0)
            } else {
                0.0
            };
            let _ = write!(
                out,
                "<path d=\"{}\" fill=\"{fill}\" fill-opacity=\"{}\"/>",
                svg_d(&ring.path),
                num(op)
            );
        }
        out.push_str("</g>");
        out
    }
}

/// Generate a 3-step concentric translucent pure-vector shadow beneath `bounds`.
///
/// Emits exact opacity tiers `0.12 / 0.07 / 0.035` in warm slate (`#2E3540`) with zero SVG
/// filters or Gaussian blur.
pub fn ambient_contact_shadow(
    bounds: BoxMm,
    radius_mm: f64,
    elevation_mm: f64,
) -> AmbientContactShadow {
    let bounds = sanitize_box(bounds);
    let elev = if elevation_mm.is_finite() && elevation_mm > 0.0 {
        elevation_mm
    } else {
        0.5
    };
    let base_r = if radius_mm.is_finite() {
        radius_mm.max(0.0)
    } else {
        0.0
    };

    // Tier parameters: (expansion_factor, vertical_drop_factor, opacity).
    // Choosing Δdy < Δexpand ensures each outer ring strictly encloses the inner ring on all 4 sides
    // while shifting center_y progressively downward for natural overhead contact occlusion.
    let specs: [(f64, f64, f64); 3] = [
        (0.15, 0.25, AMBIENT_SHADOW_OPACITIES[0]),
        (0.45, 0.50, AMBIENT_SHADOW_OPACITIES[1]),
        (0.85, 0.80, AMBIENT_SHADOW_OPACITIES[2]),
    ];

    let make_ring = |tier: usize| -> ShadowRing {
        let (exp_k, dy_k, opacity) = specs[tier];
        let expand = exp_k * elev;
        let dy = dy_k * elev;
        let w = (bounds.w + 2.0 * expand).max(0.0);
        let h = (bounds.h + 2.0 * expand).max(0.0);
        let b = BoxMm {
            x: bounds.x - expand,
            y: bounds.y - expand + dy,
            w,
            h,
        };
        let r = if base_r > 0.0 {
            base_r + expand
        } else {
            expand * 0.6
        }
        .min(w / 2.0)
        .min(h / 2.0)
        .max(0.0);
        ShadowRing {
            tier: tier as u8,
            bounds: b,
            radius_mm: r,
            opacity,
            fill_hex: WARM_SLATE_SHADOW_HEX.to_owned(),
            path: rounded_rect(b.x, b.y, b.w, b.h, r),
        }
    };

    AmbientContactShadow {
        source_bounds: bounds,
        elevation_mm: elev,
        rings: [make_ring(0), make_ring(1), make_ring(2)],
    }
}

// ---------------------------------------------------------------------------------------------
// 2. Directional Rim-Light & Lower-Right Rim Crescent Bevel
// ---------------------------------------------------------------------------------------------

/// Pure-vector directional inner highlight + shaded rim crescent clipped to the node silhouette.
#[derive(Debug, Clone, PartialEq)]
pub struct DirectionalRimBevel {
    pub bounds: BoxMm,
    pub radius_mm: f64,
    pub light_angle_deg: f64,
    /// Outer silhouette used as `<clipPath>`.
    pub clip_path: Vec<Seg>,
    /// Even-odd compound path carving the sunlit inner highlight crescent.
    pub highlight_crescent: Vec<Seg>,
    /// Even-odd compound path carving the lower-right (away-from-light) shadow rim crescent.
    pub rim_shadow_crescent: Vec<Seg>,
    pub highlight_hex: String,
    pub highlight_opacity: f64,
    pub shadow_hex: String,
    pub shadow_opacity: f64,
}

impl DirectionalRimBevel {
    /// Emit pure filter-free SVG `<defs><clipPath>` + clipped highlight & rim crescent `<path>`s.
    pub fn to_svg(&self, clip_id: &str) -> String {
        let esc_id = xml_escape_attr(clip_id);
        let esc_hi = xml_escape_attr(&self.highlight_hex);
        let esc_sh = xml_escape_attr(&self.shadow_hex);
        let hi_op = if self.highlight_opacity.is_finite() {
            self.highlight_opacity.clamp(0.0, RIM_HIGHLIGHT_MAX_OPACITY)
        } else {
            0.0
        };
        let sh_op = if self.shadow_opacity.is_finite() {
            self.shadow_opacity.clamp(0.0, 1.0)
        } else {
            0.0
        };
        let mut out = String::new();
        let _ = write!(
            out,
            "<defs><clipPath id=\"{esc_id}\"><path d=\"{}\"/></clipPath></defs>",
            svg_d(&self.clip_path)
        );
        let _ = write!(
            out,
            "<g data-shader=\"directional-rim-bevel\" clip-path=\"url(#{esc_id})\">"
        );
        let _ = write!(
            out,
            "<path d=\"{}\" fill=\"{esc_hi}\" fill-opacity=\"{}\" fill-rule=\"evenodd\"/>",
            svg_d(&self.highlight_crescent),
            num(hi_op)
        );
        let _ = write!(
            out,
            "<path d=\"{}\" fill=\"{esc_sh}\" fill-opacity=\"{}\" fill-rule=\"evenodd\"/>",
            svg_d(&self.rim_shadow_crescent),
            num(sh_op)
        );
        out.push_str("</g>");
        out
    }
}

fn translate_segs(segs: &[Seg], dx: f64, dy: f64) -> Vec<Seg> {
    segs.iter()
        .map(|s| match *s {
            Seg::M(p) => Seg::M([p[0] + dx, p[1] + dy]),
            Seg::L(p) => Seg::L([p[0] + dx, p[1] + dy]),
            Seg::C(c1, c2, p) => Seg::C(
                [c1[0] + dx, c1[1] + dy],
                [c2[0] + dx, c2[1] + dy],
                [p[0] + dx, p[1] + dy],
            ),
            Seg::Z => Seg::Z,
        })
        .collect()
}

/// Compute a clipped inner sunlit highlight + opposite-side rim shadow crescent using an arbitrary
/// silhouette outline (exact ellipse, polygon, star, or vector path — never a capsule mismatch).
///
/// `light_angle_deg` is the incident light travel direction in SVG y-down screen coordinates
/// (`DEFAULT_LIGHT_ANGLE_DEG = 45.0` = top-left key light casting highlight on upper-left rim
/// and shadow crescent on lower-right rim).
pub fn directional_rim_bevel_for_outline(
    outline: &[Seg],
    bounds: BoxMm,
    light_angle_deg: f64,
) -> DirectionalRimBevel {
    let bounds = sanitize_box(bounds);
    let angle = if light_angle_deg.is_finite() {
        light_angle_deg
    } else {
        DEFAULT_LIGHT_ANGLE_DEG
    };
    let (uy, ux) = angle.to_radians().sin_cos();
    let min_side = bounds.w.min(bounds.h).max(0.0);
    let hi_offset = (min_side * 0.045).clamp(0.18, 0.55).min(min_side * 0.25);
    let sh_offset = (min_side * 0.065).clamp(0.28, 0.85).min(min_side * 0.30);

    let clip_path = outline.to_vec();
    let mut highlight_crescent = clip_path.clone();
    highlight_crescent.extend(translate_segs(outline, ux * hi_offset, uy * hi_offset));

    let mut rim_shadow_crescent = clip_path.clone();
    rim_shadow_crescent.extend(translate_segs(outline, -ux * sh_offset, -uy * sh_offset));

    DirectionalRimBevel {
        bounds,
        radius_mm: 0.0,
        light_angle_deg: angle,
        clip_path,
        highlight_crescent,
        rim_shadow_crescent,
        highlight_hex: RIM_HIGHLIGHT_HEX.to_owned(),
        highlight_opacity: RIM_HIGHLIGHT_OPACITY,
        shadow_hex: RIM_SHADOW_HEX.to_owned(),
        shadow_opacity: RIM_SHADOW_OPACITY,
    }
}

/// Compute a directional rim bevel matched to an exact ellipse inscribed in `bounds` (never a
/// flat-sided stadium/capsule on non-square ovals).
pub fn directional_rim_bevel_ellipse(bounds: BoxMm, light_angle_deg: f64) -> DirectionalRimBevel {
    let bounds = sanitize_box(bounds);
    let c = bounds.center();
    let outline = ellipse(c[0], c[1], bounds.w / 2.0, bounds.h / 2.0);
    directional_rim_bevel_for_outline(&outline, bounds, light_angle_deg)
}

/// Compute a directional rim bevel matched to an exact closed polygon `poly`.
pub fn directional_rim_bevel_polygon(poly: &[P], light_angle_deg: f64) -> DirectionalRimBevel {
    let mut min_x = f64::INFINITY;
    let mut min_y = f64::INFINITY;
    let mut max_x = f64::NEG_INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    for &p in poly {
        if p[0].is_finite() && p[1].is_finite() {
            min_x = min_x.min(p[0]);
            min_y = min_y.min(p[1]);
            max_x = max_x.max(p[0]);
            max_y = max_y.max(p[1]);
        }
    }
    let bounds = if min_x.is_finite() && min_y.is_finite() {
        BoxMm {
            x: min_x,
            y: min_y,
            w: (max_x - min_x).max(0.0),
            h: (max_y - min_y).max(0.0),
        }
    } else {
        BoxMm {
            x: 0.0,
            y: 0.0,
            w: 0.0,
            h: 0.0,
        }
    };
    let outline = polyline(poly, true);
    directional_rim_bevel_for_outline(&outline, bounds, light_angle_deg)
}

/// Compute a clipped inner sunlit highlight + opposite-side rim shadow crescent.
///
/// `light_angle_deg` is the incident light travel direction in SVG y-down screen coordinates
/// (`45.0` = top-left key light casting highlight on upper-left rim and shadow crescent on
/// lower-right rim).
pub fn directional_rim_bevel(
    bounds: BoxMm,
    radius_mm: f64,
    light_angle_deg: f64,
) -> DirectionalRimBevel {
    let bounds = sanitize_box(bounds);
    let angle = if light_angle_deg.is_finite() {
        light_angle_deg
    } else {
        DEFAULT_LIGHT_ANGLE_DEG
    };
    let r = if radius_mm.is_finite() {
        radius_mm.max(0.0)
    } else {
        0.0
    }
    .min(bounds.w / 2.0)
    .min(bounds.h / 2.0)
    .max(0.0);

    let clip_path = rounded_rect(bounds.x, bounds.y, bounds.w, bounds.h, r);
    let mut bevel = directional_rim_bevel_for_outline(&clip_path, bounds, angle);
    bevel.radius_mm = r;
    bevel
}

// ---------------------------------------------------------------------------------------------
// 3. Deterministic Bridson Poisson-Disk Blue-Noise Stippling
// ---------------------------------------------------------------------------------------------

/// One pure-vector blue-noise stipple dot in millimeters.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct StippleDot {
    pub x_mm: f64,
    pub y_mm: f64,
    pub radius_mm: f64,
}

/// Deterministic blue-noise Poisson-disk stipple field for editorial depth & histology texture.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StippleField {
    pub bounds: BoxMm,
    pub min_dist_mm: f64,
    pub seed: u64,
    pub dots: Vec<StippleDot>,
}

impl StippleField {
    /// Modulate dot radii along `light_angle_deg` so dots grow heavier on the shadowed side
    /// (`min_r_mm` on sunlit side → `max_r_mm` on shadowed terminator side).
    pub fn modulate_by_light(&mut self, light_angle_deg: f64, min_r_mm: f64, max_r_mm: f64) {
        if !self.bounds.x.is_finite()
            || !self.bounds.y.is_finite()
            || !self.bounds.w.is_finite()
            || !self.bounds.h.is_finite()
            || self.bounds.w <= 0.0
            || self.bounds.h <= 0.0
        {
            return;
        }
        let angle = if light_angle_deg.is_finite() {
            light_angle_deg
        } else {
            DEFAULT_LIGHT_ANGLE_DEG
        };
        let (uy, ux) = angle.to_radians().sin_cos();
        let c = self.bounds.center();
        let half_span = (ux.abs() * self.bounds.w + uy.abs() * self.bounds.h) / 2.0;
        if half_span <= 1e-9 || !half_span.is_finite() {
            return;
        }
        let lo = if min_r_mm.is_finite() {
            min_r_mm.max(0.01)
        } else {
            0.06
        };
        let hi = if max_r_mm.is_finite() {
            max_r_mm.max(lo)
        } else {
            lo.max(0.24)
        };
        for d in &mut self.dots {
            let proj = (d.x_mm - c[0]) * ux + (d.y_mm - c[1]) * uy;
            let t = ((proj / half_span) * 0.5 + 0.5).clamp(0.0, 1.0);
            d.radius_mm = lo + (hi - lo) * t;
        }
    }

    /// Encode all stipple dots into a single batched pure-vector SVG path `d` attribute.
    pub fn to_svg_path_d(&self) -> String {
        let mut d = String::with_capacity(self.dots.len() * 44);
        for dot in &self.dots {
            if !d.is_empty() {
                d.push(' ');
            }
            let r = dot.radius_mm;
            let x0 = dot.x_mm - r;
            let x1 = dot.x_mm + r;
            let _ = write!(
                d,
                "M{} {}A{} {} 0 1 0 {} {}A{} {} 0 1 0 {} {}Z",
                num(x0),
                num(dot.y_mm),
                num(r),
                num(r),
                num(x1),
                num(dot.y_mm),
                num(r),
                num(r),
                num(x0),
                num(dot.y_mm),
            );
        }
        d
    }

    /// Filter dots strictly to the interior of the ellipse inscribed in `self.bounds`
    /// (inset by each dot's radius so 0 dots spill outside the circle/oval silhouette).
    pub fn clip_dots_to_ellipse(&mut self) {
        let rx = self.bounds.w / 2.0;
        let ry = self.bounds.h / 2.0;
        if rx <= 0.0 || ry <= 0.0 {
            self.dots.clear();
            return;
        }
        let c = self.bounds.center();
        self.dots.retain(|d| {
            let eff_rx = (rx - d.radius_mm).max(0.0);
            let eff_ry = (ry - d.radius_mm).max(0.0);
            if eff_rx <= 0.0 || eff_ry <= 0.0 {
                return false;
            }
            let nx = (d.x_mm - c[0]) / eff_rx;
            let ny = (d.y_mm - c[1]) / eff_ry;
            nx * nx + ny * ny <= 1.0
        });
    }

    /// Filter dots strictly to the interior of closed polygon `poly` (inset by each dot's radius).
    pub fn clip_dots_to_polygon(&mut self, poly: &[P]) {
        if poly.len() < 3 {
            self.dots.clear();
            return;
        }
        self.dots.retain(|d| {
            let p = [d.x_mm, d.y_mm];
            point_in_polygon(p, poly) && min_dist_to_polygon_edges(p, poly) >= d.radius_mm
        });
    }

    /// Emit a filter-free `<clipPath>`-bounded stipple `<g>` clipped to `clip_path` so 0 dots
    /// spill outside circles, ovals, or polygons.
    pub fn to_svg_clipped(
        &self,
        clip_id: &str,
        clip_path: &[Seg],
        fill_hex: &str,
        opacity: f64,
    ) -> String {
        if self.dots.is_empty() {
            return "<g data-shader=\"blue-noise-stipple\"/>".to_owned();
        }
        let esc_id = xml_escape_attr(clip_id);
        let esc_fill = xml_escape_attr(fill_hex);
        let op = if opacity.is_finite() {
            opacity.clamp(0.0, 1.0)
        } else {
            0.0
        };
        let mut out = String::new();
        let _ = write!(
            out,
            "<defs><clipPath id=\"{esc_id}\"><path d=\"{}\"/></clipPath></defs>",
            svg_d(clip_path)
        );
        let _ = write!(
            out,
            "<g data-shader=\"blue-noise-stipple\" clip-path=\"url(#{esc_id})\"><path d=\"{}\" fill=\"{esc_fill}\" fill-opacity=\"{}\"/></g>",
            self.to_svg_path_d(),
            num(op)
        );
        out
    }

    /// Emit a single filter-free `<clipPath>`-bounded `<g>` containing all stipple dots clipped
    /// to `self.bounds`.
    pub fn to_svg(&self, fill_hex: &str, opacity: f64) -> String {
        if self.dots.is_empty() {
            return "<g data-shader=\"blue-noise-stipple\"/>".to_owned();
        }
        let clip_id = format!("stipple-clip-{:x}", self.seed);
        let clip_segs = rect(self.bounds.x, self.bounds.y, self.bounds.w, self.bounds.h);
        self.to_svg_clipped(&clip_id, &clip_segs, fill_hex, opacity)
    }
}

fn point_in_polygon(p: P, poly: &[P]) -> bool {
    let mut inside = false;
    let n = poly.len();
    let mut j = n - 1;
    for i in 0..n {
        let a = poly[i];
        let b = poly[j];
        let cond = (a[1] > p[1]) != (b[1] > p[1]);
        if cond {
            let x_int = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]);
            if p[0] < x_int {
                inside = !inside;
            }
        }
        j = i;
    }
    inside
}

fn min_dist_to_polygon_edges(p: P, poly: &[P]) -> f64 {
    let n = poly.len();
    let mut best = f64::INFINITY;
    for i in 0..n {
        let a = poly[i];
        let b = poly[(i + 1) % n];
        let vx = b[0] - a[0];
        let vy = b[1] - a[1];
        let l2 = vx * vx + vy * vy;
        let t = if l2 > 0.0 {
            (((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / l2).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let proj = [a[0] + t * vx, a[1] + t * vy];
        best = best.min((p[0] - proj[0]).hypot(p[1] - proj[1]));
    }
    best
}

/// Deterministic Bridson blue-noise stippling strictly clipped to the ellipse inscribed in `bounds`.
pub fn bridson_blue_noise_stipple_in_ellipse(
    bounds: BoxMm,
    min_dist_mm: f64,
    seed: u64,
) -> StippleField {
    let mut field = bridson_blue_noise_stipple(bounds, min_dist_mm, seed);
    field.clip_dots_to_ellipse();
    field
}

/// Deterministic Bridson blue-noise stippling strictly clipped to closed polygon `poly`.
pub fn bridson_blue_noise_stipple_in_polygon(
    poly: &[P],
    min_dist_mm: f64,
    seed: u64,
) -> StippleField {
    let mut min_x = f64::INFINITY;
    let mut min_y = f64::INFINITY;
    let mut max_x = f64::NEG_INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    for &p in poly {
        if p[0].is_finite() && p[1].is_finite() {
            min_x = min_x.min(p[0]);
            min_y = min_y.min(p[1]);
            max_x = max_x.max(p[0]);
            max_y = max_y.max(p[1]);
        }
    }
    let bounds = if min_x.is_finite() && min_y.is_finite() {
        BoxMm {
            x: min_x,
            y: min_y,
            w: (max_x - min_x).max(0.0),
            h: (max_y - min_y).max(0.0),
        }
    } else {
        BoxMm {
            x: 0.0,
            y: 0.0,
            w: 0.0,
            h: 0.0,
        }
    };
    let mut field = bridson_blue_noise_stipple(bounds, min_dist_mm, seed);
    field.clip_dots_to_polygon(poly);
    field
}

/// Deterministic `SplitMix64` PRNG (zero external RNG dependencies).
struct SplitMix64(u64);

impl SplitMix64 {
    fn new(seed: u64) -> Self {
        Self(seed)
    }

    fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    /// Uniform float in `[0.0, 1.0)`.
    fn next_f64(&mut self) -> f64 {
        ((self.next_u64() >> 11) as f64) * (1.0 / ((1u64 << 53) as f64))
    }
}

/// Deterministic Bridson (2007) Poisson-disk blue-noise sampling inside `bounds`.
///
/// Guarantees every pair of dots satisfies Euclidean spacing `>= min_dist_mm`, zero grid Moiré,
/// and bit-identical repeatability for a given `(bounds, min_dist_mm, seed)`.
pub fn bridson_blue_noise_stipple(bounds: BoxMm, min_dist_mm: f64, seed: u64) -> StippleField {
    let valid_bounds = bounds.x.is_finite()
        && bounds.y.is_finite()
        && bounds.w.is_finite()
        && bounds.h.is_finite();
    let bounds = sanitize_box(bounds);
    let mut field = StippleField {
        bounds,
        min_dist_mm,
        seed,
        dots: Vec::new(),
    };
    if !valid_bounds
        || !min_dist_mm.is_finite()
        || bounds.w <= 0.0
        || bounds.h <= 0.0
        || min_dist_mm <= 1e-6
    {
        return field;
    }

    let r = min_dist_mm;
    let r2 = r * r;
    let default_dot_r = (r * 0.22).clamp(0.06, 0.28);
    let cell = r / std::f64::consts::SQRT_2;
    let cols = ((bounds.w / cell).ceil() as usize).max(1);
    let rows = ((bounds.h / cell).ceil() as usize).max(1);

    // Guard against absurdly large grids from tiny `min_dist_mm`.
    if cols.saturating_mul(rows) > 4_000_000 {
        return field;
    }

    let mut grid: Vec<Option<usize>> = vec![None; cols * rows];
    let mut samples: Vec<P> = Vec::new();
    let mut active: Vec<usize> = Vec::new();
    let mut rng = SplitMix64::new(seed);

    let cell_coords = |p: P| -> (usize, usize) {
        let gx = (((p[0] - bounds.x) / cell).floor() as isize).clamp(0, cols as isize - 1) as usize;
        let gy = (((p[1] - bounds.y) / cell).floor() as isize).clamp(0, rows as isize - 1) as usize;
        (gx, gy)
    };

    // Initial seed sample inside `bounds`.
    let p0 = [
        bounds.x + rng.next_f64() * bounds.w,
        bounds.y + rng.next_f64() * bounds.h,
    ];
    let (gx0, gy0) = cell_coords(p0);
    grid[gy0 * cols + gx0] = Some(0);
    samples.push(p0);
    active.push(0);

    const K: usize = 30;
    while !active.is_empty() && samples.len() < MAX_STIPPLE_DOTS {
        let pick = (rng.next_u64() as usize) % active.len();
        let base = samples[active[pick]];
        let mut accepted = false;

        for _ in 0..K {
            let theta = rng.next_f64() * std::f64::consts::TAU;
            // Area-uniform sampling in annulus [r, 2r]: radius = sqrt(r^2 + u * 3r^2).
            let rad = (r2 * (1.0 + 3.0 * rng.next_f64())).sqrt();
            let cand = [base[0] + rad * theta.cos(), base[1] + rad * theta.sin()];
            if cand[0] < bounds.x
                || cand[0] > bounds.max_x()
                || cand[1] < bounds.y
                || cand[1] > bounds.max_y()
            {
                continue;
            }
            let (cx, cy) = cell_coords(cand);
            let x_lo = cx.saturating_sub(2);
            let x_hi = (cx + 2).min(cols - 1);
            let y_lo = cy.saturating_sub(2);
            let y_hi = (cy + 2).min(rows - 1);

            let mut too_close = false;
            'check: for ny in y_lo..=y_hi {
                let row_off = ny * cols;
                for nx in x_lo..=x_hi {
                    if let Some(si) = grid[row_off + nx] {
                        let s = samples[si];
                        let dx = cand[0] - s[0];
                        let dy = cand[1] - s[1];
                        if dx * dx + dy * dy < r2 {
                            too_close = true;
                            break 'check;
                        }
                    }
                }
            }
            if !too_close {
                let new_idx = samples.len();
                samples.push(cand);
                active.push(new_idx);
                grid[cy * cols + cx] = Some(new_idx);
                accepted = true;
                break;
            }
        }

        if !accepted {
            active.swap_remove(pick);
        }
    }

    field.dots = samples
        .into_iter()
        .map(|p| StippleDot {
            x_mm: p[0],
            y_mm: p[1],
            radius_mm: default_dot_r,
        })
        .collect();
    field
}

// ---------------------------------------------------------------------------------------------
// 4. Outer-Tangent-Matched Vector Zoom Frustum + Knockout Halos
// ---------------------------------------------------------------------------------------------

/// Exact outer tangent-matched shaded frustum callout polygon + knockout halo paths.
#[derive(Debug, Clone, PartialEq)]
pub struct VectorZoomFrustum {
    pub source_rect: BoxMm,
    pub target_rect: BoxMm,
    /// Two outer supporting tangent rays `[source_anchor, target_anchor]`.
    pub tangent_rays: [[P; 2]; 2],
    /// Closed non-self-intersecting 4-vertex shaded frustum polygon `[s0, t0, t1, s1]`.
    pub frustum_polygon: [P; 4],
    /// Path segments for `frustum_polygon`.
    pub frustum_segs: Vec<Seg>,
    /// Background-colored under-stroke knockout halo paths along both tangent rails.
    pub knockout_halo_paths: [Vec<Seg>; 2],
    /// Linear gradient axis `[from, to]` from source center to target center.
    pub gradient_axis: [P; 2],
    /// Default 2-stop frustum opacity ramp (`0.14` near source → `0.03` near inset).
    pub gradient_opacities: [f64; 2],
    pub knockout_width_mm: f64,
    pub rail_width_mm: f64,
}

impl VectorZoomFrustum {
    /// Emit pure filter-free SVG `<defs><linearGradient>` + shaded frustum + knockout halos + outer rails.
    pub fn to_svg(&self, gradient_id: &str, tint_hex: &str, halo_hex: &str) -> String {
        let esc_gid = xml_escape_attr(gradient_id);
        let esc_tint = xml_escape_attr(tint_hex);
        let esc_halo = xml_escape_attr(halo_hex);
        let op0 = if self.gradient_opacities[0].is_finite() {
            self.gradient_opacities[0].clamp(0.0, 1.0)
        } else {
            0.14
        };
        let op1 = if self.gradient_opacities[1].is_finite() {
            self.gradient_opacities[1].clamp(0.0, 1.0)
        } else {
            0.03
        };
        let mut out = String::new();
        let _ = write!(
            out,
            "<defs><linearGradient id=\"{esc_gid}\" gradientUnits=\"userSpaceOnUse\" x1=\"{}\" y1=\"{}\" x2=\"{}\" y2=\"{}\"><stop offset=\"0\" stop-color=\"{esc_tint}\" stop-opacity=\"{}\"/><stop offset=\"1\" stop-color=\"{esc_tint}\" stop-opacity=\"{}\"/></linearGradient></defs>",
            num(self.gradient_axis[0][0]),
            num(self.gradient_axis[0][1]),
            num(self.gradient_axis[1][0]),
            num(self.gradient_axis[1][1]),
            num(op0),
            num(op1),
        );
        out.push_str("<g data-shader=\"vector-zoom-frustum\">");
        // 1. Translucent shaded frustum cone.
        let _ = write!(
            out,
            "<path d=\"{}\" fill=\"url(#{esc_gid})\" stroke=\"none\"/>",
            svg_d(&self.frustum_segs)
        );
        // 2. Background knockout halos beneath outer tangent rails.
        for halo in &self.knockout_halo_paths {
            let _ = write!(
                out,
                "<path d=\"{}\" fill=\"none\" stroke=\"{esc_halo}\" stroke-width=\"{}\" stroke-linecap=\"round\"/>",
                svg_d(halo),
                num(self.knockout_width_mm)
            );
        }
        // 3. Crisp outer tangent rails on top of knockout halos.
        for halo in &self.knockout_halo_paths {
            let _ = write!(
                out,
                "<path d=\"{}\" fill=\"none\" stroke=\"{esc_tint}\" stroke-width=\"{}\" stroke-linecap=\"round\"/>",
                svg_d(halo),
                num(self.rail_width_mm)
            );
        }
        out.push_str("</g>");
        out
    }
}

/// Compute exact outer tangent-matched shaded frustum callout polygon and knockout halo paths
/// connecting `source_rect` to `target_rect`.
pub fn vector_zoom_frustum(source_rect: BoxMm, target_rect: BoxMm) -> VectorZoomFrustum {
    let source_rect = sanitize_box(source_rect);
    let target_rect = sanitize_box(target_rect);
    let s_corners = rect_corners(source_rect);
    let t_corners = rect_corners(target_rect);

    let rays = if !source_rect.touches(&target_rect) {
        compute_convex_hull_tangent_rays(&s_corners, &t_corners)
            .unwrap_or_else(|| fallback_facing_rays(source_rect, target_rect, &s_corners, &t_corners))
    } else {
        fallback_facing_rays(source_rect, target_rect, &s_corners, &t_corners)
    };

    // Order polygon `[s0, t0, t1, s1]` so the diagonal segments never cross (simple quad).
    let polygon = order_simple_frustum_quad(rays[0], rays[1]);
    let frustum_segs = polyline(&polygon, true);
    let knockout_halo_paths = [line(rays[0][0], rays[0][1]), line(rays[1][0], rays[1][1])];

    let sc = source_rect.center();
    let tc = target_rect.center();
    // Guard degenerate zero-length linearGradient axis when source_rect & target_rect are concentric.
    let gradient_axis = if (tc[0] - sc[0]).hypot(tc[1] - sc[1]) <= 1e-6 {
        let span = source_rect.h.max(target_rect.h).max(1.0);
        [sc, [sc[0], sc[1] + span]]
    } else {
        [sc, tc]
    };

    VectorZoomFrustum {
        source_rect,
        target_rect,
        tangent_rays: rays,
        frustum_polygon: polygon,
        frustum_segs,
        knockout_halo_paths,
        gradient_axis,
        gradient_opacities: [0.14, 0.03],
        knockout_width_mm: ZOOM_KNOCKOUT_WIDTH_MM,
        rail_width_mm: ZOOM_RAIL_WIDTH_MM,
    }
}

fn rect_corners(r: BoxMm) -> [P; 4] {
    [
        [r.x, r.y],
        [r.max_x(), r.y],
        [r.max_x(), r.max_y()],
        [r.x, r.max_y()],
    ]
}

fn cross2(o: P, a: P, b: P) -> f64 {
    (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
}

fn dist2(a: P, b: P) -> f64 {
    let dx = a[0] - b[0];
    let dy = a[1] - b[1];
    dx * dx + dy * dy
}

/// Andrew's monotone chain convex hull (strict outer vertices, no collinear interior vertices).
fn convex_hull(pts: &[P]) -> Vec<P> {
    let mut sorted = pts.to_vec();
    sorted.sort_by(|a, b| a[0].total_cmp(&b[0]).then_with(|| a[1].total_cmp(&b[1])));
    sorted.dedup_by(|a, b| (a[0] - b[0]).abs() < 1e-9 && (a[1] - b[1]).abs() < 1e-9);
    if sorted.len() <= 2 {
        return sorted;
    }

    let mut lower: Vec<P> = Vec::new();
    for &p in &sorted {
        while lower.len() >= 2 && cross2(lower[lower.len() - 2], lower[lower.len() - 1], p) <= 1e-9
        {
            lower.pop();
        }
        lower.push(p);
    }

    let mut upper: Vec<P> = Vec::new();
    for &p in sorted.iter().rev() {
        while upper.len() >= 2 && cross2(upper[upper.len() - 2], upper[upper.len() - 1], p) <= 1e-9
        {
            upper.pop();
        }
        upper.push(p);
    }

    lower.pop();
    upper.pop();
    lower.extend(upper);
    lower
}

/// Compute exact outer supporting tangent rays between two disjoint rectangles from the bridge
/// edges of their joint 8-vertex convex hull.
fn compute_convex_hull_tangent_rays(s_corners: &[P; 4], t_corners: &[P; 4]) -> Option<[[P; 2]; 2]> {
    let mut all = Vec::with_capacity(8);
    all.extend_from_slice(s_corners);
    all.extend_from_slice(t_corners);
    let hull = convex_hull(&all);
    if hull.len() < 3 {
        return None;
    }

    let mut bridges: Vec<[P; 2]> = Vec::new();
    for i in 0..hull.len() {
        let a = hull[i];
        let b = hull[(i + 1) % hull.len()];
        let len = dist2(a, b).sqrt();
        if len <= 1e-9 {
            continue;
        }
        // Collect all source and target corners lying on supporting line (a, b).
        let on_line = |p: P| cross2(a, b, p).abs() / len <= 1e-6;
        let s_on: Vec<P> = s_corners.iter().copied().filter(|&p| on_line(p)).collect();
        let t_on: Vec<P> = t_corners.iter().copied().filter(|&p| on_line(p)).collect();
        if s_on.is_empty() || t_on.is_empty() {
            continue;
        }
        // Pick the closest (source, target) pair on this supporting line so collinear top/bottom
        // edges start cleanly at the facing corners rather than retracing the rectangle edges.
        let mut best_pair = [s_on[0], t_on[0]];
        let mut best_d2 = dist2(s_on[0], t_on[0]);
        for &sp in &s_on {
            for &tp in &t_on {
                let d2 = dist2(sp, tp);
                if d2 < best_d2 {
                    best_d2 = d2;
                    best_pair = [sp, tp];
                }
            }
        }
        bridges.push(best_pair);
    }

    if bridges.len() == 2 {
        Some([bridges[0], bridges[1]])
    } else {
        None
    }
}

fn fallback_facing_rays(
    source: BoxMm,
    target: BoxMm,
    s: &[P; 4],
    t: &[P; 4],
) -> [[P; 2]; 2] {
    let sc = source.center();
    let tc = target.center();
    let (dx, dy) = (tc[0] - sc[0], tc[1] - sc[1]);
    let pairs = if dx >= dy.abs() {
        [(1, 0), (2, 3)]
    } else if -dx >= dy.abs() {
        [(0, 1), (3, 2)]
    } else if dy >= 0.0 {
        [(3, 0), (2, 1)]
    } else {
        [(0, 3), (1, 2)]
    };
    [
        [s[pairs[0].0], t[pairs[0].1]],
        [s[pairs[1].0], t[pairs[1].1]],
    ]
}

/// Ensure `[s0, t0, t1, s1]` is a non-self-intersecting quadrilateral.
fn order_simple_frustum_quad(r0: [P; 2], r1: [P; 2]) -> [P; 4] {
    let [s0, t0] = r0;
    let [s1, t1] = r1;
    // Check whether segments (s0, t0) and (s1, t1) properly intersect; if so, swap t0/t1.
    if segments_properly_intersect(s0, t0, s1, t1) {
        [s0, t1, t0, s1]
    } else {
        [s0, t0, t1, s1]
    }
}

fn segments_properly_intersect(a: P, b: P, c: P, d: P) -> bool {
    let d1 = cross2(a, b, c);
    let d2 = cross2(a, b, d);
    let d3 = cross2(c, d, a);
    let d4 = cross2(c, d, b);
    ((d1 > 1e-9 && d2 < -1e-9) || (d1 < -1e-9 && d2 > 1e-9))
        && ((d3 > 1e-9 && d4 < -1e-9) || (d3 < -1e-9 && d4 > 1e-9))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn assert_zero_svg_filters(svg: &str) {
        let lower = svg.to_ascii_lowercase();
        assert!(
            !lower.contains("<filter")
                && !lower.contains("fegaussianblur")
                && !lower.contains("fedropshadow")
                && !lower.contains("filter="),
            "SVG output MUST be 100% filter-free, found filter tag/attr in:\n{svg}"
        );
    }

    #[test]
    fn ambient_contact_shadow_emits_three_filter_free_concentric_rings() {
        let b = BoxMm {
            x: 10.0,
            y: 12.0,
            w: 40.0,
            h: 24.0,
        };
        let shadow = ambient_contact_shadow(b, 3.0, 1.0);
        assert_eq!(shadow.rings.len(), 3);
        assert!((shadow.rings[0].opacity - 0.12).abs() < 1e-12);
        assert!((shadow.rings[1].opacity - 0.07).abs() < 1e-12);
        assert!((shadow.rings[2].opacity - 0.035).abs() < 1e-12);

        // Strictly concentric enclosure (Ring 2 ⊃ Ring 1 ⊃ Ring 0) and downward center drop.
        assert!(shadow.rings[0].bounds.w < shadow.rings[1].bounds.w);
        assert!(shadow.rings[1].bounds.w < shadow.rings[2].bounds.w);
        assert!(shadow.rings[2].bounds.x < shadow.rings[1].bounds.x);
        assert!(shadow.rings[1].bounds.x < shadow.rings[0].bounds.x);
        assert!(shadow.rings[2].bounds.y < shadow.rings[1].bounds.y);
        assert!(shadow.rings[1].bounds.y < shadow.rings[0].bounds.y);
        assert!(shadow.rings[0].bounds.max_y() < shadow.rings[1].bounds.max_y());
        assert!(shadow.rings[1].bounds.max_y() < shadow.rings[2].bounds.max_y());
        assert!(shadow.rings[0].bounds.center()[1] < shadow.rings[1].bounds.center()[1]);
        assert!(shadow.rings[1].bounds.center()[1] < shadow.rings[2].bounds.center()[1]);
        for ring in &shadow.rings {
            assert_eq!(ring.fill_hex, WARM_SLATE_SHADOW_HEX);
            assert!(!ring.path.is_empty());
        }

        let svg = shadow.to_svg();
        assert_zero_svg_filters(&svg);
        assert_eq!(svg.matches("<path ").count(), 3);
        assert!(svg.contains("fill-opacity=\"0.12\""));
        assert!(svg.contains("fill-opacity=\"0.07\""));
        assert!(svg.contains("fill-opacity=\"0.035\""));
    }

    #[test]
    fn degenerate_inputs_never_panic_and_emit_filter_free_svg() {
        let zero = BoxMm {
            x: 0.0,
            y: 0.0,
            w: 0.0,
            h: 0.0,
        };
        let empty_stipple = bridson_blue_noise_stipple(zero, 1.0, 7);
        assert!(empty_stipple.dots.is_empty());
        assert_zero_svg_filters(&empty_stipple.to_svg("#1E293B", 0.5));

        // Overlapping source/target falls back cleanly to non-panicking facing rays.
        let a = BoxMm {
            x: 0.0,
            y: 0.0,
            w: 20.0,
            h: 20.0,
        };
        let b = BoxMm {
            x: 10.0,
            y: 5.0,
            w: 25.0,
            h: 25.0,
        };
        let f = vector_zoom_frustum(a, b);
        assert_eq!(f.knockout_halo_paths.len(), 2);
        assert_zero_svg_filters(&f.to_svg("overlap_grad", "#233044", "#FFFFFF"));
    }

    #[test]
    fn directional_rim_bevel_emits_clipped_highlight_and_rim_crescent() {
        let b = BoxMm {
            x: 5.0,
            y: 5.0,
            w: 30.0,
            h: 20.0,
        };
        let bevel = directional_rim_bevel(b, 4.0, 45.0);
        assert!(!bevel.clip_path.is_empty());
        // Compound even-odd paths contain 2 closed subpaths (outer + shifted cutout).
        assert_eq!(
            bevel
                .highlight_crescent
                .iter()
                .filter(|s| matches!(s, Seg::Z))
                .count(),
            2
        );
        assert_eq!(
            bevel
                .rim_shadow_crescent
                .iter()
                .filter(|s| matches!(s, Seg::Z))
                .count(),
            2
        );

        let svg = bevel.to_svg("bevel_clip_1");
        assert_zero_svg_filters(&svg);
        assert!(svg.contains("<clipPath id=\"bevel_clip_1\">"));
        assert!(svg.contains("clip-path=\"url(#bevel_clip_1)\""));
        assert_eq!(svg.matches("fill-rule=\"evenodd\"").count(), 2);
    }

    #[test]
    fn bridson_blue_noise_stipple_enforces_min_distance_and_determinism() {
        let b = BoxMm {
            x: 2.0,
            y: 3.0,
            w: 20.0,
            h: 15.0,
        };
        let min_d = 1.5;
        let f1 = bridson_blue_noise_stipple(b, min_d, 42);
        let f2 = bridson_blue_noise_stipple(b, min_d, 42);
        let f3 = bridson_blue_noise_stipple(b, min_d, 99);

        assert_eq!(f1, f2, "same seed must yield bit-identical blue-noise dots");
        assert_ne!(f1.dots, f3.dots, "different seeds must produce distinct distributions");
        assert!(
            f1.dots.len() >= 40,
            "expected dense blue-noise packing in 20x15 mm at r=1.5 mm, got {}",
            f1.dots.len()
        );

        // Verify every dot lies inside bounds and every pair respects min_dist_mm.
        for (i, d) in f1.dots.iter().enumerate() {
            assert!(
                b.contains_point([d.x_mm, d.y_mm]),
                "dot {i} out of bounds: {d:?}"
            );
            for (j, o) in f1.dots.iter().enumerate().skip(i + 1) {
                let dist = (d.x_mm - o.x_mm).hypot(d.y_mm - o.y_mm);
                assert!(
                    dist + 1e-9 >= min_d,
                    "dots {i} and {j} violate min_dist {min_d}: {dist}"
                );
            }
        }

        let mut modulated = f1.clone();
        modulated.modulate_by_light(45.0, 0.08, 0.24);
        let min_r = modulated
            .dots
            .iter()
            .map(|d| d.radius_mm)
            .fold(f64::INFINITY, f64::min);
        let max_r = modulated
            .dots
            .iter()
            .map(|d| d.radius_mm)
            .fold(0.0_f64, f64::max);
        assert!(min_r >= 0.08 - 1e-9 && max_r <= 0.24 + 1e-9 && max_r > min_r);

        let svg = modulated.to_svg("#334155", 0.55);
        assert_zero_svg_filters(&svg);
        assert!(svg.contains("<path "));
    }

    #[test]
    fn vector_zoom_frustum_matches_exact_outer_tangents_and_knockout_halos() {
        // Case 1: small source on left, magnified target on right.
        let src = BoxMm {
            x: 0.0,
            y: 10.0,
            w: 10.0,
            h: 10.0,
        };
        let dst = BoxMm {
            x: 40.0,
            y: 0.0,
            w: 30.0,
            h: 30.0,
        };
        let f = vector_zoom_frustum(src, dst);
        // Every corner of both boxes must lie on the same side of each outer tangent ray (zero interior crossing).
        let all_pts: Vec<P> = rect_corners(src)
            .into_iter()
            .chain(rect_corners(dst))
            .collect();
        for ray in &f.tangent_rays {
            let mut pos = false;
            let mut neg = false;
            for &p in &all_pts {
                let c = cross2(ray[0], ray[1], p);
                if c > 1e-6 {
                    pos = true;
                } else if c < -1e-6 {
                    neg = true;
                }
            }
            assert!(
                !(pos && neg),
                "tangent ray {ray:?} crosses interior of source/target box"
            );
        }
        assert_eq!(f.knockout_halo_paths.len(), 2);
        assert!(!f.frustum_segs.is_empty());

        // Case 2: collinear horizontal equal-height boxes -> clean facing-corner tangent rails.
        let src2 = BoxMm {
            x: 0.0,
            y: 0.0,
            w: 10.0,
            h: 10.0,
        };
        let dst2 = BoxMm {
            x: 30.0,
            y: 0.0,
            w: 10.0,
            h: 10.0,
        };
        let f2 = vector_zoom_frustum(src2, dst2);
        for ray in &f2.tangent_rays {
            assert!((ray[0][0] - 10.0).abs() < 1e-9, "source tangent should leave right edge: {ray:?}");
            assert!((ray[1][0] - 30.0).abs() < 1e-9, "target tangent should meet left edge: {ray:?}");
        }

        // Case 3: diagonal placement produces simple non-self-intersecting frustum quad.
        let src3 = BoxMm {
            x: 0.0,
            y: 0.0,
            w: 10.0,
            h: 10.0,
        };
        let dst3 = BoxMm {
            x: 30.0,
            y: 25.0,
            w: 20.0,
            h: 20.0,
        };
        let f3 = vector_zoom_frustum(src3, dst3);
        let q = f3.frustum_polygon;
        assert!(!segments_properly_intersect(q[0], q[1], q[2], q[3]));
        assert!(!segments_properly_intersect(q[1], q[2], q[3], q[0]));

        let svg = f.to_svg("zoom_grad_1", "#233044", "#FFFFFF");
        assert_zero_svg_filters(&svg);
        assert!(svg.contains("<linearGradient id=\"zoom_grad_1\""));
        assert!(svg.contains("stroke=\"#FFFFFF\""));
        assert!(svg.contains("stroke=\"#233044\""));
    }

    #[test]
    fn non_finite_inputs_and_xml_attribute_escaping_are_safe() {
        let nan_box = BoxMm {
            x: f64::NAN,
            y: f64::INFINITY,
            w: f64::NAN,
            h: f64::NEG_INFINITY,
        };
        let sh = ambient_contact_shadow(nan_box, f64::NAN, f64::NAN);
        assert!(!sh.to_svg().contains("NaN"));

        let bv = directional_rim_bevel(nan_box, f64::NAN, f64::NAN);
        let bv_svg = bv.to_svg("clip\" onmouseover=\"x");
        assert!(!bv_svg.contains("NaN"));
        assert!(!bv_svg.contains("id=\"clip\" onmouseover"));
        assert!(bv_svg.contains("clip&quot; onmouseover=&quot;x"));

        let mut st = bridson_blue_noise_stipple(
            BoxMm {
                x: 0.0,
                y: 0.0,
                w: 10.0,
                h: 10.0,
            },
            2.0,
            1,
        );
        st.modulate_by_light(f64::NAN, f64::NAN, f64::INFINITY);
        assert!(st.dots.iter().all(|d| d.radius_mm.is_finite()));
        let st_svg = st.to_svg("#111\" onclick=\"bad", f64::NAN);
        assert!(!st_svg.contains("NaN"));
        assert!(st_svg.contains("#111&quot; onclick=&quot;bad"));

        let fr = vector_zoom_frustum(nan_box, nan_box);
        let fr_svg = fr.to_svg("g<1>", "#000\"x", "#fff&y");
        assert!(!fr_svg.contains("NaN"));
        assert!(fr_svg.contains("id=\"g&lt;1&gt;\""));
        assert!(fr_svg.contains("stop-color=\"#000&quot;x\""));
        assert!(fr_svg.contains("stroke=\"#fff&amp;y\""));
    }
}
