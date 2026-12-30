"""Rebuilding lines of text from letter positions."""

from pathlib import Path

from uae_rag.layout import Glyph, line_text, read_lines, to_lines


def arabic(visual: str) -> tuple[Glyph, ...]:
    """Glyphs for a line written as it looks on paper, from left to right. "|" splits glyphs."""
    glyphs, x = [], 0.0
    for text in visual.split("|"):
        glyphs.append(Glyph(text, x, x + 5, 100))
        x += 5
    return tuple(glyphs)


def test_arabic_reads_right_to_left_with_numbers_left_to_right() -> None:
    # Article 9: "(14) four(teen)" is printed with 14 readable from the left.
    line = arabic("ة|ع|ب|ر|أ| |)|1|4|(| |ل|ب|ق")
    assert line_text(line, "ar") == "قبل (14) أربعة"


def test_numbers_with_separators_and_dates() -> None:
    assert line_text(arabic("1|0|0|,|0|0|0"), "ar") == "100,000"
    assert line_text(arabic("5|0|،|0|0|0"), "ar") == "50،000"
    assert line_text(arabic("%| |5|0"), "ar") == "50 %"


def test_lam_alef_is_one_glyph_and_stays_in_order() -> None:
    assert line_text(arabic("ل|لا|خ"), "ar") == "خلال"


def test_stretch_marks_are_removed_but_heh_label_is_kept() -> None:
    assert line_text(arabic("ل|ـ|ـ|م|ع"), "ar") == "عمل"
    assert line_text(arabic("ا|ذ|ـ|ـ|ه"), "ar") == "هذا"
    assert line_text(arabic(".|ـ|ـ|ـ|ه"), "ar") == "هـ."


def test_vowel_mark_joins_the_letter_whose_left_edge_it_is_on() -> None:
    letters = (Glyph("ا", 0, 5, 100), Glyph("م", 5, 10, 100), Glyph("و", 10, 15, 100))
    tanween = Glyph("\u064b", -0.1, -0.1, 101)
    assert line_text((*letters, tanween), "ar") == "وما\u064b"
    assert line_text((*letters, Glyph("\u064f", 10, 10, 101)), "ar") == "و\u064fما"


def test_mark_on_a_joined_pair_goes_on_the_first_letter() -> None:
    glyphs = (Glyph("كن", 0, 10, 100), Glyph("يم", 10, 20, 100), Glyph("\u064f", 14, 14, 100))
    assert line_text(glyphs, "ar") == "ي\u064fمكن"


def test_book_pages_are_read_in_the_order_of_the_language() -> None:
    glyphs = [Glyph("L", 100, 105, 300), Glyph("R", 500, 505, 300), Glyph("low", 100, 105, 280)]
    assert [line.text for line in to_lines(glyphs, 1, "en")] == ["L", "low", "R"]
    assert [line.text for line in to_lines(glyphs, 1, "ar")] == ["R", "L", "low"]


def test_page_number_is_dropped() -> None:
    glyphs = [Glyph("text", 100, 120, 300), Glyph("39", 100, 105, 26, bold=True)]
    assert [line.text for line in to_lines(glyphs, 1, "en")] == ["text"]


def one_page_pdf(content: bytes) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 839 595] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return (
        pdf
        + b"xref\n0 6\n0000000000 65535 f \n%strailer\n<< /Size 6 /Root 1 0 R >>\n" % table
        + (b"startxref\n%d\n%%%%EOF" % len(pdf))
    )


def test_text_hidden_by_a_clipping_area_is_left_out(tmp_path: Path) -> None:
    path = tmp_path / "clip.pdf"
    path.write_bytes(
        one_page_pdf(
            b"q 0 0 419 595 re W n BT /F1 8 Tf 60 300 Td (shown) Tj 450 0 Td (hidden) Tj ET Q "
            b"BT /F1 8 Tf 510 200 Td (after) Tj ET"
        )
    )
    assert [line.text for line in read_lines(path, "en")] == ["shown", "after"]
