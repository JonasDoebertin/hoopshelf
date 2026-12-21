import pytest


def listing(client, query=""):
    response = client.get(f"/api/patterns?{query}")
    assert response.status_code == 200, response.json()
    return response.json()


def ids_of(body):
    return [item["id"] for item in body["items"]]


def test_design_name_search_finds_both_patterns_with_a_design_match(client, seeded_library):
    body = listing(client, "q=eiche")

    assert body["total"] == 2
    assert set(ids_of(body)) == {seeded_library["autumn_leaves"], seeded_library["herbst_basics"]}
    for item in body["items"]:
        assert item["match"]["field"] == "design"
        assert "eiche" in item["match"]["text"].casefold()


def test_search_finds_the_gnome_in_the_docx(client, seeded_library):
    body = listing(client, "q=wichtel bart")

    assert ids_of(body) == [seeded_library["christmas_gnome"]]
    assert body["items"][0]["match"]["field"] == "docx"


@pytest.mark.parametrize("text", ["HB_eiche", "HB_eiche_100"])
def test_design_name_typed_with_its_punctuation_finds_the_pattern(client, seeded_library, text):
    body = listing(client, f"q={text}")

    assert seeded_library["autumn_leaves"] in ids_of(body)
    assert all("eiche" in item["match"]["text"].casefold() for item in body["items"])


def test_search_matches_inside_words_without_regard_to_diacritics(client, seeded_library):
    assert listing(client, "q=blatter")["total"] == 1


def test_short_search_terms_are_matched_too(client, seeded_library):
    assert listing(client, "q=fx")["total"] == 1


def test_search_for_only_punctuation_returns_everything(client, seeded_library):
    body = listing(client, "q=%22*")

    assert body["total"] == 5
    assert all(item["match"] is None for item in body["items"])


def test_items_carry_no_match_without_a_search(client, seeded_library):
    assert all(item["match"] is None for item in listing(client)["items"])


def test_category_filter(client, seeded_library):
    seasons = next(
        item["category"]["id"]
        for item in listing(client)["items"]
        if item["id"] == seeded_library["autumn_leaves"]
    )

    body = listing(client, f"category_id={seasons}")

    assert set(ids_of(body)) == {seeded_library["autumn_leaves"], seeded_library["herbst_basics"]}
    assert body["total"] == 2


def test_tags_must_all_match_without_regard_to_case(client, seeded_library):
    body = listing(client, "tag=LEAF&tag=gift")

    assert ids_of(body) == [seeded_library["autumn_leaves"]]


def test_tag_filter_folds_non_ascii_case(client, seeded_library):
    client.patch(f"/api/patterns/{seeded_library['fox']}", json={"tags": ["Äpfel"]})

    assert ids_of(listing(client, "tag=äpfel")) == [seeded_library["fox"]]


def test_tag_filter_tells_tags_apart_that_differ_only_in_diacritics(client, seeded_library):
    client.patch(f"/api/patterns/{seeded_library['fox']}", json={"tags": ["Bär"]})
    client.patch(f"/api/patterns/{seeded_library['herbst_basics']}", json={"tags": ["Bar"]})

    assert ids_of(listing(client, "tag=BAR")) == [seeded_library["herbst_basics"]]
    assert ids_of(listing(client, "tag=bär")) == [seeded_library["fox"]]


def test_unknown_tag_filters_everything_out(client, seeded_library):
    assert listing(client, "tag=nothing") == {"items": [], "total": 0}


def test_status_combines_with_search(client, seeded_library):
    client.patch(f"/api/patterns/{seeded_library['herbst_basics']}", json={"status": "saved"})

    to_review = listing(client, "status=to_review&q=eiche")
    saved = listing(client, "status=saved&q=eiche")

    assert ids_of(to_review) == [seeded_library["autumn_leaves"]]
    assert ids_of(saved) == [seeded_library["herbst_basics"]]


def test_search_follows_the_chosen_sort(client, seeded_library):
    ascending = ids_of(listing(client, "q=eiche&sort=title_asc"))
    descending = ids_of(listing(client, "q=eiche&sort=title_desc"))

    assert descending == ascending[::-1]


def test_title_sorts_are_mirror_images(client, seeded_library):
    ascending = ids_of(listing(client, "sort=title_asc"))
    descending = ids_of(listing(client, "sort=title_desc"))

    assert len(ascending) == 5
    assert descending == ascending[::-1]


def test_title_order_ignores_case_and_diacritics_and_breaks_ties_by_id(client, seeded_library):
    titles = {
        seeded_library["autumn_leaves"]: "Zebra",
        seeded_library["herbst_basics"]: "Ärmel",
        seeded_library["school_alphabet"]: "apfel",
        seeded_library["fox"]: "Apfel",
        seeded_library["christmas_gnome"]: "Birne",
    }
    for pattern_id, title in titles.items():
        assert client.patch(f"/api/patterns/{pattern_id}", json={"title": title}).status_code == 200

    ordered = ids_of(listing(client, "sort=title_asc"))

    assert [titles[pattern_id] for pattern_id in ordered] == [
        "Apfel",
        "apfel",
        "Ärmel",
        "Birne",
        "Zebra",
    ]


def test_newest_and_oldest_are_mirror_images(client, seeded_library):
    newest = ids_of(listing(client))

    assert ids_of(listing(client, "sort=oldest")) == newest[::-1]
    assert ids_of(listing(client, "sort=newest")) == newest


def test_pages_are_cut_by_limit_and_offset(client, seeded_library):
    everything = ids_of(listing(client, "sort=oldest"))

    page = listing(client, "sort=oldest&limit=2&offset=2")

    assert ids_of(page) == everything[2:4]
    assert page["total"] == 5


@pytest.mark.parametrize(
    "query", ["sort=random", "status=done", "limit=201", "limit=0", "offset=-1", "q=" + "x" * 201]
)
def test_invalid_query_is_rejected(client, query):
    response = client.get(f"/api/patterns?{query}")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
