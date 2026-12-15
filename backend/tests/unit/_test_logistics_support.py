"""Builders shared by the logistics test modules.

Split out of test_logistics.py when it passed the module cap. Not named
test_* on purpose: pytest collects only the modules that use it.
"""

from __future__ import annotations

from datetime import UTC, datetime

from src.models.carriers import (
    CarrierCargoItem,
    CarrierIdentity,
    CarrierOrder,
    CarrierOrderType,
    CarrierState,
)
from src.models.colonisation import Commodity, ConstructionSite
from src.models.journal_events import (
    ColonisationContributionEvent,
    LoadGameEvent,
    LoadoutEvent,
)

SYSTEM = "Lupus Dark Region BQ-Y d66"


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 14, hour, minute, tzinfo=UTC)


def commodity(name: str, required: int, provided: int = 0, localised: str = ""):
    return Commodity(
        name=name,
        name_localised=localised or name.title(),
        required_amount=required,
        provided_amount=provided,
        payment=0,
    )


def site(market_id: int, *commodities: Commodity, complete=False, failed=False):
    return ConstructionSite(
        market_id=market_id,
        station_name=f"Site {market_id}",
        station_type="SpaceConstructionDepot",
        system_name=SYSTEM,
        system_address=1,
        construction_progress=0.0,
        construction_complete=complete,
        construction_failed=failed,
        commodities=list(commodities),
    )


def carrier(cargo: dict[str, int], buy: dict[str, int] | None = None):
    return CarrierState(
        identity=CarrierIdentity(name="Majestic Darkness", callsign="ABC-123"),
        cargo=[
            CarrierCargoItem(
                commodity_name=name, commodity_name_localised=name, stock=stock
            )
            for name, stock in cargo.items()
        ],
        cargo_snapshot_time=at(20),
        buy_orders=[
            CarrierOrder(
                order_type=CarrierOrderType.BUY,
                commodity_name=name,
                commodity_name_localised=name,
                price=1,
                original_amount=remaining,
                remaining_amount=remaining,
            )
            for name, remaining in (buy or {}).items()
        ],
        snapshot_time=at(20),
    )


def contribution(market_id: int, at: datetime, tonnes: int):
    return ColonisationContributionEvent(
        timestamp=at,
        event="ColonisationContribution",
        market_id=market_id,
        commodity="$Steel_name;",
        quantity=tonnes,
        total_quantity=tonnes,
        credits_received=0,
    )


def load_game(at: datetime):
    return LoadGameEvent(timestamp=at, event="LoadGame")


def loadout(at: datetime, capacity: int | None, name: str | None = None):
    return LoadoutEvent(
        timestamp=at,
        event="Loadout",
        ship="cutter",
        ship_name=name,
        cargo_capacity=capacity,
    )
