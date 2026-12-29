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
    anonymous MediBot chatbot (/api/chat) does not use this module; in production both follow the same release policy
    (knowledge/content_policy.py).
"""

from __future__ import annotations

import logging
from collections import Counter

from flask import current_app, jsonify, request
from sqlalchemy import func, select
from werkzeug.exceptions import RequestEntityTooLarge

from ..api import TOO_MANY_QUESTIONS, bp, client_ip, rate_limit
from ..assurance import display
from ..assurance import dual_review
from . import content_policy
from ..consent.service import has_consent
from ..core import audit
from ..core.authz import current_user, require_user, roles_required
from ..core.db import get_session, transaction
from ..core.errors import ApiError, json_body
from ..core.paging import Page
from ..core.models import ROLE_ADMIN, ROLE_CLINICIAN
from . import answer, unanswered
from .documents import DocumentError, load_document
from .models import MEDIBOT_PREFIX, KnowledgeChunk, KnowledgeDocument, KnowledgeSource, own_library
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
@display.on_sources
def _source_register(s):
    """For the review list (UX-10): the real title and the source of an item."""
    return s.scalars(select(KnowledgeSource))


@bp.post("/knowledge/ask")
def knowledge_ask():
    rate_limit("knowledge_ask", client_ip(), TOO_MANY_QUESTIONS)
    data = json_body({"question", "mode", "category"}, {"question"})
    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ApiError(400, "invalid_field", "Please type a question.", fields=["question"])
    if len(question) > _cfg()["KNOWLEDGE_MAX_QUESTION_CHARS"]:
        raise ApiError(400, "question_too_long", "Please keep the question under 1000 characters.")
    mode = data.get("mode") or _cfg().get("KNOWLEDGE_DEFAULT_MODE", "hybrid")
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
            current_app.extensions["medical_safety"],
            question,
            mode=mode,
            filters={"category": category} if category else None,
            third_party_consent=third_party,
        )
    except Exception as exc:  # noqa: BLE001 - the knowledge index must never take the app down
        log.error("Knowledge answer failed: %s", type(exc).__name__)  # never the question text
        unanswered.COUNTERS.record(unanswered.classify(None, error=True))
        raise ApiError(
            503,
            "knowledge_unavailable",
            "The knowledge service is unavailable right now. For urgent symptoms call 112.",
        ) from exc
    finally:
        s.rollback()  # read-only; release any lock before the response
    unanswered.COUNTERS.record(unanswered.classify(result, question))  # Phase 18B: aggregate counts only
    return jsonify(result)


@bp.get("/knowledge/sources")
def knowledge_sources():
    s = get_session()
    q = (
        select(KnowledgeDocument)
        .where(KnowledgeDocument.status == "active", KnowledgeDocument.review_status.in_(_visible_review_statuses()), own_library())
        .order_by(KnowledgeDocument.organization, KnowledgeDocument.title)
    )
    if request.args.get("category"):
        q = q.where(KnowledgeDocument.category == request.args["category"][:64])
    docs = content_policy.released_documents(s, _cfg(), s.scalars(q))
    return jsonify({"sources": [source_json(d) for d in docs], "count": len(docs)})


def _visible_doc(doc_key: str) -> KnowledgeDocument:
    doc = get_service().active(get_session(), doc_key)
    if doc is None or doc.doc_key.startswith(MEDIBOT_PREFIX) or doc.review_status not in _visible_review_statuses() \
            or content_policy.document_problem(get_session(), _cfg(), doc):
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
    if doc is None or doc.doc_key.startswith(MEDIBOT_PREFIX) or doc.status != "active" \
            or doc.review_status not in _visible_review_statuses() \
            or content_policy.document_problem(s, _cfg(), doc):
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
    s = get_session()
    docs = content_policy.released_documents(s, _cfg(), s.scalars(select(KnowledgeDocument).where(
        KnowledgeDocument.status == "active", KnowledgeDocument.review_status == "approved", own_library())))
    counts = Counter(d.category for d in docs)
    rows = sorted(counts.items(), key=lambda x: x[0] or "")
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
    page = Page.asked_for()
    docs = page.cut(get_service().documents(
        get_session(), review_status=status, include_inactive=request.args.get("include_inactive") == "1"
    ))
    out = [source_json(d, admin=True) for d in docs]
    get_session().rollback()
    audit.record("knowledge.documents.list", actor_user_id=user.id, details={"count": len(out)})
    return jsonify({"documents": out, "count": len(out), **page.info()})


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


# ------------------------------------------------------------------ PR 8: topics, evidence register, coverage
_PROFILE_CACHE: dict = {}


def _review_lookup(s) -> dict[str, str]:
    rows = s.execute(select(KnowledgeDocument.doc_key, KnowledgeDocument.review_status)
                     .where(KnowledgeDocument.status == "active")).all()
    out = dict(rows)
    if content_policy.enforced(_cfg()):  # an approval that does not release the source is not shown as approved
        ok = {d.doc_key for d in content_policy.released_documents(s, _cfg(), s.scalars(select(KnowledgeDocument).where(
            KnowledgeDocument.status == "active", KnowledgeDocument.review_status == "approved")))}
        out = {k: "not_released" if v == "approved" and k not in ok else v for k, v in out.items()}
    return out


def _profiles(s) -> tuple[dict, dict]:
    """Condition and biomarker profiles from the corpus, with each source's current review state (cached)."""
    from .corpus import corpus_files
    from .profiles import biomarker_profiles, condition_profiles

    review = _review_lookup(s)
    files = corpus_files()
    key = (len(files), max((p.stat().st_mtime for p in files), default=0), tuple(sorted(review.items())))
    if _PROFILE_CACHE.get("key") != key:
        from .profiles import _load_corpus

        docs = _load_corpus(files)
        _PROFILE_CACHE.update(key=key, conditions=condition_profiles(docs, review),
                              biomarkers=biomarker_profiles(docs, review))
    return _PROFILE_CACHE["conditions"], _PROFILE_CACHE["biomarkers"]


