"""
Phase 19 (AI-12): a second, additive emergency layer for indirect wording.

The keyword patterns in medical_safety/emergency_rules.py find the phrases they list. A probe of indirect wording ("my dad
just keeled over", "half of my husband's face isn't moving") showed that they miss many others, so a small classifier over
sentence embeddings (the retrieval model that is already loaded, on this machine) also looks at every English message.

  * It can only ADD an emergency response. It never removes, downgrades or delays one found by the patterns.
  * It runs locally: the text is not logged, stored or sent anywhere.
  * It is fitted at start-up from emergency_examples.json, so there is no opaque model file to ship or trust.
  * If the embedding model is not installed or cannot be loaded, the patterns and the notice below still work.

`needs_notice` is the safety net under both layers: any statement about someone's present state gets a fixed "if this is
happening now, call 112" notice, whatever else is answered.

Not validated clinically [CLINICAL]. The examples were written by the developer, and the measured recall is a development
figure (docs/evaluation/EMERGENCY_VALIDATION.md). A missed emergency remains possible.
"""

from __future__ import annotations

import json
import logging
import math
import re
import threading
from pathlib import Path

from .embeddings import EmbeddingUnavailable

log = logging.getLogger("preventvital.knowledge")

EXAMPLES_PATH = Path(__file__).with_name("emergency_examples.json")
VERSION = "emergency-semantic-1.5.0"
MARGIN = -0.1   # chosen by repeated cross-validation on the examples (never on a hold-out)
ESCALATE = 0.5
NOTICE = 0.3

_PERSON = re.compile(
    r"^\W*(?:(?:help|please|hi|hello|ok|so|and|but)\W+)*(my|our|his|her|he|she|they|we|i|i'?m|i'?ve|someone|somebody|there(?: is|'s)|the "
    r"(?:man|woman|baby|child|boy|girl|patient|person)|(?:a|this) (?:man|woman|child|person))\b", re.I)
_REQUEST = re.compile(r"^\W*(?:i|we)\s+(?:want|would like|need to know|wish|am curious|have a question|was wondering|forgot)\b", re.I)

_DEFINITION = re.compile(r"^\W*what (is|are) (?!happening|wrong|going)[^.?!]{2,60}\?\W*$", re.I)
_GENERAL = re.compile(r"^\W*(what|why|how|which|when|where|who|is|are|can|could|does|do|did|will|should)\b[^?.!]*\?\W*$", re.I)
_SOMEONE = re.compile(r"\b(i|me|my|we|our|he|him|his|she|her|they|them|their|someone|somebody|this|now)\b", re.I)


class SemanticEmergency:
    """Callable text -> score (0..1), or None when the embedding model is unavailable."""

    def __init__(self, get_embedder) -> None:
        self._get_embedder = get_embedder
        self._clf = None
        self._failed = False
        self._lock = threading.Lock()

    def _fit(self):
        import numpy as np
        from sklearn.svm import SVC

        data = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))
        pos, neg = data["emergency"], data["other"]
        x = self._get_embedder().embed_documents(pos + neg)
        y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
        # Audit package 1: an RBF classifier. In repeated cross-validation it kept recall at 0.91 (was 0.87) with fewer
        # false alarms (0.10, was 0.14) than the linear one of Phase 19, on the same examples.
        self._clf = SVC(C=3.0, gamma=1.0, class_weight="balanced").fit(x, y)

    def ready(self) -> bool:
        """Loads the model if needed and says whether this layer works (readiness and start-up checks)."""
        return self("my father has collapsed at home") is not None

    def __call__(self, text: str) -> float | None:
        if self._failed or len((text or "").split()) < 3:
            return None
        if _DEFINITION.match(text) and not _SOMEONE.search(text):  # "What is a seizure?" names nobody
            return 0.0
        try:
            if self._clf is None:
                with self._lock:
                    if self._clf is None:
                        self._fit()
            vec = self._get_embedder().embed_query(text[:500])
            margin = float(self._clf.decision_function(vec.reshape(1, -1))[0])
            return 1 / (1 + math.exp(-5 * (margin - MARGIN)))  # 0.5 at the chosen margin; a score, not a probability
        except Exception as exc:  # noqa: BLE001 - this layer may only add safety, never break the request
            self._failed = True
            why = str(exc) if isinstance(exc, EmbeddingUnavailable) else type(exc).__name__
            log.warning("semantic emergency check unavailable (%s); keyword patterns still apply", why)
            return None


def general_question(text: str) -> bool:
    """One question in general words that names nobody ("Why do people snore?"): at most the 112 notice, never an alarm."""
    t = (text or "").strip()
    return bool(_GENERAL.match(t)) and not _SOMEONE.search(t)


def attach(app, part, cfg: dict) -> None:
    """Gives the shared safety part its semantic layer (AUD-00-007). EMERGENCY_MODEL: auto | onnx | with-retrieval | off.

    auto = the pinned ONNX model if it is installed, else the retrieval model when that is a sentence-transformers one.
    with-retrieval (testing default) = like auto, but only when a real retrieval model is configured. Unit tests on the
    hashing backend stay independent of installed files, and the evaluation tools measure with the layer switched on.
    """
    from .emergency_model import DEFAULT_DIR, OnnxEmbedder

    mode, folder = cfg["EMERGENCY_MODEL"], Path(cfg.get("EMERGENCY_MODEL_DIR") or DEFAULT_DIR)
    if mode == "with-retrieval":
        mode = "auto" if cfg["KNOWLEDGE_EMBEDDING_BACKEND"] in ("sentence-transformers", "onnx") else "off"
    if mode == "onnx" or (mode == "auto" and (folder / "model.onnx").is_file()):
        embedder = OnnxEmbedder(folder)
        part.semantic_emergency = SemanticEmergency(lambda: embedder)
    elif mode == "auto" and cfg["KNOWLEDGE_EMBEDDING_BACKEND"] == "sentence-transformers":
        from .service import get_service
        part.semantic_emergency = SemanticEmergency(lambda: get_service(app).embedder)
    elif mode == "auto":
        log.warning("emergency model not installed (python tools/fetch_emergency_model.py); keyword patterns still apply")


def describes_someone_now(text: str) -> bool:
    """A statement (not a question or a request) about the writer or another person: "my leg gave way and won't move"."""
    t = (text or "").strip()
    return "?" not in t and len(t.split()) >= 4 and bool(_PERSON.search(t)) and not _REQUEST.search(t)
