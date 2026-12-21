import re

_DIGIT_RUNS = re.compile(r"(\d+)")


def natural_sort_key(name: str) -> tuple:
    """Case-insensitive order that compares runs of digits by their value."""
    parts = _DIGIT_RUNS.split(name.casefold())
    return tuple(int(part) if index % 2 else part for index, part in enumerate(parts))
