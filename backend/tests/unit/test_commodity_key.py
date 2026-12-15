"""FR-001: one commodity key, whatever spelling the journal used.

Every case below was asserted against one of the three normalisers this
function replaced (colonisation mapping, carrier naming, market export), so a
behaviour any of them guaranteed is still guaranteed here.
"""

from __future__ import annotations

import pytest

from src.models.commodity_key import commodity_key


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # FR-001 acceptance: four spellings of one commodity.
        ("$aluminium_name;", "aluminium"),
        ("$Aluminium_Name;", "aluminium"),
        ("aluminium", "aluminium"),
        (" Aluminium ", "aluminium"),
        # The contribution's CamelCase against the bare form.
        ("$ComputerComponents_name;", "computercomponents"),
        ("computercomponents", "computercomponents"),
        # Carried over from the carrier normaliser's tests.
        ("$Titanium_Name;", "titanium"),
        ("food_name", "food"),
        ("Fruit And Vegetables", "fruitandvegetables"),
        # Carried over from the market export normaliser's tests.
        ("$titanium_name;", "titanium"),
        ("steel_name", "steel"),
        ("gold", "gold"),
        # Carried over from the colonisation mapping's tests.
        ("  Steel ", "steel"),
        ("", ""),
        ("   ", ""),
    ],
)
def test_every_spelling_reaches_one_key(raw: str, expected: str) -> None:
    assert commodity_key(raw) == expected


def test_underscores_inside_a_name_are_kept() -> None:
    """Exobiology samples are told apart by them (measured in Market.json)."""
    assert commodity_key("$s_tissuesample_cells_name;") == "s_tissuesample_cells"
