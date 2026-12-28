"""AI-03 / PO-06: vectors outside the transaction, portions, continuation, vector files. Synthetic documents only."""
from __future__ import annotations

import json
import threading

import numpy as np
import pytest
from sqlalchemy import func, select

from preventvital.knowledge import service, vectorbank
from preventvital.knowledge.corpus_import import import_corpus
from preventvital.knowledge.embeddings import HashingEmbedder
from preventvital.knowledge.models import KnowledgeDocument, KnowledgeIngestionError
from preventvital.knowledge.service import get_service

from .conftest import MARROW, QUELLIN, ingest, session


class Counting(HashingEmbedder):
    """The test model, counting what it is asked for; `before` may wait or stop."""

    def __init__(self, before=None) -> None:
        super().__init__()
        self.texts: list[str] = []
        self.before = before

    def embed_documents(self, texts):
        if not set(texts) <= set(vectorbank.PROBES):
            if self.before:
                self.before(self)
            self.texts += texts
        return super().embed_documents(texts)


def corpus(folder, n=6, changed=()):
    out = []
    for i in range(n):
        sections = [{"heading": f"Part {j}", "text": f"Invented word zz{i}x{j} appears only in software test {i}, part {j}. "
                     + ("Changed. " if (i, j) in changed else "")} for j in range(3)]
        path = folder / f"syn{i}--doc.json"
        path.write_text(json.dumps({"metadata": {"title": f"Synthetic leaflet {i}", "organization": "Synthetic Test",
                                                 "license": "Synthetic test content (CC0)", "doc_key": f"syn/doc-{i}"},
                                    "sections": sections}))
        out.append(path)
    return out


def run(app, paths, **kw):
    with session(app) as s:
        report = import_corpus(get_service(app), s, paths=paths, **kw)
        s.commit()
    return report


def use(app, embedder):
    get_service(app)._embedder = embedder
    return embedder


@pytest.fixture()
def small(monkeypatch):
    monkeypatch.setattr(vectorbank, "PORTION", 4)
    monkeypatch.setattr(service, "WRITE_PORTION", 6)


def test_others_read_and_write_while_vectors_are_calculated(kapp, tmp_path, small):
    waiting, go = threading.Event(), threading.Event()

    def slow(model):
        waiting.set()
        assert go.wait(30)

    use(kapp, Counting(slow))
    said, done = [], []
    paths = corpus(tmp_path)
    t = threading.Thread(target=lambda: done.append(run(kapp, paths, progress=lambda *a: said.append(a))))
    t.start()
    try:
        assert waiting.wait(30)
        url = kapp.extensions["preventvital"].db.engine.url.database
        import sqlite3
        with sqlite3.connect(url, timeout=0) as db:        # would fail at once if the import held a lock
            db.execute("BEGIN EXCLUSIVE")
        with session(kapp) as s:
            s.add(KnowledgeIngestionError(stage="test", error_code="x", message="written during the import"))
            s.commit()
            assert s.scalar(select(func.count(KnowledgeDocument.id))) == 0
    finally:
        go.set()
        t.join(60)
    assert done[0].created == 6 and done[0].not_indexed == 0
    assert said[0] == ("vectors", 0, 18) and ("vectors", 18, 18) in said and said[-1] == ("documents", 6, 6)
    assert get_service(kapp).store().count("unreviewed_dev") == 18
    assert not list((tmp_path / "kindex").rglob("part-*.npz"))


def test_a_stopped_import_goes_on_where_it_was(kapp, tmp_path, small):
    def stop(model):
        if len(model.texts) >= 8:
            raise KeyboardInterrupt

    paths = corpus(tmp_path)
    first = use(kapp, Counting(stop))
    with pytest.raises(KeyboardInterrupt), session(kapp) as s:
        import_corpus(get_service(kapp), s, paths=paths)
    second = use(kapp, Counting())
    assert run(kapp, paths).created == 6
    assert len(first.texts) == 8 and len(second.texts) == 10 and not set(first.texts) & set(second.texts)


