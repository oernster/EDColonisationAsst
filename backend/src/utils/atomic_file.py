"""Writing a file so an interruption never leaves half of it behind.

The text goes to a sibling file first, which then replaces the target in one
step. A crash or a full disk part way through leaves the old file whole; the
partial sibling is removed whatever happens. One home for the rule, shared by
the settings save and the recorded architects.
"""

from __future__ import annotations

import os
from pathlib import Path

_PARTIAL_SUFFIX = ".partial"


def write_text_atomically(path: Path, text: str) -> None:
    """Write `text` to `path` as UTF-8, creating its directory; raise OSError."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + _PARTIAL_SUFFIX)
    try:
        partial.write_text(text, encoding="utf-8")
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)


__all__ = ["write_text_atomically"]
