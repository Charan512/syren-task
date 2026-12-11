# Stage 2: FreshFizz Smart Sales Assistant — Architecture Specification

> Structured to map 1:1 to the **11 Required Sections** of `YourName_Architecture.docx` (4–6 pages for Sections 1–10; Section 11 excluded from page count).

---

## 1. Assumptions and Questions

### Key Assumptions
1. **Data Lake & Cadence:** FreshFizz's existing data lake is cloud object storage + SQL warehouse (e.g., S3/ADLS/GCS with Parquet/SQL tables) updated at least nightly, while new field orders can also be emitted via the mobile app API (or 5–15 min CDC micro-batches).
2. **Mobile Client:** The existing "basic mobile app" is an Android/cross-platform client capable of consuming REST/JSON APIs and caching the morning visit plan locally in SQLite/AsyncStorage for low-connectivity kirana pockets.
3. **Monthly Scheme PDFs:** Circulars are digital or clean scanned PDFs in English (with occasional Telugu headers/tables) uploaded monthly by Trade Marketing and reviewed via a quick **Human-in-the-Loop (HITL) approval screen** before activation.
4. **Multilingual Text:** V1 supports text queries in **English, Telugu, and Hindi** (including Romanized code-mixed Tenglish/Hinglish like *"ee shop ki em scheme undi?"*); voice-to-text (ASR) is deferred to Phase 2.
5. **Identity & Roles:** Users authenticate via OAuth2/JWT (e.g., Entra ID / Auth0) with 3 roles: `rep` (own 30–40 outlets/day), `manager` (assigned area/region), and `admin` (scheme circular upload & approval).

### Clarifying Questions for the Customer
1. What cloud provider and tech stack power the existing data lake, and how fresh is stock/order data there?
2. Are monthly scheme PDFs uniform templates or varying regional formats, and who signs off on extracted rules?
3. Do reps need offline access to their daily visit plan in zero-signal areas, and is voice input needed in V1 or Phase 2?
4. Does "near-real-time" for managers mean 5–15 minute refresh or sub-second updates, and how many manager hierarchy levels exist?
5. What is the target monthly cloud/LLM budget ceiling?

---

## 2. Requirements

### Functional Requirements
- **FR1 — Daily Visit Plan:** Generate and serve each of the 2,000 reps an ordered daily list of 30–40 outlets with outlet-specific SKU & scheme pitch recommendations before 8:00 AM.
- **FR2 — Multilingual Plain-Language Assistant:** Answer rep queries (*"What scheme applies to this outlet?"*, *"Why did this outlet's orders drop?"*) in English, Telugu, or Hindi with zero fabricated discounts.
- **FR3 — Monthly Scheme Circular Pipeline:** Ingest monthly PDF circulars, extract structured rules + policy clauses, enforce admin approval, and expire old schemes automatically.
- **FR4 — Near-Real-Time Manager Dashboard:** Provide area, rep, and product sales visibility within 5–15 minutes of order capture (replacing 1-week-late Excel reports).

### Non-Functional Requirements
- **Scale:** 50,000 outlets, 2,000 reps, 60,000–80,000 visits/day; morning spike of ~2,000 logins between 8:00–9:30 AM; ~15,000–20,000 Q&A queries/day.
- **Latency:** Visit plan API **< 200 ms** (p95); Q&A Assistant **< 2.5 s** (p95); Manager dashboard queries **< 500 ms**.
- **Security:** Strict tenant/rep isolation via JWT + **PostgreSQL Row-Level Security (RLS)** so a rep can never access another rep's outlets or sales.
- **Availability:** 99.5% uptime during field hours (7:00 AM – 9:00 PM IST), with graceful degradation (offline cached visit plan + deterministic scheme lookup fallback if LLM API is down).
- **Cost & Timeline:** V1 live in **3 months**; cost-conscious (~$300–$600/month cloud + LLM target using batch precomputation, serverless scale-to-zero, and a fast/low-cost LLM tier).

---

