//! Integration tests for Track C1: `figsmith render` Figures-as-Code CLI compiler,
//! deterministic PDF/SVG output, Make/Ninja depfile generation, Reviewer #2 `--strict-audit`,
//! `FIG-015` manuscript prose panel cross-checking, incremental `--watch` mode, and
//! Quarto/Typst/packaging deliverables.

use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use figsmith_cli::cli::render_cmd::{
    escape_depfile_path, extract_figure_number, extract_panel_labels, natural_cmp_str,
    parse_prose_citations,
};
use serde_json::Value;

fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .canonicalize()
        .expect("repo root")
}

fn v3_scspatial_path() -> PathBuf {
    repo_root().join("corpus/templates/v3_figures/v3_scspatial_multiome_atlas.figsmith")
}

fn v3_aibio_path() -> PathBuf {
    repo_root().join("corpus/templates/v3_figures/v3_aibio_generative_protein_design.figsmith")
}

fn hero_pack_path() -> PathBuf {
    repo_root().join("corpus/packs/pack-core-hero.fspack")
}

fn figsmith_bin() -> Command {
    Command::new(env!("CARGO_BIN_EXE_figsmith"))
}

#[test]
fn multi_figure_render_deterministic_pdf_svg_depfile_and_strict_audit() {
    let tmp = tempfile::tempdir().unwrap();
    let out1 = tmp.path().join("run1");
    let out2 = tmp.path().join("run2");
    let depfile = tmp.path().join("figures.d");

    let fig1 = v3_scspatial_path();
    let fig2 = v3_aibio_path();
    let pack = hero_pack_path();
    assert!(fig1.is_file(), "missing {}", fig1.display());
    assert!(fig2.is_file(), "missing {}", fig2.display());
    assert!(pack.is_file(), "missing {}", pack.display());

    // Run 1: multi-figure, comma-separated --format pdf,svg, --strict-audit, --depfile, --pack, --json
    let res1 = figsmith_bin()
        .args([
            "render",
            "--format",
            "pdf,svg",
            "--strict-audit",
            "--pack",
            pack.to_str().unwrap(),
            "--depfile",
            depfile.to_str().unwrap(),
            "--out-dir",
            out1.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("run figsmith render (run 1)");

    assert_eq!(
        res1.status.code(),
        Some(0),
        "run 1 failed:\nstdout={}\nstderr={}",
        String::from_utf8_lossy(&res1.stdout),
        String::from_utf8_lossy(&res1.stderr),
    );

    let manifest1: Value = serde_json::from_slice(&res1.stdout).expect("valid JSON manifest");
    assert_eq!(manifest1["ok"], Value::Bool(true));
    assert_eq!(manifest1["exit_code"], 0);
    assert_eq!(manifest1["rendered"].as_array().unwrap().len(), 2);
    assert!(manifest1["skipped_unchanged"].as_array().unwrap().is_empty());
    assert_eq!(manifest1["audit_summary"]["total"], 2);
    assert_eq!(manifest1["audit_summary"]["passed"], 2);
    assert_eq!(manifest1["audit_summary"]["total_errors"], 0);
    assert_eq!(manifest1["audit_summary"]["total_warnings"], 0);
    assert_eq!(
        manifest1["depfile"].as_str(),
        Some(depfile.to_str().unwrap())
    );

    // Run 2: render identical inputs to a separate directory and verify byte-identical PDF & SVG
    let res2 = figsmith_bin()
        .args([
            "render",
            "--format",
            "pdf,svg",
            "--strict-audit",
            "--pack",
            pack.to_str().unwrap(),
            "--out-dir",
            out2.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("run figsmith render (run 2)");
    assert_eq!(res2.status.code(), Some(0));

    for stem in [
        "v3_scspatial_multiome_atlas",
        "v3_aibio_generative_protein_design",
    ] {
        let pdf1 = fs::read(out1.join(format!("{stem}.pdf"))).expect("read pdf1");
        let pdf2 = fs::read(out2.join(format!("{stem}.pdf"))).expect("read pdf2");
        assert!(pdf1.starts_with(b"%PDF-"), "{stem}.pdf missing PDF header");
        assert_eq!(
            pdf1, pdf2,
            "{stem}.pdf must be byte-identical across deterministic runs"
        );

        let svg1 = fs::read(out1.join(format!("{stem}.svg"))).expect("read svg1");
        let svg2 = fs::read(out2.join(format!("{stem}.svg"))).expect("read svg2");
        let svg_str = String::from_utf8_lossy(&svg1);
        assert!(svg_str.contains("<svg"), "{stem}.svg missing <svg>");
        assert_eq!(
            svg1, svg2,
            "{stem}.svg must be byte-identical across deterministic runs"
        );
    }

    // Validate Make/Ninja .d depfile syntax
    let df_text = fs::read_to_string(&depfile).expect("read depfile");
    let lines: Vec<&str> = df_text.lines().filter(|l| !l.trim().is_empty()).collect();
    assert_eq!(lines.len(), 4, "expected 4 target rules in depfile:\n{df_text}");
    for line in &lines {
        let (target, deps) = line
            .split_once(": ")
            .unwrap_or_else(|| panic!("invalid depfile rule syntax: {line}"));
        assert!(!target.is_empty());
        assert!(
            deps.contains(".figsmith"),
            "depfile line missing source .figsmith: {line}"
        );
        assert!(
            deps.contains("pack-core-hero.fspack"),
            "depfile line missing pack dependency: {line}"
        );
    }

    // Verify depfile escaping on tricky characters (spaces, #, $, :, backslashes, newlines)
    let tricky = PathBuf::from("/tmp/my figs/fig #1 $rev:2.figsmith");
    assert_eq!(
        escape_depfile_path(&tricky).unwrap(),
        "/tmp/my\\ figs/fig\\ \\#1\\ $$rev\\:2.figsmith"
    );
    assert_eq!(
        escape_depfile_path(Path::new("foo\\ bar")).unwrap(),
        "foo\\\\\\ bar"
    );
    assert_eq!(
        escape_depfile_path(Path::new("foo\\#bar")).unwrap(),
        "foo\\\\\\#bar"
    );
    assert_eq!(escape_depfile_path(Path::new("foo\\")).unwrap(), "foo\\\\");
    #[cfg(not(windows))]
    assert_eq!(escape_depfile_path(Path::new("a:b")).unwrap(), "a\\:b");
    assert!(escape_depfile_path(Path::new("bad\npath")).is_err());
    assert!(escape_depfile_path(Path::new("bad\rpath")).is_err());
}

#[test]
fn prose_panel_citation_matching_and_missing_panel_failure_detection() {
    let tmp = tempfile::tempdir().unwrap();
    let fig1 = v3_scspatial_path(); // panels: a, b, c, d
    let fig2 = v3_aibio_path(); // panels: A, B, C, D

    // 1. Clean manuscript prose citing all panels accurately (with supplementary & article distractors)
    let ok_prose = tmp.path().join("manuscript_ok.qmd");
    fs::write(
        &ok_prose,
        r#"---
title: "Multiome & Protein Design"
---

In Figure 1 a novel multiome atlas reveals joint chromatin-RNA states (Fig. 1a–d).
Supplementary Fig. 1e shows negative controls and must not trigger main Fig. 1 errors.
De novo binder design and validation metrics are shown in (Figure 2A, B, C, D).
"#,
    )
    .unwrap();

    let out_ok = tmp.path().join("out_ok");
    let res_ok = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--strict-audit",
            "--prose",
            ok_prose.to_str().unwrap(),
            "--out-dir",
            out_ok.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("run figsmith render with matching prose");

    assert_eq!(
        res_ok.status.code(),
        Some(0),
        "expected matching prose to pass:\nstdout={}\nstderr={}",
        String::from_utf8_lossy(&res_ok.stdout),
        String::from_utf8_lossy(&res_ok.stderr),
    );
    let m_ok: Value = serde_json::from_slice(&res_ok.stdout).unwrap();
    assert_eq!(m_ok["prose_checks"]["passed"], Value::Bool(true));
    assert!(m_ok["prose_checks"]["errors"].as_array().unwrap().is_empty());
    assert!(m_ok["prose_checks"]["warnings"].as_array().unwrap().is_empty());

    // 2. Broken manuscript prose citing missing panel `e` in Fig. 1 and omitting `C, D` in Fig. 2
    let bad_prose = tmp.path().join("manuscript_bad.md");
    fs::write(
        &bad_prose,
        "Joint RNA/ATAC clustering (Fig. 1a–e) and binder designs (Figure 2A, B) are summarized.\n",
    )
    .unwrap();

    let out_bad = tmp.path().join("out_bad");
    let res_bad = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--prose",
            bad_prose.to_str().unwrap(),
            "--out-dir",
            out_bad.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("run figsmith render with missing panel prose");

    assert_eq!(
        res_bad.status.code(),
        Some(4),
        "expected missing panel in prose to fail with exit 4:\nstdout={}",
        String::from_utf8_lossy(&res_bad.stdout),
    );
    let m_bad: Value = serde_json::from_slice(&res_bad.stdout).unwrap();
    assert_eq!(m_bad["ok"], Value::Bool(false));
    assert_eq!(m_bad["prose_checks"]["passed"], Value::Bool(false));
    let fig1_missing = m_bad["prose_checks"]["figures"][0]["missing_panels"]
        .as_array()
        .unwrap();
    assert!(
        fig1_missing.iter().any(|v| v.as_str() == Some("e")),
        "expected missing panel 'e': {m_bad}"
    );
    let fig2_orphans = m_bad["prose_checks"]["figures"][1]["orphan_panels"]
        .as_array()
        .unwrap();
    assert!(
        fig2_orphans.iter().any(|v| v.as_str() == Some("C"))
            && fig2_orphans.iter().any(|v| v.as_str() == Some("D")),
        "expected orphan panels C, D: {m_bad}"
    );

    // 3. Orphan-only manuscript prose: warns in non-strict mode (exit 0), fails under --strict-audit (exit 4)
    let orphan_prose = tmp.path().join("manuscript_orphan.typ");
    fs::write(
        &orphan_prose,
        "// Fig. 1z commented out\nResults are shown in (Fig. 1a–d) and (Figure 2A, B).\n",
    )
    .unwrap();
    let out_orphan = tmp.path().join("out_orphan");
    let res_warn = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--prose",
            orphan_prose.to_str().unwrap(),
            "--out-dir",
            out_orphan.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("non-strict orphan check");
    assert_eq!(res_warn.status.code(), Some(0));

    let res_strict = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--strict-audit",
            "--prose",
            orphan_prose.to_str().unwrap(),
            "--out-dir",
            out_orphan.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("strict orphan check");
    assert_eq!(res_strict.status.code(), Some(4));

    // Direct unit check on TeX ~ and multi-citation parsing
    let tex_cits = parse_prose_citations(
        Path::new("paper.tex"),
        "% Fig. 1z ignored comment\nSee Fig.~1a-c, d; Figure~2(A, B) for overview.\n",
    );
    assert_eq!(tex_cits.len(), 2);
    assert_eq!(tex_cits[0].figure_number, 1);
    assert_eq!(tex_cits[0].panels, vec!["a", "b", "c", "d"]);
    assert_eq!(tex_cits[1].figure_number, 2);
    assert_eq!(tex_cits[1].panels, vec!["A", "B"]);
}

#[test]
fn strict_audit_blocks_warning_figure_with_exit_4() {
    let tmp = tempfile::tempdir().unwrap();
    let mut doc: Value =
        serde_json::from_str(&fs::read_to_string(v3_scspatial_path()).unwrap()).unwrap();
    // Introduce a FIG-015 caption panel mismatch warning (dangling panel ref 'z')
    doc["captionPanelRefs"] = serde_json::json!(["a", "b", "c", "d", "z"]);
    let warn_scene = tmp.path().join("warn_scene.figsmith");
    fs::write(&warn_scene, serde_json::to_vec_pretty(&doc).unwrap()).unwrap();

    let out_strict = tmp.path().join("out_strict");
    let dep_strict = tmp.path().join("strict.d");
    let res_strict = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--strict-audit",
            "--depfile",
            dep_strict.to_str().unwrap(),
            "--out-dir",
            out_strict.to_str().unwrap(),
            "--json",
            warn_scene.to_str().unwrap(),
        ])
        .output()
        .expect("strict render on warning scene");
    assert_eq!(
        res_strict.status.code(),
        Some(4),
        "strict-audit must fail with exit 4 on warnings:\n{}",
        String::from_utf8_lossy(&res_strict.stdout)
    );
    assert!(
        !out_strict.join("warn_scene.svg").exists(),
        "strict-audit must not emit artifact when audit fails"
    );
    assert!(
        !dep_strict.exists(),
        "strict-audit must not write depfile when audit fails"
    );
    let m_strict: Value = serde_json::from_slice(&res_strict.stdout).expect("valid strict JSON");
    assert!(
        m_strict["rendered"][0]["outputs"]
            .as_array()
            .unwrap()
            .is_empty(),
        "must not populate phantom outputs when --strict-audit fails: {m_strict}"
    );
    assert!(
        m_strict["depfile"].is_null(),
        "must not populate phantom depfile when --strict-audit fails: {m_strict}"
    );

    // Non-strict mode allows Review warnings and emits the artifact
    let out_relaxed = tmp.path().join("out_relaxed");
    let res_relaxed = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--out-dir",
            out_relaxed.to_str().unwrap(),
            "--json",
            warn_scene.to_str().unwrap(),
        ])
        .output()
        .expect("non-strict render on warning scene");
    assert_eq!(res_relaxed.status.code(), Some(0));
    assert!(out_relaxed.join("warn_scene.svg").is_file());
}

