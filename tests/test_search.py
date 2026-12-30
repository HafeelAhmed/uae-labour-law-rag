"""The index and the three search methods, with a fake model."""

import hashlib
from pathlib import Path

import numpy as np
import pytest

from uae_rag import index
from uae_rag._keyword import tokenise
from uae_rag.embedding import E5Embedder, Vectors
from uae_rag.layout import Language
from uae_rag.models import Passage
from uae_rag.search import fuse, load_search, question_language


def passage(language: Language, number: int, title: str, text: str) -> Passage:
    return Passage(
        id=f"law/{language}/{number}/1",
        document_id="law",
        language=language,
        article_number=number,
        article_title=title,
        part=1,
        pages=[1],
        text=text,
        source_url="https://example.org/law.pdf",
    )


PASSAGES = [
    passage("en", 1, "Annual leave", "A worker has thirty days of leave."),
    passage("en", 2, "Wages", "Wages are paid on time."),
    passage("en", 3, "Working hours", "Eight hours a day."),
    passage("ar", 1, "الإجازة السنوية", "للعامل ثلاثون يوماً من الإجازة."),
    passage("ar", 2, "الأجور", "تُدفع الأجور في موعدها."),
]


def fake_vector(text: str) -> Vectors:
    """Words mapped to 64 buckets: the same text always gives the same vector of length 1."""
    vector = np.full(64, 0.01, dtype=np.float32)
    for word in tokenise(text, stem=False):
        vector[hashlib.sha256(word.encode()).digest()[0] % 64] += 1
    result: Vectors = vector / np.linalg.norm(vector)
    return result


def fake_model(texts: list[str]) -> Vectors:
    return np.stack([fake_vector(text) for text in texts])


@pytest.fixture
def files(tmp_path: Path) -> tuple[Path, Path]:
    passages_file, index_file = tmp_path / "passages.jsonl", tmp_path / "index.db"
    write(passages_file, PASSAGES)
    index.build(fake_model, passages_file, index_file)
    return passages_file, index_file


def write(path: Path, passages: list[Passage]) -> None:
    path.write_text("".join(p.model_dump_json() + "\n" for p in passages), encoding="utf-8")


def ids(files: tuple[Path, Path], method: str, question: str, count: int = 5) -> list[str]:
    search = load_search(method, embed=fake_vector, passages_file=files[0], index_file=files[1])
    return [found.id for found in search(question, count)]


def test_index_returns_what_was_stored(files: tuple[Path, Path]) -> None:
    passages, vectors = index.load(*files)
    assert passages == PASSAGES
    np.testing.assert_array_equal(vectors, fake_model([index.searchable(p) for p in PASSAGES]))


def test_index_is_built_again_only_after_a_change(files: tuple[Path, Path]) -> None:
    assert not index.build(fake_model, *files)
    write(files[0], PASSAGES[:3])
    with pytest.raises(index.IndexNotReadyError, match="out of date"):
        index.load(*files)
    assert index.build(fake_model, *files)
    assert index.load(*files)[0] == PASSAGES[:3]


def test_another_model_makes_the_index_stale(
    files: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(index, "REVISION", "another")
    with pytest.raises(index.IndexNotReadyError, match="out of date"):
        index.load(*files)


def test_failed_build_keeps_the_old_index(files: tuple[Path, Path]) -> None:
    old = files[0].read_bytes()
    write(files[0], PASSAGES[:3])
    with pytest.raises(ValueError, match="expected 3 vectors, got 1"):
        index.build(lambda texts: fake_model(texts[:1]), *files)
    files[0].write_bytes(old)
    assert index.load(*files)[0] == PASSAGES


def test_missing_files_say_what_to_run(tmp_path: Path) -> None:
    with pytest.raises(index.IndexNotReadyError, match=r"uae_rag\.index"):
        index.load(tmp_path / "passages.jsonl", tmp_path / "index.db")
    with pytest.raises(index.IndexNotReadyError, match=r"uae_rag\.passages"):
        index.build(fake_model, tmp_path / "passages.jsonl", tmp_path / "index.db")
    with pytest.raises(FileNotFoundError, match=r"uae_rag\.index"):
        E5Embedder(tmp_path)


@pytest.mark.parametrize("method", ["bm25", "embedding", "hybrid"])
def test_best_passage_is_first_and_in_the_language_of_the_question(
    files: tuple[Path, Path], method: str
) -> None:
    assert ids(files, method, "How many days of annual leave?")[0] == "law/en/1/1"
    assert ids(files, method, "متى تدفع الأُجور؟")[0] == "law/ar/2/1"
    assert all("/ar/" in found for found in ids(files, method, "متى تدفع الأجور؟"))
    assert len(ids(files, method, "leave wages hours", count=2)) == 2


@pytest.mark.parametrize("method", ["bm25", "embedding", "hybrid"])
def test_odd_questions(files: tuple[Path, Path], method: str) -> None:
    assert ids(files, method, "  \n") == []
    assert ids(files, method, "leave \ud800")[0] == "law/en/1/1"
    with pytest.raises(ValueError, match="count"):
        ids(files, method, "leave", count=0)


def test_weak_keyword_matches_do_not_bury_the_best_embedding_match(
    files: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Only the model finds passage 0; every other passage shares the word "worker".
    crowd = [passage("en", n, "Rules", "worker " + "word " * n) for n in range(2, 30)]
    write(files[0], [passage("en", 1, "Passports", "Keeping travel papers."), *crowd])
    index.build(lambda texts: np.eye(len(texts), 64, dtype=np.float32), *files)

    def only_first(question: str) -> Vectors:
        return np.linspace(1, 0, 64, dtype=np.float32)

    search = load_search("hybrid", embed=only_first, passages_file=files[0], index_file=files[1])
    assert "law/en/1/1" in [found.id for found in search("worker", 12)]
    monkeypatch.setattr("uae_rag.search.DEPTH", 29)
    search = load_search("hybrid", embed=only_first, passages_file=files[0], index_file=files[1])
    assert "law/en/1/1" not in [found.id for found in search("worker", 12)]


def test_keyword_search_returns_nothing_without_a_shared_word(files: tuple[Path, Path]) -> None:
    assert ids(files, "bm25", "zebra") == []


def test_command_needs_passages_before_the_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(index, "PASSAGES", tmp_path / "passages.jsonl")
    monkeypatch.setattr(index, "download_model", lambda: pytest.fail("downloaded"))
    with pytest.raises(SystemExit, match=r"uae_rag\.passages"):
        index.main()


def test_unknown_method(files: tuple[Path, Path]) -> None:
    with pytest.raises(ValueError, match="bm25, embedding, hybrid"):
        ids(files, "magic", "leave")


def test_fuse_by_hand() -> None:
    # Item 7: 1/61 + 1/62. Item 8: 1/62 + 1/61, a tie, so the first seen stays first. Item 9: 1/63.
    assert fuse([[7, 8, 9], [8, 7]]) == [7, 8, 9]
    # Item 2 is second in both lists (2/62) and beats items that are first in only one (1/61).
    assert fuse([[1, 2], [3, 2]]) == [2, 1, 3]


def test_question_language() -> None:
    assert question_language("What is the MOHRE وزارة?") == "en"
    assert question_language("ما هي مدة الإجازة في UAE؟") == "ar"
    assert question_language("123?") == "en"
