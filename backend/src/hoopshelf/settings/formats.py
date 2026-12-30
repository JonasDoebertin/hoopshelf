from collections.abc import Iterable

PREFERRED_FORMATS = ("EXP", "PES", "JEF", "DST", "VP3", "HUS", "XXX", "VIP", "SEW", "PEC", "SHV")
"""The choices in the settings; the app names the machines that read each of them."""


def sort_formats(formats: Iterable[str], preferred: str) -> list[str]:
    tile_order = {code: position for position, code in enumerate(PREFERRED_FORMATS)}
    return sorted(
        set(formats),
        key=lambda code: (code != preferred, tile_order.get(code, len(tile_order)), code),
    )
