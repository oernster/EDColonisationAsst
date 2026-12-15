"""What the colonisation logistics endpoint answers with (REQUIREMENTS.md).

Three questions about one star system, each answered from data the game wrote:
how much of each commodity the system still needs against what the carrier
holds (features 1 and 2), how many trips that is in the current ship (feature
3) and how fast the commander has been delivering this session (feature 4).

A value the journal did not carry is None, never zero: an unknown carrier
stock is not an empty hold, an unknown capacity is not a ship without a rack.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .carriers import CarrierTransit


class CommodityLogistics(BaseModel):
    """One commodity the system still needs, against the carrier (FR-002)."""

    commodity_name: str = Field(description="The commodity key (FR-001)")
    commodity_name_localised: str = Field(description="Name to show")
    system_need: int = Field(
        ge=0, description="Remaining amount over every incomplete site"
    )
    carrier_stock: int | None = Field(
        default=None, ge=0, description="Tonnes on the carrier; None when unknown"
    )
    shortfall: int | None = Field(
        default=None, ge=0, description="Need minus carrier stock; None when unknown"
    )
    surplus: int | None = Field(
        default=None, ge=0, description="Carrier stock beyond the need"
    )
    open_buy_order: int | None = Field(
        default=None,
        ge=0,
        description="Tonnes still outstanding on the carrier's buy order (FR-011)",
    )


class CarrierReading(BaseModel):
    """Which carrier was compared against and how old its hold reading is."""

    name: str = Field(description="Carrier name")
    callsign: str | None = Field(default=None, description="Carrier callsign")
    hold_read_at: datetime | None = Field(
        default=None,
        description=(
            "When the market export the hold is anchored on was written; None "
            "when the hold has never been read, so carrier stock is unknown"
        ),
    )
    transit: CarrierTransit | None = Field(
        default=None,
        description="A booked jump, for the departure alert (FR-052)",
    )


class ShipCapacity(BaseModel):
    """The current ship and what it carries (FR-020, FR-024)."""

    ship: str | None = Field(default=None, description="Internal ship type")
    ship_name: str | None = Field(default=None, description="The ship's own name")
    cargo_capacity: int = Field(ge=0, description="Tonnes of cargo rack fitted")


class DeliveryRate(BaseModel):
    """How fast the commander delivered to this system this session (FR-032)."""

    session_started_at: datetime | None = Field(
        default=None, description="The newest LoadGame; None when none was read"
    )
    contributions: int = Field(
        ge=0, description="Contributions to this system's sites this session"
    )
    tonnes: int = Field(ge=0, description="Tonnes those contributions delivered")
    tonnes_per_hour: float | None = Field(
        default=None, ge=0, description="None with fewer than two contributions"
    )
    projected_hours: float | None = Field(
        default=None,
        ge=0,
        description="Hours of play to deliver the system need at this rate",
    )


class SystemLogisticsResponse(BaseModel):
    """Everything the shopping list shows beyond the requirements themselves."""

    system_name: str = Field(description="Star system name")
    commodities: list[CommodityLogistics] = Field(
        default_factory=list, description="Needed commodities, most needed first"
    )
    total_system_need: int = Field(ge=0, description="Tonnes still needed in all")
    carrier: CarrierReading | None = Field(
        default=None, description="None when no carrier of the commander's is known"
    )
    ship: ShipCapacity | None = Field(
        default=None, description="None when no Loadout has been read"
    )
    trips_left: int | None = Field(
        default=None,
        ge=0,
        description="Loads of the current ship; None when capacity is 0 or unknown",
    )
    rate: DeliveryRate = Field(description="This session's delivery rate")


__all__ = [
    "CarrierReading",
    "CommodityLogistics",
    "DeliveryRate",
    "ShipCapacity",
    "SystemLogisticsResponse",
]
