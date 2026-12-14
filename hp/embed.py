"""On-device BGE embeddings for every chunk and every question, written to disk once.

Run with the database stopped (the brief's rule: never hold PyTorch and the graph resident together). Every
pipeline then ranks with plain numpy over these files, so vector search is identical across systems.
"""
from __future__ import annotations

import os
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

from .corpus import chunks, questions

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "data" / "index"
MODEL = os.environ.get("EMBED_MODEL", "BAAI/bge-base-en-v1.5")
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def build() -> None:
    from sentence_transformers import SentenceTransformer
    INDEX.mkdir(parents=True, exist_ok=True)
    m = SentenceTransformer(MODEL)
    t0 = time.perf_counter()
    cv = m.encode([f"{c['title']}\n{c['text']}" for c in chunks()], batch_size=64, normalize_embeddings=True,
                  show_progress_bar=False, convert_to_numpy=True).astype(np.float32)
    qv = m.encode([QUERY_PREFIX + q["query"] for q in questions()], batch_size=64, normalize_embeddings=True,
                  show_progress_bar=False, convert_to_numpy=True).astype(np.float32)
    np.save(INDEX / "chunks.npy", cv)
    np.save(INDEX / "questions.npy", qv)
    (INDEX / "chunk_ids.txt").write_text("\n".join(c["cid"] for c in chunks()) + "\n")
    print(f"embedded {len(cv)} chunks + {len(qv)} questions in {time.perf_counter() - t0:.0f}s, dim {cv.shape[1]}")


@lru_cache(maxsize=1)
def chunk_matrix() -> np.ndarray:
    ids = (INDEX / "chunk_ids.txt").read_text().split()
    assert ids == [c["cid"] for c in chunks()], "chunk index is stale: rerun `make index`"
    return np.load(INDEX / "chunks.npy")


@lru_cache(maxsize=1)
def _question_matrix() -> np.ndarray:
    return np.load(INDEX / "questions.npy")


def question_vector(qid: str) -> np.ndarray:
    return _question_matrix()[int(qid[1:])]


def rank(qvec: np.ndarray, among: list[int] | None = None, k: int = 10) -> list[tuple[int, float]]:
    """Top-k chunk indices by cosine similarity, optionally restricted to a subset of chunk indices."""
    m = chunk_matrix()
    if among is None:
        s = m @ qvec
        top = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in top]
    if not among:
        return []
    idx = np.asarray(among)
    s = m[idx] @ qvec
    order = np.argsort(-s)[:k]
    return [(int(idx[i]), float(s[i])) for i in order]


if __name__ == "__main__":
    build()
