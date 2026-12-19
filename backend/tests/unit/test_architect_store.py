"""The architect a commander recorded for each system.

The game's journal names no architect (checked across 116 journals, December
2026), so the name is typed in by the commander and kept in a small per-user
file. What is asserted: absence reads as no architect; a save survives a
restart and leaves other systems alone; clearing removes the entry; a damaged
file is never written over; a write that fails is reported, not swallowed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.services.architect_store import ArchitectStoreError, SystemArchitectStore
from src.utils import atomic_file


def test_no_file_means_no_architect(tmp_path: Path) -> None:
    store = SystemArchitectStore(tmp_path / "absent.json")

    assert store.get("Sol") is None


def test_a_saved_architect_survives_a_new_store(tmp_path: Path) -> None:
    path = tmp_path / "architects.json"
    SystemArchitectStore(path).set("Sol", "Erratic Spawn")

    assert SystemArchitectStore(path).get("Sol") == "Erratic Spawn"


def test_saving_one_system_leaves_the_others_alone(tmp_path: Path) -> None:
    store = SystemArchitectStore(tmp_path / "architects.json")
    store.set("Sol", "Erratic Spawn")
    store.set("Achenar", "MidnightWraith")

    assert store.get("Sol") == "Erratic Spawn"
    assert store.get("Achenar") == "MidnightWraith"


def test_clearing_removes_the_entry(tmp_path: Path) -> None:
    path = tmp_path / "architects.json"
    store = SystemArchitectStore(path)
    store.set("Sol", "Erratic Spawn")

    store.set("Sol", None)

    assert store.get("Sol") is None
    assert "Sol" not in json.loads(path.read_text(encoding="utf-8"))["architects"]


@pytest.mark.parametrize(
    "content",
    ["{not json", "[1, 2]", '{"architects": ["Sol"]}', '{"architects": {"Sol": 7}}'],
)
def test_a_damaged_file_reads_as_none(tmp_path: Path, content: str) -> None:
    path = tmp_path / "architects.json"
    path.write_text(content, encoding="utf-8")

    assert SystemArchitectStore(path).get("Sol") is None


def test_a_damaged_file_is_never_saved_over(tmp_path: Path) -> None:
    """Writing over it would throw away every other system's architect."""
    path = tmp_path / "architects.json"
    path.write_text("{not json", encoding="utf-8")

    with pytest.raises(ArchitectStoreError) as raised:
        SystemArchitectStore(path).set("Sol", "Erratic Spawn")

    assert str(path) in str(raised.value)
    assert path.read_text(encoding="utf-8") == "{not json"


def test_a_failed_write_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "architects.json"

    def refusing_replace(source, target) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr(atomic_file.os, "replace", refusing_replace)

    with pytest.raises(ArchitectStoreError) as raised:
        SystemArchitectStore(path).set("Sol", "Erratic Spawn")

    assert str(path) in str(raised.value)
