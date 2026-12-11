"""Deterministic seed data for FreshFizz Smart Sales Assistant."""
from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any, Dict, List, Tuple

from app.repositories.embeddings import embed_text

SEED_TODAY = date(2026, 12, 11)


def _q(sql: str, is_pg: bool) -> str:
    """Adapt SQLite ? placeholders to PostgreSQL %s when running on Postgres."""
    return sql.replace("?", "%s") if is_pg else sql


def seed_database(conn: Any, is_pg: bool = False) -> None:
    """Populate database tables with realistic FreshFizz personas, outlets, products, orders, and schemes."""
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM personas")
    row = cur.fetchone()
    count = row["cnt"] if isinstance(row, dict) or hasattr(row, "keys") else row[0]
    if count > 0:
        return

    # 1. Personas
    personas = [
        ("REP_101", "Ravi Kumar", "rep", "HYD_SOUTH", json.dumps(["HYD_SOUTH"]), "Telangana", 165, "te"),
        ("REP_102", "Priya Sharma", "rep", "VJA_CENTRAL", json.dumps(["VJA_CENTRAL"]), "Andhra Pradesh", 152, "te"),
        ("REP_103", "Ramesh Babu", "rep", "HYD_EAST", json.dumps(["HYD_EAST"]), "Telangana", 120, "te"),
        ("MGR_01", "Suresh Reddy", "manager", "HYD_SOUTH,HYD_EAST", json.dumps(["HYD_SOUTH", "HYD_EAST"]), "Telangana", 0, "en"),
        ("ADM_01", "Kavitha Nair", "admin", "ALL", json.dumps(["HYD_SOUTH", "HYD_EAST", "VJA_CENTRAL"]), "All", 0, "en"),
    ]
    cur.executemany(
        _q(
            """
            INSERT INTO personas (user_id, name, role, territory_id, territory_ids_json, region, beat_size, preferred_lang)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            is_pg,
        ),
        personas,
    )

    # 2. Products & Warehouse Stock
    products = [
        ("SKU_COLA_500", "FreshFizz Cola 500ml (24-pack)", "Carbonated", 480.0, 25.0, 0.14),
        ("SKU_LEMON_250", "FreshFizz Lemon Zing 250ml (24-pack)", "Carbonated", 360.0, 18.0, 0.15),
        ("SKU_MANGO_250", "FreshFizz Mango Burst 250ml (24-pack)", "Juice", 400.0, 20.0, 0.16),
        ("SKU_ORANGE_500", "FreshFizz Orange Fizz 500ml (24-pack)", "Carbonated", 460.0, 24.0, 0.14),
        ("SKU_WATER_1L", "FreshFizz Pure Aqua 1L (12-pack)", "Water", 180.0, 20.0, 0.18),
        ("SKU_SODA_750", "FreshFizz Club Soda 750ml (12-pack)", "Mixers", 220.0, 22.0, 0.17),
    ]
    cur.executemany(
        _q(
            "INSERT INTO products (sku_id, name, category, case_price, mrp, base_margin) VALUES (?, ?, ?, ?, ?, ?)",
            is_pg,
        ),
        products,
    )

    stock_rows = [
        ("WH_HYD_01", "SKU_COLA_500", 420, "2026-12-11T05:30:00Z"),
        ("WH_HYD_01", "SKU_LEMON_250", 310, "2026-12-11T05:30:00Z"),
        ("WH_HYD_01", "SKU_MANGO_250", 280, "2026-12-11T05:30:00Z"),
        ("WH_HYD_01", "SKU_ORANGE_500", 0, "2026-12-11T05:30:00Z"),
        ("WH_HYD_01", "SKU_WATER_1L", 550, "2026-12-11T05:30:00Z"),
        ("WH_HYD_01", "SKU_SODA_750", 190, "2026-12-11T05:30:00Z"),
    ]
    cur.executemany(
        _q(
            "INSERT INTO stock_snapshots (warehouse_id, sku_id, available_qty, updated_at) VALUES (?, ?, ?, ?)",
            is_pg,
        ),
        stock_rows,
    )

    # 3. Outlets (165 for REP_101, 152 for REP_102, 25 for REP_103)
    outlets: List[Tuple[str, str, str, str, str, str, str, int, str]] = []
    named_hyd_south = [
        ("OUT_1001", "Sri Lakshmi Kirana", "kirana", "Dilsukhnagar", 10),
        ("OUT_1002", "Balaji Bakery & Sweets", "bakery", "LB Nagar", 7),
        ("OUT_1003", "Venkateswara Pan Shop", "pan", "Malakpet", 5),
        ("OUT_1004", "Annapurna General & Kirana", "kirana", "Kothapet", 10),
        ("OUT_1005", "Royal Bakers & Cafe", "bakery", "Dilsukhnagar", 7),
        ("OUT_1006", "Srinivasa Super Kirana", "kirana", "Saidabad", 12),
        ("OUT_1007", "Metro Pan & Cold Drinks", "pan", "LB Nagar", 6),
        ("OUT_1008", "Sai Ganesh Kirana Mart", "kirana", "Dilsukhnagar", 10),
        ("OUT_1009", "Deccan Cream Bakery", "bakery", "Malakpet", 7),
        ("OUT_1010", "Padmavathi Provision Store", "kirana", "Kothapet", 14),
        ("OUT_1011", "New Star Pan Palace", "pan", "Saidabad", 5),
        ("OUT_1012", "Kaveri Kirana & Cool Point", "kirana", "LB Nagar", 10),
        ("OUT_1013", "Golden Crust Bakery", "bakery", "Kothapet", 8),
        ("OUT_1014", "Bhavani Kirana Stores", "kirana", "Malakpet", 11),
        ("OUT_1015", "Charminar Pan & Beverages", "pan", "Dilsukhnagar", 6),
    ]
    for oid, name, channel, area, cycle in named_hyd_south:
        outlets.append((oid, name, channel, "Telangana", "HYD_SOUTH", area, "REP_101", cycle, "2026-12-11T05:30:00Z"))

    hyd_south_areas = ["Dilsukhnagar", "LB Nagar", "Malakpet", "Kothapet", "Saidabad"]
    channels = ["kirana", "kirana", "bakery", "pan"]
    for idx in range(16, 166):
        oid = f"OUT_{1000 + idx}"
        ch = channels[idx % len(channels)]
        area = hyd_south_areas[idx % len(hyd_south_areas)]
        suffix = {"kirana": "Kirana", "bakery": "Bakery", "pan": "Pan Corner"}[ch]
        name = f"{area} {suffix} #{idx}"
        cycle = 7 + (idx % 8)
        outlets.append((oid, name, ch, "Telangana", "HYD_SOUTH", area, "REP_101", cycle, "2026-12-11T05:30:00Z"))

    named_vja = [
        ("OUT_2001", "Amaravati Super Kirana", "kirana", "Benz Circle", 10),
        ("OUT_2002", "Krishna Bakery Junction", "bakery", "MG Road", 7),
        ("OUT_2003", "Vijayawada Pan & Juice", "pan", "Patamata", 5),
    ]
    for oid, name, channel, area, cycle in named_vja:
        outlets.append((oid, name, channel, "Andhra Pradesh", "VJA_CENTRAL", area, "REP_102", cycle, "2026-12-11T05:30:00Z"))

    vja_areas = ["Benz Circle", "MG Road", "Patamata", "Governorpet", "Auto Nagar"]
    for idx in range(4, 153):
        oid = f"OUT_{2000 + idx}"
        ch = channels[idx % len(channels)]
        area = vja_areas[idx % len(vja_areas)]
        suffix = {"kirana": "Kirana", "bakery": "Bakery", "pan": "Pan Shop"}[ch]
        name = f"{area} {suffix} #{idx}"
        cycle = 7 + (idx % 7)
        outlets.append((oid, name, ch, "Andhra Pradesh", "VJA_CENTRAL", area, "REP_102", cycle, "2026-12-11T05:30:00Z"))

    hyd_east_areas = ["Uppal", "Habsiguda", "Nacharam", "Tarnaka"]
    for idx in range(1, 26):
        oid = f"OUT_{3000 + idx}"
        ch = channels[idx % len(channels)]
        area = hyd_east_areas[idx % len(hyd_east_areas)]
        name = f"Uppal Mart Kirana" if idx == 1 else f"{area} Store #{idx}"
        cycle = 8 + (idx % 6)
        outlets.append((oid, name, ch, "Telangana", "HYD_EAST", area, "REP_103", cycle, "2026-12-11T05:30:00Z"))

    cur.executemany(
        _q(
            """
            INSERT INTO outlets (outlet_id, name, channel, region, territory_id, area, assigned_rep_id, avg_order_cycle_days, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            is_pg,
        ),
        outlets,
    )

    # 4. Schemes (5 active, 2 expired) + Slabs + Chunks
    schemes = [
        (
            "SCH_2026_12_COLA",
            "CIR-DEC-2026-TG-AP p.2",
            "December Cola Tiered Slab",
            "percentage",
            "Telangana",
            "SKU_COLA_500",
            json.dumps([]),
            json.dumps(["pan"]),
            "2026-12-01",
            "2026-12-31",
            1,
            None,
            None,
            "active",
            "ADM_01",
            "2026-12-01T08:00:00Z",
            "Cola Kirana & Bakery Slab: 5% off at 10+ cases, 8% off at 25+ cases (valid till Dec 31, 2026). Pan channel excluded.",
        ),
        (
            "SCH_2026_12_MANGO",
            "CIR-DEC-2026-TG-AP p.3",
            "Mango Burst Free-Goods Offer",
            "free_goods",
            "Telangana",
            "SKU_MANGO_250",
            json.dumps([]),
            json.dumps(["pan"]),
            "2026-12-01",
            "2026-12-31",
            1,
            None,
            None,
            "active",
            "ADM_01",
            "2026-12-01T08:00:00Z",
            "Buy 12 cases FreshFizz Mango Burst 250ml, get 1 case free (kirana & bakery only; pan excluded).",
        ),
        (
            "SCH_2026_12_LEMON",
            "CIR-DEC-2026-TG-AP p.4",
            "Lemon Zing All-Channel Flat Discount",
            "flat_amount",
            None,
            "SKU_LEMON_250",
            json.dumps([]),
            json.dumps([]),
            "2026-12-01",
            "2026-12-31",
            1,
            None,
            None,
            "active",
            "ADM_01",
            "2026-12-01T08:00:00Z",
            "All-channel Lemon Zing flat discount: Rs 200 off at 8+ cases, Rs 450 off at 15+ cases (kirana, bakery, pan).",
        ),
        (
            "SCH_2026_12_WATER",
            "CIR-DEC-2026-TG-AP p.5",
            "Pure Aqua 1L Winter Bulk Slab",
            "percentage",
            None,
            "SKU_WATER_1L",
            json.dumps([]),
            json.dumps([]),
            "2026-12-01",
            "2026-12-31",
            1,
            None,
            None,
            "active",
            "ADM_01",
            "2026-12-01T08:00:00Z",
            "Pure Aqua 1L 6% off on 20+ cases across all regions and channels.",
        ),
        (
            "SCH_2026_12_AP_COLA",
            "CIR-DEC-2026-TG-AP p.6",
            "Andhra Pradesh Cola December Slab",
            "percentage",
            "Andhra Pradesh",
            "SKU_COLA_500",
            json.dumps([]),
            json.dumps(["pan"]),
            "2026-12-01",
            "2026-12-31",
            1,
            None,
            None,
            "active",
            "ADM_01",
            "2026-12-01T08:00:00Z",
            "Andhra Pradesh Cola Slab: 4% off at 10+ cases, 7% off at 20+ cases for kirana & bakery.",
        ),
        (
            "SCH_2026_11_FESTIVAL_COLA",
            "CIR-NOV-2026-TG p.1",
            "November Festival Cola Mega Slab",
            "percentage",
            "Telangana",
            "SKU_COLA_500",
            json.dumps([]),
            json.dumps([]),
            "2026-11-01",
            "2026-11-30",
            1,
            None,
            None,
            "expired",
            "ADM_01",
            "2026-11-01T08:00:00Z",
            "November Festival Cola Mega Slab: 12% off on 10+ cases (EXPIRED on 2026-11-30).",
        ),
        (
            "SCH_2026_11_PAN_SODA",
            "CIR-NOV-2026-TG p.3",
            "November Club Soda Pan Offer",
            "flat_amount",
            "Telangana",
            "SKU_SODA_750",
            json.dumps([]),
            json.dumps([]),
            "2026-11-01",
            "2026-11-30",
            1,
            None,
            None,
            "expired",
            "ADM_01",
            "2026-11-01T08:00:00Z",
            "November Club Soda flat Rs 150 off on 5+ cases (EXPIRED on 2026-11-30).",
        ),
    ]
    cur.executemany(
        _q(
            """
            INSERT INTO scheme_rules (
                scheme_id, circular_id, title, benefit_type, region, sku_id,
                combo_skus_json, excluded_channels_json, valid_from, valid_to,
                version, superseded_by, supersedes_scheme_id, status, approved_by, approved_at, circular_notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            is_pg,
        ),
        schemes,
    )

    slabs = [
        ("SLAB_COLA_1", "SCH_2026_12_COLA", 10, 5.0, 0, 0.0),
        ("SLAB_COLA_2", "SCH_2026_12_COLA", 25, 8.0, 0, 0.0),
        ("SLAB_MANGO_1", "SCH_2026_12_MANGO", 12, 0.0, 1, 0.0),
        ("SLAB_LEMON_1", "SCH_2026_12_LEMON", 8, 0.0, 0, 200.0),
        ("SLAB_LEMON_2", "SCH_2026_12_LEMON", 15, 0.0, 0, 450.0),
        ("SLAB_WATER_1", "SCH_2026_12_WATER", 20, 6.0, 0, 0.0),
        ("SLAB_AP_COLA_1", "SCH_2026_12_AP_COLA", 10, 4.0, 0, 0.0),
        ("SLAB_AP_COLA_2", "SCH_2026_12_AP_COLA", 20, 7.0, 0, 0.0),
        ("SLAB_NOV_COLA_1", "SCH_2026_11_FESTIVAL_COLA", 10, 12.0, 0, 0.0),
        ("SLAB_NOV_SODA_1", "SCH_2026_11_PAN_SODA", 5, 0.0, 0, 150.0),
    ]
    cur.executemany(
        _q(
            "INSERT INTO scheme_slabs (slab_id, scheme_id, min_qty, discount_pct, free_qty, flat_amount) VALUES (?, ?, ?, ?, ?, ?)",
            is_pg,
        ),
        slabs,
    )

    chunks_raw = [
        (
            "CHK_COLA_EN",
            "CIR-DEC-2026-TG-AP p.2",
            "SCH_2026_12_COLA",
            "Cola Kirana & Bakery Slab",
            "December Cola Tiered Slab for Telangana kirana and bakery outlets: 5% off on 10+ cases and 8% off on 25+ cases of FreshFizz Cola 500ml. Pan shops excluded. Valid till 2026-12-31.",
            "Telangana",
            "active",
            "2026-12-01",
            "2026-12-31",
        ),
        (
            "CHK_COLA_TE",
            "CIR-DEC-2026-TG-AP p.2",
            "SCH_2026_12_COLA",
            "కోలా కిరాణా & బేకరీ స్కీమ్",
            "తెలంగాణ కిరాణా మరియు బేకరీ షాపులకు FreshFizz Cola 500ml 10+ కేసులకు 5% తగ్గింపు, 25+ కేసులకు 8% తగ్గింపు (2026-12-31 వరకు).",
            "Telangana",
            "active",
            "2026-12-01",
            "2026-12-31",
        ),
        (
            "CHK_MANGO_EN",
            "CIR-DEC-2026-TG-AP p.3",
            "SCH_2026_12_MANGO",
            "Mango Burst Free Goods",
            "FreshFizz Mango Burst 250ml scheme for Telangana kirana and bakery: Buy 12 cases and get 1 case free. Pan channel excluded. Valid till 2026-12-31.",
            "Telangana",
            "active",
            "2026-12-01",
            "2026-12-31",
        ),
        (
            "CHK_LEMON_EN",
            "CIR-DEC-2026-TG-AP p.4",
            "SCH_2026_12_LEMON",
            "Lemon Zing All-Channel Offer",
            "FreshFizz Lemon Zing 250ml flat discount across kirana, bakery, and pan shops: Rs 200 off at 8+ cases, Rs 450 off at 15+ cases. Valid till 2026-12-31.",
            None,
            "active",
            "2026-12-01",
            "2026-12-31",
        ),
        (
            "CHK_WATER_EN",
            "CIR-DEC-2026-TG-AP p.5",
            "SCH_2026_12_WATER",
            "Pure Aqua 1L Bulk Slab",
            "FreshFizz Pure Aqua 1L winter bulk scheme: 6% off on 20+ cases for all channels including pan, kirana, and bakery. Valid till 2026-12-31.",
            None,
            "active",
            "2026-12-01",
            "2026-12-31",
        ),
        (
            "CHK_AP_COLA_EN",
            "CIR-DEC-2026-TG-AP p.6",
            "SCH_2026_12_AP_COLA",
            "Andhra Pradesh Cola Slab",
            "Andhra Pradesh Cola 500ml scheme for kirana and bakery: 4% off on 10+ cases, 7% off on 20+ cases. Valid till 2026-12-31.",
            "Andhra Pradesh",
            "active",
            "2026-12-01",
            "2026-12-31",
        ),
        (
            "CHK_NOV_COLA_EXP",
            "CIR-NOV-2026-TG p.1",
            "SCH_2026_11_FESTIVAL_COLA",
            "November Festival Cola (Expired)",
            "Expired November Festival Cola 12% discount scheme ended on 2026-11-30.",
            "Telangana",
            "expired",
            "2026-11-01",
            "2026-11-30",
        ),
    ]
    chunk_rows = []
    for cid, circ, sid, sec, content, reg, st, vf, vt in chunks_raw:
        chunk_rows.append((cid, circ, sid, sec, content, json.dumps(embed_text(f"{sec} {content}")), reg, st, vf, vt))
    cur.executemany(
        _q(
            """
            INSERT INTO scheme_chunks (chunk_id, circular_id, scheme_id, section_title, content, embedding_json, region, status, valid_from, valid_to)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            is_pg,
        ),
        chunk_rows,
    )

    # 5. Historical Orders (8-week window so order-drop & visit-plan signals are genuine)
    price_map: Dict[str, float] = {p[0]: p[3] for p in products}
    outlet_meta: Dict[str, Tuple[str, str, str]] = {o[0]: (o[4], o[5], o[6]) for o in outlets}  # terr, area, rep

    orders_to_insert: List[Tuple[str, str, str, str, str, str, str, int, float, float, int, float, str, str, str, str]] = []
    order_seq = 10001

    def add_hist_order(
        outlet_id: str,
        sku_id: str,
        qty: int,
        days_ago: int,
        scheme_id: str = "",
        discount_pct: float = 0.0,
    ) -> None:
        nonlocal order_seq
        terr, area, rep_id = outlet_meta[outlet_id]
        odate = (SEED_TODAY - timedelta(days=days_ago)).isoformat()
        gross = round(qty * price_map[sku_id], 2)
        disc = round(gross * (discount_pct / 100.0), 2)
        net = round(gross - disc, 2)
        oid = f"ORD_{order_seq}"
        cid = f"seed-ord-{order_seq}"
        order_seq += 1
        orders_to_insert.append(
            (
                oid,
                cid,
                outlet_id,
                rep_id,
                terr,
                area,
                sku_id,
                qty,
                gross,
                disc,
                0,
                net,
                scheme_id or None,
                odate,
                "data_lake_sync",
                f"{odate}T11:00:00Z",
            )
        )

    # Hero outlet OUT_1001 (Sri Lakshmi Kirana):
    # Prior 4w (29-56 days ago): 40 cases Cola + 20 cases Orange = 60 cases
    # Recent 4w (0-28 days ago): 22 cases Cola (16 days ago), 0 Orange (stockout!), expired Nov scheme
    add_hist_order("OUT_1001", "SKU_COLA_500", 20, 48, "SCH_2026_11_FESTIVAL_COLA", 12.0)
    add_hist_order("OUT_1001", "SKU_ORANGE_500", 20, 40)
    add_hist_order("OUT_1001", "SKU_COLA_500", 20, 32, "SCH_2026_11_FESTIVAL_COLA", 12.0)
    add_hist_order("OUT_1001", "SKU_COLA_500", 22, 16)

    # OUT_1002 (Balaji Bakery): strong drop + overdue
    add_hist_order("OUT_1002", "SKU_MANGO_250", 25, 45)
    add_hist_order("OUT_1002", "SKU_COLA_500", 15, 35)
    add_hist_order("OUT_1002", "SKU_MANGO_250", 12, 12)

    # OUT_1003 (Venkateswara Pan Shop): buys Lemon & Water
    add_hist_order("OUT_1003", "SKU_LEMON_250", 16, 38)
    add_hist_order("OUT_1003", "SKU_SODA_750", 10, 31, "SCH_2026_11_PAN_SODA", 0.0)
    add_hist_order("OUT_1003", "SKU_LEMON_250", 8, 9)

    # Seed realistic orders across REP_101's top 45 outlets + remainder of 165 beat
    for idx in range(4, 166):
        oid = f"OUT_{1000 + idx}"
        # Create a clear gradient of urgency so top 35 are distinct and meaningful
        if idx <= 20:
            days_last = 12 + (idx % 6)
            prior_qty = 24 + (idx % 10)
            recent_qty = 14 + (idx % 5)
            sku = "SKU_COLA_500" if idx % 3 != 0 else "SKU_MANGO_250"
        elif idx <= 40:
            days_last = 9 + (idx % 5)
            prior_qty = 18 + (idx % 6)
            recent_qty = 14 + (idx % 4)
            sku = "SKU_LEMON_250" if idx % 2 == 0 else "SKU_WATER_1L"
        else:
            days_last = 2 + (idx % 6)
            prior_qty = 12 + (idx % 5)
            recent_qty = 12 + (idx % 6)
            sku = "SKU_COLA_500" if idx % 2 == 0 else "SKU_LEMON_250"

        add_hist_order(oid, sku, prior_qty, 38 + (idx % 10))
        if idx % 4 == 0 and idx <= 25:
            add_hist_order(oid, "SKU_ORANGE_500", 10, 35)
        add_hist_order(oid, sku, recent_qty, days_last)

    # Seed orders for REP_102 (VJA_CENTRAL)
    for idx in range(1, 35):
        oid = f"OUT_{2000 + idx}"
        sku = "SKU_COLA_500" if idx % 2 == 0 else "SKU_LEMON_250"
        add_hist_order(oid, sku, 20, 36 + (idx % 7))
        add_hist_order(oid, sku, 15, 6 + (idx % 10))

    # Seed orders for REP_103 (HYD_EAST) so MGR_01 sees both HYD_SOUTH and HYD_EAST
    for idx in range(1, 26):
        oid = f"OUT_{3000 + idx}"
        sku = "SKU_COLA_500" if idx % 2 == 1 else "SKU_MANGO_250"
        add_hist_order(oid, sku, 28, 33 + (idx % 6))
        add_hist_order(oid, sku, 24, 3 + (idx % 5))

    cur.executemany(
        _q(
            """
            INSERT INTO orders (
                order_id, client_order_id, outlet_id, rep_id, territory_id, area,
                sku_id, qty, gross_amount, discount_amount, free_qty_awarded, net_amount,
                applied_scheme_id, order_date, source, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            is_pg,
        ),
        orders_to_insert,
    )

    # 6. Build initial sales_rollup from orders
    round_expr = "ROUND(SUM(net_amount)::numeric, 2)::double precision" if is_pg else "ROUND(SUM(net_amount), 2)"
    cur.execute(
        f"""
        INSERT INTO sales_rollup (territory_id, area, rep_id, sku_id, order_count, total_cases, total_amount, updated_at)
        SELECT
            territory_id,
            area,
            rep_id,
            sku_id,
            COUNT(*) AS order_count,
            SUM(qty) AS total_cases,
            {round_expr} AS total_amount,
            '2026-12-11T06:00:00Z' AS updated_at
        FROM orders
        GROUP BY territory_id, area, rep_id, sku_id
        """
    )

    conn.commit()
