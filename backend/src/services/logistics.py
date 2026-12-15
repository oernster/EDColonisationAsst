"""Colonisation logistics: the arithmetic the commander used to do by hand.

Pure functions over data already read: the system's construction sites, the
carrier state the carrier views derive and the recent journal events. Nothing
here reads a file, the network or the clock, so every rule in REQUIREMENTS.md
section 3 is tested with the values its acceptance criteria name.

Joins between colonisation data and carrier data go through
`models.commodity_key` (FR-001); a second normaliser here would be the defect
that requirement exists to prevent.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import timedelta
from math import ceil
from typing import TypeVar

from ..models.carriers import CarrierState
from ..models.colonisation import ConstructionSite
from ..models.commodity_key import commodity_key
from ..models.journal_events import (
    ColonisationContributionEvent,
    JournalEvent,
    LoadGameEvent,
    LoadoutEvent,
)
from ..models.logistics import (
    CarrierReading,
    CommodityLogistics,
    DeliveryRate,
    ShipCapacity,
    SystemLogisticsResponse,
)

_EventT = TypeVar("_EventT", bound=JournalEvent)

_SECONDS_PER_HOUR = timedelta(hours=1).total_seconds()

# A rate needs an interval; an interval needs two ends (FR-034).
_MIN_CONTRIBUTIONS_FOR_RATE = 2


@dataclass(frozen=True, slots=True)
class CommodityNeed:
    """One commodity's remaining amount summed over the incomplete sites."""

    key: str
    localised: str
    need: int


def system_needs(sites: Iterable[ConstructionSite]) -> tuple[CommodityNeed, ...]:
    """What the system still needs, most needed first (FR-002, FR-003).

    Completed and failed sites contribute nothing; neither will take another
    delivery. Commodities with nothing left to deliver are left out.
    """
    totals: dict[str, int] = {}
    names: dict[str, str] = {}
    for site in sites:
        if site.construction_complete or site.construction_failed:
            continue
        for commodity in site.commodities:
            key = commodity_key(commodity.name)
            totals[key] = totals.get(key, 0) + commodity.remaining_amount
            names.setdefault(key, commodity.name_localised or commodity.name)
    needs = (CommodityNeed(key, names[key], need) for key, need in totals.items())
    return tuple(
        sorted(
            (n for n in needs if n.need > 0),
            key=lambda n: (-n.need, n.localised),
        )
    )


def compare_with_carrier(
    needs: Sequence[CommodityNeed],
    hold: dict[str, int] | None,
    open_buy_orders: dict[str, int] | None,
) -> list[CommodityLogistics]:
    """Each need against the carrier's stock (FR-002, FR-004, FR-005, FR-011).

    `hold` is None when no carrier is known, which leaves stock, shortfall and
    surplus unknown rather than zero. With a carrier, a commodity it does not
    hold is held at zero.
    """
    rows = []
    for need in needs:
        ordered = (open_buy_orders or {}).get(need.key)
        if hold is None:
            rows.append(
                CommodityLogistics(
                    commodity_name=need.key,
                    commodity_name_localised=need.localised,
                    system_need=need.need,
                    open_buy_order=ordered,
                )
            )
            continue
        stock = hold.get(need.key, 0)
        rows.append(
            CommodityLogistics(
                commodity_name=need.key,
                commodity_name_localised=need.localised,
                system_need=need.need,
                carrier_stock=stock,
                shortfall=max(0, need.need - stock),
                surplus=max(0, stock - need.need),
                open_buy_order=ordered,
            )
        )
    return rows


def trips_left(total_need: int, cargo_capacity: int | None) -> int | None:
    """Loads of the current ship to deliver the need, rounded up (FR-021).

    None when the capacity is unknown or zero (FR-022, FR-023): there is no
    honest number of trips in a ship that carries nothing.
    """
    if not cargo_capacity:
        return None
    return ceil(total_need / cargo_capacity)


def newest_of(events: Iterable[JournalEvent], kind: type[_EventT]) -> _EventT | None:
    """The newest event of one kind; None when there is none."""
    newest: _EventT | None = None
    for event in events:
        if isinstance(event, kind) and (
            newest is None or event.timestamp >= newest.timestamp
        ):
            newest = event
    return newest


