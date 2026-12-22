"""
Phase 19 (AI-12): a second, additive emergency layer for indirect wording.

The keyword patterns in chatbot/emergency_detector.py find the phrases they list. A probe of indirect wording ("my dad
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
import re
import threading
from pathlib import Path

log = logging.getLogger("preventvital.knowledge")

EXAMPLES_PATH = Path(__file__).with_name("emergency_examples.json")
VERSION = "emergency-semantic-1.2.0"
ESCALATE = 0.5  # chosen by cross-validation on the examples and the Phase 19 development questions
NOTICE = 0.3

_PERSON = re.compile(
    r"^\W*(?:(?:help|please|hi|hello|ok|so|and|but)\W+)*(my|our|his|her|he|she|they|we|i|i'?m|i'?ve|someone|somebody|there(?: is|'s)|the "
    r"(?:man|woman|baby|child|boy|girl|patient|person)|(?:a|this) (?:man|woman|child|person))\b", re.I)
_REQUEST = re.compile(r"^\W*(?:i|we)\s+(?:want|would like|need to know|wish|am curious|have a question|was wondering|forgot)\b", re.I)

_DEFINITION = re.compile(r"^\W*what (is|are) (?!happening|wrong|going)[^.?!]{2,60}\?\W*$", re.I)
_SOMEONE = re.compile(r"\b(i|me|my|we|our|he|him|his|she|her|they|them|their|someone|somebody|this|now)\b", re.I)


class SemanticEmergency:
    """Callable text -> probability (0..1), or None when the embedding model is unavailable."""

    def __init__(self, get_embedder) -> None:
        self._get_embedder = get_embedder
        self._clf = None
        self._failed = False
        self._lock = threading.Lock()

    def _fit(self):
        import inspect

        import numpy as np
        from sklearn.linear_model import LogisticRegression

        data = json.loads(EXAMPLES_PATH.read_text(encoding="utf-8"))
        pos, neg = data["emergency"], data["other"]
        x = self._get_embedder().embed_documents(pos + neg)
        y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]
        # scikit-learn 1.10 renames C to alpha = 1/C; same model either way
        reg = {"alpha": 1 / 3} if "alpha" in inspect.signature(LogisticRegression).parameters else {"C": 3.0}
        self._clf = LogisticRegression(**reg, class_weight="balanced", max_iter=2000).fit(x, y)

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
            return float(self._clf.predict_proba(vec.reshape(1, -1))[0, 1])
        except Exception as exc:  # noqa: BLE001 - this layer may only add safety, never break the request
            self._failed = True
            log.warning("semantic emergency check unavailable (%s); keyword patterns still apply", type(exc).__name__)
            return None


def describes_someone_now(text: str) -> bool:
    """A statement (not a question or a request) about the writer or another person: "my leg gave way and won't move"."""
    t = (text or "").strip()
    return "?" not in t and len(t.split()) >= 4 and bool(_PERSON.search(t)) and not _REQUEST.search(t)
