#!/usr/bin/env python3
"""Freeze a stratified 600-figure PMC Open-Access sampling frame (600 distinct CC-BY/CC0 articles).

Strata:
  - 200 eLife (CC-BY-4.0)
  - 200 PLOS (PLOS ONE / PLOS Biology / PLOS Genetics / PLOS Computational Biology / PLOS Pathogens)
  - 200 Other PMC OA biomedical journals (strictly CC-BY / CC0; NC/ND rejected)

Sampling discipline:
  - Deterministic PRNG seed 20261228
  - Exactly 1 randomly selected primary figure per article (zero article-level pseudoreplication;
    figure selected BEFORE inspecting its figure class so there is zero within-article cherry-picking)
  - Stratified across 5 target figure-type classes (target 40/class/journal group; natural skew
    recorded transparently if any stratum saturates)
  - Stratified split: 120 dev (40/40/40) and 480 locked held-out (160/160/160)
  - Raw images stored strictly outside Git under /scratch/jameslee/paper-data/figsmith/pmc600/{dev,locked}/
  - Every image verified with Pillow (width, height, mode, dpi, format) + SHA-256
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

SEED = 20261228
TARGET_PER_JOURNAL = 200
DEV_PER_JOURNAL = 40
LOCKED_PER_JOURNAL = 160
CLASSES = [
    "microscopy",
    "blots_gels",
    "quantitative_plots",
    "diagrams_schematics",
    "multipanel_mixed",
]
TARGET_PER_CLASS_PER_JOURNAL = 40  # 40 * 5 = 200

S3_BASE = "https://pmc-oa-opendata.s3.amazonaws.com"
EPMC_SEARCH = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
USER_AGENT = "FigSmith-Paper-Benchmark/1.0 (https://github.com/OpenScienceInfra/FigSmith)"

ALLOWED_IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}

# Deterministic, transparent caption-based figure-class regexes
RE_MICROSCOPY = re.compile(
    r"\b("
    r"confocal|fluorescen\w*|immunofluorescen\w*|brightfield|bright-field|"
    r"histolog\w*|h\s*&\s*e|h&e|micrograph\w*|microscop\w*|"
    r"electron microscop\w*|cryo-?em|sem\b|tem\b|stem\b|"
    r"dapi|hoechst|gfp|egfp|rfp|mcherry|yfp|cfp|alexa\s*fluor|phalloidin|"
    r"scale\s*bar|scalebar|µm|μm|\bum\b|magnification|immunohistochem\w*|ihc\b|"
    r"staining|stained|z-?stack|live-?cell\s+imag\w*|two-?photon|epifluorescen\w*|"
    r"in\s+situ\s+hybridization|fish\b|smfish|merfish|spatial\s+transcriptom\w*|"
    r"section[s]?\s+of|tissue\s+section|cryosection|paraffin"
    r")\b",
    re.IGNORECASE,
)

RE_BLOTS_GELS = re.compile(
    r"\b("
    r"western\s+blot\w*|immunoblot\w*|sds-?page|agarose\s+gel|gel\s+electrophoresis|"
    r"polyacrylamide\s+gel|northern\s+blot|southern\s+blot|dot\s+blot|slot\s+blot|"
    r"coomassie|ponceau|gapdh|β-?actin|beta-?actin|α-?tubulin|alpha-?tubulin|"
    r"loading\s+control|molecular\s+weight|\bkda\b|uncropped\s+blot|full-?length\s+blot|"
    r"gel\s+image|zymogra\w*|emsa\b|electrophoretic\s+mobility|rt-?pcr\s+gel|"
    r"band\s+intensit\w*|blotting|chemiluminescen\w*|lane[s]?\s+\d"
    r")\b",
    re.IGNORECASE,
)

RE_DIAGRAMS = re.compile(
    r"\b("
    r"schematic\w*|diagram\w*|workflow\w*|pipeline\w*|flowchart\w*|flow\s+chart|"
    r"graphical\s+abstract|cartoon\w*|illustration\w*|conceptual\s+model|"
    r"working\s+model|proposed\s+model|mechanistic\s+model|study\s+design|"
    r"experimental\s+design|experimental\s+setup|experimental\s+paradigm|"
    r"experimental\s+timeline|protocol\s+overview|overview\s+of\s+the|"
    r"architecture\s+of|pathway\s+diagram|signaling\s+pathway|circuit\s+diagram|"
    r"tree\s+topology|phylogenetic\s+tree|consort\s+diagram|prisma\s+flow|"
    r"summary\s+model|mechanism\s+of\s+action"
    r")\b",
    re.IGNORECASE,
)

RE_QUANT_PLOTS = re.compile(
    r"\b("
    r"volcano\s+plot|scatter\s+plot|violin\s+plot|box\s*plot|whisker\s+plot|"
    r"bar\s+(?:graph|chart|plot)|histogram\w*|heat\s*map\w*|kaplan-?meier|"
    r"survival\s+curve|roc\s+curve|auc\b|umap|t-?sne|pca\b|principal\s+component|"
    r"dose-?response|ic50|ec50|linear\s+regression|correlation|pearson|spearman|"
    r"fold[\s-]change|p[\s-]?value|log2|anova|t-?test|mann-?whitney|wilcoxon|"
    r"error\s+bars?|mean\s*±|mean\s*\+/-\s*|\bsem\b|\bsd\b|95%\s+ci|"
    r"time[\s-]course|quantification|enrichment\s+plot|gsea\b|dot\s+plot|"
    r"forest\s+plot|manhattan\s+plot|distribution\s+of|expression\s+levels?|"
    r"frequency\s+of|percentage\s+of|fraction\s+of|relative\s+expression|"
    r"cumulative\s+distribution|qq\s+plot|bland-?altman|kinetics|curve[s]?\s+showing"
    r")\b",
    re.IGNORECASE,
)

RE_MULTIPANEL = re.compile(
    r"(?:\([A-F]\)|\b[A-F]\)|[A-F]\s*[–—-]\s*[C-H]\b|\(a\)|\(b\)|\(c\)|\bpanels?\s+[A-F])",
)


def classify_figure(caption: str) -> str:
    """Deterministically classify a figure caption into one of the 5 target classes."""
    text = caption or ""
    has_micro = bool(RE_MICROSCOPY.search(text))
    has_blot = bool(RE_BLOTS_GELS.search(text))
    has_diag = bool(RE_DIAGRAMS.search(text))
    has_quant = bool(RE_QUANT_PLOTS.search(text))
    panel_hits = len(RE_MULTIPANEL.findall(text))

    active_mods = [
        name
        for name, hit in (
            ("microscopy", has_micro),
            ("blots_gels", has_blot),
            ("diagrams_schematics", has_diag),
            ("quantitative_plots", has_quant),
        )
        if hit
    ]

    # Explicit mixed multi-modality figure with multi-panel labels -> multipanel_mixed
    # Keep blots_gels and microscopy distinct when they are the clear primary modality,
    # unless multiple strong modalities combine across panels.
    if len(active_mods) >= 2 and panel_hits >= 2:
        # If it is blot + quantification only and blot hits >= 2 while not microscopy/diagram,
        # keep a fair balance: if panel_hits >= 3 or 3+ modalities -> multipanel_mixed
        if len(active_mods) >= 3 or panel_hits >= 3:
            return "multipanel_mixed"
        if "blots_gels" in active_mods and "microscopy" not in active_mods and "diagrams_schematics" not in active_mods:
            return "blots_gels"
        return "multipanel_mixed"

    if has_blot and not has_micro:
        return "blots_gels"
    if has_micro and not has_blot:
        return "microscopy"
    if has_blot and has_micro:
        return "multipanel_mixed"
    if has_diag and not has_quant:
        return "diagrams_schematics"
    if has_quant and not has_diag:
        return "quantitative_plots"
    if has_diag and has_quant:
        return "multipanel_mixed"
    if panel_hits >= 2:
        return "multipanel_mixed"
    return "quantitative_plots"


def http_get(url: str, timeout: float = 15.0, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404):
                raise
            last_err = e
        except Exception as e:
            last_err = e
        time.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"GET failed for {url}: {last_err}")


def fetch_epmc_candidates(query: str, target_count: int) -> list[dict[str, Any]]:
    """Fetch deterministic candidate PMCIDs from Europe PMC cursor pagination."""
    cursor = "*"
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    page_size = 500
    while len(out) < target_count:
        params = urllib.parse.urlencode(
            {
                "query": query,
                "format": "json",
                "pageSize": str(page_size),
                "cursorMark": cursor,
                "resultType": "lite",
                "sort": "P_PDATE_D desc",
            }
        )
        raw = http_get(f"{EPMC_SEARCH}?{params}", timeout=25.0)
        data = json.loads(raw)
        results = data.get("resultList", {}).get("result", [])
        if not results:
            break
        for r in results:
            pmcid = r.get("pmcid")
            if not pmcid or not pmcid.startswith("PMC") or pmcid in seen:
                continue
            seen.add(pmcid)
            out.append(
                {
                    "pmcid": pmcid,
                    "doi": r.get("doi") or "",
                    "journal_title": r.get("journalTitle") or "",
                    "pub_year": r.get("pubYear") or "",
                }
            )
            if len(out) >= target_count:
                break
        next_cursor = data.get("nextCursorMark")
        if not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
    return out


def normalize_and_verify_ccby_license(json_license: str | None, xml_root: ET.Element) -> str | None:
    """Strictly verify CC-BY or CC0 commercial-open license from BOTH JSON and JATS XML.

    Returns canonical SPDX string (CC-BY-4.0, CC-BY-3.0, CC-BY-2.0, CC0-1.0) or None if rejected.
    Any NC or ND restriction is strictly rejected.
    """
    jlic = (json_license or "").strip().upper()
    if not jlic:
        return None
    if any(tok in jlic for tok in ("NC", "ND", "NONCOMMERCIAL", "NODERIV")):
        return None
    if not (jlic.startswith("CC BY") or jlic.startswith("CC-BY") or jlic.startswith("CC0")):
        return None

    # Inspect JATS XML <license> elements (strip namespace prefixes robustly)
    lic_blobs: list[str] = []
    for elem in xml_root.iter():
        tag = elem.tag.split("}")[-1].lower()
        if tag in ("license", "license_ref", "license-p"):
            for k, v in elem.attrib.items():
                lic_blobs.append(f"{k}={v}")
            txt = "".join(elem.itertext()).strip()
            if txt:
                lic_blobs.append(txt)
    if not lic_blobs:
        return None
    combined = " ".join(lic_blobs).lower()

    # Reject any NC / ND / SA-only / all-rights-reserved cues
    if re.search(
        r"by-nc|by-nd|nc-sa|nc-nd|non-?commercial|no-?deriv|cc-by-nc|cc-by-nd|cc\s+by-nc|cc\s+by-nd",
        combined,
    ):
        return None

    # Identify exact canonical SPDX
    if re.search(r"creativecommons\.org/publicdomain/zero/1\.0|cc0[\s-]1\.0|\bcc0\b", combined):
        return "CC0-1.0"
    if re.search(r"creativecommons\.org/licenses/by/4\.0|cc[\s-]by[\s-]4\.0|attribution\s+4\.0", combined):
        return "CC-BY-4.0"
    if re.search(r"creativecommons\.org/licenses/by/3\.0|cc[\s-]by[\s-]3\.0|attribution\s+3\.0", combined):
        return "CC-BY-3.0"
    if re.search(r"creativecommons\.org/licenses/by/2\.0|cc[\s-]by[\s-]2\.0|attribution\s+2\.0", combined):
        return "CC-BY-2.0"
    if "creativecommons.org/licenses/by/" in combined or "creative commons attribution" in combined:
        return "CC-BY-4.0"
    return None


def extract_primary_figures(xml_root: ET.Element, media_keys: dict[str, str]) -> list[dict[str, str]]:
    """Extract primary <fig> elements (excluding nested child supplement figs) matching S3 raster images."""
    # Track all nested <fig> inside another <fig> to avoid figure supplements
    nested_figs: set[ET.Element] = set()
    for fig in xml_root.iter():
        if fig.tag.split("}")[-1] == "fig":
            for desc in list(fig.iter())[1:]:
                if desc.tag.split("}")[-1] == "fig":
                    nested_figs.add(desc)

    figures: list[dict[str, str]] = []
    seen_fig_ids: set[str] = set()
    for fig in xml_root.iter():
        if fig.tag.split("}")[-1] != "fig":
            continue
        if fig in nested_figs:
            continue
        fid = (fig.attrib.get("id") or "").strip()
        if not fid or fid in seen_fig_ids:
            continue
        # Skip explicit supplement figures
        if re.search(r"supp|figsupp|^s\d|^sf\d|appendix", fid, re.IGNORECASE):
            continue
        if fig.attrib.get("specific-use") in ("child-fig", "supplement"):
            continue

        # Collect graphics directly belonging to this fig (not inside nested figs)
        graphics: list[str] = []

        def walk_for_graphics(node: ET.Element) -> None:
            for child in node:
                ctag = child.tag.split("}")[-1]
                if ctag == "fig":
                    continue
                if ctag == "graphic":
                    for k, v in child.attrib.items():
                        if k.endswith("href") and v:
                            graphics.append(v.strip())
                else:
                    walk_for_graphics(child)

        walk_for_graphics(fig)
        if not graphics:
            continue

        # Match first graphic to an actual S3 raster media key
        matched_key: str | None = None
        for href in graphics:
            base = os.path.basename(href).lower()
            stem = Path(base).stem.lower()
            if base in media_keys:
                matched_key = media_keys[base]
                break
            if stem in media_keys:
                matched_key = media_keys[stem]
                break
        if not matched_key:
            continue

        # Extract caption text (excluding nested figs)
        cap_parts: list[str] = []
        for child in fig:
            ctag = child.tag.split("}")[-1]
            if ctag in ("label", "caption"):
                txt = " ".join("".join(child.itertext()).split())
                if txt:
                    cap_parts.append(txt)
        caption = " ".join(cap_parts).strip()
        if not caption:
            continue

        seen_fig_ids.add(fid)
        figures.append(
            {
                "figure_id": fid,
                "s3_key": matched_key,
                "caption": caption,
            }
        )
    return figures


def inspect_article(candidate: dict[str, Any], journal_group: str) -> dict[str, Any] | None:
    """Fetch S3 JSON + JATS XML for one candidate PMCID, verify license, and pick 1 random figure."""
    pmcid = candidate["pmcid"]
    # Try version .1 directly first (fast path; covers >98% of PMC OA articles)
    prefix = f"{pmcid}.1"
    meta_url = f"{S3_BASE}/{prefix}/{prefix}.json"
    try:
        meta_raw = http_get(meta_url, timeout=10.0, retries=2)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return None
        # Fallback: list S3 prefix to find version number (e.g. .2)
        try:
            list_xml = http_get(
                f"{S3_BASE}/?list-type=2&prefix={urllib.parse.quote(pmcid + '.')}&max-keys=10",
                timeout=10.0,
                retries=2,
            ).decode("utf-8", errors="ignore")
            m = re.search(rf"<Key>({re.escape(pmcid)}\.\d+)/", list_xml)
            if not m:
                return None
            prefix = m.group(1)
            meta_raw = http_get(f"{S3_BASE}/{prefix}/{prefix}.json", timeout=10.0, retries=2)
        except Exception:
            return None
    except Exception:
        return None

    try:
        meta = json.loads(meta_raw)
    except Exception:
        return None

    if not meta.get("is_pmc_openaccess") or meta.get("is_retracted"):
        return None

    media_urls = meta.get("media_urls") or []
    if not media_urls:
        return None

    # Build lookup of available raster keys in S3
    media_keys: dict[str, str] = {}
    for mu in media_urls:
        # s3://pmc-oa-opendata/PMC.../file.jpg?md5=...
        clean = mu.split("?", 1)[0]
        if clean.startswith("s3://pmc-oa-opendata/"):
            key = clean[len("s3://pmc-oa-opendata/") :]
        else:
            continue
        ext = Path(key).suffix.lower()
        if ext not in ALLOWED_IMG_EXTS:
            continue
        fname = os.path.basename(key).lower()
        stem = Path(fname).stem.lower()
        media_keys[fname] = key
        # Prefer jpg/png over tif if both exist for the same stem
        if stem not in media_keys or ext in (".png", ".jpg", ".jpeg"):
            media_keys[stem] = key
    if not media_keys:
        return None

    # Fetch JATS XML to verify license AND extract figure captions/IDs
    try:
        xml_raw = http_get(f"{S3_BASE}/{prefix}/{prefix}.xml", timeout=12.0, retries=2)
        xml_root = ET.fromstring(xml_raw)
    except Exception:
        return None

    license_spdx = normalize_and_verify_ccby_license(meta.get("license_code"), xml_root)
    if not license_spdx:
        return None

    journal_name = (
        xml_root.findtext(".//journal-title") or candidate.get("journal_title") or ""
    ).strip()
    if not journal_name:
        return None

    # Enforce strict journal group membership
    jlow = journal_name.lower()
    if journal_group == "eLife":
        if jlow != "elife":
            return None
    elif journal_group == "PLOS":
        allowed_plos = {
            "plos one",
            "plos biology",
            "plos genetics",
            "plos computational biology",
            "plos pathogens",
        }
        if jlow not in allowed_plos:
            return None
    elif journal_group == "other_oa":
        if "elife" in jlow or jlow.startswith("plos"):
            return None

    figs = extract_primary_figures(xml_root, media_keys)
    if not figs:
        return None

    # Deterministically choose EXACTLY 1 figure per article BEFORE inspecting figure class
    art_rng = random.Random(f"{SEED}:{pmcid}")
    chosen = art_rng.choice(figs)
    fig_class = classify_figure(chosen["caption"])
    caption_excerpt = chosen["caption"][:360]

    return {
        "pmcid": pmcid,
        "doi": (meta.get("doi") or candidate.get("doi") or "").strip(),
        "journal_group": journal_group,
        "journal_name": journal_name,
        "license_spdx": license_spdx,
        "figure_id": chosen["figure_id"],
        "figure_class": fig_class,
        "s3_key": chosen["s3_key"],
        "source_url": f"{S3_BASE}/{chosen['s3_key']}",
        "caption_excerpt": caption_excerpt,
        "article_figure_count": len(figs),
    }


def download_and_verify_image(rec: dict[str, Any], out_root: Path) -> dict[str, Any] | None:
    """Download the real raster file from S3, save into dev/ or locked/, and verify with Pillow + SHA-256."""
    split = rec["split"]
    safe_fid = re.sub(r"[^A-Za-z0-9_.-]+", "_", rec["figure_id"])
    ext = Path(rec["s3_key"]).suffix.lower() or ".jpg"
    relpath = f"{split}/{rec['pmcid']}_{safe_fid}{ext}"
    dest = out_root / relpath
    dest.parent.mkdir(parents=True, exist_ok=True)

    try:
        if dest.exists() and dest.stat().st_size > 0:
            raw = dest.read_bytes()
        else:
            raw = http_get(rec["source_url"], timeout=25.0, retries=3)
            dest.write_bytes(raw)
        # Verify image cleanly with Pillow
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            w, h = img.size
            if w < 64 or h < 64:
                dest.unlink(missing_ok=True)
                return None
            dpi_raw = img.info.get("dpi")
            dpi_val: list[float] | None = None
            if isinstance(dpi_raw, tuple) and len(dpi_raw) == 2:
                try:
                    dx, dy = float(dpi_raw[0]), float(dpi_raw[1])
                    if dx > 0 and dy > 0:
                        dpi_val = [round(dx, 2), round(dy, 2)]
                except Exception:
                    dpi_val = None
            mode = img.mode
            fmt = img.format or ext.lstrip(".").upper()
        sha = hashlib.sha256(raw).hexdigest()
        rec_out = dict(rec)
        rec_out.update(
            {
                "local_relpath": relpath,
                "sha256": sha,
                "bytes": len(raw),
                "width_px": int(w),
                "height_px": int(h),
                "dpi": dpi_val,
                "image_mode": mode,
                "image_format": fmt,
            }
        )
        return rec_out
    except Exception:
        dest.unlink(missing_ok=True)
        return None


def build_stratum(
    journal_group: str,
    candidates: list[dict[str, Any]],
    target_n: int,
    workers: int,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Select target_n distinct articles with balanced 5-class quotas (zero within-article cherry-picking)."""
    rng = random.Random(f"{SEED}:shuffle:{journal_group}")
    shuffled = list(candidates)
    rng.shuffle(shuffled)

    accepted_by_class: dict[str, list[dict[str, Any]]] = {c: [] for c in CLASSES}
    overflow_pool: list[dict[str, Any]] = []
    seen_pmcids: set[str] = set()
    stats = Counter()

    batch_size = 120
    idx = 0
    while idx < len(shuffled):
        total_quota_filled = sum(len(v) for v in accepted_by_class.values())
        if total_quota_filled >= target_n:
            break
        # Stop early once we have inspected a large pool and have enough overflow to fill any scarce class
        if idx >= 1400 and (total_quota_filled + len(overflow_pool)) >= target_n:
            # Check if only scarce classes remain
            if total_quota_filled >= target_n - 30 or idx >= 2200:
                break

        batch = shuffled[idx : idx + batch_size]
        idx += batch_size
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            results = list(ex.map(lambda c: inspect_article(c, journal_group), batch))

        for res in results:
            stats["inspected"] += 1
            if res is None:
                stats["skipped"] += 1
                continue
            pmcid = res["pmcid"]
            if pmcid in seen_pmcids:
                continue
            seen_pmcids.add(pmcid)
            stats["valid"] += 1
            cls = res["figure_class"]
            if len(accepted_by_class[cls]) < TARGET_PER_CLASS_PER_JOURNAL:
                accepted_by_class[cls].append(res)
            else:
                overflow_pool.append(res)

        counts_str = ", ".join(f"{c}={len(accepted_by_class[c])}" for c in CLASSES)
        print(
            f"[{journal_group}] scanned={idx}/{len(shuffled)} valid={stats['valid']} | {counts_str}",
            flush=True,
        )

    selected: list[dict[str, Any]] = []
    for c in CLASSES:
        selected.extend(accepted_by_class[c])
    if len(selected) < target_n:
        need = target_n - len(selected)
        print(
            f"[{journal_group}] NOTE: natural class skew; filling {need} remaining slots from overflow pool (size={len(overflow_pool)})",
            flush=True,
        )
        selected.extend(overflow_pool[:need])

    if len(selected) < target_n:
        raise RuntimeError(
            f"Could only collect {len(selected)} valid articles for {journal_group} (need {target_n})"
        )
    return selected[:target_n], dict(stats)


