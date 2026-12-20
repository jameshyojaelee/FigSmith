#!/usr/bin/env python3
"""Shared utilities, legal/trademark firewall, RSC Flight parser, and disk-budget guard
for FigSmith V1.0 native-SVG corpus ingestion (Rulings R-02, R-05, R-14, R-15, R-17).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path("/Users/hyojaelee/Projects/FigSmith")
CORPUS_DIR = REPO_ROOT / "corpus"
RAW_DIR = CORPUS_DIR / "raw"
USER_AGENT = "FigSmith-Ingest/1.0 (MIT; Bio for Humanity; https://github.com/jameshyojaelee/FigSmith)"
HEADERS = {"User-Agent": USER_AGENT}

# Ruling R-15 / brief constraint: total corpus disk strictly < 1.5 GB
MAX_CORPUS_DISK_BYTES = int(1.45 * 1024 * 1024 * 1024)
# Pre-ingest path-count cap (rejects >2000-path scatter plots like Generic_GWAS.svg)
MAX_SVG_PATH_PRIMITIVES = 2000
MAX_RAW_SVG_BYTES = 1_500_000  # 1.5 MB post-metadata-strip safety cap (Rust firewall enforces 2 MiB)

# Fail-closed SPDX normalization map (Ruling R-17)
ALLOWED_SPDX_MAP: Dict[str, Tuple[str, bool]] = {
    "us-gov-pd": ("US-Gov-PD", True),
    "public-domain": ("US-Gov-PD", True),
    "public domain": ("US-Gov-PD", True),
    "pd": ("US-Gov-PD", True),
    "cc0": ("CC0-1.0", True),
    "cc-0": ("CC0-1.0", True),
    "cc0-1.0": ("CC0-1.0", True),
    "cc0 1.0": ("CC0-1.0", True),
    "pdm": ("PDM-1.0", True),
    "pdm-1.0": ("PDM-1.0", True),
    "mit": ("MIT", False),
    "bsd-2-clause": ("BSD-2-Clause", False),
    "bsd-2": ("BSD-2-Clause", False),
    "bsd-3-clause": ("BSD-3-Clause", False),
    "bsd-3": ("BSD-3-Clause", False),
    "bsd": ("BSD-3-Clause", False),
    "cc-by-4.0": ("CC-BY-4.0", False),
    "cc by 4.0": ("CC-BY-4.0", False),
    "cc-by": ("CC-BY-4.0", False),
    "cc-by-3.0": ("CC-BY-3.0", False),
    "cc by 3.0": ("CC-BY-3.0", False),
}

# Expanded software + biotech hardware trade-dress denylist (SVG_STYLE_CONTRACT.md §1.2 & Ruling R-17)
TRADEMARK_SUBSTRINGS: Tuple[str, ...] = (
    # Software / ML / Dev corporate logos
    "pytorch",
    "tensorflow",
    "jupyter",
    "python",
    "rust-logo",
    "keras",
    "colab",
    "julia-logo",
    "julia_logo",
    "openmm",
    "nvidia",
    "github",
    "docker",
    "nf-core",
    "pubchem",
    "geo_logo",
    "geo-logo",
    # Branded biotech hardware / trade dress
    "10x-chromium",
    "10x_chromium",
    "chromium-controller",
    "illumina",
    "miseq",
    "novaseq",
    "nextseq",
    "pacbio",
    "nanopore",
    "minion",
    "promethion",
    "eppendorf",
    "facsaria",
    "lsrfortessa",
    "fortessa",
    "cytoflex",
    "agilent",
    "quantstudio",
    "nanodrop",
    "zeiss",
    "leica",
    "nikon",
    "olympus",
    "bio-rad",
    "biorad",
    "tecan",
    "thermo-fisher",
    "thermofisher",
)

EXACT_TRADEMARK_NAMES = frozenset({
    "r",
    "rust",
    "julia",
    "galaxy",
    "geo",
    "conda",
    "bioconductor",
    "git",
    "linux",
    "apple",
    "windows",
})

EXACT_TRADEMARK_AUTHORS = frozenset({
    "facebook",
    "google",
    "jupyter",
    "rcoreteam",
    "francois chollet",
    "rust",
    "python",
    "julia",
    "galaxy",
    "pubchem",
    "ncbi",
    "openmm",
    "pacbio",
})

_SHAPE_TAG_RE = re.compile(
    rb"<(?:[a-zA-Z0-9_-]+:)?(?:path|rect|circle|ellipse|polygon|polyline|line)\b",
    re.IGNORECASE,
)
_IMAGE_TAG_RE = re.compile(rb"<(?:[a-zA-Z0-9_-]+:)?image\b|data:image/", re.IGNORECASE)
_META_BLOCK_RE = re.compile(
    rb"<(?:metadata|i:pgf|i:pgfRef)\b[^>]*>.*?</(?:metadata|i:pgf|i:pgfRef)>",
    re.IGNORECASE | re.DOTALL,
)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_slug(text: str, max_len: int = 64) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return (slug[:max_len].strip("_")) or "icon"


def normalize_spdx(raw_license: str) -> Optional[Tuple[str, bool]]:
    """Return (canonical_spdx, zero_attribution_eligible) or None if disallowed."""
    norm = (raw_license or "").strip().lower().replace("_", "-")
    return ALLOWED_SPDX_MAP.get(norm)


def check_trademark(icon_id: str, title: str, author: str) -> Optional[str]:
    """Return matching denylist term if trademarked, else None."""
    id_l = (icon_id or "").strip().lower()
    title_l = (title or "").strip().lower()
    author_l = (author or "").strip().lower()
    if id_l in EXACT_TRADEMARK_NAMES or title_l in EXACT_TRADEMARK_NAMES:
        return id_l if id_l in EXACT_TRADEMARK_NAMES else title_l
    if author_l in EXACT_TRADEMARK_AUTHORS:
        return f"author:{author_l}"
    combined = f"{id_l} {title_l} {author_l}"
    for term in TRADEMARK_SUBSTRINGS:
        if term in combined:
            return term
    return None


def strip_editor_metadata_bytes(svg_bytes: bytes) -> bytes:
    """Fast streaming removal of huge Adobe Illustrator <metadata>/<i:pgf> blocks."""
    return _META_BLOCK_RE.sub(b"", svg_bytes)


def preflight_svg_bytes(
    svg_bytes: bytes,
    max_paths: int = MAX_SVG_PATH_PRIMITIVES,
    max_bytes: int = MAX_RAW_SVG_BYTES,
) -> Tuple[Optional[bytes], Optional[str]]:
    """Strip editor bloat and check for embedded rasters, path bombs, and valid SVG root.
    Returns (cleaned_bytes, reject_reason).
    """
    if not svg_bytes:
        return None, "empty_response"
    cleaned = strip_editor_metadata_bytes(svg_bytes)
    head = cleaned[:4096].lower()
    if b"<svg" not in head and b":svg" not in head:
        if b"<svg" not in cleaned.lower() and b":svg" not in cleaned.lower():
            return None, "not_svg_document"
    if _IMAGE_TAG_RE.search(cleaned):
        return None, "embedded_raster_bomb"
    if len(cleaned) > max_bytes:
        return None, f"raw_size_exceeded:{len(cleaned)}"
    shape_count = len(_SHAPE_TAG_RE.findall(cleaned))
    if shape_count == 0:
        return None, "empty_geometry"
    if shape_count > max_paths:
        return None, f"path_count_exceeded:{shape_count}"
    return cleaned, None


def fetch_bytes(
    url: str,
    data: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 20,
    retries: int = 3,
    backoff: float = 0.8,
) -> bytes:
    """Polite HTTP fetcher with exponential retry backoff."""
    req_headers = dict(HEADERS)
    if headers:
        req_headers.update(headers)
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (400, 403, 404, 410):
                raise
            time.sleep(backoff * (2 ** attempt))
        except Exception as e:
            last_err = e
            time.sleep(backoff * (2 ** attempt))
    assert last_err is not None
    raise last_err


def fetch_json(url: str, timeout: int = 20, retries: int = 3) -> Any:
    return json.loads(fetch_bytes(url, timeout=timeout, retries=retries).decode("utf-8"))


def parse_rsc_flight(raw_bytes: bytes) -> Dict[str, str]:
    """Parse Next.js RSC Flight wire responses (handles `id:T<hexlen>,<utf8_bytes>` chunks)."""
    pos = 0
    n = len(raw_bytes)
    rows: Dict[str, str] = {}
    while pos < n:
        colon = raw_bytes.find(b":", pos)
        if colon == -1:
            break
        row_id = raw_bytes[pos:colon].decode("ascii", "ignore").strip()
        pos = colon + 1
        if pos < n and raw_bytes[pos : pos + 1] == b"T":
            comma = raw_bytes.find(b",", pos)
            if comma == -1:
                break
            length = int(raw_bytes[pos + 1 : comma].decode("ascii"), 16)
            pos = comma + 1
            rows[row_id] = raw_bytes[pos : pos + length].decode("utf-8", "replace")
            pos += length
        else:
            nl = raw_bytes.find(b"\n", pos)
            if nl == -1:
                nl = n
            rows[row_id] = raw_bytes[pos:nl].decode("utf-8", "replace")
            pos = nl + 1
    return rows


def dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            try:
                total += (Path(root) / fn).stat().st_size
            except OSError:
                pass
    return total


def check_disk_budget(corpus_dir: Path = CORPUS_DIR) -> int:
    used = dir_size_bytes(corpus_dir)
    if used >= MAX_CORPUS_DISK_BYTES:
        raise RuntimeError(
            f"Corpus disk budget exceeded: {used / (1024**3):.2f} GB >= {MAX_CORPUS_DISK_BYTES / (1024**3):.2f} GB"
        )
    return used


def write_jsonl(path: Path, records: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")


def save_resumable_svg(path: Path, svg_bytes: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(svg_bytes)
    tmp.replace(path)
