from uuid import uuid4

from hoopshelf.db.patterns import insert_design, insert_file, insert_pattern


def add_pattern(conn, *, title: str = "Fox", zip_sha256: str | None = None) -> int:
    return insert_pattern(
        conn,
        title=title,
        folder_name=f"{title} {uuid4().hex}",
        zip_name="fox.zip",
        zip_size_bytes=100,
        zip_sha256=zip_sha256 or uuid4().hex,
        title_suggestion=title,
        title_suggestion_source="zip_name",
        title_suggestion_detail="fox.zip",
    )


def add_design(conn, pattern_id: int, name: str = "Fox", *, comment: str = "") -> int:
    design_id = insert_design(conn, pattern_id=pattern_id, name=name)
    if comment:
        conn.execute("UPDATE designs SET comment = ? WHERE id = ?", (comment, design_id))
    return design_id


def add_file(
    conn,
    pattern_id: int,
    stored_path: str,
    *,
    kind: str = "embroidery",
    design_id: int | None = None,
    sha256: str | None = None,
    extracted_text: str | None = None,
) -> int:
    name = stored_path.rsplit("/", 1)[-1]
    return insert_file(
        conn,
        pattern_id=pattern_id,
        design_id=design_id,
        kind=kind,
        file_format=name.rsplit(".", 1)[-1].upper() if kind == "embroidery" else None,
        name=name,
        original_path=stored_path,
        stored_path=stored_path,
        size_bytes=10,
        sha256=sha256 or uuid4().hex,
        extracted_text=extracted_text,
    )
