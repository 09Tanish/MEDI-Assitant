"""
Interpretation service (PR 4): stores reproducible results, builds explanation
cards and trend data. Reads lab data only through `labs.service.confirmed_history`
(user-confirmed observations). No language model is used for any status, threshold
or comparison; educational text comes from the PR 3 knowledge service, extractive
only, and the personal value is never part of the query.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
from contextlib import contextmanager
from decimal import ROUND_HALF_UP, Decimal

from flask import current_app, g
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..accounts.profile_age import usable_age
from ..clinical import service as clinical
from ..consent import service as consent
from ..core.db import utcnow
from ..core.errors import ApiError
from ..labs import service as labs
from ..labs.catalogue import get_catalogue
from ..labs.models import LabObservation
from ..core.models import UserProfile
from ..privacy.erasure import on_account_erasure
from . import engine
from .models import LabInterpretation

log = logging.getLogger(__name__)

# Fields of a confirmed observation that the engine reads. The fingerprint covers exactly these.
INPUT_FIELDS = (
    "test_id",
    "test_name",
    "loinc",
    "value",
    "comparator",
    "unit",
    "reference_range_text",
    "printed_flag",
    "printed_flag_text",
    "canonical_value",
    "canonical_unit",
    "sample_date",
)

EDUCATION_UNAVAILABLE = (
    "Educational interpretation is unavailable: no approved reference material about this "
    "test could be found. Your verified result is shown above."
)
TREND_NOTICE = (
    "These are your confirmed values in date order. The change shown is simple arithmetic. It is not "
    "an assessment of improvement or worsening; no approved clinical rule for trends exists."
)


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _fingerprint(payload: dict) -> str:
    key = hashlib.sha256(b"preventvital-lab-interpretation:" + str(current_app.secret_key).encode()).digest()
    return hmac.new(key, json.dumps(payload, sort_keys=True, default=str).encode(), hashlib.sha256).hexdigest()


def population(s: Session, user_id: str) -> dict:
    """Facts a rule's population may depend on. An age given more than 12 months ago is unknown (AUD-04-004).
    Pregnancy is never recorded in this phase (always unknown)."""
    prof = s.get(UserProfile, user_id)
    hd = (prof.health_data or {}) if prof else {}
    sex = hd.get("sex")
    return {
        "age_years": usable_age(hd),
        "sex": sex if sex in ("male", "female") else None,
        "pregnancy": None,
    }


def confirmed_observation(s: Session, user_id: str, observation_id: str) -> dict:
    """The confirmed snapshot, or a clear refusal. Ownership is enforced by the user_id filter."""
    rows = labs.confirmed_history(s, user_id, observation_id=observation_id)
    if rows:
        return rows[0]
    obs = s.get(LabObservation, observation_id)
    if obs is None or obs.user_id != user_id:
        raise ApiError(404, "not_found", "Not found.")
    raise ApiError(409, "observation_not_confirmed", "Only results you have reviewed and confirmed can be interpreted.")


def _row_json(row: LabInterpretation) -> dict:
    rec = row.record
    return {
        "interpretation_id": row.id,
        "observation_id": row.observation_id,
        "report_id": row.report_id,
        "status": row.status,
        "engine_version": row.engine_version,
        "result_state": row.result_state,
        "calculated_at": row.calculated_at.isoformat(),
        "basis": rec["result"]["basis"],
        **rec,
    }


def interpret_observation(s: Session, cfg: dict, user_id: str, observation_id: str) -> dict:
    """Return the current stored interpretation, recalculating (and superseding) when any input changed."""
    obs = confirmed_observation(s, user_id, observation_id)
    inp = {k: obs.get(k) for k in INPUT_FIELDS}
    rules, refused = ([], [])
    if inp["test_id"] in get_catalogue().tests:
        active, refused = clinical.active_rules(s, cfg, inp["test_id"])
        rules = [r.snapshot() for r in active]
    pop = population(s, user_id) if rules else {"age_years": None, "sex": None, "pregnancy": None}
    fp = _fingerprint(
        {
            "engine": engine.ENGINE_VERSION,
            "input": inp,
            "population": pop,
            "rules": [(r["rule_id"], r["version"], r["checksum"]) for r in rules],
        }
    )
    current = s.scalars(
        select(LabInterpretation).where(
            LabInterpretation.observation_id == observation_id,
            LabInterpretation.user_id == user_id,
            LabInterpretation.status == "current",
        )
    ).all()
    for row in current:
        if row.input_fingerprint == fp:
            return _row_json(row)
    result = engine.interpret(inp, rules, pop)
    record = {
        "inputs": inp,
        # Only the population facts the applied rules could use are kept, and only when rules exist.
        "population_used": pop if rules else None,
        "rule_versions": [{"rule_id": r["rule_id"], "version": r["version"], "checksum": r["checksum"]} for r in rules],
        "rule_snapshots": rules,
        "refused_rule_codes": sorted(set(refused)),
        "result": result,
        "range_used": result["reference_comparison"]["range_used"],
        "limitations": result["limitations"],
        "evidence_chunk_ids": [],
    }
    for row in current:
        row.status = "superseded"
    row = LabInterpretation(
        user_id=user_id,
        observation_id=observation_id,
        report_id=obs["report_id"],
        engine_version=engine.ENGINE_VERSION,
        input_fingerprint=fp,
        result_state=result["result_state"],
        record=record,
        calculated_at=utcnow(),
    )
    s.add(row)
    s.flush()
    return _row_json(row)


def history(s: Session, user_id: str, observation_id: str) -> list[dict]:
    confirmed_observation(s, user_id, observation_id)
    rows = s.scalars(
        select(LabInterpretation)
        .where(LabInterpretation.observation_id == observation_id, LabInterpretation.user_id == user_id)
        .order_by(LabInterpretation.calculated_at.desc())
    ).all()
    return [_row_json(r) for r in rows]


def recompute(s: Session, user_id: str, observation_id: str, interpretation_id: str) -> dict:
    """Re-run the engine on a stored record's own inputs and rule snapshots; proves reproducibility."""
    row = s.get(LabInterpretation, interpretation_id)
    if row is None or row.user_id != user_id or row.observation_id != observation_id:
        raise ApiError(404, "not_found", "Not found.")
    rec = row.record
    pop = rec.get("population_used") or {"age_years": None, "sex": None, "pregnancy": None}
    again = engine.interpret(rec["inputs"], rec["rule_snapshots"], pop)
    return {
        "interpretation_id": row.id,
        "engine_version_stored": row.engine_version,
        "engine_version_now": engine.ENGINE_VERSION,
        "identical": again == rec["result"] and row.engine_version == engine.ENGINE_VERSION,
    }


