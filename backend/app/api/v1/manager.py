"""Manager summary router for GET /api/v1/manager/summary."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import AppContainer, AuthContext, get_container, require_manager_or_admin
from app.schemas.manager import ManagerSummaryResponse

router = APIRouter(prefix="/api/v1/manager", tags=["manager"])


@router.get("/summary", response_model=ManagerSummaryResponse)
def get_manager_summary(
    area: Optional[str] = Query(default=None),
    user: AuthContext = Depends(require_manager_or_admin),
    container: AppContainer = Depends(get_container),
) -> ManagerSummaryResponse:
    """Return near-real-time sales summary scoped to the manager's territories."""
    return container.manager_service.get_summary(
        manager_id=user.user_id,
        territory_scope=user.territory_ids,
        area=area,
    )
