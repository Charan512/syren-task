"""Order creation schemas for POST /api/v1/orders."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class OrderItemRequest(BaseModel):
    """Line item inside a mobile order request."""

    sku_id: str = Field(min_length=1)
    qty: int = Field(ge=1, le=10000)
    applied_scheme_id: Optional[str] = None


class CreateOrderRequest(BaseModel):
    """Request body for POST /api/v1/orders."""

    client_order_id: str = Field(min_length=1, max_length=128)
    outlet_id: str = Field(min_length=1)
    items: List[OrderItemRequest] = Field(min_length=1)


class CreateOrderResponse(BaseModel):
    """Response body for POST /api/v1/orders."""

    order_id: str
    client_order_id: str
    idempotent_replay: bool
    status: str
    gross_amount: float
    discount_amount: float
    free_qty_awarded: int
    net_amount: float
    applied_scheme_id: Optional[str] = None
