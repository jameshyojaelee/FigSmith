//! FIG-004 / FIG-008 color math (§8 color reference): linear-RGB Machado, Oliveira & Fernandes
//! (2009) protanopia and deuteranopia (severity 1.0), Brettel, Viénot & Mollon (1997)
//! two-half-plane tritanopia, Rec. 709 gray, D65 CIELAB, CIEDE2000 with unit weights, WCAG 2.1
//! relative-luminance contrast, and perceptual CIELAB red/green & neutral-backdrop classifiers.

use crate::schema::HexColor;

/// Simulation mode (`simulate_cvd_preview` modes).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CvdMode {
    Protanopia,
    Deuteranopia,
    Tritanopia,
    Grayscale,
}

/// Machado, Oliveira & Fernandes (2009) IEEE TVCG linear-sRGB protanopia matrix (severity = 1.0).
const PROTAN: [[f64; 3]; 3] = [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
];
/// Machado, Oliveira & Fernandes (2009) IEEE TVCG linear-sRGB deuteranopia matrix (severity = 1.0).
const DEUTAN: [[f64; 3]; 3] = [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.011820, 0.042940, 0.968881],
];
/// Brettel, Viénot & Mollon (1997) two-half-plane linear-sRGB tritanopia matrices.
const TRITAN_POS: [[f64; 3]; 3] = [
    [1.01354, 0.14268, -0.15622],
    [-0.01181, 0.87561, 0.13619],
    [0.07707, 0.81208, 0.11085],
];
const TRITAN_NEG: [[f64; 3]; 3] = [
    [0.93337, 0.19999, -0.13336],
    [0.05809, 0.82565, 0.11626],
    [-0.37923, 1.13825, 0.24098],
];
const TRITAN_PLANE: [f64; 3] = [0.34478, -0.24645, -0.09833];

pub fn srgb_to_linear(c: f64) -> f64 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

pub fn linear_to_srgb(c: f64) -> f64 {
    let c = c.clamp(0.0, 1.0);
    if c <= 0.003_130_8 {
        12.92 * c
    } else {
        1.055 * c.powf(1.0 / 2.4) - 0.055
    }
}

/// Encoded sRGB in [0,1].
pub fn hex_to_srgb(h: &HexColor) -> [f64; 3] {
    let [r, g, b] = h.rgb8();
    [r as f64 / 255.0, g as f64 / 255.0, b as f64 / 255.0]
}

pub fn hex_to_linear(h: &HexColor) -> [f64; 3] {
    let s = hex_to_srgb(h);
    [
        srgb_to_linear(s[0]),
        srgb_to_linear(s[1]),
        srgb_to_linear(s[2]),
    ]
}

fn mul(m: &[[f64; 3]; 3], v: [f64; 3]) -> [f64; 3] {
    [
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    ]
}

/// Simulate CVD in linear RGB; each component clamped to [0,1].
pub fn simulate_linear(lin: [f64; 3], mode: CvdMode) -> [f64; 3] {
    let out = match mode {
        CvdMode::Protanopia => mul(&PROTAN, lin),
        CvdMode::Deuteranopia => mul(&DEUTAN, lin),
        CvdMode::Tritanopia => {
            let p = TRITAN_PLANE[0] * lin[0] + TRITAN_PLANE[1] * lin[1] + TRITAN_PLANE[2] * lin[2];
            if p >= 0.0 {
                mul(&TRITAN_POS, lin)
            } else {
                mul(&TRITAN_NEG, lin)
            }
        }
        CvdMode::Grayscale => {
            let y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
            [y, y, y]
        }
    };
    [
        out[0].clamp(0.0, 1.0),
        out[1].clamp(0.0, 1.0),
        out[2].clamp(0.0, 1.0),
    ]
}

/// Display-only encoding of a simulated color.
pub fn simulate_hex(h: &HexColor, mode: CvdMode) -> HexColor {
    let s = simulate_linear(hex_to_linear(h), mode);
    let q = |c: f64| (linear_to_srgb(c) * 255.0).round().clamp(0.0, 255.0) as u8;
    HexColor::from_rgb8([q(s[0]), q(s[1]), q(s[2])])
}

