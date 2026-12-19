"""The /api/system/architect route: reading, saving, clearing and refusing."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
import httpx
import pytest

import src.api.architects as architects_api
from src.models.api_models import ARCHITECT_NAME_MAX_LENGTH
from src.services.architect_store import SystemArchitectStore
from src.services.change_bus import change_bus

SYSTEM = "Test System"
_ROUTE = "/api/system/architect"


def _app(store: SystemArchitectStore | None) -> FastAPI:
    app = FastAPI()
    app.include_router(architects_api.router)
    if store is not None:
        app.state.architect_store = store
    return app


@pytest.fixture
def store(tmp_path: Path) -> SystemArchitectStore:
    return SystemArchitectStore(tmp_path / "architects.json")


async def _get(app: FastAPI, name: str = SYSTEM) -> httpx.Response:
    async with httpx.AsyncClient(app=app, base_url="http://test") as client:
        return await client.get(_ROUTE, params={"name": name})


async def _put(app: FastAPI, body: dict) -> httpx.Response:
    async with httpx.AsyncClient(app=app, base_url="http://test") as client:
        return await client.put(_ROUTE, json=body)


async def test_without_a_store_the_route_says_so() -> None:
    assert (await _get(_app(None))).status_code == 500
    response = await _put(_app(None), {"system_name": SYSTEM, "architect": "A"})
    assert response.status_code == 500


async def test_a_system_with_no_architect_answers_null(store) -> None:
    response = await _get(_app(store))

    assert response.status_code == 200
    assert response.json() == {"system_name": SYSTEM, "architect": None}


async def test_a_saved_architect_is_trimmed_and_read_back(store) -> None:
    app = _app(store)

    saved = await _put(app, {"system_name": SYSTEM, "architect": "  Erratic Spawn "})

    assert saved.status_code == 200
    assert saved.json() == {"system_name": SYSTEM, "architect": "Erratic Spawn"}
    assert (await _get(app)).json()["architect"] == "Erratic Spawn"


@pytest.mark.parametrize("blank", [None, "", "   "])
async def test_a_blank_architect_clears_the_entry(store, blank) -> None:
    app = _app(store)
    await _put(app, {"system_name": SYSTEM, "architect": "Erratic Spawn"})

    cleared = await _put(app, {"system_name": SYSTEM, "architect": blank})

    assert cleared.json()["architect"] is None
    assert (await _get(app)).json()["architect"] is None


async def test_an_overlong_name_is_refused(store) -> None:
    too_long = "x" * (ARCHITECT_NAME_MAX_LENGTH + 1)

    response = await _put(_app(store), {"system_name": SYSTEM, "architect": too_long})

    assert response.status_code == 422
    assert store.get(SYSTEM) is None


async def test_a_blank_system_name_is_refused(store) -> None:
    response = await _put(_app(store), {"system_name": "  ", "architect": "A"})

    assert response.status_code == 422


async def test_a_store_failure_reaches_the_caller_with_its_reason(
    tmp_path: Path,
) -> None:
    path = tmp_path / "architects.json"
    path.write_text("{not json", encoding="utf-8")

    response = await _put(
        _app(SystemArchitectStore(path)), {"system_name": SYSTEM, "architect": "A"}
    )

    assert response.status_code == 500
    assert str(path) in response.json()["detail"]


async def test_a_save_tells_other_windows_to_refetch(store) -> None:
    before = change_bus.seq

    await _put(_app(store), {"system_name": SYSTEM, "architect": "A"})

    assert change_bus.seq > before
