import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.db.taxonomy import set_pattern_tags
from hoopshelf.search.index import reindex_pattern
from hoopshelf.search.query import SearchMatch, SearchQuery, build_search_query, find_matches


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("oak leaf", SearchQuery('"oak" AND "leaf"', ())),
        ("  Blätter ", SearchQuery('"Blätter"', ())),
        ('"oak" OR x*', SearchQuery('"oak"', ("OR", "x"))),
        ("10x10", SearchQuery('"10x10"', ())),
        ("ab", SearchQuery(None, ("ab",))),
        ('"*', None),
        ("", None),
    ],
)
def test_build_search_query(text, expected):
    assert build_search_query(text) == expected


def test_fts_syntax_in_the_input_is_stripped():
    assert build_search_query("title:foo") == SearchQuery('"titlefoo"', ())
    assert build_search_query("NEAR(a b)") == SearchQuery('"NEARa"', ("b",))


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


def test_short_term_finds_a_design_name(conn_for_client, pattern_id):
    match = match_for(conn_for_client, pattern_id, "hb")
    assert match.field == "design"
    assert match.text.startswith("HB_")


@pytest.mark.parametrize("text", ["ät", "at", "ÄT"])
def test_short_term_folds_diacritics_like_the_index(conn_for_client, pattern_id, text):
    assert match_for(conn_for_client, pattern_id, text) is None


def test_pattern_missing_from_the_index_has_no_match(conn_for_client, pattern_id):
    assert find_matches(conn_for_client, build_search_query("eiche"), [999999]) == {999999: None}