/// Linear sRGB → CIELAB (D65 reference white).
pub fn linear_to_lab(lin: [f64; 3]) -> [f64; 3] {
    let x = 0.412_456_4 * lin[0] + 0.357_576_1 * lin[1] + 0.180_437_5 * lin[2];
    let y = 0.212_672_9 * lin[0] + 0.715_152_2 * lin[1] + 0.072_175_0 * lin[2];
    let z = 0.019_333_9 * lin[0] + 0.119_192_0 * lin[1] + 0.950_304_1 * lin[2];
    let (xn, yn, zn) = (0.950_47, 1.0, 1.088_83);
    let d = 6.0 / 29.0;
    let f = |t: f64| {
        if t > d * d * d {
            t.cbrt()
        } else {
            t / (3.0 * d * d) + 4.0 / 29.0
        }
    };
    let (fx, fy, fz) = (f(x / xn), f(y / yn), f(z / zn));
    [116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)]
}

/// CIEDE2000 colour difference with kL = kC = kH = 1 (Sharma, Wu & Dalal 2005).
pub fn ciede2000(lab1: [f64; 3], lab2: [f64; 3]) -> f64 {
    let (l1, a1, b1) = (lab1[0], lab1[1], lab1[2]);
    let (l2, a2, b2) = (lab2[0], lab2[1], lab2[2]);
    let c1 = (a1 * a1 + b1 * b1).sqrt();
    let c2 = (a2 * a2 + b2 * b2).sqrt();
    let cbar = (c1 + c2) / 2.0;
    let c7 = cbar.powi(7);
    let g = 0.5 * (1.0 - (c7 / (c7 + 25f64.powi(7))).sqrt());
    let a1p = (1.0 + g) * a1;
    let a2p = (1.0 + g) * a2;
    let c1p = (a1p * a1p + b1 * b1).sqrt();
    let c2p = (a2p * a2p + b2 * b2).sqrt();
    let hp = |b: f64, a: f64| {
        if a == 0.0 && b == 0.0 {
            0.0
        } else {
            let h = b.atan2(a).to_degrees();
            if h < 0.0 {
                h + 360.0
            } else {
                h
            }
        }
    };
    let h1p = hp(b1, a1p);
    let h2p = hp(b2, a2p);
    let dlp = l2 - l1;
    let dcp = c2p - c1p;
    let dhp = if c1p * c2p == 0.0 {
        0.0
    } else {
        let d = h2p - h1p;
        if d.abs() <= 180.0 {
            d
        } else if d > 180.0 {
            d - 360.0
        } else {
            d + 360.0
        }
    };
    let dhp_big = 2.0 * (c1p * c2p).sqrt() * (dhp.to_radians() / 2.0).sin();
    let lbarp = (l1 + l2) / 2.0;
    let cbarp = (c1p + c2p) / 2.0;
    let hbarp = if c1p * c2p == 0.0 {
        h1p + h2p
    } else if (h1p - h2p).abs() <= 180.0 {
        (h1p + h2p) / 2.0
    } else if h1p + h2p < 360.0 {
        (h1p + h2p + 360.0) / 2.0
    } else {
        (h1p + h2p - 360.0) / 2.0
    };
    let t = 1.0 - 0.17 * (hbarp - 30.0).to_radians().cos()
        + 0.24 * (2.0 * hbarp).to_radians().cos()
        + 0.32 * (3.0 * hbarp + 6.0).to_radians().cos()
        - 0.20 * (4.0 * hbarp - 63.0).to_radians().cos();
    let dtheta = 30.0 * (-((hbarp - 275.0) / 25.0).powi(2)).exp();
    let cbarp7 = cbarp.powi(7);
    let rc = 2.0 * (cbarp7 / (cbarp7 + 25f64.powi(7))).sqrt();
    let sl = 1.0 + (0.015 * (lbarp - 50.0).powi(2)) / (20.0 + (lbarp - 50.0).powi(2)).sqrt();
    let sc = 1.0 + 0.045 * cbarp;
    let sh = 1.0 + 0.015 * cbarp * t;
    let rt = -(2.0 * dtheta).to_radians().sin() * rc;
    ((dlp / sl).powi(2)
        + (dcp / sc).powi(2)
        + (dhp_big / sh).powi(2)
        + rt * (dcp / sc) * (dhp_big / sh))
        .sqrt()
}

