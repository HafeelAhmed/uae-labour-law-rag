"""The C++ part: normalisation, word splitting and BM25."""

import math

import pytest

from uae_rag._keyword import Bm25, normalise, tokenise


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("  Annual LEAVE, 30 days!", "annual leave 30 days"),
        ("مُدَّة الإِجَازَة", "مده الاجازه"),
        ("العـــامل", "العامل"),
        ("أإآٱ ى ة ؤ ئ", "اااا ي ه و ي"),
        ("١٤ يوماً و۳۰", "14 يوما و30"),
        ("50,000 50،000 ٥٠٬٠٠٠ 1,000,000", "50000 50000 50000 1000000"),
        ("2,30 1,2345 1, 200", "2 30 1 2345 1 200"),
        ("ما هي؟ نعم؛ لا، 5٪", "ما هي نعم لا 5"),
        ("café — “naïve”", "café naïve"),
        ("\u200fالعامل\u200e", "العامل"),
        ("", ""),
        ("؟!،", ""),
    ],
)
def test_normalise(text: str, expected: str) -> None:
    assert normalise(text) == expected
    assert normalise(expected) == expected


@pytest.mark.parametrize(
    "broken",
    [
        b"\xff",
        b"\x80\x80",
        b"\xd8",  # first half of an Arabic letter, then the end
        b"\xe2\x82",
        b"\xf0\x9f\x98",
        b"\xc0\xaf",  # "/" written in too many bytes
        b"\xed\xa0\x80",  # a surrogate
        b"\xf4\x90\x80\x80",  # above the last character
    ],
)
def test_malformed_utf8_counts_as_a_space(broken: bytes) -> None:
    assert normalise(b"wage" + broken + b"law") == "wage law"
    assert normalise(b"wage" + broken) == "wage"
    assert tokenise(broken, stem=True) == []


def test_every_pair_of_bytes_gives_valid_text() -> None:
    for first in range(256):
        for second in range(256):
            normalise(bytes([first, second]))  # decoding the result fails if it is not UTF-8


def test_tokenise_drops_single_letters_but_not_digits() -> None:
    assert tokenise("a. The worker’s 5 و عمل", stem=False) == ["the", "worker", "5", "عمل"]


def test_stem_cuts_articles_and_plurals() -> None:
    words = "والعامل بالعمل للعامل الذي wages penalties illness previous is"
    assert tokenise(words, stem=True) == [
        *("عامل", "عمل", "عامل", "الذي"),
        *("wage", "penalty", "illness", "previous"),
        "is",
    ]


def test_bm25_matches_hand_calculation() -> None:
    # Lengths 2, 4, 3: average 3. "leave" is in 2 of 3 texts, "sick" in 1.
    index = Bm25(
        ["annual leave", "sick leave sick pay", "end of service"], k1=1.2, b=0.75, stem=False
    )
    leave, sick = math.log(1 + 1.5 / 2.5), math.log(1 + 2.5 / 1.5)
    # k1 * (1 - b + b * length / average): 1.2 * 0.75 = 0.9 for text 1, 1.2 * 1.25 = 1.5 for text 2
    first = leave * 2.2 / 1.9
    second = leave * 2.2 / 2.5 + sick * 2 * 2.2 / 3.5
    assert index.scores("Sick leave?") == pytest.approx([first, second, 0.0])
    assert [round(score, 4) for score in index.scores("Sick leave?")] == [0.5442, 1.6466, 0.0]


def test_bm25_edges() -> None:
    assert Bm25([], k1=1.2, b=0.75, stem=False).scores("leave") == []
    assert Bm25(["", "leave"], k1=1.2, b=0.75, stem=False).scores("") == [0.0, 0.0]
    for k1, b in [(-1.0, 0.5), (math.nan, 0.5), (1.2, 1.5), (1.2, math.nan)]:
        with pytest.raises(ValueError):
            Bm25(["leave"], k1=k1, b=b, stem=False)
