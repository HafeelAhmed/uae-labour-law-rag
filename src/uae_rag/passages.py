"""Turns the PDFs into passages: one for each article, or for each part of a long article.

Run: uv run python -m uae_rag.passages   (after uae_rag.download)
"""

import hashlib
import json
import re

from uae_rag.articles import Article, Paragraph, find_articles, paragraphs
from uae_rag.files import write_atomic
from uae_rag.layout import Language, read_lines
from uae_rag.models import PASSAGES, RAW, SUMMARY, Passage, SourceFile, Sources, load_sources

MAX_WORDS = 250
NOTE_MARKS = ("*", "•")
SUB_ITEM = re.compile(r"[a-z]\.|[\u0621-\u064a]\u0640? ?\.|[\u0621-\u0647] ")


def _words(items: list[Paragraph]) -> int:
    return sum(len(item.text.split()) for item in items)


def split(items: list[Paragraph], limit: int = MAX_WORDS) -> list[list[Paragraph]]:
    """Pack paragraphs into parts of at most `limit` words. Sub-items stay together if they fit."""
    clauses: list[list[Paragraph]] = []
    for item in items:
        if clauses and SUB_ITEM.match(item.text):
            clauses[-1].append(item)
        else:
            clauses.append([item])
    parts: list[list[Paragraph]] = []
    for clause in clauses:
        # A long clause is cut between sub-items, and its opening line stays with the first of them.
        long = [clause[:2]] + [[item] for item in clause[2:]]
        for piece in [clause] if _words(clause) <= limit else long:
            if _words(piece) > limit:
                raise ValueError(f"paragraph over {limit} words: {piece[0].text[:60]}")
            if parts and _words(parts[-1]) + _words(piece) <= limit:
                parts[-1] += piece
            else:
                parts.append(list(piece))
    if len(parts) > 1 and parts[-1][0].text.startswith(NOTE_MARKS):
        note = parts.pop()  # an amendment note alone says nothing, so it may pass the limit
        parts[-1] += note
    return parts


def build(article: Article, file: SourceFile) -> list[Passage]:
    """The passages of one article."""
    prefix = f"{article.document_id}/{file.language}/{article.number}"
    return [
        Passage(
            id=f"{prefix}/{number}",
            document_id=article.document_id,
            language=file.language,
            article_number=article.number,
            article_title=article.title,
            part=number,
            pages=sorted({item.page for item in part}),
            text="\n".join(item.text for item in part),
            source_url=file.url,
        )
        for number, part in enumerate(split(paragraphs(article, file.language)), start=1)
    ]


def summarise(passages: list[Passage], sources: Sources, passages_sha256: str) -> dict[str, object]:
    """Counts and coverage, for data/summary.json."""
    coverage: dict[str, object] = {}
    for document in sources.documents:
        numbers: dict[Language, set[int]] = {"en": set(), "ar": set()}
        entry: dict[str, object] = {"expected_articles": document.articles}
        for language, found in numbers.items():
            chosen = [p for p in passages if (p.document_id, p.language) == (document.id, language)]
            found.update(p.article_number for p in chosen)
            lengths = [len(p.text.split()) for p in chosen]
            entry[language] = {
                "articles": len(found),
                "missing_articles": sorted(set(range(1, document.articles + 1)) - found),
                "passages": len(chosen),
                "words": sum(lengths),
                "longest_passage_words": max(lengths, default=0),
            }
        entry["only_in_english"] = sorted(numbers["en"] - numbers["ar"])
        entry["only_in_arabic"] = sorted(numbers["ar"] - numbers["en"])
        coverage[document.id] = entry
    return {
        "format_version": 1,
        "passages": len(passages),
        "documents": coverage,
        "sha256": {
            "passages.jsonl": passages_sha256,
            **{file.name: file.sha256 for file in sources.files},
        },
    }


def main() -> None:
    """Read both PDFs, then write the passages and the summary."""
    sources = load_sources()
    passages: list[Passage] = []
    for file in sources.files:
        path = RAW / file.name
        if not path.exists():
            raise SystemExit(f"{path} is missing. Run: uv run python -m uae_rag.download")
        if hashlib.sha256(path.read_bytes()).hexdigest() != file.sha256:
            raise SystemExit(
                f"{path} is not the expected file. Run: uv run python -m uae_rag.download"
            )
        lines = read_lines(path, file.language)
        for article in find_articles(lines, sources.documents, file.language):
            passages += build(article, file)
    content = "".join(p.model_dump_json() + "\n" for p in passages).encode()
    write_atomic(PASSAGES, content)
    summary = summarise(passages, sources, hashlib.sha256(content).hexdigest())
    write_atomic(SUMMARY, (json.dumps(summary, indent=2) + "\n").encode())
    print(f"{len(passages)} passages written to {PASSAGES}")


if __name__ == "__main__":
    main()
