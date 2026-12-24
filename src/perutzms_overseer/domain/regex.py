from __future__ import annotations

import re


def find_regex_error(pattern: str) -> str | None:
    """Return why `pattern` is not a valid regular expression, or None if it is."""
    try:
        re.compile(pattern)
    except re.error as error:
        return str(error)
    return None