# ------------------------------------------------------------------ education
def education(s: Session, test_id: str | None, test_name: str | None) -> dict:
    """General, non-personal education about what a test measures, from the knowledge service.

    The query contains only the catalogue test name: never the user's value, unit or range.
    Extractive only (NoLLM). Production returns approved sources only (enforced by the knowledge service).
    """
    from ..knowledge import answer
    from ..knowledge.llm import NoLLM
    from ..knowledge.service import get_service

    cat = get_catalogue()
    name = cat.tests[test_id].name if test_id in cat.tests else None
    if not name:
        return {
            "status": "unavailable",
            "reason": "test_not_identified",
            "message": EDUCATION_UNAVAILABLE,
            "sentences": [],
            "citations": [],
        }
    try:
        res = answer.ask(
            get_service(), s, current_app.extensions["medical_safety"], f"What does the {name} test measure?", provider=NoLLM()
        )
    except Exception as exc:  # noqa: BLE001 - the knowledge index must never break lab results
        log.warning("Education lookup failed: %s", type(exc).__name__)
        return {
            "status": "unavailable",
            "reason": "knowledge_unavailable",
            "message": EDUCATION_UNAVAILABLE,
            "sentences": [],
            "citations": [],
        }
    if res.get("status") != "answered" or not res.get("citations"):
        return {
            "status": "unavailable",
            "reason": "no_supporting_evidence",
            "message": EDUCATION_UNAVAILABLE,
            "sentences": [],
            "citations": [],
        }
    # The evidence must be about THIS test: a cited source has to name it (catalogue name or alias).
    # Generic overlap ("test", "measures") is not enough, and a source about another test is never shown.
    names = [n.lower() for n in (cat.tests[test_id].name, *cat.tests[test_id].aliases) if len(n) >= 3]

    def names_test(c: dict) -> bool:
        hay = f"{c.get('title') or ''} {c.get('section') or ''} {c.get('excerpt') or ''}".lower()
        return any(re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", hay) for n in names)

    keep = {c["n"] for c in res["citations"] if names_test(c)}
    sentences = [x for x in (res.get("answer") or {}).get("sentences", []) if x["citations"]
                 and set(x["citations"]) <= keep]
    citations = [c for c in res["citations"] if c["n"] in {n for x in sentences for n in x["citations"]}]
    if not sentences or not citations:
        return {"status": "unavailable", "reason": "evidence_not_about_this_test", "message": EDUCATION_UNAVAILABLE,
                "sentences": [], "citations": []}
    approved = all(c.get("review_status") == "approved" for c in citations)
    return {
        "status": "available",
        "query_basis": "catalogue test name only; no personal values were used",
        "sentences": sentences,
        "citations": citations,
        "evidence_review_status": "reviewer_approved" if approved else "unreviewed_development_only",
        "notice": res.get("notice"),
        "message": None
        if approved
        else (
            "Development only: these sources have NOT been reviewed. Unreviewed sources are never used in production."
        ),
    }


# ------------------------------------------------------------------ cards
def card(s: Session, cfg: dict, user_id: str, observation_id: str, *, with_education: bool = True,
         with_history: bool = True) -> dict:
    interp = interpret_observation(s, cfg, user_id, observation_id)
    inp = interp["inputs"]
    cat = get_catalogue()
    test = cat.tests.get(inp.get("test_id") or "")
    result = interp["result"]
    edu = education(s, inp.get("test_id"), inp.get("test_name")) if with_education else None
    if edu and edu["status"] == "available":
        ids = [c["chunk_id"] for c in edu["citations"]]
        row = s.get(LabInterpretation, interp["interpretation_id"])
        if row.record.get("evidence_chunk_ids") != ids:
            row.record = {**row.record, "evidence_chunk_ids": ids}
            interp["evidence_chunk_ids"] = ids
    rules = result["clinical_rules"]["rules"]
    return {
        "observation_id": observation_id,
        "interpretation_id": interp["interpretation_id"],
        "test": {
            "test_id": inp.get("test_id"),
            "name_on_report": inp.get("test_name"),
            "catalogue_name": test.name if test else None,
            "loinc": inp.get("loinc"),
        },
        "confirmed_value": inp.get("value"),
        "comparator": inp.get("comparator"),
        "unit": inp.get("unit"),
        "reported_range": inp.get("reference_range_text"),
        "printed_flag": result["lab_printed_flag"],
        "sample_date": inp.get("sample_date"),
        "deterministic_comparison": result["reference_comparison"],
        "result_state": result["result_state"],
        "basis": result["basis"],
        "critical_screening": result["clinical_rules"]["critical_value"],
        "clinical_rules_applied": rules,
        "education": edu,
        "history": trend(s, user_id, inp["test_id"], limit=6)["points"] if test and with_history else [],
        "limitations": result["limitations"],
        "clinical_review_status": {
            "comparison": "deterministic arithmetic against the laboratory's printed range; not clinically validated",
            "rules": ("approved clinical rules applied: " + ", ".join(f"{r['rule_id']} v{r['version']}" for r in rules))
            if rules
            else "no approved clinical rules exist for this test",
            "education": (edu or {}).get("evidence_review_status", "not_requested")
            if edu and edu["status"] == "available"
            else "unavailable",
        },
        "engine_version": interp["engine_version"],
        "calculated_at": interp["calculated_at"],
    }


def report_cards(s: Session, cfg: dict, user_id: str, report_id: str, *, extras: bool = True) -> list[dict]:
    """`extras=False`: without the education and the history of each card, for callers that show neither (OPT-01)."""
    rows = [r for r in labs.confirmed_history(s, user_id) if r["report_id"] == report_id]
    edu_cache: dict = {}
    out = []
    for r in sorted(rows, key=lambda r: r.get("test_name") or ""):
        c = card(s, cfg, user_id, r["observation_id"], with_education=False, with_history=extras)
        if not extras:
            out.append(c)
            continue
        tid = r.get("test_id")
        if tid not in edu_cache:
            edu_cache[tid] = education(s, tid, r.get("test_name"))
        c["education"] = edu_cache[tid]
        c["clinical_review_status"]["education"] = (
            edu_cache[tid].get("evidence_review_status") if edu_cache[tid]["status"] == "available" else "unavailable"
        )
        out.append(c)
    return out


# ------------------------------------------------------------------ trends
@contextmanager
def one_read():
    """Inside it, a person's confirmed results are read and checked for duplicates once, however many trends are built
    (OPT-01). For code that reads; a change to results inside it would not be seen."""
    outer = g.get("_pv_lab_data")
    if outer is None:
        g._pv_lab_data = {}
    try:
        yield
    finally:
        if outer is None:
            g.pop("_pv_lab_data", None)


def _lab_data(s: Session, user_id: str) -> tuple[list[dict], dict[str, str]]:
    """The data-quality views of the confirmed results and what to leave out of charts."""
    from ..dataquality import service as dq
    memo = g.get("_pv_lab_data") if g else None
    if memo is not None and user_id in memo:
        return memo[user_id]
    views, hmacs = dq.lab_views(s, user_id, confirmed_only=True)
    data = views, dq.groups_and_exclusions(s, user_id, views, hmacs)[1]
    if memo is not None:
        memo[user_id] = data
    return data


def percent_change(prev, cur, unit: str | None) -> dict:
    """Percentage change, or why it is not shown. Never for a unit that is itself a percentage: '6.0 % to 6.6 %' could be
    read as 0.6 or as 10, so only the absolute difference is given."""
    p, c = Decimal(str(prev)), Decimal(str(cur))
    if (unit or "").strip().startswith("%"):
        return {"value": None, "reason": "unit_is_percent"}
    if p <= 0 or c < 0:
        return {"value": None, "reason": "no_meaningful_base"}
    return {"value": str(((c - p) / p * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)), "reason": None}


def _plotted_range(point: dict) -> dict:
    """The printed range of one trend point and the value's place in it, by the same comparison as the report card
    (PO-01). `range_used` has numbers only when they are in the unit of the chart: a value that was converted for the
    chart keeps its comparison, but its printed limits are in another unit and may not be drawn."""
    ref = engine.reference_comparison({"value": point["value_as_reported"], "unit": point["unit_as_reported"],
                                       "comparator": point["comparator"], "reference_range_text": point["reported_range"]})
    used = ref["range_used"] if ref["range_used"] and "qualitative" not in ref["range_used"] else None
    converted = point.get("transformation") is not None
    return {"range_comparison": ref["state"], "range_used": None if converted else used,
            "range_in_other_unit": bool(used and converted)}


def trend(s: Session, user_id: str, test_id: str, *, limit: int | None = None) -> dict:
    """Confirmed results of one test, oldest first. Phase 20 (DQ-09): points are plotted in one unit only, a point
    in another unit only after an exact UCUM-derived conversion (never the catalogue's unverified analyte factors),
    duplicate records count once and unresolved conflicting records are not plotted. Each point keeps the range
    printed on its own report; no change is labelled as improvement or deterioration."""
    from ..dataquality import compatibility
    cat = get_catalogue()
    test = cat.tests.get(test_id)
    if test is None:
        raise ApiError(404, "unknown_test", "Unknown test.")
    views, exclusions = _lab_data(s, user_id)
    ser = compatibility.series([v for v in views if v["identity"]["test_id"] == test_id], exclusions=exclusions,
                               preferred_unit=test.canonical_unit)
    plot_unit = ser["plot_unit"]
    points, prev = [], None
    for q in ser["points"]:
        p = {k: q[k] for k in ("observation_id", "report_id", "sample_date", "value_as_reported", "comparator",
                               "unit_as_reported", "reported_range", "plotted", "plot_value", "excluded_reason",
                               "compatibility", "transformation")}
        p["change_from_previous"] = None
        p.update(_plotted_range(q))
        if p["plotted"]:
            val = Decimal(p["plot_value"])
            if prev is not None:
                p["change_from_previous"] = {"delta": str(val - prev), "unit": plot_unit, "assessment": None,
                                             "percent": percent_change(prev, val, plot_unit)}
            prev = val
        points.append(p)
    if limit:
        points = points[-limit:]
    return {
        "test_id": test_id,
        "test_name": test.name,
        "plot_unit": plot_unit,
        "order": "oldest_first",
        "points": points,
        "plotted_count": sum(p["plotted"] for p in points),
        "excluded_count": sum(not p["plotted"] for p in points),
        "notice": TREND_NOTICE,
        "trend_assessment": None,
        "trend_assessment_status": engine.CONFIG_UNAVAILABLE,
        "compatibility_version": ser["compatibility_version"],
    }


def trends_overview(s: Session, user_id: str) -> list[dict]:
    """Tests with confirmed results. `comparable` is the number of points `trend` would put on the chart (UX-04)."""
    from ..dataquality import compatibility, service as dq
    counts: dict[str, int] = {}
    for r in labs.confirmed_history(s, user_id):
        if r.get("test_id") in get_catalogue().tests:
            counts[r["test_id"]] = counts.get(r["test_id"], 0) + 1
    cat = get_catalogue()
    views, hmacs = dq.lab_views(s, user_id, confirmed_only=True)
    _groups, exclusions = dq.groups_and_exclusions(s, user_id, views, hmacs)
    out = []
    for t, n in sorted(counts.items()):
        ser = compatibility.series([v for v in views if v["identity"]["test_id"] == t], exclusions=exclusions,
                                   preferred_unit=cat.tests[t].canonical_unit)
        out.append({"test_id": t, "test_name": cat.tests[t].name, "results": n,
                    "comparable": sum(bool(p["plotted"]) for p in ser["points"])})
    return out


# ------------------------------------------------------------------ erasure
def _erase_all(s: Session, user_id: str) -> dict:
    n = s.execute(delete(LabInterpretation).where(LabInterpretation.user_id == user_id)).rowcount
    return {"lab_interpretations": n}


# Rows also cascade at the database level with their observation and report; this is explicit erasure.
consent.on_withdraw("lab_report_processing")(_erase_all)
@labs.on_result_change
def on_result_changed(s: Session, user_id: str, observation_ids: set[str]) -> tuple[str, list[str]]:
    rows = s.scalars(select(LabInterpretation).where(LabInterpretation.user_id == user_id,
                                                     LabInterpretation.observation_id.in_(list(observation_ids)),
                                                     LabInterpretation.status == "current")).all()
    for r in rows:
        r.status = "superseded"
    return "lab_interpretations", [r.id for r in rows]


on_account_erasure(_erase_all)


# ------------------------------------------------------------------ report summary (Phase 12)
SUMMARY_VERSION = "report-summary-1.0.0"
SUMMARY_NOTICE = (
    "These counts compare each confirmed value with the range printed by the laboratory on this report. "
    "Inside the printed range is not proof of good health, and outside it is not a diagnosis. "
    "Discuss your results with a doctor."
)
_SUMMARY_BUCKETS = {
    engine.WITHIN: "within",
    engine.BELOW: "below",
    engine.ABOVE: "above",
    engine.OUTSIDE: "outside_expected",
}
_BUCKET_LABELS = {
    "within": "Within the printed range",
    "below": "Below the printed range",
    "above": "Above the printed range",
    "outside_expected": "Differs from the printed expected result",
    "unavailable": "Comparison unavailable",
}
_DISCUSS = {
    "above": "Ask your doctor what the {name} result above the laboratory's printed range means for you.",
    "below": "Ask your doctor what the {name} result below the laboratory's printed range means for you.",
    "outside_expected": "Ask your doctor about the {name} result, which differs from the expected result "
    "printed by the laboratory.",
    "critical": "The laboratory marked {name} as critical. Contact your doctor or the laboratory promptly; "
    "if you feel unwell, call 112.",
    "unavailable": "Ask your doctor how to read the {name} result; the software could not compare it with "
    "a printed range ({reason}).",
}


def _compatible_previous(s: Session, user_id: str, test_id: str | None, observation_id: str) -> dict | None:
    """The most recent EARLIER confirmed value in the same plotted unit, via the existing trend builder.

    No interpolation, no unit mixing (`trend` excludes incompatible units and censored values) and each
    point keeps the range printed on its own report.
    """
    if not test_id or test_id not in get_catalogue().tests:
        return None
    series = trend(s, user_id, test_id)
    pts = series["points"]
    idx = next((i for i, p in enumerate(pts) if p["observation_id"] == observation_id), None)
    if idx is None:
        return None
    me = pts[idx]
    prev = next((p for p in reversed(pts[:idx]) if p["plotted"]), None)
    if not me["plotted"]:
        return {"status": "not_comparable", "reason": me["excluded_reason"], "previous": None, "change": None}
    if prev is None:
        return {"status": "no_previous", "reason": None, "previous": None, "change": None}
    return {
        "status": "available",
        "reason": None,
        "previous": {
            "observation_id": prev["observation_id"],
            "report_id": prev["report_id"],
            "sample_date": prev["sample_date"],
            "value": prev["plot_value"],
            "unit": series["plot_unit"],
            "value_as_reported": prev["value_as_reported"],
            "unit_as_reported": prev["unit_as_reported"],
            "reported_range": prev["reported_range"],
        },
        "current_plot_value": me["plot_value"],
        "change": me["change_from_previous"],
    }


def report_summary(s: Session, cfg: dict, user_id: str, report: labs.LabReport) -> dict:
    """'Understand your report' summary: counts and lists built ONLY from the existing deterministic cards.

    Every number is a count of this report's confirmed observations; each observation is counted once
    (a user correction replaces the extracted value in the same row, it is never a second row).
    No clinical calculation, threshold or severity is added here.
    """
    with one_read():
        return _summary(s, cfg, user_id, report)


def _summary(s: Session, cfg: dict, user_id: str, report: labs.LabReport) -> dict:
    cards = report_cards(s, cfg, user_id, report.id, extras=False)
    meta = labs.effective_metadata(report)
    counts = {k: 0 for k in _BUCKET_LABELS}
    items, outside, unavailable, critical, flagged, discuss = [], [], [], [], [], []
    names: dict[str, int] = {}
    for c in cards:
        name = c["test"]["catalogue_name"] or c["test"]["name_on_report"] or "Unnamed test"
        names[name] = names.get(name, 0) + 1
        ref = c["deterministic_comparison"]
        bucket = _SUMMARY_BUCKETS.get(ref["state"], "unavailable")
        counts[bucket] += 1
        flag = c["printed_flag"] or {}
        item = {
            "observation_id": c["observation_id"],
            "name": name,
            "name_on_report": c["test"]["name_on_report"],
            "test_id": c["test"]["test_id"],
            "value": c["confirmed_value"],
            "comparator": c["comparator"],
            "unit": c["unit"],
            "reported_range": c["reported_range"],
            "range_used": ref.get("range_used"),
            "comparison": bucket,
            "comparison_reason": ref.get("reason"),
            "printed_flag": flag.get("flag"),
            "printed_flag_text": flag.get("text"),
            "lab_critical": bool(flag.get("printed_critical")),
            "sample_date": c["sample_date"],
            "previous_compatible": _compatible_previous(s, user_id, c["test"]["test_id"], c["observation_id"]),
            "limitations": c["limitations"],
        }
        items.append(item)
        if item["lab_critical"]:
            critical.append(item["observation_id"])
            discuss.append({"observation_id": item["observation_id"], "kind": "critical",
                            "text": _DISCUSS["critical"].format(name=name)})
        if flag.get("flag") or flag.get("text"):
            flagged.append(item["observation_id"])
        if bucket in ("above", "below", "outside_expected"):
            outside.append(item["observation_id"])
            if not item["lab_critical"]:
                discuss.append({"observation_id": item["observation_id"], "kind": bucket,
                                "text": _DISCUSS[bucket].format(name=name)})
        elif bucket == "unavailable":
            reason = ref.get("reason") or "reference_range_missing"
            unavailable.append({"observation_id": item["observation_id"], "name": name, "reason": reason,
                                "text": engine.LIMITATIONS.get(reason, "No comparison was made.")})
    missing = []
    if not meta.get("sample_date"):
        missing.append({"field": "sample_date", "text": "The sample date is not recorded, so this report "
                        "cannot be placed in your history."})
    if not meta.get("lab_name"):
        missing.append({"field": "lab_name", "text": "The laboratory name is not recorded."})
    for u in unavailable:
        missing.append({"field": "reference_comparison", "observation_id": u["observation_id"],
                        "text": f"{u['name']}: {u['text']}"})
    total = len(cards)
    # Phase 20 (DQ-13 patient_analytics, DQ-06): annotate, never recount. Each item says whether the same result
    # also exists in another upload (counted once across your history) or conflicts with another record.
    from ..dataquality import readiness
    notes = readiness.annotate(s, user_id, [{"observation_id": i["observation_id"], "test_id": i["test_id"],
                                             "unit": i["unit"]} for i in items])
    for i in items:
        i["data_quality"] = notes.get(i["observation_id"], {"status": "no_issue_detected", "reasons": []})
    dq_flagged = [i["observation_id"] for i in items if i["data_quality"]["reasons"]]
    return {
        "summary_version": SUMMARY_VERSION,
        "data_quality": {"needs_review": dq_flagged, "readiness_version": readiness.READINESS_VERSION,
                         "note": "Possible duplicates or conflicting records are listed on the Data quality page. "
                                 "This report's counts are unchanged; nothing was removed."},
        "report": {
            "id": report.id,
            "status": report.status,
            "lab_name": meta.get("lab_name"),
            "sample_date": meta.get("sample_date"),
            "confirmed_at": report.confirmed_at.isoformat() if report.confirmed_at else None,
            "created_at": report.created_at.isoformat(),
            "source": "uploaded_report_confirmed_by_user",
        },
        "totals": {"observations": total, "compared": total - counts["unavailable"], **counts},
        "distribution": [{"key": k, "label": _BUCKET_LABELS[k], "count": counts[k]} for k in _BUCKET_LABELS],
        "lab_flagged": flagged,
        "lab_critical": critical,
        "outside_range": outside,
        "comparison_unavailable": unavailable,
        "missing_information": missing,
        "repeated_tests": sorted(n for n, k in names.items() if k > 1),
        "discussion_points": discuss,
        "observations": items,
        "notice": SUMMARY_NOTICE,
        "method": "Counts of confirmed observations by the deterministic comparison with each printed range "
        f"({engine.ENGINE_VERSION}). Changes are arithmetic differences between compatible confirmed values "
        "in the same unit; they are not assessments of improvement or worsening.",
    }
