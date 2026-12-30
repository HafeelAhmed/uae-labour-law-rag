"""Stores the passages and their vectors in data/index.db.

Run: uv run python -m uae_rag.index   (after uae_rag.passages; safe to repeat)
"""

import hashlib
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

import numpy as np

from uae_rag.embedding import FILES, REVISION, E5Embedder, Vectors, download_model
from uae_rag.models import PASSAGES, ROOT, Passage

INDEX = ROOT / "data" / "index.db"
FORMAT_VERSION = "1"  # raise it when the tables or `searchable` change
COMMAND = "Run: uv run python -m uae_rag.index"


class IndexNotReadyError(Exception):
    """The index is missing, or was built from other passages or another model."""


def searchable(passage: Passage) -> str:
    """The text that both search methods read."""
    return f"{passage.article_title}\n{passage.text}"


def fingerprint(passages_file: Path) -> str:
    """Changes when the passages, the model or the index format change."""
    if not passages_file.exists():
        raise IndexNotReadyError(
            f"{passages_file} is missing. Run: uv run python -m uae_rag.passages"
        )
    digest = hashlib.sha256(passages_file.read_bytes()).hexdigest()
    parts = [FORMAT_VERSION, REVISION, *FILES.values(), digest]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _stored_fingerprint(db: sqlite3.Connection) -> str | None:
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'meta'").fetchone():
        return None
    row = db.execute("SELECT fingerprint FROM meta").fetchone()
    return str(row[0]) if row else None


def build(
    embed: Callable[[list[str]], Vectors],
    passages_file: Path = PASSAGES,
    index_file: Path = INDEX,
) -> bool:
    """Build the index unless it is up to date. Returns True if it was built."""
    wanted = fingerprint(passages_file)
    index_file.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(index_file, isolation_level=None)) as db:
        if _stored_fingerprint(db) == wanted:
            return False
        lines = passages_file.read_bytes().splitlines()
        passages = [Passage.model_validate_json(line) for line in lines]
        if not passages:
            raise ValueError(f"{passages_file} has no passages")
        vectors = embed([searchable(passage) for passage in passages])
        if len(vectors) != len(passages):
            raise ValueError(f"expected {len(passages)} vectors, got {len(vectors)}")
        rows = [
            (passage.id, passage.model_dump_json(), vector.astype("<f4").tobytes())
            for passage, vector in zip(passages, vectors, strict=True)
        ]
        # One transaction: after a crash the old index is still there.
        db.execute("BEGIN IMMEDIATE")
        db.execute("DROP TABLE IF EXISTS meta")
        db.execute("DROP TABLE IF EXISTS passages")
        db.execute("CREATE TABLE meta (fingerprint TEXT NOT NULL)")
        db.execute(
            "CREATE TABLE passages (id TEXT UNIQUE NOT NULL, json TEXT NOT NULL, "
            "vector BLOB NOT NULL)"
        )
        db.executemany("INSERT INTO passages VALUES (?, ?, ?)", rows)
        db.execute("INSERT INTO meta VALUES (?)", (wanted,))
        db.execute("COMMIT")
    return True


def load(passages_file: Path = PASSAGES, index_file: Path = INDEX) -> tuple[list[Passage], Vectors]:
    """Read passages and vectors, in the same order. Fails if the index is missing or stale."""
    if not index_file.exists():
        raise IndexNotReadyError(f"{index_file} is missing. {COMMAND}")
    with closing(sqlite3.connect(index_file)) as db:
        if _stored_fingerprint(db) != fingerprint(passages_file):
            raise IndexNotReadyError(f"{index_file} is out of date. {COMMAND}")
        rows = db.execute("SELECT json, vector FROM passages ORDER BY rowid").fetchall()
    passages = [Passage.model_validate_json(row[0]) for row in rows]
    return passages, np.stack([np.frombuffer(row[1], dtype="<f4") for row in rows])


def main() -> None:
    """Get the model if needed, then build the index if anything changed."""
    try:
        fingerprint(PASSAGES)  # before a 135 MB download
    except IndexNotReadyError as error:
        raise SystemExit(str(error)) from error
    download_model()
    started = time.perf_counter()
    if build(lambda texts: E5Embedder().passages(texts)):
        print(f"built {INDEX} in {time.perf_counter() - started:.1f} s")
    else:
        print(f"up to date: {INDEX}")


if __name__ == "__main__":
    main()
