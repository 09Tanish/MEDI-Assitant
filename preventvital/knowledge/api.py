"""
/api/v1/knowledge/*        public, anonymous allowed: grounded Q&A, sources, categories, health
/api/v1/admin/knowledge/*  ingestion and index management: admin; clinical review: clinician

Privacy
  * Questions are not stored, logged or audited, and are never combined with
    profiles or lab results. Nothing personal is retrieved.
  * A hosted (external) LLM is used only for a signed-in user who has granted
    `third_party_ai_processing` consent; otherwise answers are generated
    locally (Ollama) or extractively.
Failure isolation
  * Any knowledge-index failure returns a 503 for these endpoints only. The
    anonymous MediBot chatbot (/api/chat) does not use this module.
"""

from __future__ import annotations

import logging

from flask import current_app, jsonify, request
from sqlalchemy import func, select
from werkzeug.exceptions import RequestEntityTooLarge

from ..api import bp, client_ip, rate_limit
from ..consent.service import has_consent
from ..core import audit
from ..core.authz import current_user, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..models import ROLE_ADMIN, ROLE_CLINICIAN
from . import answer
from .documents import DocumentError, load_document
from .models import KnowledgeChunk, KnowledgeDocument
from .retrieval import MODES
from .service import KnowledgeError, get_service
from .vectorstore import VectorStoreUnavailable

log = logging.getLogger(__name__)
_MULTIPART_OVERHEAD = 64 * 1024
UPLOAD_FIELD = "file"
METADATA_FIELDS = (
    "doc_key",
    "title",
    "organization",
    "source_url",
    "publication_date",
    "guideline_version",
    "license",
    "category",
    "language",
)


def _cfg() -> dict:
    return current_app.extensions["preventvital"].cfg


def _visible_review_statuses() -> tuple[str, ...]:
    cfg = _cfg()
    if cfg["KNOWLEDGE_ALLOW_UNREVIEWED"] and cfg["ENV_NAME"] != "production":
        return ("approved", "pending_review")
    return ("approved",)


def _knowledge_error(exc: KnowledgeError) -> ApiError:
    return ApiError(exc.status, exc.code, exc.message)


def source_json(d: KnowledgeDocument, *, admin: bool = False) -> dict:
    out = {
        "doc_key": d.doc_key,
        "version": d.version,
        "title": d.title,
        "organization": d.organization,
        "source_url": d.source_url,
        "publication_date": d.publication_date,
        "guideline_version": d.guideline_version,
        "license": d.license,
        "category": d.category,
        "language": d.language,
        "file_format": d.file_format,
        "checksum": d.checksum,
        "ingested_at": d.ingested_at.isoformat(),
        "review_status": d.review_status,
        "reviewed_at": d.reviewed_at.isoformat() if d.reviewed_at else None,
        "chunk_count": d.chunk_count,
        "cited_sources": (d.extra or {}).get("cited_sources"),
    }
    if admin:
        out.update(
            {
                "id": d.id,
                "status": d.status,
                "file_name": d.file_name,
                "ingested_by": d.ingested_by,
                "reviewer_user_id": d.reviewer_user_id,
                "reviewer_name": d.reviewer_name,
                "review_note": d.review_note,
                "flagged_chunks": d.flagged_chunks,
                "embedding_model": d.embedding_model,
                "indexed_at": d.indexed_at.isoformat() if d.indexed_at else None,
            }
        )
    return out


# ------------------------------------------------------------------ public
@bp.post("/knowledge/ask")
def knowledge_ask():
    rate_limit("knowledge_ask", client_ip())
    data = json_body({"question", "mode", "category"}, {"question"})
    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ApiError(400, "invalid_field", "Please type a question.", fields=["question"])
    if len(question) > _cfg()["KNOWLEDGE_MAX_QUESTION_CHARS"]:
        raise ApiError(400, "question_too_long", "Please keep the question under 1000 characters.")
    mode = data.get("mode") or "hybrid"
    if mode not in MODES:
        raise ApiError(400, "invalid_field", "Unknown retrieval mode.", fields=["mode"])
    category = data.get("category")
    if category is not None and (not isinstance(category, str) or len(category) > 64):
        raise ApiError(400, "invalid_field", "Invalid category.", fields=["category"])
    s = get_session()
    user = current_user()
    third_party = bool(user) and has_consent(s, user.id, "third_party_ai_processing")
    try:
        result = answer.ask(
            get_service(),
            s,
            current_app.extensions["medibot"],
            question,
            mode=mode,
            filters={"category": category} if category else None,
            third_party_consent=third_party,
        )
    except Exception as exc:  # noqa: BLE001 - the knowledge index must never take the app down
        log.error("Knowledge answer failed: %s", type(exc).__name__)  # never the question text
        raise ApiError(
            503,
            "knowledge_unavailable",
            "The knowledge service is unavailable right now. For urgent symptoms call 112.",
        ) from exc
    finally:
        s.rollback()  # read-only; release any lock before the response
    return jsonify(result)