#[test]
fn watch_mode_max_cycles_1_and_incremental_skip_unchanged() {
    let tmp = tempfile::tempdir().unwrap();
    let out1 = tmp.path().join("watch_once");
    let fig1 = v3_scspatial_path();
    let fig2 = v3_aibio_path();

    // --watch --max-cycles 1: deterministic single-cycle run with pretty JSON
    let res1 = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--strict-audit",
            "--watch",
            "--poll-ms",
            "20",
            "--max-cycles",
            "1",
            "--out-dir",
            out1.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("watch max-cycles 1");
    assert_eq!(
        res1.status.code(),
        Some(0),
        "watch max-cycles 1 failed:\n{}",
        String::from_utf8_lossy(&res1.stderr)
    );
    let m1: Value = serde_json::from_slice(&res1.stdout).expect("single JSON object");
    assert_eq!(m1["cycle"], 1);
    assert_eq!(m1["rendered"].as_array().unwrap().len(), 2);
    assert!(m1["skipped_unchanged"].as_array().unwrap().is_empty());

    // --watch --max-cycles 2: cycle 1 renders both, cycle 2 skips both unchanged (NDJSON lines)
    let out2 = tmp.path().join("watch_twice");
    let res2 = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--strict-audit",
            "--watch",
            "--poll-ms",
            "20",
            "--max-cycles",
            "2",
            "--out-dir",
            out2.to_str().unwrap(),
            "--json",
            fig1.to_str().unwrap(),
            fig2.to_str().unwrap(),
        ])
        .output()
        .expect("watch max-cycles 2");
    assert_eq!(res2.status.code(), Some(0));

    let stdout_str = String::from_utf8(res2.stdout).unwrap();
    let lines: Vec<Value> = stdout_str
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str(l).expect("NDJSON line"))
        .collect();
    assert_eq!(lines.len(), 2, "expected 2 watch cycle manifests");
    assert_eq!(lines[0]["cycle"], 1);
    assert_eq!(lines[0]["rendered"].as_array().unwrap().len(), 2);
    assert_eq!(lines[0]["skipped_unchanged"].as_array().unwrap().len(), 0);
    assert_eq!(lines[1]["cycle"], 2);
    assert_eq!(lines[1]["rendered"].as_array().unwrap().len(), 0);
    assert_eq!(lines[1]["skipped_unchanged"].as_array().unwrap().len(), 2);
}

