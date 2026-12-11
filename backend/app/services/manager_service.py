"""Manager sales summary service enforcing Superset-style territory RLS."""
from __future__ import annotations

from typing import List, Optional

from app.repositories.store import StoreRepository
from app.schemas.manager import (
    AreaSalesItem,
    ManagerSummaryResponse,
    ProductSalesItem,
    RepSalesItem,
)


class ManagerService:
    """Provides territory-scoped near-real-time sales summaries."""

    def __init__(self, store: StoreRepository) -> None:
        self._store = store

    def get_summary(
        self,
        *,
        manager_id: str,
        territory_scope: List[str],
        area: Optional[str] = None,
    ) -> ManagerSummaryResponse:
        """Return aggregated rollups strictly filtered to territory_scope."""
        data = self._store.query_manager_summary(territory_ids=territory_scope, area=area)
        return ManagerSummaryResponse(
            manager_id=manager_id,
            rls_territory_scope=territory_scope,
            last_refreshed_at=data["last_refreshed_at"],
            total_sales=data["total_sales"],
            total_orders=data["total_orders"],
            by_area=[AreaSalesItem(**item) for item in data["by_area"]],
            by_rep=[RepSalesItem(**item) for item in data["by_rep"]],
            by_product=[ProductSalesItem(**item) for item in data["by_product"]],
        )
