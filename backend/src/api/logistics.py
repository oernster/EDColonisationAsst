"""API route for colonisation logistics (REQUIREMENTS.md features 1 to 4).

One endpoint, one system: the shopping list's needs against the carrier hold,
the trips left in the current ship and this session's delivery rate. The sites
come from the aggregator the colonisation routes use; the carrier, the ship
and the session come from the same window of recent journals the carrier
routes read, so the two views can never disagree about the carrier.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from ..models.logistics import SystemLogisticsResponse
from ..services.carrier_service import build_current_carrier_state_response
from ..services.logistics import build_system_logistics
from .carriers import load_recent_journal_events, now_utc

router = APIRouter(prefix="/api/system", tags=["logistics"])


@router.get("/logistics", response_model=SystemLogisticsResponse)
async def get_system_logistics(
    request: Request,
    name: str = Query(..., description="System name"),
) -> SystemLogisticsResponse:
    """Needs against the carrier, trips left and delivery rate for a system."""
    aggregator = getattr(request.app.state, "aggregator", None)
    if aggregator is None:
        raise HTTPException(status_code=500, detail="Aggregator not initialized")

    system = await aggregator.aggregate_by_system(name)
    if system.total_sites == 0:
        raise HTTPException(
            status_code=404, detail=f"No construction sites found in system: {name}"
        )

    events, journal_dir, _ = load_recent_journal_events()
    carrier_state = build_current_carrier_state_response(
        events, journal_dir=journal_dir, now=now_utc()
    )
    return build_system_logistics(
        name,
        system.construction_sites,
        carrier_state.carrier if carrier_state else None,
        events,
    )
