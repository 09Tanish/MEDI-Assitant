"""
Clinical assurance API (Phase 9B).

Public (no personal data):
GET  /api/v1/assurance/registry                 intended use, capabilities, claims (with effective eligibility), gates,
                                                hazard summary
GET  /api/v1/assurance/release-status           per-capability gate status (no decider identities)
GET  /api/v1/assurance/dashboard                measured results from committed files + status levels + counts
Signed in:
POST /api/v1/assurance/incidents                report a safety incident {"category", "reported_severity"?,
                                                "capability_id"?, "description"}; emergency wording gets 112 guidance
GET  /api/v1/assurance/incidents                my reports
Administrator:
GET   /api/v1/admin/assurance/incidents[?status=]
PATCH /api/v1/admin/assurance/incidents/<id>    {"status", "note", "linked_hazards"?}
Clinician or administrator (governance content only, never patient records):
GET  /api/v1/admin/assurance/gates/<capability> gate status with deciders and evidence references
POST /api/v1/admin/assurance/gates              {"capability_id", "gate_id", "decision", "evidence_ref", "rationale",
                                                "decider_name", "attestation": true}; role per gate catalogue
GET  /api/v1/admin/assurance/review-items       list with consensus
POST /api/v1/admin/assurance/review-items       {"item_type", "ref", "title", "content", "required_reviewers"?}
GET  /api/v1/admin/assurance/review-items/<id>  item, content, decisions
GET  /api/v1/admin/assurance/reviewer-agreement pairwise agreement / Cohen's kappa
Phase 18B review workflow (administrator unless stated):
GET  /api/v1/admin/assurance/review-queue        workflow-state counts (clinician or administrator)
POST /api/v1/admin/assurance/reviewer-credentials {"user_id","full_name","qualification","registration_body",
                                                  "registration_number","verification_ref","scope","expires_on"}
                                                  (verifier must be another admin)
POST /api/v1/admin/assurance/reviewer-credentials/<id>/revoke {"reason"}
POST /api/v1/admin/assurance/review-items/<id>/assignments {"reviewer_user_id"}
POST /api/v1/admin/assurance/review-items/<id>/retire {"reason"}
Clinician:
POST /api/v1/admin/assurance/review-items/<id>/decisions
     {"decision", "comments"?, "coi_declared", "coi_details"?, "content_checksum"}  (name and qualification come from the
     verified qualification; "reviewer_name" and "qualification" are accepted from older pages and ignored)
Two independent reviews of stored content (assurance/dual_review.py; clinician or administrator):
POST /api/v1/admin/assurance/content-reviews                 {"kind", "key", "version"?} the server reads the content
GET  /api/v1/admin/assurance/content-reviews?kind=&key=&version=   does a finished dual review of it count now, else why not
POST /api/v1/admin/assurance/review-items/<id>/revoke        {"reason"}
GET  /api/v1/admin/assurance/review-items/<id>/history       every step with person and time
"""

from __future__ import annotations

from flask import current_app, jsonify, request

from ..api import bp, rate_limit
from ..core import audit
from ..core.authz import login_required, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..core.paging import Page
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import dashboard, display, dual_review
from . import registry as reg
from . import service
from .gates import capability_status, record_decision


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _effective_claims(s) -> list[dict]:
    r = reg.get()
    out = []
    for c in r.claims:
        st = capability_status(s, c["capability"], r, _cfg())
        eligible = c["release_eligibility"] == "eligible" and st["all_passed"]
        out.append({**{k: c[k] for k in ("id", "exact_claim", "category", "capability", "application", "population", "evidence",
                                         "required_validation", "evidence_status", "clinical_approval_status",
                                         "regulatory_status", "release_eligibility")},
                    "effective_release_eligibility": ("prohibited" if c["release_eligibility"] == "prohibited"
                                                      else "eligible" if eligible else "not_eligible")})
    return out


@bp.get("/assurance/registry")
def assurance_registry():
    r = reg.get()
    s = get_session()
    out = {"registry_version": r.version, "intended_use": r.intended_use, "intended_uses": r.intended_uses,
           "capabilities": list(r.capabilities.values()), "gates": list(r.gates.values()),
           "claims": _effective_claims(s),
           "hazards": [{k: h[k] for k in ("id", "hazard", "capability", "status", "severity", "probability",
                                          "residual_risk", "engineer_note", "open_reason") if k in h}
                       for h in r.hazards]}
    s.rollback()
    return jsonify(out)


