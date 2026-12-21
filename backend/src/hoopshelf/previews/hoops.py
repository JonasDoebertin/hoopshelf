HOOP_SIZES_MM = ((100, 100), (130, 180), (160, 260), (200, 300), (260, 400))
HOOP_LABELS = tuple(f"{width // 10}x{height // 10}" for width, height in HOOP_SIZES_MM)


def hoop_for(width_mm: float, height_mm: float) -> str | None:
    """The smallest hoop the design fits in, in either orientation, written like "13x18"."""
    for label, (hoop_width, hoop_height) in zip(HOOP_LABELS, HOOP_SIZES_MM, strict=True):
        if _fits(width_mm, height_mm, hoop_width, hoop_height) or _fits(
            width_mm, height_mm, hoop_height, hoop_width
        ):
            return label
    return None


def _fits(width: float, height: float, hoop_width: int, hoop_height: int) -> bool:
    return width <= hoop_width and height <= hoop_height
