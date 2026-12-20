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
# Disk safety (R-15): default raw upstream staging lives in /tmp/figsmith-corpus-v11/ (NOT inside the repo!)
RAW_DIR = Path(os.environ.get("FIGSMITH_RAW_DIR", "/tmp/figsmith-corpus-v11"))
# Read-only cache of previously verified V1.0 raw SVGs so template icon hashes stay 100% reproducible
LEGACY_RAW_CACHE_DIR = CORPUS_DIR / "raw"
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
    "biorender",
    "graphpad",
    "nextflow",
    "snakemake",
    "galaxy-project",
    "ncbi-geo",
    "illustrator",
    "inkscape-logo",
    "blender-logo",
    # Branded biotech hardware / trade dress
    "10x-chromium",
    "10x_chromium",
    "10x-genomics",
    "10x_genomics",
    "chromium-controller",
    "chromium-x",
    "illumina",
    "miseq",
    "novaseq",
    "nextseq",
    "hiseq",
    "iseq",
    "pacbio",
    "sequel-ii",
    "revio",
    "nanopore",
    "oxford-nanopore",
    "minion",
    "gridion",
    "promethion",
    "flongle",
    "eppendorf",
    "bd-facsaria",
    "facsaria",
    "bd-fortessa",
    "lsrfortessa",
    "fortessa",
    "facscanto",
    "facssymphony",
    "cytoflex",
    "beckman-coulter",
    "agilent",
    "bioanalyzer",
    "tapestation",
    "quantstudio",
    "nanodrop",
    "zeiss",
    "leica",
    "nikon",
    "olympus",
    "evident-scientific",
    "evident-olympus",
    "bio-rad",
    "biorad",
    "chemidoc",
    "tecan",
    "hamilton-star",
    "gilson",
    "rainin",
    "mettler-toledo",
    "sartorius",
    "perkinelmer",
    "waters-hplc",
    "shimadzu",
    "bruker",
    "cytiva",
    "miltenyi",
    "macsquant",
    "thermo-fisher",
    "thermofisher",
    "applied-biosystems",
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
    "bd",
    "matlab",
    "spss",
    "slack",
    "adobe",
    "figma",
    "evident",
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


def find_cached_raw_svg(rel_path: str) -> Optional[bytes]:
    """Return cached SVG bytes from RAW_DIR or read-only LEGACY_RAW_CACHE_DIR if present."""
    primary = RAW_DIR / rel_path
    if primary.exists() and primary.stat().st_size > 80:
        return primary.read_bytes()
    legacy = LEGACY_RAW_CACHE_DIR / rel_path
    if legacy.exists() and legacy.stat().st_size > 80:
        data = legacy.read_bytes()
        save_resumable_svg(primary, data)
        return data
    return None


def load_template_icon_ids() -> set[str]:
    """Load all icon IDs referenced by starter templates in corpus/templates/."""
    used: set[str] = set()
    idx_path = CORPUS_DIR / "templates" / "index.json"
    if not idx_path.exists():
        return used
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    for ent in idx.get("templates", []):
        tp = CORPUS_DIR / "templates" / ent["file"]
        if tp.exists():
            doc = json.loads(tp.read_text(encoding="utf-8"))
            used.update(doc.get("attribution", {}).keys())
    return used


# 10 intuitive scientist visual biology categories (every icon gets exactly one, 0% null)
VALID_VISUAL_CATEGORIES: Tuple[str, ...] = (
    "cells-immune",
    "receptors-membranes",
    "dna-rna-crispr",
    "organelles",
    "viruses-microbes",
    "animals-anatomy",
    "labware-assays",
    "proteins-molecules",
    "signaling-arrows",
    "clinical-medical",
)

