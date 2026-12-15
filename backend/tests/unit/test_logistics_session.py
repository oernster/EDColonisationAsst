"""Colonisation logistics features 3 and 4: the ship and the session.

Each test carries the requirement it verifies. Where a journal line is used,
it is a line measured from a real journal folder, not one invented to fit.
"""

from __future__ import annotations

from datetime import UTC, datetime

from src.models.journal_events import LoadGameEvent, LoadoutEvent
from src.services.journal_parser import JournalParser
from src.services.logistics import (
    current_ship,
    delivery_rate,
    newest_of,
    trips_left,
)

from ._test_logistics_support import (
    at,
    contribution,
    load_game,
    loadout,
)

# ------------------------------------------------------------------ feature 3


def test_fr021_trips_round_up() -> None:
    assert trips_left(10976, 784) == 14
    assert trips_left(10977, 784) == 15


def test_fr022_fr023_no_trip_count_without_a_rack_or_a_reading() -> None:
    assert trips_left(500, 0) is None
    assert trips_left(500, None) is None


def test_fr020_the_newest_loadout_wins() -> None:
    events = [loadout(at(19), 64), loadout(at(21), 256, "Majestic Darkness")]

    ship = current_ship(events)

    assert ship is not None
    assert (ship.cargo_capacity, ship.ship_name) == (256, "Majestic Darkness")


def test_fr023_no_loadout_or_no_stated_capacity_is_unknown() -> None:
    assert current_ship([]) is None
    assert current_ship([loadout(at(19), None)]) is None


def test_newest_of_does_not_trust_file_order() -> None:
    events = [load_game(at(21)), load_game(at(19))]

    newest = newest_of(events, LoadGameEvent)

    assert newest is not None and newest.timestamp == at(21)


def test_loadout_is_parsed_from_a_real_line() -> None:
    line = (
        '{ "timestamp":"2026-12-14T02:43:34Z", "event":"Loadout", '
        '"Ship":"panthermkii", "ShipID":9, "ShipName":"Indomitable Leviathan", '
        '"ShipIdent":"IL-01", "CargoCapacity":1216 }'
    )

    event = JournalParser().parse_line(line)

    assert isinstance(event, LoadoutEvent)
    assert (event.ship, event.ship_name, event.cargo_capacity) == (
        "panthermkii",
        "Indomitable Leviathan",
        1216,
    )


def test_an_unnamed_ship_has_no_name() -> None:
    line = '{ "timestamp":"2026-12-14T02:43:34Z", "event":"Loadout", "ShipName":"" }'

    event = JournalParser().parse_line(line)

    assert isinstance(event, LoadoutEvent)
    assert (event.ship_name, event.cargo_capacity) == (None, None)


# ------------------------------------------------------------------ feature 4


def test_fr030_a_real_contribution_counts_every_commodity() -> None:
    line = (
        '{ "timestamp":"2026-05-31T19:22:31Z", "event":"ColonisationContribution",'
        ' "MarketID":3959096834, "Contributions":[ '
        '{ "Name":"$ComputerComponents_name;", "Amount":290 }, '
        '{ "Name":"$MedicalDiagnosticEquipment_name;", "Amount":50 }, '
        '{ "Name":"$PowerGenerators_name;", "Amount":130 }, '
        '{ "Name":"$Superconductors_name;", "Amount":92 }, '
        '{ "Name":"$WaterPurifiers_name;", "Amount":210 } ] }'
    )
    contribution = JournalParser().parse_line(line)
    session = load_game(datetime(2026, 5, 31, 19, tzinfo=UTC))

    rate = delivery_rate([session, contribution], {3959096834}, 0)

    assert (rate.contributions, rate.tonnes) == (1, 772)


def test_fr032_fr033_acceptance_rate_and_projection() -> None:
    events = [
        contribution(7, at(18, 40), 999),  # before the session: not counted
        load_game(at(18, 50)),
        contribution(7, at(19), 700),
        contribution(8, at(19, 15), 999),  # another system's site
        contribution(7, at(19, 30), 700),
        contribution(7, at(20), 700),
    ]

    rate = delivery_rate(events, {7}, 4200)

    assert rate.session_started_at == at(18, 50)
    assert (rate.contributions, rate.tonnes) == (3, 2100)
    assert rate.tonnes_per_hour == 2100.0
    assert rate.projected_hours == 2.0


def test_fr034_one_contribution_gives_no_rate() -> None:
    rate = delivery_rate([load_game(at(18)), contribution(7, at(19), 700)], {7}, 10)

    assert (rate.tonnes_per_hour, rate.projected_hours) == (None, None)


def test_contributions_at_one_moment_give_no_rate() -> None:
    events = [
        load_game(at(18)),
        contribution(7, at(19), 1),
        contribution(7, at(19), 1),
    ]

    assert delivery_rate(events, {7}, 10).tonnes_per_hour is None


def test_no_session_means_no_window() -> None:
    rate = delivery_rate([contribution(7, at(19), 700)], {7}, 10)

    assert (rate.session_started_at, rate.contributions, rate.tonnes) == (None, 0, 0)
