// FigSmith Figures-as-Code Typst Package (`@preview/figsmith:0.4.0`)
//
// Supports two zero-friction workflows:
//   1. Pre-compiled sidecar mode (default): pairs with `figsmith render --format svg --strict-audit`
//      to load `<stem>.svg` (or `.png` / `.pdf`) generated beside `<stem>.figsmith`.
//   2. Optional Typst WASM plugin mode: pass `wasm-plugin: plugin("figsmith_typst.wasm")`
//      to compile `.figsmith` source bytes directly inside Typst's sandbox.

#let _allowed-formats = ("svg", "png", "pdf")

/// Derive the compiled sidecar path from a `.figsmith` or `.figsmithz` path.
/// If `path` already ends with `.svg`, `.png`, or `.pdf`, its extension is kept unchanged.
/// When `out-dir` is provided (e.g. `"build/figures"` matching `figsmith render --out-dir`),
/// the compiled filename is resolved inside `out-dir`.
#let figsmith-sidecar-path(path, format: "svg", out-dir: none) = {
  let fmt = lower(format)
  let lower-path = lower(path)
  let ext = if fmt == "tiff" { "tif" } else { fmt }

  let base = if lower-path.ends-with(".figsmithz") {
    path.slice(0, path.len() - 10) + "." + ext
  } else if lower-path.ends-with(".figsmith") {
    path.slice(0, path.len() - 9) + "." + ext
  } else {
    path
  }

  if out-dir != none and out-dir != "" {
    let clean-dir = out-dir.trim("/", at: end)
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

/// Render a `.figsmith` byte buffer through an optional Typst WASM plugin
/// (`plugin("figsmith_typst.wasm")`).
///
/// The WASM module is expected to export:
///   - `render_strict_svg(bytes) -> bytes` (when `strict: true`)
///   - `render_svg(bytes) -> bytes`        (when `strict: false`)
#let figsmith-wasm-bytes(source-bytes, wasm-plugin, format: "svg", strict: true) = {
  assert(
    wasm-plugin != none,
    message: "figsmith-wasm-bytes requires a loaded Typst WASM plugin, e.g. `plugin(\"figsmith_typst.wasm\")`.",
  )
  let fmt = lower(format)
  assert(
    fmt == "svg",
    message: "FigSmith Typst WASM plugin hook currently emits vector SVG (`format: \"svg\"`); got `" + fmt + "`.",
  )
  if strict {
    wasm-plugin.render_strict_svg(source-bytes)
  } else {
    wasm-plugin.render_svg(source-bytes)
  }
}

/// Render a FigSmith figure image (unwrapped, without `#figure`).
#let figsmith-image(
  path,
  width: auto,
  height: auto,
  format: "svg",
  out-dir: none,
  strict: true,
  alt: none,
  wasm-plugin: none,
  source-bytes: none,
) = {
  let fmt = lower(format)
  if strict {
    assert(
      fmt in _allowed-formats,
      message: "Unsupported FigSmith Typst format `" + fmt + "`. Expected one of: svg, png, pdf.",
    )
  }

  if wasm-plugin != none {
    let raw = if source-bytes != none {
      source-bytes
    } else {
      read(path, encoding: none)
    }
    let compiled = figsmith-wasm-bytes(raw, wasm-plugin, format: fmt, strict: strict)
    image(compiled, format: fmt, width: width, height: height, alt: alt)
  } else {
    let sidecar = figsmith-sidecar-path(path, format: fmt, out-dir: out-dir)
    image(sidecar, width: width, height: height, alt: alt)
  }
}

/// Primary Figures-as-Code entry point for Typst manuscripts.
///
/// Parameters:
/// - `path`: Path to a `.figsmith` (or pre-compiled `.svg`/`.png`/`.pdf`) figure.
/// - `width`: Display width passed to `#image` (default: `auto`).
/// - `height`: Display height passed to `#image` (default: `auto`).
/// - `caption`: Optional figure caption content (default: `none`).
/// - `format`: Target sidecar format `"svg"` (default), `"png"`, or `"pdf"`.
/// - `out-dir`: Optional compiled output directory (e.g. `"build/figures"` matching `--out-dir`).
/// - `strict`: Enforce strict format validation and strict Reviewer #2 WASM mode (default: `true`).
/// - `wasm-plugin`: Optional Typst WASM plugin (`plugin("figsmith_typst.wasm")`) for in-sandbox rendering.
/// - `source-bytes`: Optional pre-read `.figsmith` bytes when invoking from a different package root.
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
  wasm-plugin: none,
  source-bytes: none,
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
      wasm-plugin: wasm-plugin,
      source-bytes: source-bytes,
    ),
    caption: caption,
    placement: placement,
    supplement: supplement,
  )
}
