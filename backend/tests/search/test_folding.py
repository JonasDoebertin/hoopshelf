import sys
import unicodedata

import pytest

from hoopshelf.search.folding import IncrementalFold, fold_text, normalize_text, raw_span


def reference_fold(text):
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def test_every_character_folds_like_the_reference():
    differing = [
        hex(code_point)
        for code_point in range(sys.maxunicode + 1)
        if fold_text(chr(code_point)) != reference_fold(chr(code_point))
    ]
    assert differing == []


@pytest.mark.parametrize(
    "text",
    [
        "Herbstblätter",
        "STRAẞE und Straße",
        "Bla\u0308tter",
        "½ Größe µm",
        "İstanbul",
        "Łódź",
        "ﬁsch",
        "日本語のテキスト",
    ],
)
def test_texts_fold_like_the_reference(text):
    assert fold_text(text) == reference_fold(text)


def test_incremental_fold_finds_a_term_and_its_original_position():
    text = "Straße " * 2000 + "Nadelöhr"
    folded = IncrementalFold(text)

    position = folded.find("nadelohr")

    assert position == len(fold_text(text)) - len("nadelohr")
    start = text.index("Nadelöhr")
    assert folded.original_span(position, len("nadelohr")) == (start, start + len("Nadelöhr"))


@pytest.mark.parametrize(
    ("text", "term", "span"),
    [("GROẞE Maße", "sse", (3, 5)), ("x Bla\u0308tter", "latt", (3, 8)), ("ab½c", "1⁄2c", (2, 4))],
)
def test_span_of_a_hit_inside_length_changing_folds(text, term, span):
    folded = IncrementalFold(text)
    assert folded.original_span(folded.find(term), len(term)) == span
    assert folded.find("zebra") is None


def test_raw_span_far_into_a_text_equals_the_walk_from_the_start():
    raw = "ﬁ½ " * 3000 + "Nadel ﬁnish"
    normalized = normalize_text(raw)
    start = normalized.index("finish")
    assert raw_span(raw, start, start + len("finish")) == (len(raw) - len("ﬁnish"), len(raw))
