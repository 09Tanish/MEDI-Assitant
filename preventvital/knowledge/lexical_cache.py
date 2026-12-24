"""
The word index of the knowledge search, kept on disk (audit package 6, AUD-07-002).

Fitting it reads every passage: 27 seconds for 21,000 passages, during which an instance answered nobody. It depends on
nothing but the passages and the code that reads them, so it is stored once and loaded in about one second. The file
name is a checksum over both; a changed passage, rule or library gives another name, and an unreadable file is ignored
and made again. It holds words of the published sources only, nothing about a person. Nothing in it is executed.
"""
from __future__ import annotations

import hashlib
import inspect
import logging
import os
import tempfile
from pathlib import Path

import numpy as np
import sklearn
from scipy import sparse

log = logging.getLogger("preventvital.knowledge")
FORMAT = "1"
KEEP = 2


def key(texts: list[str], *code) -> str:
    h = hashlib.sha256(f"{FORMAT}|{sklearn.__version__}|{np.__version__}".encode())
    for c in code:
        h.update(inspect.getsource(c).encode())
    for t in texts:
        h.update(hashlib.sha256(t.encode()).digest())
    return h.hexdigest()


def _path(folder: str, name: str) -> Path:
    return Path(folder) / f"words-{name[:40]}.npz"


def _words(terms: list[str]) -> np.ndarray:
    return np.frombuffer("\n".join(terms).encode(), dtype=np.uint8)


def load(folder: str, name: str) -> dict | None:
    path = _path(folder, name)
    try:
        with np.load(path, allow_pickle=False) as f:
            if str(f["key"]) != name:
                return None
            out: dict = {k: f[k].tobytes().decode().split("\n") for k in ("word_terms", "char_terms", "stems")}
            for k in ("word", "char"):
                out[k] = sparse.csr_matrix((f[f"{k}_data"], f[f"{k}_indices"], f[f"{k}_indptr"]), shape=tuple(f[f"{k}_shape"]))
                out[f"{k}_idf"] = f[f"{k}_idf"]
        os.utime(path)
        return out
    except FileNotFoundError:
        return None
    except Exception as exc:  # noqa: BLE001 - a damaged file is made again
        log.warning("word index: the stored file is not usable (%s); it is made again", type(exc).__name__)
        return None


def save(folder: str, name: str, *, word, char, word_terms: list[str], char_terms: list[str], word_idf, char_idf,
         stems: list[str]) -> None:
    """A line break never occurs in a term: the terms are pieces of words, joined by spaces."""
    try:
        os.makedirs(folder, mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".part")
        try:
            with os.fdopen(fd, "wb") as f:
                np.savez(f, allow_pickle=False, key=np.array(name), word_terms=_words(word_terms),
                         char_terms=_words(char_terms), stems=_words(stems), word_idf=word_idf, char_idf=char_idf,
                         **{f"{k}_{part}": getattr(m, part) if part != "shape" else np.array(m.shape)
                            for k, m in (("word", word), ("char", char)) for part in ("data", "indices", "indptr", "shape")})
            os.replace(tmp, _path(folder, name))
        except BaseException:
            os.unlink(tmp)
            raise
        for old in sorted(Path(folder).glob("words-*.npz"), key=lambda p: p.stat().st_mtime, reverse=True)[KEEP:]:
            old.unlink(missing_ok=True)
    except OSError as exc:
        log.warning("word index: not stored (%s); it is made again at the next start", type(exc).__name__)
