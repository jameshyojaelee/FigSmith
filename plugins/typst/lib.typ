// FigSmith Figures-as-Code Typst Package (`@preview/figsmith:0.4.0`)
//
// Embeds pre-rendered vector SVG, PDF, or raster PNG figures produced by
// `figsmith render --format svg --strict-audit --out-dir build/figures figures/`.

#let _allowed-formats = ("svg", "png", "pdf")

/// Derive the compiled sidecar path from a `.figsmith` or `.figsmithz` path.
/// If `path` already ends with `.svg`, `.png`, or `.pdf`, its extension is kept unchanged.
/// When `out-dir` is provided (e.g. `"build/figures"` matching `figsmith render --out-dir build/figures`),
/// the compiled filename is resolved inside `out-dir`.
#let figsmith-sidecar-path(path, format: "svg", out-dir: none) = {
  let fmt = lower(format)
  let normalized = path.replace("\\", "/")
  let lower-path = lower(normalized)

  let base = if lower-path.ends-with(".figsmithz") {
    normalized.slice(0, normalized.len() - 10) + "." + fmt
  } else if lower-path.ends-with(".figsmith") {
    normalized.slice(0, normalized.len() - 9) + "." + fmt
  } else {
    normalized
  }

  if out-dir != none and out-dir != "" {
    let clean-dir = out-dir.replace("\\", "/").trim("/", at: end)
    let filename = base.split("/").last()
    if clean-dir == "" {
      filename
    } else {
      clean-dir + "/" + filename
    }
  } else {
    base
  }
}

/// Render a pre-compiled FigSmith figure image (unwrapped, without `#figure`).
#let figsmith-image(
  path,
  width: auto,
  height: auto,
  format: "svg",
  out-dir: none,
  strict: true,
  alt: none,
) = {
  let fmt = lower(format)
  if strict {
    assert(
      fmt in _allowed-formats,
      message: "Unsupported FigSmith Typst format `" + fmt + "`. Expected one of: svg, png, pdf.",
    )
  }

  let sidecar = figsmith-sidecar-path(path, format: fmt, out-dir: out-dir)
  image(sidecar, width: width, height: height, alt: alt)
}

/// Primary Figures-as-Code entry point for Typst manuscripts.
///
/// Pre-render your `.figsmith` figures with the Rust CLI before compiling Typst:
/// `figsmith render --format svg --strict-audit --out-dir build/figures figures/`
///
/// Parameters:
/// - `path`: Path to a `.figsmith` / `.figsmithz` (or pre-compiled `.svg`/`.png`/`.pdf`) figure.
/// - `width`: Display width passed to `#image` (default: `auto`).
/// - `height`: Display height passed to `#image` (default: `auto`).
/// - `caption`: Optional figure caption content (default: `none`).
/// - `format`: Target pre-rendered format `"svg"` (default), `"png"`, or `"pdf"`.
/// - `out-dir`: Optional compiled output directory (e.g. `"build/figures"` matching `--out-dir build/figures`).
/// - `strict`: Enforce strict Typst-supported format validation (default: `true`).
/// - `alt`: Optional accessibility alt text.
/// - `placement`: Optional `#figure` float placement (`none`, `auto`, `top`, `bottom`).
/// - `supplement`: Optional `#figure` supplement (default: `auto`).
#let figsmith-figure(
  path,
  width: auto,
  height: auto,
  caption: none,
  format: "svg",
  out-dir: none,
  strict: true,
  alt: none,
  placement: none,
  supplement: auto,
) = {
  figure(
    figsmith-image(
      path,
      width: width,
      height: height,
      format: format,
      out-dir: out-dir,
      strict: strict,
      alt: alt,
    ),
    caption: caption,
    placement: placement,
    supplement: supplement,
  )
}