#[test]
fn recursive_directory_discovery_and_repeatable_format_flags() {
    let tmp = tempfile::tempdir().unwrap();
    let figs_dir = tmp.path().join("figs");
    let nested = figs_dir.join("sub");
    fs::create_dir_all(&nested).unwrap();
    fs::copy(v3_scspatial_path(), figs_dir.join("fig_root.figsmith")).unwrap();
    fs::copy(v3_aibio_path(), nested.join("fig_nested.figsmith")).unwrap();

    let out = tmp.path().join("out");
    let res = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--format",
            "png",
            "--dpi",
            "300",
            "--out-dir",
            out.to_str().unwrap(),
            "--json",
            figs_dir.to_str().unwrap(),
        ])
        .output()
        .expect("recursive directory render");
    assert_eq!(
        res.status.code(),
        Some(0),
        "recursive render failed:\nstdout={}\nstderr={}",
        String::from_utf8_lossy(&res.stdout),
        String::from_utf8_lossy(&res.stderr),
    );
    assert!(out.join("fig_root.svg").is_file());
    assert!(out.join("fig_root.png").is_file());
    assert!(out.join("sub/fig_nested.svg").is_file());
    assert!(out.join("sub/fig_nested.png").is_file());

    // Below-floor raster DPI (150 < 300) is blocked by Reviewer #2 with exit code 4
    let out_low_dpi = tmp.path().join("out_low_dpi");
    let res_low = figsmith_bin()
        .args([
            "render",
            "--format",
            "png",
            "--dpi",
            "150",
            "--out-dir",
            out_low_dpi.to_str().unwrap(),
            "--json",
            figs_dir.to_str().unwrap(),
        ])
        .output()
        .expect("low dpi render");
    assert_eq!(res_low.status.code(), Some(4));
}

