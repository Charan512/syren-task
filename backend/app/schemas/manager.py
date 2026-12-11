"""Manager summary schemas for GET /api/v1/manager/summary."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel


class AreaSalesItem(BaseModel):
    """Sales breakdown by area."""

    area: str
    sales: float
    orders: int


class RepSalesItem(BaseModel):
    """Sales breakdown by rep."""

    rep_id: str
    rep_name: str
    sales: float
    orders: int


class ProductSalesItem(BaseModel):
    """Sales breakdown by product SKU."""

    sku_id: str
    sku_name: str
    sales: float
    cases: int


class ManagerSummaryResponse(BaseModel):
    """Response for GET /api/v1/manager/summary."""

    manager_id: str
    rls_territory_scope: List[str]
    last_refreshed_at: str
    total_sales: float
    total_orders: int
    by_area: List[AreaSalesItem]
    by_rep: List[RepSalesItem]
    by_product: List[ProductSalesItem]
