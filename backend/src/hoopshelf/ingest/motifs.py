"""Which designs show the same picture in several sizes, judged by their names.

A size written out ("10x10", "18cm") is always left out of the name. A bare number ("_100") or a
word ("klein", "XL") can just as well belong to the motif, so it only counts as a size when the
designs that share the rest of the name agree: the numbers have to fit the measured sizes, and
there have to be at least two different ones.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from hoopshelf.ingest.titles import clean_design_name

SMALLEST_SIZE_IN_HOOP = 0.7
LARGEST_SIZE_IN_HOOP = 1.05
MM_PER_CM = 10

_NUMBER = r"\d+(?:[.,]\d+)?"
_UNIT = r"(?:\s*(?:mm|cm|inch|inches|zoll)|in|\")"
_WRITTEN_SIZE = re.compile(
    rf"[\W_]*(?<![\d.,])(?:{_NUMBER}\s*[x×]\s*{_NUMBER}{_UNIT}?|{_NUMBER}{_UNIT})"
    r"(?![^\W_])[)\]]*",
    re.IGNORECASE,
)
_LAST_NUMBER = re.compile(r"^(?P<rest>.*?)[\W_]*(?<!\d)(?P<size>\d{1,3})[\W_]*$")
_LAST_WORD = re.compile(r"^(?P<rest>.*?)[\W_]+(?P<size>[^\W\d_]+)[\W_]*$")
_LETTER_SIZES = frozenset({"s", "m", "l"})
_WORD_SIZES = _LETTER_SIZES | {
    *("xs", "xl", "xxl", "xxxl", "mini", "maxi"),
    *("klein", "mittel", "gross", "groß", "small", "medium", "large", "big"),
}
_EDGE_SEPARATORS = re.compile(r"^[\s_\-+.,]+|[\s_\-+.,]+$")
_SEPARATORS = re.compile(r"[\W_]+")


@dataclass(frozen=True)
class SizedDesign:
    id: int
    name: str
    width_mm: float | None
    height_mm: float | None


@dataclass(frozen=True)
class Motif:
    title: str
    """Empty when the names of the designs hold nothing but sizes."""
    design_ids: tuple[int, ...]


def find_motifs(designs: Sequence[SizedDesign]) -> list[Motif]:
    """Every design in exactly one motif, in the order of the first design of each."""
    names = {design.id: _without_written_size(design.name) for design in designs}
    names |= _without_shared_sizes(designs, names, _LAST_NUMBER, _numbers_fit_sizes)
    names |= _without_shared_sizes(designs, names, _LAST_WORD, _words_are_sizes)
    members: dict[str, list[SizedDesign]] = defaultdict(list)
    for design in designs:
        members[_key(names[design.id])].append(design)
    return [
        Motif(
            title=clean_design_name(names[group[0].id]) if key else "",
            design_ids=tuple(design.id for design in group),
        )
        for key, group in members.items()
    ]


def _without_written_size(name: str) -> str:
    composed = unicodedata.normalize("NFC", name)
    return _EDGE_SEPARATORS.sub("", _WRITTEN_SIZE.sub("", composed))


@dataclass(frozen=True)
class _Ending:
    design: SizedDesign
    rest: str
    size: str


def _without_shared_sizes(
    designs: Sequence[SizedDesign],
    names: dict[int, str],
    ending: re.Pattern[str],
    are_sizes: Callable[[Sequence[_Ending]], bool],
) -> dict[int, str]:
    """The shorter names of the designs whose endings turn out to be sizes of one motif."""
    keys = {_key(name) for name in names.values()}
    groups: dict[str, list[_Ending]] = defaultdict(list)
    for design in designs:
        match = ending.match(names[design.id])
        if match and _key(match["rest"]):
            groups[_key(match["rest"])].append(
                _Ending(design, match["rest"], match["size"].casefold())
            )
    return {
        found.design.id: found.rest
        for key, group in groups.items()
        if len({found.size for found in group}) + (key in keys) > 1 and are_sizes(group)
        for found in group
    }


def _numbers_fit_sizes(group: Sequence[_Ending]) -> bool:
    """Whether each number names the hoop its design fills, and larger numbers larger designs."""
    if any(found.design.width_mm is None or found.design.height_mm is None for found in group):
        return False
    by_number = sorted(group, key=lambda found: (int(found.size), _longest_side(found.design)))
    lengths = [_longest_side(found.design) for found in by_number]
    return lengths == sorted(set(lengths)) and any(
        all(_fills_hoop(found.design, int(found.size) * unit) for found in group)
        for unit in (1, MM_PER_CM)
    )


def _longest_side(design: SizedDesign) -> float:
    return max(design.width_mm, design.height_mm)


def _fills_hoop(design: SizedDesign, hoop_mm: int) -> bool:
    return any(
        SMALLEST_SIZE_IN_HOOP * hoop_mm <= side <= LARGEST_SIZE_IN_HOOP * hoop_mm
        for side in (design.width_mm, design.height_mm)
    )


def _words_are_sizes(group: Sequence[_Ending]) -> bool:
    """An alphabet has an S, an M and an L too, so any other single letter speaks against sizes."""
    if any(len(found.size) == 1 and found.size not in _LETTER_SIZES for found in group):
        return False
    return all(found.size in _WORD_SIZES for found in group)


def _key(name: str) -> str:
    return " ".join(part for part in _SEPARATORS.split(name.casefold()) if part)
