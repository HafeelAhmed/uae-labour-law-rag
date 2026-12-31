"""Writes the visitor page: one HTML file that needs no server program.

Run: uv run python -m uae_rag.demo
The file holds short excerpts of the law, so it is written to dist/, which git ignores.
"""

import base64
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from uae_rag import index
from uae_rag._keyword import Bm25, tokenise
from uae_rag.files import write_atomic
from uae_rag.models import PASSAGES, ROOT, Passage, load_differences, load_sources
from uae_rag.search import K1, STEM, B

STATIC = Path(__file__).parent / "static"
ANSWERS = ROOT / "results" / "answers-embedding-final.json"
QUESTIONS = ROOT / "evaluation" / "questions.jsonl"
WASM = ROOT / "build" / "page.wasm"
OUTPUT = ROOT / "dist" / "demo" / "index.html"
EXCERPT = 300  # characters

# Example buttons and the article of the labour law that must come first in the word search.
EXAMPLES = {
    "en": {
        "How many days of annual leave do I get?": 29,
        "How long can the probationary period be?": 9,
        "What are the maximum normal working hours?": 17,
    },
    "ar": {
        "كم مدة الإجازة السنوية؟": 29,
        "ما هي أقصى مدة لفترة التجربة؟": 9,
        "هل يجوز لصاحب العمل حجز وثائق العامل؟": 13,
    },
}

# Recorded answers on the page: verdict and, if needed, what is wrong in the visitor's language.
# The verdict compares the answer with the law. The automatic score counted ar-64 as right.
RECORDED = {
    "en-52": ("right", ""),
    "en-60": ("right", ""),
    "en-68": ("refused_rightly", ""),
    "en-58": ("refused_rightly", ""),
    "en-66": (
        "wrong",
        "It should have refused. The documents give a minimum age and say nothing about a maximum.",
    ),
    "en-57": ("refused_wrongly", "Article 5 of the labour law answers this."),
    "ar-52": ("right", ""),
    "ar-60": ("right", ""),
    "ar-68": ("refused_rightly", ""),
    "ar-66": ("refused_rightly", ""),
    "ar-64": (
        "wrong",
        "المادة 12 من اللائحة التنفيذية تستثني العامل "
        "من هذا الشرط إذا انتهى العقد خلال فترة التجربة.",
    ),
}


def build_wasm() -> None:
    """Compile the C++ word splitter with the compiler from the "ziglang" package."""
    WASM.parent.mkdir(exist_ok=True)
    command = [sys.executable, "-m", "ziglang", "c++", "-std=c++17", "-Oz", "-s"]
    command += ["-Wall", "-Wextra", "-Wpedantic", "-Werror", "-fno-exceptions"]
    command += ["-target", "wasm32-wasi", "-mexec-model=reactor"]
    command += ["-Wl,--export=buffer", "-Wl,--export=split"]
    command += [str(ROOT / "cpp" / name) for name in ("page.cpp", "text.cpp")]
    subprocess.run([*command, "-o", str(WASM)], check=True)  # noqa: S603


def excerpt(text: str, start: int = 0, length: int = 0) -> str:
    """At most EXCERPT characters, from the beginning or from the part that must be visible."""
    if start + length <= EXCERPT:
        start = 0
    cut = text[start : start + EXCERPT]
    if start + EXCERPT < len(text):
        cut = cut.rsplit(maxsplit=1)[0] + " …"
    return ("… " if start else "") + cut


def word_weights(texts: list[str]) -> dict[str, list[float]]:
    """For each word: text number, weight, text number, weight, and so on.

    Adding the weights of the words of a question gives the BM25 scores.
    """
    split = [tokenise(text, stem=STEM) for text in texts]
    engine = Bm25([" ".join(words) for words in split], k1=K1, b=B, stem=False)
    return {
        word: [x for i, score in enumerate(engine.scores(word)) if score > 0 for x in (i, score)]
        for word in sorted({word for words in split for word in words})
    }


