"""Finds the passages that best match a question."""

import re
from collections.abc import Callable
from pathlib import Path

import numpy as np

from uae_rag import index
from uae_rag._keyword import Bm25
from uae_rag.embedding import E5Embedder, Vectors
from uae_rag.layout import Language
from uae_rag.models import PASSAGES, Passage

METHODS = ("bm25", "embedding", "hybrid")
# Why these values: docs/SEARCH.md. STEM and DEPTH were chosen on the tuning questions.
K1 = 1.2
B = 0.75
STEM = True
RRF_K = 60
DEPTH = 10  # the best passages of each method that are joined; more only adds weak matches

Search = Callable[[str, int], list[Passage]]


def question_language(question: str) -> Language:
    """Arabic if at least half of the letters are Arabic."""
    arabic = len(re.findall(r"[\u0620-\u064a]", question))
    english = len(re.findall(r"[A-Za-z]", question))
    return "ar" if arabic and arabic >= english else "en"


def fuse(rankings: list[list[int]], k: int = RRF_K) -> list[int]:
    """Reciprocal rank fusion: each ranking gives an item 1 / (k + rank)."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return sorted(scores, key=lambda item: -scores[item])


def _keyword_ranking(engine: Bm25, question: str) -> list[int]:
    """Passages that share a word with the question, best first."""
    scores = np.array(engine.scores(question))
    return [int(i) for i in np.argsort(-scores, kind="stable") if scores[i] > 0]


def load_search(
    method: str,
    *,
    embed: Callable[[str], Vectors] | None = None,
    passages_file: Path = PASSAGES,
    index_file: Path = index.INDEX,
) -> Search:
    """A search function for "bm25", "embedding" or "hybrid": (question, count) -> passages.

    Only passages in the language of the question are searched. `embed` replaces the model in tests.
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {', '.join(METHODS)}, not {method!r}")
    everything, all_vectors = index.load(passages_file, index_file)
    if method == "bm25":
        embed = None
    elif embed is None:
        embed = E5Embedder().question

    rows: dict[Language, list[int]] = {"en": [], "ar": []}
    for row, passage in enumerate(everything):
        rows[passage.language].append(row)
    engines = {
        language: Bm25([index.searchable(everything[i]) for i in chosen], k1=K1, b=B, stem=STEM)
        for language, chosen in rows.items()
    }

    def search(question: str, count: int) -> list[Passage]:
        if count < 1:
            raise ValueError(f"count must be at least 1, not {count}")
        question = question.encode("utf-8", "replace").decode()  # half characters become "?"
        if not question.strip():
            return []
        language = question_language(question)
        chosen = rows[language]
        rankings = []
        if method != "embedding":
            rankings.append(_keyword_ranking(engines[language], question))
        if embed is not None:
            similarity = all_vectors[chosen] @ embed(question)
            rankings.append([int(i) for i in np.argsort(-similarity, kind="stable")])
        depth = max(DEPTH, count)
        best = fuse([ranking[:depth] for ranking in rankings])[:count]
        return [everything[chosen[i]] for i in best]

    return search
