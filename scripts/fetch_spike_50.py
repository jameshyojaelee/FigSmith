#!/usr/bin/env python3
"""Fetch a clean, stratified 50-icon mixed-source spike corpus (+ 4 adversarial negative tests)
across 5 live open biological SVG sources for FigSmith Phase-0 visual cohesion verification.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

OUT_DIR = Path("/Users/hyojaelee/Projects/FigSmith/spike/raw")
OUT_DIR.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "FigSmith-Spike/0.1 (MIT; Bio for Humanity)"}


def fetch_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_json(url: str, timeout: int = 20):
    return json.loads(fetch_bytes(url, timeout=timeout).decode("utf-8"))


def save_svg(filename: str, data: bytes) -> str:
    p = OUT_DIR / filename
    p.write_bytes(data)
    return filename


def bioicon_url(entry: dict) -> str:
    author = entry["author"].replace(" ", "_")
    path = f"{entry['license']}/{entry['category']}/{author}/{entry['name']}.svg"
    encoded = urllib.parse.quote(path, safe="/")
    return f"https://raw.githubusercontent.com/duerrsimon/bioicons/main/static/icons/{encoded}"


def fetch_niaid_bioart(target_n: int = 10):
    """Fetch Public Domain Collection-1 biological SVGs from NIAID BioArt detail pages."""
    # Curated diverse IDs across immunology, cells, microbes, labware, anatomy
    candidate_ids = [
        610, 720, 985, 501, 505, 510, 515, 525, 530, 540, 550, 560, 570, 580, 590,
        600, 620, 630, 640, 650, 660, 670, 680, 690, 705, 715, 730, 750, 780, 800, 840, 880, 920, 950,
    ]
    out = []
    for bid in candidate_ids:
        if len(out) >= target_n:
            break
        try:
            html = fetch_bytes(f"https://bioart.niaid.nih.gov/bioart/{bid}", timeout=12).decode("utf-8", "ignore")
            if "Human Reference Atlas" in html:
                continue
            m_title = re.search(r'"title":"([^"]{2,60})"', html) or re.search(r'\\"title\\":\\"([^\\]{2,60})\\"', html)
            title = m_title.group(1).strip() if m_title else f"BioArt {bid}"
            m_svg = re.search(r'\\?"SVG\\?":\s*(\d+)', html)
            if not m_svg:
                continue
            file_id = m_svg.group(1)
            svg_bytes = fetch_bytes(f"https://bioart.niaid.nih.gov/api/bioarts/{bid}/files/{file_id}", timeout=15)
            if b"<svg" not in svg_bytes and b":svg" not in svg_bytes:
                continue
            if b"<image" in svg_bytes or len(svg_bytes) > 600_000:
                continue
            fname = save_svg(f"niaid_{bid}.svg", svg_bytes)
            out.append({
                "file": fname,
                "meta": {
                    "id": f"niaid_{bid}",
                    "title": title[:24],
                    "source": "niaid_bioart",
                    "source_url": f"https://bioart.niaid.nih.gov/bioart/{bid}",
                    "author": "NIAID Visual & Medical Arts",
                    "raw_license": "US-Gov-PD",
                    "collection": "NIAID Visual & Medical Arts",
                    "category": "Immunology_CellBio",
                    "prior_modifications": ["Ingested verbatim from NIAID BioArt"],
                },
            })
            print(f"  [NIAID {len(out)}/{target_n}] #{bid} {title} ({len(svg_bytes)} B)")
        except Exception as e:
            print(f"  [NIAID skip #{bid}] {e}")
    return out


def fetch_reactome(target_n: int = 10):
    """Fetch ultra-clean single-artist Reactome v99 CC-BY-4.0 SVGs."""
    out = []
    try:
        # Query ContentService icon search across diverse categories
        queries = ["cell", "receptor", "antibody", "dna", "mitochondria", "nucleus", "virus", "protein", "membrane", "ribosome"]
        seen = set()
        for q in queries:
            if len(out) >= target_n:
                break
            url = f"https://reactome.org/ContentService/search/query?query={urllib.parse.quote(q)}&types=Icon&cluster=true"
            data = fetch_json(url, timeout=15)
            for grp in data.get("results", []):
                for entry in grp.get("entries", []):
                    stid = entry.get("stId", "")
                    if not stid.startswith("R-ICO-") or stid in seen:
                        continue
                    seen.add(stid)
                    name = re.sub(r"<[^>]+>", "", entry.get("name", stid)).strip()
                    try:
                        svg_bytes = fetch_bytes(f"https://download.reactome.org/99/icons/svg/{stid}.svg", timeout=12)
                        if b"<svg" not in svg_bytes or b"<image" in svg_bytes:
                            continue
                        fname = save_svg(f"reactome_{stid}.svg", svg_bytes)
                        out.append({
                            "file": fname,
                            "meta": {
                                "id": f"reactome_{stid.lower().replace('-', '_')}",
                                "title": name[:24],
                                "source": "reactome",
                                "source_url": f"https://reactome.org/icon-lib/{stid}",
                                "author": "Reactome Icon Library",
                                "raw_license": "CC-BY-4.0",
                                "collection": "Reactome v99",
                                "category": "Pathway_Molecular",
                                "prior_modifications": ["Ingested verbatim from Reactome v99"],
                            },
                        })
                        print(f"  [REACT {len(out)}/{target_n}] {stid} {name} ({len(svg_bytes)} B)")
                        break
                    except Exception:
                        continue
                if len(out) >= target_n:
                    break
    except Exception as e:
        print(f"  [REACT err] {e}")
    return out


def fetch_bioicons_groups(n_servier: int = 10, n_community: int = 10):
    """Fetch 10 Servier CC-BY-3.0 + 10 Community CC0/MIT/DBCLS + 3 real adversarial negatives."""
    icons = fetch_json("https://raw.githubusercontent.com/duerrsimon/bioicons/main/static/icons/icons.json", timeout=20)

    def pick_from(candidates, target_n, source_tag):
        picked = []
        used_cats = set()
        # First pass: maximize category diversity
        for pass_idx in range(2):
            for e in candidates:
                if len(picked) >= target_n:
                    break
                if pass_idx == 0 and e["category"] in used_cats:
                    continue
                if any(p["meta"]["id"] == f"{source_tag}_{e['name'].lower()}" for p in picked):
                    continue
                # Skip chemistry CPK / brand / huge names
                if e["category"] in ("Machine_Learning", "Amino-Acids", "Cheminformatics"):
                    continue
                try:
                    svg_bytes = fetch_bytes(bioicon_url(e), timeout=12)
                    if b"<svg" not in svg_bytes or b"<image" in svg_bytes or len(svg_bytes) > 250_000:
                        continue
                    safe_id = re.sub(r"[^a-z0-9_]+", "_", f"{source_tag}_{e['name']}".lower()).strip("_")
                    fname = save_svg(f"{safe_id}.svg", svg_bytes)
                    used_cats.add(e["category"])
                    picked.append({
                        "file": fname,
                        "meta": {
                            "id": safe_id,
                            "title": e["name"].replace("_", " ").replace("-", " ")[:24],
                            "source": source_tag,
                            "source_url": bioicon_url(e),
                            "author": e["author"],
                            "raw_license": e["license"],
                            "collection": "Bioicons",
                            "category": e["category"],
                            "prior_modifications": ["Ingested verbatim from Bioicons"],
                        },
                    })
                    print(f"  [{source_tag} {len(picked)}/{target_n}] {e['name']} ({e['author']}, {e['license']}, {len(svg_bytes)} B)")
                except Exception as ex:
                    print(f"  [{source_tag} skip {e['name']}] {ex}")
        return picked

    servier_cands = [
        e for e in icons
        if e["author"] == "Servier"
        and e["category"] in ("Blood_Immunology", "Intracellular_components", "Cell_membrane", "Lab_apparatus", "Human_physiology", "Microbiology", "Nucleic_acids", "Animals", "Genetics", "Oncology")
    ]
    community_cands = [
        e for e in icons
        if e["license"] in ("cc-0", "mit", "cc-by-4.0")
        and e["author"] not in ("Servier", "Facebook", "Google", "Jupyter")
        and e["category"] in ("Blood_Immunology", "Intracellular_components", "Cell_membrane", "Lab_apparatus", "Microbiology", "Nucleic_acids", "Genetics", "Animals", "Human_physiology")
    ]

    servier = pick_from(servier_cands, n_servier, "bioicons_servier")
    community = pick_from(community_cands, n_community, "bioicons_community")

    # Fetch 3 REAL adversarial negative test files from Bioicons!
    negatives = []
    sa_icon = next((e for e in icons if e["license"] == "cc-by-sa-4.0"), None)
    if sa_icon:
        b = fetch_bytes(bioicon_url(sa_icon))
        fn = save_svg("neg_cc_by_sa.svg", b)
        negatives.append({
            "file": fn,
            "expect_reject": True,
            "meta": {
                "id": "neg_cc_by_sa",
                "title": sa_icon["name"],
                "source": "bioicons_community",
                "source_url": bioicon_url(sa_icon),
                "author": sa_icon["author"],
                "raw_license": sa_icon["license"],
                "collection": "Bioicons",
                "category": sa_icon["category"],
                "prior_modifications": [],
            },
        })
    tm_icon = next((e for e in icons if e["name"] == "PyTorch"), None)
    if tm_icon:
        b = fetch_bytes(bioicon_url(tm_icon))
        fn = save_svg("neg_trademark_pytorch.svg", b)
        negatives.append({
            "file": fn,
            "expect_reject": True,
            "meta": {
                "id": "PyTorch",
                "title": "PyTorch",
                "source": "bioicons_community",
                "source_url": bioicon_url(tm_icon),
                "author": tm_icon["author"],
                "raw_license": tm_icon["license"],
                "collection": "Bioicons",
                "category": tm_icon["category"],
                "prior_modifications": [],
            },
        })
    raster_icon = next((e for e in icons if e["name"] == "Chromatin_structure" and e["author"] == "DBCLS"), None)
    if raster_icon:
        b = fetch_bytes(bioicon_url(raster_icon))
        fn = save_svg("neg_embedded_raster_dbcls.svg", b)
        negatives.append({
            "file": fn,
            "expect_reject": True,
            "meta": {
                "id": "neg_embedded_raster",
                "title": "Chromatin Structure",
                "source": "bioicons_community",
                "source_url": bioicon_url(raster_icon),
                "author": "DBCLS",
                "raw_license": raster_icon["license"],
                "collection": "Bioicons",
                "category": raster_icon["category"],
                "prior_modifications": [],
            },
        })

    return servier, community, negatives


def fetch_healthicons_and_scidraw(n_health: int = 5, n_scidraw: int = 5):
    """Fetch 5 CC0 Health Icons (filled) + 5 SciDraw CC0/CC-BY-4.0 vectors."""
    out = []
    hi_paths = [
        ("body", "dna"),
        ("devices", "syringe"),
        ("body", "lungs"),
        ("body", "kidneys"),
        ("diagnostics", "malaria-microscope"),
        ("diagnostics", "biopsy"),
    ]
    hi_count = 0
    for cat, name in hi_paths:
        if hi_count >= n_health:
            break
        url = f"https://raw.githubusercontent.com/resolvetosavelives/healthicons/main/public/icons/svg/filled/{cat}/{name}.svg"
        try:
            svg_bytes = fetch_bytes(url, timeout=12)
            if b"<svg" not in svg_bytes:
                continue
            fname = save_svg(f"healthicons_{name}.svg", svg_bytes)
            out.append({
                "file": fname,
                "meta": {
                    "id": f"healthicons_{name.replace('-', '_')}",
                    "title": name.replace("_", " ").replace("-", " ").title()[:24],
                    "source": "healthicons",
                    "source_url": url,
                    "author": "Health Icons (Resolve to Save Lives)",
                    "raw_license": "CC0-1.0",
                    "collection": "Health Icons Filled",
                    "category": cat,
                    "prior_modifications": ["Ingested verbatim from Health Icons"],
                },
            })
            hi_count += 1
            print(f"  [HLTH {hi_count}/{n_health}] {cat}/{name} ({len(svg_bytes)} B)")
        except Exception as e:
            print(f"  [HLTH skip {name}] {e}")

    # SciDraw: vector drawings from public REST API (field = image_url)
    sd_count = 0
    try:
        drawings = fetch_json("https://scidraw.io/api/v1/drawings/?limit=40", timeout=15)
        items = drawings.get("results", drawings) if isinstance(drawings, dict) else drawings
        used_cats = set()
        for item in items:
            if sd_count >= n_scidraw:
                break
            if not item.get("is_vector"):
                continue
            cat = str(item.get("category_name") or "Biology")
            if cat in used_cats and len(used_cats) < 4:
                continue
            svg_url = item.get("image_url") or ""
            svg_url = svg_url.replace("http://scidraw.io/", "https://scidraw.io/")
            if not svg_url.lower().endswith(".svg"):
                continue
            try:
                svg_bytes = fetch_bytes(svg_url, timeout=12)
                if b"<svg" not in svg_bytes or b"<image" in svg_bytes or len(svg_bytes) > 350_000:
                    continue
                did = str(item.get("id", sd_count))[:8]
                title = str(item.get("name") or f"SciDraw {did}").strip()
                lic = str(item.get("license") or "CC-BY-4.0")
                author_obj = item.get("primary_author") or {}
                author_name = author_obj.get("full_name", "SciDraw Contributor") if isinstance(author_obj, dict) else "SciDraw Contributor"
                fname = save_svg(f"scidraw_{did}.svg", svg_bytes)
                used_cats.add(cat)
                out.append({
                    "file": fname,
                    "meta": {
                        "id": f"scidraw_{did}",
                        "title": title.title()[:24],
                        "source": "scidraw",
                        "source_url": svg_url,
                        "author": author_name,
                        "raw_license": lic,
                        "collection": "SciDraw",
                        "category": cat,
                        "prior_modifications": ["Ingested verbatim from SciDraw"],
                    },
                })
                sd_count += 1
                print(f"  [SCIDW {sd_count}/{n_scidraw}] #{did} {title} ({lic}, {len(svg_bytes)} B)")
            except Exception as e:
                print(f"  [SCIDW skip] {e}")
    except Exception as e:
        print(f"  [SCIDW api err] {e}")
    return out


def main():
    print("Fetching 50-icon mixed-source spike across 5 open biological SVG repositories...")
    niaid = fetch_niaid_bioart(10)
    reactome = fetch_reactome(10)
    servier, community, negatives = fetch_bioicons_groups(10, 10)
    hi_sd = fetch_healthicons_and_scidraw(5, 5)

    # Top up to exact 50 clean icons if any source returned slightly fewer (e.g., if SciDraw API schema differs)
    clean = niaid + reactome + servier + community + hi_sd
    if len(clean) < 50:
        need = 50 - len(clean)
        print(f"Topping up {need} extra clean icons from NIAID/Bioicons...")
        extra_serv, extra_comm, _ = fetch_bioicons_groups(need, 0)
        seen_ids = {x["meta"]["id"] for x in clean}
        for x in extra_serv + extra_comm:
            if x["meta"]["id"] not in seen_ids and len(clean) < 50:
                clean.append(x)
                seen_ids.add(x["meta"]["id"])
    clean = clean[:50]

    # Add synthetic 1.4 KB pure-SVG <use> Billion-Laughs bomb as 4th adversarial negative test
    bomb = ['<svg xmlns="http://www.w3.org/2000/svg"><defs><g id="g0"><circle cx="5" cy="5" r="4"/></g>']
    for i in range(1, 22):
        bomb.append(f'<g id="g{i}"><use href="#g{i-1}"/><use href="#g{i-1}"/></g>')
    bomb.append('</defs><use href="#g21"/></svg>')
    bomb_fn = save_svg("neg_use_bomb.svg", "".join(bomb).encode("utf-8"))
    negatives.append({
        "file": bomb_fn,
        "expect_reject": True,
        "meta": {
            "id": "neg_use_billion_laughs",
            "title": "SVG Use Bomb",
            "source": "synthetic_security_test",
            "source_url": "local://test",
            "author": "RedTeam",
            "raw_license": "CC0-1.0",
            "collection": None,
            "category": "Security",
            "prior_modifications": [],
        },
    })

    manifest = clean + negatives
    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done! Saved {len(clean)} clean icons + {len(negatives)} adversarial negatives -> {manifest_path}")


if __name__ == "__main__":
    main()
