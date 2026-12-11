"""Dual-backend repository (PostgreSQL 14+ with native RLS, plus SQLite fallback for isolated tests)."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple

from app.repositories.embeddings import embed_text, hybrid_score
from app.repositories.seed import seed_database

SQLITE_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS personas (
    user_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    territory_id TEXT NOT NULL,
    territory_ids_json TEXT NOT NULL,
    region TEXT NOT NULL,
    beat_size INTEGER NOT NULL DEFAULT 0,
    preferred_lang TEXT NOT NULL DEFAULT 'en'
);

CREATE TABLE IF NOT EXISTS outlets (
    outlet_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('kirana', 'bakery', 'pan')),
    region TEXT NOT NULL,
    territory_id TEXT NOT NULL,
    area TEXT NOT NULL,
    assigned_rep_id TEXT NOT NULL,
    avg_order_cycle_days INTEGER NOT NULL DEFAULT 10,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    sku_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    case_price REAL NOT NULL,
    mrp REAL NOT NULL,
    base_margin REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS stock_snapshots (
    warehouse_id TEXT NOT NULL,
    sku_id TEXT PRIMARY KEY,
    available_qty INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    client_order_id TEXT NOT NULL UNIQUE,
    outlet_id TEXT NOT NULL,
    rep_id TEXT NOT NULL,
    territory_id TEXT NOT NULL,
    area TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    qty INTEGER NOT NULL,
    gross_amount REAL NOT NULL,
    discount_amount REAL NOT NULL,
    free_qty_awarded INTEGER NOT NULL DEFAULT 0,
    net_amount REAL NOT NULL,
    applied_scheme_id TEXT,
    order_date TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scheme_rules (
    scheme_id TEXT PRIMARY KEY,
    circular_id TEXT NOT NULL,
    title TEXT NOT NULL,
    benefit_type TEXT NOT NULL CHECK (benefit_type IN ('percentage', 'free_goods', 'flat_amount')),
    region TEXT,
    sku_id TEXT NOT NULL,
    combo_skus_json TEXT NOT NULL DEFAULT '[]',
    excluded_channels_json TEXT NOT NULL DEFAULT '[]',
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    superseded_by TEXT,
    supersedes_scheme_id TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'expired')),
    approved_by TEXT,
    approved_at TEXT,
    circular_notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS scheme_slabs (
    slab_id TEXT PRIMARY KEY,
    scheme_id TEXT NOT NULL,
    min_qty INTEGER NOT NULL,
    discount_pct REAL NOT NULL DEFAULT 0.0,
    free_qty INTEGER NOT NULL DEFAULT 0,
    flat_amount REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS scheme_chunks (
    chunk_id TEXT PRIMARY KEY,
    circular_id TEXT NOT NULL,
    scheme_id TEXT NOT NULL,
    section_title TEXT NOT NULL,
    content TEXT NOT NULL,
    embedding_json TEXT NOT NULL,
    region TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'expired')),
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sales_rollup (
    territory_id TEXT NOT NULL,
    area TEXT NOT NULL,
    rep_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    order_count INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    total_amount REAL NOT NULL DEFAULT 0.0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (territory_id, area, rep_id, sku_id)
);

CREATE TABLE IF NOT EXISTS qa_audit_logs (
    log_id TEXT PRIMARY KEY,
    rep_id TEXT NOT NULL,
    outlet_id TEXT,
    query_text TEXT NOT NULL,
    lang TEXT NOT NULL,
    intent TEXT NOT NULL,
    tool_calls_json TEXT NOT NULL,
    cited_scheme_ids_json TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
"""

PG_SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS personas (
    user_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    territory_id TEXT NOT NULL,
    territory_ids_json TEXT NOT NULL,
    region TEXT NOT NULL,
    beat_size INTEGER NOT NULL DEFAULT 0,
    preferred_lang TEXT NOT NULL DEFAULT 'en'
);