_CAT_LABWARE_STRICT = re.compile(
    r"\b("
    r"microscop\w*|confocal|pipet\w*|micropipet\w*|flask|erlenmeyer|beaker|test[\s_-]*tube|"
    r"conical[\s_-]*tube|microcentrifuge|microtube|cryovial|falcon|centrifuge|petri|"
    r"well[\s_-]*plate|microplate|microtiter|6[\s_-]*well|12[\s_-]*well|24[\s_-]*well|"
    r"48[\s_-]*well|96[\s_-]*well|384[\s_-]*well|96well|384well|flow[\s_-]*cytomet\w*|cell[\s_-]*sorter|"
    r"facs|sequencer\w*|genomesequencer\w*|thermocycler\w*|thermalcycler\w*|pcr[\s_-]*machine|qpcr[\s_-]*machine|gel[\s_-]*electrophor\w*|"
    r"western[\s_-]*blot|southern[\s_-]*blot|northern[\s_-]*blot|sds[\s_-]*page|blot|"
    r"chromatograph\w*|hplc|mass[\s_-]*spec\w*|bioreactor|incubator|sonicator|vortex|"
    r"water[\s_-]*bath|fume[\s_-]*hood|biosafety[\s_-]*cabinet|autoclave|dewar|ln2|"
    r"spectrophotomet\w*|cuvette|hemocytomet\w*|counting[\s_-]*chamber|pipette[\s_-]*tip|glassware|distillation|"
    r"titration|burette|buchner[\s_-]*funnel|separatory[\s_-]*funnel|filter[\s_-]*funnel|graduated[\s_-]*cylinder|measuring[\s_-]*cylinder|measuringcylinder|spatula|clamp|dropper|"
    r"culture[\s_-]*dish|culture[\s_-]*plate|culture[\s_-]*flask|agar[\s_-]*plate|"
    r"cell[\s_-]*culture|colony|colonies|microfluid\w*|labware|lab[\s_-]*bench|"
    r"benchtop|calorimet\w*|rotavap|shaker|stirrer|hotplate|balance|slide[\s_-]*box|"
    r"microscope[\s_-]*slide|coverslip|electrophor\w*|assay[\s_-]*plate|elisa[\s_-]*plate|"
    r"patch[\s_-]*clamp|recording[\s_-]*pipette|electrode|optogenet\w*|two[\s_-]*photon|"
    r"stereotax\w*|operant|maze|treadmill|behavioral[\s_-]*rig"
    r")\b",
    re.IGNORECASE,
)

_CAT_RECEPTORS_MEMBRANES = re.compile(
    r"\b("
    r"receptor\w*|gpcr|rtk|ion[\s_-]*channel|channel\w*|transporter\w*|cotransporter\w*|"
    r"symporter\w*|antiporter\w*|exchanger\w*|aquaporin\w*|porin\w*|atpase|pump|"
    r"integrin\w*|cadherin\w*|selectin\w*|claudin\w*|occludin\w*|connexin\w*|gap[\s_-]*junction|"
    r"tight[\s_-]*junction|antibod\w*|immunoglobulin\w*|igg\w*|igm|iga|ige|igd|fab|scfv|mab|"
    r"nanobod\w*|bispecific|tcr|bcr|car[\s_-]*construct|mhc\w*|hla\w*|pd[\s_-]*1|pd[\s_-]*l1|"
    r"ctla[\s_-]*4|tlr\d*|toll[\s_-]*like|phospholipid\w*|lipid[\s_-]*bilayer|bilayer|"
    r"plasma[\s_-]*membrane|cell[\s_-]*membrane|membrane\w*|transmembrane|vesicle\w*|"
    r"exosome\w*|liposome\w*|micelle\w*|lipid[\s_-]*nanoparticle|lnp|extracellular[\s_-]*vesicle|"
    r"endocytosis|exocytosis|caveola\w*|clathrin"
    r")\b",
    re.IGNORECASE,
)

_CAT_DNA_RNA_CRISPR = re.compile(
    r"\b("
    r"crispr|cas9|cas12\w*|cas13\w*|dcas9|spcas9|sgrna|grna|guide[\s_-]*rna|"
    r"dna|dsdna|ssdna|cdna|rna|mrna|trna|rrna|sirna|shrna|mirna|lncrna|circrna|"
    r"plasmid\w*|vector[\s_-]*map|chromosome\w*|chromatid\w*|chromatin|histone\w*|"
    r"nucleosome\w*|ribosome\w*|ribosomal|polysome\w*|polymerase\w*|helicase\w*|"
    r"topoisomerase\w*|ligase\w*|primase\w*|nuclease\w*|endonuclease\w*|exonuclease\w*|"
    r"transposase\w*|tn5|spliceosome\w*|splicing|transcription\w*|translation\w*|"
    r"replication|nucleotide\w*|nucleoside\w*|base[\s_-]*pair|codon\w*|exon\w*|intron\w*|"
    r"promoter\w*|enhancer\w*|operon\w*|gene\w*|genome\w*|genomic\w*|epigenet\w*|"
    r"telomere\w*|centromere\w*|oligonucleotide\w*|primer\w*|double[\s_-]*helix|nucleic[\s_-]*acid|"
    r"adenine|guanine|cytosine|thymine|uracil|methylcytosine|carboxylcytosine|karyotype\w*|"
    r"vdj[\s_-]*recombination|gene[\s_-]*edit\w*|base[\s_-]*edit\w*|prime[\s_-]*edit\w*|"
    r"atac[\s_-]*seq|chip[\s_-]*seq|pcr|qpcr|rt[\s_-]*pcr"
    r")\b",
    re.IGNORECASE,
)

