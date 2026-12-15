"""The /api/system/logistics route: wiring, refusals and the carrier hand-off."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import FastAPI
import httpx

import src.api.logistics as logistics_api
from src.models.api_models import CarrierStateResponse
from src.models.carriers import CarrierCargoItem, CarrierIdentity, CarrierState
from src.models.colonisation import (
    Commodity,
    ConstructionSite,
    SystemColonisationData,
)

SYSTEM = "Test System"
_NOW = datetime(2026, 12, 14, 20, tzinfo=UTC)


class _Aggregator:
    def __init__(self, sites: list[ConstructionSite]) -> None:
        self._sites = sites

    async def aggregate_by_system(self, name: str) -> SystemColonisationData:
        return SystemColonisationData(system_name=name, construction_sites=self._sites)


def _site() -> ConstructionSite:
    return ConstructionSite(
        market_id=7,
        station_name="Depot",
        station_type="SpaceConstructionDepot",
        system_name=SYSTEM,
        system_address=1,
        construction_progress=0.0,
        construction_complete=False,
        construction_failed=False,
        commodities=[
            Commodity(
                name="$steel_name;",
                name_localised="Steel",
                required_amount=4000,
                provided_amount=0,
                payment=0,
            )
        ],
    )


def _app(aggregator: object | None) -> FastAPI:
    app = FastAPI()
    app.include_router(logistics_api.router)
    if aggregator is not None:
        app.state.aggregator = aggregator
    return app


async def _get(app: FastAPI) -> httpx.Response:
    async with httpx.AsyncClient(app=app, base_url="http://test") as client:
        return await client.get("/api/system/logistics", params={"name": SYSTEM})


async def test_without_an_aggregator_the_route_says_so() -> None:
    response = await _get(_app(None))

    assert response.status_code == 500


async def test_a_system_without_sites_is_not_found() -> None:
    response = await _get(_app(_Aggregator([])))

    assert response.status_code == 404


async def test_no_journals_means_no_carrier(monkeypatch) -> None:
    monkeypatch.setattr(
        logistics_api, "load_recent_journal_events", lambda: ([], None, None)
    )

    response = await _get(_app(_Aggregator([_site()])))

    assert response.status_code == 200
    body = response.json()
    assert body["carrier"] is None
    assert body["commodities"][0]["carrier_stock"] is None


async def test_the_carrier_state_reaches_the_comparison(monkeypatch) -> None:
    state = CarrierState(
        identity=CarrierIdentity(name="Majestic Darkness"),
        cargo=[
            CarrierCargoItem(
                commodity_name="steel", commodity_name_localised="Steel", stock=2500
            )
        ],
        cargo_snapshot_time=_NOW,
        snapshot_time=_NOW,
    )
    seen: dict[str, object] = {}

    def _state(events, *, journal_dir, now):
        seen["now"] = now
        return CarrierStateResponse(carrier=state)

    monkeypatch.setattr(
        logistics_api, "load_recent_journal_events", lambda: ([], None, None)
    )
    monkeypatch.setattr(logistics_api, "now_utc", lambda: _NOW)
    monkeypatch.setattr(logistics_api, "build_current_carrier_state_response", _state)

    body = (await _get(_app(_Aggregator([_site()])))).json()

    assert seen["now"] == _NOW
    assert body["carrier"]["name"] == "Majestic Darkness"
    assert body["commodities"][0]["shortfall"] == 1500