@bp.get("/knowledge/topics")
def knowledge_topics():
    """Topic navigation: conditions grouped by category, with how many visible sources cover each."""
    s = get_session()
    visible = set(_visible_review_statuses())
    conditions, biomarkers = _profiles(s)
    review = _review_lookup(s)
    groups: dict[str, list] = {}
    for cid, p in conditions.items():
        docs = [d for d in p["documents"] if review.get(d) in visible]
        groups.setdefault(p["category"], []).append({
            "condition_id": cid, "name": p["name"], "sources": len(docs),
            "approved_sources": sum(1 for d in p["documents"] if review.get(d) == "approved")})
    s.rollback()
    return jsonify({
        "categories": [{"category": c, "conditions": sorted(v, key=lambda x: x["name"])}
                       for c, v in sorted(groups.items())],
        "biomarkers": len(biomarkers),
        "note": "Counts show sources this deployment may use; unreviewed sources are usable only in development.",
    })


@bp.get("/knowledge/topics/<condition_id>")
def knowledge_topic(condition_id):
    from .models import KnowledgeSource

    s = get_session()
    conditions, _b = _profiles(s)
    p = conditions.get(condition_id[:80])
    if p is None:
        raise ApiError(404, "not_found", "Not found.")
    visible = set(_visible_review_statuses())
    review = _review_lookup(s)
    docs = {d.doc_key: d for d in s.scalars(select(KnowledgeDocument).where(
        KnowledgeDocument.status == "active", KnowledgeDocument.doc_key.in_(p["documents"]))).all()}
    srcs = {r.doc_key: r for r in s.scalars(select(KnowledgeSource).where(
        KnowledgeSource.doc_key.in_(p["documents"]))).all()}
    sources = []
    for key in p["documents"]:
        d = docs.get(key)
        if d is None or review.get(key) not in visible:
            continue
        reg = srcs.get(key)
        sources.append({**source_json(d), "geography": (d.extra or {}).get("geography") or [],
                        "population": (d.extra or {}).get("population") or [],
                        "content_kind": (d.extra or {}).get("content_kind"),
                        "limitations": (reg.limitations.split("\n") if reg and reg.limitations else []),
                        "retrieval_date": (d.extra or {}).get("retrieval_date")})
    dims = {k: {"status": v["status"],
                "sections": [x["section"] for x in v["sources"] if review.get(x["doc_key"]) in visible][:4]}
            for k, v in p["dimensions"].items()}
    s.rollback()
    return jsonify({"condition_id": condition_id, "name": p["name"], "category": p["category"], "sources": sources,
                    "dimensions": dims, "counts": p["counts"], "applicability_note": p["applicability_note"],
                    "missing_note": "A dimension marked missing has no acquired source section; nothing is written "
                                    "to fill the gap."})


