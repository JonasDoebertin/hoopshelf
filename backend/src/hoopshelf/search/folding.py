import unicodedata

SOFT_HYPHEN = "\u00ad"


def fold_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def normalize_text(text: str) -> str:
    """Ligatures such as `ﬁ` and other compatibility forms become plain letters and soft hyphens
    go, so the index and the query see the same words."""
    return unicodedata.normalize("NFKC", text).replace(SOFT_HYPHEN, "")
