pub use roxmltree;

pub mod attribution;
pub mod color_oklab;
pub mod contact_sheet;
pub mod firewall;
pub mod license;
pub mod normalizer;
pub mod osi_canonical;

#[cfg(test)]
mod tests {
    use std::time::Instant;

    use crate::attribution::{format_icons_attribution, format_semantic_attribution, AttributionAsset};
    use crate::color_oklab::{
        contrast_ratio_srgb, parse_css_rgb, rgb_to_oklab, PaletteHarmonizer, Rgb8, StudioTheme,
        DARK_PRESENTATION_STROKE,
    };
    use crate::firewall::{sanitize_and_validate, FirewallConfig, FirewallError};
    use crate::license::{
        check_trademark_firewall, parse_allowed_spdx, validate_source_license_invariants,
        AllowedSpdx, LegalError, TrademarkDenylist,
    };
    use crate::normalizer::{
        detect_preserve_natural_hue, process_icon, render_svg_to_pixmap, IconInputMeta,
        NormalizeOptions,
    };

    fn sample_meta(id: &str, title: &str, category: &str, license: &str) -> IconInputMeta {
        IconInputMeta {
            id: id.into(),
            title: title.into(),
            source: "bioicons".into(),
            source_url: format!("https://example.org/{id}.svg"),
            author: "Test Author".into(),
            raw_license: license.into(),
            collection: None,
            category: category.into(),
            prior_modifications: vec!["Ingested verbatim".into()],
            preserve_semantic_colors: false,
            preserve_natural_hue: None,
        }
    }

    fn extract_attr_colors(svg: &str, attr_name: &str) -> Vec<Rgb8> {
        let doc = roxmltree::Document::parse(svg).expect("valid SVG");
        doc.descendants()
            .filter(|n| n.is_element())
            .filter_map(|n| n.attribute(attr_name).and_then(parse_css_rgb))
            .collect()
    }

    #[test]
    fn rejects_cc_by_sa_nc_nd_and_copyleft_licenses() {
        for bad in [
            "cc-by-sa-4.0",
            "CC-BY-SA-3.0",
            "cc-by-nc-4.0",
            "cc-by-nc-nd-4.0",
            "cc-by-nd-4.0",
            "GPL-3.0",
            "LGPL-2.1",
            "AGPL-3.0",
            "MPL-2.0",
            "Proprietary",
            "Unknown",
        ] {
            assert!(
                matches!(parse_allowed_spdx(bad), Err(LegalError::DisallowedSpdx(_))),
                "expected {bad} to be rejected"
            );
        }
    }

    #[test]
    fn accepts_all_permissive_spdx_tiers_and_flags_cc_by_3() {
        assert_eq!(parse_allowed_spdx("cc-0").unwrap(), AllowedSpdx::Cc0);
        assert!(parse_allowed_spdx("CC0-1.0").unwrap().zero_attribution_eligible());
        assert!(parse_allowed_spdx("US-Gov-PD").unwrap().zero_attribution_eligible());
        assert!(parse_allowed_spdx("PDM-1.0").unwrap().zero_attribution_eligible());

        assert!(!parse_allowed_spdx("MIT").unwrap().zero_attribution_eligible());
        assert!(!parse_allowed_spdx("BSD-3-Clause").unwrap().zero_attribution_eligible());
        assert!(!parse_allowed_spdx("CC-BY-4.0").unwrap().zero_attribution_eligible());
        assert!(!parse_allowed_spdx("CC-BY-4.0").unwrap().requires_strict_cc_by_3_warning());

        let cc3 = parse_allowed_spdx("cc-by-3.0").unwrap();
        assert!(!cc3.zero_attribution_eligible());
        assert!(cc3.requires_strict_cc_by_3_warning());
    }

    #[test]
    fn rejects_niaid_hra_marked_public_domain() {
        let res = validate_source_license_invariants(
            "niaid_bioart",
            Some("Human Reference Atlas"),
            AllowedSpdx::UsGovPd,
        );
        assert!(matches!(res, Err(LegalError::NiaidHraMisclassified)));

        let res_short = validate_source_license_invariants(
            "niaid_bioart",
            Some("Collection 2 (HRA)"),
            AllowedSpdx::Cc0,
        );
        assert!(matches!(res_short, Err(LegalError::NiaidHraMisclassified)));

        assert!(validate_source_license_invariants(
            "niaid_bioart",
            Some("Human Reference Atlas"),
            AllowedSpdx::CcBy4,
        )
        .is_ok());

        assert!(validate_source_license_invariants(
            "niaid_bioart",
            Some("Collection 1"),
            AllowedSpdx::UsGovPd,
        )
        .is_ok());
    }

    #[test]
    fn rejects_trademarked_software_and_biotech_hardware_from_data_table() {
        // Software logos
        assert!(check_trademark_firewall("PyTorch", "PyTorch", "Meta").is_err());
        assert!(check_trademark_firewall("r", "R", "R Foundation").is_err());
        assert!(check_trademark_firewall("docker_whale", "Docker", "Docker").is_err());
        assert!(check_trademark_firewall("nf_core", "nf-core", "Community").is_err());

        // Expanded R-17 biotech hardware trade dress
        for (id, title) in [
            ("illumina_miseq", "MiSeq Sequencer"),
            ("10x_chromium", "10x Chromium Controller"),
            ("pacbio_revio", "PacBio Sequel II"),
            ("ont_minion", "Oxford Nanopore MinION"),
            ("eppendorf_tube", "Eppendorf Pipette"),
            ("bd_facsaria", "BD FACSAria III"),
            ("lsrfortessa", "Fortessa Cytometer"),
            ("cytoflex", "Beckman Coulter CytoFLEX"),
            ("agilent_hplc", "Agilent Bioanalyzer"),
            ("quantstudio", "Thermo QuantStudio 7"),
            ("nanodrop", "NanoDrop 2000"),
            ("zeiss_scope", "Zeiss Confocal"),
            ("leica_sp8", "Leica Microscope"),
            ("nikon_ti", "Nikon Inverted"),
            ("olympus_bx", "Olympus Scope"),
            ("biorad_gel", "Bio-Rad ChemiDoc"),
            ("tecan_spark", "Tecan Plate Reader"),
        ] {
            assert!(
                check_trademark_firewall(id, title, "Community").is_err(),
                "expected trademark denial for {id} / {title}"
            );
        }

        // Clean generic scientific icons must NOT trigger false positives on short exact brands (r, bd, geo)
        assert!(check_trademark_firewall("t_cell", "T Cell", "NIAID").is_ok());
        assert!(check_trademark_firewall("receptor_gpcr", "Membrane Receptor", "Reactome").is_ok());
        assert!(check_trademark_firewall("abdomen_organ", "Abdominal Cavity", "Servier").is_ok());
        assert!(check_trademark_firewall("geometry_grid", "Grid Geometry", "Community").is_ok());
    }

