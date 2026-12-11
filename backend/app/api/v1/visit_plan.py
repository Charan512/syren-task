"""Visit plan router for GET /api/v1/visit-plan/today."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import AppContainer, AuthContext, get_container, require_rep
from app.schemas.visit_plan import VisitPlanResponse

router = APIRouter(prefix="/api/v1/visit-plan", tags=["visit-plan"])


@router.get("/today", response_model=VisitPlanResponse)
def get_today_visit_plan(
    limit: int = Query(default=35, ge=1, le=100),
    user: AuthContext = Depends(require_rep),
    container: AppContainer = Depends(get_container),
) -> VisitPlanResponse:
    """Return prioritized daily visit plan for the authenticated sales rep."""
    return container.visit_planner.get_today_visit_plan(
        rep_id=user.user_id,
        territory_id=user.territory_id,
        beat_size=user.beat_size,
        limit=limit,
    )
