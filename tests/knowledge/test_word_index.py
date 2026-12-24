"""The stored word index and the start of a new instance (audit package 6, AUD-07-002). Synthetic documents only."""
from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from preventvital.core.errors import ApiError
from preventvital.knowledge import lexical_cache, service
from preventvital.knowledge.retrieval import ChunkRecord, LexicalIndex
from preventvital.knowledge.service import get_service

from .conftest import MARROW, QUELLIN, Api, ingest

QUESTIONS = ("What is the Quellin index?", "marrowfern tea", "xylophone", "", "QX-7 pannel colected")


def records(*texts):
    import dataclasses
    names = [f.name for f in dataclasses.fields(ChunkRecord) if f.default is dataclasses.MISSING
             and f.default_factory is dataclasses.MISSING]
    out = []
    for i, t in enumerate(texts):
        r = ChunkRecord(**{n: None for n in names})
        for name, value in (("chunk_id", f"c{i}"), ("text", t), ("title", ""), ("heading", ""), ("section", "")):
            if hasattr(r, name):
                object.__setattr__(r, name, value)
        out.append(r)
    return out


@pytest.fixture()
def chunks(monkeypatch):
    monkeypatch.setattr(ChunkRecord, "index_text", property(lambda r: r.text), raising=False)
    return records("The Quellin index is a fictional measure", "Marrowfern tea is an invented drink",
                   "The QX-7 panel is collected with a pretend swab")


def same(a, b):
    for q in QUESTIONS:
        for x, y in zip(a.scores(q), b.scores(q), strict=True):
            assert np.array_equal(x, y)
        assert [a.coverage(q, i) for i in range(3)] == [b.coverage(q, i) for i in range(3)]


def test_a_loaded_index_gives_the_same_scores(chunks, tmp_path, monkeypatch):
    new = LexicalIndex(chunks)
    first = LexicalIndex(chunks, str(tmp_path))
    monkeypatch.setattr(lexical_cache, "save", lambda *a, **k: pytest.fail("the index was made again"))
    kept = LexicalIndex(chunks, str(tmp_path))
    same(new, first)
    same(new, kept)


def test_a_changed_passage_never_uses_the_old_index(chunks, tmp_path):
    LexicalIndex(chunks, str(tmp_path))
    chunks[1] = records("Marrowfern tea was withdrawn")[0]
    changed = LexicalIndex(chunks, str(tmp_path))
    same(LexicalIndex(chunks), changed)
    assert len(list(tmp_path.glob("words-*.npz"))) == 2


@pytest.mark.parametrize("damage", [lambda b: b"", lambda b: b[:len(b) // 2], lambda b: b"not an index"])
def test_a_damaged_file_is_made_again(chunks, tmp_path, damage):
    LexicalIndex(chunks, str(tmp_path))
    f = next(tmp_path.glob("words-*.npz"))
    whole = f.read_bytes()
    f.write_bytes(damage(whole))
    same(LexicalIndex(chunks), LexicalIndex(chunks, str(tmp_path)))
    assert next(tmp_path.glob("words-*.npz")).stat().st_size == len(whole)


def test_an_index_under_another_name_is_refused(chunks, tmp_path):
    LexicalIndex(chunks, str(tmp_path))
    f = next(tmp_path.glob("words-*.npz"))
    other = "f" * 64
    f.rename(tmp_path / f"words-{other[:40]}.npz")
    assert lexical_cache.load(str(tmp_path), other) is None


def test_no_place_to_store_it_is_not_an_error(chunks, tmp_path):
    (tmp_path / "file").write_text("x")
    same(LexicalIndex(chunks), LexicalIndex(chunks, str(tmp_path / "file" / "sub")))


def test_old_files_are_removed(chunks, tmp_path):
    for i in range(4):
        LexicalIndex([*chunks, *records(f"passage number {i}")], str(tmp_path))
    assert len(list(tmp_path.glob("words-*.npz"))) == lexical_cache.KEEP


def test_visitors_are_not_queued_behind_a_build(dev_app, monkeypatch):
    """One request may prepare the search; the others get an answer at once, and an emergency is always answered."""
    ingest(dev_app, QUELLIN, approve=True)
    svc = get_service(dev_app)
    svc._retrievers.clear()
    monkeypatch.setattr(service, "WAIT_FOR_INDEX", 0.05)
    go, started, real = threading.Event(), threading.Event(), service.LexicalIndex

    def slow(*a, **k):
        started.set()
        assert go.wait(20)
        return real(*a, **k)

    monkeypatch.setattr(service, "LexicalIndex", slow)
    done = []

    def build():
        with dev_app.app_context(), svc._sessions() as s:
            done.append(svc.retriever(s, "approved"))

    t = threading.Thread(target=build)
    t.start()
    try:
        assert started.wait(20)
        with dev_app.app_context(), svc._sessions() as s, pytest.raises(ApiError) as e:
            svc.retriever(s, "approved")
        assert e.value.status == 503 and e.value.code == "knowledge_loading"
        c = Api(dev_app)
        t0 = time.perf_counter()
        for path, body in (("/api/chat", {"message": "crushing chest pain and I cannot breathe"}),
                           ("/api/v1/knowledge/ask", {"question": "crushing chest pain and I cannot breathe"})):
            r = c.post(path, body)
            assert r.status_code == 200 and "112" in r.get_data(as_text=True), path
        assert time.perf_counter() - t0 < 10
    finally:
        go.set()
        t.join(20)
    assert done
    with dev_app.app_context(), svc._sessions() as s:
        assert svc.retriever(s, "approved") is done[0]


def test_warm_loads_the_search_before_the_first_question(dev_app):
    ingest(dev_app, QUELLIN, approve=True)
    ingest(dev_app, MARROW, "m.md", approve=True)
    svc = get_service(dev_app)
    svc._retrievers.clear()
    with dev_app.app_context():
        svc.warm()
    assert "approved" in svc._retrievers


def test_a_failed_warm_up_never_stops_a_worker(monkeypatch):
    import runpy
    from pathlib import Path
    from types import SimpleNamespace
    conf = runpy.run_path(str(Path(__file__).resolve().parents[2] / "deploy" / "gunicorn.conf.py"))
    said = []

    def broken():
        raise RuntimeError("no database")

    conf["post_worker_init"](SimpleNamespace(app=SimpleNamespace(wsgi=broken),
                                             log=SimpleNamespace(warning=lambda *a: said.append(a))))
    assert said and "no database" not in str(said)
