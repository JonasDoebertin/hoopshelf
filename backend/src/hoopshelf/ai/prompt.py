import base64
from collections.abc import Mapping
from dataclasses import dataclass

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
- title: short and descriptive, no file extensions, no shop or order numbers.
- category: use one of the existing categories when one fits, otherwise propose a new one.
- tags: at most 6, lowercase. Prefer the existing tags when they fit.
- Write the title, a new category and new tags in {language_name}."""


@dataclass(frozen=True)
class SuggestionRequest:
    zip_name: str
    current_title: str
    file_names: tuple[str, ...]
    instruction_text: str
    categories: tuple[str, ...]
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
        ("Current title", request.current_title),
        ("Existing categories", ", ".join(request.categories[:MAX_CATEGORIES])),
        ("Existing tags", ", ".join(request.tags[:MAX_TAGS])),
        ("Files", "\n".join(request.file_names[:MAX_FILE_NAMES])),
        ("Instructions", request.instruction_text[:MAX_INSTRUCTION_CHARS]),
    ]
    return "\n\n".join(f"{label}:\n{value or NOTHING}" for label, value in sections)


def _image_part(image: bytes) -> dict:
    encoded = base64.b64encode(image).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}