@bp.get("/assurance/release-status")
def assurance_release_status():
    s = get_session()
    out = []
    for cid in reg.get().capabilities:
        st = capability_status(s, cid, cfg=_cfg())
        for g in st["gates"]:
            g.pop("decision", None)
        out.append(st | {"application": reg.get().application_of(cid)})
    s.rollback()
    return jsonify({"environment": _cfg()["ENV_NAME"], "capabilities": out,
                    "note": "Passing automated tests never passes a gate. Capabilities under runtime release gates "
                            "are refused in production until every required gate has a recorded human decision."})


@bp.get("/assurance/dashboard")
def assurance_dashboard():
    s = get_session()
    out = {"status_levels": dashboard.status_levels(s), "emergency": dashboard.emergency_results(),
           "claim_verification": dashboard.claim_verification_results(), "lab_extraction": dashboard.lab_results(),
           "claims": {"total": len(reg.get().claims),
                      "eligible": sum(1 for c in _effective_claims(s)
                                      if c["effective_release_eligibility"] == "eligible")},
           "hazards": {"total": len(reg.get().hazards),
                       "open": sum(1 for h in reg.get().hazards if h["status"] == "open")},
           "incidents": service.incident_counts(s), "review": service.reviewer_agreement(s),
           "disclaimer": "Technical measurements by the development team on developer-authored sets. None of these "
                         "results is clinical validation, and no capability is clinically validated or authorised "
                         "unless its gates say so."}
    s.rollback()
    return jsonify(out)


@bp.get("/admin/assurance/research-overview")
@roles_required(ROLE_ADMIN)
def research_overview():
    """Evidence dates and checksums plus the latest recorded security scan (administrators only)."""
    return jsonify(dashboard.research_overview())


@bp.get("/admin/assurance/document-intelligence")
@roles_required(ROLE_ADMIN)
def document_intelligence_overview():
    """Phase 21: synthetic benchmark results and (separately) aggregate operational counts. Administrators only."""
    user = require_user()
    s = get_session()
    out = dashboard.document_intelligence(s)
    s.rollback()
    audit.record("assurance.document_intelligence.view", actor_user_id=user.id)
    return jsonify(out)


# ------------------------------------------------------------------ incidents
@bp.post("/assurance/incidents")
@login_required
def report_incident():
    user = require_user()
    rate_limit("incident_report", user.id)
    data = json_body({"category", "reported_severity", "capability_id", "description"}, {"category", "description"})
    with transaction() as s:
        row = service.create_incident(s, user.id, data)
        out = service.incident_json(row)
    audit.record("assurance.incident.create", actor_user_id=user.id, target_type="incident_report", target_id=out["id"],
                 details={"kind": out["category"], "status": "new"})
    dec = current_app.extensions["medical_safety"].decide(data["description"])
    body = {"incident": out, "note": "Thank you. A member of the safety team will review this report. It is not "
                                     "monitored in real time: if anyone is in danger now, call 112."}
    if dec.status == "emergency":
        body["emergency"] = dec.response
    return jsonify(body), 201


@bp.get("/assurance/incidents")
@login_required
def my_incidents():
    user = require_user()
    s = get_session()
    out = [service.incident_json(r) for r in service.own_incidents(s, user.id)]
    s.rollback()
    return jsonify({"incidents": out})


@bp.get("/admin/assurance/incidents")
@roles_required(ROLE_ADMIN)
def admin_incidents():
    user, page = require_user(), Page.asked_for()
    s = get_session()
    out = [service.incident_json(r, staff=True) for r in page.cut(service.all_incidents(s, request.args.get("status")))]
    s.rollback()
    audit.record("assurance.incident.list", actor_user_id=user.id, details={"count": len(out)})
    return jsonify({"incidents": out, **page.info()})


@bp.patch("/admin/assurance/incidents/<incident_id>")
@roles_required(ROLE_ADMIN)
def admin_triage_incident(incident_id: str):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"status", "note", "linked_hazards"}, {"status", "note"})
    with transaction() as s:
        out = service.incident_json(service.triage_incident(s, incident_id, user.id, data), staff=True)
    audit.record("assurance.incident.triage", actor_user_id=user.id, target_type="incident_report",
                 target_id=incident_id, details={"status": out["status"]})
    return jsonify({"incident": out})


