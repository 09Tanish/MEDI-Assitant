"""Find candidate Indian open-access articles for conditions that have no India-specific evidence (Phase 18C).

For each condition whose `india_specific_evidence` cell is not complete, this asks PubMed Central (E-utilities,
bibliographic search only) for articles with "India" or "Indian" in the title, the condition's name in the title and
a CC BY licence, and prints the top hits with their PubMed metadata. It downloads no article text.

The output is a shortlist for a person to choose from. Choosing is a manual step: a title match is not proof that an
article is relevant, and only an article a reviewer of this repository has read the abstract of goes into the
manifest. Acquisition (`flask preventvital knowledge acquire`) then re-checks the licence in the PMC Open Access
metadata and refuses anything that is not CC BY / CC0 or is retracted.

    python tools/discover_phase18c_india.py --out SHORTLIST.json [--per-condition 6]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from pathlib import Path

from preventvital.knowledge.acquisition import fetch
from preventvital.knowledge.profiles import CONDITIONS, condition_profiles, _load_corpus

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"

# Title search terms per condition, where the condition id is not itself a good search phrase.
TERMS: dict[str, list[str]] = {
    "hypoglycemia": ["hypoglycemia", "hypoglycaemia"],
    "kidney_stones": ["urolithiasis", "kidney stone", "renal stone", "nephrolithiasis"],
    "interstitial_lung_disease": ["interstitial lung disease"],
    "liver_cancer": ["hepatocellular carcinoma", "liver cancer"],
    "skin_cancer": ["skin cancer", "melanoma", "basal cell carcinoma", "squamous cell carcinoma of skin"],
    "blood_cancers": ["leukemia", "leukaemia", "lymphoma", "multiple myeloma"],
    "pcos": ["polycystic ovary syndrome", "PCOS"],
    "adrenal_disorders": ["adrenal insufficiency", "Cushing", "pheochromocytoma", "adrenal"],
    "pituitary_disorders": ["pituitary", "acromegaly", "prolactinoma"],
    "parkinsons_disease": ["Parkinson's disease", "Parkinson disease"],
    "peripheral_neuropathy": ["peripheral neuropathy", "diabetic neuropathy"],
    "venous_thromboembolism": ["venous thromboembolism", "deep vein thrombosis", "pulmonary embolism"],
    "familial_hypercholesterolaemia": ["familial hypercholesterolemia", "familial hypercholesterolaemia"],
    "hepatitis_b_c": ["hepatitis B", "hepatitis C"],
    "serious_mental_illness": ["schizophrenia", "bipolar disorder", "severe mental illness"],
    "malnutrition": ["malnutrition", "undernutrition", "stunting"],
    "anemia": ["anemia", "anaemia"],
    "uterine_cancer": ["endometrial cancer", "endometrial carcinoma", "uterine cancer"],
    "kidney_cancer": ["renal cell carcinoma", "kidney cancer"],
    "bladder_cancer": ["bladder cancer", "urothelial carcinoma"],
    "hyperthyroidism": ["hyperthyroidism", "Graves"],
    "lupus": ["systemic lupus erythematosus", "lupus"],
    "congenital_heart_disease": ["congenital heart disease"],
    "pulmonary_hypertension": ["pulmonary hypertension"],
    "hypotension": ["hypotension", "orthostatic hypotension"],
    "thyroid_cancer": ["thyroid cancer", "thyroid carcinoma", "papillary thyroid"],
    "celiac_disease": ["celiac disease", "coeliac disease"],
    "insomnia": ["insomnia", "sleep quality"],
    "gout": ["gout", "hyperuricemia", "hyperuricaemia"],
    "tuberculosis": ["tuberculosis"],  # combined below with diabetes/NCD terms (condition is the TB-NCD overlap)
    "psoriasis": ["psoriasis"],
    "pancreatitis": ["pancreatitis"],
    "myocarditis": ["myocarditis"],
    "bronchiectasis": ["bronchiectasis"],
}


# Extra constraint for conditions defined as an overlap.
EXTRA = {"tuberculosis": 'diabetes[Title] OR noncommunicable[Title] OR "non-communicable"[Title] OR comorbid*[Title]'}


def _terms(cid: str) -> list[str]:
    return TERMS.get(cid) or [CONDITIONS[cid][0]]


def _json(url: str) -> dict:
    return json.loads(fetch(url, expect="json").data)


def search(cid: str, n: int) -> list[dict]:
    cond = " OR ".join(f'"{t}"[Title]' for t in _terms(cid))
    q = f'({cond}) AND (India[Title] OR Indian[Title]) AND "cc by license"[Filter]'
    if cid in EXTRA:
        q = f"({q}) AND ({EXTRA[cid]})"
    ids = _json(EUTILS + "esearch.fcgi?" + urllib.parse.urlencode(
        {"db": "pmc", "retmode": "json", "retmax": n, "sort": "relevance", "term": q}))["esearchresult"]["idlist"]
    if not ids:
        return []
    time.sleep(0.4)
    res = _json(EUTILS + "esummary.fcgi?" + urllib.parse.urlencode({"db": "pmc", "retmode": "json",
                                                                     "id": ",".join(ids)}))["result"]
    out = []
    for i in ids:
        r = res.get(i) or {}
        art = {a["idtype"]: a["value"] for a in r.get("articleids", [])}
        out.append({"pmcid": art.get("pmcid") or f"PMC{i}", "pmid": art.get("pmid"), "doi": art.get("doi"),
                    "title": r.get("title"), "journal": r.get("fulljournalname") or r.get("source"),
                    "pubdate": r.get("pubdate"), "query": q})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-condition", type=int, default=6)
    ap.add_argument("--delay", type=float, default=0.5)
    ap.add_argument("--only", help="comma-separated condition ids (default: every condition missing the cell)")
    ap.add_argument("--merge", action="store_true", help="update an existing --out file instead of replacing it")
    args = ap.parse_args(argv)
    prof = condition_profiles(_load_corpus())
    missing = [c for c, p in prof.items() if p["dimensions"]["india_specific_evidence"]["status"] != "complete"]
    if args.only:
        missing = [c for c in missing if c in args.only.split(",")]
    shortlist = json.loads(Path(args.out).read_text()) if args.merge and Path(args.out).exists() else {}
    for cid in missing:
        try:
            shortlist[cid] = search(cid, args.per_condition)
        except Exception as exc:  # noqa: BLE001 - record and continue; a failed search is reported, not hidden
            shortlist[cid] = {"error": f"{type(exc).__name__}: {exc}"}
        print(cid, len(shortlist[cid]) if isinstance(shortlist[cid], list) else shortlist[cid], flush=True)
        time.sleep(args.delay)
    Path(args.out).write_text(json.dumps(shortlist, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