## 3. Architecture Diagram

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        MOB["Basic Mobile App\n(2,000 Reps · Offline Cache)"]
        MGR["Manager Dashboard\n(Web BI / React)"]
        ADM["Admin Portal\n(PDF Upload & HITL Review)"]
    end

    subgraph Edge["Edge & Auth"]
        GW["API Gateway + Auth\n(JWT / RBAC Claims)"]
    end

    subgraph App["Application Tier (Serverless Containers)"]
        API["FastAPI Backend\n(REST · Tool Router · Guardrails)"]
        BATCH["Pre-Dawn Scheduler\n(6:00 AM Visit Plan Scorer)"]
        INGEST["Ingestion Workers\n(PDF->JSON + Lake Sync)"]
    end

    subgraph Data["Data & Cache Layer"]
        REDIS["Redis Cache\n(Visit Plans & FAQ Cache)"]
        PG["PostgreSQL 16 + pgvector + RLS\n(Outlets, Orders, Rules, Vectors, Rollups)"]
        BLOB["Object Storage\n(Raw Scheme PDFs & Audit Logs)"]
    end

    subgraph External["External Systems & AI"]
        LAKE["Existing Data Lake\n(Orders, Outlets, Stock)"]
        LLM["Managed LLM API\n(Gemini Flash / GPT-4o-mini)"]
    end

    MOB & MGR & ADM --> GW --> API
    API --> REDIS
    API --> PG
    API --> LLM
    ADM --> BLOB
    INGEST --> BLOB
    LAKE --> INGEST --> PG
    BATCH --> PG
    BATCH --> REDIS
