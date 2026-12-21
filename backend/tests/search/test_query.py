import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.db.taxonomy import set_pattern_tags
from hoopshelf.search.index import reindex_pattern
from hoopshelf.search.query import (
    SearchMatch,
    SearchQuery,
    build_search_query,
    find_matches,
    search_filter,
)
from tests.builders.rows import add_design, add_pattern


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("oak leaf", SearchQuery('"oak" AND "leaf"', ())),
        ("  Blätter ", SearchQuery('"Blätter"', ())),
        ('"oak" OR x*', SearchQuery('"oak"', ("OR", "x"))),
        ("10x10", SearchQuery('"10x10"', ())),
        ("ab", SearchQuery(None, ("ab",))),
        ("HB_eiche_100", SearchQuery('"eiche" AND "100"', ("HB",))),
        ("oak-leaf", SearchQuery('"oak" AND "leaf"', ())),
        ("T-Shirt", SearchQuery('"Shirt"', ("T",))),
        ("A&B", SearchQuery(None, ("A", "B"))),
        ("ﬁnish", SearchQuery('"finish"', ())),
        ("stick\u00addatei", SearchQuery('"stickdatei"', ())),
        ('"*', None),
        ("", None),
    ],
)
def test_build_search_query(text, expected):
    assert build_search_query(text) == expected


def test_fts_syntax_in_the_input_splits_words():
    assert build_search_query("title:foo") == SearchQuery('"title" AND "foo"', ())
    assert build_search_query("NEAR(a b)") == SearchQuery('"NEAR"', ("a", "b"))


@pytest.fixture
def pattern_id(uploaded, conn_for_client):
    pattern_id = uploaded("autumn_leaves")
    with transaction(conn_for_client):
        set_pattern_tags(conn_for_client, pattern_id, ["leaf"])
        reindex_pattern(conn_for_client, pattern_id)
    return pattern_id


def match_for(conn, pattern_id, text):
    query = build_search_query(text)
    return find_matches(conn, query, [pattern_id])[pattern_id]


def test_design_hit_gives_the_design_name(conn_for_client, pattern_id):
    assert match_for(conn_for_client, pattern_id, "eiche") == SearchMatch("design", "HB_eiche_100")


def test_document_hit_gives_a_short_snippet(conn_for_client, pattern_id):
    match = match_for(conn_for_client, pattern_id, "leinen")
    assert match.field == "pdf"
    assert "Leinen" in match.text
    assert len(match.text.split()) <= 14


def test_title_hit_gives_no_match_line(conn_for_client, pattern_id):
    assert match_for(conn_for_client, pattern_id, "herbst") is None


def test_tag_hit_gives_the_tag(conn_for_client, pattern_id):
    assert match_for(conn_for_client, pattern_id, "leaf") == SearchMatch("tag", "leaf")


@pytest.mark.parametrize("text", ["herbstblatter", "herbstbl", "blatter", "HERBSTBLÄTTER"])
def test_terms_match_inside_title_words_ignoring_case_and_diacritics(
    conn_for_client, pattern_id, text
):
    assert match_for(conn_for_client, pattern_id, text) is None


@pytest.mark.parametrize("text", ["ich", "EICHE"])
def test_terms_match_inside_design_names(conn_for_client, pattern_id, text):
    assert match_for(conn_for_client, pattern_id, text) == SearchMatch("design", "HB_eiche_100")


