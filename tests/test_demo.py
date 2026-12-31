"""The visitor page: the browser must find what the Python search finds."""

import json
from typing import Any

import pytest
import wasmtime

from uae_rag import demo
from uae_rag._keyword import Bm25, tokenise
from uae_rag.models import PASSAGES, Passage
from uae_rag.search import K1, B

TEXTS = [
    "Annual leave\nThe worker's annual leave is 30 days. Policies and classes.",
    "Notice\nThe notice period is 30 to 90 days; notices are in writing.",
    "الإجازة السنوية\nيستحق العامل إجازةً سنوية مدتها (30) ثلاثين يوماً.",
    "Wages\nA fine of 50,000 dirhams. Constructor.",
]
QUESTIONS = [
    "How many days of ANNUAL leave, days?",
    "notices policy classes",
    "كم مُدَّة الإجازه السنوية؟ ٣٠ يوم",
    "50,000",
    "toString __proto__ constructor",
    "؟!",
    "ي" * 500,
]


def saved_passages() -> list[Passage]:
    """Stand-ins for the law text, which is not in the repository."""
    saved = json.loads(demo.ANSWERS.read_text(encoding="utf-8"))["questions"]
    passages = []
    for name in sorted({name for answer in saved for name in answer["given_passages"]}):
        document, language, article, part = name.split("/")
        passages.append(
            Passage.model_validate(
                {
                    "id": name,
                    "document_id": document,
                    "language": language,
                    "article_number": int(article),
                    "article_title": "Title",
                    "part": int(part),
                    "pages": [7],
                    "text": "Text </script><b>",
                    "source_url": "https://example.org/law.pdf",
                }
            )
        )
    return passages


@pytest.fixture(scope="module")
def splitter() -> Any:
    demo.build_wasm()
    store = wasmtime.Store()
    module = wasmtime.Module.from_file(store.engine, str(demo.WASM))
    linker = wasmtime.Linker(store.engine)
    linker.define_unknown_imports_as_traps(module)
    exports: Any = linker.instantiate(store, module).exports(store)
    exports["_initialize"](store)

    def split(question: str) -> list[str]:
        text = question.encode()
        start = exports["buffer"](store)
        exports["memory"].write(store, text, start)
        length = exports["split"](store, len(text))
        return bytes(exports["memory"].read(store, start, start + length)).decode().split()

    split.raw = lambda length: exports["split"](store, length)  # type: ignore[attr-defined]
    return split


@pytest.mark.parametrize("question", QUESTIONS)
def test_scores_in_the_browser_equal_python(splitter: Any, question: str) -> None:
    words = splitter(question)
    assert words == tokenise(question, stem=True)
    weights = demo.word_weights(TEXTS)
    scores = [0.0] * len(TEXTS)
    for word in words:
        pairs = weights.get(word, [])
        for text, weight in zip(pairs[::2], pairs[1::2], strict=True):
            scores[int(text)] += weight
    assert scores == Bm25(TEXTS, k1=K1, b=B, stem=True).scores(question)


def test_splitter_refuses_a_length_outside_its_memory(splitter: Any) -> None:
    assert splitter.raw(-1) == -1
    assert splitter.raw(2049) == -1


def test_excerpt_is_short_and_shows_the_evidence() -> None:
    text = "word " * 200 + "the evidence here " + "more " * 200
    assert demo.excerpt("short") == "short"
    assert demo.excerpt(text).startswith("word") and demo.excerpt(text).endswith("word …")
    assert demo.excerpt(text, "the evidence").startswith("… the evidence here")
    assert demo.excerpt(text, "not in the text") == demo.excerpt(text)
    assert len(demo.excerpt(text, "the evidence")) <= demo.EXCERPT + 4


def test_recorded_answers_are_the_saved_ones() -> None:
    saved = json.loads(demo.ANSWERS.read_text(encoding="utf-8"))["questions"]
    texts = {answer["question"]: answer for answer in saved}
    shown = demo.recorded(saved_passages())
    for answer in shown:
        original = texts[answer["question"]]
        assert answer["text"] == original["text"]
        assert len(answer["sources"]) == len(original["citations"])
        assert original["refused"] == answer["verdict"].startswith("refused")
    for language in ("en", "ar"):
        verdicts = {a["verdict"] for a in shown if a["language"] == language}
        assert {"right", "wrong", "refused_rightly"} <= verdicts


@pytest.mark.skipif(not PASSAGES.exists(), reason="needs the law text; the build checks it too")
def test_every_example_finds_its_article_first() -> None:
    lines = PASSAGES.read_text(encoding="utf-8").splitlines()
    assert demo.missed_examples([Passage.model_validate_json(line) for line in lines]) == []


def test_an_example_that_misses_is_reported() -> None:
    questions = [question for examples in demo.EXAMPLES.values() for question in examples]
    assert demo.missed_examples(saved_passages()) == questions


def test_page_is_one_file_without_requests() -> None:
    page = demo.render(demo.page_data(saved_passages()), b"\0asm")
    assert "Text \\u003c/script>" in page
    assert "default-src 'none'" in page
    assert not any(mark in page for mark in ("PAGE_DATA", "WASM_BASE64", "/*STYLE*/", "fetch("))
    assert 'src="' not in page and '<link rel="stylesheet' not in page