def stratified_dev_locked_split(
    records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Deterministically split 200 per journal_group into 40 dev + 160 locked, stratified by figure_class."""
    out: list[dict[str, Any]] = []
    by_jg: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_jg[r["journal_group"]].append(r)

    for jg in ("eLife", "PLOS", "other_oa"):
        group = by_jg[jg]
        assert len(group) == TARGET_PER_JOURNAL, f"{jg}: {len(group)}"
        by_cls: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in group:
            by_cls[r["figure_class"]].append(r)

        rng = random.Random(f"{SEED}:split:{jg}")
        dev_items: list[dict[str, Any]] = []
        locked_items: list[dict[str, Any]] = []

        # Proportional allocation per class summing strictly to DEV_PER_JOURNAL (40)
        class_keys = [c for c in CLASSES if by_cls[c]]
        raw_quotas = {c: len(by_cls[c]) * DEV_PER_JOURNAL / TARGET_PER_JOURNAL for c in class_keys}
        dev_quotas = {c: int(raw_quotas[c]) for c in class_keys}
        rem = DEV_PER_JOURNAL - sum(dev_quotas.values())
        for c in sorted(class_keys, key=lambda k: -(raw_quotas[k] - dev_quotas[k])):
            if rem <= 0:
                break
            if dev_quotas[c] < len(by_cls[c]):
                dev_quotas[c] += 1
                rem -= 1

        for c in class_keys:
            items = list(by_cls[c])
            items.sort(key=lambda x: x["pmcid"])
            rng.shuffle(items)
            q = dev_quotas[c]
            for item in items[:q]:
                d = dict(item)
                d["split"] = "dev"
                dev_items.append(d)
            for item in items[q:]:
                d = dict(item)
                d["split"] = "locked"
                locked_items.append(d)

        assert len(dev_items) == DEV_PER_JOURNAL
        assert len(locked_items) == LOCKED_PER_JOURNAL
        out.extend(dev_items)
        out.extend(locked_items)

    # Deterministic ordering & stable sample_id assignment
    out.sort(key=lambda r: (0 if r["split"] == "dev" else 1, r["journal_group"], r["pmcid"]))
    for i, r in enumerate(out, start=1):
        r["sample_id"] = f"PMC600-{i:04d}"
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out-root",
        default="/scratch/jameslee/paper-data/figsmith/pmc600",
        help="Raw download root OUTSIDE Git",
    )
    parser.add_argument(
        "--manifest",
        default="/scratch/jameslee/projects/FigSmith/paper/manifests/pmc_600.json",
        help="Frozen manifest JSON path inside repo",
    )
    parser.add_argument("--workers", type=int, default=24)
    args = parser.parse_args()

    out_root = Path(args.out_root).resolve()
    manifest_path = Path(args.manifest).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "dev").mkdir(parents=True, exist_ok=True)
    (out_root / "locked").mkdir(parents=True, exist_ok=True)

    print("Step 1: Fetching deterministic candidate PMCID pools from Europe PMC...", flush=True)
    elife_cands = fetch_epmc_candidates(
        'OPEN_ACCESS:y AND JOURNAL:"eLife" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y',
        target_count=2400,
    )
    print(f"  eLife candidates: {len(elife_cands)}", flush=True)

    # Balanced PLOS candidate pool across the 5 target PLOS journals
    plos_queries = [
        'OPEN_ACCESS:y AND JOURNAL:"PLoS One" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y',
        'OPEN_ACCESS:y AND JOURNAL:"PLoS Biol" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y',
        'OPEN_ACCESS:y AND JOURNAL:"PLoS Genet" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y',
        'OPEN_ACCESS:y AND JOURNAL:"PLoS Comput Biol" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y',
        'OPEN_ACCESS:y AND JOURNAL:"PLoS Pathog" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y',
    ]
    plos_cands: list[dict[str, Any]] = []
    seen_plos: set[str] = set()
    for pq in plos_queries:
        chunk = fetch_epmc_candidates(pq, target_count=550)
        for c in chunk:
            if c["pmcid"] not in seen_plos:
                seen_plos.add(c["pmcid"])
                plos_cands.append(c)
    print(f"  PLOS candidates (5 journals): {len(plos_cands)}", flush=True)

    other_cands = fetch_epmc_candidates(
        'OPEN_ACCESS:y AND LICENSE:"cc by" AND PUB_YEAR:[2022 TO 2024] AND HAS_FT:y '
        'NOT JOURNAL:"eLife" NOT JOURNAL:"PLoS One" NOT JOURNAL:"PLoS Biol" '
        'NOT JOURNAL:"PLoS Genet" NOT JOURNAL:"PLoS Comput Biol" NOT JOURNAL:"PLoS Pathog" '
        'NOT JOURNAL:"Cureus"',
        target_count=2600,
    )
    print(f"  Other OA candidates: {len(other_cands)}", flush=True)

    print("Step 2: Sampling 200 distinct articles per journal stratum (oversampling 225 for image verification buffer)...", flush=True)
    # Oversample slightly (220) in case any single S3 image fails Pillow decode/min-size
    buf_n = TARGET_PER_JOURNAL + 20
    elife_sel, elife_stats = build_stratum("eLife", elife_cands, buf_n, args.workers)
    plos_sel, plos_stats = build_stratum("PLOS", plos_cands, buf_n, args.workers)
    other_sel, other_stats = build_stratum("other_oa", other_cands, buf_n, args.workers)

    # First trim cleanly after verifying image download on buffer -> keep exactly 200 per stratum
    print("Step 3: Downloading and Pillow-verifying images into temporary buffer / final split...", flush=True)
    verified_all: list[dict[str, Any]] = []
    for jg, sel in (("eLife", elife_sel), ("PLOS", plos_sel), ("other_oa", other_sel)):
        # Assign temporary split="tmp" to download & verify, then move cleanly after split
        tmp_recs = [dict(r, split="tmp") for r in sel]
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            v_results = list(ex.map(lambda r: download_and_verify_image(r, out_root), tmp_recs))
        valid_v = [r for r in v_results if r is not None]
        if len(valid_v) < TARGET_PER_JOURNAL:
            raise RuntimeError(f"{jg}: only {len(valid_v)} verified images (< {TARGET_PER_JOURNAL})")
        # Prefer maintaining class balance while keeping exactly 200
        by_cls: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in valid_v:
            by_cls[r["figure_class"]].append(r)
        picked: list[dict[str, Any]] = []
        leftover: list[dict[str, Any]] = []
        for c in CLASSES:
            picked.extend(by_cls[c][:TARGET_PER_CLASS_PER_JOURNAL])
            leftover.extend(by_cls[c][TARGET_PER_CLASS_PER_JOURNAL:])
        if len(picked) < TARGET_PER_JOURNAL:
            picked.extend(leftover[: TARGET_PER_JOURNAL - len(picked)])
        picked = picked[:TARGET_PER_JOURNAL]
        # Remove unused buffer files
        kept_rel = {r["local_relpath"] for r in picked}
        for r in valid_v:
            if r["local_relpath"] not in kept_rel:
                (out_root / r["local_relpath"]).unlink(missing_ok=True)
        verified_all.extend(picked)
        print(f"  [{jg}] verified {len(picked)}/{TARGET_PER_JOURNAL} images cleanly.", flush=True)

    # Now stratify-split into 120 dev / 480 locked and move files from tmp/ to dev/ or locked/
    final_records = stratified_dev_locked_split(verified_all)
    for r in final_records:
        old_path = out_root / r["local_relpath"]
        fname = os.path.basename(r["local_relpath"])
        new_rel = f"{r['split']}/{fname}"
        new_path = out_root / new_rel
        new_path.parent.mkdir(parents=True, exist_ok=True)
        os.replace(old_path, new_path)
        r["local_relpath"] = new_rel
        # Drop internal s3_key helper from final manifest record
        r.pop("s3_key", None)

    tmp_dir = out_root / "tmp"
    if tmp_dir.exists():
        for p in tmp_dir.iterdir():
            p.unlink(missing_ok=True)
        tmp_dir.rmdir()

    # Final independent integrity check across all 600 files
    assert len(final_records) == 600, f"Expected 600, got {len(final_records)}"
    assert len({r["pmcid"] for r in final_records}) == 600, "Duplicate PMCID detected!"
    for r in final_records:
        p = out_root / r["local_relpath"]
        assert p.exists(), f"Missing file {p}"
        assert hashlib.sha256(p.read_bytes()).hexdigest() == r["sha256"], f"SHA mismatch {p}"

    # Build strata summary tables
    by_split = Counter(r["split"] for r in final_records)
    by_journal_group = Counter(r["journal_group"] for r in final_records)
    by_split_x_journal = {
        sp: dict(Counter(r["journal_group"] for r in final_records if r["split"] == sp))
        for sp in ("dev", "locked")
    }
    by_class = Counter(r["figure_class"] for r in final_records)
    by_journal_x_class = {
        jg: dict(Counter(r["figure_class"] for r in final_records if r["journal_group"] == jg))
        for jg in ("eLife", "PLOS", "other_oa")
    }
    by_split_x_class = {
        sp: dict(Counter(r["figure_class"] for r in final_records if r["split"] == sp))
        for sp in ("dev", "locked")
    }
    by_license = Counter(r["license_spdx"] for r in final_records)
    unique_journals = Counter(r["journal_name"] for r in final_records)

    manifest = {
        "schema_version": "figsmith.pmc_sampling_frame/1",
        "seed": SEED,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "raw_storage_root": str(out_root),
        "sampling_protocol": {
            "total_figures": 600,
            "distinct_articles": 600,
            "figures_per_article": 1,
            "within_article_selection": "uniform_random_before_classification",
            "license_policy": "CC-BY / CC0 commercial-open only; NC/ND strictly excluded via S3 metadata JSON and JATS XML <license>",
            "blinding_rule": "480 locked held-out figures verified for file integrity only (SHA-256 + Pillow dimensions); never inspected or tuned on",
            "source_bucket": "s3://pmc-oa-opendata/",
            "candidate_discovery": "Europe PMC REST API (PUB_YEAR 2022-2024, OPEN_ACCESS:y, HAS_FT:y)",
        },
        "screening_stats": {
            "eLife": elife_stats,
            "PLOS": plos_stats,
            "other_oa": other_stats,
        },
        "strata_counts": {
            "by_split": dict(by_split),
            "by_journal_group": dict(by_journal_group),
            "by_split_x_journal_group": by_split_x_journal,
            "by_figure_class": dict(by_class),
            "by_journal_group_x_figure_class": by_journal_x_class,
            "by_split_x_figure_class": by_split_x_class,
            "by_license_spdx": dict(by_license),
            "distinct_journal_count": len(unique_journals),
            "top_journals": dict(unique_journals.most_common(20)),
        },
        "records": final_records,
    }

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nDONE! Wrote {manifest_path} ({len(final_records)} verified figures).", flush=True)
    print(json.dumps(manifest["strata_counts"], indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