#[test]
fn plugin_and_packaging_deliverables_exist_and_are_well_formed() {
    let root = repo_root();
    let required = [
        "plugins/quarto/_extension.yml",
        "plugins/quarto/figsmith.lua",
        "plugins/quarto/README.md",
        "plugins/typst/typst.toml",
        "plugins/typst/lib.typ",
        "plugins/typst/README.md",
        "packaging/conda-forge/meta.yaml",
        "packaging/pixi/pixi.toml",
        "packaging/homebrew/figsmith.rb",
    ];
    for rel in required {
        let p = root.join(rel);
        assert!(p.is_file(), "missing required deliverable: {}", p.display());
    }

    let typst_toml = fs::read_to_string(root.join("plugins/typst/typst.toml")).unwrap();
    assert!(typst_toml.contains("name = \"figsmith\""));
    assert!(typst_toml.contains("version = \"0.4.0\""));
    assert!(typst_toml.contains("entrypoint = \"lib.typ\""));

    let typst_lib = fs::read_to_string(root.join("plugins/typst/lib.typ")).unwrap();
    assert!(typst_lib.contains("#let figsmith-figure("));
    assert!(typst_lib.contains("#let figsmith-image("));
    assert!(typst_lib.contains("#let figsmith-sidecar-path("));
    assert!(typst_lib.contains("out-dir: none"));
    assert!(typst_lib.contains("height: auto"));
    assert!(
        !typst_lib.contains("figsmith_typst.wasm"),
        "plugins/typst/lib.typ must not reference nonexistent figsmith_typst.wasm"
    );

    let typst_readme = fs::read_to_string(root.join("plugins/typst/README.md")).unwrap();
    assert!(typst_readme.contains("#figsmith-figure"));
    assert!(typst_readme.contains("out-dir: \"build/figures\""));
    assert!(
        !typst_readme.contains("figsmith_typst.wasm"),
        "plugins/typst/README.md must not reference nonexistent figsmith_typst.wasm"
    );

    let quarto_ext = fs::read_to_string(root.join("plugins/quarto/_extension.yml")).unwrap();
    assert!(quarto_ext.contains("version: 0.4.0"));

    let quarto_lua = fs::read_to_string(root.join("plugins/quarto/figsmith.lua")).unwrap();
    assert!(quarto_lua.contains(".figsmith-cache"));
    assert!(quarto_lua.contains("--strict-audit"));
    assert!(quarto_lua.contains("ALLOWED_FORMATS"));
    assert!(quarto_lua.contains("^%d+$"));
    assert!(quarto_lua.contains("table.insert(args, \"--\")"));
    assert!(quarto_lua.contains("confine_path_to_root"));
    assert!(quarto_lua.contains("remove_dir_recursive"));
    assert!(quarto_lua.contains("pack_cache_fingerprint"));
    assert!(quarto_lua.contains("img.attributes[\"data-figsmith-source\"] = orig_src"));
    assert!(
        !quarto_lua.contains("config.binary = utils.stringify"),
        "figsmith.lua must NEVER allow document YAML to override config.binary"
    );

    let conda_meta = fs::read_to_string(root.join("packaging/conda-forge/meta.yaml")).unwrap();
    assert!(conda_meta.contains("cargo-bundle-licenses"));
    assert!(conda_meta.contains("figsmith"));
    assert!(conda_meta.contains("skip: true  # [win]"));

    let pixi = fs::read_to_string(root.join("packaging/pixi/pixi.toml")).unwrap();
    assert!(pixi.contains("version = \"0.4.0\""));
    assert!(pixi.contains("quarto"));
    assert!(pixi.contains("figsmith"));

    // Preserve release.yml version regex contract on packaging/homebrew/figsmith.rb
    let brew = fs::read_to_string(root.join("packaging/homebrew/figsmith.rb")).unwrap();
    assert!(brew.contains("version \"0.4.0\""));
    assert!(brew.contains("spctl --assess"));
    assert!(brew.contains("notarytool"));
    assert!(brew.contains("class Figsmith < Formula"));
}

