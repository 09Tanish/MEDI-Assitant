"""
Phase 8: bring the acquired corpus into the existing knowledge registry and index.

  sync_register()  manifests + acquisition log  -> knowledge_sources (evidence register)
  import_corpus()  knowledge/corpus/**/*.json   -> KnowledgeService.ingest (always pending_review)

Nothing here can approve anything. A corpus file or manifest that tries to carry review or approval fields is
refused, and every imported version starts as pending_review, so it lands in the development-only
`unreviewed_dev` collection and never in production answers until a clinician reviews that exact version.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.db import utcnow
from . import vectorbank
from .corpus import (
    CORPUS_DIR,
    FORBIDDEN_MANIFEST_KEYS,
    LOG_PATH,
    MANIFEST_DIR,
    SourceRecord,
    corpus_files,
    load_manifests,
)
from .documents import DocumentError, LoadedDocument, load_document
from .embeddings import EmbeddingUnavailable
from .models import KnowledgeDocument, KnowledgeIngestionError, KnowledgeSource
from .vectorstore import VectorStoreUnavailable

_ACQ = {
    "acquired": "acquired",
    "unchanged": "acquired",
    "metadata_only": "metadata_only",
    "blocked": "blocked",
    "failed": "failed",
}
_REVIEW_KEYS = FORBIDDEN_MANIFEST_KEYS | {
    "review_status",
    "reviewer_name",
    "reviewer_user_id",
    "reviewed_at",
    "review_note",
}


@dataclass
class ImportReport:
    created: int = 0
    new_version: int = 0
    unchanged: int = 0
    not_indexed: int = 0
    failed: int = 0
    chunks: int = 0
    indexed_again: int = 0      # unchanged documents whose vectors were missing (a stop, a model that was not there)
    errors: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            k: getattr(self, k) for k in ("created", "new_version", "unchanged", "not_indexed", "failed", "chunks")
        } | {"errors": self.errors[:50]}


def _manifest_of(records: list[SourceRecord]) -> dict[str, str]:
    out = {}
    for path in sorted(MANIFEST_DIR.glob("*_sources.json")):
        try:
            for raw in json.loads(path.read_text()).get("sources", []):
                out[raw.get("source_id")] = path.name
        except (OSError, ValueError):
            continue
    return out


def sync_register(s: Session, *, records: list[SourceRecord] | None = None, log_path: Path = LOG_PATH) -> dict:
    """Upsert one knowledge_sources row per manifest record, with the acquisition outcome from the log."""
    records = records if records is not None else load_manifests()
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    manifest_files = _manifest_of(records)
    existing = {r.source_id: r for r in s.scalars(select(KnowledgeSource)).all()}
    counts = {"created": 0, "updated": 0}
    for rec in records:
        entry = log.get(rec.source_id, {})
        row = existing.get(rec.source_id)
        if row is None:
            row = KnowledgeSource(source_id=rec.source_id)
            s.add(row)
            counts["created"] += 1
        else:
            counts["updated"] += 1
        row.doc_key, row.method, row.title, row.organization = rec.doc_key, rec.method, rec.title, rec.organization
        row.authors, row.journal, row.url, row.doi = rec.authors or None, rec.journal, rec.url, rec.doi
        row.pmid, row.pmcid, row.publication_date = rec.pmid, rec.pmcid, rec.publication_date or entry.get("page_date")
        row.guideline_version, row.category, row.topics = rec.guideline_version, rec.category, rec.topics or None
        row.population, row.geography, row.country = rec.population or None, rec.geography or None, rec.country
        row.study_type, row.evidence_grade = rec.study_type, rec.evidence_grade
        row.clinical_applicability = rec.clinical_applicability
        row.limitations = "\n".join(rec.limitations) if isinstance(rec.limitations, list) else rec.limitations
        row.copyright_status, row.licensing_status, row.license = (
            rec.copyright_status,
            rec.licensing_status,
            rec.license,
        )
        row.blocked_reason = rec.blocked_reason
        row.acquisition_status = _ACQ.get(entry.get("status"), "pending")
        row.retrieval_date = entry.get("retrieval_date")
        row.source_sha256, row.corpus_sha256 = entry.get("source_sha256"), entry.get("corpus_sha256")
        row.last_error = (
            f"{entry.get('error_code')}: {entry.get('error')}"[:300] if entry.get("status") == "failed" else None
        )
        row.manifest_file = manifest_files.get(rec.source_id)
        row.updated_at = utcnow()
    s.flush()
    return counts


def _record_error(s: Session, stage: str, code: str, message: str, *, source_id=None, doc_key=None) -> dict:
    s.add(
        KnowledgeIngestionError(
            stage=stage, source_id=source_id, doc_key=doc_key, error_code=code, message=message[:500]
        )
    )
    return {"source_id": source_id, "doc_key": doc_key, "error_code": code, "message": message[:200]}


def check_import_document(data: dict) -> None:
    """Refuse corpus files that try to carry approval identity or are not in the corpus shape."""
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("metadata"), dict)
        or not isinstance(data.get("sections"), list)
    ):
        raise DocumentError("invalid_corpus_file", "A corpus file must be {'metadata': {...}, 'sections': [...]}.")
    meta = data["metadata"]
    found = (_REVIEW_KEYS & set(meta)) | (_REVIEW_KEYS & set(meta.get("extra") or {}))
    if found:
        raise DocumentError(
            "approval_fields_refused",
            "Imported files cannot set review or approval fields: " + ", ".join(sorted(found)),
        )


def read_files(files: list[Path]) -> tuple[list[tuple[str, LoadedDocument]], list[tuple[str, str]]]:
    """(source_id, document) of each usable corpus file, and (source_id, reason) of each refused one. No database."""
    good, bad = [], []
    for path in files:
        source_id = path.name.split("--", 1)[0]
        try:
            raw = path.read_bytes()
            check_import_document(json.loads(raw))
            good.append((source_id, load_document(raw, path.name, None)))
        except (DocumentError, ValueError, OSError) as exc:
            bad.append((source_id, str(exc)))
    return good, bad


def selected_files(paths: list[Path] | None = None, category: str | None = None) -> list[Path]:
    from .lifecycle import load_retired

    retired = load_retired()  # Phase 18: retired evidence is never (re)imported
    files = paths if paths is not None else corpus_files()
    files = [p for p in files if p.name.split("--", 1)[0] not in retired]
    return [p for p in files if p.parent.name == category] if category else files


def _prepare_vectors(svc, s: Session, documents, have: dict[str, np.ndarray], progress) -> vectorbank.Cache | None:
    """Calculate every vector the import will need, before it writes. Without an index nothing is prepared."""
    try:
        svc.store()
        embedder = svc.embedder
        texts: dict[str, str] = {}
        for _source, loaded in documents:
            current = svc.active(s, loaded.metadata.key())
            if current is None:
                texts.update(svc.texts_of(loaded.metadata.title, svc.drafts(loaded)))
            elif current.checksum != loaded.checksum:
                texts.update(svc.texts_of(loaded.metadata.title, svc.drafts(loaded)))
                for k, v in svc.stored_vectors(s, current).items():     # passages that did not change
                    have.setdefault(k, v)
            elif not svc.is_indexed(s, current):
                texts.update(svc.texts_of(current.title, current.chunks))
        s.commit()      # no transaction is open while the model works
        if not texts:
            return None
        cache = vectorbank.Cache(svc.cfg["KNOWLEDGE_DIR"], vectorbank.Model(embedder))
        for k, v in cache.load().items():
            have.setdefault(k, v)
        vectorbank.fill(embedder, texts, have, cache=cache, progress=progress)
        return cache
    except (VectorStoreUnavailable, EmbeddingUnavailable):
        return None     # the documents are registered without vectors, and the report says so


def import_corpus(
    svc, s: Session, *, paths: list[Path] | None = None, category: str | None = None, actor_user_id: str | None = None,
    vectors: dict[str, np.ndarray] | None = None, progress: vectorbank.Progress | None = None,
) -> ImportReport:
    """Ingest corpus JSON files through the existing pipeline. Unchanged files are skipped (checksum).

    AI-03 (PO-06): vectors are calculated before anything is written, and documents are committed in portions, each with
    its vectors, so other requests are served meanwhile and a stopped import goes on where it was. This call therefore
    commits the caller's transaction. `vectors`: from a checked vector file (vectorbank.read).
    """
    from .service import WRITE_PORTION

    s.commit()      # what the caller has written may not stay locked while the model works
    report = ImportReport()
    documents, refused = read_files(selected_files(paths, category))
    have = dict(vectors or {})
    cache = _prepare_vectors(svc, s, documents, have, progress)
    for source_id, message in refused:
        report.failed += 1
        report.errors.append(_record_error(s, "import", "invalid_document", message, source_id=source_id))
    written = 0
    for n, (source_id, loaded) in enumerate(documents, start=1):
        try:
            current = svc.active(s, loaded.metadata.key())
            held = None if current is None or current.checksum != loaded.checksum else _indexed(svc, s, current)
            out = svc.ingest(s, loaded, actor_user_id=actor_user_id, vectors=have)
            if held is False:       # unchanged, but its vectors are not all there
                out.indexed, out.index_error = svc.index_again(s, out.document, have)
                report.indexed_again += out.indexed
            elif held:
                out.indexed = True
        except (DocumentError, ValueError) as exc:
            report.failed += 1
            report.errors.append(_record_error(s, "import", "invalid_document", str(exc), source_id=source_id))
            continue
        setattr(report, out.outcome, getattr(report, out.outcome) + 1)
        if out.outcome != "unchanged":
            report.chunks += out.document.chunk_count
        if not out.indexed:
            report.not_indexed += 1
            report.errors.append(
                _record_error(
                    s,
                    "index",
                    "not_indexed",
                    out.index_error or "index unavailable",
                    source_id=source_id,
                    doc_key=out.document.doc_key,
                )
            )
        if out.outcome != "unchanged" or held is False:
            written += out.document.chunk_count
        if written >= WRITE_PORTION or n == len(documents):
            s.commit()
            written = 0
            if progress:
                progress("documents", n, len(documents))
    s.commit()
    if cache and not report.not_indexed:
        cache.clear()       # the vectors are in the database now
    return report


def _indexed(svc, s: Session, doc: KnowledgeDocument) -> bool | None:
    try:
        return svc.is_indexed(s, doc)
    except EmbeddingUnavailable:
        return None     # nothing can be calculated; ingest says what it knows


def corpus_status(s: Session) -> dict:
    """Counts for the CLI and the admin dashboard: register, registry and index state."""
    from sqlalchemy import func

    by_acq = dict(
        s.execute(
            select(KnowledgeSource.acquisition_status, func.count()).group_by(KnowledgeSource.acquisition_status)
        ).all()
    )
    by_lic = dict(
        s.execute(
            select(KnowledgeSource.licensing_status, func.count()).group_by(KnowledgeSource.licensing_status)
        ).all()
    )
    by_cat = dict(s.execute(select(KnowledgeSource.category, func.count()).group_by(KnowledgeSource.category)).all())
    docs = s.execute(
        select(KnowledgeDocument.review_status, func.count(), func.sum(KnowledgeDocument.chunk_count))
        .where(KnowledgeDocument.status == "active")
        .group_by(KnowledgeDocument.review_status)
    ).all()
    open_errors = s.scalar(
        select(func.count()).select_from(KnowledgeIngestionError).where(KnowledgeIngestionError.resolved_at.is_(None))
    )
    corpus = corpus_files()
    return {
        "sources_total": sum(by_acq.values()),
        "sources_by_acquisition_status": by_acq,
        "sources_by_licensing_status": by_lic,
        "sources_by_category": by_cat,
        "corpus_files": len(corpus),
        "corpus_dir": str(CORPUS_DIR),
        "documents_by_review_status": {r: int(n) for r, n, _c in docs},
        "chunks_by_review_status": {r: int(c or 0) for r, _n, c in docs},
        "open_ingestion_errors": int(open_errors or 0),
    }


def sync_claims(s: Session, *, records: list[SourceRecord] | None = None) -> dict:
    """Claim-level records: the cardiac arrest pathway steps and every sentence of the original WHO summaries.

    A claim keeps its review state across syncs unless its wording changed (then it returns to pending_review:
    an approval applies to the exact statement that was reviewed).
    """
    import hashlib

    from .answer import split_sentences
    from .cardiac_arrest import STEPS, verify_pathway
    from .models import KnowledgeClaim

    records = records if records is not None else load_manifests()
    wanted: list[dict] = []
    verified = {v["key"]: v["verified_in_source"] for v in verify_pathway()}
    for st in STEPS:
        wanted.append(
            {
                "claim_key": f"arrest_pathway/{st.key}",
                "source_id": st.source_id or "product_requirement",
                "claim_type": "emergency_action",
                "topic": "cardiac_arrest",
                "statement": st.text,
                "location": st.location,
                "population": ["adults"] if st.key != "children" else ["children"],
                "verified_in_source": verified.get(st.key, False),
            }
        )
    log = json.loads(LOG_PATH.read_text()) if LOG_PATH.exists() else {}
    for rec in records:
        if rec.method != "who_summary":
            continue
        ok = bool(log.get(rec.source_id, {}).get("summary_numbers_verified"))
        for si, sec in enumerate(rec.summary_sections):
            for ci, sent in enumerate(split_sentences(sec.text)):
                wanted.append(
                    {
                        "claim_key": f"{rec.source_id}/{si}.{ci}",
                        "source_id": rec.source_id,
                        "claim_type": "original_summary",
                        "topic": (rec.topics or [None])[0],
                        "statement": sent,
                        "location": sec.heading,
                        "population": rec.population or None,
                        "verified_in_source": ok,
                    }
                )
    existing = {c.claim_key: c for c in s.scalars(select(KnowledgeClaim)).all()}
    counts = {"created": 0, "updated": 0, "unchanged": 0, "reset_to_pending": 0}
    for w in wanted:
        sha = hashlib.sha256(w["statement"].encode()).hexdigest()
        row = existing.get(w["claim_key"])
        if row is None:
            s.add(KnowledgeClaim(statement_sha=sha, review_status="pending_review", **w))
            counts["created"] += 1
            continue
        if row.statement_sha != sha:
            row.review_status = "pending_review"
            row.reviewer_user_id, row.reviewer_name, row.reviewed_at = None, None, None
            counts["reset_to_pending"] += 1
        changed = row.statement_sha != sha or row.verified_in_source != w["verified_in_source"]
        for k, v in w.items():
            setattr(row, k, v)
        row.statement_sha = sha
        counts["updated" if changed else "unchanged"] += 1
    s.flush()
    return counts
