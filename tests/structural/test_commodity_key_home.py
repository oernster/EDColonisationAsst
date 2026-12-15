"""FR-001: the commodity key has one home, `models/commodity_key.py`.

Three normalisers once lived in three layers and disagreed about underscores,
so colonisation data and carrier data could fail to join on the same
commodity (REQUIREMENTS.md M-8). Every normaliser strips the journal's
`_name` suffix; that literal is therefore the fingerprint of a second copy.
This test fails on any string constant equal to it, in any case, anywhere in
the backend outside the home. Docstrings and comments quoting a full journal
token such as `$Titanium_name;` are not equal to it and are not reported.
"""

from __future__ import annotations

import ast
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_SRC = _ROOT / "backend" / "src"
_HOME = Path("models") / "commodity_key.py"
_FINGERPRINT = "_name"


def _copies(src_root: Path) -> list[str]:
    """Every place outside the home that spells the suffix as a constant."""
    found = []
    for path in sorted(src_root.rglob("*.py")):
        if "__pycache__" in path.parts or path.relative_to(src_root) == _HOME:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and node.value.lower() == _FINGERPRINT
            ):
                found.append(f"{path.relative_to(src_root).as_posix()}:{node.lineno}")
    return found


def test_the_commodity_key_is_derived_in_one_place() -> None:
    copies = _copies(_BACKEND_SRC)
    assert not copies, (
        "A second commodity normaliser; use models.commodity_key instead:\n"
        + "\n".join(copies)
    )


def test_a_planted_second_normaliser_is_caught(tmp_path: Path) -> None:
    (tmp_path / "services").mkdir()
    (tmp_path / "services" / "plant.py").write_text(
        "def key(name):\n    return name.lower().removesuffix('_Name')\n",
        encoding="utf-8",
    )

    assert _copies(tmp_path) == ["services/plant.py:2"]


def test_the_home_itself_is_not_reported(tmp_path: Path) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "commodity_key.py").write_text(
        "_NAME_SUFFIX = '_name'\n", encoding="utf-8"
    )

    assert _copies(tmp_path) == []