@bp.get("/admin/knowledge/corpus")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_corpus_status():
    from .corpus_import import corpus_status

    s = get_session()
    out = corpus_status(s)
    out.pop("corpus_dir", None)
    out["health"] = _health(detailed=True)
    s.rollback()
    return jsonify(out)


@bp.get("/admin/knowledge/register")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_register():
    from .models import KnowledgeSource

    s = get_session()
    q = select(KnowledgeSource).order_by(KnowledgeSource.category, KnowledgeSource.source_id)
    for arg, col in (("category", KnowledgeSource.category), ("acquisition_status", KnowledgeSource.acquisition_status),
                     ("licensing_status", KnowledgeSource.licensing_status)):
        if request.args.get(arg):
            q = q.where(col == request.args[arg][:64])
    rows = s.scalars(q).all()
    cols = ("source_id", "doc_key", "method", "title", "organization", "journal", "url", "doi", "pmid", "pmcid",
            "publication_date", "guideline_version", "category", "topics", "population", "geography", "country",
            "study_type", "evidence_grade", "clinical_applicability", "copyright_status", "licensing_status", "license",
            "blocked_reason", "acquisition_status", "retrieval_date", "source_sha256", "last_error", "manifest_file")
    out = [{c: getattr(r, c) for c in cols} | {"limitations": r.limitations.split("\n") if r.limitations else []}
           for r in rows]
    s.rollback()
    return jsonify({"sources": out, "count": len(out)})


@bp.get("/admin/knowledge/coverage")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_coverage():
    from .profiles import coverage_matrix

    s = get_session()
    conditions, biomarkers = _profiles(s)
    s.rollback()
    matrix = coverage_matrix(conditions)
    bio = {k: {"name": v["name"], "counts": v["counts"], "clinical_context_required": v["clinical_context_required"]}
           for k, v in biomarkers.items()}
    return jsonify({"conditions": matrix, "biomarkers": bio,
                    "profile_counts": {c: p["counts"] for c, p in conditions.items()}})


@bp.get("/admin/knowledge/profiles/<kind>/<profile_id>")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_profile(kind, profile_id):
    s = get_session()
    conditions, biomarkers = _profiles(s)
    s.rollback()
    store = {"condition": conditions, "biomarker": biomarkers}.get(kind)
    if store is None or profile_id not in store:
        raise ApiError(404, "not_found", "Not found.")
    return jsonify(store[profile_id])


@bp.get("/admin/knowledge/duplicates")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_duplicates():
    s = get_session()
    dup = (select(KnowledgeChunk.text_sha).join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
           .where(KnowledgeDocument.status == "active").group_by(KnowledgeChunk.text_sha)
           .having(func.count(func.distinct(KnowledgeDocument.doc_key)) > 1))
    rows = s.execute(select(KnowledgeChunk.text_sha, KnowledgeDocument.doc_key, KnowledgeChunk.section)
                     .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
                     .where(KnowledgeDocument.status == "active", KnowledgeChunk.text_sha.in_(dup))).all()
    groups: dict[str, list] = {}
    for sha, key, section in rows:
        groups.setdefault(sha, []).append({"doc_key": key, "section": section})
    s.rollback()
    return jsonify({"duplicate_groups": [{"text_sha": k, "chunks": v} for k, v in groups.items()][:200],
                    "count": len(groups),
                    "note": "Identical chunk text in more than one document; retrieval already keeps only one copy."})


