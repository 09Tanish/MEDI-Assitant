"""
Multi-page analysis (OCR-06): page order, repeated headers, duplicate pages, missing pages, per-page patient and
sample date. Pages are never assumed to belong to the same person or sample: page-level facts are recorded and any
disagreement quarantines the affected pages' observations for the patient's review. Distinct reports are never
merged silently. Patient names are compared only inside this function; the stored analysis keeps a per-page
fingerprint (keyed hash), never the name.
"""
from __future__ import annotations

import hashlib
import hmac
import re

from ..numbers import parse_date

_PAGE_NO = re.compile(r"\bpage\s*(?P<n>\d{1,3})\s*(?:of|/)\s*(?P<t>\d{1,3})\b", re.I)
_PATIENT = re.compile(r"(?:patient(?:'s)?\s*name|name\s*of\s*(?:the\s*)?patient|^name)\s*[:\-]\s*(?P<v>[^|]+?)"
                      r"(?:\s{2,}|$)", re.I)
_REPORT_ID = re.compile(r"\b(?:lab\s*no|lab\s*id|report\s*(?:no|id)|accession\s*no|sample\s*id|uhid|sid)\.?\s*[:\-]"
                        r"\s*(?P<v>[A-Z0-9\-/]{3,24})", re.I)
_DATE_LINE = re.compile(r"(?:sample\s*(?:collected|collection|drawn|date)(?:\s*(?:on|date|at))?|collection\s*date|"
                        r"collected\s*on|date\s*of\s*collection)\s*[:\-]\s*(?P<v>.+?)(?:\s{2,}|$)", re.I)


def _norm(s: str) -> str:
    return " ".join(s.lower().split())


def _fingerprint(s: str, key: bytes) -> str:
    return hmac.new(key, _norm(s).encode(), hashlib.sha256).hexdigest()[:16]


def analyse(page_lines: dict[int, list[str]], key: bytes = b"page-fingerprint") -> dict:
    pages = []
    text_hash: dict[str, int] = {}
    for p in sorted(page_lines):
        lines = page_lines[p]
        full = "\n".join(lines)
        info: dict = {"page": p}
        m = _PAGE_NO.search(full)
        if m:
            info["printed_page"], info["printed_total"] = int(m["n"]), int(m["t"])
        names, dates, ids = [], [], []
        for ln in lines:
            for seg in re.split(r"\s{2,}", ln):
                mm = _PATIENT.search(seg)
                if mm:
                    names.append(mm["v"].strip())
                md = _DATE_LINE.search(seg)
                if md:
                    dates.append(md["v"].strip())
                mi = _REPORT_ID.search(seg)
                if mi:
                    ids.append(mi["v"].strip())
        if names:
            info["patient_fingerprint"] = _fingerprint(names[0], key)
        if dates:
            pd = parse_date(dates[0])
            info["sample_date"] = pd.value.isoformat() if pd else None
            info["sample_date_text_present"] = True
        if ids:
            info["report_id_fingerprint"] = _fingerprint(ids[0], key)
        digest = hashlib.sha256(_norm(re.sub(r"page\s*\d+\s*(of|/)\s*\d+", "", full, flags=re.I)).encode()).hexdigest()
        if digest in text_hash and len(full) > 80:
            info["duplicate_of"] = text_hash[digest]
        else:
            text_hash.setdefault(digest, p)
        pages.append(info)
    findings: list[str] = []
    quarantined: set[int] = set()
    first_patient = next((pg.get("patient_fingerprint") for pg in pages if pg.get("patient_fingerprint")), None)
    for pg in pages:
        fp = pg.get("patient_fingerprint")
        if fp and first_patient and fp != first_patient:
            quarantined.add(pg["page"])
    if quarantined:
        findings.append("page_patient_mismatch")
    report_ids = {pg["report_id_fingerprint"] for pg in pages if pg.get("report_id_fingerprint")}
    if len(report_ids) > 1:
        findings.append("multiple_report_ids")
        first_id = next(pg["report_id_fingerprint"] for pg in pages if pg.get("report_id_fingerprint"))
        quarantined |= {pg["page"] for pg in pages if pg.get("report_id_fingerprint") not in (None, first_id)}
    dates = {pg["sample_date"] for pg in pages if pg.get("sample_date")}
    if len(dates) > 1:
        findings.append("multiple_sample_dates")
    if any("duplicate_of" in pg for pg in pages):
        findings.append("duplicate_pages")
    printed = [pg.get("printed_page") for pg in pages if pg.get("printed_page")]
    totals = {pg.get("printed_total") for pg in pages if pg.get("printed_total")}
    if totals:
        expected = set(range(1, max(totals) + 1))
        missing = sorted(expected - set(printed))
        if missing:
            findings.append("pages_missing")
        if printed != sorted(printed):
            findings.append("pages_out_of_order")
    else:
        missing = []
    return {"pages": pages, "findings": findings, "quarantined_pages": sorted(quarantined),
            "missing_printed_pages": missing, "page_count": len(pages)}