def current_ship(events: Iterable[JournalEvent]) -> ShipCapacity | None:
    """The ship of the newest Loadout that states a capacity (FR-020)."""
    loadout = newest_of(events, LoadoutEvent)
    if loadout is None or loadout.cargo_capacity is None:
        return None
    return ShipCapacity(
        ship=loadout.ship,
        ship_name=loadout.ship_name,
        cargo_capacity=loadout.cargo_capacity,
    )


def delivery_rate(
    events: Sequence[JournalEvent],
    site_market_ids: set[int],
    total_need: int,
) -> DeliveryRate:
    """This session's delivery rate to the system's sites (FR-030 to FR-034).

    The window opens at the newest LoadGame. The rate is the tonnes delivered
    over the hours from the first contribution in the window to the last. A
    session with a single contribution has none; neither has one whose
    contributions all share one moment.
    """
    session = newest_of(events, LoadGameEvent)
    if session is None:
        return DeliveryRate(contributions=0, tonnes=0)

    window = [
        event
        for event in events
        if isinstance(event, ColonisationContributionEvent)
        and event.market_id in site_market_ids
        and event.timestamp >= session.timestamp
    ]
    tonnes = sum(item.quantity for event in window for item in event.deliveries())
    rate = _tonnes_per_hour(window, tonnes)
    projected = total_need / rate if rate else None
    return DeliveryRate(
        session_started_at=session.timestamp,
        contributions=len(window),
        tonnes=tonnes,
        tonnes_per_hour=rate,
        projected_hours=projected,
    )


def _tonnes_per_hour(
    window: Sequence[ColonisationContributionEvent], tonnes: int
) -> float | None:
    if len(window) < _MIN_CONTRIBUTIONS_FOR_RATE:
        return None
    first = min(event.timestamp for event in window)
    last = max(event.timestamp for event in window)
    hours = (last - first).total_seconds() / _SECONDS_PER_HOUR
    if hours <= 0:
        return None
    return tonnes / hours


def carrier_hold(state: CarrierState) -> dict[str, int] | None:
    """The carrier's stock per commodity key; None when the hold was never read.

    The hold is a reading only when it is anchored on the carrier's own market
    export, which is what `cargo_snapshot_time` records (FR-008). Without one
    the carrier views fall back to what trade orders imply, which says nothing
    about a commodity with no order; reporting those as zero would claim a
    reading nobody took.
    """
    if state.cargo_snapshot_time is None:
        return None
    hold: dict[str, int] = {}
    for item in state.cargo:
        key = commodity_key(item.commodity_name)
        hold[key] = hold.get(key, 0) + item.stock
    return hold


def carrier_buy_orders(state: CarrierState) -> dict[str, int]:
    """Tonnes still outstanding on each of the carrier's buy orders."""
    orders: dict[str, int] = {}
    for order in state.buy_orders:
        key = commodity_key(order.commodity_name)
        orders[key] = orders.get(key, 0) + order.remaining_amount
    return orders


def build_system_logistics(
    system_name: str,
    sites: Sequence[ConstructionSite],
    carrier: CarrierState | None,
    events: Sequence[JournalEvent],
) -> SystemLogisticsResponse:
    """The whole logistics answer for one system."""
    needs = system_needs(sites)
    total = sum(n.need for n in needs)
    ship = current_ship(events)
    # Every site, complete ones included: a delivery that finished a site this
    # session was still delivered this session.
    site_ids = {site.market_id for site in sites}
    return SystemLogisticsResponse(
        system_name=system_name,
        commodities=compare_with_carrier(
            needs,
            carrier_hold(carrier) if carrier else None,
            # Orders are their own reading: CarrierTradeOrder events state them
            # whether or not the hold has been read.
            carrier_buy_orders(carrier) if carrier else None,
        ),
        total_system_need=total,
        carrier=_reading(carrier),
        ship=ship,
        trips_left=trips_left(total, ship.cargo_capacity if ship else None),
        rate=delivery_rate(events, site_ids, total),
    )


def _reading(carrier: CarrierState | None) -> CarrierReading | None:
    if carrier is None:
        return None
    return CarrierReading(
        name=carrier.identity.name,
        callsign=carrier.identity.callsign,
        hold_read_at=carrier.cargo_snapshot_time,
        transit=carrier.identity.transit,
    )


__all__ = [
    "CommodityNeed",
    "build_system_logistics",
    "carrier_buy_orders",
    "carrier_hold",
    "compare_with_carrier",
    "current_ship",
    "delivery_rate",
    "newest_of",
    "system_needs",
    "trips_left",
]
