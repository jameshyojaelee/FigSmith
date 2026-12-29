//! Clean-room `CC0-1.0` IEC 61966-2.1 sRGB ICC **v2.1** display profile.
//!
//! Everything is computed from the public sRGB definition (IEC 61966-2.1 primaries, D65
//! white, piecewise transfer function) and the public Bradford chromatic-adaptation matrix;
//! no third-party profile bytes are copied. Layout follows the profile builder of the sibling
//! MIT project Pixelogy (`pixelogy-export/src/tiff_pace.rs`), upgraded from a single
//! `gamma = 2.2` `curv` entry to a **1024-entry exact piecewise sRGB TRC** (`curv` tag of
//! `12 + 2 * 1024 = 2060` bytes) that keeps the linear toe (`c <= 0.04045`) of dark
//! fluorescence backgrounds.
//!
//! Tags: `desc`, `wtpt` (D65, ICC v2 display convention), `rXYZ`/`gXYZ`/`bXYZ`
//! (Bradford-adapted to the D50 PCS), `rTRC`=`gTRC`=`bTRC` (shared), `cprt`.

/// Number of entries in the sampled sRGB transfer curve.
pub const TRC_ENTRIES: usize = 1024;

const D50: [f64; 3] = [0.9642, 1.0, 0.8249];

/// sRGB electro-optical transfer function (encoded `[0,1]` -> linear `[0,1]`).
pub fn srgb_to_linear(c: f64) -> f64 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

fn mat_mul(a: &[[f64; 3]; 3], b: &[[f64; 3]; 3]) -> [[f64; 3]; 3] {
    let mut r = [[0.0; 3]; 3];
    for i in 0..3 {
        for j in 0..3 {
            r[i][j] = (0..3).map(|k| a[i][k] * b[k][j]).sum();
        }
    }
    r
}

fn mat_vec(a: &[[f64; 3]; 3], v: [f64; 3]) -> [f64; 3] {
    [
        a[0][0] * v[0] + a[0][1] * v[1] + a[0][2] * v[2],
        a[1][0] * v[0] + a[1][1] * v[1] + a[1][2] * v[2],
        a[2][0] * v[0] + a[2][1] * v[1] + a[2][2] * v[2],
    ]
}

fn mat_inv(m: &[[f64; 3]; 3]) -> [[f64; 3]; 3] {
    let det = m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
    let inv = 1.0 / det;
    [
        [
            (m[1][1] * m[2][2] - m[1][2] * m[2][1]) * inv,
            (m[0][2] * m[2][1] - m[0][1] * m[2][2]) * inv,
            (m[0][1] * m[1][2] - m[0][2] * m[1][1]) * inv,
        ],
        [
            (m[1][2] * m[2][0] - m[1][0] * m[2][2]) * inv,
            (m[0][0] * m[2][2] - m[0][2] * m[2][0]) * inv,
            (m[0][2] * m[1][0] - m[0][0] * m[1][2]) * inv,
        ],
        [
            (m[1][0] * m[2][1] - m[1][1] * m[2][0]) * inv,
            (m[0][1] * m[2][0] - m[0][0] * m[2][1]) * inv,
            (m[0][0] * m[1][1] - m[0][1] * m[1][0]) * inv,
        ],
    ]
}

/// D65 white point XYZ (Y = 1) from the sRGB chromaticity (0.3127, 0.3290).
pub fn d65_white() -> [f64; 3] {
    let (x, y) = (0.3127, 0.3290);
    [x / y, 1.0, (1.0 - x - y) / y]
}

/// sRGB primaries (columns R, G, B) in XYZ relative to D65.
pub fn srgb_to_xyz_d65() -> [[f64; 3]; 3] {
    let prim = [(0.64, 0.33), (0.30, 0.60), (0.15, 0.06)];
    let cols: Vec<[f64; 3]> = prim
        .iter()
        .map(|&(x, y)| [x / y, 1.0, (1.0 - x - y) / y])
        .collect();
    let m = [
        [cols[0][0], cols[1][0], cols[2][0]],
        [cols[0][1], cols[1][1], cols[2][1]],
        [cols[0][2], cols[1][2], cols[2][2]],
    ];
    let s = mat_vec(&mat_inv(&m), d65_white());
    [
        [m[0][0] * s[0], m[0][1] * s[1], m[0][2] * s[2]],
        [m[1][0] * s[0], m[1][1] * s[1], m[1][2] * s[2]],
        [m[2][0] * s[0], m[2][1] * s[1], m[2][2] * s[2]],
    ]
}