_CAT_ORGANELLES = re.compile(
    r"\b("
    r"mitochondri\w*|cristae|nucleus|nuclei|nucleol\w*|nuclear[\s_-]*pore|"
    r"nuclear[\s_-]*envelope|nuclear[\s_-]*membrane|golgi|endoplasmic[\s_-]*reticulum|endoplasmatic[\s_-]*reticulum|"
    r"rough[\s_-]*er|smooth[\s_-]*er|lysosom\w*|endosom\w*|peroxisom\w*|chloroplast\w*|"
    r"thylakoid\w*|plastid\w*|vacuole\w*|centrosome\w*|centriole\w*|cytoskeleton\w*|"
    r"microtubule\w*|actin[\s_-]*filament|intermediate[\s_-]*filament|proteasome\w*|"
    r"autophagosome\w*|autophag\w*|phagosome\w*|melanosome\w*|cilia|cilium|flagell\w*|"
    r"organelle\w*|mitotic[\s_-]*spindle|spindle[\s_-]*apparatus|sarcoplasmic"
    r")\b",
    re.IGNORECASE,
)

_CAT_VIRUSES_MICROBES = re.compile(
    r"\b("
    r"virus\w*|viral|virion\w*|capsid\w*|sars\w*|covid\w*|coronavirus\w*|influenza|flu|"
    r"hiv|ebola|marburg|dengue|zika|chikungunya|yellow[\s_-]*fever|west[\s_-]*nile|"
    r"herpes\w*|hepatitis|hpv|papillomavirus|rabies|measles|mumps|rubella|polio\w*|"
    r"pox\w*|mpox|smallpox|rotavirus|norovirus|rsv|enterovirus|rhinovirus|hantavirus|"
    r"lassa|nipah|phage\w*|bacteriophage\w*|aav\d*|adeno[\s_-]*associated|adenovirus\w*|"
    r"lentivirus\w*|retrovirus\w*|baculovirus\w*|bacteri\w*|bacill\w*|coccus|cocci|"
    r"staph\w*|strep\w*|escherichia|e[\s_-]*coli|salmonella|shigella|campylobacter|"
    r"helicobacter|mycobacter\w*|tuberculosis|spirochete\w*|borrelia|treponema|"
    r"vibrio|cholera|pseudomonas|clostridium|klebsiella|listeria|chlamydia|rickettsia|"
    r"lactobacillus|cyanobacter\w*|archaea\w*|microb\w*|microbiome|yeast\w*|"
    r"saccharomyces|candida|cryptococcus|fungi|fungus|fungal|mold|mould|aspergillus|"
    r"hypha\w*|mycelium|spore\w*|parasit\w*|protozoa\w*|amoeba\w*|plasmodium|malaria|"
    r"trypanosom\w*|leishmania\w*|giardia|toxoplasma|cryptosporidium|schistosom\w*|"
    r"helminth\w*|tapeworm\w*|fluke\w*|hookworm\w*|ascaris|filaria\w*|biofilm\w*|"
    r"pathogen\w*|prion\w*|gram[\s_-]*positive|gram[\s_-]*negative"
    r")\b",
    re.IGNORECASE,
)

