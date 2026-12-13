"""Depot snapshots that omit StarSystem resolve to the tracked system.

Current journals write `ColonisationConstructionDepot` with no StarSystem and
no StationName. The site then has to take its system from where the
commander is. These tests drive the real JournalParser and SystemTracker, so
a placeholder the parser substitutes cannot hide the tracker fallback the way
a hand-built event with an empty name does (GitHub issue 3: every site filed
under one "Unknown System").
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from src.models.colonisation import ConstructionSite
from src.services.journal_parser import JournalParser
from src.services.system_tracker import SystemTracker
from tests.unit._test_coverage_journal_ingestion_support import (
    FakeRepository,
    make_handler,
)

_PLACEHOLDER_SYSTEM = "Unknown System"
_PLACEHOLDER_STATION = "Unknown Station"


def _line(**fields: Any) -> str:
    return json.dumps({"timestamp": "2026-10-10T10:00:00Z", **fields})


def _location(system: str, address: int) -> str:
    return _line(
        event="Location", StarSystem=system, SystemAddress=address, Docked=False
    )


def _depot(market_id: int) -> str:
    """A current-format depot snapshot: no StarSystem, no StationName."""
    return _line(
        event="ColonisationConstructionDepot",
        MarketID=market_id,
        ConstructionProgress=0.1,
        ResourcesRequired=[
            {"Name": "$steel_name;", "RequiredAmount": 10, "ProvidedAmount": 1}
        ],
    )


async def _ingest(lines: list[str], repo: FakeRepository) -> None:
    parser = JournalParser()
    handler = make_handler(
        asyncio.get_running_loop(),
        parser=parser,
        tracker=SystemTracker(),
        repo=repo,
    )
    for line in lines:
        event = parser.parse_line(line)
        assert event is not None
        await handler._route_event(event, set(), set())


async def test_nameless_depots_land_in_the_system_they_were_seen_in() -> None:
    """Two sites in two systems stay apart rather than merging."""
    repo = FakeRepository()

    await _ingest(
        [_location("Alpha", 1), _depot(11), _location("Beta", 2), _depot(22)],
        repo,
    )

    assert repo.sites[11].system_name == "Alpha"
    assert repo.sites[22].system_name == "Beta"


async def test_stored_placeholder_is_replaced_by_the_tracked_system() -> None:
    """A site saved as Unknown System by an earlier build is put right.

    Databases written before the fix hold the placeholder; the next snapshot
    of that site must replace it rather than keep it as a known value.
    """
    repo = FakeRepository()
    repo.sites[33] = ConstructionSite(
        market_id=33,
        station_name=_PLACEHOLDER_STATION,
        station_type="Unknown",
        system_name=_PLACEHOLDER_SYSTEM,
        system_address=0,
        construction_progress=0.0,
        construction_complete=False,
        construction_failed=False,
        commodities=[],
    )

    await _ingest([_location("Gamma", 3), _depot(33)], repo)

    assert repo.sites[33].system_name == "Gamma"


async def test_nameless_depot_with_no_tracked_system_keeps_the_placeholder() -> (None):
    """With nothing known at all, the placeholder is still the answer."""
    repo = FakeRepository()

    await _ingest([_depot(44)], repo)

    assert repo.sites[44].system_name == _PLACEHOLDER_SYSTEM
    assert repo.sites[44].station_name == _PLACEHOLDER_STATION


def _docked(**fields: Any) -> str:
    return _line(
        event="Docked",
        StarSystem="Alpha",
        SystemAddress=1,
        StationFaction={"Name": "Faction"},
        StationGovernment="$government_None;",
        StationEconomy="$economy_None;",
        StationEconomies=[],
        **fields,
    )


def test_station_key_is_shown_by_its_localised_name() -> None:
    """A `$...;` station key reads as the name the game shows."""
    event = JournalParser().parse_line(
        _docked(
            StationName="$EXT_PANEL_ColonisationShip; Iguchi Territory",
            StationName_Localised="System Colonisation Ship",
            StationType="SurfaceStation",
            MarketID=55,
        )
    )

    assert event is not None
    assert event.station_name == "System Colonisation Ship"


def test_plain_station_name_is_kept_even_with_a_localised_one() -> None:
    """Only a key is swapped; a carrier callsign must stay as written."""
    event = JournalParser().parse_line(
        _docked(
            StationName="X7Z-12A",
            StationName_Localised="Some Carrier",
            StationType="FleetCarrier",
            MarketID=66,
        )
    )

    assert event is not None
    assert event.station_name == "X7Z-12A"


def test_station_key_without_a_localised_name_is_kept() -> None:
    """A key with nothing to translate it to is better than no name."""
    event = JournalParser().parse_line(
        _line(
            event="Location",
            StarSystem="Alpha",
            SystemAddress=1,
            Docked=True,
            StationName="$EXT_PANEL_ColonisationShip; Iguchi Territory",
        )
    )

    assert event is not None
    assert event.station_name == "$EXT_PANEL_ColonisationShip; Iguchi Territory"