/// sRGB colorants adapted D65 -> D50 with the Bradford transform; returns `[r, g, b]` XYZ.
pub fn srgb_colorants_d50() -> [[f64; 3]; 3] {
    const BRADFORD: [[f64; 3]; 3] = [
        [0.8951, 0.2664, -0.1614],
        [-0.7502, 1.7135, 0.0367],
        [0.0389, -0.0685, 1.0296],
    ];
    let src = mat_vec(&BRADFORD, d65_white());
    let dst = mat_vec(&BRADFORD, D50);
    let scale = [
        [dst[0] / src[0], 0.0, 0.0],
        [0.0, dst[1] / src[1], 0.0],
        [0.0, 0.0, dst[2] / src[2]],
    ];
    let adapt = mat_mul(&mat_inv(&BRADFORD), &mat_mul(&scale, &BRADFORD));
    let m = mat_mul(&adapt, &srgb_to_xyz_d65());
    [
        [m[0][0], m[1][0], m[2][0]],
        [m[0][1], m[1][1], m[2][1]],
        [m[0][2], m[1][2], m[2][2]],
    ]
}

fn s15f16(v: f64) -> [u8; 4] {
    ((v * 65536.0).round() as i32).to_be_bytes()
}

fn xyz_tag(v: [f64; 3]) -> Vec<u8> {
    let mut t = Vec::with_capacity(20);
    t.extend_from_slice(b"XYZ ");
    t.extend_from_slice(&[0; 4]);
    for c in v {
        t.extend_from_slice(&s15f16(c));
    }
    t
}

/// Build the profile. Deterministic (date fields are zero).
pub fn srgb_icc_v2() -> Vec<u8> {
    // desc (textDescriptionType)
    let desc_str = b"sRGB IEC61966-2.1 (FigSmith CC0)\0";
    let mut desc = Vec::new();
    desc.extend_from_slice(b"desc");
    desc.extend_from_slice(&[0; 4]);
    desc.extend_from_slice(&(desc_str.len() as u32).to_be_bytes());
    desc.extend_from_slice(desc_str);
    desc.extend_from_slice(&[0; 4]); // Unicode language code
    desc.extend_from_slice(&[0; 4]); // Unicode count
    desc.extend_from_slice(&[0; 2]); // ScriptCode code
    desc.push(0); // ScriptCode count
    desc.extend_from_slice(&[0; 67]); // ScriptCode string

    let cprt_str = b"CC0-1.0 Public Domain. Clean-room IEC 61966-2.1 sRGB by FigSmith.\0";
    let mut cprt = Vec::new();
    cprt.extend_from_slice(b"text");
    cprt.extend_from_slice(&[0; 4]);
    cprt.extend_from_slice(cprt_str);

    let colorants = srgb_colorants_d50();
    let wtpt = xyz_tag(d65_white());
    let r_xyz = xyz_tag(colorants[0]);
    let g_xyz = xyz_tag(colorants[1]);
    let b_xyz = xyz_tag(colorants[2]);

    let mut trc = Vec::with_capacity(12 + 2 * TRC_ENTRIES);
    trc.extend_from_slice(b"curv");
    trc.extend_from_slice(&[0; 4]);
    trc.extend_from_slice(&(TRC_ENTRIES as u32).to_be_bytes());
    for i in 0..TRC_ENTRIES {
        let x = i as f64 / (TRC_ENTRIES - 1) as f64;
        let y = (srgb_to_linear(x) * 65535.0).round().clamp(0.0, 65535.0) as u16;
        trc.extend_from_slice(&y.to_be_bytes());
    }

    let payloads: [Vec<u8>; 7] = [desc, wtpt, r_xyz, g_xyz, b_xyz, trc, cprt];
    let table: [(&[u8; 4], usize); 9] = [
        (b"desc", 0),
        (b"wtpt", 1),
        (b"rXYZ", 2),
        (b"gXYZ", 3),
        (b"bXYZ", 4),
        (b"rTRC", 5),
        (b"gTRC", 5),
        (b"bTRC", 5),
        (b"cprt", 6),
    ];

    let header_and_table = 128 + 4 + table.len() * 12;
    let mut offsets = Vec::with_capacity(payloads.len());
    let mut data = Vec::new();
    for p in &payloads {
        offsets.push((header_and_table + data.len(), p.len()));
        data.extend_from_slice(p);
        while data.len() % 4 != 0 {
            data.push(0);
        }
    }
    let total = (header_and_table + data.len()) as u32;

    let mut out = Vec::with_capacity(total as usize);
    out.extend_from_slice(&total.to_be_bytes()); // 0 size
    out.extend_from_slice(&[0; 4]); // 4 CMM
    out.extend_from_slice(&[0x02, 0x10, 0x00, 0x00]); // 8 version 2.1.0
    out.extend_from_slice(b"mntr"); // 12 device class
    out.extend_from_slice(b"RGB "); // 16 colour space
    out.extend_from_slice(b"XYZ "); // 20 PCS
    out.extend_from_slice(&[0; 12]); // 24 date (deterministic zero)
    out.extend_from_slice(b"acsp"); // 36 signature
    out.extend_from_slice(&[0; 4]); // 40 platform
    out.extend_from_slice(&[0; 4]); // 44 flags
    out.extend_from_slice(&[0; 4]); // 48 manufacturer
    out.extend_from_slice(&[0; 4]); // 52 model
    out.extend_from_slice(&[0; 8]); // 56 attributes
    out.extend_from_slice(&[0; 4]); // 64 rendering intent: perceptual
    for c in D50 {
        out.extend_from_slice(&s15f16(c)); // 68 PCS illuminant
    }
    out.extend_from_slice(b"FGSM"); // 80 creator
    out.extend_from_slice(&[0; 44]); // 84 profile id + reserved
    debug_assert_eq!(out.len(), 128);

    out.extend_from_slice(&(table.len() as u32).to_be_bytes());
    for (sig, idx) in table {
        let (off, len) = offsets[idx];
        out.extend_from_slice(sig);
        out.extend_from_slice(&(off as u32).to_be_bytes());
        out.extend_from_slice(&(len as u32).to_be_bytes());
    }
    out.extend_from_slice(&data);
    debug_assert_eq!(out.len() as u32, total);
    out
}

