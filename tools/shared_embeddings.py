#!/usr/bin/env python3
"""
Embeddings computed once, in parallel parts, for the evaluations of one CI run (audit package 4, AUD-01-012).

Reading the corpus with the embedding model took 24 of the 27 minutes of each evaluation, and both evaluations did it.
    python tools/shared_embeddings.py --part 1/4 --out embeddings/part1.npz     every fourth text of the index
    python tools/evaluate_ncd.py --embeddings embeddings ...                    uses all parts found in the folder

The result cannot depend on this: a vector is used only for exactly the same text and the same model; three vectors of
each part are recomputed and compared; a text that is in no part is embedded as before. The application never uses it.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]

from preventvital.knowledge.embeddings import Embedder  # noqa: E402

TOLERANCE = 1e-4     # the padding of a batch changes the last digits of a vector


def key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Recorder(Embedder):
    """Stands in for the model while the corpus is read once, to learn which texts the index holds."""

    name, dimension = "recorder", 4

    def __init__(self) -> None:
        self.texts: dict[str, None] = {}

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        self.texts.update(dict.fromkeys(texts))
        return np.full((len(texts), self.dimension), 0.5, dtype=np.float32)


class SharedEmbedder(Embedder):
    def __init__(self, real: Embedder, folder: Path) -> None:
        self.real, self.vectors = real, {}
        self.found = self.computed = 0
        files = sorted(folder.glob("*.npz"))
        if not files:
            raise SystemExit(f"no embeddings in {folder}")
        for f in files:
            with np.load(f, allow_pickle=False) as part:
                if str(part["model"]) != real.name:
                    raise SystemExit(f"{f.name} was made with {part['model']}, not {real.name}")
                samples, vectors = [str(x) for x in part["samples"]], part["vectors"]
                self.vectors.update(zip([str(k) for k in part["keys"]], vectors))
            again = real.embed_documents(samples)
            if samples and np.abs(again - np.stack([self.vectors[key(t)] for t in samples])).max() > TOLERANCE:
                raise SystemExit(f"{f.name} differs from what the model gives here")

    @property
    def name(self) -> str:  # type: ignore[override]
        return self.real.name

    @property
    def dimension(self) -> int:  # type: ignore[override]
        return self.real.dimension

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        missing = [t for t in texts if key(t) not in self.vectors]
        self.found += len(texts) - len(missing)
        self.computed += len(missing)
        fresh = iter(self.real.embed_documents(missing)) if missing else iter(())
        if not texts:
            return self.real.embed_documents(texts)
        return np.stack([self.vectors[key(t)] if key(t) in self.vectors else next(fresh) for t in texts])


def use(svc, folder: str | None) -> None:
    """Give an evaluation's knowledge service the shared vectors. Without a folder nothing changes."""
    if folder:
        svc._embedder = SharedEmbedder(svc.embedder, Path(folder))


def index_texts() -> list[str]:
    from evaluate_phase8b import build_app, ensure_index

    from preventvital.knowledge.service import get_service
    with tempfile.TemporaryDirectory() as td:
        app = build_app(Path(td), "hashing")
        svc = get_service(app)
        svc._embedder = rec = Recorder()
        ensure_index(app, svc)
    return sorted(rec.texts, key=lambda t: (len(t), t))      # texts of equal length together: less padding


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--part", required=True, help="for example 1/4")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    part, of = (int(x) for x in args.part.split("/"))
    if not 1 <= part <= of:
        ap.error("--part must be between 1/N and N/N")
    from preventvital.config import load_config
    from preventvital.knowledge.embeddings import build_embedder
    texts = index_texts()
    mine = texts[part - 1::of]
    model = build_embedder({**load_config("testing"), "KNOWLEDGE_EMBEDDING_BACKEND": "sentence-transformers"})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, model=np.array(model.name), keys=np.array([key(t) for t in mine]),
             vectors=model.embed_documents(mine), samples=np.array(mine[::max(1, len(mine) // 3)][:3]))
    print(f"part {part} of {of}: {len(mine)} of {len(texts)} texts, {model.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
