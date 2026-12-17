"""Phase 18 versioned terminology mapping (medical name, patient terms, abbreviations, spellings, Hindi and Telugu).

The mapping is research material for review. Every translation is ``unreviewed`` and inactive; this module only
validates the file and turns it into review-queue items (type ``terminology_mapping``). Nothing here is used by
emergency detection or by answer generation: ``multilingual.py`` keeps its own reviewed cue list. A translation
may become ``active`` only with a recorded review of at least two named reviewers, and emergency terms
additionally need a controlled safety review ([CLINICAL]). Advanced multilingual work is Phase 19.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TERMINOLOGY_PATH = ROOT / "knowledge" / "terminology" / "terminology_v1.json"
KINDS = {"condition", "symptom", "procedure", "device", "risk_factor", "biomarker", "test", "measurement"}
STATUSES = {"unreviewed", "reviewed", "rejected"}
SCRIPTS = {"hi": re.compile(r"[\u0900-\u097F]"), "te": re.compile(r"[\u0C00-\u0C7F]")}
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")
_ID = re.compile(r"^[a-z0-9_]{2,60}$")


class TerminologyError(ValueError):
    pass


def load(path: Path = TERMINOLOGY_PATH) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        raise TerminologyError("; ".join(problems[:10]))
    return data


def validate(data: dict) -> list[str]:
    out: list[str] = []
    if not isinstance(data, dict) or not _VERSION.match(str(data.get("version", ""))):
        return ["version must be MAJOR.MINOR.PATCH"]
    seen: set[str] = set()
    for i, t in enumerate(data.get("terms") or []):
        tid = t.get("id")
        where = f"term {tid or i}"
        if not isinstance(tid, str) or not _ID.match(tid):
            out.append(f"{where}: bad id")
        elif tid in seen:
            out.append(f"{where}: duplicate id")
        seen.add(tid)
        if t.get("kind") not in KINDS:
            out.append(f"{where}: unknown kind")
        if not str(t.get("medical_name") or "").strip():
            out.append(f"{where}: medical_name required")
        for key in ("patient_terms_en", "abbreviations", "spelling_variants"):
            if not isinstance(t.get(key), list) or not all(isinstance(x, str) and x.strip() for x in t[key]):
                out.append(f"{where}: {key} must be a list of strings")
        if not isinstance(t.get("emergency_term"), bool):
            out.append(f"{where}: emergency_term must be boolean")
        for lang, tr in (t.get("translations") or {}).items():
            if lang not in SCRIPTS:
                out.append(f"{where}: unsupported language {lang}")
                continue
            if not SCRIPTS[lang].search(str(tr.get("text") or "")):
                out.append(f"{where}/{lang}: text is not in the expected script")
            if not str(tr.get("transliteration") or "").strip():
                out.append(f"{where}/{lang}: transliteration required")
            if tr.get("status") not in STATUSES:
                out.append(f"{where}/{lang}: bad status")
            if tr.get("active") is not False and tr.get("status") != "reviewed":
                out.append(f"{where}/{lang}: an unreviewed translation must not be active")
            if tr.get("active") is True:
                reviewers = tr.get("reviewed_by") or []
                if len(set(reviewers)) < 2:
                    out.append(f"{where}/{lang}: active translation needs two recorded reviewers")
                if t.get("emergency_term") and not tr.get("safety_review_ref"):
                    out.append(f"{where}/{lang}: emergency translation needs a safety review reference")
    if not seen:
        out.append("no terms")
    return out


def active_translations(data: dict, lang: str) -> dict[str, str]:
    """Translations that may be used. With the v1 file this is always empty."""
    return {t["id"]: t["translations"][lang]["text"] for t in data["terms"]
            if (t.get("translations") or {}).get(lang, {}).get("active") is True}


def review_items(data: dict) -> list[dict]:
    items = []
    for t in data["terms"]:
        pending = {lang: tr for lang, tr in (t.get("translations") or {}).items() if tr.get("status") == "unreviewed"}
        if not pending:
            continue
        items.append({
            "item_type": "terminology_mapping", "ref": f"terminology:{data['version']}:{t['id']}",
            "title": f"Terminology {t['id']}{' (EMERGENCY TERM)' if t['emergency_term'] else ''}"[:300],
            "required_reviewers": 2,
            "content": {"medical_name": t["medical_name"], "kind": t["kind"], "emergency_term": t["emergency_term"],
                        "patient_terms_en": t["patient_terms_en"], "abbreviations": t["abbreviations"],
                        "translations": {k: {"text": v["text"], "transliteration": v["transliteration"]}
                                         for k, v in pending.items()},
                        "review_question": "Is each translation and transliteration accurate, understandable to "
                                           "patients and free of harmful ambiguity?"
                                           + (" Emergency term: also requires controlled safety review before "
                                              "any activation." if t["emergency_term"] else "")}})
    return items
