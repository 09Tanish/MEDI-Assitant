"""
Vectors calculated once, kept in files, and used again (AI-03, PO-06).

A file holds the vector of a passage under the checksum of the exact text the model reads (title, section, words), with
the identity of the model and a checksum over the whole content. It serves three purposes: an import that was stopped
goes on where it was, vectors can be made on one computer and loaded on another, and nothing is calculated inside a
database transaction. It is a numpy archive read with allow_pickle=False: nothing in it is executed. It holds no words.

A file is refused when its format, model, dimension or checksum do not fit, and when the model here does not give the
same numbers for three fixed sentences (same name, other weights). A vector is used only for exactly the same text.
"""
from __future__ import annotations

import hashlib
import logging
import os
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .embeddings import Embedder

log = logging.getLogger("preventvital.knowledge")
FORMAT = "preventvital-vectors-1"
PROBES = ("A fixed sentence that identifies the model of this vector file.", "What does a printed range mean?", "QX-7 0123456789")
TOLERANCE = 1e-4        # the padding of a batch changes the last digits of a vector
PORTION = 64            # passages calculated between two points where a stop loses nothing

Progress = Callable[[str, int, int], None]      # (step, done, total): counts only, never content


class VectorFileError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _digest(model: str, dimension: int, keys: np.ndarray, vectors: np.ndarray, probes: np.ndarray) -> str:
    h = hashlib.sha256(f"{FORMAT}|{model}|{dimension}|{len(keys)}".encode())
    for a in (keys, vectors, probes):
        h.update(a.tobytes())
    return h.hexdigest()


class Model:
    """An embedder with its probe vectors, calculated once."""

    def __init__(self, embedder: Embedder) -> None:
        self.embedder = embedder
        self._probes: np.ndarray | None = None

    @property
    def probes(self) -> np.ndarray:
        if self._probes is None:
            self._probes = np.asarray(self.embedder.embed_documents(list(PROBES)), dtype="<f4")
        return self._probes


def write(path: str | Path, model: Model, vectors: dict[str, np.ndarray]) -> None:
    """All or nothing: the file appears complete under its name."""
    path = Path(path)
    name, dimension = model.embedder.name, model.embedder.dimension
    keys = np.array(sorted(vectors), dtype="S64")
    matrix = np.asarray([vectors[k.decode()] for k in keys], dtype="<f4").reshape(len(keys), dimension)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            np.savez(f, allow_pickle=False, format=np.array(FORMAT), model=np.array(name), dimension=np.array(dimension),
                     keys=keys, vectors=matrix, probes=model.probes,
                     checksum=np.array(_digest(name, dimension, keys, matrix, model.probes)))
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def read(path: str | Path, model: Model) -> dict[str, np.ndarray]:
    """{text checksum: vector}, or VectorFileError. Nothing of a refused file is used."""
    try:
        with np.load(path, allow_pickle=False) as f:
            if str(f["format"]) != FORMAT:
                raise VectorFileError("wrong_format", "Not a vector file of this version.")
            name, dimension = str(f["model"]), int(f["dimension"])
            if name != model.embedder.name:
                raise VectorFileError("wrong_model", f"The file was made with {name}, this server uses {model.embedder.name}.")
            keys, matrix, probes, said = f["keys"], f["vectors"], f["probes"], str(f["checksum"])
    except VectorFileError:
        raise
    except Exception as exc:  # noqa: BLE001 - truncated, not an archive, a part missing, or an array of objects
        raise VectorFileError("unreadable", f"The file cannot be read ({type(exc).__name__}).") from exc
    if (dimension != model.embedder.dimension or matrix.dtype != np.dtype("<f4") or keys.dtype != np.dtype("S64")
            or matrix.shape != (len(keys), dimension) or probes.shape != (len(PROBES), dimension)):
        raise VectorFileError("wrong_dimension", "The vectors do not have the size of this model.")
    if said != _digest(name, dimension, keys, matrix, probes) or not np.isfinite(matrix).all():
        raise VectorFileError("wrong_checksum", "The content does not match its checksum.")
    if np.abs(probes - model.probes).max() > TOLERANCE:
        raise VectorFileError("wrong_model", "The model here gives other numbers than the one that made the file.")
    return {k.decode(): v for k, v in zip(keys, matrix, strict=True)}


class Cache:
    """The portions of an unfinished run, one file each. A part that cannot be used is left out and calculated again."""

    def __init__(self, folder: str | Path, model: Model) -> None:
        self.folder, self.model = Path(folder) / "vectors" / model.embedder.fingerprint, model

    def load(self) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {}
        for part in sorted(self.folder.glob("part-*.npz")):
            try:
                out.update(read(part, self.model))
            except VectorFileError as exc:
                log.warning("vector portion not usable (%s); it is calculated again", exc.code)
        return out

    def add(self, vectors: dict[str, np.ndarray]) -> None:
        try:
            write(self.folder / f"part-{time.time_ns()}.npz", self.model, vectors)
        except OSError as exc:
            log.warning("vector portion not stored (%s); a stop would calculate it again", type(exc).__name__)

    def clear(self) -> None:
        for part in self.folder.glob("part-*.npz"):
            part.unlink(missing_ok=True)


def fill(embedder: Embedder, texts: dict[str, str], have: dict[str, np.ndarray], *, cache: Cache | None = None,
         progress: Progress | None = None) -> None:
    """Add to `have` the vector of every text of {checksum: text} that it lacks. Call it outside any transaction."""
    missing = sorted((k for k in texts if k not in have), key=lambda k: (len(texts[k]), k))   # like lengths: less padding
    total, done = len(texts), len(texts) - len(missing)
    if progress:
        progress("vectors", done, total)
    for i in range(0, len(missing), PORTION):
        part = missing[i:i + PORTION]
        new = dict(zip(part, embedder.embed_documents([texts[k] for k in part]), strict=True))
        have.update(new)
        if cache:
            cache.add(new)
        done += len(part)
        if progress:
            progress("vectors", done, total)