#[test]
fn prose_parser_latex_endash_plural_multifig_comments_urls_and_line_wraps() {
    // 1. LaTeX `--` en-dash ranges + plural multi-figure citations
    let tex = concat!(
        "% Fig. 1z ignored comment\n",
        "See Fig.~1a--d and Figs. 1a, 2A--D for panels.\n",
        "Also compare Figs. 1–3 and Figures 1 and 2.\n",
    );
    let tex_cits = parse_prose_citations(Path::new("paper.tex"), tex);
    assert!(
        tex_cits.iter().any(|c| c.figure_number == 1 && c.panels == vec!["a", "b", "c", "d"]),
        "missing LaTeX -- range: {tex_cits:?}"
    );
    assert!(
        tex_cits.iter().any(|c| c.figure_number == 2 && c.panels == vec!["A", "B", "C", "D"]),
        "missing plural 2A--D: {tex_cits:?}"
    );
    assert!(
        tex_cits.iter().any(|c| c.figure_number == 3),
        "missing Figs. 1–3 expansion: {tex_cits:?}"
    );
    assert!(
        tex_cits.iter().all(|c| !c.panels.contains(&"z".to_owned())),
        "commented Fig. 1z must be ignored: {tex_cits:?}"
    );

    // 2. Typst: https:// URL does NOT truncate line, while `//` and nested `/* */` comments are stripped
    let typ = concat!(
        "Dataset at https://example.org/atlas (Fig. 1a–d) // Fig. 1z comment\n",
        "/* outer /* Fig. 1y */ Fig. 2Z */ Shown in (Figure\n2A, B).\n",
    );
    let typ_cits = parse_prose_citations(Path::new("paper.typ"), typ);
    assert_eq!(typ_cits.len(), 2, "unexpected Typst citations: {typ_cits:?}");
    assert_eq!(typ_cits[0].figure_number, 1);
    assert_eq!(typ_cits[0].panels, vec!["a", "b", "c", "d"]);
    assert_eq!(typ_cits[0].line, 1);
    assert_eq!(typ_cits[1].figure_number, 2);
    assert_eq!(typ_cits[1].panels, vec!["A", "B"]);
    assert_eq!(typ_cits[1].line, 2);

    // 3. Markdown HTML comments + single-newline wrapped citations (while blocking blank-line bridges)
    let md = concat!(
        "<!-- Fig. 1z commented out\nFig. 2Z also commented -->\n",
        "Wrapped citation (Fig.\n1a–d) works.\n\n",
        "Paragraph break (Fig.\n\n1z) must not match.\n",
    );
    let md_cits = parse_prose_citations(Path::new("paper.md"), md);
    assert_eq!(md_cits.len(), 1, "unexpected Markdown citations: {md_cits:?}");
    assert_eq!(md_cits[0].figure_number, 1);
    assert_eq!(md_cits[0].panels, vec!["a", "b", "c", "d"]);
    assert_eq!(md_cits[0].line, 3);
}