_CAT_CELLS_IMMUNE = re.compile(
    r"\b("
    r"t[\s_-]*cell\w*|treg\w*|th1|th2|th17|tfh|cd4\w*|cd8\w*|ctl|car[\s_-]*t|"
    r"b[\s_-]*cell\w*|plasma[\s_-]*cell\w*|plasmablast\w*|nk[\s_-]*cell\w*|"
    r"natural[\s_-]*killer|ilc\d*|macrophage\w*|monocyte\w*|neutrophil\w*|"
    r"eosinophil\w*|basophil\w*|mast[\s_-]*cell\w*|granulocyte\w*|dendritic[\s_-]*cell\w*|"
    r"dendritic|langerhans|antigen[\s_-]*presenting|apc|kupffer|lymphocyte\w*|"
    r"leukocyte\w*|myeloid|erythrocyte\w*|red[\s_-]*blood[\s_-]*cell\w*|rbc|"
    r"white[\s_-]*blood[\s_-]*cell\w*|wbc|platelet\w*|thrombocyte\w*|megakaryocyte\w*|"
    r"hematopoiet\w*|neuron\w*|pyramidal|purkinje|interneuron\w*|axon\w*|dendrite\w*|"
    r"synap\w*|astrocyte\w*|microglia\w*|oligodendrocyte\w*|schwann|glia\w*|"
    r"stem[\s_-]*cell\w*|ipsc\w*|esc|hsc|progenitor\w*|blastocyst\w*|oocyte\w*|"
    r"sperm\w*|gamete\w*|zygote\w*|fibroblast\w*|epitheli\w*|endotheli\w*|"
    r"hepatocyte\w*|cardiomyocyte\w*|adipocyte\w*|myocyte\w*|keratinocyte\w*|"
    r"osteoblast\w*|osteoclast\w*|osteocyte\w*|chondrocyte\w*|melanocyte\w*|"
    r"podocyte\w*|pericyte\w*|stromal|enterocyte\w*|goblet[\s_-]*cell|pneumocyte\w*|"
    r"beta[\s_-]*cell|islet[\s_-]*cell|tumor[\s_-]*cell\w*|cancer[\s_-]*cell\w*|"
    r"carcinoma|melanoma|sarcoma|leukemia|lymphoma|glioblastoma|myeloma|"
    r"metastas\w*|apoptosis|apoptotic|necrosis|pyroptosis|ferroptosis|mitosis|meiosis|"
    r"phagocyt\w*|cell[\s_-]*division|cell[\s_-]*cycle|cell[\s_-]*death|organoid\w*|"
    r"spheroid\w*|immune[\s_-]*cell\w*|cytotoxic[\s_-]*cell|helper[\s_-]*cell|"
    r"smooth[\s_-]*muscle[\s_-]*cell|muscle[\s_-]*cell|blood[\s_-]*cell|egg[\s_-]*cell|m[\s_-]*cell|target[\s_-]*cell|cell[\s_-]*line|"
    r"cell[\s_-]*type|eukaryot\w*|prokaryot\w*"
    r")\b",
    re.IGNORECASE,
)

_CAT_CLINICAL_MEDICAL = re.compile(
    r"\b("
    r"patient\w*|doctor\w*|nurse\w*|physician\w*|clinician\w*|surgeon\w*|hospital\w*|"
    r"clinic\w*|ward|icu|ambulance|emergency|clinical[\s_-]*trial|counseling|"
    r"examination|consultation|vaccin\w*|immunization|blood[\s_-]*bag|transfusion|"
    r"iv[\s_-]*drip|drip|infusion|catheter\w*|thermometer\w*|stethoscope\w*|otoscope|"
    r"blood[\s_-]*pressure|sphygmomanometer|oximeter|defibrillator|ventilator|cpap|"
    r"inhaler|nebulizer|pill\w*|tablet\w*|capsule\w*|blister|prescription|medicine\w*|"
    r"medication\w*|pharmacy|bandage\w*|plaster|gauze|crutch\w*|wheelchair|"
    r"stretcher|hospital[\s_-]*bed|face[\s_-]*mask|surgical[\s_-]*mask|respirator|"
    r"ppe|sanitizer|handwash|x[\s_-]*ray|xray|mri|ct[\s_-]*scan|ultrasound|ultrasonic|"
    r"mammogram|ecg|ekg|electrocardiogram|dialysis|surgery|surgical|scalpel|suture|"
    r"pregnan\w*|prenatal|antenatal|postnatal|infant|newborn|pediatric|geriatric|"
    r"elderly|symptom\w*|fever|cough|diarrhea|diabetes|hypertension|asthma|stroke|"
    r"allergy|headache|mental[\s_-]*health|rehabilitation|diagnostic\w*|rapid[\s_-]*test|"
    r"rdt|swab|blood[\s_-]*sample|taking[\s_-]*blood|health[\s_-]*worker|first[\s_-]*aid|"
    r"medical[\s_-]*record|chart[\s_-]*clipboard|telemedicine|quarantine|isolation"
    r")\b",
    re.IGNORECASE,
)

