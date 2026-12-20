//! PDF document-info + XMP metadata, including the SPDX / CC-BY figure attribution ledger
//! (`FIG-010`, `R-17`). The ledger is written three ways so it survives any downstream tool:
//! the XMP `dc:description`, the XMP `pdf:Keywords` (one SPDX id per keyword), and (when the
//! active PDF configuration allows it) an embedded `figsmith-attribution.json` file.
//!
//! No timestamps are written: output stays byte-deterministic and never calls the wasm32 clock.

use krilla::embed::{AssociationKind, EmbeddedFile, MimeType};
use krilla::metadata::Metadata;

/// One credited third-party asset (icon, template, linked panel).
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Default)]
pub struct AttributionEntry {
    /// Stable asset identifier (e.g. `bioicons/cell/hepatocyte`).
    pub asset_id: String,
    /// Human-readable asset title.
    pub title: String,
    /// Author / creator credit.
    pub author: String,
    /// SPDX license identifier (e.g. `CC-BY-4.0`, `CC0-1.0`, `MIT`).
    pub license_spdx: String,
    /// Source URL, if any.
    pub source_url: Option<String>,
    /// Append-only modification history (CC-BY 4.0 §3(a)(1)(B)).
    pub modifications: Vec<String>,
}

impl AttributionEntry {
    /// Copy-paste credit line, e.g. `"Hepatocyte" by Jane Doe (CC-BY-4.0, https://...)`.
    pub fn credit_line(&self) -> String {
        let mut s = format!(
            "\"{}\" by {} ({}",
            self.title, self.author, self.license_spdx
        );
        if let Some(url) = &self.source_url {
            s.push_str(", ");
            s.push_str(url);
        }
        s.push(')');
        if !self.modifications.is_empty() {
            s.push_str(" [modified: ");
            s.push_str(&self.modifications.join("; "));
            s.push(']');
        }
        s
    }
}

/// Sorted, de-duplicated ledger (deterministic regardless of insertion order).
pub fn normalized_ledger(entries: &[AttributionEntry]) -> Vec<AttributionEntry> {
    let mut v = entries.to_vec();
    v.sort();
    v.dedup();
    v
}

/// Metadata written into the PDF.
#[derive(Debug, Clone)]
pub struct PdfMetadata {
    pub title: Option<String>,
    /// `xmp:CreatorTool` / Info `/Creator`. Defaults to `FigSmith`.
    pub creator: String,
    /// Info `/Producer`.
    pub producer: String,
    pub authors: Vec<String>,
    /// Free-text description; the attribution ledger is appended to it.
    pub description: Option<String>,
    /// Journal preset id (e.g. `nature-2col`), recorded as a keyword.
    pub journal_preset: Option<String>,
    /// SHA-256 of the source `.figsmith` document, recorded as a keyword.
    pub document_sha256: Option<String>,
    /// Third-party asset credits.
    pub attribution: Vec<AttributionEntry>,
    /// Also embed the ledger as `figsmith-attribution.json` (default `true`).
    pub embed_attribution_file: bool,
}

impl Default for PdfMetadata {
    fn default() -> Self {
        Self {
            title: None,
            creator: "FigSmith".to_string(),
            producer: format!("FigSmith {} (krilla 0.8.2)", env!("CARGO_PKG_VERSION")),
            authors: Vec::new(),
            description: None,
            journal_preset: None,
            document_sha256: None,
            attribution: Vec::new(),
            embed_attribution_file: true,
        }
    }
}

impl PdfMetadata {
    /// Human-readable ledger text (empty string when there are no entries).
    pub fn ledger_text(&self) -> String {
        let ledger = normalized_ledger(&self.attribution);
        if ledger.is_empty() {
            return String::new();
        }
        let lines: Vec<String> = ledger.iter().map(|e| e.credit_line()).collect();
        format!("Figure attribution ledger: {}", lines.join("; "))
    }

    /// Distinct SPDX ids in the ledger, sorted.
    pub fn spdx_ids(&self) -> Vec<String> {
        let mut ids: Vec<String> = self
            .attribution
            .iter()
            .map(|e| e.license_spdx.clone())
            .collect();
        ids.sort();
        ids.dedup();
        ids
    }

    /// Convert to krilla metadata.
    pub fn to_krilla(&self) -> Metadata {
        let mut md = Metadata::new()
            .creator(self.creator.clone())
            .producer(self.producer.clone());
        if let Some(t) = &self.title {
            md = md.title(t.clone());
        }
        if !self.authors.is_empty() {
            md = md.authors(self.authors.clone());
        }
        let mut desc_parts = Vec::new();
        if let Some(d) = &self.description {
            if !d.is_empty() {
                desc_parts.push(d.clone());
            }
        }
        let ledger = self.ledger_text();
        if !ledger.is_empty() {
            desc_parts.push(ledger);
        }
        if !desc_parts.is_empty() {
            md = md.description(desc_parts.join("\n"));
        }
        let mut keywords = vec!["FigSmith".to_string()];
        if let Some(p) = &self.journal_preset {
            keywords.push(format!("journal-preset:{p}"));
        }
        if let Some(h) = &self.document_sha256 {
            keywords.push(format!("figsmith-sha256:{h}"));
        }
        for id in self.spdx_ids() {
            keywords.push(format!("SPDX:{id}"));
        }
        md.keywords(keywords)
    }

    /// Deterministic JSON rendering of the ledger.
    pub fn ledger_json(&self) -> String {
        let ledger = normalized_ledger(&self.attribution);
        let mut s = String::from("{\"generator\":\"FigSmith\",\"attribution\":[");
        for (i, e) in ledger.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            s.push_str(&format!(
                "{{\"asset_id\":{},\"title\":{},\"author\":{},\"license_spdx\":{},\"source_url\":{},\"modifications\":[{}]}}",
                json_str(&e.asset_id),
                json_str(&e.title),
                json_str(&e.author),
                json_str(&e.license_spdx),
                e.source_url.as_deref().map(json_str).unwrap_or_else(|| "null".into()),
                e.modifications.iter().map(|m| json_str(m)).collect::<Vec<_>>().join(",")
            ));
        }
        s.push_str("]}");
        s
    }

    /// The embedded ledger file, if enabled and non-empty.
    pub fn attribution_embedded_file(&self) -> Option<EmbeddedFile> {
        if !self.embed_attribution_file || self.attribution.is_empty() {
            return None;
        }
        Some(EmbeddedFile {
            path: "figsmith-attribution.json".to_string(),
            mime_type: MimeType::new("application/json"),
            description: Some("FigSmith figure attribution ledger (SPDX)".to_string()),
            association_kind: AssociationKind::Supplement,
            data: self.ledger_json().into_bytes().into(),
            modification_date: None,
            compress: Some(true),
            location: None,
        })
    }
}

/// Minimal RFC 8259 JSON string escaper.
pub(crate) fn json_str(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
