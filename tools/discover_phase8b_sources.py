"""
PR 8B: build evidence-register manifests for NHLBI and NIDDK health-topic pages.

The tool only *describes* pages: it fetches each topic's landing page through the project's SSRF-checked fetcher,
follows the topic's own sub-page links (one level, same topic path), and records the page title printed by the
publisher. It writes manifest records (method `html_page`, licensing `public_domain`); the text itself is stored
later by `flask preventvital knowledge acquire`, which re-fetches, checksums and screens every page.

Licensing basis (recorded on every record):
  * NHLBI: text is a work of the US federal government (17 U.S.C. 105). No NHLBI-specific reuse statement was found on
    the website on 2026-12-16; this is marked [LEGAL] for confirmation. Images and third-party material are never
    stored (only text is extracted).
  * NIDDK: niddk.nih.gov/copyright (last reviewed May 2024): "The majority of information on this site is copyright
    free and can be freely downloaded and reproduced ... should acknowledge NIDDK as the source." Pages that carry
    their own copyright statement are refused.

Usage:  PYTHONPATH=. python tools/discover_phase8b_sources.py [--only nhlbi|niddk]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from pathlib import Path

from preventvital.knowledge.acquisition import AcquisitionError, fetch

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / "knowledge" / "manifests"

NHLBI_BASE = "https://www.nhlbi.nih.gov"
# topic slug -> (category, topics). Topics are the corpus' own topic slugs used by profiles.CONDITIONS.
NHLBI_TOPICS: dict[str, tuple[str, list[str]]] = {
    "cardiac-arrest": ("cardiac_arrest", ["cardiac_arrest", "sudden_cardiac_arrest"]),
    "defibrillators": ("cardiac_arrest", ["cardiac_arrest", "defibrillator", "aed"]),
    "heart": ("cardiovascular", ["heart_anatomy", "heart_physiology"]),
    "coronary-heart-disease": ("cardiovascular", ["coronary_artery_disease", "heart_disease"]),
    "atherosclerosis": ("cardiovascular", ["atherosclerosis", "coronary_artery_disease"]),
    "angina": ("cardiovascular", ["angina", "coronary_artery_disease"]),
    "heart-attack": ("cardiovascular", ["heart_attack", "acute_coronary_syndrome"]),
    "heart-failure": ("cardiovascular", ["heart_failure"]),
    "cardiomyopathy": ("cardiovascular", ["cardiomyopathy"]),
    "heart-inflammation": ("cardiovascular", ["myocarditis", "pericarditis", "endocarditis"]),
    "arrhythmias": ("cardiovascular", ["arrhythmia"]),
    "atrial-fibrillation": ("cardiovascular", ["atrial_fibrillation", "arrhythmia"]),
    "conduction-disorders": ("cardiovascular", ["conduction_disorders", "heart_block", "arrhythmia"]),
    "long-qt-syndrome": ("cardiovascular", ["long_qt_syndrome", "inherited_arrhythmia", "arrhythmia"]),
    "congenital-heart-defects": ("cardiovascular", ["congenital_heart_disease"]),
    "heart-valve-diseases": ("cardiovascular", ["valvular_heart_disease"]),
    "aortic-aneurysm": ("cardiovascular", ["aortic_disease"]),
    "marfan-syndrome": ("cardiovascular", ["marfan_syndrome", "aortic_disease"]),
    "peripheral-artery-disease": ("cardiovascular", ["peripheral_arterial_disease"]),
    "pulmonary-hypertension": ("cardiovascular", ["pulmonary_hypertension"]),
    "venous-thromboembolism": ("cardiovascular", ["venous_thromboembolism"]),
    "pulmonary-embolism": ("cardiovascular", ["pulmonary_embolism", "venous_thromboembolism"]),
    "heart-tests": ("cardiovascular", ["heart_tests"]),
    "cardiac-catheterization": ("cardiovascular", ["cardiac_catheterization", "heart_tests"]),
    "pacemakers": ("cardiovascular", ["pacemaker", "arrhythmia"]),
    "heart-surgery": ("cardiovascular", ["heart_procedures"]),
    "coronary-artery-bypass-grafting": ("cardiovascular", ["heart_procedures", "coronary_artery_disease"]),
    "stents": ("cardiovascular", ["heart_procedures", "coronary_artery_disease"]),
    "high-blood-pressure": ("hypertension", ["hypertension", "blood_pressure"]),
    "low-blood-pressure": ("hypertension", ["hypotension"]),
    "blood-cholesterol": ("dyslipidemia", ["cholesterol", "dyslipidemia"]),
    "metabolic-syndrome": ("endocrine", ["metabolic_syndrome"]),
    "heart-healthy-living": ("lifestyle", ["heart_healthy_living", "cvd_prevention"]),
    "overweight-and-obesity": ("nutrition", ["obesity"]),
    "sleep-deprivation": ("lifestyle", ["sleep"]),
    "stroke": ("neurological", ["stroke"]),
    "copd": ("respiratory", ["copd"]),
    "asthma": ("respiratory", ["asthma"]),
    "bronchiectasis": ("respiratory", ["bronchiectasis"]),
    "idiopathic-pulmonary-fibrosis": ("respiratory", ["pulmonary_fibrosis", "interstitial_lung_disease"]),
    "interstitial-lung-diseases": ("respiratory", ["interstitial_lung_disease"]),
    "sleep-apnea": ("respiratory", ["sleep_apnea"]),
    "anemia": ("nutrition", ["anemia"]),
    "sickle-cell-disease": ("nutrition", ["sickle_cell_disease"]),
    "thalassemia": ("nutrition", ["thalassemia"]),
    "blood-tests": ("biomarkers", ["blood_tests"]),
}

NIDDK_BASE = "https://www.niddk.nih.gov"
# section path -> (category, topics). Sub-pages under each path are discovered from the page's own navigation.
NIDDK_SECTIONS: dict[str, tuple[str, list[str]]] = {
    "/health-information/kidney-disease/chronic-kidney-disease-ckd": ("kidney_health", ["chronic_kidney_disease"]),
    "/health-information/kidney-disease/kidney-failure": ("kidney_health", ["kidney_failure"]),
    "/health-information/kidney-disease/kidneys-how-they-work": ("kidney_health", ["kidney_function"]),
    "/health-information/kidney-disease/high-blood-pressure": ("kidney_health", ["chronic_kidney_disease", "hypertension"]),
    "/health-information/kidney-disease/anemia": ("kidney_health", ["chronic_kidney_disease", "anemia"]),
    "/health-information/kidney-disease/mineral-bone-disorder": ("kidney_health", ["chronic_kidney_disease"]),
    "/health-information/urologic-diseases/kidney-stones": ("kidney_health", ["kidney_stones"]),
    "/health-information/diabetes/overview": ("diabetes", ["diabetes"]),
    "/health-information/diabetes/overview/preventing-problems": ("diabetes", ["diabetes_complications"]),
    "/health-information/diabetes/overview/what-is-diabetes/type-1-diabetes": ("diabetes", ["type_1_diabetes"]),
    "/health-information/diabetes/overview/what-is-diabetes/type-2-diabetes": ("diabetes", ["type_2_diabetes"]),
    "/health-information/diabetes/overview/what-is-diabetes/prediabetes-insulin-resistance": (
        "diabetes",
        ["prediabetes", "insulin_resistance"],
    ),
    "/health-information/diabetes/overview/what-is-diabetes/gestational": ("diabetes", ["gestational_diabetes"]),
    "/health-information/diabetes/overview/preventing-problems/low-blood-sugar": ("diabetes", ["hypoglycemia"]),
    "/health-information/diabetes/overview/tests-diagnosis": ("diabetes", ["diabetes", "hba1c"]),
    "/health-information/liver-disease/nafld-nash": ("liver_health", ["masld"]),
    "/health-information/liver-disease/cirrhosis": ("liver_health", ["cirrhosis"]),
    "/health-information/digestive-diseases/celiac-disease": ("autoimmune", ["celiac_disease"]),
    "/health-information/endocrine-diseases/hypothyroidism": ("endocrine", ["hypothyroidism"]),
    "/health-information/endocrine-diseases/hyperthyroidism": ("endocrine", ["hyperthyroidism"]),
    "/health-information/digestive-diseases/pancreatitis": ("liver_health", ["chronic_pancreatitis"]),
    "/health-information/liver-disease/viral-hepatitis": ("liver_health", ["hepatitis_b_c"]),
    "/health-information/kidney-disease/kidney-failure/hemodialysis": ("kidney_health", ["kidney_failure", "dialysis"]),
    "/health-information/weight-management/adult-overweight-obesity": ("nutrition", ["obesity"]),
}

COMMON = {
    "population": ["general"],
    "geography": ["united_states"],
    "country": "United States",
    "limitations": [
        "Summary-level patient education from a US federal institute; not a clinical guideline.",
        "Written for a US audience: emergency numbers, statistics, programmes and screening advice are US-specific "
        "and are not applied to Indian users.",
    ],
}
LIC = {
    "nhlbi": {
        "organization": "National Heart, Lung, and Blood Institute (NHLBI, NIH)",
        "copyright_status": "US federal government work (17 U.S.C. 105); no NHLBI reuse statement found [LEGAL]; "
        "text only, images not stored.",
        "license": "Public domain (US federal work, NHLBI/NIH). Credit: NHLBI.",
    },
    "niddk": {
        "organization": "National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK, NIH)",
        "copyright_status": "Copyright free per niddk.nih.gov/copyright (May 2024); acknowledge NIDDK; logos and "
        "third-party graphics excluded.",
        "license": "Copyright free (NIDDK/NIH); acknowledge NIDDK as the source.",
    },
}

_TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)


def _clean(t: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).split())


def _get(url: str) -> str | None:
    try:
        return fetch(url, expect="html").data.decode("utf-8", "replace")
    except AcquisitionError as exc:
        print(f"  skip {url}: {exc.code}", file=sys.stderr)
        return None


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:70]


def _record(org: str, url: str, title: str, lead: str | None, category: str, topics: list[str], root: list) -> dict:
    path = url.split(".gov", 1)[1].strip("/")
    sid = f"{org}_{_slug(path.replace('health-information/', '').replace('health/', ''))}"[:80].rstrip("_")
    rec = {
        "source_id": sid,
        "doc_key": f"{org}/{path.replace('health-information/', '').replace('health/', '')}"[:120].rstrip("/-."),
        "method": "html_page",
        "title": title[:300],
        **{k: v for k, v in LIC[org].items() if k == "organization"},
        "url": url,
        "category": category,
        "topics": topics,
        **COMMON,
        "study_type": "patient_education_summary",
        "clinical_applicability": "General health education for the public from a US federal research institute; "
        "not a clinical guideline and not reviewed for Indian practice.",
        "copyright_status": LIC[org]["copyright_status"],
        "licensing_status": "public_domain",
        "license": LIC[org]["license"],
        "root": root,
        "drop_headings": ["References", "Related", "Language switcher"]
        + (
            ["Participate in a study", "Research for your health"]
            if org == "nhlbi"
            else ["What are clinical trials", "What clinical studies"]
        ),
    }
    if lead:
        rec["lead_heading"] = lead[:120]
    return rec


def discover_nhlbi(delay: float) -> list[dict]:
    out = []
    for slug, (cat, topics) in NHLBI_TOPICS.items():
        landing = f"{NHLBI_BASE}/health/{slug}"
        page = _get(landing)
        if not page:
            continue
        subs = sorted(set(re.findall(rf'href="(?:{re.escape(NHLBI_BASE)})?(/health/{re.escape(slug)}/[a-z0-9-]+)"', page)))
        for url in [landing] + [NHLBI_BASE + s for s in subs]:
            body = page if url == landing else _get(url)
            time.sleep(delay)
            if not body or "field--name-field-component-sections" not in body:
                continue
            m = _TITLE.search(body)
            full = _clean(m.group(1)).replace(" | NHLBI, NIH", "") if m else slug
            topic, _, part = full.partition(" - ")
            title = f"{topic}: {part}" if part else topic
            out.append(
                _record("nhlbi", url, title, part or topic, cat, topics, ["div", "field--name-field-component-sections"])
            )
    return out


def discover_niddk(delay: float) -> list[dict]:
    out, seen = [], set()
    for section, (cat, topics) in NIDDK_SECTIONS.items():
        page = _get(NIDDK_BASE + section)
        if not page:
            continue
        subs = sorted(set(re.findall(rf'href="({re.escape(section)}/[a-z0-9-]+)"', page)))
        for path in [section] + subs:
            if path in seen or re.search(r"clinical-trials|maladie|espanol|-es$", path):
                continue
            seen.add(path)
            body = page if path == section else _get(NIDDK_BASE + path)
            time.sleep(delay)
            if not body or "health-detail-content" not in body:
                continue
            if re.search(r"©|&copy;", body.split("health-detail-content", 1)[1].split("</article>", 1)[0]):
                print(f"  refuse {path}: page carries its own copyright statement", file=sys.stderr)
                continue
            m = _H1.search(body)
            h1 = _clean(m.group(1)) if m else path.rsplit("/", 1)[-1]
            out.append(_record("niddk", NIDDK_BASE + path, h1, h1, cat, topics, ["div", "health-detail-content"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["nhlbi", "niddk"])
    ap.add_argument("--delay", type=float, default=0.4)
    args = ap.parse_args()
    about = (
        "PreventVital evidence register input (PR 8B), generated by tools/discover_phase8b_sources.py. Records "
        "describe sources; they never carry review or approval. Acquired content starts as pending_review."
    )
    for org, fn in (("nhlbi", discover_nhlbi), ("niddk", discover_niddk)):
        if args.only and args.only != org:
            continue
        recs = fn(args.delay)
        ids = set()
        uniq = []
        for r in recs:
            if r["source_id"] in ids:
                continue
            ids.add(r["source_id"])
            uniq.append(r)
        path = MANIFESTS / f"{org}_sources.json"
        path.write_text(json.dumps({"_about": about, "sources": uniq}, indent=1, ensure_ascii=False) + "\n")
        print(f"{org}: {len(uniq)} records -> {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
