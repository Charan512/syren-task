"""Tests for multilingual Q&A assistant, RLS isolation, diagnostics, and admin HITL cache purge."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.agents.assistant import verify_numeric_grounding


def test_assistant_multilingual_tenglish_hindi_english(client: TestClient) -> None:
    # Tenglish query
    te_res = client.post(
        "/api/v1/assistant/query",
        json={"query": "Ee shop ki ee month scheme enti?", "outlet_id": "OUT_1001", "preferred_lang": "auto"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert te_res.status_code == 200
    te_body = te_res.json()
    assert te_body["detected_lang"] == "te"
    assert te_body["intent"] == "scheme_lookup"
    assert te_body["rls_enforced_rep_id"] == "REP_101"
    assert te_body["placeholder_template"]
    assert te_body["filled_values"]["outlet_name"] == "Sri Lakshmi Kirana"
    assert len(te_body["grounded_schemes"]) >= 1
    assert te_body["cache_hit"] is False

    # Repeat Tenglish query hits cache
    te_res2 = client.post(
        "/api/v1/assistant/query",
        json={"query": "Ee shop ki ee month scheme enti?", "outlet_id": "OUT_1001", "preferred_lang": "auto"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert te_res2.status_code == 200
    assert te_res2.json()["cache_hit"] is True

    # Hindi / Hinglish query
    hi_res = client.post(
        "/api/v1/assistant/query",
        json={"query": "Is dukan ke liye kya scheme hai?", "outlet_id": "OUT_1002", "preferred_lang": "auto"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert hi_res.status_code == 200
    assert hi_res.json()["detected_lang"] == "hi"
    assert hi_res.json()["intent"] == "scheme_lookup"

    # English order drop diagnostics
    drop_res = client.post(
        "/api/v1/assistant/query",
        json={"query": "Why did orders drop for Sri Lakshmi Kirana?", "outlet_id": "OUT_1001", "preferred_lang": "en"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert drop_res.status_code == 200
    drop_body = drop_res.json()
    assert drop_body["intent"] == "order_drop_analysis"
    assert drop_body["order_diagnostics"] is not None
    assert "SKU_ORANGE_500" in drop_body["order_diagnostics"]["stockout_skus"]
    assert drop_body["order_diagnostics"]["drop_pct"] > 0


def test_assistant_rls_blocks_other_rep_outlet(client: TestClient) -> None:
    res = client.post(
        "/api/v1/assistant/query",
        json={"query": "What scheme applies to this outlet?", "outlet_id": "OUT_2001", "preferred_lang": "en"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "OUTLET_NOT_ACCESSIBLE"


def test_admin_scheme_upload_approve_and_cache_purge(client: TestClient) -> None:
    # Non-admin blocked
    for role, uid in [("rep", "REP_101"), ("manager", "MGR_01")]:
        r = client.get("/api/v1/admin/schemes", headers={"X-Demo-User-Id": uid, "X-Demo-Role": role})
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "FORBIDDEN"

    # Warm Q&A cache + visit plan cache in Telangana
    qa_warm = client.post(
        "/api/v1/assistant/query",
        json={"query": "Mango scheme for this shop?", "outlet_id": "OUT_1001", "preferred_lang": "en"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert qa_warm.status_code == 200
    assert qa_warm.json()["cache_hit"] is False

    # Upload draft scheme superseding SCH_2026_12_MANGO
    upload_res = client.post(
        "/api/v1/admin/schemes/upload",
        json={
            "title": "Mid-Month Mango Boost",
            "circular_id": "CIR-DEC-2026-CORR-1",
            "sku_id": "SKU_MANGO_250",
            "benefit_type": "free_goods",
            "region": "Telangana",
            "excluded_channels": ["pan"],
            "valid_from": "2026-12-11",
            "valid_to": "2026-12-31",
            "supersedes_scheme_id": "SCH_2026_12_MANGO",
            "slabs": [{"min_qty": 10, "discount_pct": 0.0, "free_qty": 1, "flat_amount": 0.0}],
            "circular_notes": "Buy 10 cases Mango 250ml, get 1 case free (kirana & bakery only).",
        },
        headers={"X-Demo-User-Id": "ADM_01", "X-Demo-Role": "admin"},
    )
    assert upload_res.status_code == 200
    draft = upload_res.json()
    assert draft["status"] == "draft"
    assert draft["version"] == 2

    # Draft must NOT appear in active Q&A before approval
    qa_before_approve = client.post(
        "/api/v1/assistant/query",
        json={"query": "Mango scheme for this shop?", "outlet_id": "OUT_1001", "preferred_lang": "en"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    assert qa_before_approve.json()["cache_hit"] is True
    scheme_ids_before = {s["scheme_id"] for s in qa_before_approve.json()["grounded_schemes"]}
    assert draft["scheme_id"] not in scheme_ids_before

    # Approve draft
    approve_res = client.post(
        f"/api/v1/admin/schemes/{draft['scheme_id']}/approve",
        headers={"X-Demo-User-Id": "ADM_01", "X-Demo-Role": "admin"},
    )
    assert approve_res.status_code == 200
    app_body = approve_res.json()
    assert app_body["status"] == "active"
    assert app_body["expired_scheme_id"] == "SCH_2026_12_MANGO"
    assert app_body["cache_cleared_keys"] >= 1

    # Q&A cache was purged and now returns the newly approved V2 scheme!
    qa_after_approve = client.post(
        "/api/v1/assistant/query",
        json={"query": "Mango scheme for this shop?", "outlet_id": "OUT_1001", "preferred_lang": "en"},
        headers={"X-Demo-User-Id": "REP_101", "X-Demo-Role": "rep"},
    )
    after_body = qa_after_approve.json()
    assert after_body["cache_hit"] is False
    scheme_ids_after = {s["scheme_id"] for s in after_body["grounded_schemes"]}
    assert draft["scheme_id"] in scheme_ids_after
    assert "SCH_2026_12_MANGO" not in scheme_ids_after


def test_numeric_guard_rejects_fabricated_discount() -> None:
    allowed = {"10", "25", "5", "8", "500", "24", "2026", "12", "31"}
    assert verify_numeric_grounding("Order 10+ cases for 5% off or 25+ cases for 8% off.", allowed) is True
    assert verify_numeric_grounding("Special 50% discount today!", allowed) is False