    #[test]
    fn trademark_firewall_avoids_author_name_and_english_word_false_positives() {
        // Illustrators named Julia / Julian and English words like "evident" must NOT be falsely rejected!
        assert!(check_trademark_firewall("mouse_brain", "Mouse Brain", "Julia Martinez").is_ok());
        assert!(check_trademark_firewall("neuron_01", "Pyramidal Neuron", "Julian Smith").is_ok());
        assert!(check_trademark_firewall("mitosis_01", "Evident Spindle Fibers", "Jane Doe").is_ok());

        // Standalone brand names / explicit logos are still strictly denied
        assert!(check_trademark_firewall("julia", "Julia", "Community").is_err());
        assert!(check_trademark_firewall("julia_logo", "Julia Language Logo", "Community").is_err());
        assert!(check_trademark_firewall("evident", "Evident", "Community").is_err());
        assert!(check_trademark_firewall("scope_01", "Evident Scientific Microscope", "Community").is_err());
        // Corporate hardware vendor in author is still caught
        assert!(check_trademark_firewall("seq_01", "Benchtop Sequencer", "Illumina").is_err());
    }

    #[test]
    fn allows_benign_large_svg_above_2000_elements_with_harmless_use() {
        // Benign 2,100-element BioArt/SciDraw SVG with 1 harmless <use href="#dot"/> (expands to 1 node)
        let mut svg = String::from(
            r##"<svg xmlns="http://www.w3.org/2000/svg"><defs><circle id="dot" cx="5" cy="5" r="2"/></defs>"##,
        );
        for i in 0..2_100 {
            svg.push_str(&format!(r##"<rect x="{}" y="0" width="1" height="1"/>"##, i % 100));
        }
        svg.push_str(r##"<use href="#dot"/></svg>"##);

        let res = sanitize_and_validate(&svg, &FirewallConfig::default())
            .expect("benign 2,100-element SVG with 1 harmless <use> must pass");
        assert!(res.element_count > 2_100);
        assert_eq!(res.expanded_use_nodes, 1);
    }

    #[test]
    fn loads_custom_trademark_denylist_toml_and_resolves_hidden_synonyms() {
        let table = TrademarkDenylist::default_table();
        assert_eq!(table.version, "1.0");

        let syn_10x = table.resolve_hidden_synonyms("10x Chromium");
        assert!(syn_10x.contains(&"droplet_microfluidics".to_string()));
        assert!(syn_10x.contains(&"microfluidic_chip".to_string()));

        let syn_miseq = table.resolve_hidden_synonyms("Illumina MiSeq");
        assert!(syn_miseq.contains(&"benchtop_sequencer".to_string()));
        assert!(syn_miseq.contains(&"dna_sequencer".to_string()));

        // Short token "r" should match standalone "R" but NOT "RNA polymerase"
        assert!(table
            .resolve_hidden_synonyms("R script")
            .contains(&"statistical_analysis".to_string()));
        assert!(table.resolve_hidden_synonyms("RNA polymerase").is_empty());

        // Reverse lookup for pack indexer
        let cyto_aliases = table.synonyms_for_generic_tag("flow_cytometer");
        assert!(cyto_aliases.contains(&"facsaria".to_string()));
        assert!(cyto_aliases.contains(&"fortessa".to_string()));
        assert!(cyto_aliases.contains(&"cytoflex".to_string()));

        // Custom TOML loader round-trip
        let custom_toml = r#"
[meta]
version = "1.1-custom"

[denylist]
exact_brands = ["acme"]
software_logos = ["mega-ml"]
hardware_trade_dress = ["hyper-seq"]

[search_synonyms]
"hyper-seq" = ["dna_sequencer"]
"#;
        let custom = TrademarkDenylist::from_toml_str(custom_toml).expect("valid custom TOML");
        assert_eq!(custom.version, "1.1-custom");
        assert!(custom.check("acme", "Acme", "Author").is_err());
        assert!(custom.check("my_hyper_seq", "Hyper Seq", "Author").is_err());
        assert_eq!(
            custom.resolve_hidden_synonyms("Hyper-Seq"),
            vec!["dna_sequencer".to_string()]
        );
    }

    #[test]
    fn blocks_svg_use_billion_laughs_bomb_under_1ms() {
        // Pure-SVG exponential <use> bomb (zero DOCTYPE, XML depth=2, expands to 2^30 nodes!)
        let mut bomb = String::from(r##"<svg xmlns="http://www.w3.org/2000/svg"><defs>"##);
        bomb.push_str(r##"<g id="g0"><circle cx="10" cy="10" r="5"/></g>"##);
        for i in 1..=30 {
            let prev = i - 1;
            bomb.push_str(&format!(
                r##"<g id="g{i}"><use href="#g{prev}"/><use href="#g{prev}"/></g>"##
            ));
        }
        bomb.push_str(r##"</defs><use href="#g30"/></svg>"##);

        let t0 = Instant::now();
        let res = sanitize_and_validate(&bomb, &FirewallConfig::default());
        let elapsed = t0.elapsed();

        assert!(matches!(res, Err(FirewallError::UseExpansionBomb(_))));
        let budget_us: u128 = if cfg!(debug_assertions) {
            50_000
        } else {
            5_000
        };
        assert!(
            elapsed.as_micros() < budget_us,
            "<use> bomb rejection must take <{}us (took {}us)",
            budget_us,
            elapsed.as_micros()
        );
    }

    #[test]
    fn blocks_cyclic_and_wide_shallow_svg_use_bombs() {
        let cycle = r##"<svg xmlns="http://www.w3.org/2000/svg"><defs>
            <g id="a"><use href="#b"/></g>
            <g id="b"><use href="#a"/></g>
        </defs><use href="#a"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(cycle, &FirewallConfig::default()),
            Err(FirewallError::UseExpansionBomb(_))
        ));

        // Depth = 2 (within max_use_depth=4), but 10 * 25 * 10 = 2,500 > 2,000 expanded nodes!
        let mut wide = String::from(r##"<svg xmlns="http://www.w3.org/2000/svg"><defs><g id="leaf">"##);
        for _ in 0..10 {
            wide.push_str(r##"<circle r="1"/>"##);
        }
        wide.push_str(r##"</g><g id="mid">"##);
        for _ in 0..25 {
            wide.push_str(r##"<use href="#leaf"/>"##);
        }
        wide.push_str(r##"</g></defs>"##);
        for _ in 0..10 {
            wide.push_str(r##"<use href="#mid"/>"##);
        }
        wide.push_str("</svg>");
        assert!(matches!(
            sanitize_and_validate(&wide, &FirewallConfig::default()),
            Err(FirewallError::UseExpansionBomb(_))
        ));
    }

    #[test]
    fn blocks_owasp_xss_css_comment_and_escape_obfuscation() {
        let payloads = [
            // CSS comment obfuscation
            r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="j/**/avascript:alert(1)"><rect width="10" height="10"/></a></svg>"##,
            // CSS hex-escape obfuscation
            r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="j\61vascript:alert(1)"><rect width="10" height="10"/></a></svg>"##,
            // XML numeric character reference obfuscation
            r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="&#x6a;avascript:alert(1)"><rect width="10" height="10"/></a></svg>"##,
            // Event handler
            r##"<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><rect width="10" height="10"/></svg>"##,
            // Active nested SVG data URI (base64 and XML-escaped)
            r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="data:image/svg+xml;base64,PHN2ZyBvbmxvYWQ9YWxlcnQoMSk+PC9zdmc+"><rect width="10" height="10"/></a></svg>"##,
            r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="data:text/html,&lt;script&gt;alert(1)&lt;/script&gt;"><rect width="10" height="10"/></a></svg>"##,
        ];
        for p in payloads {
            assert!(
                matches!(
                    sanitize_and_validate(p, &FirewallConfig::default()),
                    Err(FirewallError::UnsafeUriOrHandler { .. })
                ),
                "expected XSS payload to be blocked: {p}"
            );
        }

        // Forbidden active elements
        for tag_payload in [
            r##"<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>"##,
            r##"<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><div/></foreignObject></svg>"##,
            r##"<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"><animate attributeName="x" to="5"/></rect></svg>"##,
        ] {
            assert!(matches!(
                sanitize_and_validate(tag_payload, &FirewallConfig::default()),
                Err(FirewallError::ForbiddenElement(_))
            ));
        }
    }

    #[test]
    fn blocks_external_url_in_multi_url_style_and_style_block_ssrf() {
        // Second url(...) in style must NOT slip past a safe first url(#grad)
        let multi_url = r##"<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill:url(#grad); filter:url(https://evil.example/leak.svg#f)" width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(multi_url, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // @import inside <style>
        let style_import = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>@import url("https://evil.example/x.css");</style><rect width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(style_import, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // Comment-obfuscated javascript: inside <style>
        let style_js = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>.x { background: url(j/**/avascript:alert(1)); }</style><rect class="x" width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(style_js, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // SEC-06: CSS comment delimiter inside quoted string MUST NOT swallow trailing url(...)
        let css_string_smuggle = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>.x { --a: "/*"; background: url(https://evil.example/leak.png); --b: "*/"; }</style><rect class="x" width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(css_string_smuggle, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // SEC-06: Unclosed CSS comment fails closed
        let css_unclosed = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>.x { fill: red; /* unclosed</style><rect class="x" width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(css_unclosed, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // SEC-07: Dual xlink:href + href on <use> rejected
        let dual_use = r##"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"><defs><circle id="a" r="2"/><circle id="b" r="2"/></defs><use href="#a" xlink:href="#b"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(dual_use, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // SEC-08: Relative href on <use>, active data:application/xhtml+xml, and <feImage> raster blocked
        let rel_use = r##"<svg xmlns="http://www.w3.org/2000/svg"><use href="other.svg#id"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(rel_use, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let xhtml_data = r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="data:application/xhtml+xml;base64,PGh0bWwvPg=="><rect width="5" height="5"/></a></svg>"##;
        assert!(matches!(
            sanitize_and_validate(xhtml_data, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let fe_image_raster = r##"<svg xmlns="http://www.w3.org/2000/svg"><defs><filter id="f"><feImage href="data:image/png;base64,iVBORw0KGgo="/></filter></defs><rect width="5" height="5"/></svg>"##;
        let allow_raster = FirewallConfig {
            allow_embedded_raster: true,
            ..Default::default()
        };
        assert!(matches!(
            sanitize_and_validate(fe_image_raster, &allow_raster),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // SEC-12: Multiple <!DOCTYPE declarations rejected
        let multi_doctype = r##"<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg xmlns="http://www.w3.org/2000/svg"><rect width="5" height="5"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(multi_doctype, &FirewallConfig::default()),
            Err(FirewallError::DtdDisallowed)
        ));

        // Loop 2 #53 #1: XML-comment splitting inside <style> and element children inside <style>
        let split_style_url = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>.x { background: ur<!-- -->l(https://evil.example/x.png); }</style><rect width="5" height="5"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(split_style_url, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let split_style_import = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>@im<!-- -->port "https://evil.example/x.css";</style><rect width="5" height="5"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(split_style_import, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let style_child_el = r##"<svg xmlns="http://www.w3.org/2000/svg"><style><rect/></style><rect width="5" height="5"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(style_child_el, &FirewallConfig::default()),
            Err(FirewallError::ForbiddenElement(_))
        ));

        // Loop 2 #53 #2: Namespaced x:id is dropped (never promoted to unprefixed id), duplicate id rejected
        let ns_id_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="http://example.invalid/x"><defs><g x:id="g30"><circle r="2"/></g></defs><use href="#g30"/></svg>"##;
        let ns_clean = sanitize_and_validate(ns_id_svg, &FirewallConfig::default()).unwrap();
        assert!(
            !ns_clean.clean_xml.contains("id=\"g30\""),
            "unknown namespace attribute x:id must NOT be promoted to unprefixed id: {}",
            ns_clean.clean_xml
        );
        let dup_id_bomb = r##"<svg xmlns="http://www.w3.org/2000/svg"><defs><g id="g30"><circle r="1"/><g id="g30"/></g></defs><use href="#g30"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(dup_id_bomb, &FirewallConfig::default()),
            Err(FirewallError::XmlParse(_))
        ));

        // Loop 2 #53 #3: CSS newline string desync, unclosed CSS quote, and image-set() blocked
        let css_nl_desync = "<svg xmlns=\"http://www.w3.org/2000/svg\"><style>.x { --a: \"x\n\"/*; background: url(https://evil.example/leak); --b: \"*/\"; }</style><rect width=\"5\" height=\"5\"/></svg>";
        assert!(matches!(
            sanitize_and_validate(css_nl_desync, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let css_unclosed_quote = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>.x { --a: "unclosed }</style><rect width="5" height="5"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(css_unclosed_quote, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let css_image_set = r##"<svg xmlns="http://www.w3.org/2000/svg"><style>.x { background-image: image-set("https://evil.example/a.png" 1x); }</style><rect width="5" height="5"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(css_image_set, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // Loop 2 #53 #4: UTF-8 BOM + multi-byte chars never panic; unclosed <metadata> fails closed in O(N)
        let bom_svg = "\u{FEFF}<svg xmlns=\"http://www.w3.org/2000/svg\"><rect width=\"5\" height=\"5\"/></svg>";
        assert!(sanitize_and_validate(bom_svg, &FirewallConfig::default()).is_ok());
        let unclosed_meta = format!(
            "{}<svg xmlns=\"http://www.w3.org/2000/svg\"/>",
            "<metadata>".repeat(1000)
        );
        assert!(matches!(
            sanitize_and_validate(&unclosed_meta, &FirewallConfig::default()),
            Err(FirewallError::XmlParse(_))
        ));

        // Loop 2 #53 #9: Raw href smuggling (`/*x*/#y`, `\23 /path`) rejected
        let raw_href_comment = r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="/*x*/#y"><rect width="5" height="5"/></a></svg>"##;
        assert!(matches!(
            sanitize_and_validate(raw_href_comment, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));
        let raw_href_hex = r##"<svg xmlns="http://www.w3.org/2000/svg"><a href="\23 /evil"><rect width="5" height="5"/></a></svg>"##;
        assert!(matches!(
            sanitize_and_validate(raw_href_hex, &FirewallConfig::default()),
            Err(FirewallError::UnsafeUriOrHandler { .. })
        ));

        // Safe internal url(#grad) inside <style> is allowed
        let safe_style = r##"<svg xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="g"><stop offset="0%" stop-color="#ff0000"/></linearGradient></defs><style>.ok { fill: url(#g); }</style><rect class="ok" width="10" height="10"/></svg>"##;
        assert!(sanitize_and_validate(safe_style, &FirewallConfig::default()).is_ok());
    }

    #[test]
    fn blocks_embedded_raster_and_xxe_while_allowing_bare_w3c_doctype() {
        let raster = r##"<svg xmlns="http://www.w3.org/2000/svg"><image href="data:image/png;base64,iVBORw0KGgo=" width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(raster, &FirewallConfig::default()),
            Err(FirewallError::EmbeddedRasterDisallowed(_))
        ));

        let xxe = r##"<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(xxe, &FirewallConfig::default()),
            Err(FirewallError::DtdDisallowed)
        ));

        let bad_doctype_lower = r##"<!doctype html><svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>"##;
        assert!(matches!(
            sanitize_and_validate(bad_doctype_lower, &FirewallConfig::default()),
            Err(FirewallError::DtdDisallowed)
        ));

        let w3c_doctype = r##"<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>"##;
        assert!(sanitize_and_validate(w3c_doctype, &FirewallConfig::default()).is_ok());
    }

    #[test]
    fn enforces_xml_depth_and_element_count_limits() {
        let mut deep = String::from(r##"<svg xmlns="http://www.w3.org/2000/svg">"##);
        for _ in 0..70 {
            deep.push_str("<g>");
        }
        deep.push_str(r##"<rect width="1" height="1"/>"##);
        for _ in 0..70 {
            deep.push_str("</g>");
        }
        deep.push_str("</svg>");
        assert!(matches!(
            sanitize_and_validate(&deep, &FirewallConfig::default()),
            Err(FirewallError::DepthExceeded(64))
        ));

        let cfg = FirewallConfig {
            max_elements: 10,
            ..Default::default()
        };
        let mut many = String::from(r##"<svg xmlns="http://www.w3.org/2000/svg">"##);
        for _ in 0..15 {
            many.push_str(r##"<rect width="1" height="1"/>"##);
        }
        many.push_str("</svg>");
        assert!(matches!(
            sanitize_and_validate(&many, &cfg),
            Err(FirewallError::NodeCountExceeded(10))
        ));
    }

    #[test]
    fn normalizes_sloppy_viewbox_ns0_prefix_metadata_and_hairline_stroke() {
        let sloppy_svg = r##"<ns0:svg xmlns:ns0="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000">
            <metadata><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">HUGE_ADOBE_BLOAT</rdf:RDF></metadata>
            <ns0:circle cx="700" cy="700" r="150" fill="#ff0022" stroke="#000000" stroke-width="0.5"/>
        </ns0:svg>"##;

        let meta = sample_meta("test_cell", "Red Blood Cell", "Blood_Immunology", "cc-by-4.0");
        let opts = NormalizeOptions {
            theme: StudioTheme::FigSmithEditorial,
            ..Default::default()
        };

        let out = process_icon(sloppy_svg, &meta, &opts).expect("normalization succeeds");
        assert_eq!(out.viewbox_width, 128.0);
        assert_eq!(out.viewbox_height, 128.0);
        assert!(out.qa.silhouette_iou >= 0.95);
        assert!(out.qa.stroke_min_after_px.unwrap() >= 1.0);
        assert_eq!(out.modifications_history.len(), 2);
        assert!(!out.normalized_svg.contains("HUGE_ADOBE_BLOAT"));
    }

    #[test]
    fn preserves_elongated_aspect_ratio_up_to_256_major_axis() {
        let syringe_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 80">
            <rect x="10" y="20" width="360" height="40" rx="6" fill="#4488cc" stroke="#111111" stroke-width="2"/>
        </svg>"##;
        let meta = sample_meta("syringe_01", "Syringe", "Labware", "cc0-1.0");
        let out = process_icon(syringe_svg, &meta, &NormalizeOptions::default()).unwrap();
        assert_eq!(out.viewbox_width, 256.0);
        assert_eq!(out.viewbox_height, 128.0);
        assert!(out.anchor_ports.iter().any(|p| p.name == "east" && p.x > 200.0));
    }

    #[test]
    fn locks_gradient_stops_to_single_oklab_cluster_without_rainbow_banding() {
        // Icon has a blue nucleus AND a red-orange shaded cell body gradient (2 distinct clusters).
        // Under Okabe-Ito, ALL chromatic stops inside the gradient MUST lock onto ONE cluster hue!
        let shaded_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <defs>
                <linearGradient id="bodyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#ff9977"/>
                    <stop offset="50%" stop-color="#e04030"/>
                    <stop offset="100%" stop-color="#881810"/>
                </linearGradient>
            </defs>
            <circle cx="64" cy="64" r="50" fill="url(#bodyGrad)" stroke="#222222" stroke-width="2"/>
            <circle cx="64" cy="64" r="18" fill="#2255cc"/>
        </svg>"##;

        let meta = sample_meta("shaded_cell", "Macrophage", "Immunology", "cc-by-4.0");
        let opts = NormalizeOptions {
            theme: StudioTheme::OkabeItoCvd,
            ..Default::default()
        };
        let out = process_icon(shaded_svg, &meta, &opts).expect("shaded icon normalizes");
        let stop_colors = extract_attr_colors(&out.normalized_svg, "stop-color");
        assert_eq!(stop_colors.len(), 3);

        // Verify all 3 gradient stops share virtually identical hue angle (zero rainbow jump!)
        let hues: Vec<f64> = stop_colors
            .iter()
            .map(|&c| rgb_to_oklab(c).hue_rad())
            .collect();
        for w in hues.windows(2) {
            let mut dh = (w[0] - w[1]).abs();
            if dh > std::f64::consts::PI {
                dh = std::f64::consts::TAU - dh;
            }
            assert!(
                dh < 0.25,
                "gradient stops jumped hues ({dh:.3} rad): {stop_colors:?}"
            );
        }
    }

    #[test]
    fn auto_detects_preserve_natural_hue_for_animals_plants_and_skin_anatomy() {
        let horse_meta = sample_meta("horse_01", "Horse", "Animals", "cc0-1.0");
        assert!(detect_preserve_natural_hue(&horse_meta, &[Rgb8::new(0x8B, 0x5A, 0x2B)]));

        let sunflower_meta = sample_meta("sunflower_01", "Sunflower", "Plants", "cc0-1.0");
        assert!(detect_preserve_natural_hue(&sunflower_meta, &[Rgb8::new(0xFF, 0xD7, 0x00)]));

        // Skin-tone palette inside an Anatomy category auto-detects even without "hand"/"face" in title
        let anatomy_skin = sample_meta("epidermal_cross", "Tissue Layer", "Anatomy", "cc-by-4.0");
        assert!(detect_preserve_natural_hue(
            &anatomy_skin,
            &[Rgb8::new(0xE8, 0xB8, 0x98), Rgb8::new(0xC6, 0x86, 0x42)]
        ));

        // Word-boundary safety: "laboratory" contains "rat", "catalase" contains "cat",
        // "pharma" contains "arm" — NONE should falsely trigger natural-hue preservation!
        let lab_meta = sample_meta("catalase_01", "Catalase Enzyme", "Laboratory_Pharma", "cc0-1.0");
        assert!(!detect_preserve_natural_hue(&lab_meta, &[Rgb8::new(0x40, 0x80, 0xD0)]));

        // Explicit override in IconInputMeta takes precedence in both directions
        let mut forced_off = horse_meta.clone();
        forced_off.preserve_natural_hue = Some(false);
        assert!(!detect_preserve_natural_hue(&forced_off, &[Rgb8::new(0x8B, 0x5A, 0x2B)]));

        let mut forced_on = lab_meta.clone();
        forced_on.preserve_natural_hue = Some(true);
        assert!(detect_preserve_natural_hue(&forced_on, &[Rgb8::new(0x40, 0x80, 0xD0)]));
    }

    #[test]
    fn preserve_natural_hue_prevents_okabe_ito_turning_horse_or_sunflower_blue_and_supports_override() {
        let horse_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <rect x="20" y="30" width="88" height="60" rx="14" fill="#8B5A2B" stroke="#000000" stroke-width="2"/>
            <circle cx="96" cy="40" r="14" fill="#6E4420" stroke="#000000" stroke-width="2"/>
        </svg>"##;

        // 1) Auto-detected Animal in Okabe-Ito MUST stay warm brown (R > G > B), NOT Okabe-Ito Blue!
        let horse_meta = sample_meta("scidraw_horse", "Horse", "Animals", "cc-by-4.0");
        let okabe_opts = NormalizeOptions {
            theme: StudioTheme::OkabeItoCvd,
            ..Default::default()
        };
        let horse_okabe = process_icon(horse_svg, &horse_meta, &okabe_opts).unwrap();
        assert!(horse_okabe.preserve_natural_hue);
        let fills = extract_attr_colors(&horse_okabe.normalized_svg, "fill");
        assert!(!fills.is_empty());
        for c in &fills {
            assert!(
                c.r > c.g && c.g > c.b,
                "horse in Okabe-Ito turned non-brown: {c:?}"
            );
        }

        // 2) Sunflower in Okabe-Ito keeps yellow petals & green stem!
        let sunflower_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <rect x="58" y="64" width="12" height="52" fill="#2E8B57" stroke="#111111" stroke-width="2"/>
            <circle cx="64" cy="44" r="30" fill="#F5C518" stroke="#111111" stroke-width="2"/>
        </svg>"##;
        let flower_meta = sample_meta("sunflower", "Sunflower", "Plants", "cc0-1.0");
        let flower_okabe = process_icon(sunflower_svg, &flower_meta, &okabe_opts).unwrap();
        assert!(flower_okabe.preserve_natural_hue);
        let flower_fills = extract_attr_colors(&flower_okabe.normalized_svg, "fill");
        assert!(
            flower_fills.iter().any(|c| c.r > 180 && c.g > 140 && c.b < 110),
            "sunflower lost golden yellow petals: {flower_fills:?}"
        );
        assert!(
            flower_fills.iter().any(|c| c.g > c.r && c.g > c.b),
            "sunflower lost green stem: {flower_fills:?}"
        );

        // 3) FigSmithEditorial still gently harmonizes gamut & dark ink stroke on horse
        let ed_opts = NormalizeOptions {
            theme: StudioTheme::FigSmithEditorial,
            ..Default::default()
        };
        let horse_ed = process_icon(horse_svg, &horse_meta, &ed_opts).unwrap();
        let ed_fills = extract_attr_colors(&horse_ed.normalized_svg, "fill");
        assert!(ed_fills.iter().all(|c| c.r > c.g && c.g > c.b));
        let ed_strokes = extract_attr_colors(&horse_ed.normalized_svg, "stroke");
        assert!(
            ed_strokes.iter().all(|c| *c != Rgb8::new(0, 0, 0)),
            "editorial stroke should be harmonized from pure #000000 to studio slate: {ed_strokes:?}"
        );

        // 4) Explicit override `preserve_natural_hue: Some(false)` allows Okabe-Ito to remap horse to Blue
        let mut override_off = horse_meta.clone();
        override_off.preserve_natural_hue = Some(false);
        let horse_blue = process_icon(horse_svg, &override_off, &okabe_opts).unwrap();
        assert!(!horse_blue.preserve_natural_hue);
        let blue_fills = extract_attr_colors(&horse_blue.normalized_svg, "fill");
        assert!(
            blue_fills.iter().any(|c| c.b > c.r),
            "override=Some(false) should allow Okabe-Ito blue remapping: {blue_fills:?}"
        );
    }

    #[test]
    fn lifts_faint_pale_strokes_on_light_backdrop_for_scidraw_pyramidal_neuron() {
        // SciDraw pyramidal neuron with faint light-gray dendrites (#d0d0d0 & #dcdcdc) on #FFFFFF
        let neuron_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <path d="M64 12 L64 70 L30 112 M64 70 L98 112 M64 36 L34 22 M64 36 L94 22"
                  fill="none" stroke="#d4d4d4" stroke-width="1.2"/>
            <polygon points="64,54 50,80 78,80" fill="none" stroke="#c8c8c8" stroke-width="1.2"/>
        </svg>"##;

        let meta = sample_meta(
            "scidraw_pyramidal_neuron",
            "Pyramidal Neuron",
            "Neuroscience",
            "cc-by-4.0",
        );
        let out = process_icon(neuron_svg, &meta, &NormalizeOptions::default()).unwrap();
        let strokes = extract_attr_colors(&out.normalized_svg, "stroke");
        assert!(!strokes.is_empty());

        let white = Rgb8::new(255, 255, 255);
        for s in &strokes {
            let ratio = contrast_ratio_srgb(*s, white);
            assert!(
                ratio >= 4.0,
                "faint neuron stroke {s:?} was not lifted enough on #FFFFFF (contrast={ratio:.2}:1)"
            );
        }

        // Meanwhile, an intentional pure-white specular highlight stroke on a filled icon stays white!
        let harm = PaletteHarmonizer::fit_with_options(
            &[Rgb8::new(0x40, 0x80, 0xD0)],
            3,
            StudioTheme::FigSmithEditorial,
            false,
            false,
        );
        let (white_kept, _) = harm.remap(Rgb8::new(255, 255, 255), true, 1.0);
        assert_eq!(white_kept, Rgb8::new(255, 255, 255));
    }

    #[test]
    fn dark_presentation_inverts_monochrome_233044_silhouette_to_e2e8f0_cleanly() {
        let silhouette_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <path d="M24 96 C24 44 104 44 104 96 Z" fill="#233044" stroke="#233044" stroke-width="2"/>
        </svg>"##;
        let meta = sample_meta("mono_cell", "Silhouetted Cell", "Microbiology", "cc0-1.0");
        let opts = NormalizeOptions {
            theme: StudioTheme::DarkPresentation,
            ..Default::default()
        };
        let out = process_icon(silhouette_svg, &meta, &opts).unwrap();
        assert!(!out.qa.kill_switch_triggered);
        assert!(out.qa.dark_ink_fraction > 0.10);

        let fills = extract_attr_colors(&out.normalized_svg, "fill");
        let strokes = extract_attr_colors(&out.normalized_svg, "stroke");
        assert!(
            fills.iter().all(|c| *c == DARK_PRESENTATION_STROKE),
            "expected #233044 monochrome fill to invert cleanly to #E2E8F0, got {fills:?}"
        );
        assert!(
            strokes.iter().all(|c| *c == DARK_PRESENTATION_STROKE),
            "expected #233044 monochrome stroke to invert cleanly to #E2E8F0, got {strokes:?}"
        );
    }

    #[test]
    fn dark_presentation_preserves_monochrome_white_cutout_and_lifts_chromatic_icons() {
        // Monochrome silhouette with interior white eye cutout
        let mono_with_eye = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <circle cx="64" cy="64" r="46" fill="#233044"/>
            <circle cx="52" cy="52" r="8" fill="#ffffff"/>
        </svg>"##;
        let meta = sample_meta("mono_organ", "Silhouette Organ", "Icons", "cc0-1.0");
        let opts = NormalizeOptions {
            theme: StudioTheme::DarkPresentation,
            ..Default::default()
        };
        let out = process_icon(mono_with_eye, &meta, &opts).unwrap();
        let fills = extract_attr_colors(&out.normalized_svg, "fill");
        assert!(fills.contains(&DARK_PRESENTATION_STROKE));
        assert!(
            fills.iter().any(|c| rgb_to_oklab(*c).l < 0.35),
            "interior white cutout should invert to dark slate on inverted monochrome silhouette: {fills:?}"
        );

        // Chromatic icon on DarkPresentation lifts dark outlines to light ink & keeps visible contrast on #111827
        let color_cell = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <circle cx="64" cy="64" r="44" fill="#224488" stroke="#111111" stroke-width="2"/>
        </svg>"##;
        let out_c = process_icon(color_cell, &meta, &opts).unwrap();
        let dark_bg = Rgb8::new(0x11, 0x18, 0x27);
        for s in extract_attr_colors(&out_c.normalized_svg, "stroke") {
            assert!(
                contrast_ratio_srgb(s, dark_bg) >= 8.0,
                "dark-slide outline must have high contrast on #111827: {s:?}"
            );
        }
    }

    #[test]
    fn raycasts_cardinal_anchor_ports_onto_actual_opaque_pixels_for_concave_antibody() {
        // Concave Y-shaped antibody: top-center (64, 10) is EMPTY AIR between the two Fab arms;
        // the stem starts at y=60, so a true downward raycast along x=64 hits the opaque V-junction (~y=60)!
        let antibody_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <path d="M56 62 L56 118 L72 118 L72 62 L106 16 L92 8 L64 46 L36 8 L22 16 Z"
                  fill="#4477cc" stroke="#233044" stroke-width="2"/>
        </svg>"##;
        let meta = sample_meta("igg_antibody", "IgG Antibody", "Immunology", "us-gov-pd");
        let out = process_icon(antibody_svg, &meta, &NormalizeOptions::default()).unwrap();

        let pixmap = render_svg_to_pixmap(&out.normalized_svg, 128, 128, None).unwrap();
        assert_eq!(out.anchor_ports.len(), 4);

        let north = out.anchor_ports.iter().find(|p| p.name == "north").unwrap();
        // North raycast MUST descend past the empty gap between arms onto the opaque V-cleft (y > 30)!
        assert!(
            north.y > 30.0,
            "north port should raycast into opaque antibody V-cleft, not float at bbox min_y: {north:?}"
        );

        // Verify EVERY single port lands on an actual opaque rendered pixel (alpha >= 26)
        for p in &out.anchor_ports {
            let px = (p.x.floor() as u32).min(127);
            let py = (p.y.floor() as u32).min(127);
            let alpha = pixmap.data()[((py * 128 + px) * 4 + 3) as usize];
            assert!(
                alpha >= 26,
                "anchor port {p:?} landed on transparent pixel (alpha={alpha})"
            );
        }
    }

    #[test]
    fn raycasts_transmembrane_ports_onto_opaque_pixels_for_ion_channel() {
        // Hollow two-helix ion channel: center column x=64 is an open pore!
        // Raycasting must emit extracellular, membrane_mid, intracellular AND snap ALL to opaque helix pixels.
        let channel_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
            <rect x="28" y="10" width="24" height="108" rx="8" fill="#47a3b8" stroke="#233044" stroke-width="2"/>
            <rect x="76" y="10" width="24" height="108" rx="8" fill="#47a3b8" stroke="#233044" stroke-width="2"/>
        </svg>"##;
        let meta = sample_meta(
            "potassium_channel",
            "Potassium Ion Channel",
            "Membrane_Receptors",
            "cc-by-4.0",
        );
        let out = process_icon(channel_svg, &meta, &NormalizeOptions::default()).unwrap();

        let names: Vec<&str> = out.anchor_ports.iter().map(|p| p.name.as_str()).collect();
        for required in [
            "north",
            "south",
            "west",
            "east",
            "extracellular",
            "membrane_mid",
            "intracellular",
        ] {
            assert!(
                names.contains(&required),
                "missing transmembrane/cardinal port '{required}' in {names:?}"
            );
        }

        let extra = out.anchor_ports.iter().find(|p| p.name == "extracellular").unwrap();
        let mid = out.anchor_ports.iter().find(|p| p.name == "membrane_mid").unwrap();
        let intra = out.anchor_ports.iter().find(|p| p.name == "intracellular").unwrap();
        assert!(extra.y < mid.y && mid.y < intra.y);

        let rw = out.viewbox_width.round() as u32;
        let rh = out.viewbox_height.round() as u32;
        let pixmap = render_svg_to_pixmap(&out.normalized_svg, rw, rh, None).unwrap();
        for p in &out.anchor_ports {
            let px = (p.x.floor() as u32).min(rw - 1);
            let py = (p.y.floor() as u32).min(rh - 1);
            let alpha = pixmap.data()[((py * rw + px) * 4 + 3) as usize];
            assert!(
                alpha >= 26,
                "transmembrane port {p:?} landed on transparent pore pixel (alpha={alpha})"
            );
        }
    }

    #[test]
    fn appends_cc_by_4_modifications_history_without_overwriting_prior_chain() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="24" fill="#5b8cd6"/></svg>"##;
        let mut meta = sample_meta("reactome_atp", "ATP", "Metabolism", "CC-BY-4.0");
        meta.source = "reactome".into();
        meta.prior_modifications = vec![
            "Created by Reactome curators".into(),
            "Bioicons v2024: converted Adobe Illustrator export to SVG".into(),
        ];

        let out = process_icon(svg, &meta, &NormalizeOptions::default()).unwrap();
        assert_eq!(out.modifications_history.len(), 3);
        assert_eq!(out.modifications_history[0], "Created by Reactome curators");
        assert_eq!(
            out.modifications_history[1],
            "Bioicons v2024: converted Adobe Illustrator export to SVG"
        );
        assert!(out.modifications_history[2].starts_with("FigSmith v1.0:"));
    }

    #[test]
    fn semantic_attribution_deduplicates_credits_and_emits_non_dismissible_cc_by_3_warning() {
        let servier_1 = AttributionAsset {
            id: "servier_heart".into(),
            title: "Heart".into(),
            source: "bioicons_servier".into(),
            source_url: "https://bioicons.com/servier/heart.svg".into(),
            author: "Servier".into(),
            spdx: AllowedSpdx::CcBy3,
            modifications_history: vec!["FigSmith v1.0: normalized".into()],
        };
        // Duplicate instance of same Servier heart + second Servier liver -> should deduplicate into 1 entry!
        let servier_2 = AttributionAsset {
            id: "servier_liver".into(),
            title: "Liver".into(),
            source: "bioicons_servier".into(),
            source_url: "https://bioicons.com/servier/liver.svg".into(),
            author: "Servier".into(),
            spdx: AllowedSpdx::CcBy3,
            modifications_history: vec!["FigSmith v1.0: normalized".into()],
        };
        let reactome_1 = AttributionAsset {
            id: "reactome_kinase".into(),
            title: "Protein Kinase".into(),
            source: "reactome".into(),
            source_url: "https://reactome.org/icon-lib/kinase.svg".into(),
            author: "Reactome Team".into(),
            spdx: AllowedSpdx::CcBy4,
            modifications_history: vec![
                "Upstream Reactome v99".into(),
                "FigSmith v1.0: harmonized palette".into(),
            ],
        };
        let niaid_pd = AttributionAsset {
            id: "bioart_tcell".into(),
            title: "T Cell".into(),
            source: "niaid_bioart".into(),
            source_url: "https://bioart.niaid.nih.gov/bioart/10".into(),
            author: "NIAID".into(),
            spdx: AllowedSpdx::UsGovPd,
            modifications_history: vec!["FigSmith v1.0: normalized".into()],
        };

        let report = format_semantic_attribution(&[
            servier_1.clone(),
            servier_1, // repeated instance!
            servier_2,
            reactome_1,
            niaid_pd,
        ]);

        assert_eq!(report.total_instances, 5);
        assert_eq!(report.unique_assets, 4);
        assert!(!report.zero_attribution_only);
        assert!(report.requires_attribution);
        assert!(report.has_cc_by_3_warning);
        assert_eq!(report.cc_by_3_non_dismissible_warnings.len(), 1);
        assert!(report.cc_by_3_non_dismissible_warnings[0].non_dismissible);
        assert_eq!(report.cc_by_3_non_dismissible_warnings[0].asset_ids.len(), 2);

        // Entries sorted with CC-BY-3.0 first, deduplicated to 3 groups (Servier, Reactome, NIAID)
        assert_eq!(report.entries.len(), 3);
        assert_eq!(report.entries[0].spdx, AllowedSpdx::CcBy3);
        assert_eq!(report.entries[0].instance_count, 3);
        assert_eq!(report.entries[0].unique_asset_ids.len(), 2);

        // Figure legend contains mandatory CC-BY-3.0 & CC-BY-4.0 credits, NOT zero-attribution PD
        assert!(report.figure_legend_text.contains("CC BY 3.0"));
        assert!(report.figure_legend_text.contains("CC BY 4.0"));
        assert!(!report.figure_legend_text.contains("NIAID"));

        // Methods text includes modification chain and optional PD acknowledgment
        assert!(report.methods_text.contains("Upstream Reactome v99"));
        assert!(report.methods_text.contains("NIH NIAID BioArt"));
        assert!(report.xmp_dc_rights.contains("CC-BY-3.0"));
    }

    #[test]
    fn semantic_attribution_zero_attribution_tier_produces_clean_empty_legend() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="24" fill="#5eb386"/></svg>"##;
        let mut meta_pd = sample_meta("bioart_01", "T Cell", "Immunology", "US-Gov-PD");
        meta_pd.source = "niaid_bioart".into();
        let mut meta_cc0 = sample_meta("health_01", "Stethoscope", "Clinical", "CC0-1.0");
        meta_cc0.source = "healthicons".into();

        let i1 = process_icon(svg, &meta_pd, &NormalizeOptions::default()).unwrap();
        let i2 = process_icon(svg, &meta_cc0, &NormalizeOptions::default()).unwrap();

        let report = format_icons_attribution(&[i1, i2]);
        assert!(report.zero_attribution_only);
        assert!(!report.requires_attribution);
        assert!(!report.has_cc_by_3_warning);
        assert!(report.cc_by_3_non_dismissible_warnings.is_empty());
        assert!(report.figure_legend_text.is_empty());
        assert!(report.methods_text.contains("zero-attribution public-domain"));
    }

    #[test]
    fn icon_input_meta_serde_backwards_compatible_without_preserve_natural_hue() {
        let legacy_json = r#"{
            "id": "legacy_01",
            "title": "Horse",
            "source": "scidraw",
            "source_url": "https://scidraw.io/drawing/1",
            "author": "SciDraw Author",
            "raw_license": "cc-by-4.0",
            "collection": null,
            "category": "Animals",
            "prior_modifications": []
        }"#;
        let parsed: IconInputMeta = serde_json::from_str(legacy_json).expect("deserializes cleanly");
        assert!(!parsed.preserve_semantic_colors);
        assert_eq!(parsed.preserve_natural_hue, None);
        assert!(detect_preserve_natural_hue(&parsed, &[]));
    }
}
