"""The architect a commander has recorded for each system.

The journal names no system architect: across 116 journals, no location event
carries one and no claim event was written (measured December 2026). In a
multi-commander setup the commander hauling is often not the one who claimed
the system, so the name is typed in once per system and kept here.

Kept in its own per-user file, never in the colonisation database. That
database is derived data, deleted and rebuilt from the journals whenever its
schema version changes; a name the commander typed cannot be rebuilt from
anything, so it would be lost.

Unlike the remembered update skip, a failure here is the commander's own words
going missing, so a write that fails raises `ArchitectStoreError` for the
caller to report. A file that exists but cannot be read is never written over:
doing so would throw away every other system's architect.

British spelling is used in comments. No em dashes appear anywhere.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..utils.atomic_file import write_text_atomically
from ..utils.logger import get_logger
from ..utils.user_data import user_state_file

logger = get_logger(__name__)

ARCHITECTS_FILENAME = "system-architects.json"
_ARCHITECTS_KEY = "architects"


class ArchitectStoreError(Exception):
    """The record could not be read for a save or could not be written."""


class _Unreadable(Exception):
    """The file exists yet holds nothing this module wrote."""


def resolve_architects_file() -> Path:
    """Return where the architects are recorded; see `user_state_file`."""
    return user_state_file(ARCHITECTS_FILENAME)


class SystemArchitectStore:
    """Reads and writes the system-to-architect record held in one file."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def _read(self) -> dict[str, str]:
        """Return the record; empty when no file exists yet.

        Raises `_Unreadable` for a file that is there but damaged; `OSError`
        for one that is there but cannot be opened.
        """
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        try:
            raw = json.loads(text)
        except ValueError as exc:
            raise _Unreadable from exc
        architects = raw.get(_ARCHITECTS_KEY) if isinstance(raw, dict) else None
        if not isinstance(architects, dict) or not all(
            isinstance(name, str) for name in architects.values()
        ):
            raise _Unreadable
        return architects

    def get(self, system_name: str) -> str | None:
        """The architect recorded for `system_name`; None when there is none.

        A damaged or unopenable file reads as no architect, logged, so the
        system view still opens; the save path is where it gets reported.
        """
        try:
            return self._read().get(system_name)
        except (_Unreadable, OSError):
            logger.warning("Recorded architects could not be read: %s", self._path)
            return None

    def set(self, system_name: str, architect: str | None) -> None:
        """Record `architect` for `system_name`; None clears it.

        Raises `ArchitectStoreError`, naming the file, when the existing
        record cannot be read or the new one cannot be written.
        """
        try:
            architects = self._read()
        except (_Unreadable, OSError) as exc:
            raise ArchitectStoreError(
                f"The recorded architects in {self._path} could not be read, so "
                "nothing was saved over them. Move that file aside to start afresh."
            ) from exc

        if architect is None:
            architects.pop(system_name, None)
        else:
            architects[system_name] = architect

        try:
            write_text_atomically(
                self._path, json.dumps({_ARCHITECTS_KEY: architects}, indent=2)
            )
        except OSError as exc:
            raise ArchitectStoreError(
                f"The architect could not be saved to {self._path}: {exc}"
            ) from exc


__all__ = [
    "ARCHITECTS_FILENAME",
    "ArchitectStoreError",
    "SystemArchitectStore",
    "resolve_architects_file",
]