# ------------------------------------------------------------------ release gates
@bp.get("/admin/assurance/gates/<capability_id>")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_gate_status(capability_id: str):
    s = get_session()
    st = capability_status(s, capability_id, cfg=_cfg())
    s.rollback()
    if not st["known"]:
        raise ApiError(404, "unknown_capability", "No such capability.")
    return jsonify(st)


@bp.post("/admin/assurance/gates")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_record_gate():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"capability_id", "gate_id", "decision", "evidence_ref", "rationale", "decider_name",
                      "attestation"}, {"capability_id", "gate_id", "decision"})
    try:
        with transaction() as s:
            row = record_decision(s, capability_id=data["capability_id"], gate_id=data["gate_id"],
                                  decision=data["decision"], evidence_ref=data.get("evidence_ref"),
                                  rationale=data.get("rationale"), user=user, decider_name=data.get("decider_name"),
                                  attested=data.get("attestation"))
            out = {"id": row.id, "capability_id": row.capability_id, "gate_id": row.gate_id,
                   "decision": row.decision, "at": row.created_at.isoformat()}
    except ApiError as exc:
        audit.record("assurance.gate.decision", "failure", actor_user_id=user.id,
                     details={"error_code": exc.code, "capability": str(data.get("capability_id"))[:64],
                              "gate": str(data.get("gate_id"))[:64]})
        raise
    audit.record("assurance.gate.decision", actor_user_id=user.id, target_type="release_gate", target_id=out["id"],
                 details={"capability": out["capability_id"], "gate": out["gate_id"], "decision": out["decision"]})
    return jsonify({"decision": out}), 201


# ------------------------------------------------------------------ review portal
@bp.get("/admin/assurance/review-items")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_review_items():
    from sqlalchemy import select

    from .models import ReviewItem

    s, page = get_session(), Page.asked_for()
    items = page.cut(s.scalars(select(ReviewItem).order_by(ReviewItem.created_at.desc())).all())
    shown = display.describe(s, items, require_user().id)
    out = [service.item_json(i, service.decisions(s, i.id)) | shown[i.id] for i in items]
    s.rollback()
    return jsonify({"items": out, **page.info()})


@bp.post("/admin/assurance/review-items")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_create_review_item():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"item_type", "ref", "title", "content", "required_reviewers"},
                     {"item_type", "ref", "title", "content"})
    with transaction() as s:
        item = service.create_review_item(s, user.id, data)
        out = service.item_json(item, [], full=True)
    audit.record("assurance.review.item", actor_user_id=user.id, target_type="review_item", target_id=out["id"],
                 details={"kind": out["item_type"], "version": out["version"]})
    return jsonify({"item": out}), 201


@bp.get("/admin/assurance/review-items/<item_id>")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_review_item(item_id: str):
    from .models import ReviewItem

    s = get_session()
    item = s.get(ReviewItem, item_id)
    if item is None:
        raise ApiError(404, "not_found", "Not found.")
    viewer = require_user().id
    out = service.item_json(item, service.decisions(s, item_id), full=True, viewer=viewer)
    out |= display.describe(s, [item], viewer)[item.id]
    s.rollback()
    return jsonify({"item": out})


@bp.post("/admin/assurance/review-items/<item_id>/decisions")
@roles_required(ROLE_CLINICIAN)
def admin_review_decide(item_id: str):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"decision", "reviewer_name", "qualification", "comments", "coi_declared", "coi_details",
                      "content_checksum"}, {"decision", "content_checksum"})
    try:
        with transaction() as s:
            row = service.decide(s, item_id, user.id, data)
            out = {"id": row.id, "decision": row.decision, "coi_declared": row.coi_declared, "kind": row.kind,
                   "counted": row.slot is not None}
    except ApiError as exc:
        audit.record("assurance.review.decision", "denied" if exc.status == 403 else "failure", actor_user_id=user.id,
                     target_type="review_item", target_id=item_id[:32], details={"error_code": exc.code})
        raise
    audit.record("assurance.review.decision", actor_user_id=user.id, target_type="review_item", target_id=item_id,
                 details={"decision": out["decision"]})
    return jsonify({"decision": out}), 201


@bp.get("/admin/assurance/reviewer-agreement")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_reviewer_agreement():
    s = get_session()
    raw = request.args.get("min_shared", "5")
    if not raw.isdigit() or not 1 <= int(raw) <= 1000:
        raise ApiError(400, "invalid_field", "min_shared must be a whole number from 1 to 1000.", fields=["min_shared"])
    out = service.reviewer_agreement(s, min_shared=int(raw))
    s.rollback()
    return jsonify(out)



