//! Physical unit conversions. `1 in = 25.4 mm = 72 pt`.

/// Millimetres per inch.
pub const MM_PER_INCH: f64 = 25.4;
/// Points per millimetre (`72 / 25.4`).
pub const PT_PER_MM: f64 = 72.0 / MM_PER_INCH;

/// `mm -> pt`.
pub fn mm_to_pt(mm: f64) -> f64 {
    mm * PT_PER_MM
}

/// `pt -> mm`.
pub fn pt_to_mm(pt: f64) -> f64 {
    pt / PT_PER_MM
}

/// Pixels covering `mm` at `dpi`: `round(mm / 25.4 * dpi)`, at least 1.
pub fn px_from_mm(mm: f64, dpi: u32) -> u32 {
    ((mm / MM_PER_INCH) * dpi as f64).round().max(1.0) as u32
}

/// Millimetres covered by `px` pixels at `dpi`.
pub fn mm_from_px(px: u32, dpi: u32) -> f64 {
    px as f64 / dpi as f64 * MM_PER_INCH
}

/// PNG `pHYs` pixels-per-metre for a DPI: `round(dpi / 0.0254)` (300 DPI -> 11811).
pub fn dpi_to_ppm(dpi: u32) -> u32 {
    (dpi as f64 / 0.0254).round() as u32
}
