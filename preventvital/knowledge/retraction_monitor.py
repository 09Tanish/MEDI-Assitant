"""
Phase 18B (I05): retraction, withdrawal, correction and expression-of-concern monitoring.

For every register record with a PMID or DOI the monitor asks up to three independent bibliographic services
(metadata only; nothing is stored as content):

  PubMed (E-utilities efetch XML)   PublicationType "Retracted Publication"; CommentsCorrections RetractionIn,
                                    PartialRetractionIn, ExpressionOfConcernIn, ErratumIn, UpdateIn
  Crossref REST /works/{doi}        `updated-by` notices (retraction, withdrawal, correction, expression_of_concern,
                                    ...). Since 2023 Crossref serves the Retraction Watch database through this field
                                    (source "retraction-watch"), so it is the Retraction Watch channel too.
  Europe PMC REST (core result)     pubTypeList "Retracted Publication"; commentCorrectionList "Retraction in",
                                    "Expression of concern in", "Erratum in", "Update in"

Policy (docs/research/RETRACTION_MONITORING.md):
  retraction (any service)          quarantine `retracted` -> excluded from retrieval at once; never re-admitted
  withdrawal                        quarantine `withdrawn_by_publisher` -> excluded
  expression of concern             quarantine `expression_of_concern` -> excluded until a clinical review releases it
  correction / erratum / update     not excluded; a review signal is raised so a reviewer checks whether the corrected
                                    text affects what was ingested (documents acquired before the correction date are
                                    marked `corpus_predates_correction`)

Every run records when it ran, which services answered, and every failure. One run is one check: continuous
monitoring exists only if an operator schedules `tools/evidence_intelligence.py retraction-monitor` and verifies the
schedule (state file `scheduler` block). This module never claims a scheduler it cannot see.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path

from .eligibility import LIFECYCLE_DIR, quarantine

STATE_PATH = LIFECYCLE_DIR / "retraction_monitor_state.json"
METADATA_HOSTS = frozenset({"eutils.ncbi.nlm.nih.gov", "api.crossref.org", "www.ebi.ac.uk"})
SERVICES = ("pubmed", "crossref", "europepmc")

# normalised signal kinds
RETRACTION, WITHDRAWAL, CONCERN, CORRECTION, UPDATE = ("retraction", "withdrawal", "expression_of_concern",
                                                       "correction", "update")
_PUBMED_REF = {"RetractionIn": RETRACTION, "PartialRetractionIn": RETRACTION, "ExpressionOfConcernIn": CONCERN,
               "ErratumIn": CORRECTION, "UpdateIn": UPDATE}
_EPMC_REF = {"retraction in": RETRACTION, "partial retraction in": RETRACTION, "expression of concern in": CONCERN,
             "erratum in": CORRECTION, "update in": UPDATE}
_CROSSREF = {"retraction": RETRACTION, "partial_retraction": RETRACTION, "withdrawal": WITHDRAWAL,
             "removal": WITHDRAWAL, "expression_of_concern": CONCERN, "correction": CORRECTION,
             "erratum": CORRECTION, "corrigendum": CORRECTION, "addendum": UPDATE, "new_version": UPDATE}
QUARANTINE_FOR = {RETRACTION: "retracted", WITHDRAWAL: "withdrawn_by_publisher", CONCERN: "expression_of_concern"}


class MonitorError(ValueError):
    pass


def _default_fetch(url: str, expect: str) -> bytes:
    from .acquisition import fetch

    return fetch(url, expect=expect, allowed_hosts=METADATA_HOSTS).data


# ------------------------------------------------------------------------------------------------ parsers
def parse_pubmed(xml: str) -> dict[str, list[dict]]:
    if re.search(r"<!(ENTITY|DOCTYPE[^>]*\[)", xml, re.I):
        raise MonitorError("XML entity declarations are refused")
    root = ET.fromstring(xml)
    out: dict[str, list[dict]] = {}
    for art in root.iter("PubmedArticle"):
        pmid_el = art.find("./MedlineCitation/PMID")
        if pmid_el is None or not (pmid_el.text or "").strip():
            continue
        pmid = pmid_el.text.strip()
        sig = []
        for pt in art.iter("PublicationType"):
            if (pt.text or "").strip().lower() == "retracted publication":
                sig.append({"kind": RETRACTION, "service": "pubmed", "detail": "PublicationType Retracted Publication"})
        for cc in art.iter("CommentsCorrections"):
            kind = _PUBMED_REF.get(cc.get("RefType", ""))
            if kind:
                src = (cc.findtext("RefSource") or "").strip()
                sig.append({"kind": kind, "service": "pubmed", "detail": f"{cc.get('RefType')}: {src}"[:240],
                            "notice_date": _year(src)})
        out[pmid] = sig
    return out


def parse_crossref(data: dict) -> list[dict]:
    msg = data.get("message") or {}
    sig = []
    for u in msg.get("updated-by") or []:
        kind = _CROSSREF.get(str(u.get("type", "")).lower())
        if kind:
            parts = ((u.get("updated") or {}).get("date-parts") or [[None]])[0]
            sig.append({"kind": kind, "service": "crossref",
                        "detail": f"{u.get('label') or u.get('type')} notice {u.get('DOI')} "
                                  f"(source: {u.get('source')})"[:240],
                        "notice_date": "-".join(f"{p:02d}" if i else str(p) for i, p in enumerate(parts) if p)
                        or None})
    return sig


def parse_europepmc(data: dict) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in (data.get("resultList") or {}).get("result") or []:
        pmid = str(r.get("pmid") or "")
        if not pmid:
            continue
        sig = []
        if "retracted publication" in {t.lower() for t in (r.get("pubTypeList") or {}).get("pubType") or []}:
            sig.append({"kind": RETRACTION, "service": "europepmc", "detail": "pubType Retracted Publication"})
        for c in (r.get("commentCorrectionList") or {}).get("commentCorrection") or []:
            kind = _EPMC_REF.get(str(c.get("type", "")).lower())
            if kind:
                sig.append({"kind": kind, "service": "europepmc",
                            "detail": f"{c.get('type')}: {c.get('reference')}"[:240],
                            "notice_date": _year(c.get("reference") or "")})
        out[pmid] = sig
    return out


def _year(text: str) -> str | None:
    m = re.search(r"\b(19|20)\d\d\b", text or "")
    return m.group(0) if m else None


# ------------------------------------------------------------------------------------------------ run
def run(records, *, fetch=None, services: tuple[str, ...] = SERVICES, today: str | None = None,
        acquired_on: dict[str, str] | None = None, apply_quarantine: bool = True,
        quarantine_path: Path | None = None, state_path: Path = STATE_PATH, batch: int = 100,
        pause: float | None = None) -> dict:
    """Check every record with a PMID/DOI. `fetch(url, expect) -> bytes` is injectable (fixtures in tests).

    Live runs pause between per-record requests (`pause`, default 0.3 s) and retry a failed request once after a
    longer wait, because Crossref's public pool answers bursts with HTTP 429. A request that still fails is recorded
    as a failure for that service; it is never treated as "no notice found"."""
    if pause is None:
        pause = 0.3 if fetch is None else 0.0
    fetch = fetch or _default_fetch

    def get(url, expect):
        if pause:
            time.sleep(pause)
        try:
            return fetch(url, expect)
        except Exception:  # noqa: BLE001 - one retry, then the caller records the failure
            if not pause:
                raise
            time.sleep(pause * 10)
            return fetch(url, expect)
    today = today or date.today().isoformat()
    targets = [r for r in records if getattr(r, "pmid", None) or getattr(r, "doi", None)]
    by_pmid = {r.pmid: r for r in targets if r.pmid}
    signals: dict[str, list[dict]] = {r.source_id: [] for r in targets}
    availability = {s: {"attempted": 0, "succeeded": 0, "failures": []} for s in services}

    def failed(service, what, exc):
        availability[service]["failures"].append({"target": what, "error": type(exc).__name__})

    if "pubmed" in services and by_pmid:
        ids = sorted(by_pmid)
        for i in range(0, len(ids), batch):
            part = ids[i:i + batch]
            availability["pubmed"]["attempted"] += 1
            url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id="
                   + ",".join(part))
            try:
                parsed = parse_pubmed(fetch(url, "xml").decode("utf-8", "replace"))
                availability["pubmed"]["succeeded"] += 1
            except Exception as exc:  # noqa: BLE001 - recorded per service, never fatal
                failed("pubmed", f"batch {i // batch}", exc)
                continue
            for pmid in part:
                if pmid not in parsed:
                    availability["pubmed"]["failures"].append({"target": pmid, "error": "missing_from_response"})
                signals[by_pmid[pmid].source_id] += parsed.get(pmid, [])
    for r in targets:
        if "crossref" in services and r.doi:
            availability["crossref"]["attempted"] += 1
            try:
                url = "https://api.crossref.org/works/" + urllib.parse.quote(r.doi, safe="/()")
                signals[r.source_id] += parse_crossref(json.loads(get(url, "json")))
                availability["crossref"]["succeeded"] += 1
            except Exception as exc:  # noqa: BLE001
                failed("crossref", r.source_id, exc)
        if "europepmc" in services and r.pmid:
            availability["europepmc"]["attempted"] += 1
            try:
                q = urllib.parse.quote(f"EXT_ID:{r.pmid} AND SRC:MED")
                url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&resultType=core&format=json"
                signals[r.source_id] += parse_europepmc(json.loads(get(url, "json"))).get(r.pmid, [])
                availability["europepmc"]["succeeded"] += 1
            except Exception as exc:  # noqa: BLE001
                failed("europepmc", r.source_id, exc)

    findings, quarantined = [], []
    for sid, sig in sorted(signals.items()):
        if not sig:
            continue
        kinds = sorted({s["kind"] for s in sig})
        rec = next(r for r in targets if r.source_id == sid)
        action = "review_signal"
        q_reason = next((QUARANTINE_FOR[k] for k in (RETRACTION, WITHDRAWAL, CONCERN) if k in kinds), None)
        note = None
        if q_reason:
            action = f"quarantine:{q_reason}"
            if apply_quarantine:
                kw = {"path": quarantine_path} if quarantine_path else {}
                entry = quarantine(sid, q_reason, f"{', '.join(kinds)} reported by "
                                   f"{', '.join(sorted({s['service'] for s in sig}))}",
                                   evidence={"signals": sig[:10], "pmid": rec.pmid, "doi": rec.doi}, today=today,
                                   **kw)
                quarantined.append(entry["entry_id"])
        elif CORRECTION in kinds or UPDATE in kinds:
            acq = (acquired_on or {}).get(sid)
            years = [str(s.get("notice_date"))[:4] for s in sig if s.get("notice_date")]
            if acq and years:
                note = ("corpus_may_predate_correction: re-check ingested text" if max(years) >= acq[:4]
                        else "correction predates acquisition")
        findings.append({"source_id": sid, "pmid": rec.pmid, "doi": rec.doi, "kinds": kinds, "action": action,
                         "services": sorted({s["service"] for s in sig}), "note": note, "signals": sig[:10]})
    prev = json.loads(state_path.read_text()) if state_path.exists() else {}
    state = {
        "_about": "Phase 18B retraction monitor state; one entry per run. See docs/research/RETRACTION_MONITORING.md",
        "last_run": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "last_run_date": today,
        "targets": len(targets), "with_pmid": len(by_pmid), "with_doi": sum(1 for r in targets if r.doi),
        "availability": availability,
        "findings": findings,
        "quarantined_entries": quarantined,
        "scheduler": prev.get("scheduler") or {"configured": False, "verified": False,
                                               "note": "No scheduler is configured by the repository. Run "
                                                       "`tools/evidence_intelligence.py retraction-monitor` from an "
                                                       "operator schedule and record it here once verified."},
        "history": (prev.get("history") or [])[-49:] + [{
            "run": today, "targets": len(targets), "findings": len(findings),
            "services_ok": [s for s, a in availability.items() if a["attempted"] and not a["failures"]],
            "services_failed": [s for s, a in availability.items() if a["failures"]]}],
    }
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    return state
