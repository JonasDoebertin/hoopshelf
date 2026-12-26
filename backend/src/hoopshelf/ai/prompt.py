import base64
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

MAX_FOLDERS = 20
MAX_DESIGNS = 100
MAX_FILE_NAMES = 200
MAX_CATEGORIES = 100
MAX_TAGS = 200
MAX_INSTRUCTION_CHARS = 6_000
MAX_IMAGES = 4

NOTHING = "(none)"

LANGUAGE_NAMES = {"en": "English", "de": "German"}

SYSTEM_PROMPT = """\
You name and sort machine embroidery patterns for a personal library.
Answer with one JSON object and nothing else:
{{"title": string, "category": string, "tags": [string]}}
Rules:
- title: what is embroidered, in 2 to 6 words. For several designs, name what they have in common, \
such as the theme of the set; list them only if they have nothing in common.
- Leave out of the title and the tags: shop names, slogans, the names of sales, series or advent \
calendars, running numbers, dates, file formats, sizes and headings of production worksheets.
- category: use one of the existing categories. Go through them in the given order and take the \
first one that fits. Propose a new one only if none does.
- tags: 3 to 6, lowercase, for the motif, theme, occasion or season. Do not repeat the category. \
Prefer the existing tags when they fit.
- Write the title, a new category and new tags in {language_name}."""


@dataclass(frozen=True)
class PromptCategory:
    name: str
    description: str | None = None


@dataclass(frozen=True)
class PromptDesign:
    name: str
    width_mm: float | None = None
    height_mm: float | None = None
    stitch_count: int | None = None
    color_count: int | None = None


@dataclass(frozen=True)
class SuggestionRequest:
    zip_name: str
    chosen_title: str | None
    """The title, once it is no longer the one guessed from the files, which is often wrong."""
    folder_names: tuple[str, ...]
    designs: tuple[PromptDesign, ...]
    other_file_names: tuple[str, ...]
    instruction_text: str
    categories: tuple[PromptCategory, ...]
    tags: tuple[str, ...]
    images_jpeg: tuple[bytes, ...]
    language: str


def build_messages(request: SuggestionRequest, *, include_images: bool = True) -> list[dict]:
    system = {"role": "system", "content": _system_prompt(request.language)}
    text = _user_text(request)
    if not include_images:
        return [system, {"role": "user", "content": text}]
    parts = [{"type": "text", "text": text}]
    parts.extend(_image_part(image) for image in request.images_jpeg[:MAX_IMAGES])
    return [system, {"role": "user", "content": parts}]


def build_body(extra_params: Mapping[str, object], messages: list[dict]) -> dict:
    return {**extra_params, "messages": messages, "stream": False}


def _system_prompt(language: str) -> str:
    return SYSTEM_PROMPT.format(language_name=LANGUAGE_NAMES.get(language, language))


def _user_text(request: SuggestionRequest) -> str:
    sections = [
        ("ZIP file", request.zip_name),
        *([("Current title", request.chosen_title)] if request.chosen_title else []),
        ("Existing categories", _list(map(_category_text, request.categories[:MAX_CATEGORIES]))),
        ("Existing tags", ", ".join(request.tags[:MAX_TAGS])),
        ("Folders in the ZIP", ", ".join(request.folder_names[:MAX_FOLDERS])),
        ("Designs", _list(map(_design_text, request.designs[:MAX_DESIGNS]))),
        ("Other files", _list(request.other_file_names[:MAX_FILE_NAMES])),
        ("Instructions", request.instruction_text[:MAX_INSTRUCTION_CHARS]),
    ]
    return "\n\n".join(f"{label}:\n{value or NOTHING}" for label, value in sections)


def _list(entries: Iterable[str]) -> str:
    return "\n".join(f"- {entry}" for entry in entries)


def _category_text(category: PromptCategory) -> str:
    return f"{category.name}: {category.description}" if category.description else category.name


def _design_text(design: PromptDesign) -> str:
    facts = []
    if design.width_mm is not None and design.height_mm is not None:
        facts.append(f"{design.width_mm:g} x {design.height_mm:g} mm")
    if design.stitch_count is not None:
        facts.append(f"{design.stitch_count} stitches")
    if design.color_count is not None:
        facts.append(f"{design.color_count} colors")
    return f"{design.name}: {', '.join(facts)}" if facts else design.name


def _image_part(image: bytes) -> dict:
    encoded = base64.b64encode(image).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}