/// ΔE2000 between two colors after simulating `mode` on both.
pub fn simulated_delta_e(a: &HexColor, b: &HexColor, mode: CvdMode) -> f64 {
    let la = linear_to_lab(simulate_linear(hex_to_linear(a), mode));
    let lb = linear_to_lab(simulate_linear(hex_to_linear(b), mode));
    ciede2000(la, lb)
}

/// WCAG relative luminance.
pub fn relative_luminance(h: &HexColor) -> f64 {
    let l = hex_to_linear(h);
    0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2]
}

/// WCAG contrast ratio `(lighter + 0.05) / (darker + 0.05)`.
pub fn contrast_ratio(a: &HexColor, b: &HexColor) -> f64 {
    let (la, lb) = (relative_luminance(a), relative_luminance(b));
    let (hi, lo) = if la >= lb { (la, lb) } else { (lb, la) };
    (hi + 0.05) / (lo + 0.05)
}

/// Perceptual CIELAB red hue-chroma wedge (catches pure reds, Matplotlib `#D62728`,
/// ColorBrewer `#B2182B`, `#AA0000`, `#FF0045` while excluding muted coral `#E06A65`,
/// Okabe-Ito vermilion `#D55E00`, and editorial magenta `#C9265E`).
pub fn is_red(h: &HexColor) -> bool {
    let [l, a, b] = linear_to_lab(hex_to_linear(h));
    let c = a.hypot(b);
    let hue = b.atan2(a).to_degrees().rem_euclid(360.0);
    c >= 60.0 && (16.0..=46.0).contains(&hue) && (20.0..=68.0).contains(&l)
}

/// Perceptual CIELAB green hue-chroma wedge (catches pure greens, Matplotlib `#2CA02C`,
/// ColorBrewer `#1B7837`, `#00CC00`, `#00FF45` while excluding muted sage `#5EB386`,
/// Okabe-Ito bluish green `#009E73`, and teal `#009988`).
pub fn is_green(h: &HexColor) -> bool {
    let [l, a, b] = linear_to_lab(hex_to_linear(h));
    let c = a.hypot(b);
    let hue = b.atan2(a).to_degrees().rem_euclid(360.0);
    c >= 45.0 && (120.0..=153.0).contains(&hue) && (25.0..=92.0).contains(&l)
}

/// True for high-lightness neutral background tints (`L* >= 92`, `C* <= 6`) used for subtle
/// container cards/backdrops that should not trigger categorical `COLOR_PAIR` conflicts.
pub fn is_neutral_light_backdrop(h: &HexColor) -> bool {
    let [l, a, b] = linear_to_lab(hex_to_linear(h));
    l >= 92.0 && a.hypot(b) <= 6.0
}

/// Linear OKLab interpolation between two sRGB `#RRGGBB` endpoints (`t` clamped to `[0, 1]`).
/// Used by FIG-004 to verify continuous microplate numeric ramps (Astra 6.3 binding ruling).
pub fn oklab_lerp_hex(low: &HexColor, high: &HexColor, t: f64) -> HexColor {
    use figsmith_svg::color_oklab::{oklab_to_rgb, rgb_to_oklab, Oklab, Rgb8};
    let c = if t.is_finite() { t.clamp(0.0, 1.0) } else { 0.0 };
    let [lr, lg, lb] = low.rgb8();
    let [hr, hg, hb] = high.rgb8();
    let lo = rgb_to_oklab(Rgb8::new(lr, lg, lb));
    let hi = rgb_to_oklab(Rgb8::new(hr, hg, hb));
    let rgb = oklab_to_rgb(Oklab {
        l: lo.l + (hi.l - lo.l) * c,
        a: lo.a + (hi.a - lo.a) * c,
        b: lo.b + (hi.b - lo.b) * c,
    });
    HexColor::from_rgb8([rgb.r, rgb.g, rgb.b])
}

