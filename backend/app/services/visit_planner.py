"""6 AM Visit Plan Scorer with TTL caching and multi-signal SKU recommendations."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from app.repositories.cache import TTLCache
from app.repositories.store import StoreRepository
from app.schemas.visit_plan import RecommendedSku, VisitPlanOutlet, VisitPlanResponse


def format_scheme_summary(scheme: Dict[str, Any]) -> str:
    """Format a human-readable summary of a scheme's slabs and expiry."""
    slabs = scheme.get("slabs", [])
    btype = scheme["benefit_type"]
    valid_to = scheme["valid_to"]
    parts: List[str] = []
    for slab in slabs:
        mq = slab["min_qty"]
        if btype == "percentage":
            pct = slab["discount_pct"]
            pct_str = f"{int(pct)}" if pct == int(pct) else f"{pct}"
            parts.append(f"{pct_str}% off at {mq}+ cases")
        elif btype == "free_goods":
            parts.append(f"Buy {mq}+ cases get {slab['free_qty']} free")
        elif btype == "flat_amount":
            amt = slab["flat_amount"]
            amt_str = f"{int(amt)}" if amt == int(amt) else f"{amt}"
            parts.append(f"Rs {amt_str} off at {mq}+ cases")
    joined = ", ".join(parts) if parts else scheme["title"]
    prefix = "Tiered Slab" if len(slabs) > 1 else "Active Offer"
    return f"{prefix}: {joined} (valid till {valid_to})"


