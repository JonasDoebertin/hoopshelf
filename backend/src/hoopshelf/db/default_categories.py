"""The categories a new library starts with.

They say how a design is stitched and what comes out of it; the theme stays with the tags.
A pattern has one category, so their order decides when several fit: the first one wins.
"""

from collections.abc import Mapping
from dataclasses import dataclass

FALLBACK_LANGUAGE = "en"


@dataclass(frozen=True)
class DefaultCategory:
    key: str
    names: Mapping[str, str]
    description: str
    """What belongs there, for the AI service."""

    def name_in(self, language: str) -> str:
        return self.names.get(language, self.names[FALLBACK_LANGUAGE])


DEFAULT_CATEGORIES = {
    category.key: category
    for category in (
        DefaultCategory(
            "in_the_hoop",
            {"en": "In the hoop (ITH)", "de": "ITH"},
            "the result is a finished item made in the hoop, such as a pouch, key fob, ornament"
            " or mug rug",
        ),
        DefaultCategory(
            "fonts",
            {"en": "Fonts", "de": "Schriften"},
            "alphabets, numbers and monograms to write with; a single word or slogan does not"
            " belong here",
        ),
        DefaultCategory(
            "freestanding_lace",
            {"en": "Freestanding lace", "de": "Freistehende Spitze"},
            "stitched on water-soluble stabilizer, holds together without fabric",
        ),
        DefaultCategory(
            "special_techniques",
            {"en": "Special techniques", "de": "Spezialtechnik"},
            "needs a special technique or material: cross stitch, 3D puff, Mylar, organza, cutwork",
        ),
        DefaultCategory(
            "applique",
            {"en": "Appliqué", "de": "Applikation"},
            "fabric is laid on and stitched down",
        ),
        DefaultCategory(
            "patterns_and_frames",
            {"en": "Patterns & frames", "de": "Muster & Rahmen"},
            "repeating or quilting patterns, borders and decorative frames",
        ),
        DefaultCategory(
            "line_art",
            {"en": "Line art", "de": "Line Art"},
            "made of outlines and loose lines only, without filled areas",
        ),
        DefaultCategory(
            "filled",
            {"en": "Filled designs", "de": "Vollstick"},
            "motifs with filled areas, and everything that fits nowhere else",
        ),
    )
}
