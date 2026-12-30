"""Grouping lines into articles, and articles into passages."""

from datetime import date

import pytest

from uae_rag.articles import ArticleError, Paragraph, find_articles, paragraphs
from uae_rag.layout import Colour, Glyph, Language, Line
from uae_rag.models import Document, SourceFile
from uae_rag.passages import build, split

LAW = "decree-law-33-2021"
RULES = "cabinet-resolution-1-2022"


def law(articles: int, name: str = LAW) -> Document:
    return Document(id=name, title_en="Law", title_ar="قانون", articles=articles)


def page(*rows: tuple[str, str] | tuple[str, str, float], language: Language = "en") -> list[Line]:
    """Lines on one book page. Each row is a kind (red, gold or text), the text, and maybe a gap."""
    lines, y = [], 550.0
    colours: dict[str, Colour] = {"red": "red", "gold": "gold", "text": "other"}
    for row in rows:
        y -= row[2] if len(row) == 3 else 12
        glyph = Glyph(row[1], 200, 210, y, colours[row[0]], bold=row[0] != "text")
        lines.append(Line(1, 0, y, (glyph,), language))
    return lines


def test_titles_text_and_mentions_of_other_articles() -> None:
    lines = page(
        ("red", "Article (1)"),
        ("gold", "►Definitions"),
        ("text", "See"),
        ("text", "Article (2) of this law."),
        ("red", "Article (2) *"),
        ("gold", "►Issuance of Permits after"),
        ("gold", "the Probationary Period"),
        ("text", "1. First."),
        ("text", "* Amended in"),
        ("text", "2024."),
    )
    first, second = find_articles(lines, [law(2)], "en")
    assert (first.number, first.title) == (1, "Definitions")
    assert [p.text for p in paragraphs(first, "en")] == ["See Article (2) of this law."]
    assert second.title == "Issuance of Permits after the Probationary Period"
    assert [p.text for p in paragraphs(second, "en")] == ["1. First.", "* Amended in 2024."]


def test_missing_article_is_a_clear_error() -> None:
    lines = page(
        ("red", "Article (1)"), ("gold", "►A"), ("text", "x"),
        ("red", "Article (3)"), ("gold", "►C"), ("text", "x"),
    )  # fmt: skip
    with pytest.raises(ArticleError, match=r"missing \[2\]"):
        find_articles(lines, [law(3)], "en")


def test_title_printed_without_its_number() -> None:
    lines = page(
        ("red", "Article (1)"), ("gold", "►Definitions"), ("text", "x"),
        ("gold", "►Classification of Establishments"), ("text", "y"),
    )  # fmt: skip
    assert [a.number for a in find_articles(lines, [law(2)], "en")] == [1, 2]


def test_unknown_title_without_number_does_not_swallow_text() -> None:
    lines = page(
        ("red", "Article (1)"), ("gold", "►A"), ("text", "x"), ("gold", "►B"), ("text", "y"),
    )  # fmt: skip
    with pytest.raises(ArticleError, match="no article for: y"):
        find_articles(lines, [law(2)], "en")


def test_shared_title_second_document_and_signature() -> None:
    lines = page(
        ("text", "Preamble"),
        ("gold", "►Penalties"),
        ("red", "Article (1)"),
        ("text", "x"),
        ("red", "Article (2)"),
        ("text", "y"),
        ("text", "The President", 60),
        ("red", "Article (1)"),
        ("gold", "►Rules"),
        ("text", "z"),
    )
    articles = find_articles(lines, [law(2), law(1, RULES)], "en")
    assert [(a.document_id, a.number, a.title) for a in articles] == [
        (LAW, 1, "Penalties"),
        (LAW, 2, "Penalties"),
        (RULES, 1, "Rules"),
    ]
    assert [p.text for p in paragraphs(articles[1], "en")] == ["y"]


def table_row(y: float, term: str, meaning: str) -> Line:
    glyphs = [Glyph(term, 700, 780, y)] if term else []
    glyphs += [Glyph(meaning, 500, 660, y)] if meaning else []
    return Line(1, 0, y, tuple(glyphs), "ar")


def test_arabic_definitions_pair_each_term_with_its_meaning() -> None:
    lines = page(
        ("red", "المادة (1)"),
        ("gold", "◄ التعريفات"),
        ("text", "سياق النص بغير ذلك"),
        language="ar",
    )
    lines += [
        table_row(494, "الدولة", "الإمارات العربية المتحدة"),
        table_row(472, "", "أي جهة حكومية تعنى بالشؤون"),
        table_row(463, "الجهة الطبية", ""),
        table_row(455, "", "الصحية أو أي منشأة"),
        table_row(438, "", "مرخصة."),
        table_row(421, "أسرة العامل", "الزوجة أو الزوج."),
    ]
    (article,) = find_articles(lines, [law(1)], "ar")
    assert [p.text for p in paragraphs(article, "ar")][1:] == [
        "الدولة: الإمارات العربية المتحدة",
        "الجهة الطبية: أي جهة حكومية تعنى بالشؤون الصحية أو أي منشأة مرخصة.",
        "أسرة العامل: الزوجة أو الزوج.",
    ]


def test_split_keeps_clauses_whole_and_opening_line_with_first_item() -> None:
    items = [Paragraph(t, 1) for t in ("1. a b", "2. c:", "a. d e", "b. f g", "3. h")]
    assert [[i.text[:2] for i in part] for part in split(items, 8)] == [
        ["1."],
        ["2.", "a.", "b."],
        ["3."],
    ]
    assert [[i.text[:2] for i in part] for part in split(items, 6)] == [
        ["1."],
        ["2.", "a."],
        ["b.", "3."],
    ]
    assert len(split([*items, Paragraph("* Amended in 2024", 1)], 13)) == 1
    with pytest.raises(ValueError, match="paragraph over 2 words"):
        split(items, 2)


def test_passage_fields() -> None:
    source = SourceFile(
        name="law.pdf",
        language="en",
        url="https://example.org/law.pdf",
        publisher="x",
        version_date=date(2025, 10, 16),
        retrieved=date(2026, 12, 30),
        sha256="0" * 64,
        terms="x",
    )
    (article,) = find_articles(
        page(("red", "Article (1)"), ("gold", "►Overtime"), ("text", "Text.")), [law(1)], "en"
    )
    (passage,) = build(article, source)
    assert passage.model_dump() == {
        "id": f"{LAW}/en/1/1",
        "document_id": LAW,
        "language": "en",
        "article_number": 1,
        "article_title": "Overtime",
        "part": 1,
        "pages": [1],
        "text": "Text.",
        "source_url": "https://example.org/law.pdf",
    }
