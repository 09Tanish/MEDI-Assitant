"""PO-02: a missing or incompatible emergency model is said aloud in development and makes production not ready."""
from __future__ import annotations

import logging

import numpy as np
import pytest

from preventvital import ops
from preventvital.knowledge import emergency_model as em
from preventvital.knowledge.embeddings import EmbeddingUnavailable
from preventvital.knowledge.emergency_semantic import SemanticEmergency


class NewTokenizer:
    """Like tokenizers 1.0: the calls that the model code needs are gone."""

    @staticmethod
    def from_file(_path):
        return NewTokenizer()


@pytest.fixture()
def incompatible(monkeypatch, tmp_path):
    monkeypatch.setattr(em, "problem", lambda _d: None)
    import tokenizers
    monkeypatch.setattr(tokenizers, "Tokenizer", NewTokenizer)
    import onnxruntime
    monkeypatch.setattr(onnxruntime, "InferenceSession", lambda *a, **k: object())
    for name in ("model.onnx", "tokenizer.json"):
        (tmp_path / name).write_bytes(b"x")
    return tmp_path


def test_incompatible_library_is_named(incompatible, caplog):
    with pytest.raises(EmbeddingUnavailable, match="tokenizers version does not fit; install the versions of requirements.lock"):
        em.OnnxEmbedder(incompatible).embed_documents(["x"])
    assert "requirements.lock" in em.self_test(incompatible)
    layer = SemanticEmergency(lambda: em.OnnxEmbedder(incompatible))
    with caplog.at_level(logging.WARNING, "preventvital.knowledge"):
        assert layer.ready() is False
    assert "requirements.lock" in caplog.text


def test_missing_or_broken_model_fails_the_start_check(tmp_path, monkeypatch):
    assert "missing" in em.self_test(tmp_path)
    monkeypatch.setattr(em.OnnxEmbedder, "embed_documents", lambda self, t: np.full((1, 384), np.nan))
    assert em.self_test(tmp_path) == "emergency model: unexpected output"

    def broken(self, t):
        raise RuntimeError("secret path")
    monkeypatch.setattr(em.OnnxEmbedder, "embed_documents", broken)
    assert "RuntimeError" in em.self_test(tmp_path) and "secret" not in em.self_test(tmp_path)


class Layer:
    def __init__(self, works):
        self.works = works

    def ready(self):
        return self.works

    def __call__(self, _text):
        return 0.0 if self.works else None


@pytest.mark.parametrize("works", [True, False])
def test_every_page_says_that_recognition_is_reduced(app, works):
    app.extensions["medibot"].semantic_emergency = Layer(works)
    for path in ("/", "/vita", "/overview", "/labs", "/no-such-page"):
        assert (ops.EMERGENCY_REDUCED in app.test_client().get(path).get_data(as_text=True)) is not works, path


def test_production_is_not_ready_and_development_says_why(app):
    app.extensions["medibot"].semantic_emergency = Layer(False)
    cfg = app.extensions["preventvital"].cfg
    with app.app_context():
        assert ops._emergency_check(app)["status"] == "disabled"
        cfg["ENV_NAME"] = "production"
        assert ops._emergency_check(app) == {"status": "error", "code": "emergency_model_unavailable"}


def test_container_runs_the_model_before_anything_else():
    text = (em.DEFAULT_DIR.parents[1] / "deploy" / "entrypoint.sh").read_text()
    assert text.index("preventvital.knowledge.emergency_model") < text.index("preventvital migrate")