```

---

## 4. Components

- **API Gateway & Auth:** Terminates TLS, enforces rate limits, and validates JWT tokens carrying `user_id`, `role`, `rep_id`, and `territory_id`.
- **FastAPI Backend:** Serves visit plans, runs the guardrailed Q&A tool-calling orchestrator, accepts mobile orders, and enforces input/output validation via Pydantic v2.
- **Pre-Dawn Visit Plan Scorer:** Runs daily at 6:00 AM to score all 50,000 outlets deterministically (reorder gap, drop alert, stock, active schemes) and writes cached visit plans.
- **Data Lake & PDF Ingestion Workers:** Syncs outlet/order/stock data from the data lake and parses monthly PDF circulars into structured JSON rules + `pgvector` embeddings for HITL approval.
- **PostgreSQL 16 + `pgvector` + RLS:** Single unified operational, analytical-rollup, and vector store enforcing database-level Row-Level Security (`rep_id` / `territory_id`).
- **Redis Cache:** Caches precomputed daily visit plans and frequent scheme Q&A responses for sub-200ms morning reads and reduced LLM spend.
- **Managed LLM API (Gemini Flash / GPT-4o-mini):** Handles intent/language normalization (EN/TE/HI) and natural-language explanation over verified tool outputs—never raw discount math.
- **Manager Dashboard (Metabase / Superset or Lightweight React UI):** Queries pre-aggregated 5–15 min sales rollup tables by area, rep, and product.

---

## 5. Data Flow

### Scenario A: Rep's Morning Visit Plan Generation (Pre-Dawn + 8:30 AM Load)
1. **6:00 AM Batch:** Data Lake sync finishes updating `orders`, `outlets`, and `stock_snapshots` in PostgreSQL.
2. **Deterministic Scoring:** The Visit Plan Scorer ranks each rep's 30–40 assigned outlets using business rules (days since last order vs. usual cycle, recent order drop %, stock availability, and active schemes from `scheme_rules`).
3. **Persist & Warm Cache:** Top outlets + pre-matched SKU/scheme recommendations are saved in `daily_visit_plans` and cached in Redis (`visit_plan:{rep_id}:{date}`, 24h TTL).
4. **8:30 AM Mobile Open:** Rep opens the app; FastAPI verifies JWT `rep_id` and serves the cached JSON in **<100 ms**. The app stores it locally so the rep can work offline all day.

### Scenario B: Rep Asks a Question About a Scheme (Multilingual Q&A)
1. **Query Submit:** Rep asks in Telugu, Hindi, or English (e.g., *"Ee kirana shop ki ee month scheme enti?"*) with `outlet_id`.
2. **Auth & RLS Context:** FastAPI validates JWT, extracts `rep_id` (ignoring any client-supplied rep ID), and opens a DB transaction with `SET LOCAL app.current_rep_id = :rep_id`.
3. **Intent & Language Normalization:** FastAPI sends the query + outlet metadata to the fast LLM to extract canonical English intent (`scheme_lookup` or `order_drop_analysis`), entity IDs, and `reply_language = 'te'`.
4. **Deterministic Tool + Grounded RAG:**
   - **Rule Engine Tool** queries `scheme_rules` (`WHERE status='active' AND valid_to >= TODAY` matching outlet channel/region and in-stock SKUs).
   - **Hybrid `pgvector` + BM25 Search** fetches supporting circular text clauses (`WHERE status='active'`) for edge conditions/citations.
5. **Guardrailed Response:** The LLM formats only the verified scheme JSON + cited clauses into natural Telugu; an output validator verifies every `%` / ₹ number matches tool outputs before returning to the rep and logging the trace.

---

## 6. Data

### Core Entities (PostgreSQL 16 + `pgvector`)
- `reps (rep_id, name, phone, territory_id, preferred_lang)`
- `outlets (outlet_id, name, channel [kirana|bakery|pan], region, territory_id, assigned_rep_id, lat, lng)`
- `products (sku_id, name, category, mrp, base_margin)`
- `orders (order_id, outlet_id, rep_id, sku_id, qty, net_amount, order_date, source)`
- `stock_snapshots (warehouse_id, sku_id, available_qty, updated_at)`
- `scheme_rules (scheme_id, circular_id, title, channel, region, sku_id, min_qty, discount_pct, free_qty, valid_from, valid_to, status [draft|active|expired], approved_by)`
- `scheme_chunks (chunk_id, circular_id, section_title, content, embedding vector(768), status, valid_from, valid_to)` *(HNSW index + GIN full-text index)*
- `daily_visit_plans (plan_date, rep_id, outlet_id, priority_rank, reason_tags, recommended_skus_json)`
- `sales_rollup_hourly (bucket_ts, territory_id, rep_id, sku_id, order_count, total_amount)`
- `qa_audit_logs (log_id, rep_id, outlet_id, query_text, lang, tool_calls_json, cited_scheme_ids, latency_ms, created_at)`

### Data Ingestion Pipelines
- **From Data Lake:** Incremental upsert/CDC every 15–60 min (or nightly batch + real-time mobile order write-through) via lightweight Python worker into PostgreSQL; triggers refresh `sales_rollup_hourly` every 5 minutes.
- **From Monthly PDF Circulars:** Upload to Object Storage → layout-aware parser (PyMuPDF / Cloud Document AI for tables) → LLM extracts candidate `scheme_rules` JSON + text chunks → **Admin HITL Approval UI** verifies numbers → marks new month `active` and expires superseded schemes.

---

## 7. AI Design

1. **Zero-Hallucination Scheme Enforcement (3-Layer Defense):**
   - **Layer 1 (Structured Source of Truth):** Discounts live in `scheme_rules` (approved relational rows), never only in raw PDF text.
   - **Layer 2 (Tool-First Grounding):** The LLM cannot answer scheme questions from memory; it must invoke `get_applicable_schemes` and `search_active_circulars`. If no active rule matches, it replies *"No active scheme applies to this outlet."*
   - **Layer 3 (Numeric Output Validator):** A regex/deterministic check verifies that any discount %, min quantity, or scheme code in the LLM draft exists in the current turn's tool payload; otherwise, it falls back to a safe structured card.
2. **Analytical Q&A Without Risky Raw Text-to-SQL:**
   - Questions like *"Why did this outlet's orders drop?"* invoke parameterized diagnostic tools (`get_outlet_order_trend`, `check_recent_stockouts`, `check_expired_schemes`) rather than open-ended LLM-generated SQL—eliminating SQL injection and wrong-join hallucinations.
3. **Three-Language Support (English, Telugu, Hindi + Code-Mixed):**
   - Normalize incoming query (even Romanized Tenglish/Hinglish) into canonical English intent + `reply_language` using Gemini Flash / GPT-4o-mini, run deterministic tools and English `pgvector` search for maximum accuracy, then render the final explanation in the rep's language (preserving exact English SKU names & numeric values).
4. **Automated Evals:** Golden test set of 50+ EN/TE/HI queries verifying: (a) correct tool selection, (b) 0% fabricated discounts, (c) expired-scheme rejection, and (d) cross-rep isolation.

---

## 8. Technology Choices (With Reasons)

| Layer | Choice | Why This Choice (Over Alternatives) |
| :--- | :--- | :--- |
| **Backend** | Python 3.12 + FastAPI + Pydantic v2 | Strong AI/data ecosystem, async I/O for LLM calls, strict schema validation, fast 3-month delivery. |
| **Database & Vectors** | PostgreSQL 16 + `pgvector` + RLS | Eliminates separate vector DB cost/ops; supports relational rules, hybrid search, rollups, and native **Row-Level Security** in one DB. |
| **Cache** | Redis (Managed) | Serves 8:30 AM 2,000-rep visit plan spike in <50ms and caches repeated scheme FAQs to cut LLM costs. |
| **LLM** | Gemini 2.0/2.5 Flash (or Azure GPT-4o-mini) | Low cost per token (~10–20x cheaper than frontier models), low latency (<1.5s), strong multilingual EN/TE/HI & JSON tool calling. |
| **PDF Parsing** | PyMuPDF + Document AI (fallback for scans) | Handles digital tables cheaply and falls back to OCR only for scanned circulars. |
| **Compute** | Cloud Run / Azure Container Apps | Serverless autoscaling for morning spikes and scale-to-zero overnight for cost efficiency. |
| **Manager BI** | Metabase / Superset (embedded or standalone) | Delivers rich area/rep/SKU drilldowns in days instead of burning 4 weeks building custom chart UIs in a 3-month V1. |

---

## 9. Security and Failure Handling

### Access Control
- **Defense-in-Depth RBAC:** JWT claims (`rep_id`, `role`, `territory_id`) validated in FastAPI middleware; never trusted from user prompts or query parameters.
- **PostgreSQL Row-Level Security (RLS):** Even if an AI prompt-injection attack tries to ask for *"all outlets in Hyderabad"*, `SET LOCAL app.current_rep_id` ensures PostgreSQL only returns rows owned by that rep.
- **Admin Auditability:** Every scheme approval, order query, and AI response (with cited `scheme_id`s) is logged to `qa_audit_logs`.

### Failure Handling & Graceful Degradation
- **LLM API Timeout / Outage:** Retry once with exponential backoff (timeout 6s); on failure, fall back to deterministic **structured scheme cards & trend stats** directly from PostgreSQL (zero downtime for core scheme lookup).
- **Data Lake Sync Delay:** Morning Visit Plan Scorer uses the latest healthy snapshot + flags staleness timestamp in UI rather than failing to generate plans.
- **Weak Mobile Network:** Mobile app caches the morning visit plan & outlet schemes locally; offline orders queue locally and sync with idempotency keys (`client_order_id`) when signal returns.
- **PDF Extraction Errors:** Unapproved (`draft`) schemes never enter production queries; previous month remains clearly marked `expired` rather than silently misapplied.

---

## 10. Plan (3-Month First Release vs. Later)

### Months 1–3: V1 Launch (Core Value, Cost-Conscious)
- **Month 1 (Foundation & Data):** PostgreSQL 16 + `pgvector` + RLS schema; Data Lake nightly/micro-batch sync; HITL PDF-to-JSON circular ingestion + Admin approval screen.
- **Month 2 (Visit Engine & Manager BI):** 6:00 AM Visit Plan Scorer + Redis caching + mobile REST APIs with offline cache support; 5–15 min sales rollup + Metabase/Superset manager dashboard.
- **Month 3 (Multilingual AI & Hardening):** FastAPI Q&A Assistant (EN/TE/HI) with deterministic scheme/analytics tools + numeric output validator; 50-case golden eval suite; pilot with 100 reps (Week 10) → full 2,000-rep rollout (Week 12).

### Phase 2 (Post-V1 Roadmap)
- Voice-to-text (ASR) & audio replies in Telugu/Hindi for hands-free field use.
- ML-based propensities / route geo-optimization (TSP routing across kirana clusters).
- Automated ERP/Distributor stock webhooks & proactive WhatsApp/push alerts to managers on sudden territory drops.

---

## 11. AI Usage *(Draft Template — Update With Exact Tools You Use Before Submission)*
- **AI Tools Used:** Antigravity / Gemini (for requirements gap analysis, architecture structuring, Mermaid diagram drafting, and contract validation).
- **What AI Was Used For:** Structuring the 11 required sections within the 4–6 page limit, drafting schema entities, and stress-testing LLM failure modes (scheme hallucination, morning traffic spike, cross-rep leakage).
- **What I Changed or Rejected:**
  - *Rejected* using a live multi-agent LLM pipeline for the morning visit plan (too expensive and slow for 2,000 reps × 40 outlets at 8:30 AM) → replaced with a **6:00 AM deterministic batch scorer + Redis cache**.
  - *Rejected* open-ended LLM Text-to-SQL for order drop analysis → replaced with **parameterized analytical tools + PostgreSQL RLS** to prevent SQL errors and cross-rep data leaks.
  - *Rejected* raw PDF chunk-only RAG for discounts → added **structured `scheme_rules` JSON + mandatory HITL admin approval** so the AI can never invent a scheme.
