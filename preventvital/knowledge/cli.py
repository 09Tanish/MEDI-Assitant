"""
flask --app app preventvital knowledge <command>

  ingest PATH [--organization ... --title ... --license ...]   add or version a PDF/TXT/Markdown/JSON source
  import-medibot          register the bundled MediBot knowledge base entries (as pending_review)
  list [--status S]       list documents in the registry
  review DOC_KEY --decision approved|rejected --reviewer-email EMAIL --reviewer-name NAME --version N
                          record a clinical review; the reviewer must hold the clinician role
  delete DOC_KEY          remove a document from the index (registry tombstone kept)
  reindex [--missing-only] rebuild vectors from the registry (only explicit: never at startup)
  import-corpus [--vectors FILE]  register + claims + changed documents (docs/operations/KNOWLEDGE_IMPORT.md)
  vectors build|export --out FILE, vectors check FILE   vectors made once and shipped
  health                  index status
  search QUERY [--mode M] show retrieval hits (debugging; no answer generation)
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import select

from . import vectorbank
from ..config import BASE_DIR
from ..core import audit
from ..core.db import independent_session
from ..core.models import ROLE_CLINICIAN, User
from .documents import DocumentError, load_document
from .embeddings import EmbeddingUnavailable
from .service import KnowledgeError, get_service
from .vectorstore import VectorStoreUnavailable

knowledge_group = AppGroup("knowledge", help="Medical knowledge index (RAG) commands.")


def _progress():
    """Lines on the error output: the step, counts, percent and elapsed time. No content."""
    began = shown = time.monotonic()
    step_now = None

    def show(step: str, done: int, total: int) -> None:
        nonlocal shown, step_now
        now = time.monotonic()
        if step == step_now and done < total and now - shown < 2:
            return
        shown, step_now = now, step
        click.echo(f"{step}: {done}/{total} ({100 * done // max(total, 1)}%) after {now - began:.0f} s", err=True)
    return show


def _read_vectors(path: Path | None) -> dict | None:
    if path is None:
        return None
    try:
        found = vectorbank.read(path, vectorbank.Model(get_service().embedder))
    except (vectorbank.VectorFileError, EmbeddingUnavailable) as exc:
        raise click.ClickException(f"vector file refused: {exc}") from exc
    click.echo(f"vector file: {len(found)} vectors", err=True)
    return found


@knowledge_group.command("ingest")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--doc-key")
@click.option("--title")
@click.option("--organization")
@click.option("--source-url")
@click.option("--publication-date")
@click.option("--guideline-version")
@click.option("--license", "license_")
@click.option("--category")
def ingest_cmd(path, doc_key, title, organization, source_url, publication_date, guideline_version, license_, category):
    meta = {
        k: v
        for k, v in {
            "doc_key": doc_key,
            "title": title,
            "organization": organization,
            "source_url": source_url,
            "publication_date": publication_date,
            "guideline_version": guideline_version,
            "license": license_,
            "category": category,
        }.items()
        if v
    }
    svc = get_service()
    try:
        loaded = load_document(path.read_bytes(), path.name, meta, max_bytes=svc.cfg["KNOWLEDGE_MAX_DOCUMENT_BYTES"])
    except DocumentError as exc:
        raise click.ClickException(f"{exc.code}: {exc}") from exc
    except ValueError as exc:  # pydantic metadata validation
        raise click.ClickException(f"invalid metadata: {exc}") from exc
    with independent_session() as s:
        out = svc.ingest(s, loaded)
        doc_id, key, version, chunks = (
            out.document.id,
            out.document.doc_key,
            out.document.version,
            out.document.chunk_count,
        )
    audit.record(
        "knowledge.document.ingest",
        target_type="knowledge_document",
        target_id=doc_id,
        details={"outcome": out.outcome, "version": version, "count": chunks, "method": "cli"},
    )
    click.echo(
        f"{out.outcome}: {key} v{version} ({chunks} chunks, pending_review)"
        + ("" if out.indexed else f" — NOT indexed: {out.index_error}")
    )


@knowledge_group.command("import-medibot")
@click.option(
    "--path",
    "kb_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=BASE_DIR / "database" / "medical_knowledge.json",
    show_default=True,
)
def import_medibot_cmd(kb_path):
    with independent_session() as s:
        counts = get_service().import_medibot(s, kb_path)
    audit.record("knowledge.import_medibot", details={"count": counts["created"], "method": "cli"})
    click.echo(json.dumps(counts))
    click.echo(
        "Imported entries are pending_review: they are used only in the development-only collection "
        "until a clinician approves them."
    )


@knowledge_group.command("list")
@click.option("--status", type=click.Choice(["approved", "pending_review", "rejected"]))
def list_cmd(status):
    with independent_session() as s:
        for d in get_service().documents(s, review_status=status):
            click.echo(
                f"{d.review_status:15} v{d.version:<3} {d.chunk_count:>3} chunks  {d.doc_key}  | {d.organization}"
            )


@knowledge_group.command("review")
@click.argument("doc_key")
@click.option("--decision", type=click.Choice(["approved", "rejected", "pending_review"]), required=True)
@click.option("--reviewer-email", required=True, help="Account of the clinician who reviewed the document.")
@click.option("--reviewer-name", required=True, help="Name and qualification as it should be recorded.")
@click.option("--version", type=int, required=True, help="The document version that was reviewed.")
@click.option("--note")
def review_cmd(doc_key, decision, reviewer_email, reviewer_name, version, note):
    if current_app.extensions["preventvital"].cfg["ENV_NAME"] == "production":
        # AUD-06-004: this would record a decision in the name of a clinician who did not sign in for it.
        raise click.ClickException("In production the clinician records the review in their own signed-in account "
                                   "(Knowledge Admin page), which needs their second sign-in step.")
    with independent_session() as s:
        reviewer = s.scalar(select(User).where(User.email == reviewer_email.strip().lower()))
        if reviewer is None or reviewer.status != "active" or ROLE_CLINICIAN not in reviewer.role_names:
            raise click.ClickException("The reviewer must be an active account with the clinician role.")
        try:
            doc, indexed, err = get_service().review(
                s,
                doc_key,
                decision,
                reviewer_user_id=reviewer.id,
                reviewer_name=reviewer_name,
                note=note,
                version=version,
            )
        except KnowledgeError as exc:
            raise click.ClickException(exc.message) from exc
        doc_id, reviewer_id = doc.id, reviewer.id
    audit.record(
        "knowledge.document.review",
        actor_user_id=reviewer_id,
        target_type="knowledge_document",
        target_id=doc_id,
        details={"decision": decision, "version": version, "method": "cli"},
    )
    click.echo(f"{doc_key} v{version}: {decision}" + ("" if indexed else f" — index not updated: {err}"))


@knowledge_group.command("delete")
@click.argument("doc_key")
def delete_cmd(doc_key):
    with independent_session() as s:
        try:
            doc_id = get_service().delete(s, doc_key).id
        except KnowledgeError as exc:
            raise click.ClickException(exc.message) from exc
    audit.record(
        "knowledge.document.delete", target_type="knowledge_document", target_id=doc_id, details={"method": "cli"}
    )
    click.echo(f"deleted {doc_key}")


@knowledge_group.command("reindex")
@click.option("--missing-only", is_flag=True, help="Only index documents missing from the vector store.")
@click.option("--vectors", type=click.Path(exists=True, dir_okay=False, path_type=Path), help="Vectors made before.")
def reindex_cmd(missing_only, vectors):
    known = _read_vectors(vectors)
    with independent_session() as s:
        try:
            result = get_service().reindex(s, missing_only=missing_only, vectors=known, progress=_progress())
        except VectorStoreUnavailable as exc:
            raise click.ClickException(f"vector store unavailable: {exc}") from exc
    audit.record("knowledge.reindex", details={"count": result["documents_indexed"], "method": "cli"})
    click.echo(json.dumps(result))


@knowledge_group.command("health")
def health_cmd():
    with independent_session() as s:
        click.echo(json.dumps(get_service().health(s, detailed=True), indent=2))


@knowledge_group.command("search")
@click.argument("query")
@click.option("--mode", type=click.Choice(["hybrid", "lexical", "semantic", "topic"]), default="hybrid")
@click.option("--unreviewed", is_flag=True, help="Search the development-only unreviewed collection if allowed.")
def search_cmd(query, mode, unreviewed):
    with independent_session() as s:
        r = get_service().search(s, query, mode=mode, allow_unreviewed=unreviewed or None)
        click.echo(f"collection={r.collection} insufficient={r.insufficient} notes={r.notes}")
        for h in r.hits:
            click.echo(
                f"  {h.record.doc_key} #{h.record.chunk_id[:8]} lex={h.lexical} sem={h.semantic} "
                f"| {h.record.text[:100]}"
            )


# ---------------------------------------------------------------------------------------------- PR 8: corpus commands
@knowledge_group.command("acquire")
@click.option("--only", multiple=True, help="Limit to these source_ids (repeatable).")
@click.option("--delay", type=float, default=0.6, show_default=True, help="Seconds between requests.")
def acquire_cmd(only, delay):
    """Fetch permitted content for the manifests (network; allowlisted hosts only). Writes knowledge/corpus/."""
    from collections import Counter

    from .corpus import CorpusError, acquire, load_manifests

    try:
        records = load_manifests()
    except CorpusError as exc:
        raise click.ClickException(str(exc)) from exc
    results = acquire(records, only=set(only) or None, delay=delay)
    counts = Counter(r.status for r in results)
    for r in results:
        if r.status == "failed":
            click.echo(f"FAILED {r.source_id}: {r.detail.get('error_code')} {r.detail.get('error')}")
    audit.record("knowledge.corpus.acquire", details={"count": counts.get("acquired", 0), "method": "cli"})
    click.echo(json.dumps(dict(counts)))


@knowledge_group.command("import-corpus")
@click.option("--category", help="Only this corpus category folder.")
@click.option("--vectors", type=click.Path(exists=True, dir_okay=False, path_type=Path), help="Vectors made before.")
def import_corpus_cmd(category, vectors):
    """Sync the evidence register, then ingest corpus JSON (every new version is pending_review)."""
    from .corpus import CorpusError
    from .corpus_import import import_corpus, sync_claims, sync_register

    svc = get_service()
    known = _read_vectors(vectors)
    try:
        with independent_session() as s:
            reg = sync_register(s)
            s.commit()      # the register is written; the claims read their files without holding the database
            claims = sync_claims(s)
            report = import_corpus(svc, s, category=category, vectors=known, progress=_progress())
    except CorpusError as exc:
        raise click.ClickException(str(exc)) from exc
    audit.record("knowledge.corpus.import",
                 details={"count": report.created + report.new_version, "outcome": f"failed={report.failed}",
                          "method": "cli"})
    click.echo("preparing the word index ...", err=True)
    try:    # stored on disk: a running server then loads it in about a second instead of building it at a question
        svc.warm()
    except Exception as exc:  # noqa: BLE001 - the import is done; the first question builds it
        click.echo(f"not prepared: {type(exc).__name__}", err=True)
    click.echo(json.dumps({"register": reg, "claims": claims, **report.as_dict(), "indexed_again": report.indexed_again},
                          indent=1))
    click.echo("Imported documents are pending_review: development-only collection until a clinician approves "
               "each version.")


@knowledge_group.group("vectors")
def vectors_group():
    """Vectors made once and shipped (docs/operations/KNOWLEDGE_IMPORT.md)."""


@vectors_group.command("build")
@click.option("--out", required=True, type=click.Path(dir_okay=False, path_type=Path))
@click.option("--category", help="Only this corpus category folder.")
def vectors_build_cmd(out, category):
    """Calculate the vectors of every corpus passage into one file. The database is not read or changed."""
    from .corpus_import import read_files, selected_files

    svc = get_service()
    documents, refused = read_files(selected_files(category=category))
    texts: dict[str, str] = {}
    for _source, loaded in documents:
        texts.update(svc.texts_of(loaded.metadata.title, svc.drafts(loaded)))
    try:
        model = vectorbank.Model(svc.embedder)
        cache = vectorbank.Cache(svc.cfg["KNOWLEDGE_DIR"] or out.parent, model)     # a stopped run goes on
        have = cache.load()
        vectorbank.fill(svc.embedder, texts, have, cache=cache, progress=_progress())
        vectorbank.write(out, model, {k: have[k] for k in texts})
    except EmbeddingUnavailable as exc:
        raise click.ClickException(str(exc)) from exc
    cache.clear()
    click.echo(json.dumps({"model": svc.embedder.name, "vectors": len(texts), "files_refused": len(refused),
                           "bytes": out.stat().st_size}))


@vectors_group.command("export")
@click.option("--out", required=True, type=click.Path(dir_okay=False, path_type=Path))
def vectors_export_cmd(out):
    """Write the vectors the index already holds into a file. Nothing is calculated."""
    svc = get_service()
    found: dict = {}
    with independent_session() as s:
        for doc in svc.documents(s):
            found.update(svc.stored_vectors(s, doc))
    try:
        vectorbank.write(out, vectorbank.Model(svc.embedder), found)
    except EmbeddingUnavailable as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps({"model": svc.embedder.name, "vectors": len(found), "bytes": out.stat().st_size}))


@vectors_group.command("check")
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def vectors_check_cmd(path):
    """Refuse or accept a vector file for the model of this server. Changes nothing."""
    _read_vectors(path)
    click.echo("accepted")


@knowledge_group.command("verify-sources")
def verify_sources_cmd():
    """Validate manifests and check corpus files against the checksums in the acquisition log (offline)."""
    from .corpus import CorpusError, load_manifests, verify_corpus

    try:
        records = load_manifests()
    except CorpusError as exc:
        raise click.ClickException(str(exc)) from exc
    result = verify_corpus(records)
    click.echo(json.dumps(result, indent=1))
    if result["problems"]:
        raise SystemExit(1)


@knowledge_group.command("corpus-status")
def corpus_status_cmd():
    """Evidence register, registry and index counts."""
    from .corpus_import import corpus_status

    with independent_session() as s:
        click.echo(json.dumps(corpus_status(s), indent=1, sort_keys=True))


@knowledge_group.command("coverage")
@click.option("--format", "fmt", type=click.Choice(["json", "markdown"]), default="json", show_default=True)
def coverage_cmd(fmt):
    """Condition x dimension coverage measured from the corpus files (complete / partial / missing)."""
    from .profiles import biomarker_profiles, condition_profiles, coverage_matrix, matrix_markdown

    conditions = condition_profiles()
    matrix = coverage_matrix(conditions)
    if fmt == "markdown":
        click.echo(matrix_markdown(conditions, matrix))
        return
    biomarkers = biomarker_profiles()
    click.echo(json.dumps({"totals": matrix.get("totals"), "conditions": len(conditions),
                           "biomarker_profiles": len(biomarkers)}, indent=1, sort_keys=True))


@knowledge_group.command("evaluate-ncd")
@click.option("--sets", default="development", show_default=True,
              help="Comma-separated: development, validation, heldout, emergency, cardiac.")
@click.option("--out", type=click.Path(dir_okay=False), help="Write the JSON results here.")
def evaluate_ncd_cmd(sets, out):
    """Run tools/evaluate_ncd.py (builds throwaway indexes; never touches the configured database)."""
    import subprocess
    import sys

    from ..config import BASE_DIR

    cmd = [sys.executable, str(BASE_DIR / "tools" / "evaluate_ncd.py"), "--sets", sets]
    if out:
        cmd += ["--out", out]
    raise SystemExit(subprocess.call(cmd, cwd=str(BASE_DIR)))
