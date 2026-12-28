"""
/api/v1/labs/* — lab report upload, review, correction, confirmation and history.

Every route requires a signed-in user; every route except DELETE requires both
`health_data_storage` and `lab_report_processing` consent. Objects are always
loaded through ownership-filtered queries; access to another user's report
returns 404 and is audited as `authz.cross_user_denied`.
"""
from __future__ import annotations

import io
import re

from flask import current_app, jsonify, request, send_file
from pydantic import ValidationError
from werkzeug.exceptions import RequestEntityTooLarge

from ..api import bp, rate_limit
from ..core import audit
from ..core.authz import get_owned_or_404, login_required, owned_query, require_user
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..core.paging import Page
from . import jobs, service
from .catalogue import get_catalogue
from .models import LabObservation, LabReport
from .schemas import ConfirmRequest

UPLOAD_FIELD = "file"
_MULTIPART_OVERHEAD = 64 * 1024


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _invalid(exc: ValidationError) -> ApiError:
    fields = sorted({str(e["loc"][0]) for e in exc.errors() if e.get("loc")})
    return ApiError(400, "invalid_field", "Some fields are invalid.", fields=fields)


def _consented_user():
    user = require_user()
    service.file_store()  # 503 when lab storage is not configured
    service.require_consents(get_session(), user.id)
    return user


def _report(report_id: str) -> LabReport:
    report = get_owned_or_404(LabReport, report_id)
    if report.status == "deleted":
        raise ApiError(404, "not_found", "Not found.")
    return report


def _observation(report: LabReport, obs_id: str) -> LabObservation:
    obs = get_owned_or_404(LabObservation, obs_id)
    if obs.report_id != report.id:
        raise ApiError(404, "not_found", "Not found.")
    return obs


# ----------------------------------------------------------------- catalogue
@bp.get("/labs/catalogue")
@login_required
def lab_catalogue():
    return jsonify(get_catalogue().to_public())


# -------------------------------------------------------------------- upload
@bp.post("/labs/reports")
@login_required
def upload_report():
    user = require_user()
    cfg = _cfg()
    service.file_store(cfg)
    rate_limit("lab_upload", user.id)
    limit = cfg["LAB_MAX_UPLOAD_BYTES"]
    if request.content_length is not None and request.content_length > limit + _MULTIPART_OVERHEAD:
        raise ApiError(413, "file_too_large", f"Files must be {limit // (1024 * 1024)} MB or smaller.")
    request.max_content_length = limit + _MULTIPART_OVERHEAD
    request.max_form_parts = 4
    with transaction() as s:
        service.require_consents(s, user.id)
    try:
        files = request.files.getlist(UPLOAD_FIELD)
        extra = [k for k in request.files if k != UPLOAD_FIELD]
    except RequestEntityTooLarge as exc:
        raise ApiError(413, "file_too_large", f"Files must be {limit // (1024 * 1024)} MB or smaller.") from exc
    if extra or len(files) != 1:
        raise ApiError(400, "one_file_required", f"Upload exactly one file in the '{UPLOAD_FIELD}' field.")
    upload = files[0]
    data = upload.stream.read(limit + 1)
    if len(data) > limit:
        raise ApiError(413, "file_too_large", f"Files must be {limit // (1024 * 1024)} MB or smaller.")
    key = _idempotency_key()
    with transaction() as s:
        if key:
            existing = service.report_for_upload_key(s, user.id, key)
            if existing is not None:      # repeated request (network retry, double tap): same report, no new work
                return jsonify({"report": service.report_json(existing, detail=True),
                                "notices": ["idempotent_replay"]}), 200
        if not cfg["LAB_PROCESS_INLINE"]:
            jobs.check_capacity(s, user.id, cfg)
        report, notices = service.create_report(s, user.id, data, upload.filename, upload_key=key)
        if not cfg["LAB_PROCESS_INLINE"]:
            jobs.enqueue(s, report)
    if cfg["LAB_PROCESS_INLINE"]:
        with transaction() as s:
            report = s.get(LabReport, report.id)
            service.process_report(s, report, cfg)
    s = get_session()
    report = s.get(LabReport, report.id)
    return jsonify({"report": service.report_json(report, detail=True), "notices": notices}), \
        (201 if cfg["LAB_PROCESS_INLINE"] else 202)


_IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9_-]{16,128}$")


def _idempotency_key() -> str | None:
    raw = request.headers.get("Idempotency-Key")
    if raw is None:
        return None
    if not _IDEMPOTENCY_KEY.match(raw):
        raise ApiError(400, "invalid_idempotency_key", "Idempotency-Key must be 16-128 letters, digits, - or _.")
    return raw


# ---------------------------------------------------------------- read paths
@bp.get("/labs/reports")
@login_required
def list_reports():
    user, page = _consented_user(), Page.asked_for()
    s = get_session()
    reports = s.scalars(owned_query(LabReport).where(LabReport.status != "deleted")
                        .order_by(LabReport.created_at.desc())).all()   # consume before auditing (SQLite locks)
    same = service.same_file_uploads(s, user.id)
    audit.record("lab.report.list", actor_user_id=user.id)
    return jsonify({"reports": [{**service.report_json(r), "same_file": same.get(r.id)} for r in page.cut(reports)],
                    **page.info()})


