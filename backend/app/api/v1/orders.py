"""Orders router for POST /api/v1/orders."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.dependencies import AppContainer, AuthContext, get_container, require_rep
from app.schemas.orders import CreateOrderRequest, CreateOrderResponse

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.post("", response_model=CreateOrderResponse)
def create_order(
    req: CreateOrderRequest,
    user: AuthContext = Depends(require_rep),
    container: AppContainer = Depends(get_container),
) -> CreateOrderResponse:
    """Create a mobile order with idempotency, RLS check, slab calculation, and rollup update."""
    return container.order_service.create_order(rep_id=user.user_id, req=req)