# ------------------------------------------------------------------ Phase 18B review workflow
@bp.get("/admin/assurance/review-queue")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_review_queue():
    from . import workflow

    s = get_session()
    out = workflow.queue_stats(s)
    s.rollback()
    return jsonify(out)


@bp.post("/admin/assurance/reviewer-credentials")
@roles_required(ROLE_ADMIN)
def admin_verify_credential():
    from . import workflow

    user = require_user()
    rate_limit("clinical_admin", user.id)
    required = {"user_id", "full_name", "qualification", "registration_body", "registration_number", "verification_ref", "scope",
                "expires_on"}
    data = json_body(required, required)
    with transaction() as s:
        row = workflow.verify_credential(s, user.id, data)
        out = {"id": row.id, "user_id": row.user_id, "status": row.status, "scope": row.scope}
    audit.record("assurance.reviewer.credential", actor_user_id=user.id, target_type="user", target_id=out["user_id"],
                 details={"credential": out["id"]})
    return jsonify({"credential": out}), 201


@bp.post("/admin/assurance/reviewer-credentials/<credential_id>/revoke")
@roles_required(ROLE_ADMIN)
def admin_revoke_credential(credential_id: str):
    from . import workflow

    user = require_user()
    data = json_body({"reason"}, {"reason"})
    with transaction() as s:
        row = workflow.revoke_credential(s, user.id, credential_id, data["reason"])
        out = {"id": row.id, "status": row.status}
    audit.record("assurance.reviewer.revoke", actor_user_id=user.id, target_type="credential", target_id=out["id"])
    return jsonify({"credential": out})


@bp.post("/admin/assurance/review-items/<item_id>/assignments")
@roles_required(ROLE_ADMIN)
def admin_assign_review(item_id: str):
    from . import workflow

    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"reviewer_user_id"}, {"reviewer_user_id"})
    with transaction() as s:
        workflow.assign(s, user.id, item_id, data["reviewer_user_id"])
    audit.record("assurance.review.assign", actor_user_id=user.id, target_type="review_item", target_id=item_id)
    return jsonify({"assigned": True}), 201


@bp.post("/admin/assurance/review-items/<item_id>/retire")
@roles_required(ROLE_ADMIN)
def admin_retire_review(item_id: str):
    from . import workflow

    user = require_user()
    data = json_body({"reason"}, {"reason"})
    with transaction() as s:
        workflow.retire(s, user.id, item_id, data["reason"])
    audit.record("assurance.review.retire", actor_user_id=user.id, target_type="review_item", target_id=item_id)
    return jsonify({"retired": True})


# ------------------------------------------------------------------ two independent reviews of stored content
@bp.post("/admin/assurance/content-reviews")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_open_content_review():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"kind", "key", "version"}, {"kind", "key"})
    with transaction() as s:
        item = dual_review.open_review(s, user.id, data["kind"], data["key"], data.get("version"))
        out = service.item_json(item, [], full=True)
    audit.record("assurance.content_review.open", actor_user_id=user.id, target_type="review_item", target_id=out["id"],
                 details={"kind": data["kind"], "version": out["version"]})
    return jsonify({"item": out}), 201


@bp.get("/admin/assurance/content-reviews")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_content_review_status():
    raw = request.args.get("version")
    if raw is not None and not raw.isdigit():
        raise ApiError(400, "invalid_field", "version must be a whole number.", fields=["version"])
    s = get_session()
    try:
        out = dual_review.subject_status(s, _cfg(), request.args.get("kind"), request.args.get("key"), int(raw) if raw else None)
    finally:
        s.rollback()
    return jsonify(out)


@bp.post("/admin/assurance/review-items/<item_id>/revoke")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_revoke_review(item_id: str):
    user = require_user()
    rate_limit("clinical_admin", user.id)
    data = json_body({"reason"}, {"reason"})
    with transaction() as s:
        dual_review.revoke(s, user, item_id, service.required_text(data["reason"], "reason", 500))
    audit.record("assurance.review.revoke", actor_user_id=user.id, target_type="review_item", target_id=item_id)
    return jsonify({"revoked": True})


@bp.get("/admin/assurance/review-items/<item_id>/history")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_review_history(item_id: str):
    s = get_session()
    out = dual_review.history(s, item_id)
    s.rollback()
    if not out:
        raise ApiError(404, "not_found", "Not found.")
    return jsonify({"events": out})
