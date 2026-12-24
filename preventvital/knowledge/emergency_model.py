"""
The emergency model without PyTorch (audit finding AUD-00-007).

The semantic emergency layer needs sentence embeddings. The release image leaves PyTorch out, so until now it also ran
without that layer and missed emergencies the evaluation found. This module runs the same model (all-MiniLM-L6-v2, the
publisher's own ONNX export at a pinned revision, Apache-2.0) with onnxruntime, which the application already ships.

  * Files are fetched once, when the image is built (tools/fetch_emergency_model.py), and their SHA-256 is checked then
    and again when they are loaded. Nothing is downloaded at run time and no message leaves the machine.
  * Production must have this layer: deploy/entrypoint.sh refuses to start without it and /api/ready reports 503.
  * Retrieval keeps its own setting (KNOWLEDGE_EMBEDDING_BACKEND); this module serves the emergency check only.
"""

from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path

import numpy as np

from .embeddings import Embedder, EmbeddingUnavailable

SPEC = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
DEFAULT_DIR = Path(__file__).resolve().parents[2] / "models" / "emergency"
MAX_TOKENS = 256


def problem(directory: str | Path) -> str | None:
    """None if both files are present and unchanged, else a short reason."""
    for name, f in SPEC["files"].items():
        p = Path(directory) / name
        if not p.is_file():
            return f"{name} is missing"
        if hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
            return f"{name} does not match its checksum"
    return None


class OnnxEmbedder(Embedder):
    """Mean-pooled, normalised sentence embeddings; the same numbers as sentence-transformers up to rounding."""

    def __init__(self, directory: str | Path) -> None:
        self.name = f"all-MiniLM-L6-v2-onnx-{SPEC['revision'][:8]}"
        self.dimension = 384
        self._dir = Path(directory)
        self._session = self._tokenizer = None
        self._lock = threading.Lock()

    def _load(self) -> None:
        with self._lock:
            if self._session is not None:
                return
            bad = problem(self._dir)
            if bad:
                raise EmbeddingUnavailable(f"emergency model: {bad}")
            import onnxruntime as ort
            from tokenizers import Tokenizer

            tok = Tokenizer.from_file(str(self._dir / "tokenizer.json"))
            try:
                tok.enable_truncation(MAX_TOKENS)
                tok.enable_padding()
            except AttributeError as exc:   # PO-02: tokenizers 1.0 removed these calls
                raise EmbeddingUnavailable("emergency model: the installed tokenizers version does not fit; install the "
                                           "versions of requirements.lock") from exc
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 1  # one short message at a time; do not compete with the web threads
            opts.log_severity_level = 3
            self._tokenizer = tok
            self._session = ort.InferenceSession(str(self._dir / "model.onnx"), opts, providers=["CPUExecutionProvider"])

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if self._session is None:
            self._load()
        out = []
        for i in range(0, len(texts), 32):
            enc = self._tokenizer.encode_batch(list(texts[i:i + 32]))
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            hidden = self._session.run(None, {
                "input_ids": np.array([e.ids for e in enc], dtype=np.int64), "attention_mask": mask,
                "token_type_ids": np.zeros_like(mask)})[0]
            m = mask[..., None].astype(np.float32)
            v = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
            out.append(v / np.clip(np.linalg.norm(v, axis=1, keepdims=True), 1e-12, None))
        return np.vstack(out).astype(np.float32) if out else np.zeros((0, self.dimension), dtype=np.float32)


def self_test(directory: str | Path) -> str | None:
    """None if the model really runs with the installed libraries, else the reason. deploy/entrypoint.sh calls it."""
    try:
        v = OnnxEmbedder(directory).embed_documents(["my father has collapsed"])
    except EmbeddingUnavailable as exc:
        return str(exc)
    except Exception as exc:  # noqa: BLE001 - any failure to load or run means that this layer is missing
        return f"emergency model: cannot run ({type(exc).__name__}); install the versions of requirements.lock"
    return None if v.shape == (1, 384) and np.isfinite(v).all() else "emergency model: unexpected output"


if __name__ == "__main__":
    import sys
    bad = self_test(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DIR)
    print(bad or "emergency model: runs with the installed libraries")
    raise SystemExit(1 if bad else 0)