@bp.get("/labs/reports/<report_id>")
@login_required
def get_report(report_id):
    user = _consented_user()
    report = _report(report_id)
    same = service.same_file_uploads(get_session(), user.id).get(report.id)
    audit.record("lab.report.view", actor_user_id=user.id, target_type="lab_report", target_id=report.id)
    return jsonify({"report": {**service.report_json(report, detail=True), "same_file": same}})


@bp.get("/labs/reports/<report_id>/status")
@login_required
def report_status(report_id):
    _consented_user()
    report = _report(report_id)
    return jsonify({"id": report.id, "status": report.status, "error_code": report.error_code,
                    "error_message": service.FAILURE_MESSAGES.get(report.error_code) if report.error_code else None,
                    "processing": service.processing_json(get_session(), report)})


@bp.post("/labs/reports/<report_id>/cancel")
@login_required
def cancel_processing(report_id):
    """Phase 21B: stop reading a report. Nothing extracted by the cancelled attempt is stored."""
    _consented_user()
    with transaction() as s:
        report = get_owned_or_404(LabReport, report_id)
        if report.status == "deleted":
            raise ApiError(404, "not_found", "Not found.")
        state = jobs.request_cancel(s, report)
    s = get_session()
    report = s.get(LabReport, report_id)
    return jsonify({"state": state, "report": service.report_json(report),
                    "processing": service.processing_json(s, report)}), 202 if state == "cancelling" else 200


@bp.post("/labs/reports/<report_id>/retry")
@login_required
def retry_processing(report_id):
    """Phase 21B: read a report again after a failure that can be transient (never after a refusal)."""
    _consented_user()
    cfg = _cfg()
    with transaction() as s:
        report = get_owned_or_404(LabReport, report_id)
        if report.status == "deleted":
            raise ApiError(404, "not_found", "Not found.")
        jobs.request_retry(s, report, cfg)
    if cfg["LAB_PROCESS_INLINE"]:
        with transaction() as s:
            service.process_report(s, s.get(LabReport, report_id), cfg)
    s = get_session()
    report = s.get(LabReport, report_id)
    return jsonify({"report": service.report_json(report, detail=True),
                    "processing": service.processing_json(s, report)}), 202


@bp.get("/labs/reports/<report_id>/file")
@login_required
def report_file(report_id):
    user = _consented_user()
    report = _report(report_id)
    if not report.storage_key:
        raise ApiError(404, "not_found", "The original file is no longer stored.")
    data = service.file_store().get(report.storage_key)
    audit.record("lab.report.file_download", actor_user_id=user.id, target_type="lab_report", target_id=report.id)
    # Images are shown inline; PDFs are downloaded (an inline PDF viewer would run uploaded content
    # in this origin, and the sandbox CSP below blocks browsers' PDF viewers anyway).
    resp = send_file(io.BytesIO(data), mimetype=report.content_type, as_attachment=report.file_kind == "pdf",
                     download_name="report" + {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg",
                                               "image/heic": ".heic"}.get(report.content_type, ""))
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; sandbox"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _image_response(png: bytes, extra: dict | None = None):
    resp = send_file(io.BytesIO(png), mimetype="image/png")
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Disposition"] = "inline"
    for k, v in (extra or {}).items():
        resp.headers[k] = v
    return resp


def _stored_original(report: LabReport) -> bytes:
    if not report.storage_key:
        raise ApiError(404, "not_found", "The original file is no longer stored.")
    return service.file_store().get(report.storage_key)


@bp.get("/labs/reports/<report_id>/pages/<int:page>/image")
@login_required
def report_page_image(report_id, page):
    """Phase 21 (OCR-13): the owner's own page, rendered from the encrypted original for side-by-side review."""
    from .docintel.render import RenderError, page_png
    user = _consented_user()
    rate_limit("lab_source_view", user.id)
    report = _report(report_id)
    try:
        png, info = page_png(_stored_original(report), report.file_kind, page, _cfg())
    except RenderError as exc:
        raise ApiError(404, "not_found", "That page is not available.") from exc
    audit.record("lab.report.page_view", actor_user_id=user.id, target_type="lab_report", target_id=report.id,
                 details={"page": page})
    return _image_response(png, {"X-Render-Scale": str(info["scale"])})


@bp.get("/labs/reports/<report_id>/observations/<obs_id>/source")
@login_required
def observation_source_region(report_id, obs_id):
    """Phase 21 (OCR-13): a crop of the original around the region this observation was read from."""
    from .docintel.render import RenderError, region_png
    user = _consented_user()
    rate_limit("lab_source_view", user.id)
    report = _report(report_id)
    obs = _observation(report, obs_id)
    ev = obs.evidence or {}
    if not ev.get("bbox") or not ev.get("page"):
        raise ApiError(404, "not_found", "No source region was recorded for this result.")
    try:
        png = region_png(_stored_original(report), report.file_kind, int(ev["page"]), ev["bbox"], _cfg())
    except RenderError as exc:
        raise ApiError(404, "not_found", "No source region is available for this result.") from exc
    audit.record("lab.observation.source_view", actor_user_id=user.id, target_type="lab_observation",
                 target_id=obs.id)
    return _image_response(png)