#[test]
fn natural_sort_filename_prefix_numbering_and_effective_visible_panels() {
    assert_eq!(natural_cmp_str("fig2.figsmith", "fig10.figsmith"), std::cmp::Ordering::Less);
    assert_eq!(extract_figure_number(Path::new("fig1_overview.figsmith")), Some(1));
    assert_eq!(extract_figure_number(Path::new("figure-2-pathway.figsmith")), Some(2));
    assert_eq!(extract_figure_number(Path::new("Fig10.figsmith")), Some(10));
    assert_eq!(extract_figure_number(Path::new("v3_scspatial.figsmith")), None);

    // Directory discovery sorts fig2 before fig10 and extracts figure indices from filename prefixes.
    let tmp = tempfile::tempdir().unwrap();
    let dir = tmp.path().join("figs");
    fs::create_dir_all(&dir).unwrap();
    fs::copy(v3_scspatial_path(), dir.join("fig10_atlas.figsmith")).unwrap();
    fs::copy(v3_aibio_path(), dir.join("fig2_design.figsmith")).unwrap();

    let out = tmp.path().join("out");
    let res = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--out-dir",
            out.to_str().unwrap(),
            "--json",
            dir.to_str().unwrap(),
        ])
        .output()
        .expect("natural sort directory render");
    assert_eq!(res.status.code(), Some(0));
    let m: Value = serde_json::from_slice(&res.stdout).unwrap();
    let rendered = m["rendered"].as_array().unwrap();
    assert_eq!(rendered.len(), 2);
    assert!(rendered[0]["source"].as_str().unwrap().ends_with("fig2_design.figsmith"));
    assert_eq!(rendered[0]["figure_number"], 2);
    assert!(rendered[1]["source"].as_str().unwrap().ends_with("fig10_atlas.figsmith"));
    assert_eq!(rendered[1]["figure_number"], 10);

    // Invisible parent layer hides child panel groups via SceneTree::effective_visible.
    let mut doc = figsmith_core::schema::FigSmithDocV1::new_empty(
        figsmith_core::schema::id("vis_test"),
        "Visibility Test",
        figsmith_core::schema::Preset::Nature1Col,
        80.0,
    );
    doc.layers[0].visible = false;
    let hidden_panel = figsmith_core::schema::SceneNode::Group(figsmith_core::schema::GroupNode {
        id: figsmith_core::schema::id("p_hidden"),
        name: "Panel A".into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        origin_mm: [0.0, 0.0],
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        visual_role: None,
        editorial_shader: None,
        children: Vec::new(),
        panel: Some(figsmith_core::schema::Panel {
            frame: figsmith_core::schema::BoxMm {
                x: 0.0,
                y: 0.0,
                w: 30.0,
                h: 20.0,
            },
            letter: "A".into(),
            label_pt: 8.0,
            offset_mm: [1.0, 1.0],
        }),
        clip_child_id: None,
        symbol_ref: None,
        repeat: None,
        boolean_op: None,
    });
    doc.nodes.insert(figsmith_core::schema::id("p_hidden"), hidden_panel);
    doc.layers[0].roots.push(figsmith_core::schema::id("p_hidden"));
    assert!(
        extract_panel_labels(&doc).is_empty(),
        "panel on invisible layer must be filtered out by effective_visible"
    );
    doc.layers[0].visible = true;
    assert_eq!(extract_panel_labels(&doc), vec!["A"]);
}