_CAT_ANIMALS_ANATOMY = re.compile(
    r"\b("
    r"mouse|mice|murine|rat|rats|rattus|rodent\w*|hamster|guinea[\s_-]*pig|rabbit\w*|"
    r"zebrafish|danio|fish\w*|drosophila|fruit[\s_-]*fly|fly|flies|c[\s_-]*elegans|"
    r"elegans|nematode\w*|primate\w*|monkey\w*|macaque\w*|chimpanzee|chimp|gorilla|ape|"
    r"alpaca|llama|camel|pig|pigs|porcine|swine|cow|cattle|bovine|sheep|ovine|goat|"
    r"horse|equine|dog|canine|cat|feline|ferret|bat|bats|elk|deer|bear|wolf|fox|lion|tiger|elephant|whale|dolphin|seal|penguin|duck|goose|rooster|turkey|donkey|boar|hedgehog|squirrel|raccoon|kangaroo|koala|giraffe|zebra|panda|lemur|baboon|marmoset|gerbil|vole|alligator|crocodile|gecko|tortoise|toad|newt|salmon|trout|clam|oyster|cockroach|cricket|grasshopper|mantis|dragonfly|wasp|termite|aphid|ladybug|caterpillar|larva\w*|bird\w*|chicken|chick|quail|"
    r"zebra[\s_-]*finch|pigeon|owl|frog\w*|xenopus|tadpole|axolotl|salamander|lizard|"
    r"snake|turtle|shark|octopus|squid|crab|lobster|shrimp|bee|honeybee|ant|beetle|"
    r"butterfly|moth|mosquito\w*|aedes|anopheles|culex|tick|ticks|flea|louse|sandfly|"
    r"tsetse|triatomine|spider|scorpion|snail|worm\w*|planaria\w*|hydra|coral|jellyfish|"
    r"urchin|starfish|plant\w*|arabidopsis|leaf|leaves|flower\w*|petal|root\w*|seed\w*|"
    r"tree\w*|moss|fern|algae|alga|wheat|corn|maize|rice|tobacco|tomato|soybean|crop|"
    r"brain\w*|cortex|cortical|cerebellum|hippocampus|amygdala|thalamus|hypothalamus|"
    r"brainstem|spinal[\s_-]*cord|nerve\w*|heart\w*|cardiac|aorta|ventricle|atrium|"
    r"lung\w*|pulmonary|alveol\w*|bronch\w*|trachea|diaphragm|liver|hepatic|gallbladder|"
    r"kidney\w*|renal|nephron\w*|glomerul\w*|pancreas|pancreatic|stomach|gastric|"
    r"esophagus|gut|intestin\w*|colon|bowel|cecum|duodenum|rectum|spleen|splenic|"
    r"thymus|lymph[\s_-]*node|lymphatic|tonsil|eye\w*|retina\w*|cornea|lens|optic|"
    r"ear\w*|cochlea|nose|nasal|sinus|mouth|oral|tongue|tooth|teeth|dental|pharynx|"
    r"larynx|skin|epidermis|dermis|hair[\s_-]*follicle|nail|bone\w*|femur|tibia|humerus|"
    r"skull|cranium|skeleton|skeletal|spine|vertebra\w*|ribcage|pelvis|joint|knee|"
    r"cartilage|muscle\w*|tendon|ligament|blood[\s_-]*vessel|artery|arteries|vein\w*|"
    r"capillary|capillaries|vascul\w*|circulatory|uterus|uterine|ovary|ovaries|fallopian|"
    r"placenta|fetus|foetus|embryo\w*|testis|testes|prostate|mammary|breast|thyroid|"
    r"parathyroid|adrenal|pituitary|pineal|bladder|ureter|urethra|adipose|tissue\w*|"
    r"organ\w*|anatom\w*|human[\s_-]*body|torso|hand|foot|head|neck|arm|leg|tumor|tumour|"
    r"lesion|polyp|ulcer|biopsy|histolog\w*|mucosal|mucosa|villus|villi|crypt"
    r")\b",
    re.IGNORECASE,
)

_CAT_SIGNALING_ARROWS = re.compile(
    r"\b("
    r"arrow\w*|pathway\w*|signaling|signalling|cascade|inhibition|inhibit\w*|"
    r"activation|activate|phosphorylat\w*|dephosphorylat\w*|ubiquitinat\w*|sumoylat\w*|"
    r"cleavage|feedback|cycle|timeline|workflow|pipeline|flowchart|network|"
    r"compartment\w*|background|bracket|brace|divider|border|frame|graph\w*|chart\w*|"
    r"plot\w*|histogram|boxplot|violin[\s_-]*plot|heatmap|volcano|venn|roc[\s_-]*curve|"
    r"kaplan|forest[\s_-]*plot|phylogen\w*|cladogram|dendrogram|matrix|blosum|"
    r"biohazard|hazard\w*|warning|caution|danger|alert|radiation|radioactive|laser|"
    r"toxic\w*|flammable|explosive|corrosive|oxidiz\w*|oxidis\w*|irritant|cryogenic|"
    r"nfpa|safety|symbol\w*|shape\w*|check\w*|cross|lightning|bolt|clock|timer|"
    r"calendar|star|burst|spark|explosion|shield|lock|computer|laptop|server|cpu|gpu|"
    r"workstation|supercomputer|screen|hdd|database|cloud|fastq|bam|vcf|metromap|"
    r"differential[\s_-]*gene|acute|chronic|harmful|hot[\s_-]*surface|electrical|trip|"
    r"uv[\s_-]*text|ecotoxic|peroxide|gas[\s_-]*under"
    r")\b",
    re.IGNORECASE,
)