fn linear_to_srgb(c: f64) -> f64 {
    let c = c.clamp(0.0, 1.0);
    if c <= 0.0031308 {
        12.92 * c
    } else {
        1.055 * c.powf(1.0 / 2.4) - 0.055
    }
}

fn xyz_d50_to_lab(xyz: [f64; 3]) -> [f64; 3] {
    let f = |t: f64| {
        let t = t.max(0.0);
        if t > 216.0 / 24389.0 {
            t.cbrt()
        } else {
            (841.0 / 108.0) * t + 4.0 / 29.0
        }
    };
    let fx = f(xyz[0] / D50[0]);
    let fy = f(xyz[1] / D50[1]);
    let fz = f(xyz[2] / D50[2]);
    let l = (116.0 * fy - 16.0).clamp(0.0, 100.0);
    let a = (500.0 * (fx - fy)).clamp(-128.0, 127.0);
    let b = (200.0 * (fy - fz)).clamp(-128.0, 127.0);
    [l, a, b]
}

fn lab_to_xyz_d50(lab: [f64; 3]) -> [f64; 3] {
    let finv = |t: f64| {
        if t > 6.0 / 29.0 {
            t * t * t
        } else {
            (108.0 / 841.0) * (t - 4.0 / 29.0)
        }
    };
    let fy = (lab[0] + 16.0) / 116.0;
    let fx = fy + lab[1] / 500.0;
    let fz = fy - lab[2] / 200.0;
    [D50[0] * finv(fx), D50[1] * finv(fy), D50[2] * finv(fz)]
}

