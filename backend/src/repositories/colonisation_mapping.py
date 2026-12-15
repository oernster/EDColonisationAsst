"""Translation between what SQLite stores and what the domain models expect.

`row_to_site` turns a stored row back into a `ConstructionSite`, rebuilding
the commodities that were flattened into a JSON column. It touches no
connection, so it takes part in no transaction.

The key a contribution uses to find the row a depot snapshot created is
`models.commodity_key`, shared with the carrier views.
"""

from __future__ import annotations

from datetime import datetime
import json
import sqlite3

from ..models.colonisation import Commodity, ConstructionSite


def row_to_site(row: sqlite3.Row | None) -> ConstructionSite | None:
    """Rebuild a ConstructionSite from a stored row; None for no row."""
    if not row:
        return None

    commodities = [Commodity(**c) for c in json.loads(row["commodities"])]
    return ConstructionSite(
        market_id=row["market_id"],
        station_name=row["station_name"],
        station_type=row["station_type"],
        system_name=row["system_name"],
        system_address=row["system_address"],
        construction_progress=row["construction_progress"],
        construction_complete=row["construction_complete"],
        construction_failed=row["construction_failed"],
        commodities=commodities,
        last_updated=datetime.fromisoformat(row["last_updated"]),
    )


__all__ = ["row_to_site"]
