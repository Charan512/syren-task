"""Visit plan schemas for GET /api/v1/visit-plan/today."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel


class RecommendedSku(BaseModel):
    """Recommended product pitch and applicable scheme for an outlet."""

    sku_id: str
    sku_name: str
    pitch_signal: str
    pitch_reason: str
    suggested_qty: int
    in_stock_qty: int
    scheme_id: Optional[str] = None
    scheme_summary: Optional[str] = None


class VisitPlanOutlet(BaseModel):
    """Ranked outlet item in a rep's daily visit plan."""

    outlet_id: str
    name: str
    channel: str
    region: str
    area: str
    priority_rank: int
    priority_score: float
    days_since_last_order: int
    last_order_drop_pct: float
    reason_tags: List[str]
    recommended_skus: List[RecommendedSku]


class VisitPlanResponse(BaseModel):
    """Response for GET /api/v1/visit-plan/today."""

    plan_date: str
    rep_id: str
    territory_id: str
    beat_total_outlets: int
    selected_count: int
    cache_hit: bool
    generated_at: str
    outlets: List[VisitPlanOutlet]