@bp.get("/knowledge/sources")
def knowledge_sources():
    s = get_session()
    q = (
        select(KnowledgeDocument)
        .where(KnowledgeDocument.status == "active", KnowledgeDocument.review_status.in_(_visible_review_statuses()))
        .order_by(KnowledgeDocument.organization, KnowledgeDocument.title)
    )
    if request.args.get("category"):
        q = q.where(KnowledgeDocument.category == request.args["category"][:64])
    docs = s.scalars(q).all()
    return jsonify({"sources": [source_json(d) for d in docs], "count": len(docs)})


def _visible_doc(doc_key: str) -> KnowledgeDocument:
    doc = get_service().active(get_session(), doc_key)
    if doc is None or doc.review_status not in _visible_review_statuses():
        raise ApiError(404, "not_found", "Not found.")
    return doc


@bp.get("/knowledge/sources/<path:doc_key>")
def knowledge_source(doc_key):
    doc = _visible_doc(doc_key)
    return jsonify(
        {
            "source": source_json(doc),
            "chunks": [{"chunk_id": c.id, "seq": c.seq, "page": c.page, "section": c.section} for c in doc.chunks],
        }
    )


@bp.get("/knowledge/chunks/<chunk_id>")
def knowledge_chunk(chunk_id):
    s = get_session()
    chunk = s.get(KnowledgeChunk, chunk_id[:32])
    doc = s.get(KnowledgeDocument, chunk.document_id) if chunk else None
    if doc is None or doc.status != "active" or doc.review_status not in _visible_review_statuses():
        raise ApiError(404, "not_found", "Not found.")
    return jsonify(
        {
            "chunk": {
                "chunk_id": chunk.id,
                "seq": chunk.seq,
                "page": chunk.page,
                "section": chunk.section,
                "text": chunk.text,
                "flags": chunk.flags or [],
            },
            "source": source_json(doc),
        }
    )


@bp.get("/knowledge/categories")
def knowledge_categories():
    rows = (
        get_session()
        .execute(
            select(KnowledgeDocument.category, func.count(KnowledgeDocument.id))
            .where(KnowledgeDocument.status == "active", KnowledgeDocument.review_status == "approved")
            .group_by(KnowledgeDocument.category)
            .order_by(KnowledgeDocument.category)
        )
        .all()
    )
    return jsonify(
        {
            "categories": [{"category": c or "uncategorised", "documents": n} for c, n in rows],
            "note": "Only clinically approved sources are listed.",
        }
    )


def _health(detailed: bool) -> dict:
    try:
        return get_service().health(get_session(), detailed=detailed)
    except Exception as exc:  # noqa: BLE001
        log.error("Knowledge health failed: %s", type(exc).__name__)
        return {"enabled": False, "ready": False, "vector_store_ok": False}


@bp.get("/knowledge/health")
def knowledge_health():
    """Liveness and status. Always 200 while the app is up."""
    h = _health(detailed=False)
    public = {
        k: h.get(k)
        for k in (
            "ready",
            "vector_store_ok",
            "embedding_backend",
            "embedding_model",
            "semantic_model",
            "documents",
            "unreviewed_allowed",
            "llm_provider",
        )
    }
    return jsonify(public)


@bp.get("/knowledge/ready")
def knowledge_ready():
    """Readiness: 503 until the vector store is reachable and there is answerable content."""
    h = _health(detailed=False)
    return jsonify({"ready": bool(h.get("ready"))}), (200 if h.get("ready") else 503)


# ------------------------------------------------------------------ admin
@bp.get("/admin/knowledge/documents")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_list_documents():
    user = require_user()
    status = request.args.get("review_status")
    if status and status not in ("approved", "pending_review", "rejected"):
        raise ApiError(400, "invalid_field", "Unknown review status.", fields=["review_status"])
    docs = get_service().documents(
        get_session(), review_status=status, include_inactive=request.args.get("include_inactive") == "1"
    )
    out = [source_json(d, admin=True) for d in docs]
    get_session().rollback()
    audit.record("knowledge.documents.list", actor_user_id=user.id, details={"count": len(out)})
    return jsonify({"documents": out, "count": len(out)})


@bp.get("/admin/knowledge/health")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_health():
    return jsonify(_health(detailed=True))


def _read_upload(limit: int) -> tuple[bytes, str, dict]:
    if request.content_length is not None and request.content_length > limit + _MULTIPART_OVERHEAD:
        raise ApiError(413, "file_too_large", "The document is larger than the allowed size.")
    request.max_content_length = limit + _MULTIPART_OVERHEAD
    request.max_form_parts = 20
    try:
        files = request.files.getlist(UPLOAD_FIELD)
        form = request.form
    except RequestEntityTooLarge as exc:
        raise ApiError(413, "file_too_large", "The document is larger than the allowed size.") from exc
    if len(files) != 1 or [k for k in request.files if k != UPLOAD_FIELD]:
        raise ApiError(400, "one_file_required", f"Upload exactly one file in the '{UPLOAD_FIELD}' field.")
    unknown = sorted(set(form) - set(METADATA_FIELDS))
    if unknown:
        raise ApiError(400, "unknown_fields", "Unknown fields.", fields=unknown)
    data = files[0].stream.read(limit + 1)
    if len(data) > limit:
        raise ApiError(413, "file_too_large", "The document is larger than the allowed size.")
    meta = {k: v for k, v in form.items() if v != ""}
    return data, files[0].filename or "", meta