@bp.get("/labs/reports/<report_id>/observations")
@login_required
def report_observations(report_id):
    user = _consented_user()
    report = _report(report_id)
    cfg = _cfg()
    audit.record("lab.observations.read", actor_user_id=user.id, target_type="lab_report", target_id=report.id)
    return jsonify({"report_id": report.id, "status": report.status,
                    "observations": [service.observation_json(o, cfg) for o in report.observations]})


@bp.get("/labs/reports/<report_id>/revisions")
@login_required
def report_revisions(report_id):
    _consented_user()
    report = _report(report_id)
    return jsonify({"report_id": report.id, "revisions": service.revisions(get_session(), report)})


# --------------------------------------------------------------- corrections
@bp.patch("/labs/reports/<report_id>/observations/<obs_id>")
@login_required
def correct_observation(report_id, obs_id):
    _consented_user()
    data = json_body({"test_id", "printed_name", "value", "unit", "reference_range", "reason", "verified_fields"})
    with transaction() as s:
        report = _report(report_id)
        obs = _observation(report, obs_id)
        try:
            service.correct_observation(s, report, obs, data)
        except ValidationError as exc:
            raise _invalid(exc) from exc
    return jsonify({"observation": service.observation_json(obs, _cfg()),
                    "report": service.report_json(report, detail=True)})


@bp.post("/labs/reports/<report_id>/observations")
@login_required
def add_observation(report_id):
    """Audit package 3: add a result the reader missed, typed by the person from the report."""
    _consented_user()
    data = json_body({"printed_name", "value", "unit", "reference_range", "line_id", "page"})
    with transaction() as s:
        report = _report(report_id)
        try:
            obs = service.add_observation(s, report, data)
        except ValidationError as exc:
            raise _invalid(exc) from exc
    return jsonify({"observation": service.observation_json(obs, _cfg()),
                    "report": service.report_json(report, detail=True)}), 201


@bp.post("/labs/reports/<report_id>/unread-lines")
@login_required
def check_unread_lines(report_id):
    """Audit package 3: the person compared unread lines with the report; they hold no result."""
    _consented_user()
    data = json_body({"line_ids", "all"})
    with transaction() as s:
        report = _report(report_id)
        try:
            service.check_unread_lines(s, report, data)
        except ValidationError as exc:
            raise _invalid(exc) from exc
    return jsonify({"report": service.report_json(report, detail=True)})


@bp.patch("/labs/reports/<report_id>/metadata")
@login_required
def correct_metadata(report_id):
    _consented_user()
    data = json_body({"sample_date", "lab_name"})
    with transaction() as s:
        report = _report(report_id)
        try:
            service.correct_metadata(s, report, data)
        except ValidationError as exc:
            raise _invalid(exc) from exc
    return jsonify({"report": service.report_json(report, detail=True)})


@bp.post("/labs/reports/<report_id>/confirm")
@login_required
def confirm_report(report_id):
    _consented_user()
    data = request.get_json(silent=True)
    data = {} if data is None else data
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Request body must be a JSON object.")
    try:
        body = ConfirmRequest.model_validate(data)
    except ValidationError as exc:
        raise _invalid(exc) from exc
    try:
        with transaction() as s:
            report = _report(report_id)
            service.confirm_report(s, report, body.exclude)
    except ApiError as err:
        if err.code == "unresolved_warnings":
            audit.record("lab.report.confirm", "rejected", actor_user_id=require_user().id,
                         target_type="lab_report", target_id=report_id)
        raise
    cfg = _cfg()
    return jsonify({"report": service.report_json(report, detail=True),
                    "observations": [service.observation_json(o, cfg) for o in report.observations]})


# ------------------------------------------------------------------ deletion
@bp.delete("/labs/reports/<report_id>")
@login_required
def delete_report(report_id):
    service.file_store()
    with transaction() as s:
        report = _report(report_id)
        service.delete_report(s, report)
    return jsonify({"deleted": True, "id": report_id})


# ------------------------------------------------------------------- history
@bp.get("/labs/observations")
@login_required
def confirmed_observations():
    user = _consented_user()
    test_id = request.args.get("test_id") or None
    if test_id is not None and test_id not in get_catalogue().tests:
        raise ApiError(400, "unknown_test", "Unknown catalogue test id.")
    page = Page.asked_for()
    from ..dataquality import service as dq      # lazy: dataquality reads this package
    s = get_session()
    repeats = dq.same_file_repeats(s, user.id)
    items = [{**r, "counted": r["observation_id"] not in repeats}
             for r in page.cut(service.confirmed_history(s, user.id, test_id))]
    audit.record("lab.history.read", actor_user_id=user.id, details={"observations": len(items)})
    return jsonify({"observations": items, **page.info()})
