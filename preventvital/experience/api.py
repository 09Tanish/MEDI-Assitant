"""
Patient experience API (Phase 22). Everything about a person is read and written for the signed-in user only.

GET    /api/v1/experience/body-systems                 educational body systems (no personal data, no sign-in)
GET    /api/v1/experience/body-systems/<id>            function quotes with sources, places on the drawing, conditions, tests
GET    /api/v1/experience/le8-readiness                which LE8 inputs exist; no points and no total
GET    /api/v1/experience/reports/compare?first=&second=
GET    /api/v1/experience/reports/<id>/export.pdf      the owner's own confirmed report summary; not stored
GET|POST /api/v1/experience/care                       appointments, reminders and questions typed by the user
PATCH|DELETE /api/v1/experience/care/<id>
GET    /api/v1/admin/experience/workspace              clinician and administrator overview (counts and statuses)
"""
from __future__ import annotations

from flask import current_app, jsonify, make_response, request

from ..api import bp, client_ip, rate_limit
from ..assurance import access
from ..core import audit
from ..core.authz import get_owned_or_404, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError
from ..core.paging import Page
from ..health.api import _body, _respond
from ..labs.models import LabObservation, LabReport
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import body, care, compare, export, le8_readiness, workspace


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _lab_user():
    from ..labs.api import _consented_user
    return _consented_user()


@bp.get("/experience/body-systems")
def body_systems():
    rate_limit("programs_public", client_ip())
    return jsonify(body.systems())


@bp.get("/experience/body-systems/<system_id>")
def body_system(system_id: str):
    rate_limit("programs_public", client_ip())
    s = get_session()
    try:
        return jsonify(body.system(s, system_id[:40]))
    finally:
        s.rollback()


@bp.get("/experience/le8-readiness")
def le8_inputs():
    user = require_user()
    rate_limit("health", user.id)
    s = get_session()
    try:
        return jsonify(le8_readiness.readiness(s, user.id))
    finally:
        s.rollback()


def _own_report(report_id: str) -> LabReport:
    r = get_owned_or_404(LabReport, report_id[:32])
    if r.status == "deleted":
        raise ApiError(404, "not_found", "Not found.")
    return r


@bp.get("/experience/reports/compare")
def compare_reports():
    user = _lab_user()
    ids = [request.args.get(k) or "" for k in ("first", "second")]
    if not all(ids):
        raise ApiError(400, "missing_fields", "Choose two reports.", fields=["first", "second"])
    for i in ids:
        _own_report(i)
    with transaction() as s:
        out = compare.compare(s, _cfg(), user.id, [s.get(LabReport, i) for i in ids])
    audit.record("lab.compare.view", actor_user_id=user.id, target_type="lab_report", target_id=ids[1],
                 details={"count": out["total"]})
    return jsonify(out)


@bp.get("/experience/reports/<report_id>/export.pdf")
def export_report(report_id: str):
    from sqlalchemy import select

    from ..interpretation import service as interp
    user = _lab_user()
    rate_limit("report_export", user.id)
    if _own_report(report_id).status != "confirmed":
        raise ApiError(409, "report_not_confirmed", "Review and confirm this report before exporting it.")
    with transaction() as s:
        summary = interp.report_summary(s, _cfg(), user.id, s.get(LabReport, report_id))
        prov = {o.id: {"page": (o.evidence or {}).get("page") or o.source_page, "corrected": bool(o.user_values and any(
                    k in o.user_values for k in ("value", "unit", "reference_range", "test_id", "printed_name")))}
                for o in s.scalars(select(LabObservation).where(LabObservation.report_id == report_id,
                                                                LabObservation.user_id == user.id))}
        interpreted = access.interpretation_allowed(s, _cfg())
    data = export.pdf(summary, provenance=prov, interpreted=interpreted)
    audit.record("lab.report.export", actor_user_id=user.id, target_type="lab_report", target_id=report_id,
                 details={"count": summary["totals"]["observations"]})
    resp = make_response(data)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = 'attachment; filename="preventvital-report-summary.pdf"'
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# --------------------------------------------------------------------------------------------- care notebook
def _care_user():
    user = require_user()
    rate_limit("health", user.id)
    s = get_session()
    try:
        care.require_consent(s, user.id)
    finally:
        s.rollback()
    return user


def _texts(data: dict) -> dict:
    return {k: data.get(k) for k in ("title", "notes")}


@bp.get("/experience/care")
def care_list():
    user = _care_user()
    s = get_session()
    try:
        return jsonify({"items": [care.item_json(i) for i in care.listing(s, user.id)], "note": care.NOTE})
    finally:
        s.rollback()


@bp.post("/experience/care")
def care_create():
    user = _care_user()
    data = _body()
    with transaction() as s:
        out = care.item_json(care.create(s, user.id, data))
    audit.record("care.item.create", actor_user_id=user.id, target_type="care_items", target_id=out["id"],
                 details={"kind": out["kind"]})
    return _respond({"item": out}, _texts(data), 201)


@bp.patch("/experience/care/<item_id>")
def care_update(item_id: str):
    user = _care_user()
    data = _body()
    with transaction() as s:
        out = care.item_json(care.update(s, user.id, item_id[:32], data))
    audit.record("care.item.update", actor_user_id=user.id, target_type="care_items", target_id=out["id"])
    return _respond({"item": out}, _texts(data))


@bp.delete("/experience/care/<item_id>")
def care_delete(item_id: str):
    user = _care_user()
    with transaction() as s:
        care.remove(s, user.id, item_id[:32])
    audit.record("care.item.delete", actor_user_id=user.id, target_type="care_items", target_id=item_id[:32])
    return jsonify({"status": "deleted"})


# --------------------------------------------------------------------------------------------- staff workspace
@bp.get("/admin/experience/workspace")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def staff_workspace():
    user = require_user()
    rate_limit("clinical_admin", user.id)
    detail = request.args.get("detail") or "full"
    if detail not in ("full", "summary"):
        raise ApiError(400, "invalid_field", "detail must be 'full' or 'summary'.", fields=["detail"])
    page = Page.asked_for()
    s = get_session()
    try:
        out = workspace.overview(s, _cfg(), brief=detail == "summary", page=page)
    finally:
        s.rollback()
    audit.record("staff.workspace.view", actor_user_id=user.id)
    return jsonify(out)