@bp.post("/admin/knowledge/documents")
@roles_required(ROLE_ADMIN)
def admin_ingest_document():
    user = require_user()
    rate_limit("knowledge_admin", user.id)
    cfg = _cfg()
    data, filename, meta = _read_upload(cfg["KNOWLEDGE_MAX_DOCUMENT_BYTES"])
    try:
        loaded = load_document(data, filename, meta, max_bytes=cfg["KNOWLEDGE_MAX_DOCUMENT_BYTES"])
    except DocumentError as exc:
        audit.record("knowledge.document.ingest", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise ApiError(400, exc.code, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - pydantic metadata errors
        fields = sorted({str(e["loc"][0]) for e in getattr(exc, "errors", lambda: [])() if e.get("loc")})
        raise ApiError(400, "invalid_metadata", "Document metadata is missing or invalid.", fields=fields) from exc
    with transaction() as s:
        out = get_service().ingest(s, loaded, actor_user_id=user.id)
        doc_json = source_json(out.document, admin=True)
    audit.record(
        "knowledge.document.ingest",
        actor_user_id=user.id,
        target_type="knowledge_document",
        target_id=doc_json["id"],
        details={"outcome": out.outcome, "version": doc_json["version"], "count": doc_json["chunk_count"]},
    )
    status = 201 if out.outcome != "unchanged" else 200
    return jsonify(
        {"document": doc_json, "outcome": out.outcome, "indexed": out.indexed, "index_error": out.index_error}
    ), status


@bp.post("/admin/knowledge/import-medibot")
@roles_required(ROLE_ADMIN)
def admin_import_medibot():
    user = require_user()
    rate_limit("knowledge_admin", user.id)
    from ..config import BASE_DIR

    with transaction() as s:
        counts = get_service().import_medibot(
            s, BASE_DIR / "database" / "medical_knowledge.json", actor_user_id=user.id
        )
    audit.record("knowledge.import_medibot", actor_user_id=user.id, details={"count": counts["created"]})
    return jsonify({"result": counts})


@bp.post("/admin/knowledge/documents/<path:doc_key>/review")
@roles_required(ROLE_CLINICIAN)
def admin_review_document(doc_key):
    """Only clinicians record a clinical review decision; their identity is stored with it."""
    user = require_user()
    rate_limit("knowledge_admin", user.id)
    data = json_body({"decision", "reviewer_name", "note", "version"}, {"decision", "reviewer_name", "version"})
    name, note, version = data["reviewer_name"], data.get("note"), data["version"]
    if not isinstance(name, str) or not 3 <= len(name.strip()) <= 200:
        raise ApiError(400, "invalid_field", "Enter the reviewer's name and qualification.", fields=["reviewer_name"])
    if note is not None and (not isinstance(note, str) or len(note) > 1000):
        raise ApiError(400, "invalid_field", "The note is too long.", fields=["note"])
    if not isinstance(version, int) or isinstance(version, bool):
        raise ApiError(400, "invalid_field", "State the version you reviewed.", fields=["version"])
    try:
        with transaction() as s:
            doc, indexed, err = get_service().review(
                s,
                doc_key,
                data["decision"],
                reviewer_user_id=user.id,
                reviewer_name=name.strip(),
                note=note,
                version=version,
            )
            doc_json = source_json(doc, admin=True)
    except KnowledgeError as exc:
        raise _knowledge_error(exc) from exc
    audit.record(
        "knowledge.document.review",
        actor_user_id=user.id,
        target_type="knowledge_document",
        target_id=doc_json["id"],
        details={"decision": data["decision"], "version": version},
    )
    return jsonify({"document": doc_json, "indexed": indexed, "index_error": err})


@bp.delete("/admin/knowledge/documents/<path:doc_key>")
@roles_required(ROLE_ADMIN)
def admin_delete_document(doc_key):
    user = require_user()
    rate_limit("knowledge_admin", user.id)
    try:
        with transaction() as s:
            doc = get_service().delete(s, doc_key)
            doc_id = doc.id
    except KnowledgeError as exc:
        raise _knowledge_error(exc) from exc
    audit.record("knowledge.document.delete", actor_user_id=user.id, target_type="knowledge_document", target_id=doc_id)
    return jsonify({"deleted": doc_key})


@bp.post("/admin/knowledge/reindex")
@roles_required(ROLE_ADMIN)
def admin_reindex():
    user = require_user()
    rate_limit("knowledge_admin", user.id)
    data = json_body({"missing_only"})
    try:
        with transaction() as s:
            result = get_service().reindex(s, missing_only=bool(data.get("missing_only")))
    except VectorStoreUnavailable as exc:
        audit.record("knowledge.reindex", "failure", actor_user_id=user.id, details={"error_code": "unavailable"})
        raise ApiError(503, "vector_store_unavailable", "The vector store is unavailable.") from exc
    audit.record("knowledge.reindex", actor_user_id=user.id, details={"count": result["documents_indexed"]})
    return jsonify({"result": result})
