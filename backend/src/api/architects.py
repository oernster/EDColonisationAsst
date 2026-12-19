"""API routes for the architect a commander has recorded for each system.

The journal names no architect, so this is the one fact in the system view the
commander supplies. The store comes from application state, set once in the
lifespan in main.py, the way the logistics route reaches the aggregator.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from ..models.api_models import SystemArchitect
from ..services.architect_store import ArchitectStoreError, SystemArchitectStore
from ..services.change_bus import change_bus

router = APIRouter(prefix="/api/system", tags=["architects"])


def _store(request: Request) -> SystemArchitectStore:
    store = getattr(request.app.state, "architect_store", None)
    if store is None:
        raise HTTPException(status_code=500, detail="Architect store not initialized")
    return store


@router.get("/architect", response_model=SystemArchitect)
async def get_system_architect(
    request: Request,
    name: str = Query(..., min_length=1, description="System name"),
) -> SystemArchitect:
    """The architect recorded for a system; null when none has been."""
    return SystemArchitect(system_name=name, architect=_store(request).get(name))


@router.put("/architect", response_model=SystemArchitect)
async def put_system_architect(
    request: Request, body: SystemArchitect
) -> SystemArchitect:
    """Record a system's architect; a blank architect clears it.

    A failure is a 500 whose detail names the file and what to do, because it
    is the commander's own typing that did not get saved.
    """
    try:
        _store(request).set(body.system_name, body.architect)
    except ArchitectStoreError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    # Other open windows refetch on a change, as they do for journal data.
    await change_bus.bump()
    return body