#[test]
fn workspace_confinement_collision_detection_and_portable_isolation() {
    let tmp = tempfile::tempdir().unwrap();
    let ws_dir = tmp.path().join("ws");
    let outside_dir = tmp.path().join("outside");
    fs::create_dir_all(&ws_dir).unwrap();
    fs::create_dir_all(&outside_dir).unwrap();

    let inside_fig = ws_dir.join("fig1.figsmith");
    let outside_fig = outside_dir.join("escape.figsmith");
    fs::copy(v3_scspatial_path(), &inside_fig).unwrap();
    fs::copy(v3_aibio_path(), &outside_fig).unwrap();

    // 1. --workspace rejects inputs escaping workspace root (exit 2)
    let res_escape = figsmith_bin()
        .args([
            "--workspace",
            ws_dir.to_str().unwrap(),
            "render",
            "--format",
            "svg",
            "--",
            outside_fig.to_str().unwrap(),
        ])
        .output()
        .expect("workspace escape check");
    assert_eq!(
        res_escape.status.code(),
        Some(2),
        "input outside --workspace must exit 2: stderr={}",
        String::from_utf8_lossy(&res_escape.stderr)
    );

    // 2. --workspace accepts confined input + `--` separator
    let ws_out = ws_dir.join("out");
    let res_ok = figsmith_bin()
        .args([
            "--workspace",
            ws_dir.to_str().unwrap(),
            "render",
            "--format",
            "svg",
            "--out-dir",
            ws_out.to_str().unwrap(),
            "--",
            inside_fig.to_str().unwrap(),
        ])
        .output()
        .expect("workspace confined render");
    assert_eq!(
        res_ok.status.code(),
        Some(0),
        "confined render failed: stderr={}",
        String::from_utf8_lossy(&res_ok.stderr)
    );
    assert!(ws_out.join("fig1.svg").is_file());

    // 3. Duplicate output target collision exits 2 upfront
    let dir_a = tmp.path().join("a");
    let dir_b = tmp.path().join("b");
    fs::create_dir_all(&dir_a).unwrap();
    fs::create_dir_all(&dir_b).unwrap();
    let dup_a = dir_a.join("shared.figsmith");
    let dup_b = dir_b.join("shared.figsmith");
    fs::copy(v3_scspatial_path(), &dup_a).unwrap();
    fs::copy(v3_aibio_path(), &dup_b).unwrap();
    let out_coll = tmp.path().join("out_coll");
    let res_coll = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--out-dir",
            out_coll.to_str().unwrap(),
            dup_a.to_str().unwrap(),
            dup_b.to_str().unwrap(),
        ])
        .output()
        .expect("collision check");
    assert_eq!(
        res_coll.status.code(),
        Some(2),
        "duplicate output target collision must exit 2: stderr={}",
        String::from_utf8_lossy(&res_coll.stderr)
    );
    assert!(!out_coll.join("shared.svg").exists());

    // 4. Symlinked input file rejected (exit 2 on Unix)
    #[cfg(unix)]
    {
        let sym_path = ws_dir.join("link.figsmith");
        std::os::unix::fs::symlink(&inside_fig, &sym_path).unwrap();
        let res_sym = figsmith_bin()
            .args(["render", "--format", "svg", sym_path.to_str().unwrap()])
            .output()
            .expect("symlink check");
        assert_eq!(
            res_sym.status.code(),
            Some(2),
            "symlinked input must exit 2: stderr={}",
            String::from_utf8_lossy(&res_sym.stderr)
        );
    }

    // 5. Portable `.figsmithz` bundle extraction must NOT mutate input source directory
    let port_dir = tmp.path().join("portable_in");
    fs::create_dir_all(&port_dir).unwrap();
    let icon_svg = b"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 128 128\"><rect x=\"16\" y=\"16\" width=\"96\" height=\"96\" fill=\"#0072B2\"/></svg>";
    let icon_hash = figsmith_core::schema::HashHex::new(figsmith_core::sha256_hex(icon_svg)).unwrap();
    let mut pdoc = figsmith_core::schema::FigSmithDocV1::new_empty(
        figsmith_core::schema::id("portable_doc"),
        "Portable Isolation Test",
        figsmith_core::schema::Preset::Nature1Col,
        60.0,
    );
    pdoc.attribution.insert(
        figsmith_core::schema::id("ic_port"),
        figsmith_core::schema::Credit {
            id: figsmith_core::schema::id("ic_port"),
            title: "Portable Test Icon".into(),
            source: "FigSmith".into(),
            source_url: "https://example.org".into(),
            author: "Tester".into(),
            spdx: figsmith_core::schema::License::Cc0,
            zero_attribution_eligible: true,
            normalization_tier: figsmith_core::schema::NormalizationTier::HarmonizeFull,
            sha256_raw: icon_hash.clone(),
            sha256_norm: icon_hash.clone(),
            sha256_verbatim: icon_hash.clone(),
            modifications_history: Vec::new(),
            tags: Vec::new(),
            view_box: [128.0, 128.0],
            ports: Vec::new(),
            notice: String::new(),
        },
    );
    pdoc.nodes.insert(
        figsmith_core::schema::id("n_icon"),
        figsmith_core::schema::SceneNode::Icon(figsmith_core::schema::IconNode {
            id: figsmith_core::schema::id("n_icon"),
            name: "Icon".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![figsmith_core::schema::id("ic_port")],
            origin_mm: [15.0, 15.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
            icon_id: figsmith_core::schema::id("ic_port"),
            width_mm: 20.0,
            style: figsmith_core::schema::IconStyle::Studio,
            overrides: std::collections::BTreeMap::new(),
            tint_hex: None,
            tint_amount: None,
        }),
    );
    pdoc.layers[0].roots.push(figsmith_core::schema::id("n_icon"));
    let mut icons_map = std::collections::BTreeMap::new();
    icons_map.insert(icon_hash, icon_svg.to_vec());
    let thumb = tiny_skia::Pixmap::new(512, 256)
        .unwrap()
        .encode_png()
        .unwrap();
    let bundle = figsmith_core::io::PortableBundle {
        document: pdoc,
        assets: std::collections::BTreeMap::new(),
        icons: icons_map,
        preview_pdf: b"%PDF-1.7\n%%EOF\n".to_vec(),
        thumbnail_png: thumb,
    };
    let zbytes = figsmith_core::io::write_portable(&bundle).unwrap();
    let zpath = port_dir.join("bundle.figsmithz");
    fs::write(&zpath, &zbytes).unwrap();
    let port_out = tmp.path().join("portable_out");
    let res_port = figsmith_bin()
        .args([
            "render",
            "--format",
            "svg",
            "--out-dir",
            port_out.to_str().unwrap(),
            zpath.to_str().unwrap(),
        ])
        .output()
        .expect("portable render");
    assert_eq!(
        res_port.status.code(),
        Some(0),
        "portable render failed: stderr={}",
        String::from_utf8_lossy(&res_port.stderr)
    );
    assert!(port_out.join("bundle.svg").is_file());
    assert!(
        !port_dir.join(".figsmith-cache").exists(),
        ".figsmithz render must NOT create .figsmith-cache inside input source directory"
    );
}

