"""Auth persona discovery router."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.dependencies import AppContainer, get_container
from app.schemas.common import PersonaInfo, PersonasResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/personas", response_model=PersonasResponse)
def list_personas(container: AppContainer = Depends(get_container)) -> PersonasResponse:
    """List seeded demo personas for testing RBAC and RLS."""
    rows = container.store.list_personas()
    # Expose the 4 primary demo personas (REP_101, REP_102, MGR_01, ADM_01)
    primary = [r for r in rows if r["user_id"] in ("REP_101", "REP_102", "MGR_01", "ADM_01")]
    return PersonasResponse(
        personas=[
            PersonaInfo(
                user_id=p["user_id"],
                name=p["name"],
                role=p["role"],
                territory_id=p["territory_id"],
                region=p["region"],
                beat_size=p["beat_size"],
                preferred_lang=p["preferred_lang"],
            )
            for p in primary
        ]
    )