_CAT_PROTEINS_MOLECULES = re.compile(
    r"\b("
    r"protein\w*|enzyme\w*|kinase\w*|phosphatase\w*|protease\w*|peptidase\w*|"
    r"synthase\w*|synthetase\w*|reductase\w*|dehydrogenase\w*|transferase\w*|"
    r"hydrolase\w*|isomerase\w*|lyase\w*|oxidase\w*|catalase|peroxidase|chaperone\w*|"
    r"cytokine\w*|chemokine\w*|interleukin\w*|il[\s_-]*\d+|interferon\w*|ifn\w*|"
    r"tnf\w*|tgf\w*|vegf\w*|egf\w*|fgf\w*|pdgf\w*|igf\w*|growth[\s_-]*factor|"
    r"hormone\w*|insulin|glucagon|cortisol|estrogen|testosterone|adrenaline|epinephrine|"
    r"dopamine|serotonin|acetylcholine|gaba|glutamate|neurotransmitter\w*|ligand\w*|"
    r"peptide\w*|polypeptide\w*|amino[\s_-]*acid\w*|alanine|arginine|asparagine|"
    r"aspartate|aspartic|cysteine|glutamine|glycine|histidine|isoleucine|leucine|"
    r"lysine|methionine|phenylalanine|proline|serine|threonine|tryptophan|tyrosine|"
    r"valine|lipid\w*|fatty[\s_-]*acid|cholesterol|steroid\w*|triglyceride|ceramide|"
    r"carbohydrate\w*|sugar\w*|glucose|fructose|galactose|sucrose|glycogen|glycan\w*|"
    r"proteoglycan\w*|collagen|elastin|fibrin\w*|fibronectin|laminin|hemoglobin|"
    r"myoglobin|albumin|ferritin|ubiquitin|complement|coagulation|thrombin|plasmin|"
    r"atp|adp|amp|gtp|gdp|nad\w*|fad\w*|coa|camp|cgmp|small[\s_-]*molecule|compound\w*|"
    r"molecule\w*|molecular|chemical\w*|chem|drug\w*|inhibitor\w*|agonist\w*|antagonist\w*|"
    r"substrate\w*|cofactor\w*|metabolite\w*|vitamin\w*|calcium|sodium|potassium|"
    r"magnesium|zinc|iron|oxygen|carbon|nitrogen|hydrogen|phosphate|sulfate|water|"
    r"h2o|co2|o2|ros|nitric[\s_-]*oxide|benzene|polymer\w*|nanoparticle\w*|bead\w*|"
    r"crystal\w*|monomer\w*|dimer\w*|trimer\w*|tetramer\w*|complex|domain|subunit|"
    r"alpha[\s_-]*helix|beta[\s_-]*sheet|backbone|noh|hydroxyl|carboxyl|methyl|acetyl|"
    r"sulfhydryl|amine|ester|ether|ketone|aldehyde|alkane|alkene|aromatic|cation|anion|"
    r"ion\b|ions\b|proton|electron|atom\w*"
    r")\b",
    re.IGNORECASE,
)