#[test]
fn fresh_checkout_without_figsmith_cache_audits_all_five_linked_panel_plates() {
    let root = repo_root();
    let plates_src = root.join("corpus/templates/plates");
    let fixtures_src = plates_src.join("fixtures");

    let tmp = tempfile::tempdir().expect("tempdir");
    let dst_plates = tmp.path().join("plates");
    let dst_fixtures = dst_plates.join("fixtures");
    fs::create_dir_all(&dst_fixtures).expect("mkdir fixtures");

    // Copy ONLY tracked PNG fixtures and the 5 linked-panel plates — explicitly NO `.figsmith-cache/`.
    for entry in fs::read_dir(&fixtures_src).expect("read fixtures dir") {
        let entry = entry.expect("fixture entry");
        if entry.path().is_file() {
            fs::copy(entry.path(), dst_fixtures.join(entry.file_name())).expect("copy fixture");
        }
    }
    assert!(
        !dst_plates.join(".figsmith-cache").exists(),
        "test workspace must start with zero .figsmith-cache/"
    );

    let five_plates = [
        "plate_nature_1col_crispr_blot.figsmith",
        "plate_nature_2col_tme_multiomics.figsmith",
        "plate_cell_1col_organoid_screen.figsmith",
        "plate_pnas_neuro_circuit.figsmith",
        "plate_elife_host_pathogen.figsmith",
    ];
    for name in five_plates {
        let dst = dst_plates.join(name);
        fs::copy(plates_src.join(name), &dst).expect("copy plate");
        let out = figsmith_bin()
            .args(["audit", dst.to_str().unwrap(), "--json"])
            .output()
            .expect("run figsmith audit");
        assert_eq!(
            out.status.code(),
            Some(0),
            "fresh-checkout audit failed for {name}: stdout={} stderr={}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        let parsed: serde_json::Value =
            serde_json::from_slice(&out.stdout).expect("parse audit json");
        assert_eq!(parsed["status"], "pass", "non-pass status for {name}: {parsed}");
        assert_eq!(
            parsed["errors"].as_array().map(Vec::len),
            Some(0),
            "errors for {name}: {parsed}"
        );
        assert_eq!(
            parsed["warnings"].as_array().map(Vec::len),
            Some(0),
            "warnings for {name}: {parsed}"
        );
    }
    assert!(
        !dst_plates.join(".figsmith-cache").exists(),
        "read-only audit must not mutate fresh checkout with .figsmith-cache/"
    );
}
