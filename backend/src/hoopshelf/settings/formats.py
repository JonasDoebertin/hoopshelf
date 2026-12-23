from collections.abc import Iterable

PREFERRED_FORMAT_CHOICES: tuple[tuple[str, str], ...] = (
    ("EXP", "Melco, Bernina"),
    ("PES", "Brother, Babylock"),
    ("JEF", "Janome"),
    ("DST", "Tajima"),
    ("VP3", "Pfaff, Husqvarna"),
    ("HUS", "Husqvarna Viking"),
    ("XXX", "Singer"),
    ("VIP", "Pfaff"),
)


def sort_formats(formats: Iterable[str], preferred: str) -> list[str]:
    tile_order = {code: position for position, (code, _) in enumerate(PREFERRED_FORMAT_CHOICES)}
    return sorted(
        set(formats),
        key=lambda code: (code != preferred, tile_order.get(code, len(tile_order)), code),
    )
