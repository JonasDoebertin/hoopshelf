"""The categories a new library starts with.

They say how a design is stitched and what comes out of it; the theme stays with the tags.
"""

from collections.abc import Mapping
from dataclasses import dataclass

FALLBACK_LANGUAGE = "en"


@dataclass(frozen=True)
class DefaultCategory:
    key: str
    names: Mapping[str, str]

    def name_in(self, language: str) -> str:
        return self.names.get(language, self.names[FALLBACK_LANGUAGE])


DEFAULT_CATEGORIES = {
    category.key: category
    for category in (
        DefaultCategory("filled", {"en": "Filled designs", "de": "Vollstick"}),
        DefaultCategory("line_art", {"en": "Line art", "de": "Line Art"}),
        DefaultCategory("applique", {"en": "Appliqué", "de": "Applikation"}),
        DefaultCategory("in_the_hoop", {"en": "In the hoop (ITH)", "de": "ITH"}),
        DefaultCategory(
            "freestanding_lace", {"en": "Freestanding lace", "de": "Freistehende Spitze"}
        ),
        DefaultCategory("fonts", {"en": "Fonts", "de": "Schriften"}),
        DefaultCategory(
            "patterns_and_frames", {"en": "Patterns & frames", "de": "Muster & Rahmen"}
        ),
        DefaultCategory("special_techniques", {"en": "Special techniques", "de": "Spezialtechnik"}),
    )
}