/// True when every 8-bit RGB channel of `a` and `b` differs by at most `tol` units.
pub fn within_rgb_tolerance(a: &HexColor, b: &HexColor, tol: u8) -> bool {
    let x = a.rgb8();
    let y = b.rgb8();
    x[0].abs_diff(y[0]) <= tol && x[1].abs_diff(y[1]) <= tol && x[2].abs_diff(y[2]) <= tol
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hx(s: &str) -> HexColor {
        HexColor::new(s).unwrap()
    }

    #[test]
    fn ciede2000_matches_sharma_reference_pairs() {
        let cases = [
            ([50.0, 2.6772, -79.7751], [50.0, 0.0, -82.7485], 2.0425),
            ([50.0, 2.5, 0.0], [73.0, 25.0, -18.0], 27.1492),
            (
                [60.2574, -34.0099, 36.2677],
                [60.4626, -34.1751, 39.4387],
                1.2644,
            ),
        ];
        for (a, b, want) in cases {
            let got = ciede2000(a, b);
            assert!((got - want).abs() < 1e-4, "{a:?} {b:?}: {got} vs {want}");
            assert!((ciede2000(b, a) - want).abs() < 1e-4, "symmetry");
        }
        assert_eq!(ciede2000([50.0, 10.0, 10.0], [50.0, 10.0, 10.0]), 0.0);
    }

    #[test]
    fn cvd_math_white_black_fixed_points_and_red_green_collapse() {
        for mode in [
            CvdMode::Protanopia,
            CvdMode::Deuteranopia,
            CvdMode::Tritanopia,
            CvdMode::Grayscale,
        ] {
            let w = simulate_linear([1.0, 1.0, 1.0], mode);
            let k = simulate_linear([0.0, 0.0, 0.0], mode);
            for c in 0..3 {
                assert!((w[c] - 1.0).abs() < 2e-3, "{mode:?} white {w:?}");
                assert_eq!(k[c], 0.0);
            }
        }
        // Protan matrix row 0 applied to pure linear red = 0.152286.
        let p = simulate_linear([1.0, 0.0, 0.0], CvdMode::Protanopia);
        assert!((p[0] - 0.152286).abs() < 1e-9 && (p[1] - 0.114503).abs() < 1e-9 && p[2] == 0.0);
        // Classic red/green pair is far apart normally but collapses under deuteranopia.
        let (r, g) = (hx("#D62728"), hx("#2CA02C"));
        let normal = ciede2000(
            linear_to_lab(hex_to_linear(&r)),
            linear_to_lab(hex_to_linear(&g)),
        );
        let deut = simulated_delta_e(&r, &g, CvdMode::Deuteranopia);
        assert!(
            normal > 40.0 && deut < normal / 2.0,
            "normal {normal} deut {deut}"
        );
        // Okabe–Ito blue vs orange stays distinguishable for protans.
        assert!(simulated_delta_e(&hx("#0072B2"), &hx("#E69F00"), CvdMode::Protanopia) > 12.0);
        // Tritan half-plane selection is continuous along gray.
        let gray = simulate_linear([0.5, 0.5, 0.5], CvdMode::Tritanopia);
        assert!((gray[0] - 0.5).abs() < 2e-3);
    }

    #[test]
    fn wcag_contrast_and_red_green_classifier() {
        assert!((contrast_ratio(&hx("#000000"), &hx("#FFFFFF")) - 21.0).abs() < 1e-9);
        assert!((contrast_ratio(&hx("#777777"), &hx("#777777")) - 1.0).abs() < 1e-12);
        assert!(is_red(&hx("#E01010")) && !is_red(&hx("#E06A65")));
        assert!(is_green(&hx("#10C020")) && !is_green(&hx("#5EB386")));
        // Perceptual CIELAB wedges catch Matplotlib, ColorBrewer, and vivid red/green pairs
        // while keeping Okabe-Ito vermilion (#D55E00) and bluish green (#009E73) clear.
        assert!(is_red(&hx("#D62728")) && is_green(&hx("#2CA02C")));
        assert!(is_red(&hx("#B2182B")) && is_green(&hx("#1B7837")));
        assert!(is_red(&hx("#AA0000")) && is_green(&hx("#00CC00")));
        assert!(!is_red(&hx("#D55E00")) && !is_green(&hx("#009E73")));
        assert!(is_neutral_light_backdrop(&hx("#F8FAFC")));
        assert!(!is_neutral_light_backdrop(&hx("#FFE6E6")));
        assert!(simulated_delta_e(&hx("#2060FF"), &hx("#209060"), CvdMode::Tritanopia) < 10.0);
        assert_eq!(
            simulate_hex(&hx("#FFFFFF"), CvdMode::Grayscale).as_str(),
            "#FFFFFF"
        );
    }
}
