"""Integration and unit tests for health, auth, visit plans, orders, and manager RLS."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_personas(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["db"] == "connected"
    assert body["active_schemes"] == 5

    personas_resp = client.get("/api/v1/auth/personas")
    assert personas_resp.status_code == 200
    ids = {p["user_id"] for p in personas_resp.json()["personas"]}
    assert {"REP_101", "REP_102", "MGR_01", "ADM_01"}.issubset(ids)


def test_visit_plan_ranking_stock_filter_and_cache(client: TestClient) -> None:
    # Cold call
    resp1 = client.get(
        "/api/v1/visit-plan/today?limit=35",
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["rep_id"] == "REP_101"
    assert data1["beat_total_outlets"] == 165
    assert data1["selected_count"] == 35
    assert len(data1["outlets"]) == 35
    assert data1["cache_hit"] is False

    # Verify rank order and stock > 0 filter on recommended SKUs
    scores = [o["priority_score"] for o in data1["outlets"]]
    assert scores == sorted(scores, reverse=True)
    for outlet in data1["outlets"]:
        for sku in outlet["recommended_skus"]:
            assert sku["in_stock_qty"] > 0

    # Warm call should hit cache
    resp2 = client.get(
        "/api/v1/visit-plan/today?limit=35",
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["cache_hit"] is True

    # Manager cannot fetch personal rep visit plan
    mgr_resp = client.get(
        "/api/v1/visit-plan/today",
        headers={"X-Demo-User-Id": "MGR_01", "X-Demo-Role": "manager"},
    )
    assert mgr_resp.status_code == 403
    assert mgr_resp.json()["error"]["code"] == "FORBIDDEN"


def test_order_slab_math_idempotency_and_live_rollup(client: TestClient) -> None:
    # Baseline manager summary
    mgr_before = client.get(
        "/api/v1/manager/summary",
        headers={"X-Demo-User-Id": "MGR_01", "X-Demo-Role": "manager"},
    ).json()

    payload = {
        "client_order_id": "ord-test-001",
        "outlet_id": "OUT_1001",
        "items": [{"sku_id": "SKU_COLA_500", "qty": 25, "applied_scheme_id": "SCH_2026_12_COLA"}],
    }
    res1 = client.post(
        "/api/v1/orders",
        json=payload,
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["idempotent_replay"] is False
    assert body1["gross_amount"] == 12000.0
    assert body1["discount_amount"] == 960.0
    assert body1["net_amount"] == 11040.0
    assert body1["free_qty_awarded"] == 0

    # Idempotent replay
    res2 = client.post(
        "/api/v1/orders",
        json=payload,
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["idempotent_replay"] is True
    assert body2["order_id"] == body1["order_id"]

    # Live manager rollup updated immediately
    mgr_after = client.get(
        "/api/v1/manager/summary",
        headers={"X-Demo-User-Id": "MGR_01", "X-Demo-Role": "manager"},
    ).json()
    assert mgr_after["total_orders"] == mgr_before["total_orders"] + 1
    assert round(mgr_after["total_sales"] - mgr_before["total_sales"], 2) == 11040.0


def test_order_rejects_channel_exclusion_expired_and_cross_rep(client: TestClient) -> None:
    # Channel exclusion: OUT_1003 is 'pan', SCH_2026_12_COLA excludes 'pan'
    res_excl = client.post(
        "/api/v1/orders",
        json={
            "client_order_id": "ord-pan-fail",
            "outlet_id": "OUT_1003",
            "items": [{"sku_id": "SKU_COLA_500", "qty": 10, "applied_scheme_id": "SCH_2026_12_COLA"}],
        },
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert res_excl.status_code == 400
    assert res_excl.json()["error"]["code"] == "INVALID_SCHEME"

    # Expired scheme
    res_exp = client.post(
        "/api/v1/orders",
        json={
            "client_order_id": "ord-exp-fail",
            "outlet_id": "OUT_1001",
            "items": [{"sku_id": "SKU_COLA_500", "qty": 10, "applied_scheme_id": "SCH_2026_11_FESTIVAL_COLA"}],
        },
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert res_exp.status_code == 400
    assert res_exp.json()["error"]["code"] == "INVALID_SCHEME"

    # Cross-rep RLS block: REP_101 cannot order for REP_102's OUT_2001
    res_rls = client.post(
        "/api/v1/orders",
        json={
            "client_order_id": "ord-rls-fail",
            "outlet_id": "OUT_2001",
            "items": [{"sku_id": "SKU_COLA_500", "qty": 10}],
        },
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert res_rls.status_code == 403
    assert res_rls.json()["error"]["code"] == "OUTLET_NOT_ACCESSIBLE"


def test_manager_rls_scope_and_rep_block(client: TestClient) -> None:
    # Rep blocked from manager summary
    rep_res = client.get(
        "/api/v1/manager/summary",
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert rep_res.status_code == 403
    assert rep_res.json()["error"]["code"] == "FORBIDDEN"

    # Manager MGR_01 scoped strictly to HYD_SOUTH and HYD_EAST (never VJA_CENTRAL / REP_102)
    mgr_res = client.get(
        "/api/v1/manager/summary",
        headers={"X-Demo-User-Id": "MGR_01", "X-Demo-Role": "manager"},
    )
    assert mgr_res.status_code == 200
    body = mgr_res.json()
    assert body["rls_territory_scope"] == ["HYD_SOUTH", "HYD_EAST"]
    rep_ids = {r["rep_id"] for r in body["by_rep"]}
    assert "REP_101" in rep_ids
    assert "REP_103" in rep_ids
    assert "REP_102" not in rep_ids

    # Area filter works
    area_res = client.get(
        "/api/v1/manager/summary?area=Dilsukhnagar",
        headers={"X-Demo-User-Id": "MGR_01", "X-Demo-Role": "manager"},
    )
    assert area_res.status_code == 200
    areas = {a["area"] for a in area_res.json()["by_area"]}
    assert areas == {"Dilsukhnagar"}


def test_free_goods_flat_amount_bearer_auth_and_role_spoof(client: TestClient) -> None:
    # Free goods slab: buy 12 get 1 free -> 24 cases gets 2 free
    fg_res = client.post(
        "/api/v1/orders",
        json={
            "client_order_id": "ord-fg-001",
            "outlet_id": "OUT_1001",
            "items": [{"sku_id": "SKU_MANGO_250", "qty": 24, "applied_scheme_id": "SCH_2026_12_MANGO"}],
        },
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert fg_res.status_code == 200
    assert fg_res.json()["free_qty_awarded"] == 2
    assert fg_res.json()["discount_amount"] == 0.0

    # Flat amount slab: Lemon 15+ cases gets Rs 450 off (even on pan shop OUT_1003)
    flat_res = client.post(
        "/api/v1/orders",
        json={
            "client_order_id": "ord-flat-001",
            "outlet_id": "OUT_1003",
            "items": [{"sku_id": "SKU_LEMON_250", "qty": 15, "applied_scheme_id": "SCH_2026_12_LEMON"}],
        },
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert flat_res.status_code == 200
    assert flat_res.json()["discount_amount"] == 450.0
    assert flat_res.json()["gross_amount"] == 5400.0
    assert flat_res.json()["net_amount"] == 4950.0

    # Bearer token auth works for REP_102
    vp_res = client.get(
        "/api/v1/visit-plan/today?limit=10",
        headers={"Authorization": "Bearer REP_102"},
    )
    assert vp_res.status_code == 200
    assert vp_res.json()["rep_id"] == "REP_102"
    assert vp_res.json()["selected_count"] == 10

    # Role escalation header spoof blocked
    spoof_res = client.get(
        "/api/v1/admin/schemes",
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "admin"},
    )
    assert spoof_res.status_code == 403
    assert spoof_res.json()["error"]["code"] == "FORBIDDEN"

    # Approving unknown draft scheme returns 404 NOT_FOUND
    missing_res = client.post(
        "/api/v1/admin/schemes/SCH_DOES_NOT_EXIST/approve",
        headers={"X-Demo-User-Id": "ADM_01", "X-Demo-Role": "admin"},
    )
    assert missing_res.status_code == 404
    assert missing_res.json()["error"]["code"] == "NOT_FOUND"
