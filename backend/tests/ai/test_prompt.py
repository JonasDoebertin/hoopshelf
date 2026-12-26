import base64

from hoopshelf.ai.prompt import (
    MAX_CATEGORIES,
    MAX_DESIGNS,
    MAX_FILE_NAMES,
    MAX_FOLDERS,
    MAX_IMAGES,
    MAX_INSTRUCTION_CHARS,
    MAX_TAGS,
    PromptCategory,
    PromptDesign,
    SuggestionRequest,
    build_body,
    build_messages,
)


def make_request(**overrides) -> SuggestionRequest:
    fields = {
        "zip_name": "rose-set.zip",
        "chosen_title": "Rose set",
        "folder_names": ("Rose-Set",),
        "designs": (PromptDesign("rose", 98.0, 80.5, 12_000, 5), PromptDesign("bud")),
        "other_file_names": ("rose.pdf", "license.txt"),
        "instruction_text": "Use stabilizer.",
        "categories": (PromptCategory("Flowers"), PromptCategory("Line art", "outlines only")),
        "tags": ("rose", "floral"),
        "images_jpeg": (b"\xff\xd8one",),
        "language": "en",
    }
    return SuggestionRequest(**{**fields, **overrides})


def user_text(messages: list[dict]) -> str:
    content = messages[1]["content"]
    return content if isinstance(content, str) else content[0]["text"]


def test_file_folder_and_design_names_are_cut_to_their_limits():
    files = tuple(f"file-{index:03d}.txt" for index in range(500))
    folders = tuple(f"folder-{index:03d}" for index in range(500))
    designs = tuple(PromptDesign(f"design-{index:03d}") for index in range(500))

    text = user_text(
        build_messages(make_request(other_file_names=files, folder_names=folders, designs=designs))
    )

    assert f"file-{MAX_FILE_NAMES - 1:03d}.txt" in text
    assert f"file-{MAX_FILE_NAMES:03d}.txt" not in text
    assert f"folder-{MAX_FOLDERS - 1:03d}" in text
    assert f"folder-{MAX_FOLDERS:03d}" not in text
    assert f"design-{MAX_DESIGNS - 1:03d}" in text
    assert f"design-{MAX_DESIGNS:03d}" not in text


def test_categories_and_tags_are_cut_to_their_limits():
    assert (MAX_CATEGORIES, MAX_TAGS) == (100, 200)
    categories = tuple(PromptCategory(f"category-{index:03d}") for index in range(150))
    tags = tuple(f"tag-{index:03d}" for index in range(300))

    text = user_text(build_messages(make_request(categories=categories, tags=tags)))

    assert f"category-{MAX_CATEGORIES - 1:03d}" in text
    assert f"category-{MAX_CATEGORIES:03d}" not in text
    assert f"tag-{MAX_TAGS - 1:03d}" in text
    assert f"tag-{MAX_TAGS:03d}" not in text


def test_instruction_text_is_cut_to_the_limit():
    text = user_text(build_messages(make_request(instruction_text="x" * 10_000)))

    assert "x" * MAX_INSTRUCTION_CHARS in text
    assert "x" * (MAX_INSTRUCTION_CHARS + 1) not in text


def test_images_are_cut_to_the_limit_and_encoded_as_data_urls():
    images = tuple(bytes([index]) * 3 for index in range(6))

    content = build_messages(make_request(images_jpeg=images))[1]["content"]

    parts = content[1:]
    assert len(parts) == MAX_IMAGES
    assert all(part["type"] == "image_url" for part in parts)
    expected = "data:image/jpeg;base64," + base64.b64encode(images[0]).decode()
    assert parts[0]["image_url"]["url"] == expected
    assert content[0]["type"] == "text"


def test_without_images_the_content_is_a_string():
    messages = build_messages(make_request(), include_images=False)

    assert isinstance(messages[1]["content"], str)


def test_user_message_labels_come_in_order():
    text = user_text(build_messages(make_request()))
    labels = [
        "ZIP file",
        "Current title",
        "Existing categories",
        "Existing tags",
        "Folders in the ZIP",
        "Designs",
        "Other files",
        "Instructions",
    ]

    positions = [text.index(f"{label}:") for label in labels]

    assert positions == sorted(positions)
    assert "- rose.pdf\n- license.txt" in text


def test_categories_carry_their_description():
    text = user_text(build_messages(make_request()))

    assert "- Flowers\n- Line art: outlines only" in text


def test_designs_carry_the_measurements_they_have():
    text = user_text(build_messages(make_request()))

    assert "- rose: 98 x 80.5 mm, 12000 stitches, 5 colors\n- bud\n" in text


def test_empty_sections_keep_their_label():
    request = make_request(
        categories=(),
        tags=(),
        folder_names=(),
        designs=(),
        other_file_names=(),
        instruction_text="",
    )

    text = user_text(build_messages(request))

    assert text.count("(none)") == 6
    assert "Instructions:" in text


def test_a_title_nobody_chose_is_left_out():
    text = user_text(build_messages(make_request(chosen_title=None)))

    assert "Current title" not in text


def test_language_name_is_written_into_the_system_message():
    german = build_messages(make_request(language="de"))[0]["content"]
    english = build_messages(make_request(language="en"))[0]["content"]
    other = build_messages(make_request(language="fr"))[0]["content"]

    assert "in German." in german
    assert "in English." in english
    assert "in fr." in other


def test_system_message_asks_for_one_json_object():
    system = build_messages(make_request())[0]

    assert system["role"] == "system"
    assert '{"title": string, "category": string, "tags": [string]}' in system["content"]


def test_body_keeps_extra_parameters_but_forces_messages_and_no_streaming():
    messages = [{"role": "user", "content": "hi"}]
    extra = {"model": "m", "messages": [], "stream": True, "reasoning_effort": "none"}

    body = build_body(extra, messages)

    assert body == {
        "model": "m",
        "reasoning_effort": "none",
        "messages": messages,
        "stream": False,
    }
    assert extra["stream"] is True
