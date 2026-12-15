"""Colonisation logistics features 1 and 2, with the values REQUIREMENTS.md names.

Each test carries the requirement it verifies. Features 3 and 4 (the ship
and the session) are in test_logistics_session.py.
"""

from __future__ import annotations

from src.models.carriers import CarrierTransit, CarrierTransitState
from src.models.colonisation import Commodity
from src.services.logistics import (
    CommodityNeed,
    build_system_logistics,
    carrier_buy_orders,
    carrier_hold,
    compare_with_carrier,
    system_needs,
)

from ._test_logistics_support import (
    SYSTEM,
    at,
    carrier,
    commodity,
    contribution,
    load_game,
    loadout,
    site,
)

# ------------------------------------------------------------------ feature 1


def test_fr002_need_is_summed_over_the_system_sites() -> None:
    sites = [
        site(1, commodity("$steel_name;", 3000)),
        site(2, commodity("$Steel_Name;", 1500, provided=500)),
    ]

    assert system_needs(sites) == (CommodityNeed("steel", "$Steel_Name;", 4000),)


def test_fr003_completed_and_failed_sites_add_nothing() -> None:
    sites = [
        site(1, commodity("steel", 500), complete=True),
        site(2, commodity("steel", 700), failed=True),
        site(3, commodity("steel", 100)),
    ]

    assert [n.need for n in system_needs(sites)] == [100]


def test_delivered_commodities_are_left_out_and_order_is_most_needed_first() -> None:
    sites = [
        site(
            1,
            commodity("titanium", 50, provided=50),
            commodity("aluminium", 20),
            commodity("steel", 20),
            commodity("cmmcomposite", 4200),
        )
    ]

    keys = [n.key for n in system_needs(sites)]
    assert keys == ["cmmcomposite", "aluminium", "steel"]


def test_a_commodity_without_a_localised_name_shows_its_journal_name() -> None:
    unnamed = Commodity(
        name="steel", name_localised="", required_amount=5, provided_amount=0, payment=0
    )

    assert system_needs([site(1, unnamed)])[0].localised == "steel"


def test_fr002_acceptance_comparison() -> None:
    needs = [CommodityNeed("steel", "Steel", 4000)]

    [row] = compare_with_carrier(needs, {"steel": 2500}, {})

    assert (row.system_need, row.carrier_stock, row.shortfall, row.surplus) == (
        4000,
        2500,
        1500,
        0,
    )


def test_fr004_surplus_beyond_the_need() -> None:
    [row] = compare_with_carrier(
        [CommodityNeed("titanium", "Titanium", 200)], {"titanium": 900}, None
    )

    assert (row.shortfall, row.surplus) == (0, 700)


def test_fr005_no_carrier_leaves_stock_unknown_not_zero() -> None:
    [row] = compare_with_carrier([CommodityNeed("steel", "Steel", 10)], None, None)

    assert (row.carrier_stock, row.shortfall, row.surplus) == (None, None, None)


def test_a_known_carrier_without_the_commodity_holds_zero() -> None:
    [row] = compare_with_carrier([CommodityNeed("steel", "Steel", 10)], {}, {})

    assert (row.carrier_stock, row.shortfall, row.open_buy_order) == (0, 10, None)


def test_fr011_open_buy_order_is_reported() -> None:
    [row] = compare_with_carrier(
        [CommodityNeed("steel", "Steel", 4000)], {"steel": 2500}, {"steel": 1000}
    )

    assert row.open_buy_order == 1000


def test_carrier_hold_and_orders_join_on_the_one_key() -> None:
    state = carrier(
        {"steel": 100, "$Steel_name;": 50}, buy={"steel": 10, "$Steel_name;": 5}
    )

    assert carrier_hold(state) == {"steel": 150}
    assert carrier_buy_orders(state) == {"steel": 15}


def test_fr008_a_hold_never_read_is_unknown_while_orders_still_show() -> None:
    state = carrier({"steel": 300}, buy={"steel": 1000}).model_copy(
        update={"cargo_snapshot_time": None}
    )

    answer = build_system_logistics(
        SYSTEM, [site(7, commodity("steel", 4000))], state, []
    )

    [row] = answer.commodities
    assert (row.carrier_stock, row.shortfall, row.open_buy_order) == (None, None, 1000)
    assert answer.carrier is not None and answer.carrier.hold_read_at is None


def test_fr052_a_booked_jump_reaches_the_answer_for_the_departure_alert() -> None:
    state = carrier({})
    jump = CarrierTransit(
        state=CarrierTransitState.IN_TRANSIT,
        destination_system="Achenar",
        departure_time=at(21),
    )
    state = state.model_copy(
        update={"identity": state.identity.model_copy(update={"transit": jump})}
    )

    answer = build_system_logistics(
        SYSTEM, [site(1, commodity("steel", 10))], state, []
    )

    assert answer.carrier is not None and answer.carrier.transit == jump


# ------------------------------------------------------------------ assembled


def test_the_whole_answer_with_a_carrier() -> None:
    sites = [
        site(7, commodity("steel", 3000), commodity("titanium", 200)),
        site(9, commodity("steel", 1000)),
    ]
    events = [
        load_game(at(18, 50)),
        loadout(at(18, 51), 784, "Cargo Cult Madness"),
        contribution(7, at(19), 700),
        contribution(9, at(20), 700),
    ]

    answer = build_system_logistics(
        SYSTEM, sites, carrier({"steel": 2500, "titanium": 900}), events
    )

    assert [c.commodity_name for c in answer.commodities] == ["steel", "titanium"]
    assert answer.total_system_need == 4200
    assert answer.trips_left == 6
    assert answer.carrier is not None
    assert (answer.carrier.name, answer.carrier.hold_read_at) == (
        "Majestic Darkness",
        at(20),
    )
    assert answer.rate.tonnes_per_hour == 1400.0


def test_a_site_completed_this_session_still_counts_towards_the_rate() -> None:
    sites = [site(7, commodity("steel", 10, provided=10), complete=True)]
    events = [
        load_game(at(18)),
        contribution(7, at(19), 500),
        contribution(7, at(20), 500),
    ]

    answer = build_system_logistics(SYSTEM, sites, None, events)

    assert answer.rate.tonnes == 1000
    assert answer.rate.projected_hours == 0.0


def test_the_whole_answer_without_a_carrier_or_a_ship() -> None:
    answer = build_system_logistics(SYSTEM, [site(7, commodity("steel", 10))], None, [])

    assert (answer.carrier, answer.ship, answer.trips_left) == (None, None, None)
    assert answer.commodities[0].carrier_stock is None
