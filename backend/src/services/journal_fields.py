"""Field rules shared by more than one journal event parser.

One home for a rule that several events need, so the parsers cannot drift
apart on it.
"""

from __future__ import annotations

from typing import Any

# The journal writes some names as untranslated keys such as
# "$EXT_PANEL_ColonisationShip; Iguchi Territory". A key always starts here.
_LOCALISATION_KEY_PREFIX = "$"


def station_name(data: dict[str, Any]) -> Any:
    """The station name a commander would recognise.

    A `StationName` that is a localisation key is swapped for its
    `StationName_Localised`. Any other name is kept exactly as written, even
    beside a localised one: a fleet carrier's StationName is its callsign,
    which the carrier matching compares against. A key with no localised
    name is kept, since a key still beats no name at all.
    """
    raw = data.get("StationName")
    if isinstance(raw, str) and raw.startswith(_LOCALISATION_KEY_PREFIX):
        return data.get("StationName_Localised") or raw
    return raw


__all__ = ["station_name"]