@bp.get("/admin/knowledge/errors")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_errors():
    from .models import KnowledgeIngestionError

    s = get_session()
    rows = s.scalars(select(KnowledgeIngestionError)
                     .order_by(KnowledgeIngestionError.occurred_at.desc()).limit(200)).all()
    out = [{"stage": r.stage, "source_id": r.source_id, "doc_key": r.doc_key, "error_code": r.error_code,
            "message": r.message, "occurred_at": r.occurred_at.isoformat(), "resolved": r.resolved_at is not None}
           for r in rows]
    s.rollback()
    return jsonify({"errors": out, "count": len(out)})


@bp.get("/admin/knowledge/gaps")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_gaps():
    from .models import KnowledgeSource
    from .profiles import REQUESTED_NOT_ACQUIRED

    s = get_session()
    conditions, _b = _profiles(s)
    blocked = s.scalars(select(KnowledgeSource)
                        .where(KnowledgeSource.acquisition_status.in_(("blocked", "failed")))).all()
    s.rollback()
    weakest = sorted(conditions.values(), key=lambda p: (p["counts"]["complete"], p["name"]))[:15]
    return jsonify({
        "requested_not_acquired": REQUESTED_NOT_ACQUIRED,
        "blocked_or_failed_sources": [{"source_id": b.source_id, "title": b.title,
                                       "status": b.acquisition_status,
                                       "licensing_status": b.licensing_status,
                                       "reason": b.blocked_reason or b.last_error}
                                      for b in blocked],
        "least_covered_conditions": [{"condition_id": p["condition_id"], "name": p["name"], "counts": p["counts"]}
                                     for p in weakest],
    })


@bp.get("/admin/knowledge/claims")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_claims():
    from .models import KnowledgeClaim

    s = get_session()
    q = select(KnowledgeClaim).order_by(KnowledgeClaim.claim_key)
    if request.args.get("claim_type"):
        q = q.where(KnowledgeClaim.claim_type == request.args["claim_type"][:32])
    rows = s.scalars(q).all()
    out = [{"claim_key": c.claim_key, "source_id": c.source_id, "claim_type": c.claim_type, "topic": c.topic,
            "statement": c.statement, "statement_sha": c.statement_sha, "location": c.location,
            "verified_in_source": c.verified_in_source,
            "review_status": c.review_status, "reviewer_name": c.reviewer_name,
            "reviewed_at": c.reviewed_at.isoformat() if c.reviewed_at else None} for c in rows]
    s.rollback()
    return jsonify({"claims": out, "count": len(out)})


@bp.post("/admin/knowledge/claims/<path:claim_key>/review")
@roles_required(ROLE_CLINICIAN)
def admin_review_claim(claim_key):
    """A clinician records a decision on one exact statement (identified by its text hash)."""
    from ..core.db import utcnow
    from .models import KnowledgeClaim

    user = require_user()
    rate_limit("knowledge_admin", user.id)
    data = json_body({"decision", "reviewer_name", "statement_sha"}, {"decision", "reviewer_name", "statement_sha"})
    if data["decision"] not in ("approved", "rejected", "pending_review"):
        raise ApiError(400, "invalid_field", "Unknown decision.", fields=["decision"])
    name = data["reviewer_name"]
    if not isinstance(name, str) or not 3 <= len(name.strip()) <= 200:
        raise ApiError(400, "invalid_field", "Enter the reviewer's name and qualification.", fields=["reviewer_name"])
    with transaction() as s:
        claim = s.scalar(select(KnowledgeClaim).where(KnowledgeClaim.claim_key == claim_key[:120]))
        if claim is None:
            raise ApiError(404, "not_found", "Not found.")
        if claim.statement_sha != data["statement_sha"]:
            raise ApiError(409, "statement_changed", "The statement changed since it was shown; review it again.")
        if data["decision"] == "approved":
            content_policy.require_dual(claim, _cfg())      # production: never on the word of one person (RB-2)
            name = dual_review.publisher_name(s, _cfg(), user.id, "claim", name)
        claim.review_status = data["decision"]
        claim.reviewer_user_id, claim.reviewer_name = user.id, name.strip()
        claim.reviewed_at = utcnow()
        claim_id = claim.id
    audit.record("knowledge.claim.review", actor_user_id=user.id, target_type="knowledge_claim", target_id=claim_id,
                 details={"decision": data["decision"]})
    return jsonify({"claim_key": claim_key, "review_status": data["decision"]})