def test_a_stop_while_writing_keeps_the_portions_already_written(kapp, tmp_path, small, monkeypatch):
    paths = corpus(tmp_path)
    svc = get_service(kapp)
    real, calls = svc.ingest, []

    def stop(*a, **k):
        calls.append(1)
        if len(calls) == 4:
            raise KeyboardInterrupt
        return real(*a, **k)

    monkeypatch.setattr(svc, "ingest", stop)
    with pytest.raises(KeyboardInterrupt), session(kapp) as s:
        import_corpus(svc, s, paths=paths)
    assert svc.store().count("unreviewed_dev") == 6          # two documents of three passages, committed together
    monkeypatch.setattr(svc, "ingest", real)
    model = use(kapp, Counting())
    report = run(kapp, paths)
    assert (report.unchanged, report.created, model.texts) == (2, 4, [])     # the vectors were already made


def test_only_what_changed_or_is_missing_is_calculated(kapp, tmp_path):
    paths = corpus(tmp_path)
    run(kapp, paths)
    model = use(kapp, Counting())
    assert run(kapp, paths).unchanged == 6 and model.texts == []
    report = run(kapp, corpus(tmp_path, changed={(2, 1)}))
    assert (report.new_version, report.unchanged, len(model.texts)) == (1, 5, 1) and "Changed." in model.texts[0]
    get_service(kapp).store().delete_document("syn/doc-4")
    model.texts.clear()
    report = run(kapp, corpus(tmp_path, changed={(2, 1)}))
    assert (report.indexed_again, len(model.texts)) == (1, 3)
    assert get_service(kapp).store().count("unreviewed_dev") == 18


def test_reindex_takes_vectors_from_a_file(kapp, tmp_path):
    ingest(kapp, QUELLIN, approve=True)
    ingest(kapp, MARROW, "m.md")
    svc = get_service(kapp)
    runner = kapp.test_cli_runner()
    out = tmp_path / "v.npz"
    r = runner.invoke(args=["preventvital", "knowledge", "vectors", "export", "--out", str(out)])
    assert r.exit_code == 0, r.output
    before = [svc.store().query(c, HashingEmbedder().embed_query("Quellin"), 10) for c in ("approved", "unreviewed_dev")]
    model = use(kapp, Counting())
    r = runner.invoke(args=["preventvital", "knowledge", "reindex", "--vectors", str(out)])
    assert r.exit_code == 0 and model.texts == [], r.output
    assert [svc.store().query(c, HashingEmbedder().embed_query("Quellin"), 10)
            for c in ("approved", "unreviewed_dev")] == before


def test_built_file_fills_an_import_without_the_model_and_progress_shows_no_content(make_app, tmp_path):
    app = make_app(KNOWLEDGE_DIR=str(tmp_path / "a"))
    runner = app.test_cli_runner()
    out = tmp_path / "shipped.npz"
    r = runner.invoke(args=["preventvital", "knowledge", "vectors", "build", "--category", "cardiac_arrest",
                            "--out", str(out)])
    assert r.exit_code == 0, r.output
    model = use(app, Counting())
    r = runner.invoke(args=["preventvital", "knowledge", "import-corpus", "--category", "cardiac_arrest",
                            "--vectors", str(out)])
    assert r.exit_code == 0 and model.texts == ["health"], r.output      # only the question that warms the search
    lines = [x for x in r.stderr.splitlines() if x.startswith(("vectors:", "documents:"))]
    assert lines and all("%) after " in x for x in lines)
    assert "arrest" not in " ".join(lines).lower()


def _made(tmp_path):
    model = vectorbank.Model(HashingEmbedder())
    vectors = {vectorbank.key(t): v for t, v in zip("ab", model.embedder.embed_documents(["a", "b"]), strict=True)}
    path = tmp_path / "v.npz"
    vectorbank.write(path, model, vectors)
    return path, model, vectors


