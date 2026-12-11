"""Health and readiness probe router."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.dependencies import AppContainer, get_container
from app.core.exceptions import AppError
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/api/v1/health", response_model=HealthResponse)
@router.get("/health", response_model=HealthResponse, include_in_schema=False)
def health_check(container: AppContainer = Depends(get_container)) -> HealthResponse:
    """Return DB connectivity, active scheme count, and cache entry stats."""
    try:
        db_ok = container.store.ping()
        if not db_ok:
            raise AppError("SERVICE_UNAVAILABLE", "Database unreachable", status_code=503)
        active_schemes = container.store.count_active_schemes(container.settings.demo_today)
        cache_entries = container.cache.count_valid()
        return HealthResponse(
            status="ok",
            db="connected",
            active_schemes=active_schemes,
            cache_entries=cache_entries,
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    except AppError:
        raise
    except Exception as exc:
        raise AppError("SERVICE_UNAVAILABLE", f"Database unreachable: {exc}", status_code=503) from exc