def missed_examples(passages: list[Passage]) -> list[str]:
    """The example questions that do not find their article first."""
    missed = []
    for language, examples in EXAMPLES.items():
        chosen = [p for p in passages if p.language == language]
        engine = Bm25([index.searchable(p) for p in chosen], k1=K1, b=B, stem=STEM)
        for question, article in examples.items():
            scores = engine.scores(question)
            first = chosen[scores.index(max(scores))]
            if (first.document_id, first.article_number) != ("decree-law-33-2021", article):
                missed.append(question)
    return missed


def source(passage: Passage, start: int = 0, length: int = 0) -> dict[str, Any]:
    return {
        "document": passage.document_id,
        "article": passage.article_number,
        "title": passage.article_title,
        "pages": passage.pages,
        "excerpt": excerpt(passage.text, start, length),
        "url": f"{passage.source_url}#page={passage.pages[0]}",
    }


def recorded(passages: list[Passage], answers: Path = ANSWERS) -> list[dict[str, Any]]:
    """The chosen saved answers, unchanged, with the passages that they cite."""
    saved = {q["id"]: q for q in json.loads(answers.read_text(encoding="utf-8"))["questions"]}
    lines = QUESTIONS.read_text(encoding="utf-8").splitlines()
    questions = {q["id"]: q for q in map(json.loads, lines)}
    by_id = {passage.id: passage for passage in passages}
    shown = []
    for name, (verdict, reason) in RECORDED.items():
        answer = saved[name]
        given = [by_id[i] for i in answer["given_passages"]]
        cited = [
            next(p for p in given if [p.document_id, p.article_number] == article)
            for article in answer["citations"]
        ]
        shown.append(
            {
                "language": questions[name]["language"],
                "question": answer["question"],
                "text": answer["text"],
                "verdict": verdict,
                "reason": reason,
                "sources": [
                    source(p, *at) for p, at in zip(cited, answer["evidence_spans"], strict=True)
                ],
            }
        )
    return shown


def page_data(passages: list[Passage]) -> dict[str, Any]:
    """Everything the page shows or searches."""
    data: dict[str, Any] = {
        "differences": {
            f"{d.document_id}/{d.article_number}": {"en": d.en, "ar": d.ar}
            for d in load_differences()
        },
        "examples": {language: list(examples) for language, examples in EXAMPLES.items()},
        "documents": {d.id: {"en": d.title_en, "ar": d.title_ar} for d in load_sources().documents},
        "recorded": recorded(passages),
    }
    for language in ("en", "ar"):
        chosen = [p for p in passages if p.language == language]
        data[language] = {
            "passages": [source(p) for p in chosen],
            "words": word_weights([index.searchable(p) for p in chosen]),
        }
    return data


def render(data: dict[str, Any], wasm: bytes) -> str:
    """Put the styles of the full page, the data and the splitter into one file."""
    full = (STATIC / "index.html").read_text(encoding="utf-8")
    style = full.split("<style>")[1].split("</style>")[0]
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (STATIC / "demo.html").read_text(encoding="utf-8")
    page = page.replace("/*STYLE*/", style).replace("WASM_BASE64", base64.b64encode(wasm).decode())
    return page.replace("PAGE_DATA", text)


def main() -> None:
    if not PASSAGES.exists():
        raise SystemExit(
            "The law text is missing. Run these once, then try again:\n"
            "  uv run python -m uae_rag.download\n  uv run python -m uae_rag.passages"
        )
    lines = PASSAGES.read_text(encoding="utf-8").splitlines()
    passages = [Passage.model_validate_json(line) for line in lines]
    if missed := missed_examples(passages):
        raise SystemExit(f"These example questions no longer find their article: {missed}")
    build_wasm()
    page = render(page_data(passages), WASM.read_bytes()).encode()
    write_atomic(OUTPUT, page)
    print(f"Wrote {OUTPUT} ({len(page) / 1000:.0f} kB). Double-click it to open it.")
    print("It holds excerpts of the law. Read 'Put the visitor page online' in README.md first.")


if __name__ == "__main__":
    main()
