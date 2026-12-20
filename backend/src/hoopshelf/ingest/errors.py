import re

_MAX_NAME_CHARACTERS = 200
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def display_name(name: str) -> str:
    """Make an untrusted archive path safe to report: no control characters, bounded length."""
    return _CONTROL_CHARACTERS.sub("_", name)[:_MAX_NAME_CHARACTERS]


class IngestError(Exception):
    def __init__(self, code: str, params: dict | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.params = _with_display_name(params or {})


def _with_display_name(params: dict) -> dict:
    if "name" not in params:
        return params
    return {**params, "name": display_name(params["name"])}