@bp.post("/admin/knowledge/corpus/import")
@roles_required(ROLE_ADMIN)
def admin_import_corpus():
    """Import the corpus shipped with this deployment (server-side directory only; no client paths)."""
    from .corpus import CorpusError
    from .corpus_import import import_corpus, sync_claims, sync_register

    user = require_user()
    rate_limit("knowledge_admin", user.id)
    data = json_body({"category"})
    category = data.get("category")
    if category is not None and (not isinstance(category, str) or len(category) > 64):
        raise ApiError(400, "invalid_field", "Unknown category.", fields=["category"])
    try:
        with transaction() as s:
            reg = sync_register(s)
            claims = sync_claims(s)
            report = import_corpus(get_service(), s, category=category, actor_user_id=user.id)
    except CorpusError as exc:
        raise ApiError(400, exc.code, str(exc)) from exc
    audit.record("knowledge.corpus.import", actor_user_id=user.id,
                 details={"count": report.created + report.new_version, "outcome": f"failed={report.failed}"})
    return jsonify({"register": reg, "claims": claims, "result": report.as_dict()})


@bp.post("/admin/knowledge/manifests/validate")
@roles_required(ROLE_ADMIN)
def admin_validate_manifest():
    """Dry-run validation of a source manifest (JSON body). Nothing is written or fetched.

    Manifests cannot carry review or approval identity; such records are rejected here as on import.
    """
    from .corpus import CorpusError, parse_manifest

    user = require_user()
    rate_limit("knowledge_admin", user.id)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError(400, "invalid_json", "Send the manifest as a JSON object.")
    try:
        records = parse_manifest(body, "uploaded manifest")
    except CorpusError as exc:
        audit.record("knowledge.manifest.validate", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise ApiError(400, exc.code, str(exc)) from exc
    audit.record("knowledge.manifest.validate", actor_user_id=user.id, details={"count": len(records)})
    return jsonify({"valid": True, "records": len(records),
                    "by_method": {m: sum(1 for r in records if r.method == m) for m in {r.method for r in records}},
                    "note": "Valid manifests are added to knowledge/manifests/ through code review, then acquired."})


@bp.post("/admin/knowledge/source-candidates")
@roles_required(ROLE_ADMIN)
def admin_submit_url():
    """Record a URL as a candidate source. It is checked against the fetch allowlist and private-network rules, but
    NOT fetched: its licence must be verified and a manifest entry reviewed before any acquisition."""
    from .acquisition import ALLOWED_HOSTS, AcquisitionError, validate_url
    from .corpus import CATEGORIES
    from .models import KnowledgeSource

    user = require_user()
    rate_limit("knowledge_admin", user.id)
    data = json_body({"url", "title", "organization", "category"}, {"url", "title", "organization", "category"})
    url, title, org, cat = (data[k] for k in ("url", "title", "organization", "category"))
    if not all(isinstance(v, str) for v in (url, title, org, cat)) or cat not in CATEGORIES:
        raise ApiError(400, "invalid_field", "url, title, organization and a known category are required.")
    if not (3 <= len(title) <= 300 and 2 <= len(org) <= 200 and len(url) <= 500):
        raise ApiError(400, "invalid_field", "A field is too short or too long.")
    try:
        validate_url(url, ALLOWED_HOSTS)
    except AcquisitionError as exc:
        audit.record("knowledge.source_candidate", "failure", actor_user_id=user.id, details={"error_code": exc.code})
        raise ApiError(400, exc.code, "The URL is not allowed for acquisition: " + exc.message) from exc
    import hashlib

    source_id = "candidate_" + hashlib.sha256(url.encode()).hexdigest()[:16]
    with transaction() as s:
        if s.scalar(select(KnowledgeSource).where(KnowledgeSource.source_id == source_id)) is None:
            s.add(KnowledgeSource(source_id=source_id, method="candidate", title=title.strip(),
                                  organization=org.strip(), url=url, category=cat, licensing_status="metadata_only",
                                  acquisition_status="pending",
                                  blocked_reason="Candidate: licence and reuse permission not yet verified."))
    audit.record("knowledge.source_candidate", actor_user_id=user.id, target_type="knowledge_source",
                 target_id=source_id)
    return jsonify({"source_id": source_id, "acquisition_status": "pending",
                    "note": "Not fetched. Verify the licence and add a reviewed manifest entry to acquire it."}), 201


@bp.get("/admin/knowledge/evaluation")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_evaluation():
    """The committed evaluation results (measured by tools/evaluate_ncd.py), if present."""
    from ..config import BASE_DIR

    path = BASE_DIR / "docs" / "evaluation" / "ncd_cardiac_results.json"
    if not path.exists():
        return jsonify({"available": False})
    import json as _json

    return jsonify({"available": True, "results": _json.loads(path.read_text())})


@bp.get("/admin/knowledge/expansion")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_expansion():
    """PR 8B dashboard: committed, measured artefacts only (backlog, coverage snapshots, review packages, PR 8B
    evaluation). Nothing is computed from patient data; missing files are reported as unavailable."""
    import json as _json

    from ..config import BASE_DIR

    def load(rel: str):
        p = BASE_DIR / rel
        return _json.loads(p.read_text()) if p.exists() else None

    backlog = load("knowledge/backlog/gap_backlog.json")
    results = load("docs/evaluation/phase8b_results_summary.json")
    log = load("knowledge/manifests/acquisition_log.json") or {}
    statuses: dict[str, int] = {}
    for entry in log.values():
        statuses[entry.get("status", "unknown")] = statuses.get(entry.get("status", "unknown"), 0) + 1
    with transaction() as s:
        docs = get_service().documents(s)
        review: dict[str, int] = {}
        for d in docs:
            review[d.review_status] = review.get(d.review_status, 0) + 1
        chunks = sum(d.chunk_count for d in docs)
    return jsonify(
        {
            "acquisition": statuses,
            "registry": {"documents": len(docs), "chunks": chunks, "review_status": review},
            "coverage": {
                "before": load("knowledge/backlog/coverage_snapshot_before.json"),
                "after": load("knowledge/backlog/coverage_snapshot_after.json"),
            },
            "backlog": None
            if backlog is None
            else {"summary": backlog["summary"], "top_items": backlog["items"][:25], "totals": backlog["totals"]},
            "review_packages": load("knowledge/review/packages/INDEX.json"),
            "evaluation": results,
        }
    )


@bp.get("/admin/knowledge/evidence-intelligence")
@roles_required(ROLE_ADMIN, ROLE_CLINICIAN)
def admin_evidence_intelligence():
    """Phase 18B evidence-intelligence dashboard (aggregate figures only; no question text or personal data)."""
    from ..assurance import workflow
    from . import evidence_dashboard

    s = get_session()
    queue = workflow.queue_stats(s)
    s.rollback()
    return jsonify(evidence_dashboard.build(request.args, review_queue=queue,
                                            unanswered=unanswered.COUNTERS.snapshot()))