fn build_lut8_tag(in_ch: u8, out_ch: u8, grid_pts: u8, clut: &[u8]) -> Vec<u8> {
    let expected = (grid_pts as usize).pow(in_ch as u32) * (out_ch as usize);
    debug_assert_eq!(clut.len(), expected);
    let mut tag = Vec::with_capacity(48 + (in_ch as usize + out_ch as usize) * 256 + clut.len());
    tag.extend_from_slice(b"mft1");
    tag.extend_from_slice(&[0; 4]);
    tag.push(in_ch);
    tag.push(out_ch);
    tag.push(grid_pts);
    tag.push(0); // padding
    // 3x3 identity matrix in s15Fixed16
    for row in [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]] {
        for v in row {
            tag.extend_from_slice(&s15f16(v));
        }
    }
    // Input tables: identity 0..=255 per input channel
    for _ in 0..in_ch {
        for i in 0..=255u8 {
            tag.push(i);
        }
    }
    tag.extend_from_slice(clut);
    // Output tables: identity 0..=255 per output channel
    for _ in 0..out_ch {
        for i in 0..=255u8 {
            tag.push(i);
        }
    }
    tag
}

/// Build a clean-room `CC0-1.0` ICC **v2.1** CMYK Output (`prtr` / `CMYK` / `Lab `) profile
/// calibrated to FigSmith's coated-offset GCR/TAC curve (K-only pure black, 280% TAC limit).
///
/// Contains all mandatory ICC.1:1998-09 Table 15 Output (`prtr`) tags (`desc`, `cprt`, `wtpt`,
/// `bkpt`, `A2B0`..`A2B2`, `B2A0`..`B2A2`, `gamt`). Deterministic (zero timestamp).
pub fn cmyk_icc_v2() -> Vec<u8> {
    let desc_str = b"FigSmith Press CMYK Coated v2 (CC0)\0";
    let mut desc = Vec::new();
    desc.extend_from_slice(b"desc");
    desc.extend_from_slice(&[0; 4]);
    desc.extend_from_slice(&(desc_str.len() as u32).to_be_bytes());
    desc.extend_from_slice(desc_str);
    desc.extend_from_slice(&[0; 4]); // Unicode language code
    desc.extend_from_slice(&[0; 4]); // Unicode count
    desc.extend_from_slice(&[0; 2]); // ScriptCode code
    desc.push(0); // ScriptCode count
    desc.extend_from_slice(&[0; 67]); // ScriptCode string

    let cprt_str = b"CC0-1.0 Public Domain. Clean-room CMYK coated output profile by FigSmith.\0";
    let mut cprt = Vec::new();
    cprt.extend_from_slice(b"text");
    cprt.extend_from_slice(&[0; 4]);
    cprt.extend_from_slice(cprt_str);

    let wtpt = xyz_tag(D50);
    let bkpt = xyz_tag([0.0, 0.0, 0.0]);

    // Matrix from linear sRGB -> D50 XYZ (columns = [r, g, b] colorants) and its inverse.
    let col = srgb_colorants_d50();
    let rgb_to_xyz = [
        [col[0][0], col[1][0], col[2][0]],
        [col[0][1], col[1][1], col[2][1]],
        [col[0][2], col[1][2], col[2][2]],
    ];
    let xyz_to_rgb = mat_inv(&rgb_to_xyz);

    // A2B (4-in CMYK -> 3-out CIE Lab PCS), 5^4 = 625 grid points.
    const A2B_GRID: usize = 5;
    let mut a2b_clut = Vec::with_capacity(A2B_GRID.pow(4) * 3);
    for ci in 0..A2B_GRID {
        let c = ci as f64 / (A2B_GRID - 1) as f64;
        for mi in 0..A2B_GRID {
            let m = mi as f64 / (A2B_GRID - 1) as f64;
            for yi in 0..A2B_GRID {
                let y = yi as f64 / (A2B_GRID - 1) as f64;
                for ki in 0..A2B_GRID {
                    let k = ki as f64 / (A2B_GRID - 1) as f64;
                    let sr = (1.0 - c) * (1.0 - k);
                    let sg = (1.0 - m) * (1.0 - k);
                    let sb = (1.0 - y) * (1.0 - k);
                    let lin = [srgb_to_linear(sr), srgb_to_linear(sg), srgb_to_linear(sb)];
                    let xyz = mat_vec(&rgb_to_xyz, lin);
                    let lab = xyz_d50_to_lab(xyz);
                    a2b_clut.push((lab[0] * 255.0 / 100.0).round().clamp(0.0, 255.0) as u8);
                    a2b_clut.push((lab[1] + 128.0).round().clamp(0.0, 255.0) as u8);
                    a2b_clut.push((lab[2] + 128.0).round().clamp(0.0, 255.0) as u8);
                }
            }
        }
    }
    let a2b = build_lut8_tag(4, 3, A2B_GRID as u8, &a2b_clut);

    // B2A (3-in CIE Lab PCS -> 4-out CMYK), 5^3 = 125 grid points.
    const B2A_GRID: usize = 5;
    let gcr = crate::cmyk_jpeg::GcrParams::offset_coated();
    let mut b2a_clut = Vec::with_capacity(B2A_GRID.pow(3) * 4);
    for li in 0..B2A_GRID {
        let l = li as f64 * 100.0 / (B2A_GRID - 1) as f64;
        for ai in 0..B2A_GRID {
            let a = (ai as f64 * 255.0 / (B2A_GRID - 1) as f64) - 128.0;
            for bi in 0..B2A_GRID {
                let b = (bi as f64 * 255.0 / (B2A_GRID - 1) as f64) - 128.0;
                let xyz = lab_to_xyz_d50([l, a, b]);
                let lin = mat_vec(&xyz_to_rgb, xyz);
                let r8 = (linear_to_srgb(lin[0]) * 255.0).round().clamp(0.0, 255.0) as u8;
                let g8 = (linear_to_srgb(lin[1]) * 255.0).round().clamp(0.0, 255.0) as u8;
                let b8 = (linear_to_srgb(lin[2]) * 255.0).round().clamp(0.0, 255.0) as u8;
                let cmyk = crate::cmyk_jpeg::rgb_to_cmyk_gcr(r8, g8, b8, gcr);
                b2a_clut.extend_from_slice(&cmyk.to_u8());
            }
        }
    }
    let b2a = build_lut8_tag(3, 4, B2A_GRID as u8, &b2a_clut);

    // gamt (3-in CIE Lab PCS -> 1-out gamut flag, 0 = in gamut), 2^3 = 8 grid points.
    let gamt = build_lut8_tag(3, 1, 2, &[0u8; 8]);

    let payloads: [Vec<u8>; 7] = [desc, cprt, wtpt, bkpt, a2b, b2a, gamt];
    let table: [(&[u8; 4], usize); 11] = [
        (b"desc", 0),
        (b"cprt", 1),
        (b"wtpt", 2),
        (b"bkpt", 3),
        (b"A2B0", 4),
        (b"A2B1", 4),
        (b"A2B2", 4),
        (b"B2A0", 5),
        (b"B2A1", 5),
        (b"B2A2", 5),
        (b"gamt", 6),
    ];

    let header_and_table = 128 + 4 + table.len() * 12;
    let mut offsets = Vec::with_capacity(payloads.len());
    let mut data = Vec::new();
    for p in &payloads {
        offsets.push((header_and_table + data.len(), p.len()));
        data.extend_from_slice(p);
        while data.len() % 4 != 0 {
            data.push(0);
        }
    }
    let total = (header_and_table + data.len()) as u32;

    let mut out = Vec::with_capacity(total as usize);
    out.extend_from_slice(&total.to_be_bytes()); // 0 size
    out.extend_from_slice(&[0; 4]); // 4 CMM
    out.extend_from_slice(&[0x02, 0x10, 0x00, 0x00]); // 8 version 2.1.0
    out.extend_from_slice(b"prtr"); // 12 device class: Output
    out.extend_from_slice(b"CMYK"); // 16 colour space: CMYK
    out.extend_from_slice(b"Lab "); // 20 PCS: CIE Lab
    out.extend_from_slice(&[0; 12]); // 24 date (deterministic zero)
    out.extend_from_slice(b"acsp"); // 36 signature
    out.extend_from_slice(&[0; 4]); // 40 platform
    out.extend_from_slice(&[0; 4]); // 44 flags
    out.extend_from_slice(&[0; 4]); // 48 manufacturer
    out.extend_from_slice(&[0; 4]); // 52 model
    out.extend_from_slice(&[0; 8]); // 56 attributes
    out.extend_from_slice(&[0; 4]); // 64 rendering intent: perceptual
    for c in D50 {
        out.extend_from_slice(&s15f16(c)); // 68 PCS illuminant
    }
    out.extend_from_slice(b"FGSM"); // 80 creator
    out.extend_from_slice(&[0; 44]); // 84 profile id + reserved
    debug_assert_eq!(out.len(), 128);

    out.extend_from_slice(&(table.len() as u32).to_be_bytes());
    for (sig, idx) in table {
        let (off, len) = offsets[idx];
        out.extend_from_slice(sig);
        out.extend_from_slice(&(off as u32).to_be_bytes());
        out.extend_from_slice(&(len as u32).to_be_bytes());
    }
    out.extend_from_slice(&data);
    debug_assert_eq!(out.len() as u32, total);
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn be32(b: &[u8], o: usize) -> u32 {
        u32::from_be_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]])
    }

    #[test]
    fn colorants_match_icc_srgb_v2_profile() {
        // Colorants of the canonical "sRGB IEC61966-2.1" ICC v2 display profile (4-decimal
        // published values; PCS white 0.9642/1.0/0.8249). Lindbloom's tables differ by ~3e-4
        // in bXYZ.Z because they adapt to D50 = 0.82521 instead of the ICC PCS 0.8249.
        let expected = [
            [0.4361, 0.2225, 0.0139],
            [0.3851, 0.7169, 0.0971],
            [0.1431, 0.0606, 0.7139],
        ];
        let got = srgb_colorants_d50();
        for c in 0..3 {
            for k in 0..3 {
                assert!(
                    (got[c][k] - expected[c][k]).abs() < 1.5e-4,
                    "{c},{k}: {} vs {}",
                    got[c][k],
                    expected[c][k]
                );
            }
        }
        // Colorants must sum to the D50 PCS white.
        for k in 0..3 {
            let sum: f64 = (0..3).map(|c| got[c][k]).sum();
            assert!((sum - D50[k]).abs() < 2e-4);
        }
    }

    #[test]
    fn profile_structure_is_valid() {
        let p = srgb_icc_v2();
        assert_eq!(be32(&p, 0) as usize, p.len(), "header size field");
        assert_eq!(&p[8..10], &[0x02, 0x10], "version 2.1");
        assert_eq!(&p[36..40], b"acsp");
        assert_eq!(&p[12..16], b"mntr");
        assert_eq!(&p[16..20], b"RGB ");
        let n = be32(&p, 128) as usize;
        assert_eq!(n, 9);
        let mut sigs = Vec::new();
        for i in 0..n {
            let e = 132 + i * 12;
            let off = be32(&p, e + 4) as usize;
            let len = be32(&p, e + 8) as usize;
            assert_eq!(off % 4, 0, "tag offsets 4-byte aligned");
            assert!(off + len <= p.len(), "tag in bounds");
            sigs.push(String::from_utf8_lossy(&p[e..e + 4]).to_string());
            if &p[e..e + 4] == b"rTRC" {
                assert_eq!(&p[off..off + 4], b"curv");
                assert_eq!(be32(&p, off + 8) as usize, TRC_ENTRIES);
                assert_eq!(len, 12 + 2 * TRC_ENTRIES);
                assert_eq!(len, 2060);
                let first = u16::from_be_bytes([p[off + 12], p[off + 13]]);
                let last = u16::from_be_bytes([p[off + 12 + 2 * 1023], p[off + 13 + 2 * 1023]]);
                assert_eq!((first, last), (0, 65535));
            }
        }
        for s in [
            "desc", "wtpt", "rXYZ", "gXYZ", "bXYZ", "rTRC", "gTRC", "bTRC", "cprt",
        ] {
            assert!(sigs.iter().any(|x| x == s), "missing {s}");
        }
    }

    #[test]
    fn trc_has_linear_toe() {
        // 10/1023 = 0.00978 < 0.04045 -> linear segment: 0.00978/12.92*65535 = 49.6
        let x = 10.0 / 1023.0;
        assert!((srgb_to_linear(x) * 65535.0 - 49.58).abs() < 0.1);
        // continuity at the breakpoint
        let a = 0.04045 / 12.92;
        let b = ((0.04045 + 0.055) / 1.055f64).powf(2.4);
        assert!((a - b).abs() < 1e-6);
    }
}
