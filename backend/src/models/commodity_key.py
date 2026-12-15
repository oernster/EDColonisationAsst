"""The one home for turning a commodity name into the key everything joins on.

Elite Dangerous spells one commodity several ways depending on the event:
`$aluminium_name;` in a depot snapshot, `$ComputerComponents_name;` in a
contribution, a bare `tritium` in a market transaction and `Fruit And
Vegetables` in some carrier payloads. Colonisation data and carrier data are
joined on the result of this function, so it must exist exactly once; three
copies of it once drifted apart (REQUIREMENTS.md M-8, FR-001).

It lives in `models` because both `repositories` and `services` need it and
`models` is the one layer both may import.
"""

from __future__ import annotations

# Characters the journal wraps an internal name in: "$steel_name;".
_WRAPPER_CHARACTERS = "$;"

# The suffix the journal appends to an internal name.
_NAME_SUFFIX = "_name"

_SPACE = " "


def commodity_key(raw_name: str) -> str:
    """The canonical key for a commodity name; empty for an empty name.

    Lower-cased, the `$...;` wrapper and the `_name` suffix removed, spaces
    removed. Underscores inside the name are kept: no colonisation, carrier or
    trade commodity name carries one (measured over 114 journal files), while
    the exobiology samples in Market.json do and stay distinct by them.
    """
    key = raw_name.strip().lower().strip(_WRAPPER_CHARACTERS)
    return key.removesuffix(_NAME_SUFFIX).replace(_SPACE, "")


__all__ = ["commodity_key"]