class VisitPlannerService:
    """Deterministic pre-dawn scorer & recommender for rep daily visit plans."""

    def __init__(self, store: StoreRepository, cache: TTLCache, today_str: str = "2026-12-11") -> None:
        self._store = store
        self._cache = cache
        self._today_str = today_str

    def get_today_visit_plan(
        self,
        *,
        rep_id: str,
        territory_id: str,
        beat_size: int,
        limit: int = 35,
    ) -> VisitPlanResponse:
        """Return cached or freshly scored top-N outlets for the rep's beat."""
        cache_key = f"visit_plan:{rep_id}:{self._today_str}:{limit}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached.model_copy(update={"cache_hit": True})

        outlets = self._store.list_outlets_for_rep(rep_id)
        orders = self._store.list_all_orders_for_rep(rep_id)
        products = self._store.list_products_with_stock()
        product_map: Dict[str, Dict[str, Any]] = {p["sku_id"]: p for p in products}

        today_dt = datetime.strptime(self._today_str, "%Y-%m-%d").date()

        # Index orders by outlet_id and channel popularity
        orders_by_outlet: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        sku_channel_cases: Dict[Tuple[str, str], int] = defaultdict(int)
        outlet_channel_map: Dict[str, str] = {o["outlet_id"]: o["channel"] for o in outlets}

        for ord_row in orders:
            orders_by_outlet[ord_row["outlet_id"]].append(ord_row)
            ch = outlet_channel_map.get(ord_row["outlet_id"])
            if ch:
                sku_channel_cases[(ch, ord_row["sku_id"])] += int(ord_row["qty"])

        scored_entries: List[Tuple[float, VisitPlanOutlet]] = []

        for outlet in outlets:
            oid = outlet["outlet_id"]
            channel = outlet["channel"]
            region = outlet["region"]
            cycle_days = int(outlet["avg_order_cycle_days"])
            o_orders = orders_by_outlet.get(oid, [])

            last_days = self._compute_days_since_last_order(o_orders, today_dt, cycle_days)
            recent_4w, prior_4w, drop_pct = self._compute_order_drop(o_orders, today_dt)

            active_schemes = self._store.get_applicable_schemes(
                region=region,
                channel=channel,
                today_str=self._today_str,
            )
            in_stock_schemes = [
                sch for sch in active_schemes if product_map.get(sch["sku_id"], {}).get("available_qty", 0) > 0
            ]

            bought_skus = {o["sku_id"] for o in o_orders}
            has_stockout_history = any(
                product_map.get(sku, {}).get("available_qty", 0) == 0 for sku in bought_skus
            )

            # Deterministic priority score (0 - 100)
            is_overdue = last_days > cycle_days
            overdue_pts = (
                min(45.0, 15.0 + (last_days - cycle_days) * 4.5)
                if is_overdue
                else min(14.0, last_days * 1.4)
            )
            drop_pts = min(35.0, max(0.0, drop_pct * 0.8))
            scheme_pts = 15.0 if in_stock_schemes else 0.0
            channel_pts = {"kirana": 5.0, "bakery": 4.0, "pan": 3.0}.get(channel, 3.0)
            total_score = round(min(99.5, overdue_pts + drop_pts + scheme_pts + channel_pts), 1)

            reason_tags: List[str] = []
            if is_overdue:
                reason_tags.append("overdue_reorder")
            if drop_pct >= 15.0:
                reason_tags.append("order_drop")
            if in_stock_schemes:
                reason_tags.append("active_scheme")
            if has_stockout_history:
                reason_tags.append("stockout_recovery")
            if not reason_tags:
                reason_tags.append("routine_beat")

            rec_skus = self._build_sku_recommendations(
                outlet=outlet,
                o_orders=o_orders,
                last_days=last_days,
                cycle_days=cycle_days,
                in_stock_schemes=in_stock_schemes,
                product_map=product_map,
                sku_channel_cases=sku_channel_cases,
            )

            scored_entries.append(
                (
                    total_score,
                    VisitPlanOutlet(
                        outlet_id=oid,
                        name=outlet["name"],
                        channel=channel,
                        region=region,
                        area=outlet["area"],
                        priority_rank=1,
                        priority_score=total_score,
                        days_since_last_order=last_days,
                        last_order_drop_pct=drop_pct,
                        reason_tags=reason_tags,
                        recommended_skus=rec_skus,
                    ),
                )
            )

        scored_entries.sort(key=lambda item: (-item[0], item[1].outlet_id))
        selected = []
        for rank, (_, item) in enumerate(scored_entries[:limit], start=1):
            selected.append(item.model_copy(update={"priority_rank": rank}))

        response = VisitPlanResponse(
            plan_date=self._today_str,
            rep_id=rep_id,
            territory_id=territory_id,
            beat_total_outlets=max(len(outlets), beat_size),
            selected_count=len(selected),
            cache_hit=False,
            generated_at=f"{self._today_str}T06:00:00Z",
            outlets=selected,
        )
        self._cache.set(cache_key, response, ttl_seconds=86400)
        return response

    def _compute_days_since_last_order(
        self,
        o_orders: List[Dict[str, Any]],
        today_dt: date,
        cycle_days: int,
    ) -> int:
        if not o_orders:
            return cycle_days + 5
        latest = max(datetime.strptime(o["order_date"], "%Y-%m-%d").date() for o in o_orders)
        return max(0, (today_dt - latest).days)

    def _compute_order_drop(
        self,
        o_orders: List[Dict[str, Any]],
        today_dt: date,
    ) -> Tuple[int, int, float]:
        recent_4w = 0
        prior_4w = 0
        for o in o_orders:
            odate = datetime.strptime(o["order_date"], "%Y-%m-%d").date()
            diff = (today_dt - odate).days
            if 0 <= diff <= 28:
                recent_4w += int(o["qty"])
            elif 29 <= diff <= 56:
                prior_4w += int(o["qty"])
        if prior_4w <= 0:
            return recent_4w, prior_4w, 0.0
        drop = max(0.0, ((prior_4w - recent_4w) / float(prior_4w)) * 100.0)
        return recent_4w, prior_4w, round(drop, 1)

    def _build_sku_recommendations(
        self,
        *,
        outlet: Dict[str, Any],
        o_orders: List[Dict[str, Any]],
        last_days: int,
        cycle_days: int,
        in_stock_schemes: List[Dict[str, Any]],
        product_map: Dict[str, Dict[str, Any]],
        sku_channel_cases: Dict[Tuple[str, str], int],
    ) -> List[RecommendedSku]:
        recs: List[RecommendedSku] = []
        used_skus = set()
        scheme_by_sku: Dict[str, Dict[str, Any]] = {s["sku_id"]: s for s in in_stock_schemes}

        # 1. Signal: bought_before_overdue (strictly in_stock_qty > 0)
        bought_counts: Dict[str, int] = defaultdict(int)
        for o in o_orders:
            bought_counts[o["sku_id"]] += int(o["qty"])

        for sku_id, _ in sorted(bought_counts.items(), key=lambda x: -x[1]):
            prod = product_map.get(sku_id)
            if not prod or int(prod["available_qty"]) <= 0:
                continue
            sch = scheme_by_sku.get(sku_id)
            suggested_qty = self._pick_suggested_qty(sch, default_qty=12)
            reason = f"Usually orders every {cycle_days} days; last order {last_days} days ago"
            if sch:
                reason += " + active slab scheme"
            recs.append(
                RecommendedSku(
                    sku_id=sku_id,
                    sku_name=prod["name"],
                    pitch_signal="bought_before_overdue",
                    pitch_reason=reason,
                    suggested_qty=suggested_qty,
                    in_stock_qty=int(prod["available_qty"]),
                    scheme_id=sch["scheme_id"] if sch else None,
                    scheme_summary=format_scheme_summary(sch) if sch else None,
                )
            )
            used_skus.add(sku_id)
            break

        # 2. Signal: active_scheme (in stock, not already recommended)
        for sch in in_stock_schemes:
            sku_id = sch["sku_id"]
            if sku_id in used_skus:
                continue
            prod = product_map.get(sku_id)
            if not prod or int(prod["available_qty"]) <= 0:
                continue
            suggested_qty = self._pick_suggested_qty(sch, default_qty=10)
            recs.append(
                RecommendedSku(
                    sku_id=sku_id,
                    sku_name=prod["name"],
                    pitch_signal="active_scheme",
                    pitch_reason=f"Active {outlet['region']} {outlet['channel']} scheme available in warehouse",
                    suggested_qty=suggested_qty,
                    in_stock_qty=int(prod["available_qty"]),
                    scheme_id=sch["scheme_id"],
                    scheme_summary=format_scheme_summary(sch),
                )
            )
            used_skus.add(sku_id)
            if len(recs) >= 3:
                break

        # 3. Signal: similar_outlet_popular (in stock)
        if len(recs) < 3:
            channel = outlet["channel"]
            popular_skus = sorted(
                ((cases, sku) for (ch, sku), cases in sku_channel_cases.items() if ch == channel),
                reverse=True,
            )
            for _, sku_id in popular_skus:
                if sku_id in used_skus:
                    continue
                prod = product_map.get(sku_id)
                if not prod or int(prod["available_qty"]) <= 0:
                    continue
                sch = scheme_by_sku.get(sku_id)
                recs.append(
                    RecommendedSku(
                        sku_id=sku_id,
                        sku_name=prod["name"],
                        pitch_signal="similar_outlet_popular",
                        pitch_reason=f"Top-selling SKU among {channel} outlets in {outlet['territory_id']}",
                        suggested_qty=self._pick_suggested_qty(sch, default_qty=10),
                        in_stock_qty=int(prod["available_qty"]),
                        scheme_id=sch["scheme_id"] if sch else None,
                        scheme_summary=format_scheme_summary(sch) if sch else None,
                    )
                )
                used_skus.add(sku_id)
                if len(recs) >= 3:
                    break

        return recs

    @staticmethod
    def _pick_suggested_qty(scheme: Optional[Dict[str, Any]], default_qty: int = 10) -> int:
        if not scheme or not scheme.get("slabs"):
            return default_qty
        slabs = sorted(scheme["slabs"], key=lambda s: s["min_qty"])
        # Prefer top slab if reasonable (<= 30), else lowest qualifying slab
        if len(slabs) >= 2 and slabs[-1]["min_qty"] <= 30:
            return int(slabs[-1]["min_qty"])
        return int(slabs[0]["min_qty"])
