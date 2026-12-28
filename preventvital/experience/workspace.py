"""Clinician and research workspace overview (Phase 22, UX-17). Counts and statuses only.

Two blocks that are never combined: `evaluation` (recorded results on synthetic or developer-written sets, read from
committed files) and `operational` (this deployment's own queues, with small counts suppressed). No patient record, name,
value or file name is returned. A missing measurement is reported as not measured.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..assurance import dashboard, registry, workflow

ROOT = Path(__file__).resolve().parents[2]


def _json(rel: str) -> dict | None:
    p = ROOT / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


def overview(s: Session, cfg: dict, *, brief: bool = False, page=None) -> dict:
    """`brief`: without the tables of the OCR benchmark, which are the bulk of the answer and are also given by the document
    intelligence route. `page`: the rows of the weakness register that are asked for (OPT-01)."""
    from ..cardio import registry as cardio
    from ..cardio import service as cardio_svc
    from ..dataquality.models import DataQualityReviewItem
    from ..knowledge.models import KnowledgeDocument
    reg = registry.get()
    weak = _json("governance/weaknesses.json")
    ill = _json("frontend/src/illustrations/registry.json")
    review = Counter(dict(s.execute(select(KnowledgeDocument.review_status, func.count())
                                    .where(KnowledgeDocument.status == "active")
                                    .group_by(KnowledgeDocument.review_status)).all()))
    dq = Counter(dict(s.execute(select(DataQualityReviewItem.status, func.count()).group_by(DataQualityReviewItem.status)).all()))
    models = cardio.models()
    approved, _refused = cardio_svc.approved_models(s, cfg)
    assets = (ill or {}).get("assets", [])
    doc_intel = dashboard.document_intelligence(s)
    extraction = doc_intel["synthetic"]
    if brief:
        extraction = {k: v for k, v in extraction.items() if k in ("status", "source", "dataset", "note")}
    items = [] if weak is None else [{"id": w["id"], "title": w["title"], "severity": w["severity"], "status": w["status"],
                                      "phases": [str(a["phase"]) for a in w["assigned"] if a.get("phase")]}
                                     for w in weak["weaknesses"]]
    if page is not None:
        items = list(page.cut(items))
    return {
        "note": "Counts and recorded results only. Nothing here approves content or releases a capability.",
        "operational": {
            "note": "Live counts from this deployment. They describe work waiting, not accuracy. Counts from 1 to "
                    f"{dashboard.SMALL_COUNT - 1} in patient-derived records are suppressed.",
            "review_queue": workflow.queue_stats(s),
            "evidence_documents": {k: review.get(k, 0) for k in ("pending_review", "approved", "rejected")},
            "data_quality_groups": {k: dashboard._cell(v) for k, v in sorted(dq.items())},
            "extraction": doc_intel["operational"],
        },
        "evaluation": {
            "note": "Recorded results on synthetic or developer-written sets. They are not clinical validation and do not "
                    "describe real patients.",
            "extraction": extraction,
            "emergency": dashboard.emergency_results(),
            "lab_extraction": dashboard.lab_results(),
            "source": "docs/evaluation/",
        },
        "cardio_methods": {"registered": len(models), "approved": len(approved),
                           "methods": [{"model_id": k, "name": m["name"], "category": m["category"],
                                        "implementation": m["implementation_status"], "approved": k in approved}
                                       for k, m in models.items()]},
        "illustrations": {"total": len(assets) if ill else None,
                          "by_review_status": dict(Counter(a["clinical_review_status"] for a in assets)),
                          "by_licence": dict(Counter(a["license"] for a in assets)),
                          "policy": cfg["ILLUSTRATION_POLICY"]},
        "weaknesses": None if weak is None else {
            "total": len(weak["weaknesses"]), "by_status": dict(Counter(w["status"] for w in weak["weaknesses"])),
            "items": items, **(page.info() if page is not None else {})},
        "safety": {"hazards": len(reg.hazards), "open": sum(h["status"] == "open" for h in reg.hazards),
                   "capabilities": dashboard.status_levels(s)},
    }
