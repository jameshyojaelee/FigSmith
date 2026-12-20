use crate::normalizer::{sandboxed_usvg_options, sandboxed_usvg_resolvers, NormalizeError};

pub struct ContactTile<'a> {
    pub label: &'a str,
    pub sublabel: &'a str,
    pub svg: &'a str,
    pub badge_rgb: (u8, u8, u8),
}

/// Crisp built-in 5x7 ASCII bitmap glyphs (zero external fonts needed for contact-sheet labels).
fn glyph_5x7(ch: char) -> [u8; 7] {
    match ch.to_ascii_uppercase() {
        'A' => [0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
        'B' => [0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E],
        'C' => [0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E],
        'D' => [0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C],
        'E' => [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F],
        'F' => [0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10],
        'G' => [0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F],
        'H' => [0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11],
        'I' => [0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E],
        'J' => [0x07, 0x02, 0x02, 0x02, 0x12, 0x12, 0x0C],
        'K' => [0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11],
        'L' => [0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F],
        'M' => [0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11],
        'N' => [0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11],
        'O' => [0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        'P' => [0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10],
        'Q' => [0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D],
        'R' => [0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11],
        'S' => [0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E],
        'T' => [0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
        'U' => [0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E],
        'V' => [0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04],
        'W' => [0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11],
        'X' => [0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11],
        'Y' => [0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04],
        'Z' => [0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F],
        '0' => [0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E],
        '1' => [0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E],
        '2' => [0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F],
        '3' => [0x1E, 0x01, 0x01, 0x0E, 0x01, 0x01, 0x1E],
        '4' => [0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02],
        '5' => [0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E],
        '6' => [0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E],
        '7' => [0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08],
        '8' => [0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E],
        '9' => [0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C],
        '-' => [0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00],
        '_' => [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F],
        '.' => [0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C],
        ':' => [0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00],
        '/' => [0x01, 0x02, 0x02, 0x04, 0x08, 0x08, 0x10],
        '(' => [0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02],
        ')' => [0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08],
        '|' => [0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
        '+' => [0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00],
        '%' => [0x19, 0x1A, 0x02, 0x04, 0x08, 0x0B, 0x13],
        _ => [0x00; 7],
    }
}

fn fill_rect(pixmap: &mut tiny_skia::Pixmap, x0: u32, y0: u32, w: u32, h: u32, rgb: (u8, u8, u8)) {
    let pw = pixmap.width();
    let ph = pixmap.height();
    let data = pixmap.data_mut();
    for y in y0..(y0 + h).min(ph) {
        for x in x0..(x0 + w).min(pw) {
            let i = ((y * pw + x) * 4) as usize;
            data[i] = rgb.0;
            data[i + 1] = rgb.1;
            data[i + 2] = rgb.2;
            data[i + 3] = 255;
        }
    }
}

fn draw_text(
    pixmap: &mut tiny_skia::Pixmap,
    x0: u32,
    y0: u32,
    text: &str,
    scale: u32,
    rgb: (u8, u8, u8),
    max_chars: usize,
) {
    let pw = pixmap.width();
    let ph = pixmap.height();
    let data = pixmap.data_mut();
    for (ci, ch) in text.chars().take(max_chars).enumerate() {
        let rows = glyph_5x7(ch);
        let cx = x0 + (ci as u32) * (6 * scale);
        for (ry, &bits) in rows.iter().enumerate() {
            for rx in 0..5u32 {
                if (bits >> (4 - rx)) & 1 == 1 {
                    for sy in 0..scale {
                        for sx in 0..scale {
                            let px = cx + rx * scale + sx;
                            let py = y0 + (ry as u32) * scale + sy;
                            if px < pw && py < ph {
                                let i = ((py * pw + px) * 4) as usize;
                                data[i] = rgb.0;
                                data[i + 1] = rgb.1;
                                data[i + 2] = rgb.2;
                                data[i + 3] = 255;
                            }
                        }
                    }
                }
            }
        }
    }
}

/// Render a high-DPI labeled contact sheet (optionally with split Light/Dark backdrops) to PNG bytes.
pub fn render_contact_sheet_png(
    header_title: &str,
    header_subtitle: &str,
    tiles: &[ContactTile<'_>],
    cols: u32,
    split_backdrop: bool,
) -> Result<Vec<u8>, NormalizeError> {
    let cell_w = 196u32;
    let cell_h = 216u32;
    let gap = 12u32;
    let pad = 24u32;
    let header_h = 74u32;

    let rows = ((tiles.len() as u32) + cols - 1) / cols.max(1);
    let total_w = pad * 2 + cols * cell_w + (cols.saturating_sub(1)) * gap;
    let total_h = pad * 2 + header_h + rows * cell_h + (rows.saturating_sub(1)) * gap;

    let mut canvas = tiny_skia::Pixmap::new(total_w, total_h)
        .ok_or_else(|| NormalizeError::Rewrite("failed to allocate contact sheet".into()))?;
    // Clean studio slate outer canvas
    fill_rect(&mut canvas, 0, 0, total_w, total_h, (15, 20, 29));

    // Header banner
    draw_text(&mut canvas, pad, pad, header_title, 3, (241, 245, 249), 90);
    draw_text(
        &mut canvas,
        pad,
        pad + 32,
        header_subtitle,
        2,
        (148, 163, 184),
        130,
    );

    let usvg_opts = sandboxed_usvg_options();
    let resolvers = sandboxed_usvg_resolvers();

    for (idx, tile) in tiles.iter().enumerate() {
        let col = (idx as u32) % cols;
        let row = (idx as u32) / cols;
        let x = pad + col * (cell_w + gap);
        let y = pad + header_h + row * (cell_h + gap);

        // Card border
        fill_rect(&mut canvas, x, y, cell_w, cell_h, (38, 48, 66));

        let art_h = 158u32;
        if split_backdrop {
            // Top 75% journal print white (#FFFFFF), bottom 25% dark studio (#111827) for contrast audit
            let split_y = 114u32;
            fill_rect(&mut canvas, x + 1, y + 1, cell_w - 2, split_y, (255, 255, 255));
            fill_rect(
                &mut canvas,
                x + 1,
                y + 1 + split_y,
                cell_w - 2,
                art_h - split_y,
                (17, 24, 39),
            );
        } else {
            fill_rect(&mut canvas, x + 1, y + 1, cell_w - 2, art_h, (255, 255, 255));
        }

        // Footer bar
        fill_rect(
            &mut canvas,
            x + 1,
            y + 1 + art_h,
            cell_w - 2,
            cell_h - art_h - 2,
            (22, 29, 41),
        );
        // Source/tier color accent strip
        fill_rect(&mut canvas, x + 1, y + 1 + art_h, cell_w - 2, 3, tile.badge_rgb);

        // Render SVG centered inside art area with 16 px margin
        if let Ok(tree) = usvg::Tree::from_str(tile.svg, &usvg_opts, &resolvers) {
            let size = tree.size();
            let avail_w = (cell_w - 32) as f32;
            let avail_h = (art_h - 26) as f32;
            let s = (avail_w / size.width().max(1.0)).min(avail_h / size.height().max(1.0));
            let tx = (x + 16) as f32 + (avail_w - size.width() * s) * 0.5;
            let ty = (y + 13) as f32 + (avail_h - size.height() * s) * 0.5;
            let xform = tiny_skia::Transform::from_translate(tx, ty).pre_scale(s, s);
            resvg::render(&tree, xform, &mut canvas.as_mut());
        }

        draw_text(
            &mut canvas,
            x + 8,
            y + art_h + 12,
            tile.label,
            2,
            (241, 245, 249),
            15,
        );
        draw_text(
            &mut canvas,
            x + 8,
            y + art_h + 33,
            tile.sublabel,
            1,
            (148, 163, 184),
            30,
        );
    }

    canvas
        .encode_png()
        .map_err(|e| NormalizeError::Rewrite(e.to_string()))
}
