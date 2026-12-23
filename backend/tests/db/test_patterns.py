from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import (
    choose_default_cover,
    delete_pattern_rows,
    get_pattern,
    insert_image,
    list_designs,
    list_files,
    list_images,
    list_pattern_ids,
    set_cover,
    touch_pattern,
)
from hoopshelf.db.taxonomy import set_pattern_tags
from hoopshelf.search.index import reindex_pattern
from hoopshelf.search.query import build_search_query
from tests.builders.rows import add_design, add_file, add_pattern


def test_designs_are_listed_in_natural_order_of_their_names(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        for name in ("leaf 10", "Leaf 2", "acorn"):
            add_design(conn, pattern_id, name)

    assert [row["name"] for row in list_designs(conn, pattern_id)] == ["acorn", "Leaf 2", "leaf 10"]


def test_first_photo_in_natural_path_order_is_the_default_cover(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        design_id = add_design(conn, pattern_id)
        insert_image(conn, pattern_id=pattern_id, kind="stitch", design_id=design_id)
        photos = {}
        for path in ("img10.jpg", "Fotos/IMG3.jpg", "img2.jpg"):
            file_id = add_file(conn, pattern_id, path, kind="image")
            photos[path] = insert_image(conn, pattern_id=pattern_id, kind="photo", file_id=file_id)

    assert choose_default_cover(conn, pattern_id) == photos["Fotos/IMG3.jpg"]


def test_photos_in_natural_order_ignore_case(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        photos = {}
        for path in ("img10.jpg", "IMG2.jpg"):
            file_id = add_file(conn, pattern_id, path, kind="image")
            photos[path] = insert_image(conn, pattern_id=pattern_id, kind="photo", file_id=file_id)

    assert choose_default_cover(conn, pattern_id) == photos["IMG2.jpg"]


def test_without_photos_the_first_stitch_preview_in_design_order_is_the_cover(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        previews = {}
        for name in ("leaf 10", "leaf 2"):
            design_id = add_design(conn, pattern_id, name)
            previews[name] = insert_image(
                conn, pattern_id=pattern_id, kind="stitch", design_id=design_id
            )

    assert choose_default_cover(conn, pattern_id) == previews["leaf 2"]


def test_without_images_there_is_no_cover(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        add_design(conn, pattern_id)

    assert choose_default_cover(conn, pattern_id) is None


def test_cover_and_update_time_are_stored(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        design_id = add_design(conn, pattern_id)
        image_id = insert_image(conn, pattern_id=pattern_id, kind="stitch", design_id=design_id)
        before = get_pattern(conn, pattern_id)["updated_at"]
        set_cover(conn, pattern_id, image_id)
        touch_pattern(conn, pattern_id)

    pattern = get_pattern(conn, pattern_id)
    assert pattern["cover_image_id"] == image_id
    assert pattern["updated_at"] > before


def test_deleting_a_pattern_removes_its_rows(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        other_id = add_pattern(conn)
        design_id = add_design(conn, pattern_id)
        add_file(conn, pattern_id, "leaf.pes", design_id=design_id)
        insert_image(conn, pattern_id=pattern_id, kind="stitch", design_id=design_id)
        set_pattern_tags(conn, pattern_id, ["Leaves", "Autumn"])
        set_pattern_tags(conn, other_id, ["Autumn"])
        delete_pattern_rows(conn, pattern_id)

    assert get_pattern(conn, pattern_id) is None
    assert list_designs(conn, pattern_id) == []
    assert list_files(conn, pattern_id) == []
    assert list_images(conn, pattern_id) == []
    assert [row[0] for row in conn.execute("SELECT rowid FROM pattern_search")] == [other_id]
    assert [row["name"] for row in conn.execute("SELECT name FROM tags")] == ["Autumn"]


def indexed_pattern(conn, title, created_at):
    pattern_id = add_pattern(conn, title=title)
    conn.execute("UPDATE patterns SET created_at = ? WHERE id = ?", (created_at, pattern_id))
    reindex_pattern(conn, pattern_id)
    return pattern_id


def test_a_search_scans_the_index_once_for_page_and_total(conn):
    with transaction(conn):
        for number in range(5):
            indexed_pattern(conn, f"Fox {number}", f"2026-01-0{number + 1}")
    statements = []
    conn.set_trace_callback(statements.append)

    ids, total = list_pattern_ids(
        conn, sort="newest", limit=2, offset=1, search=build_search_query("fo")
    )

    conn.set_trace_callback(None)
    assert total == 5
    assert len(ids) == 2
    assert sum("FROM pattern_search WHERE" in statement for statement in statements) == 1


def test_equal_titles_and_times_keep_a_stable_order_by_id(conn):
    with transaction(conn):
        ids = [indexed_pattern(conn, "Fox", "2026-01-01") for _ in range(3)]

    def page(sort):
        return list_pattern_ids(conn, sort=sort, limit=10, offset=0)[0]

    assert page("newest") == page("title_desc") == ids[::-1]
    assert page("oldest") == page("title_asc") == ids