def _rewrite(path, **changes):
    with np.load(path) as f:
        parts = {k: f[k] for k in f.files}
    np.savez(path, **{**parts, **changes})


def test_a_vector_file_is_read_back(tmp_path):
    path, model, vectors = _made(tmp_path)
    found = vectorbank.read(path, model)
    assert found.keys() == vectors.keys() and all(np.array_equal(found[k], vectors[k]) for k in found)


@pytest.mark.parametrize(("code", "damage"), [
    ("wrong_model", lambda p: _rewrite(p, model=np.array("another-model"))),
    ("wrong_dimension", lambda p: _rewrite(p, dimension=np.array(384))),
    ("wrong_dimension", lambda p: _rewrite(p, vectors=np.zeros((2, 5), dtype="<f4"))),
    ("wrong_checksum", lambda p: _rewrite(p, vectors=np.zeros((2, 768), dtype="<f4"))),
    ("wrong_checksum", lambda p: _rewrite(p, keys=np.array(["c" * 64, "d" * 64], dtype="S64"))),
    ("wrong_format", lambda p: _rewrite(p, format=np.array("other"))),
    ("unreadable", lambda p: _rewrite(p, vectors=np.array([{"pickled": 1}], dtype=object))),
    ("unreadable", lambda p: p.write_bytes(p.read_bytes()[:200])),
])
def test_a_wrong_or_damaged_vector_file_is_refused(tmp_path, code, damage):
    path, model, _ = _made(tmp_path)
    damage(path)
    with pytest.raises(vectorbank.VectorFileError) as e:
        vectorbank.read(path, model)
    assert e.value.code == code


def test_the_same_name_with_other_numbers_is_refused(tmp_path):
    path, _, _ = _made(tmp_path)

    class Other(HashingEmbedder):
        def embed_documents(self, texts):
            return np.roll(super().embed_documents(texts), 1, axis=1)

    with pytest.raises(vectorbank.VectorFileError) as e:
        vectorbank.read(path, vectorbank.Model(Other()))
    assert e.value.code == "wrong_model"


def test_the_command_refuses_and_imports_nothing(kapp, tmp_path):
    path, _, _ = _made(tmp_path)
    _rewrite(path, model=np.array("another-model"))
    r = kapp.test_cli_runner().invoke(args=["preventvital", "knowledge", "import-corpus", "--vectors", str(path)])
    assert r.exit_code != 0 and "vector file refused" in r.output
    with session(kapp) as s:
        assert s.scalar(select(func.count(KnowledgeDocument.id))) == 0


def test_first_questions_at_the_same_moment_are_all_answered(make_app, tmp_path):
    first = make_app(KNOWLEDGE_DIR=str(tmp_path / "k"), KNOWLEDGE_ALLOW_UNREVIEWED=True)
    run(first, corpus(tmp_path))
    first.extensions.pop("preventvital_knowledge")         # a new process: nothing loaded
    services, answers, errors = set(), [], []
    together = threading.Barrier(8)

    def ask():
        try:
            together.wait(20)
            with first.app_context():
                svc = get_service()
                services.add(id(svc))
                with svc._sessions() as s:
                    answers.append([h.record.chunk_id for h in svc.search(s, "zz3x1 software test").hits])
        except Exception as exc:  # noqa: BLE001
            errors.append(type(exc).__name__)

    threads = [threading.Thread(target=ask) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not errors and len(services) == 1 and len(answers) == 8 and answers[0] and answers.count(answers[0]) == 8


def test_every_local_start_loads_the_search(monkeypatch, app):
    from preventvital import server

    seen = []
    monkeypatch.delenv("PREVENTVITAL_DEMO", raising=False)
    monkeypatch.setenv("PREVENTVITAL_ENV", "development")
    monkeypatch.setattr(app, "run", lambda **k: seen.append("run"))
    server.serve(lambda env: app, "preventvital", lambda a: seen.append("loaded"))
    assert seen == ["loaded", "run"]
