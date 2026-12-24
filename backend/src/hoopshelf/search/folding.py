import sys
import unicodedata
from bisect import bisect_right
from functools import cache

SOFT_HYPHEN = "\u00ad"
FOLD_CHUNK_LENGTH = 2048
_WALK_LENGTH = 32
_BLOCK_LENGTH = 2048
_BLOCK_SLACK = 256


@cache
def _without_combining_marks() -> dict[int, None]:
    return {
        code_point: None
        for code_point in range(sys.maxunicode + 1)
        if unicodedata.combining(chr(code_point))
    }


def _fold_any(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return decomposed.translate(_without_combining_marks()).casefold()


def _latin1_fold_table() -> tuple[bytes, bytes]:
    """A byte table folding each Latin-1 character whose fold is one Latin-1 character, and the
    bytes of the characters it cannot fold that way (such as `½`)."""
    table = bytearray(range(256))
    unfoldable = bytearray()
    for byte in range(256):
        folded = _fold_any(chr(byte))
        if len(folded) == 1 and ord(folded) < 256:
            table[byte] = ord(folded)
        else:
            unfoldable.append(byte)
    return bytes(table), bytes(unfoldable)


_LATIN1_FOLD_TABLE, _LATIN1_UNFOLDABLE = _latin1_fold_table()


def fold_text(text: str) -> str:
    """NFKD with combining marks removed, casefolded. Folding a text equals folding its parts,
    so a text can be folded in pieces. English and German text takes a byte table fast path."""
    if text.isascii():
        return text.lower()
    try:
        latin1 = text.replace("ß", "ss").encode("latin-1")
    except UnicodeEncodeError:
        return _fold_any(text)
    if len(latin1.translate(None, _LATIN1_UNFOLDABLE)) != len(latin1):
        return _fold_any(text)
    return latin1.translate(_LATIN1_FOLD_TABLE).decode("latin-1")


def normalize_text(text: str) -> str:
    """Ligatures such as `ﬁ` and other compatibility forms become plain letters and soft hyphens
    go, so the index and the query see the same words."""
    return unicodedata.normalize("NFKC", text).replace(SOFT_HYPHEN, "")


def raw_span(raw: str, start: int, end: int) -> tuple[int, int]:
    """Start and end in `raw` of the characters that `normalize_text(raw)` turns into its
    characters `start` to `end`. A character takes its combining marks along, as they compose.
    Blocks before the hit are only measured, so the cost follows the offset in blocks and the
    character by character walk covers the hit alone."""
    raw_pos = normalized_pos = 0
    while raw_pos < len(raw):
        block_end = _block_end(raw, raw_pos)
        block_length = len(normalize_text(raw[raw_pos:block_end]))
        if start < normalized_pos + block_length:
            break
        raw_pos, normalized_pos = block_end, normalized_pos + block_length
    raw_start = raw_end = len(raw)
    cluster_start = raw_pos
    while cluster_start < len(raw):
        cluster_end = cluster_start + 1
        while cluster_end < len(raw) and unicodedata.combining(raw[cluster_end]):
            cluster_end += 1
        next_normalized_end = normalized_pos + len(normalize_text(raw[cluster_start:cluster_end]))
        if raw_start == len(raw) and start < next_normalized_end:
            raw_start = cluster_start
        if end <= next_normalized_end and end > normalized_pos:
            raw_end = cluster_end
            break
        normalized_pos = next_normalized_end
        cluster_start = cluster_end
    return raw_start, raw_end


def _block_end(raw: str, start: int) -> int:
    """The end of a block of about _BLOCK_LENGTH characters, after a whitespace character where
    there is one close by, as nothing composes across it, else before the next combining mark."""
    target = start + _BLOCK_LENGTH
    if target >= len(raw):
        return len(raw)
    for index in range(target, min(target + _BLOCK_SLACK, len(raw))):
        if raw[index].isspace():
            return index + 1
    while target < len(raw) and unicodedata.combining(raw[target]):
        target += 1
    return target


class IncrementalFold:
    """The fold of a text, made chunk by chunk only as far as a search has to read."""

    def __init__(self, text: str):
        self.text = text
        self._chunks: list[str] = []
        self._chunk_starts: list[int] = []
        self._folded_length = 0
        self._found: dict[str, int | None] = {}

    def find(self, term: str) -> int | None:
        """The offset in the folded text of the first occurrence of an already folded term."""
        if term not in self._found:
            self._found[term] = self._find(term)
        return self._found[term]

    def original_span(self, folded_offset: int, folded_length: int) -> tuple[int, int]:
        """Start and end in the text of the characters whose fold holds this folded span."""
        chunk = bisect_right(self._chunk_starts, folded_offset) - 1
        chunk_start = chunk * FOLD_CHUNK_LENGTH
        chunk_end = min(chunk_start + FOLD_CHUNK_LENGTH, len(self.text))
        offset_in_chunk = folded_offset - self._chunk_starts[chunk]
        start, before_start = _original_index(self.text, chunk_start, chunk_end, offset_in_chunk)
        end = start
        remaining = before_start + folded_length
        while remaining > 0:
            remaining -= len(fold_text(self.text[end]))
            end += 1
        return start, end

    def _find(self, term: str) -> int | None:
        carried = ""
        chunk_index = 0
        while (chunk := self._chunk(chunk_index)) is not None:
            window = carried + chunk
            position = window.find(term)
            if position != -1:
                return self._chunk_starts[chunk_index] - len(carried) + position
            carried = window[max(len(window) - len(term) + 1, 0) :]
            chunk_index += 1
        return None

    def _chunk(self, index: int) -> str | None:
        while len(self._chunks) <= index:
            start = len(self._chunks) * FOLD_CHUNK_LENGTH
            if start >= len(self.text):
                return None
            folded = fold_text(self.text[start : start + FOLD_CHUNK_LENGTH])
            self._chunks.append(folded)
            self._chunk_starts.append(self._folded_length)
            self._folded_length += len(folded)
        return self._chunks[index]


def _original_index(text: str, start: int, end: int, folded_offset: int) -> tuple[int, int]:
    """The index of the character in text[start:end] whose fold holds the folded offset, and how
    many folded characters of that character lie before the offset."""
    while end - start > _WALK_LENGTH:
        middle = (start + end) // 2
        folded_length = len(fold_text(text[start:middle]))
        if folded_offset < folded_length:
            end = middle
        else:
            start, folded_offset = middle, folded_offset - folded_length
    for index in range(start, end):
        folded_length = len(fold_text(text[index]))
        if folded_offset < folded_length:
            return index, folded_offset
        folded_offset -= folded_length
    raise ValueError("The folded offset lies outside the text")