def test_name_line_holding_the_most_terms_wins(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Leaves")
        for name in ("HB_ahorn_100", "HB_eiche_100", "HB_eiche_130"):
            add_design(conn, pattern_id, name)
        reindex_pattern(conn, pattern_id)

    assert match_for(conn, pattern_id, "HB_eiche_100") == SearchMatch("design", "HB_eiche_100")


def test_short_term_finds_a_design_name(conn_for_client, pattern_id):
    match = match_for(conn_for_client, pattern_id, "hb")
    assert match.field == "design"
    assert match.text.startswith("HB_")


@pytest.mark.parametrize("text", ["ät", "at", "ÄT"])
def test_short_term_folds_diacritics_like_the_index(conn_for_client, pattern_id, text):
    assert match_for(conn_for_client, pattern_id, text) is None


def test_pattern_missing_from_the_index_has_no_match(conn_for_client, pattern_id):
    assert find_matches(conn_for_client, build_search_query("eiche"), [999999]) == {999999: None}


def filtered_ids(conn, text):
    where, parameters = search_filter(build_search_query(text))
    rows = conn.execute(f"SELECT rowid FROM pattern_search WHERE {where}", parameters).fetchall()
    return [row["rowid"] for row in rows]


@pytest.mark.parametrize("text", ["at", "ät", "ÄT", "AT"])
def test_short_term_filter_folds_like_the_index(conn_for_client, pattern_id, text):
    assert filtered_ids(conn_for_client, text) == [pattern_id]


def test_short_term_filter_ands_with_a_long_term(conn_for_client, pattern_id):
    assert filtered_ids(conn_for_client, "herbst ät") == [pattern_id]
    assert filtered_ids(conn_for_client, "herbst zz") == []
    assert filtered_ids(conn_for_client, "zebra ät") == []


def test_fold_function_is_registered_on_connections(conn):
    row = conn.execute("SELECT hoopshelf_fold('Blätter'), hoopshelf_fold(NULL)").fetchone()
    assert tuple(row) == ("blatter", None)


def test_field_holding_every_term_wins_over_an_earlier_field_holding_one(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Gnome")
        add_design(conn, pattern_id, "Wichtel gross")
        conn.execute(
            "UPDATE patterns SET notes = ? WHERE id = ?",
            ("Der Wichtel mit langem Bart", pattern_id),
        )
        reindex_pattern(conn, pattern_id)

    match = match_for(conn, pattern_id, "wichtel bart")

    assert match.field == "notes"
    assert "Bart" in match.text


def test_first_field_holding_any_term_is_used_when_no_field_holds_every_term(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Gnome")
        add_design(conn, pattern_id, "Wichtel gross")
        conn.execute("UPDATE patterns SET notes = ? WHERE id = ?", ("Langer Bart", pattern_id))
        reindex_pattern(conn, pattern_id)

    assert match_for(conn, pattern_id, "wichtel bart").field == "design"


def indexed_notes(conn, notes):
    with transaction(conn):
        pattern_id = add_pattern(conn, title="Fox")
        conn.execute("UPDATE patterns SET notes = ? WHERE id = ?", (notes, pattern_id))
        reindex_pattern(conn, pattern_id)
    return pattern_id


def test_long_text_is_cut_at_word_boundaries_with_ellipses(conn):
    words = [f"word{number:02d}" for number in range(40)]
    pattern_id = indexed_notes(conn, " ".join(words[:20] + ["needle"] + words[20:]))
    match = match_for(conn, pattern_id, "needle")
    assert match.field == "notes"
    assert match.text.startswith("…word")
    assert match.text.endswith("…")
    assert "needle" in match.text
    assert 70 <= len(match.text) <= 100
    assert all(
        word in words or word.strip("…") in [*words, "needle"] for word in match.text.split()
    )


def test_hit_at_the_start_of_a_text_has_no_leading_ellipsis(conn):
    pattern_id = indexed_notes(conn, "needle " + "word " * 40)
    match = match_for(conn, pattern_id, "needle")
    assert match.text.startswith("needle")
    assert match.text.endswith("…")


def test_snippet_centres_on_the_earliest_hit_even_when_it_is_the_second_term(conn):
    pattern_id = indexed_notes(conn, "zebra " + "word " * 40 + "needle")
    match = match_for(conn, pattern_id, "needle zebra")
    assert match.text.startswith("zebra")
    assert "needle" not in match.text


@pytest.mark.parametrize(
    ("prefix", "term"),
    [("Straße " * 12, "needle"), ("GROẞ " * 12, "needle"), ("İstanbul " * 12, "needle")],
)
def test_snippet_stays_correct_after_length_changing_folds(conn, prefix, term):
    pattern_id = indexed_notes(conn, f"{prefix}{term} end")
    match = match_for(conn, pattern_id, term)
    assert "needle end" in match.text
    assert match.text.startswith("…")


def test_hit_inside_a_length_changing_fold_is_located(conn):
    pattern_id = indexed_notes(conn, "Garn " * 12 + "Straße Garn")
    assert "Straße Garn" in match_for(conn, pattern_id, "strasse").text


@pytest.mark.parametrize(
    ("notes", "text"),
    [("ﬁnish", "finish"), ("stick\u00addatei", "stickdatei"), ("finish", "ﬁnish")],
)
def test_compatibility_forms_and_soft_hyphens_do_not_stop_a_search(conn, notes, text):
    pattern_id = indexed_notes(conn, notes)

    assert filtered_ids(conn, text) == [pattern_id]