def classify_visual_category(
    source: str,
    upstream_category: str,
    title: str,
    tags: Optional[List[str]] = None,
) -> str:
    """Deterministically assign every icon to 1 of 10 intuitive scientist visual categories.
    Never returns None or an empty string.
    """
    src = (source or "").strip().lower()
    up_cat = (upstream_category or "").strip()
    up_cat_l = up_cat.lower().replace("-", "_").replace(" ", "_")
    title_text = (title or "").strip()
    tag_text = " ".join(str(t) for t in (tags or []) if not str(t).startswith("doi:"))
    # Prioritize title text first so noisy upstream tags don't override obvious icon identity
    primary_text = f"{title_text} {up_cat}".strip()
    full_text = f"{title_text} {up_cat} {tag_text}".strip()

    # --- Source-specific high-confidence overrides first ---
    if src == "healthicons":
        if up_cat_l == "body":
            if _CAT_RECEPTORS_MEMBRANES.search(title_text):
                return "receptors-membranes"
            if _CAT_CELLS_IMMUNE.search(title_text):
                return "cells-immune"
            if _CAT_DNA_RNA_CRISPR.search(title_text):
                return "dna-rna-crispr"
            if _CAT_PROTEINS_MOLECULES.search(title_text):
                return "proteins-molecules"
            return "animals-anatomy"
        if up_cat_l == "blood":
            if re.search(r"\b(cell|rbc|platelet|erythrocyte|leukocyte|lymphocyte)\b", title_text, re.I):
                return "cells-immune"
            return "clinical-medical"
        if up_cat_l == "zoonoses":
            if _CAT_VIRUSES_MICROBES.search(title_text):
                return "viruses-microbes"
            return "animals-anatomy"
        if up_cat_l in ("graphs", "symbols"):
            if _CAT_CELLS_IMMUNE.search(title_text):
                return "cells-immune"
            if _CAT_LABWARE_STRICT.search(title_text):
                return "labware-assays"
            if _CAT_DNA_RNA_CRISPR.search(title_text):
                return "dna-rna-crispr"
            if _CAT_VIRUSES_MICROBES.search(title_text):
                return "viruses-microbes"
            if re.search(r"^(heart|brain|lungs?|liver|kidney|stomach|eye)$", title_text, re.I):
                return "animals-anatomy"
            return "signaling-arrows"
        if up_cat_l in ("diagnostics", "devices"):
            if _CAT_LABWARE_STRICT.search(title_text) or re.search(r"\b(tube|vial|sample|test[\s_-]*kit)\b", title_text, re.I):
                return "labware-assays"
            return "clinical-medical"
        if up_cat_l in ("conditions", "medications", "ppe", "specialties", "people"):
            if _CAT_VIRUSES_MICROBES.search(title_text) and up_cat_l == "conditions" and re.search(r"\b(virus|bacteria|malaria|parasite|fung)\b", title_text, re.I):
                return "viruses-microbes"
            return "clinical-medical"

    if src == "reactome":
        if up_cat_l == "arrow" or up_cat_l == "background":
            return "signaling-arrows"
        if up_cat_l in ("receptor", "transporter"):
            return "receptors-membranes"
        if up_cat_l == "human_tissue":
            return "animals-anatomy"
        if up_cat_l == "cell_type":
            return "cells-immune"
        if up_cat_l == "cell_element":
            if _CAT_DNA_RNA_CRISPR.search(title_text):
                return "dna-rna-crispr"
            if _CAT_RECEPTORS_MEMBRANES.search(title_text):
                return "receptors-membranes"
            if re.search(r"\b(antigen|ligand|peptide|cytokine|protein)\b", title_text, re.I):
                return "proteins-molecules"
            return "organelles"
        if up_cat_l == "therapeutic":
            if _CAT_RECEPTORS_MEMBRANES.search(title_text):
                return "receptors-membranes"
            if _CAT_DNA_RNA_CRISPR.search(title_text):
                return "dna-rna-crispr"
            if _CAT_CLINICAL_MEDICAL.search(title_text):
                return "clinical-medical"
            return "proteins-molecules"
        if up_cat_l in ("protein", "compound"):
            if _CAT_DNA_RNA_CRISPR.search(title_text):
                return "dna-rna-crispr"
            if _CAT_RECEPTORS_MEMBRANES.search(title_text):
                return "receptors-membranes"
            if _CAT_VIRUSES_MICROBES.search(title_text):
                return "viruses-microbes"
            return "proteins-molecules"

    # --- General cross-source title-first precision rules (Bioicons, NIAID, SciDraw) ---
    # 1. Labware & Assays (checked early so "PCR machine", "DNA sequencer", "microscope" stay labware)
    if _CAT_LABWARE_STRICT.search(title_text) or re.search(r"\b(syringes?|needles?|tubes?|vials?|flasks?|beakers?|dishes?)\b", title_text, re.I):
        if src == "healthicons" or re.search(r"\b(vaccine|patient|clinical|hospital|blood[\s_-]*bag)\b", title_text, re.I):
            return "clinical-medical"
        return "labware-assays"

    # 2. Viruses & Microbes (high-specificity pathogens)
    if _CAT_VIRUSES_MICROBES.search(title_text):
        return "viruses-microbes"

    # 3. Receptors, Antibodies & Membranes (checked before cells-immune so "T-cell receptor" -> receptors-membranes)
    if _CAT_RECEPTORS_MEMBRANES.search(title_text):
        return "receptors-membranes"

    # 4. DNA, RNA & CRISPR (including ribosome, plasmid, chromosome, histone, polymerase)
    if _CAT_DNA_RNA_CRISPR.search(title_text):
        return "dna-rna-crispr"

    # 5. Organelles
    if _CAT_ORGANELLES.search(title_text):
        return "organelles"

    # 6. Cells & Immune
    if _CAT_CELLS_IMMUNE.search(title_text):
        return "cells-immune"

    # 7. Clinical & Medical
    if _CAT_CLINICAL_MEDICAL.search(title_text):
        return "clinical-medical"

    # 8. Animals & Anatomy / Organs / Plants
    if _CAT_ANIMALS_ANATOMY.search(title_text):
        return "animals-anatomy"

    # 9. Pathways, Graphs, Safety & Schematic Symbols
    if _CAT_SIGNALING_ARROWS.search(title_text):
        return "signaling-arrows"

    # 10. Proteins, Enzymes, Amino Acids & Small Molecules
    if _CAT_PROTEINS_MOLECULES.search(title_text):
        return "proteins-molecules"

    # --- Upstream folder/category deterministic mapping ---
    UPSTREAM_MAP: Dict[str, str] = {
        # Bioicons categories
        "blood_immunology": "cells-immune",
        "cell_types": "cells-immune",
        "cell_lines": "cells-immune",
        "oncology": "cells-immune",
        "neuroscience": "cells-immune",
        "cell_membrane": "receptors-membranes",
        "receptors_channels": "receptors-membranes",
        "nucleic_acids": "dna-rna-crispr",
        "genetics": "dna-rna-crispr",
        "genomics": "dna-rna-crispr",
        "epigenetics": "dna-rna-crispr",
        "intracellular_components": "organelles",
        "microbiology": "viruses-microbes",
        "viruses": "viruses-microbes",
        "parasites": "viruses-microbes",
        "animals": "animals-anatomy",
        "human_physiology": "animals-anatomy",
        "tissues": "animals-anatomy",
        "plants_algae": "animals-anatomy",
        "extracellular_matrix": "animals-anatomy",
        "lab_apparatus": "labware-assays",
        "cell_culture": "labware-assays",
        "procedures": "labware-assays",
        "imaging": "labware-assays",
        "chemistry": "proteins-molecules",
        "amino_acids": "proteins-molecules",
        "peptides": "proteins-molecules",
        "molecular_modelling": "proteins-molecules",
        "molecular_biology": "proteins-molecules",
        "nanotechnology": "proteins-molecules",
        "scientific_graphs": "signaling-arrows",
        "safety_symbols": "signaling-arrows",
        "general_items": "signaling-arrows",
        "chemo__and_bioinformatics": "signaling-arrows",
        "computer_hardware": "signaling-arrows",
        "people_other": "clinical-medical",
        # SciDraw categories
        "cell": "cells-immune",
        "mouse": "animals-anatomy",
        "rat": "animals-anatomy",
        "human": "animals-anatomy",
        "fish": "animals-anatomy",
        "drosophila": "animals-anatomy",
        "bird": "animals-anatomy",
        # NIAID BioArt categories
        "cells_and_organelles": "cells-immune",
        "cell_scenes": "cells-immune",
        "cellular_processes": "cells-immune",
        "proteins": "proteins-molecules",
        "molecules": "proteins-molecules",
        "bacteria": "viruses-microbes",
        "fungi": "viruses-microbes",
        "anatomy": "animals-anatomy",
        "anatomical_systems": "animals-anatomy",
        "arthropods": "animals-anatomy",
        "plants": "animals-anatomy",
        "other_organisms": "animals-anatomy",
        "equipment": "labware-assays",
        "lab_equipment": "labware-assays",
        "labware": "labware-assays",
        "techniques": "labware-assays",
        "people": "clinical-medical",
        "data_visualization": "signaling-arrows",
        "shapes": "signaling-arrows",
        "line_art": "signaling-arrows",
        "environments": "signaling-arrows",
    }

    if up_cat_l in UPSTREAM_MAP:
        return UPSTREAM_MAP[up_cat_l]
    # NIAID skin-tone anatomical figure categories ("Type 1 – Pale", ..., "Type 6 – Dark")
    if up_cat_l.startswith("type_") and src == "niaid_bioart":
        return "clinical-medical"

    # Fallback scan on full_text (including ontology tags/keywords)
    for rx, cat in (
        (_CAT_LABWARE_STRICT, "labware-assays"),
        (_CAT_VIRUSES_MICROBES, "viruses-microbes"),
        (_CAT_RECEPTORS_MEMBRANES, "receptors-membranes"),
        (_CAT_DNA_RNA_CRISPR, "dna-rna-crispr"),
        (_CAT_ORGANELLES, "organelles"),
        (_CAT_CELLS_IMMUNE, "cells-immune"),
        (_CAT_CLINICAL_MEDICAL, "clinical-medical"),
        (_CAT_ANIMALS_ANATOMY, "animals-anatomy"),
        (_CAT_SIGNALING_ARROWS, "signaling-arrows"),
        (_CAT_PROTEINS_MOLECULES, "proteins-molecules"),
    ):
        if rx.search(full_text):
            return cat

    # Absolute deterministic fallback (0% null)
    if src == "scidraw":
        return "labware-assays"
    if src == "niaid_bioart":
        return "animals-anatomy"
    if src == "healthicons":
        return "clinical-medical"
    if src == "reactome":
        return "proteins-molecules"
    return "signaling-arrows"
