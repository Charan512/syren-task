"""Order creation service with RLS, client_order_id idempotency, and slab math."""
from __future__ import annotations

from typing import Any, Dict, Optional

from app.core.exceptions import (
    InvalidSchemeError,
    NotFoundError,
    OutletNotAccessibleError,
    ValidationDomainError,
)
from app.repositories.cache import TTLCache
from app.repositories.store import StoreRepository
from app.schemas.orders import CreateOrderRequest, CreateOrderResponse


class OrderService:
    """Handles mobile order capture, deterministic scheme validation, and live rollups."""

    def __init__(self, store: StoreRepository, cache: TTLCache, today_str: str = "2026-12-11") -> None:
        self._store = store
        self._cache = cache
        self._today_str = today_str

    def create_order(self, rep_id: str, req: CreateOrderRequest) -> CreateOrderResponse:
        """Validate RLS, check idempotency, calculate slabs, and persist order."""
        outlet = self._store.get_outlet_raw(req.outlet_id)
        if not outlet:
            raise NotFoundError(f"Outlet {req.outlet_id} not found", {"outlet_id": req.outlet_id})
        if outlet["assigned_rep_id"] != rep_id:
            raise OutletNotAccessibleError(req.outlet_id)

        # Idempotency check
        existing = self._store.get_order_by_client_id(req.client_order_id)
        if existing:
            if existing["rep_id"] != rep_id:
                raise OutletNotAccessibleError(existing["outlet_id"])
            return CreateOrderResponse(
                order_id=existing["order_id"],
                client_order_id=existing["client_order_id"],
                idempotent_replay=True,
                status="accepted",
                gross_amount=float(existing["gross_amount"]),
                discount_amount=float(existing["discount_amount"]),
                free_qty_awarded=int(existing["free_qty_awarded"]),
                net_amount=float(existing["net_amount"]),
                applied_scheme_id=existing["applied_scheme_id"],
            )

        # Evaluate line items deterministically
        total_gross = 0.0
        total_discount = 0.0
        total_free_qty = 0
        primary_sku_id = req.items[0].sku_id
        total_qty = 0
        primary_scheme_id: Optional[str] = None

        for item in req.items:
            product = self._store.get_product_with_stock(item.sku_id)
            if not product:
                raise NotFoundError(f"SKU {item.sku_id} not found", {"sku_id": item.sku_id})

            if int(product["available_qty"]) < item.qty:
                raise ValidationDomainError(
                    code="INSUFFICIENT_STOCK",
                    message=f"Insufficient warehouse stock for {item.sku_id} (available: {product['available_qty']})",
                    details={"sku_id": item.sku_id, "available_qty": product["available_qty"], "requested_qty": item.qty},
                )

            item_gross = round(float(product["case_price"]) * item.qty, 2)
            item_discount = 0.0
            item_free = 0

            if item.applied_scheme_id:
                scheme = self._validate_and_get_scheme(
                    scheme_id=item.applied_scheme_id,
                    sku_id=item.sku_id,
                    outlet=outlet,
                    qty=item.qty,
                )
                slab = self._select_best_slab(scheme, item.qty)
                if slab is None:
                    raise InvalidSchemeError(
                        "Scheme expired, excluded for channel, or minimum quantity not met",
                        {"scheme_id": item.applied_scheme_id, "qty": item.qty},
                    )
                item_discount, item_free = self._calculate_benefit(scheme["benefit_type"], slab, item.qty, item_gross)
                if item_free > 0 and int(product["available_qty"]) < (item.qty + item_free):
                    raise ValidationDomainError(
                        code="INSUFFICIENT_STOCK",
                        message=f"Insufficient warehouse stock including free goods for {item.sku_id}",
                        details={"sku_id": item.sku_id, "available_qty": product["available_qty"]},
                    )
                if primary_scheme_id is None:
                    primary_scheme_id = scheme["scheme_id"]

            total_gross = round(total_gross + item_gross, 2)
            total_discount = round(total_discount + item_discount, 2)
            total_free_qty += item_free
            total_qty += item.qty

        net_amount = round(max(0.0, total_gross - total_discount), 2)

        saved = self._store.create_order_and_update_rollup(
            client_order_id=req.client_order_id,
            outlet=outlet,
            rep_id=rep_id,
            sku_id=primary_sku_id,
            qty=total_qty,
            gross_amount=total_gross,
            discount_amount=total_discount,
            free_qty_awarded=total_free_qty,
            net_amount=net_amount,
            applied_scheme_id=primary_scheme_id,
            order_date=self._today_str,
        )

        # Invalidate rep's visit plan cache so updated stock/order status reflects cleanly
        self._cache.delete_by_prefix([f"visit_plan:{rep_id}:"])

        return CreateOrderResponse(
            order_id=saved["order_id"],
            client_order_id=saved["client_order_id"],
            idempotent_replay=False,
            status=saved["status"],
            gross_amount=saved["gross_amount"],
            discount_amount=saved["discount_amount"],
            free_qty_awarded=saved["free_qty_awarded"],
            net_amount=saved["net_amount"],
            applied_scheme_id=saved["applied_scheme_id"],
        )

    def _validate_and_get_scheme(
        self,
        *,
        scheme_id: str,
        sku_id: str,
        outlet: Dict[str, Any],
        qty: int,
    ) -> Dict[str, Any]:
        scheme = self._store.get_scheme(scheme_id)
        if not scheme:
            raise InvalidSchemeError(
                "Scheme expired, excluded for channel, or minimum quantity not met",
                {"scheme_id": scheme_id, "reason": "not_found"},
            )
        if scheme["status"] != "active":
            raise InvalidSchemeError(
                "Scheme expired, excluded for channel, or minimum quantity not met",
                {"scheme_id": scheme_id, "status": scheme["status"]},
            )
        if not (scheme["valid_from"] <= self._today_str <= scheme["valid_to"]):
            raise InvalidSchemeError(
                "Scheme expired, excluded for channel, or minimum quantity not met",
                {"scheme_id": scheme_id, "valid_to": scheme["valid_to"]},
            )
        if scheme["sku_id"] != sku_id:
            raise InvalidSchemeError(
                "Scheme expired, excluded for channel, or minimum quantity not met",
                {"scheme_id": scheme_id, "expected_sku": scheme["sku_id"], "provided_sku": sku_id},
            )
        scheme_region = scheme.get("region")
        if scheme_region and scheme_region != "All" and scheme_region != outlet["region"]:
            raise InvalidSchemeError(
                "Scheme expired, excluded for channel, or minimum quantity not met",
                {"scheme_id": scheme_id, "scheme_region": scheme_region, "outlet_region": outlet["region"]},
            )
        if outlet["channel"] in scheme.get("excluded_channels", []):
            raise InvalidSchemeError(
                "Scheme expired, excluded for channel, or minimum quantity not met",
                {"scheme_id": scheme_id, "excluded_channel": outlet["channel"]},
            )
        return scheme

    @staticmethod
    def _select_best_slab(scheme: Dict[str, Any], qty: int) -> Optional[Dict[str, Any]]:
        qualifying = [s for s in scheme.get("slabs", []) if qty >= int(s["min_qty"])]
        if not qualifying:
            return None
        return max(qualifying, key=lambda s: int(s["min_qty"]))

    @staticmethod
    def _calculate_benefit(
        benefit_type: str,
        slab: Dict[str, Any],
        qty: int,
        item_gross: float,
    ) -> tuple:
        if benefit_type == "percentage":
            discount = round(item_gross * (float(slab["discount_pct"]) / 100.0), 2)
            return discount, 0
        if benefit_type == "flat_amount":
            discount = round(min(item_gross, float(slab["flat_amount"])), 2)
            return discount, 0
        if benefit_type == "free_goods":
            min_qty = max(1, int(slab["min_qty"]))
            free_qty = (qty // min_qty) * int(slab["free_qty"])
            return 0.0, free_qty
        return 0.0, 0
