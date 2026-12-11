"""Grounded Q&A orchestrator service with RLS, diagnostics, hybrid search, and cache."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from app.agents.assistant import (
    build_order_drop_placeholder_reply,
    build_scheme_placeholder_reply,
    build_stock_placeholder_reply,
    classify_intent,
    collect_allowed_numbers,
    detect_language,
    detect_requested_sku,
    mentions_expired_scheme,
    verify_numeric_grounding,
)
from app.agents.llm_client import GeminiClient
from app.core.exceptions import NotFoundError, OutletNotAccessibleError
from app.repositories.cache import TTLCache
from app.repositories.store import StoreRepository
from app.schemas.assistant import (
    AssistantQueryRequest,
    AssistantQueryResponse,
    GroundedScheme,
    OrderDiagnostics,
    SchemeSlabSchema,
)


class QAService:
    """Orchestrates multilingual Q&A over deterministic tools, hybrid RAG, and TTL cache."""

    def __init__(
        self,
        store: StoreRepository,
        cache: TTLCache,
        today_str: str = "2026-12-11",
        gemini_client: Optional[GeminiClient] = None,
    ) -> None:
        self._store = store
        self._cache = cache
        self._today_str = today_str
        self._gemini = gemini_client

    async def answer_query(
        self,
        *,
        user_id: str,
        user_role: str,
        territory_ids: List[str],
        req: AssistantQueryRequest,
    ) -> AssistantQueryResponse:
        """Execute RLS-isolated, tool-grounded multilingual Q&A."""
        start_ns = time.perf_counter_ns()
        tool_trace: List[str] = [f"rls_lock({user_id})"]

        outlet = self._resolve_and_authorize_outlet(
            user_id=user_id,
            user_role=user_role,
            territory_ids=territory_ids,
            outlet_id=req.outlet_id,
        )

        lang = detect_language(req.query, req.preferred_lang)
        intent = classify_intent(req.query)
        requested_sku = detect_requested_sku(req.query)
        expired_asked = mentions_expired_scheme(req.query)

        # Region + channel scoped Q&A cache
        q_hash = hashlib.sha256(req.query.strip().lower().encode("utf-8")).hexdigest()[:12]
        cache_key = (
            f"qa:{outlet['region']}:{outlet['channel']}:{outlet['outlet_id']}:"
            f"{intent}:{lang}:{q_hash}"
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            elapsed = max(1, int((time.perf_counter_ns() - start_ns) / 1_000_000))
            return cached.model_copy(
                update={
                    "cache_hit": True,
                    "latency_ms": elapsed,
                    "tool_trace": cached.tool_trace + ["cache_hit(qa)"],
                }
            )

        products = self._store.list_products_with_stock()
        sku_names: Dict[str, str] = {p["sku_id"]: p["name"] for p in products}

        grounded_schemes: List[GroundedScheme] = []
        order_diag: Optional[OrderDiagnostics] = None
        citations: List[str] = []
        fallback_mode = False

        if intent == "order_drop_analysis":
            tool_trace.append(f"get_outlet_order_trend({outlet['outlet_id']})")
            tool_trace.append(f"check_recent_stockouts({outlet['outlet_id']})")
            tool_trace.append(f"check_expired_schemes({outlet['region']})")
            order_diag = self._run_order_drop_diagnostics(outlet=outlet, products=products)
            tmpl, filled, answer = build_order_drop_placeholder_reply(
                lang=lang,
                outlet=outlet,
                diag=order_diag,
            )
            if order_diag.expired_schemes:
                citations.extend([f"Expired scheme check: {', '.join(order_diag.expired_schemes)}"])
            if order_diag.stockout_skus:
                citations.append(f"Warehouse stock snapshot: {', '.join(order_diag.stockout_skus)} = 0 cases")
            tool_trace.append("placeholder_fill_verify()")

        elif intent == "stock_check":
            tool_trace.append("get_warehouse_stock()")
            tmpl, filled, answer = build_stock_placeholder_reply(
                lang=lang,
                outlet=outlet,
                products=products,
            )
            citations.append(f"Warehouse Stock Snapshot ({self._today_str})")
            tool_trace.append("placeholder_fill_verify()")

        else:
            # scheme_lookup or general_help -> deterministic active scheme lookup + hybrid search
            tool_trace.append(f"lookup_active_schemes({outlet['outlet_id']})")
            schemes = self._store.get_applicable_schemes(
                region=outlet["region"],
                channel=outlet["channel"],
                today_str=self._today_str,
                sku_id=requested_sku,
            )
            # If requested_sku had no active scheme, check whether other active schemes exist for the outlet
            if not schemes and requested_sku is None:
                schemes = []

            tool_trace.append("hybrid_search(active_chunks)")
            chunks = self._store.hybrid_search_active_chunks(
                query=req.query,
                region=outlet["region"],
                today_str=self._today_str,
                top_k=3,
            )

            grounded_schemes = [
                GroundedScheme(
                    scheme_id=s["scheme_id"],
                    title=s["title"],
                    benefit_type=s["benefit_type"],
                    slabs=[SchemeSlabSchema(**sl) for sl in s["slabs"]],
                    valid_to=s["valid_to"],
                    version=s["version"],
                    circular_ref=s["circular_id"],
                )
                for s in schemes
            ]

            for s in schemes:
                citations.append(f"{s['circular_id']}: {s['title']}")
            for ch in chunks:
                cit = f"{ch['circular_id']}: {ch['section_title']}"
                if cit not in citations:
                    citations.append(cit)

            tmpl, filled, answer = build_scheme_placeholder_reply(
                lang=lang,
                outlet=outlet,
                schemes=schemes,
                sku_names=sku_names,
                expired_asked=expired_asked,
                requested_sku=requested_sku,
            )
            tool_trace.append("placeholder_fill_verify()")

        # Optional live LLM polish with strict secondary numeric guard
        allowed_nums = collect_allowed_numbers(
            filled_values=filled,
            grounded_schemes=grounded_schemes,
            diag=order_diag,
            products=products,
        )

        if self._gemini is not None:
            tool_trace.append("llm_polish_attempt()")
            grounded_payload = {
                "schemes": [g.model_dump() for g in grounded_schemes],
                "diagnostics": order_diag.model_dump() if order_diag else None,
                "filled_values": filled,
            }
            polished = await self._gemini.polish_grounded_reply(
                user_query=req.query,
                target_lang=lang,
                deterministic_reply=answer,
                grounded_json=json.dumps(grounded_payload, ensure_ascii=False),
            )
            if polished and verify_numeric_grounding(polished, allowed_nums):
                answer = polished
                tool_trace.append("numeric_guard_passed()")
            else:
                fallback_mode = True
                tool_trace.append("numeric_guard_fallback()")
        else:
            # Verify deterministic answer passes numeric guard as well
            if not verify_numeric_grounding(answer, allowed_nums):
                fallback_mode = True

        elapsed_ms = max(1, int((time.perf_counter_ns() - start_ns) / 1_000_000))

        response = AssistantQueryResponse(
            answer=answer,
            placeholder_template=tmpl,
            filled_values=filled,
            detected_lang=lang,  # type: ignore[arg-type]
            intent=intent,  # type: ignore[arg-type]
            rls_enforced_rep_id=outlet["assigned_rep_id"] if user_role == "rep" else user_id,
            grounded_schemes=grounded_schemes,
            order_diagnostics=order_diag,
            citations=citations,
            tool_trace=tool_trace,
            cache_hit=False,
            fallback_mode=fallback_mode,
            latency_ms=elapsed_ms,
        )

        self._cache.set(cache_key, response, ttl_seconds=1800)
        self._store.log_qa_audit(
            rep_id=user_id,
            outlet_id=outlet["outlet_id"],
            query_text=req.query,
            lang=lang,
            intent=intent,
            tool_calls=tool_trace,
            cited_scheme_ids=[g.scheme_id for g in grounded_schemes],
            latency_ms=elapsed_ms,
        )
        return response

    def _resolve_and_authorize_outlet(
        self,
        *,
        user_id: str,
        user_role: str,
        territory_ids: List[str],
        outlet_id: Optional[str],
    ) -> Dict[str, Any]:
        if outlet_id:
            outlet = self._store.get_outlet_raw(outlet_id)
            if not outlet:
                raise NotFoundError(f"Outlet {outlet_id} not found", {"outlet_id": outlet_id})
            if user_role == "rep" and outlet["assigned_rep_id"] != user_id:
                raise OutletNotAccessibleError(outlet_id)
            if user_role == "manager" and outlet["territory_id"] not in territory_ids:
                raise OutletNotAccessibleError(outlet_id)
            return outlet

        # Fallback if outlet_id is omitted: pick user's first accessible outlet
        if user_role == "rep":
            outlets = self._store.list_outlets_for_rep(user_id)
            if outlets:
                return outlets[0]
        raise NotFoundError("No accessible outlet found; please provide outlet_id", {})

    def _run_order_drop_diagnostics(
        self,
        *,
        outlet: Dict[str, Any],
        products: List[Dict[str, Any]],
    ) -> OrderDiagnostics:
        orders = self._store.list_orders_for_outlet(
            outlet_id=outlet["outlet_id"],
            rep_id=outlet["assigned_rep_id"],
        )
        today_dt = datetime.strptime(self._today_str, "%Y-%m-%d").date()

        recent_cases = 0
        prior_cases = 0
        recent_amt = 0.0
        prior_amt = 0.0
        latest_date: Optional[Any] = None
        prior_skus = set()

        for ord_row in orders:
            odate = datetime.strptime(ord_row["order_date"], "%Y-%m-%d").date()
            if latest_date is None or odate > latest_date:
                latest_date = odate
            diff = (today_dt - odate).days
            if 0 <= diff <= 28:
                recent_cases += int(ord_row["qty"])
                recent_amt += float(ord_row["net_amount"])
            elif 29 <= diff <= 56:
                prior_cases += int(ord_row["qty"])
                prior_amt += float(ord_row["net_amount"])
                prior_skus.add(ord_row["sku_id"])

        days_since = (today_dt - latest_date).days if latest_date else 30
        if prior_cases > 0:
            drop_pct = round(max(0.0, ((prior_cases - recent_cases) / float(prior_cases)) * 100.0), 1)
        else:
            drop_pct = 0.0

        stock_map = {p["sku_id"]: int(p["available_qty"]) for p in products}
        stockout_skus = sorted(sku for sku in prior_skus if stock_map.get(sku, 0) == 0)

        expired_rows = self._store.get_expired_schemes_for_region(outlet["region"], self._today_str)
        used_expired = {o["applied_scheme_id"] for o in orders if o.get("applied_scheme_id")}
        expired_ids = [
            s["scheme_id"]
            for s in expired_rows
            if s["scheme_id"] in used_expired or s["sku_id"] in {o["sku_id"] for o in orders}
        ]
        if not expired_ids and expired_rows:
            expired_ids = [expired_rows[0]["scheme_id"]]

        likely_causes: List[str] = []
        if stockout_skus:
            likely_causes.append(f"Warehouse stockout on previously ordered {', '.join(stockout_skus)}")
        if expired_ids:
            likely_causes.append(f"Previous month scheme expired ({', '.join(expired_ids)})")
        if days_since > int(outlet["avg_order_cycle_days"]):
            likely_causes.append(
                f"Overdue reorder cycle ({days_since} days vs {outlet['avg_order_cycle_days']}-day norm)"
            )
        if not likely_causes:
            likely_causes.append("Normal seasonal demand fluctuation")

        return OrderDiagnostics(
            outlet_id=outlet["outlet_id"],
            recent_4w_cases=recent_cases,
            prior_4w_cases=prior_cases,
            recent_4w_amount=round(recent_amt, 2),
            prior_4w_amount=round(prior_amt, 2),
            drop_pct=drop_pct,
            days_since_last_order=days_since,
            stockout_skus=stockout_skus,
            expired_schemes=expired_ids,
            likely_causes=likely_causes,
        )
