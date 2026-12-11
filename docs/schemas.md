# Stage 2: Data Schemas & PostgreSQL + pgvector DDL (v1.1)

## 1. Core PostgreSQL 16 + pgvector Tables (With Row-Level Security)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE outlets (
    outlet_id        TEXT PRIMARY KEY,
    name             TEXT NOT NULL,
    channel          TEXT NOT NULL CHECK (channel IN ('kirana', 'bakery', 'pan')),
    region           TEXT NOT NULL,
    territory_id     TEXT NOT NULL,
    area             TEXT NOT NULL,
    assigned_rep_id  TEXT NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Strict Row-Level Security: Reps only ever see their own outlets
ALTER TABLE outlets ENABLE ROW LEVEL SECURITY;
CREATE POLICY rep_outlet_isolation ON outlets
    USING (
        (current_setting('app.user_role', true) = 'manager' AND territory_id = ANY(string_to_array(current_setting('app.territory_ids', true), ',')))
        OR current_setting('app.user_role', true) = 'admin'
        OR assigned_rep_id = current_setting('app.current_rep_id', true)
    );

CREATE TABLE scheme_rules (
    scheme_id         TEXT PRIMARY KEY,
    circular_id       TEXT NOT NULL,
    title             TEXT NOT NULL,
    benefit_type      TEXT NOT NULL CHECK (benefit_type IN ('percentage', 'free_goods', 'flat_amount')),
    region            TEXT,
    sku_id            TEXT NOT NULL,
    combo_skus        TEXT[] NOT NULL DEFAULT '{}',
    excluded_channels TEXT[] NOT NULL DEFAULT '{}',
    valid_from        DATE NOT NULL,
    valid_to          DATE NOT NULL,
    version           INT NOT NULL DEFAULT 1,
    superseded_by     TEXT,
    status            TEXT NOT NULL CHECK (status IN ('draft', 'active', 'expired')),
    approved_by       TEXT,
    approved_at       TIMESTAMPTZ
);

CREATE TABLE scheme_slabs (
    slab_id       TEXT PRIMARY KEY,
    scheme_id     TEXT NOT NULL REFERENCES scheme_rules(scheme_id) ON DELETE CASCADE,
    min_qty       INT NOT NULL CHECK (min_qty >= 1),
    discount_pct  NUMERIC(5,2) NOT NULL DEFAULT 0,
    free_qty      INT NOT NULL DEFAULT 0,
    flat_amount   NUMERIC(10,2) NOT NULL DEFAULT 0
);

CREATE TABLE scheme_chunks (
    chunk_id      TEXT PRIMARY KEY,
    circular_id   TEXT NOT NULL,
    scheme_id     TEXT NOT NULL,
    section_title TEXT,
    content       TEXT NOT NULL,
    tsv           TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    embedding     VECTOR(768) NOT NULL, -- multilingual embedding (EN + Telugu + Hindi)
    region        TEXT,
    status        TEXT NOT NULL CHECK (status IN ('draft', 'active', 'expired')),
    valid_from    DATE NOT NULL,
    valid_to      DATE NOT NULL
);

CREATE INDEX idx_scheme_chunks_hnsw ON scheme_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_scheme_chunks_tsv  ON scheme_chunks USING gin (tsv);
```

> **Local Sprint Prototype Store:** SQLite + in-memory repository implementing the exact same RLS filter (`assigned_rep_id == current_rep_id`), `scheme_slabs`, `client_order_id` idempotency, and hybrid keyword+vector scoring so the app runs locally in seconds with zero external DB setup.
