from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Assessment:
    missing_formats: tuple[str, ...]
    duplicate_formats: tuple[str, ...]
    likely_match: int | None

    @property
    def needs_look(self) -> bool:
        return bool(self.missing_formats or self.duplicate_formats)


def assess_designs(designs: Mapping[int, tuple[str, Sequence[str]]]) -> dict[int, Assessment]:
    expected = _expected_formats(designs)
    missing = {
        design_id: tuple(sorted(expected - set(formats)))
        for design_id, (_, formats) in designs.items()
    }
    duplicates = {
        design_id: tuple(sorted(f for f, count in Counter(formats).items() if count > 1))
        for design_id, (_, formats) in designs.items()
    }
    flagged = {design_id for design_id in designs if missing[design_id] or duplicates[design_id]}
    return {
        design_id: Assessment(
            missing_formats=missing[design_id],
            duplicate_formats=duplicates[design_id],
            likely_match=_likely_match(design_id, designs, missing, flagged),
        )
        for design_id in designs
    }


def _expected_formats(designs: Mapping[int, tuple[str, Sequence[str]]]) -> set[str]:
    holders = Counter(f for _, formats in designs.values() for f in set(formats))
    return {f for f, count in holders.items() if count * 2 > len(designs)}


def _likely_match(
    design_id: int,
    designs: Mapping[int, tuple[str, Sequence[str]]],
    missing: Mapping[int, tuple[str, ...]],
    flagged: set[int],
) -> int | None:
    if design_id not in flagged:
        return None
    name, formats = designs[design_id]
    own_formats = set(formats)
    candidates = [
        fuller_id
        for fuller_id in flagged - {design_id}
        if own_formats == set(missing[fuller_id])
        and len(set(designs[fuller_id][1])) > len(own_formats)
    ]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda other_id: (-_shared_ending_length(name, designs[other_id][0]), other_id),
    )


def _shared_ending_length(first: str, second: str) -> int:
    length = 0
    for a, b in zip(reversed(first.casefold()), reversed(second.casefold()), strict=False):
        if a != b:
            break
        length += 1
    return length