CREATE TABLE IF NOT EXISTS outlets (
    outlet_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('kirana', 'bakery', 'pan')),
    region TEXT NOT NULL,
    territory_id TEXT NOT NULL,
    area TEXT NOT NULL,
    assigned_rep_id TEXT NOT NULL,
    avg_order_cycle_days INTEGER NOT NULL DEFAULT 10,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    sku_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    case_price DOUBLE PRECISION NOT NULL,
    mrp DOUBLE PRECISION NOT NULL,
    base_margin DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS stock_snapshots (
    warehouse_id TEXT NOT NULL,
    sku_id TEXT PRIMARY KEY,
    available_qty INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    client_order_id TEXT NOT NULL UNIQUE,
    outlet_id TEXT NOT NULL,
    rep_id TEXT NOT NULL,
    territory_id TEXT NOT NULL,
    area TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    qty INTEGER NOT NULL,
    gross_amount DOUBLE PRECISION NOT NULL,
    discount_amount DOUBLE PRECISION NOT NULL,
    free_qty_awarded INTEGER NOT NULL DEFAULT 0,
    net_amount DOUBLE PRECISION NOT NULL,
    applied_scheme_id TEXT,
    order_date TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scheme_rules (
    scheme_id TEXT PRIMARY KEY,
    circular_id TEXT NOT NULL,
    title TEXT NOT NULL,
    benefit_type TEXT NOT NULL CHECK (benefit_type IN ('percentage', 'free_goods', 'flat_amount')),
    region TEXT,
    sku_id TEXT NOT NULL,
    combo_skus_json TEXT NOT NULL DEFAULT '[]',
    excluded_channels_json TEXT NOT NULL DEFAULT '[]',
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    superseded_by TEXT,
    supersedes_scheme_id TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'expired')),
    approved_by TEXT,
    approved_at TEXT,
    circular_notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS scheme_slabs (
    slab_id TEXT PRIMARY KEY,
    scheme_id TEXT NOT NULL REFERENCES scheme_rules(scheme_id) ON DELETE CASCADE,
    min_qty INTEGER NOT NULL,
    discount_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    free_qty INTEGER NOT NULL DEFAULT 0,
    flat_amount DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS scheme_chunks (
    chunk_id TEXT PRIMARY KEY,
    circular_id TEXT NOT NULL,
    scheme_id TEXT NOT NULL,
    section_title TEXT NOT NULL,
    content TEXT NOT NULL,
    embedding_json TEXT NOT NULL,
    region TEXT,
    status TEXT NOT NULL CHECK (status IN ('draft', 'active', 'expired')),
    valid_from TEXT NOT NULL,
    valid_to TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_scheme_chunks_fts
    ON scheme_chunks USING gin (to_tsvector('simple', section_title || ' ' || content));

CREATE TABLE IF NOT EXISTS sales_rollup (
    territory_id TEXT NOT NULL,
    area TEXT NOT NULL,
    rep_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    order_count INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    total_amount DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (territory_id, area, rep_id, sku_id)
);

CREATE TABLE IF NOT EXISTS qa_audit_logs (
    log_id TEXT PRIMARY KEY,
    rep_id TEXT NOT NULL,
    outlet_id TEXT,
    query_text TEXT NOT NULL,
    lang TEXT NOT NULL,
    intent TEXT NOT NULL,
    tool_calls_json TEXT NOT NULL,
    cited_scheme_ids_json TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

-- Real PostgreSQL Row-Level Security (RLS) on outlets and orders
ALTER TABLE outlets ENABLE ROW LEVEL SECURITY;
ALTER TABLE outlets FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rep_outlet_isolation ON outlets;
CREATE POLICY rep_outlet_isolation ON outlets
    USING (
        current_setting('app.user_role', true) IN ('admin', 'manager', 'system')
        OR assigned_rep_id = current_setting('app.current_rep_id', true)
    )
    WITH CHECK (
        current_setting('app.user_role', true) IN ('admin', 'system')
        OR assigned_rep_id = current_setting('app.current_rep_id', true)
    );

ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS rep_order_isolation ON orders;
CREATE POLICY rep_order_isolation ON orders
    USING (
        current_setting('app.user_role', true) IN ('admin', 'manager', 'system')
        OR rep_id = current_setting('app.current_rep_id', true)
    )
    WITH CHECK (
        current_setting('app.user_role', true) IN ('admin', 'system')
        OR rep_id = current_setting('app.current_rep_id', true)
    );
"""


def _sqlite_path_from_url(database_url: str, use_in_memory: bool) -> str:
    if use_in_memory or database_url.strip() == "sqlite:///:memory:":
        return ":memory:"
    if database_url.startswith("sqlite:///"):
        return database_url[len("sqlite:///") :]
    return database_url


class StoreRepository:
    """Thread-safe repository supporting PostgreSQL (with native RLS) and SQLite fallback."""

    def __init__(
        self,
        database_url: str = "postgresql://freshfizz_app@localhost:5432/freshfizz",
        use_in_memory: bool = False,
    ) -> None:
        self._lock = threading.RLock()
        self._database_url = database_url
        self._is_pg = (not use_in_memory) and database_url.strip().startswith("postgresql")

        if self._is_pg:
            import psycopg2
            import psycopg2.extras

            # Normalize sqlalchemy-style postgresql+psycopg2:// if provided
            pg_dsn = database_url.replace("postgresql+psycopg2://", "postgresql://").replace(
                "postgresql+psycopg://", "postgresql://"
            )
            self._conn = psycopg2.connect(pg_dsn, cursor_factory=psycopg2.extras.RealDictCursor)
        else:
            self._db_path = _sqlite_path_from_url(database_url, use_in_memory)
            self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row

        self.init_and_seed()

    def _sql(self, query: str) -> str:
        return query.replace("?", "%s") if self._is_pg else query

    @contextmanager
    def _tx(self, role: str = "system", rep_id: str = "") -> Iterator[Any]:
        """Run a database transaction with PostgreSQL RLS session variables bound."""
        with self._lock:
            cur = self._conn.cursor()
            try:
                if self._is_pg:
                    cur.execute("SELECT set_config('app.user_role', %s, true)", (role,))
                    cur.execute("SELECT set_config('app.current_rep_id', %s, true)", (rep_id,))
                yield cur
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def init_and_seed(self) -> None:
        """Create schema/RLS policies and load deterministic seed data if empty."""
        with self._lock:
            if self._is_pg:
                with self._tx(role="system") as cur:
                    cur.execute(PG_SCHEMA_DDL)
                    seed_database(self._conn, is_pg=True)
            else:
                self._conn.executescript(SQLITE_SCHEMA_DDL)
                seed_database(self._conn, is_pg=False)

    def ping(self) -> bool:
        """Verify DB connectivity."""
        with self._tx() as cur:
            cur.execute("SELECT 1 AS ok")
            row = cur.fetchone()
            return int(row["ok"] if isinstance(row, dict) or hasattr(row, "keys") else row[0]) == 1

    # --- Personas / Auth ---

    def list_personas(self) -> List[Dict[str, Any]]:
        """Return demo personas."""
        with self._tx() as cur:
            cur.execute(
                """
                SELECT user_id, name, role, territory_id, territory_ids_json, region, beat_size, preferred_lang
                FROM personas
                ORDER BY CASE role WHEN 'rep' THEN 1 WHEN 'manager' THEN 2 ELSE 3 END, user_id
                """
            )
            return [self._row_to_persona(r) for r in cur.fetchall()]

    def get_persona(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Fetch a persona by user_id."""
        with self._tx() as cur:
            cur.execute(
                self._sql(
                    """
                    SELECT user_id, name, role, territory_id, territory_ids_json, region, beat_size, preferred_lang
                    FROM personas WHERE user_id = ?
                    """
                ),
                (user_id,),
            )
            row = cur.fetchone()
            return self._row_to_persona(row) if row else None

    @staticmethod
    def _row_to_persona(row: Any) -> Dict[str, Any]:
        return {
            "user_id": row["user_id"],
            "name": row["name"],
            "role": row["role"],
            "territory_id": row["territory_id"],
            "territory_ids": json.loads(row["territory_ids_json"]),
            "region": row["region"],
            "beat_size": int(row["beat_size"]),
            "preferred_lang": row["preferred_lang"],
        }

    # --- Outlets & Orders (PostgreSQL RLS-enforced) ---

    def get_outlet_raw(self, outlet_id: str) -> Optional[Dict[str, Any]]:
        """Internal lookup by outlet_id before explicit RLS error messaging."""
        with self._tx(role="system") as cur:
            cur.execute(self._sql("SELECT * FROM outlets WHERE outlet_id = ?"), (outlet_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    def list_outlets_for_rep(self, rep_id: str) -> List[Dict[str, Any]]:
        """RLS-enforced outlet list assigned strictly to rep_id."""
        with self._tx(role="rep", rep_id=rep_id) as cur:
            cur.execute(
                self._sql("SELECT * FROM outlets WHERE assigned_rep_id = ? ORDER BY outlet_id"),
                (rep_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    def list_all_orders_for_rep(self, rep_id: str) -> List[Dict[str, Any]]:
        """RLS-enforced historical orders for rep_id."""
        with self._tx(role="rep", rep_id=rep_id) as cur:
            cur.execute(
                self._sql("SELECT * FROM orders WHERE rep_id = ? ORDER BY order_date DESC"),
                (rep_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    def list_orders_for_outlet(self, outlet_id: str, rep_id: str) -> List[Dict[str, Any]]:
        """RLS-enforced orders for a specific outlet owned by rep_id."""
        with self._tx(role="rep", rep_id=rep_id) as cur:
            cur.execute(
                self._sql("SELECT * FROM orders WHERE outlet_id = ? AND rep_id = ? ORDER BY order_date DESC"),
                (outlet_id, rep_id),
            )
            return [dict(r) for r in cur.fetchall()]

    # --- Products & Stock ---

    def list_products_with_stock(self) -> List[Dict[str, Any]]:
        """Return all SKUs joined with latest warehouse available_qty."""
        with self._tx() as cur:
            cur.execute(
                """
                SELECT p.sku_id, p.name, p.category, p.case_price, p.mrp, p.base_margin,
                       COALESCE(s.available_qty, 0) AS available_qty
                FROM products p
                LEFT JOIN stock_snapshots s ON p.sku_id = s.sku_id
                ORDER BY p.sku_id
                """
            )
            return [dict(r) for r in cur.fetchall()]

    def get_product_with_stock(self, sku_id: str) -> Optional[Dict[str, Any]]:
        """Return a single SKU with current stock."""
        with self._tx() as cur:
            cur.execute(
                self._sql(
                    """
                    SELECT p.sku_id, p.name, p.category, p.case_price, p.mrp, p.base_margin,
                           COALESCE(s.available_qty, 0) AS available_qty
                    FROM products p
                    LEFT JOIN stock_snapshots s ON p.sku_id = s.sku_id
                    WHERE p.sku_id = ?
                    """
                ),
                (sku_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    # --- Schemes & Hybrid Search ---

    def count_active_schemes(self, today_str: str) -> int:
        """Count currently active schemes valid on today_str."""
        with self._tx() as cur:
            cur.execute(
                self._sql(
                    """
                    SELECT COUNT(*) AS cnt FROM scheme_rules
                    WHERE status = 'active' AND valid_from <= ? AND valid_to >= ?
                    """
                ),
                (today_str, today_str),
            )
            row = cur.fetchone()
            return int(row["cnt"] if isinstance(row, dict) or hasattr(row, "keys") else row[0])

    def list_schemes(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """List scheme rules with slabs across statuses."""
        with self._tx() as cur:
            if status:
                cur.execute(
                    self._sql("SELECT * FROM scheme_rules WHERE status = ? ORDER BY scheme_id, version"),
                    (status,),
                )
            else:
                cur.execute(
                    "SELECT * FROM scheme_rules ORDER BY CASE status WHEN 'draft' THEN 1 WHEN 'active' THEN 2 ELSE 3 END, scheme_id"
                )
            rows = cur.fetchall()
            return [self._hydrate_scheme(cur, r) for r in rows]

    def get_scheme(self, scheme_id: str) -> Optional[Dict[str, Any]]:
        """Get a single scheme rule with slabs."""
        with self._tx() as cur:
            cur.execute(self._sql("SELECT * FROM scheme_rules WHERE scheme_id = ?"), (scheme_id,))
            row = cur.fetchone()
            return self._hydrate_scheme(cur, row) if row else None

    def get_applicable_schemes(
        self,
        region: str,
        channel: str,
        today_str: str,
        sku_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Deterministic query for active, valid, non-excluded schemes matching outlet region & channel."""
        with self._tx() as cur:
            sql = """
                SELECT * FROM scheme_rules
                WHERE status = 'active'
                  AND valid_from <= ?
                  AND valid_to >= ?
                  AND (region IS NULL OR region = '' OR region = 'All' OR region = ?)
            """
            params: List[Any] = [today_str, today_str, region]
            if sku_id:
                sql += " AND sku_id = ?"
                params.append(sku_id)
            sql += " ORDER BY scheme_id"
            cur.execute(self._sql(sql), params)
            rows = cur.fetchall()
            matched: List[Dict[str, Any]] = []
            for row in rows:
                scheme = self._hydrate_scheme(cur, row)
                if channel not in scheme["excluded_channels"]:
                    matched.append(scheme)
            return matched

    def get_expired_schemes_for_region(self, region: str, today_str: str) -> List[Dict[str, Any]]:
        """Fetch expired schemes for diagnostics (never used for active offers)."""
        with self._tx() as cur:
            cur.execute(
                self._sql(
                    """
                    SELECT * FROM scheme_rules
                    WHERE (status = 'expired' OR valid_to < ?)
                      AND (region IS NULL OR region = '' OR region = 'All' OR region = ?)
                    ORDER BY valid_to DESC
                    """
                ),
                (today_str, region),
            )
            rows = cur.fetchall()
            return [self._hydrate_scheme(cur, r) for r in rows]

    def hybrid_search_active_chunks(
        self,
        query: str,
        region: str,
        today_str: str,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """Hybrid vector + keyword search over active, non-expired scheme circular chunks."""
        query_vec = embed_text(query)
        with self._tx() as cur:
            cur.execute(
                self._sql(
                    """
                    SELECT * FROM scheme_chunks
                    WHERE status = 'active'
                      AND valid_from <= ?
                      AND valid_to >= ?
                      AND (region IS NULL OR region = '' OR region = 'All' OR region = ?)
                    """
                ),
                (today_str, today_str, region),
            )
            rows = cur.fetchall()

        scored: List[Tuple[float, Dict[str, Any]]] = []
        for row in rows:
            doc_vec = json.loads(row["embedding_json"])
            score = hybrid_score(query, query_vec, f"{row['section_title']} {row['content']}", doc_vec)
            scored.append(
                (
                    score,
                    {
                        "chunk_id": row["chunk_id"],
                        "circular_id": row["circular_id"],
                        "scheme_id": row["scheme_id"],
                        "section_title": row["section_title"],
                        "content": row["content"],
                        "score": score,
                    },
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:top_k]]

    def _hydrate_scheme(self, cur: Any, row: Any) -> Dict[str, Any]:
        cur.execute(
            self._sql(
                "SELECT slab_id, min_qty, discount_pct, free_qty, flat_amount FROM scheme_slabs WHERE scheme_id = ? ORDER BY min_qty ASC"
            ),
            (row["scheme_id"],),
        )
        slabs = cur.fetchall()
        return {
            "scheme_id": row["scheme_id"],
            "circular_id": row["circular_id"],
            "title": row["title"],
            "benefit_type": row["benefit_type"],
            "region": row["region"],
            "sku_id": row["sku_id"],
            "combo_skus": json.loads(row["combo_skus_json"]),
            "excluded_channels": json.loads(row["excluded_channels_json"]),
            "valid_from": row["valid_from"],
            "valid_to": row["valid_to"],
            "version": int(row["version"]),
            "superseded_by": row["superseded_by"],
            "supersedes_scheme_id": row["supersedes_scheme_id"],
            "status": row["status"],
            "approved_by": row["approved_by"],
            "approved_at": row["approved_at"],
            "circular_notes": row["circular_notes"],
            "slabs": [
                {
                    "min_qty": int(s["min_qty"]),
                    "discount_pct": float(s["discount_pct"]),
                    "free_qty": int(s["free_qty"]),
                    "flat_amount": float(s["flat_amount"]),
                }
                for s in slabs
            ],
        }

    # --- Orders & Rollups ---

    def get_order_by_client_id(self, client_order_id: str) -> Optional[Dict[str, Any]]:
        """Look up existing order by idempotency key."""
        with self._tx(role="system") as cur:
            cur.execute(
                self._sql("SELECT * FROM orders WHERE client_order_id = ?"),
                (client_order_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def create_order_and_update_rollup(
        self,
        *,
        client_order_id: str,
        outlet: Dict[str, Any],
        rep_id: str,
        sku_id: str,
        qty: int,
        gross_amount: float,
        discount_amount: float,
        free_qty_awarded: int,
        net_amount: float,
        applied_scheme_id: Optional[str],
        order_date: str,
    ) -> Dict[str, Any]:
        """Persist order (under rep RLS), decrement stock, and update sales_rollup atomically."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._tx(role="rep", rep_id=rep_id) as cur:
            if self._is_pg:
                cur.execute("SELECT set_config('app.user_role', 'system', true)")
            cur.execute("SELECT COUNT(*) AS cnt FROM orders")
            row = cur.fetchone()
            seq = int(row["cnt"] if isinstance(row, dict) or hasattr(row, "keys") else row[0]) + 10001
            order_id = f"ORD_{seq}"
            while True:
                cur.execute(self._sql("SELECT 1 AS exists_flag FROM orders WHERE order_id = ?"), (order_id,))
                if not cur.fetchone():
                    break
                seq += 1
                order_id = f"ORD_{seq}"

            if self._is_pg:
                cur.execute("SELECT set_config('app.user_role', 'rep', true)")
                cur.execute("SELECT set_config('app.current_rep_id', %s, true)", (rep_id,))

            cur.execute(
                self._sql(
                    """
                    INSERT INTO orders (
                        order_id, client_order_id, outlet_id, rep_id, territory_id, area,
                        sku_id, qty, gross_amount, discount_amount, free_qty_awarded, net_amount,
                        applied_scheme_id, order_date, source, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'mobile_app', ?)
                    """
                ),
                (
                    order_id,
                    client_order_id,
                    outlet["outlet_id"],
                    rep_id,
                    outlet["territory_id"],
                    outlet["area"],
                    sku_id,
                    qty,
                    gross_amount,
                    discount_amount,
                    free_qty_awarded,
                    net_amount,
                    applied_scheme_id,
                    order_date,
                    now_iso,
                ),
            )

            total_deduct = qty + free_qty_awarded
            greatest_fn = "GREATEST" if self._is_pg else "MAX"
            cur.execute(
                self._sql(
                    f"""
                    UPDATE stock_snapshots
                    SET available_qty = {greatest_fn}(0, available_qty - ?), updated_at = ?
                    WHERE sku_id = ?
                    """
                ),
                (total_deduct, now_iso, sku_id),
            )

            round_sum_expr = (
                "ROUND((sales_rollup.total_amount + excluded.total_amount)::numeric, 2)::double precision"
                if self._is_pg
                else "ROUND(sales_rollup.total_amount + excluded.total_amount, 2)"
            )
            cur.execute(
                self._sql(
                    f"""
                    INSERT INTO sales_rollup (territory_id, area, rep_id, sku_id, order_count, total_cases, total_amount, updated_at)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?)
                    ON CONFLICT(territory_id, area, rep_id, sku_id) DO UPDATE SET
                        order_count = sales_rollup.order_count + 1,
                        total_cases = sales_rollup.total_cases + excluded.total_cases,
                        total_amount = {round_sum_expr},
                        updated_at = excluded.updated_at
                    """
                ),
                (
                    outlet["territory_id"],
                    outlet["area"],
                    rep_id,
                    sku_id,
                    qty,
                    net_amount,
                    now_iso,
                ),
            )
            return {
                "order_id": order_id,
                "client_order_id": client_order_id,
                "status": "accepted",
                "gross_amount": gross_amount,
                "discount_amount": discount_amount,
                "free_qty_awarded": free_qty_awarded,
                "net_amount": net_amount,
                "applied_scheme_id": applied_scheme_id,
            }

    # --- Manager Rollup Queries (Territory RLS) ---

    def query_manager_summary(self, territory_ids: List[str], area: Optional[str] = None) -> Dict[str, Any]:
        """Aggregate sales_rollup strictly scoped to manager's territory_ids."""
        if not territory_ids:
            return {
                "total_sales": 0.0,
                "total_orders": 0,
                "last_refreshed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "by_area": [],
                "by_rep": [],
                "by_product": [],
            }

        placeholders = ",".join("%s" if self._is_pg else "?" for _ in territory_ids)
        params: List[Any] = list(territory_ids)
        where_clause = f"sr.territory_id IN ({placeholders})"
        if area and area.strip():
            where_clause += f" AND LOWER(sr.area) = LOWER({'%s' if self._is_pg else '?'})"
            params.append(area.strip())

        round_total = (
            "COALESCE(ROUND(SUM(sr.total_amount)::numeric, 2)::double precision, 0.0)"
            if self._is_pg
            else "COALESCE(ROUND(SUM(sr.total_amount), 2), 0.0)"
        )
        round_sales = (
            "ROUND(SUM(sr.total_amount)::numeric, 2)::double precision"
            if self._is_pg
            else "ROUND(SUM(sr.total_amount), 2)"
        )

        with self._tx(role="manager") as cur:
            cur.execute(
                f"""
                SELECT {round_total} AS total_sales,
                       COALESCE(SUM(sr.order_count), 0) AS total_orders,
                       MAX(sr.updated_at) AS last_refreshed_at
                FROM sales_rollup sr
                WHERE {where_clause}
                """,
                params,
            )
            totals = cur.fetchone()

            cur.execute(
                f"""
                SELECT sr.area AS area,
                       {round_sales} AS sales,
                       SUM(sr.order_count) AS orders
                FROM sales_rollup sr
                WHERE {where_clause}
                GROUP BY sr.area
                ORDER BY sales DESC
                """,
                params,
            )
            by_area = cur.fetchall()

            cur.execute(
                f"""
                SELECT sr.rep_id AS rep_id,
                       COALESCE(p.name, sr.rep_id) AS rep_name,
                       {round_sales} AS sales,
                       SUM(sr.order_count) AS orders
                FROM sales_rollup sr
                LEFT JOIN personas p ON sr.rep_id = p.user_id
                WHERE {where_clause}
                GROUP BY sr.rep_id, p.name
                ORDER BY sales DESC
                """,
                params,
            )
            by_rep = cur.fetchall()

            cur.execute(
                f"""
                SELECT sr.sku_id AS sku_id,
                       COALESCE(pr.name, sr.sku_id) AS sku_name,
                       {round_sales} AS sales,
                       SUM(sr.total_cases) AS cases
                FROM sales_rollup sr
                LEFT JOIN products pr ON sr.sku_id = pr.sku_id
                WHERE {where_clause}
                GROUP BY sr.sku_id, pr.name
                ORDER BY sales DESC
                """,
                params,
            )
            by_product = cur.fetchall()

        return {
            "total_sales": float(totals["total_sales"]),
            "total_orders": int(totals["total_orders"]),
            "last_refreshed_at": totals["last_refreshed_at"]
            or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "by_area": [{"area": r["area"], "sales": float(r["sales"]), "orders": int(r["orders"])} for r in by_area],
            "by_rep": [
                {"rep_id": r["rep_id"], "rep_name": r["rep_name"], "sales": float(r["sales"]), "orders": int(r["orders"])}
                for r in by_rep
            ],
            "by_product": [
                {
                    "sku_id": r["sku_id"],
                    "sku_name": r["sku_name"],
                    "sales": float(r["sales"]),
                    "cases": int(r["cases"]),
                }
                for r in by_product
            ],
        }

    # --- Admin Scheme Upload & Approve ---

    def create_draft_scheme(
        self,
        *,
        title: str,
        circular_id: str,
        sku_id: str,
        benefit_type: str,
        region: Optional[str],
        excluded_channels: List[str],
        valid_from: str,
        valid_to: str,
        supersedes_scheme_id: Optional[str],
        slabs: List[Dict[str, Any]],
        circular_notes: str,
    ) -> Dict[str, Any]:
        """Insert a draft scheme_rule, slabs, and draft scheme_chunk."""
        with self._tx(role="admin") as cur:
            version = 1
            if supersedes_scheme_id:
                cur.execute(
                    self._sql("SELECT version FROM scheme_rules WHERE scheme_id = ?"),
                    (supersedes_scheme_id,),
                )
                parent = cur.fetchone()
                if parent:
                    version = int(parent["version"]) + 1
                base_id = supersedes_scheme_id.split("_V")[0]
                candidate_id = f"{base_id}_V{version}"
            else:
                slug = "".join(ch if ch.isalnum() else "_" for ch in sku_id.upper())
                candidate_id = f"SCH_{slug}_{uuid.uuid4().hex[:6].upper()}"

            while True:
                cur.execute(self._sql("SELECT 1 AS flag FROM scheme_rules WHERE scheme_id = ?"), (candidate_id,))
                if not cur.fetchone():
                    break
                version += 1
                base_id = candidate_id.split("_V")[0]
                candidate_id = f"{base_id}_V{version}"

            cur.execute(
                self._sql(
                    """
                    INSERT INTO scheme_rules (
                        scheme_id, circular_id, title, benefit_type, region, sku_id,
                        combo_skus_json, excluded_channels_json, valid_from, valid_to,
                        version, superseded_by, supersedes_scheme_id, status, approved_by, approved_at, circular_notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, '[]', ?, ?, ?, ?, NULL, ?, 'draft', NULL, NULL, ?)
                    """
                ),
                (
                    candidate_id,
                    circular_id,
                    title,
                    benefit_type,
                    region,
                    sku_id,
                    json.dumps(excluded_channels),
                    valid_from,
                    valid_to,
                    version,
                    supersedes_scheme_id,
                    circular_notes,
                ),
            )

            for idx, slab in enumerate(slabs, start=1):
                cur.execute(
                    self._sql(
                        """
                        INSERT INTO scheme_slabs (slab_id, scheme_id, min_qty, discount_pct, free_qty, flat_amount)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """
                    ),
                    (
                        f"SLAB_{candidate_id}_{idx}",
                        candidate_id,
                        int(slab["min_qty"]),
                        float(slab.get("discount_pct", 0.0)),
                        int(slab.get("free_qty", 0)),
                        float(slab.get("flat_amount", 0.0)),
                    ),
                )

            chunk_text = circular_notes.strip() or f"{title} on {sku_id} ({benefit_type})"
            cur.execute(
                self._sql(
                    """
                    INSERT INTO scheme_chunks (
                        chunk_id, circular_id, scheme_id, section_title, content,
                        embedding_json, region, status, valid_from, valid_to
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)
                    """
                ),
                (
                    f"CHK_{candidate_id}",
                    circular_id,
                    candidate_id,
                    title,
                    chunk_text,
                    json.dumps(embed_text(f"{title} {chunk_text}")),
                    region,
                    valid_from,
                    valid_to,
                ),
            )
            return {"scheme_id": candidate_id, "status": "draft", "version": version}

    def approve_draft_scheme(self, scheme_id: str, approved_by: str) -> Optional[Dict[str, Any]]:
        """Activate a draft scheme, expire its superseded predecessor, and update chunks."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._tx(role="admin") as cur:
            cur.execute(
                self._sql("SELECT * FROM scheme_rules WHERE scheme_id = ? AND status = 'draft'"),
                (scheme_id,),
            )
            row = cur.fetchone()
            if not row:
                return None

            supersedes_id = row["supersedes_scheme_id"]
            expired_scheme_id: Optional[str] = None

            cur.execute(
                self._sql(
                    """
                    UPDATE scheme_rules
                    SET status = 'active', approved_by = ?, approved_at = ?
                    WHERE scheme_id = ?
                    """
                ),
                (approved_by, now_iso, scheme_id),
            )
            cur.execute(
                self._sql("UPDATE scheme_chunks SET status = 'active' WHERE scheme_id = ?"),
                (scheme_id,),
            )

            if supersedes_id:
                cur.execute(
                    self._sql("SELECT scheme_id FROM scheme_rules WHERE scheme_id = ?"),
                    (supersedes_id,),
                )
                old_row = cur.fetchone()
                if old_row:
                    cur.execute(
                        self._sql(
                            """
                            UPDATE scheme_rules
                            SET status = 'expired', superseded_by = ?
                            WHERE scheme_id = ?
                            """
                        ),
                        (scheme_id, supersedes_id),
                    )
                    cur.execute(
                        self._sql("UPDATE scheme_chunks SET status = 'expired' WHERE scheme_id = ?"),
                        (supersedes_id,),
                    )
                    expired_scheme_id = supersedes_id

            return {
                "scheme_id": scheme_id,
                "status": "active",
                "expired_scheme_id": expired_scheme_id,
                "region": row["region"],
            }

    # --- Audit Logs ---

    def log_qa_audit(
        self,
        *,
        rep_id: str,
        outlet_id: Optional[str],
        query_text: str,
        lang: str,
        intent: str,
        tool_calls: List[str],
        cited_scheme_ids: List[str],
        latency_ms: int,
    ) -> None:
        """Persist Q&A audit trace."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._tx() as cur:
            cur.execute(
                self._sql(
                    """
                    INSERT INTO qa_audit_logs (
                        log_id, rep_id, outlet_id, query_text, lang, intent,
                        tool_calls_json, cited_scheme_ids_json, latency_ms, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                ),
                (
                    f"LOG_{uuid.uuid4().hex[:10]}",
                    rep_id,
                    outlet_id,
                    query_text,
                    lang,
                    intent,
                    json.dumps(tool_calls),
                    json.dumps(cited_scheme_ids),
                    latency_ms,
                    now_iso,
                ),
            )
