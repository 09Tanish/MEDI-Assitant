"""
Phase 18C: discover permitted public-domain pages that answer missing coverage dimensions, and write manifests.

The tool *describes* pages; it does not store them. It fetches a topic's landing page through the project's
SSRF-checked fetcher (`acquisition.fetch`, exact host allow-list), follows only links on the same topic path (two
levels at most, a bounded number of pages per topic), extracts the sections with the same extractor that acquisition
uses, and measures which condition x dimension cells each page would complete under the unchanged Phase 18 coverage
definition (`profiles.condition_profiles`). A page is proposed only if it would complete at least one cell that is
missing or partial today. The text itself is stored later by `flask preventvital knowledge acquire`, which
re-fetches, checksums and screens every page.

Topic assignment is by the publisher's own URL path (for example `/diabetes/about/gestational-diabetes.html` ->
`gestational_diabetes`). Pages whose path names no condition on a mixed-topic site are skipped instead of guessed.
Health-professional (`/hcp/`), public-health-practice (`/php/`), Spanish-language, toolkit and campaign pages are
excluded: the corpus is patient education.

Licensing basis (recorded on every record; [LEGAL] confirmation pending as in earlier phases):
  * CDC: public domain (US federal work) with listed third-party exceptions; text only.
  * NCI (cancer.gov): "free of copyright"; credit the National Cancer Institute; text only, graphics excluded.
  * NIDDK: copyright free per niddk.nih.gov/copyright; pages carrying their own copyright line are refused.

Usage:  PYTHONPATH=. python tools/discover_phase18c_sources.py --out knowledge/manifests/phase18c_public_sources.json
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from pathlib import Path

from preventvital.knowledge.acquisition import AcquisitionError, extract_html, fetch
from preventvital.knowledge.profiles import CONDITIONS, condition_profiles, _load_corpus

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "knowledge" / "manifests"

# CDC topic sites: slug -> default corpus topics ([] = mixed-topic site, keyword match required).
CDC_SITES: dict[str, list[str]] = {
    "stroke": ["stroke"],
    "heart-disease": ["heart_disease"],
    "high-blood-pressure": ["hypertension"],
    "cholesterol": ["cholesterol"],
    "diabetes": ["diabetes"],
    "kidney-disease": ["chronic_kidney_disease"],
    "obesity": ["obesity"],
    "copd": ["copd"],
    "asthma": ["asthma"],
    "breast-cancer": ["breast_cancer"],
    "cervical-cancer": ["cervical_cancer"],
    "colorectal-cancer": ["colorectal_cancer"],
    "lung-cancer": ["lung_cancer"],
    "prostate-cancer": ["prostate_cancer"],
    "ovarian-cancer": ["ovarian_cancer"],
    "skin-cancer": ["skin_cancer"],
    "uterine-cancer": ["uterine_cancer"],
    "liver-cancer": ["liver_cancer"],
    "kidney-cancer": ["kidney_cancer"],
    "hpv": ["hpv"],
    "hepatitis-b": ["hepatitis_b_c"],
    "hepatitis-c": ["hepatitis_b_c"],
    "epilepsy": ["epilepsy"],
    "alzheimers-dementia": ["dementia"],
    "lupus": ["lupus"],
    "sickle-cell": ["sickle_cell_disease"],
    "thalassemia": ["thalassemia"],
    "heart-defects": ["congenital_heart_disease"],
    "blood-clots": ["venous_thromboembolism"],
    "arthritis": [],
    "sleep": [],
    "mental-health": [],
}
# URL path keyword -> topics; the first match wins, so specific keywords come first.
PATH_TOPICS: list[tuple[str, list[str]]] = [
    # NIMH (Phase 18C)
    (r"bipolar", ["bipolar_disorder"]),
    (r"schizophrenia|psychosis", ["schizophrenia"]),
    (r"panic|phobia|generalized-anxiety|social-anxiety|anxiety-disorder", ["anxiety"]),
    (r"depression|seasonal-affective", ["depression"]),
    # NIDDK (Phase 18C)
    (r"acromegaly|prolactinoma|pituitary|hypopituitarism", ["pituitary_disorders"]),
    (r"cushings|adrenal|pheochromocytoma|addison", ["adrenal_disorders"]),
    (r"graves|hyperthyroid", ["hyperthyroidism"]),
    (r"hashimoto|hypothyroid", ["hypothyroidism"]),
    (r"nerve-damage-diabetic-neuropathies|peripheral-neuropathy", ["peripheral_neuropathy", "diabetes_complications"]),
    (r"cirrhosis", ["cirrhosis"]),
    (r"autoimmune-hepatitis|liver-disease/(?!viral|hepatitis|cirrhosis)", ["liver_disease"]),
    (r"prediabetes", ["prediabetes"]),
    (r"gestational", ["gestational_diabetes"]),
    (r"(?<!neoplasia-)type-1", ["type_1_diabetes"]),
    (r"type-2", ["type_2_diabetes"]),
    (r"low-blood-sugar|hypoglycemia", ["hypoglycemia"]),
    (r"diabetes-complications|/complications/|diabetic-|kidney-disease-and-diabetes|eye-health|nerve-damage|foot",
     ["diabetes_complications"]),
    (r"aortic-aneurysm", ["aortic_disease"]),
    (r"atrial-fibrillation", ["atrial_fibrillation"]),
    (r"heart-attack", ["heart_attack"]),
    (r"heart-failure", ["heart_failure"]),
    (r"cardiomyopathy", ["cardiomyopathy"]),
    (r"peripheral-arterial|peripheral-artery", ["peripheral_arterial_disease"]),
    (r"familial-hypercholesterolemia", ["familial_hypercholesterolaemia"]),
    (r"cardiac-arrest", ["cardiac_arrest"]),
    (r"osteoarthritis", ["osteoarthritis"]),
    (r"rheumatoid", ["rheumatoid_arthritis"]),
    (r"gout", ["gout"]),
    (r"lupus", ["lupus"]),
    (r"depression", ["depression"]),
    (r"anxiety", ["anxiety"]),
    (r"sleep-apnea", ["sleep_apnea"]),
    (r"insomnia|sleep-disorders", ["insomnia"]),
]
EXCLUDE = re.compile(
    r"/(hcp|php|es|media|communication-resources|awareness-campaigns|toolkits?|site)\b|/site\.html$|"
    r"toolkit|partners|funding|grants|/data-research/(?!facts-stats)|/resources?/|/spanish/|/espanol/|/hp/|"
    r"/research(/|$)|clinical-trials|/hp(/|$)|-listing$|/brochures-and-fact-sheets"
)
# Pages reviewed and rejected by hand (a heading matches a dimension, but the page is not about that condition or that
# dimension). Reason recorded so the decision can be audited.
REJECTED: dict[str, str] = {
    "/types/lung/patient/child-pleuropulmonary-blastoma-treatment-pdq": "distinct rare childhood tumour, not lung "
    "cancer",
    "/types/lung/patient/child-tracheobronchial-treatment-pdq": "distinct childhood airway tumours, not lung cancer",
    "/types/liver/bile-duct-cancer": "bile duct cancer is a different cancer from liver cancer",
    "/types/liver/bile-duct-cancer/diagnosis": "bile duct cancer is a different cancer from liver cancer",
    "/types/pancreatic/neuroendocrine-tumors": "neuroendocrine tumours differ from pancreatic (exocrine) cancer",
    "/kidney-disease/caring/index.html": "'emergency' here means disaster preparedness for dialysis, not warning signs",
    # Childhood tumours that are different diseases from the adult condition the topic maps to: counting their
    # "causes", "diagnosis" or "definition" sections towards the adult condition would overstate coverage.
    "/types/pancreatic/childhood": "childhood pancreatic tumours (e.g. pancreatoblastoma) differ from adult "
    "pancreatic cancer",
    "/types/kidney/patient/wilms-treatment-pdq": "Wilms tumour is a childhood kidney cancer distinct from adult renal "
    "cell carcinoma",
    "/types/bladder/childhood": "rare childhood bladder tumours; not adult bladder cancer",
    "/types/stomach/childhood": "rare childhood stomach tumours; not adult stomach cancer",
    "/types/esophageal/childhood": "rare childhood oesophageal tumours; not adult oesophageal cancer",
    "/types/head-and-neck/patient/child": "childhood salivary gland tumours; not oral cancer",
    "/types/colorectal/patient/child-colorectal-treatment-pdq": "childhood colorectal cancer; different risk profile",
    "/types/cervical/childhood-cervical-vaginal-cancer": "childhood cervical/vaginal tumours differ from adult (HPV) "
    "cervical cancer",
    "/types/ovarian/childhood": "childhood ovarian tumours are mostly germ cell tumours, unlike adult epithelial "
    "ovarian cancer",
    "/types/breast/childhood": "breast lumps in children are mostly benign; not breast cancer evidence",
    "/types/kidney/patient/childhood-kidney-cancer": "childhood kidney cancer is mostly Wilms tumour, distinct from "
    "adult renal cell carcinoma",
    "/types/liver/childhood-liver-cancer": "childhood liver cancer is mostly hepatoblastoma, distinct from adult "
    "liver cancer",
    "/skin-cancer/stories/index.html": "personal stories, not evidence",
    "/health-information/liver-disease/porphyria": "porphyrias are metabolic disorders, not general liver disease",
    "/health-information/endocrine-diseases/multiple-endocrine-neoplasia-type-1": "MEN1 is not type 1 diabetes "
    "(path keyword 'type-1' matched wrongly)",
    "/health-information/endocrine-diseases/national-hormone-pituitary-program": "research resource programme, not "
    "patient education about pituitary disorders",
}
CDC_DROP = ["Resources", "What CDC is doing", "Related", "Keep Reading", "Sources", "References", "More Information",
            "Related pages", "On This Page"]
NCI_TYPES: dict[str, list[str]] = {
    "breast": ["breast_cancer"], "cervical": ["cervical_cancer"], "colorectal": ["colorectal_cancer"],
    "lung": ["lung_cancer"], "prostate": ["prostate_cancer"], "stomach": ["stomach_cancer"],
    "liver": ["liver_cancer"], "esophageal": ["esophageal_cancer"], "skin": ["skin_cancer"],
    "ovarian": ["ovarian_cancer"], "pancreatic": ["pancreatic_cancer"], "thyroid": ["thyroid_cancer"],
    "lymphoma": ["lymphoma"], "leukemia": ["leukemia"], "bladder": ["bladder_cancer"],
    "kidney": ["kidney_cancer"], "uterine": ["uterine_cancer"], "myeloma": ["multiple_myeloma"],
    "head-and-neck": ["oral_cancer"],
}
# NIDDK sections: prefix -> default topics ([] = keyword match required). Single long pages, subpages per topic.
NIDDK_SECTIONS: dict[str, list[str]] = {
    "endocrine-diseases": [],
    "liver-disease": [],
    "diabetes/overview/preventing-problems": [],
    "urologic-diseases/kidney-stones": ["kidney_stones"],
    "digestive-diseases/celiac-disease": ["celiac_disease"],
    "digestive-diseases/pancreatitis": ["chronic_pancreatitis"],
}
NIDDK_DROP = ["References", "Related", "Language switcher", "What are clinical trials", "What clinical studies",
              "Clinical Trials"]
NIMH_LISTINGS: dict[str, list[str]] = {
    "depression-listing": ["depression"], "anxiety-disorders-listing": ["anxiety"],
    "bipolar-disorder-listing": ["bipolar_disorder"], "schizophrenia-listing": ["schizophrenia"],
}
NIMH_STATISTICS: dict[str, list[str]] = {
    "major-depression": ["depression"], "any-anxiety-disorder": ["anxiety"],
    "bipolar-disorder": ["bipolar_disorder"], "schizophrenia": ["schizophrenia"],
}
NIMH_DROP = ["Where can I learn more", "Free health information", "Share", "Digital shareables", "Find help",
             "Additional federal resources", "Disclaimer", "Reprints", "For More Information",
             "Explore clinical trials",
             "Clinical Trials", "Science updates", "Why is NIMH studying", "How is NIMH research", "References"]
NCI_DROP = ["Related Resources", "Related", "References", "To Learn More", "About This PDQ Summary",
            "Clinical Trials", "Get More Information", "Purpose of This Summary", "Permission to Use",
            "Disclaimer", "Contact Us", "Reviewers and Updates", "Images in this summary"]

LIC = {
    "cdc": {
        "organization": "US Centers for Disease Control and Prevention",
        "copyright_status": "Public domain (CDC) with listed third-party exceptions",
        "license": "Public domain (US federal work, CDC); third-party images excluded (text only).",
    },
    "nci": {
        "organization": "National Cancer Institute (NIH)",
        "copyright_status": "Free of copyright (NCI)",
        "license": "Free of copyright (NCI); credit National Cancer Institute. Text only; graphics excluded.",
    },
}
LIC["niddk"] = {
    "organization": "National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH)",
    "copyright_status": "Copyright free per niddk.nih.gov/copyright (May 2024); acknowledge NIDDK; logos and "
                        "third-party graphics excluded.",
    "license": "Copyright free (NIDDK/NIH); acknowledge NIDDK as the source.",
}
LIC["nimh"] = {
    "organization": "National Institute of Mental Health (NIMH, NIH)",
    "copyright_status": "Public domain per nimh.nih.gov/site-info/policies (checked 2026-12-20); cite NIMH; "
                        "third-party images excluded.",
    "license": "Public domain (NIMH/NIH); cite NIMH as the source. Text only.",
}
ROOTS = {"nimh": ["main", None], "cdc": ["main", None], "nci": ["main", None],
         "niddk": ["div", "health-detail-content"]}
COMMON = {
    "population": ["general"],
    "geography": ["united_states"],
    "country": "United States",
    "limitations": [
        "US-specific statistics and recommendations; not Indian guidance.",
        "Web page content can change; the retrieval date and checksum identify the version used.",
    ],
    "licensing_status": "public_domain",
}
_TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)


def _get(url: str) -> str | None:
    try:
        return fetch(url, expect="html").data.decode("utf-8", "replace")
    except AcquisitionError as exc:
        print(f"  skip {url}: {exc.code}", file=sys.stderr)
        return None


def _known_urls() -> set[str]:
    out = set()
    for f in MANIFESTS.glob("*.json"):
        d = json.loads(f.read_text())
        for r in d.get("sources", []) if isinstance(d, dict) else []:
            if isinstance(r, dict) and r.get("url"):
                out.add(r["url"].rstrip("/"))
    return out


def _topics(path: str, default: list[str]) -> list[str] | None:
    for rx, topics in PATH_TOPICS:
        if re.search(rx, path):
            return topics
    return default or None


def _crawl(base: str, start: str, prefix: str, limit: int, delay: float) -> dict[str, str]:
    """Same-prefix pages reachable from `start` in at most two hops; returns url -> html."""
    pages: dict[str, str] = {}
    frontier = [start]
    for _depth in range(2):
        nxt = []
        for url in frontier:
            if url in pages or len(pages) >= limit:
                continue
            body = _get(url)
            time.sleep(delay)
            if not body:
                continue
            pages[url] = body
            for href in re.findall(rf'href="(?:{re.escape(base)})?({re.escape(prefix)}[a-z0-9\-/]*(?:\.html)?)"', body):
                full = base + href.split("#")[0]
                if not EXCLUDE.search(href) and full not in pages:
                    nxt.append(full)
        frontier = sorted(set(nxt))
    return pages


def _record(org: str, url: str, title: str, topics: list[str], drop: list[str]) -> dict:
    path = url.split(".gov", 1)[1].strip("/").removesuffix(".html").removesuffix("/index")
    slug = re.sub(r"[^a-z0-9]+", "_", path.lower()).strip("_")
    category = CONDITIONS.get(next((c for c, (_, _, t) in CONDITIONS.items() if set(t) & set(topics)), ""),
                              ("", "general_health", ()))[1]
    return {
        "source_id": f"{org}_{slug}"[:90].rstrip("_"),
        "doc_key": f"{org}/{path.replace('/', '-')}"[:120],
        "method": "html_page",
        "title": title[:300],
        "organization": LIC[org]["organization"],
        "url": url,
        "category": category,
        "topics": topics,
        **COMMON,
        "study_type": "patient_education_page",
        "clinical_applicability": "Public health and patient education. US federal patient education. Screening ages, "
        "intervals and programmes described are US recommendations and may differ from Indian national guidance.",
        "copyright_status": LIC[org]["copyright_status"],
        "license": LIC[org]["license"],
        "root": ROOTS[org],
        "drop_headings": drop,
        **({"lead_heading": title[:120]} if org == "niddk" else {}),
    }


def _candidate_doc(rec: dict, sections: list[dict]) -> dict:
    return {
        "_source_id": rec["source_id"],
        "metadata": {"doc_key": rec["doc_key"], "organization": rec["organization"],
                     "extra": {"topics": rec["topics"], "geography": rec["geography"], "condition_scope": None}},
        "sections": sections,
    }


def _complete(profiles: dict) -> set[tuple[str, str]]:
    return {(c, d) for c, p in profiles.items() for d, v in p["dimensions"].items() if v["status"] == "complete"}


def discover(delay: float, only: str | None) -> list[tuple[dict, list[dict]]]:
    known = _known_urls()
    found: list[tuple[dict, list[dict]]] = []
    specs = []
    if only in (None, "cdc"):
        specs += [("cdc", "https://www.cdc.gov", f"/{s}/index.html", f"/{s}/", t, CDC_DROP)
                  for s, t in CDC_SITES.items()]
    if only in (None, "nci"):
        specs += [("nci", "https://www.cancer.gov", f"/types/{s}", f"/types/{s}/", t, NCI_DROP)
                  for s, t in NCI_TYPES.items()]
    if only in (None, "niddk"):
        specs += [("niddk", "https://www.niddk.nih.gov", f"/health-information/{s}", f"/health-information/{s}/", t,
                   NIDDK_DROP) for s, t in NIDDK_SECTIONS.items()]
    if only in (None, "nimh"):
        specs += [("nimh", "https://www.nimh.nih.gov", f"/health/publications/{s}", "/health/publications/", t,
                   NIMH_DROP) for s, t in NIMH_LISTINGS.items()]
        specs += [("nimh", "https://www.nimh.nih.gov", f"/health/statistics/{s}", f"/health/statistics/{s}/", t,
                   NIMH_DROP) for s, t in NIMH_STATISTICS.items()]
    for org, base, start, prefix, default, drop in specs:
        pages = _crawl(base, base + start, prefix, 40, delay)
        print(f"{org} {prefix}: {len(pages)} pages", file=sys.stderr)
        for url, body in pages.items():
            path = url.split(".gov", 1)[1]
            if url.rstrip("/") in known or EXCLUDE.search(path) or any(
                    path == r or path.startswith(r + "/") for r in REJECTED):
                continue
            topics = _topics(path, default)
            if not topics:
                continue
            try:
                page = extract_html(body.encode(), tuple(ROOTS[org]), drop_headings=tuple(drop))
            except AcquisitionError:
                continue
            if "A.D.A.M." in body or page.flagged:
                continue
            m = _TITLE.search(body)
            title = re.sub(r"\s*\|.*$", "", html.unescape(" ".join((m.group(1) if m else path).split())))
            sections = page.sections
            if org == "niddk" and sections and sections[0]["heading"] is None:  # as corpus._html_page does
                sections = [{**sections[0], "heading": title[:120]}] + sections[1:]
            found.append((_record(org, url, title, topics, drop), sections))
    return found


def select(found: list[tuple[dict, list[dict]]]) -> list[dict]:
    """Greedy: repeatedly take the page that completes the most still-incomplete cells, until none adds any.
    Every chosen page therefore adds at least one cell that no earlier-chosen page already completed."""
    docs = _load_corpus()
    have = _complete(condition_profiles(docs))
    pool = list(found)
    gains = {}
    for rec, sections in pool:
        gains[rec["source_id"]] = _complete(condition_profiles(docs + [_candidate_doc(rec, sections)])) - have
    pool = [(r, s) for r, s in pool if gains[r["source_id"]]]
    chosen = []
    while pool:
        rec, sections = max(pool, key=lambda rs: (len(gains[rs[0]["source_id"]] - have), rs[0]["source_id"]))
        new = gains[rec["source_id"]] - have
        if not new:
            break
        docs = docs + [_candidate_doc(rec, sections)]
        now = _complete(condition_profiles(docs))
        rec["_phase18c_gain"] = sorted(f"{c}:{d}" for c, d in now - have)
        have = now
        chosen.append(rec)
        pool = [(r, s) for r, s in pool if r is not rec]
    return chosen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", choices=["cdc", "nci", "niddk", "nimh"])
    ap.add_argument("--delay", type=float, default=0.4)
    ap.add_argument("--cache", help="JSON file of fetched candidates: read if present, else written")
    args = ap.parse_args()
    cache = Path(args.cache) if args.cache else None
    if cache and cache.exists():
        found = [(r, s) for r, s in json.loads(cache.read_text())]
        found = [(r, s) for r, s in found if not any(r["url"].split(".gov", 1)[1] == p or
                                                     r["url"].split(".gov", 1)[1].startswith(p + "/") for p in REJECTED)
                 and not EXCLUDE.search(r["url"].split(".gov", 1)[1])]
    else:
        found = discover(args.delay, args.only)
        if cache:
            cache.write_text(json.dumps(found, ensure_ascii=False))
    chosen = select(found)
    gains = {r["source_id"]: r.pop("_phase18c_gain") for r in chosen}
    out = {
        "_about": "Phase 18C gap-driven acquisition (tools/discover_phase18c_sources.py): public-domain patient "
        "education pages, each proposed because it completes at least one missing or partial condition x dimension "
        "cell under the unchanged coverage definition. Not clinically reviewed; every version imports as "
        "pending_review.",
        "sources": chosen,
    }
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    Path(args.out).with_suffix(".gains.json").write_text(json.dumps(gains, indent=1) + "\n")
    print(f"{len(found)} candidate pages, {len(chosen)} proposed, "
          f"{sum(len(g) for g in gains.values())} individual cell gains", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
