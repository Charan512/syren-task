"""Multilingual Q&A assistant schemas for POST /api/v1/assistant/query."""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class SchemeSlabSchema(BaseModel):
    """Quantity threshold slab inside a scheme."""

    min_qty: int = Field(ge=1)
    discount_pct: float = Field(default=0.0, ge=0.0)
    free_qty: int = Field(default=0, ge=0)
    flat_amount: float = Field(default=0.0, ge=0.0)


class GroundedScheme(BaseModel):
    """Verified active scheme rule attached to an assistant response."""

    scheme_id: str
    title: str
    benefit_type: Literal["percentage", "free_goods", "flat_amount"]
    slabs: List[SchemeSlabSchema]
    valid_to: str
    version: int
    circular_ref: str


class OrderDiagnostics(BaseModel):
    """Safe parameterized diagnostics for order drop analysis."""

    outlet_id: str
    recent_4w_cases: int
    prior_4w_cases: int
    recent_4w_amount: float
    prior_4w_amount: float
    drop_pct: float
    days_since_last_order: int
    stockout_skus: List[str]
    expired_schemes: List[str]
    likely_causes: List[str]


class AssistantQueryRequest(BaseModel):
    """Request body for POST /api/v1/assistant/query."""

    query: str = Field(min_length=1, max_length=1000)
    outlet_id: Optional[str] = None
    preferred_lang: Literal["auto", "en", "te", "hi"] = "auto"


class AssistantQueryResponse(BaseModel):
    """Response body for POST /api/v1/assistant/query."""

    answer: str
    placeholder_template: str
    filled_values: Dict[str, Any]
    detected_lang: Literal["en", "te", "hi"]
    intent: Literal["scheme_lookup", "order_drop_analysis", "stock_check", "general_help"]
    rls_enforced_rep_id: str
    grounded_schemes: List[GroundedScheme]
    order_diagnostics: Optional[OrderDiagnostics] = None
    citations: List[str]
    tool_trace: List[str]
    cache_hit: bool
    fallback_mode: bool
    latency_ms: int
