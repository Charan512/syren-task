# Stage 1: PRD Analysis & Solution Options — FreshFizz Smart Sales Assistant

> **Important Deliverable Check:** Per `Architecture_Assignment_Candidate_Guide.pdf`, the graded submission by **12:30 PM** is a **4–6 page Word document (`YourName_Architecture.docx`)** covering Sections 1–10 (plus Section 11: AI Usage, excluded from page count), followed by a 15-minute no-notes walkthrough at 1:30 PM.

---

## 1. Extracted Requirements

### Core Personas
1. **Field Sales Reps (2,000 users):** Visit 30–40 small retail outlets/day (kirana stores, bakeries, pan shops) across Telangana & Andhra Pradesh using a basic mobile app. Need instant morning prioritization, scheme clarity, and multilingual Q&A (English, Telugu, Hindi).
2. **Sales Managers (Area / Regional):** Currently receive Excel reports 1 week late. Need near-real-time visibility by area, rep, and product.
3. **Trade Marketing / Ops Admins (Implicit):** Publish monthly PDF scheme circulars and maintain outlet-to-rep territory mappings.

### Functional Requirements
1. **Daily Visit Plan:** For each rep, every morning, generate an ordered list of outlets to visit + specific SKUs/schemes to pitch per outlet.
2. **Multilingual Plain-Language Q&A:** Reps ask questions like *"What scheme applies to this outlet?"* or *"Why did this outlet's orders drop?"* in **English, Telugu, or Hindi** and receive accurate, grounded answers.
3. **Near-Real-Time Manager Dashboard:** Live/near-real-time sales KPIs sliced by area, rep, and product.

### Non-Functional & Enterprise Requirements
- **Scale:** 50,000 outlets, 2,000 reps, ~60,000–80,000 visits/day; heavy morning login spike (e.g., 8:00–9:30 AM).
- **Security & Confidentiality:** Strict per-rep data isolation (a rep must **only** see their own assigned outlets and sales data).
- **Zero-Hallucination Financial Guardrail:** The AI must **never invent a discount or scheme**. All scheme eligibility and discount math must be strictly grounded in active, approved circulars.
- **Timeline & Budget:** V1 live in **3 months**, **cost-conscious** architecture.

---

## 2. Missing Information & Gap Report (Feeds Section 1: Assumptions & Questions)

| # | Missing Information | Why It Matters | Clarifying Question for Customer | Proposed Default Assumption |
| :- | :--- | :--- | :--- | :--- |
| 1 | **Data Lake & Mobile App Stack** | Determines ingestion connectors (S3/ADLS/GCS/Snowflake/Databricks) and whether we expose REST APIs to an existing app or build a new UI. | What cloud/tech is the existing data lake built on, and how frequently do orders/stock update there? What platform is the current mobile app? | Data lake is cloud object storage + SQL warehouse (e.g., S3/GCS + Parquet/SQL) syncing nightly; mobile app is an existing Android/React Native client consuming REST APIs. |
| 2 | **Monthly Scheme PDF Format & Approval** | Scanned PDFs, multi-column tables, or Telugu text require OCR/layout parsing and human sign-off; raw chunking causes wrong discount math. | Are monthly circulars text-based PDFs or scanned tables? Is there an approval step before a new month's schemes go live? | Text/table-heavy PDFs uploaded monthly by Trade Marketing, parsed into structured JSON rules with a mandatory **human-in-the-loop (HITL) approval** before activation. |
| 3 | **Multilingual Input Mode (Text vs. Voice vs. Code-Mixed)** | Field reps in AP/TS often type Romanized Tenglish/Hinglish or prefer voice notes over typing Telugu/Hindi script. | Will reps type in native script, Romanized Tenglish/Hinglish, or use voice? Is voice-to-text required in V1? | Text chat in English, Telugu, Hindi (including code-mixed Romanized input) in V1; voice input (ASR) scoped as Phase 2. |
| 4 | **Offline / Low-Connectivity Needs** | Kirana stores in rural/semi-urban AP & TS often have weak 3G/4G signal. | Do reps need offline access to their daily visit plan and active schemes? | Mobile app caches the pre-fetched morning visit plan and outlet-level applicable schemes locally for offline viewing; live Q&A requires connectivity. |
| 5 | **Definition of "Near-Real-Time" & Order Flow** | Sub-second streaming (Kafka) is expensive and unnecessary if 5–15 min freshness suffices. Also unclear if new mobile orders hit the backend directly or only via data lake. | Does "near-real-time" mean <1 min or 5–15 min refresh? Can the mobile app send order events directly to our API? | 5–15 minute micro-batch / event-driven aggregation from the mobile order API + nightly reconciliation with the data lake. |
| 6 | **Manager Hierarchy & Auth** | Determines RBAC/Row-Level Security hierarchy (Rep → Area Manager → Regional Manager). | What identity provider does FreshFizz use, and how many manager hierarchy levels exist? | JWT/OAuth2 auth (e.g., Entra ID / Auth0) with 3 roles: `rep` (own outlets), `manager` (territory outlets), `admin` (scheme upload/audit). |

---

## 3. Syren Cloud Alignment & LLM Failure Modes

- **Alignment:** Mirrors Syren Cloud's enterprise field-sales and conversational-BI patterns (*Syren Sales Journey AI*, RAG + SQL agents, strict governance/RBAC, cost-conscious cloud engineering).
- **Key LLM Failure Modes to Guard Against:**
  1. **Invented Schemes / Wrong Slab Math:** LLM hallucinating a discount or mixing expired last-month PDFs with current circulars.
  2. **Cross-Rep Data Leakage:** RAG or Text-to-SQL returning another rep's outlet sales if access control is only checked in the prompt instead of the database/retriever.
  3. **Text-to-SQL Fragility:** Hallucinated SQL columns or slow full-table scans when answering *"Why did this outlet's orders drop?"*.
  4. **Multilingual / Code-Mixed Drift:** Lower retrieval quality for Telugu/Hindi or Romanized queries if matched directly against English PDFs.
  5. **Morning Thundering Herd Cost:** Calling an LLM live at 8:30 AM for 2,000 reps × 40 outlets (80,000 recommendations) would explode latency and LLM spend.

---

## 4. Proposed Solution Options

### Option A: Precomputed Deterministic Visit Engine + Hybrid RAG & Structured Tool-Calling Assistant *(Recommended)*
- **Core Idea:** Keep **math, ranking, and discounts deterministic**; use the LLM **only for language understanding, tool orchestration, and multilingual explanation**.
- **High-Level Flow:**
  1. **Visit Plan (Batch, Pre-Dawn):** Scheduled 6:00 AM job scores each rep's outlets (overdue reorder, order drop, stock-out risk, expiring scheme) and attaches **pre-verified applicable schemes** from Postgres; cached for <100ms mobile load at 8:30 AM.
  2. **PDF Scheme Ingestion (Monthly HITL):** Admin uploads monthly PDF → layout-aware parser extracts structured scheme rules (SKU, min qty, discount %, valid dates, region) + text chunks → Trade Marketing admin clicks "Approve" → active in **PostgreSQL + `pgvector`** (old month marked `expired`).
  3. **Multilingual Q&A (FastAPI + Guardrailed Tools):** Language-normalized query → FastAPI verifies JWT `rep_id` → Agent routes to two deterministic tools: (a) **Scheme Rule Lookup + `pgvector` Hybrid Search** (filtered by `status='active'` and `region`), and (b) **Parameterized Analytics Queries** (never raw free-form SQL) with hard `WHERE rep_id = :rep_id` / PostgreSQL RLS. LLM explains the verified tool output in English, Telugu, or Hindi with circular citations.
  4. **Near-Real-Time Manager Dashboard:** Order events from mobile app update incremental summary tables/materialized views every 5 minutes, powering a Territory/Area/Rep/SKU dashboard.
- **Tech Stack:** Python 3.12 + FastAPI, PostgreSQL 16 (`pgvector` + Row-Level Security), Redis (visit plan & FAQ cache), Gemini Flash / Azure OpenAI GPT-4o-mini (low cost + strong EN/TE/HI), Cloud Run / Azure Container Apps, Metabase/Superset or React dashboard.
- **Pros:** Zero hallucinated discounts, <100ms morning load, very low LLM cost, easily deliverable in **3 months** by a small team.
- **Risks:** Requires monthly 10-minute admin review of extracted PDF scheme rules; parameterized analytics templates cover ~90% of "why did orders drop?" questions (unknown ad-hoc questions return graceful "not enough data" rather than risky raw SQL).

### Option B: Multi-Agent Workflow Studio Architecture (Supervisor + Specialist Agents)
- **Core Idea:** Build a multi-agent system with a Supervisor Agent routing to `VisitPlannerAgent`, `SchemeRAGAgent`, `TextToSQLAgent`, and `TranslationAgent`, orchestrated via a workflow graph.
- **Tech Stack:** FastAPI + LangGraph/Agent Studio orchestrator, dynamic Text-to-SQL with schema RAG, `pgvector`, GPT-4o / Gemini Pro + Flash.
- **Pros:** High flexibility for arbitrary ad-hoc analytical questions; showcases multi-agent orchestration.
- **Risks:** **Over-engineered for V1** — higher latency (multi-hop LLM calls), higher cost, harder to guarantee zero hallucinated discounts or SQL safety within 3 months.

### Option C: Lakehouse-Native Serverless Architecture (Databricks / BigQuery + BI)
- **Core Idea:** Keep orders, outlets, stock, and vector index inside a managed Lakehouse (e.g., Databricks Unity Catalog + Vector Search + Genie, or BigQuery + Looker), exposing thin REST endpoints to the mobile app.
- **Pros:** Zero data duplication if FreshFizz already runs on Databricks/BigQuery; built-in governance and BI.
- **Risks:** Expensive licensing/compute if FreshFizz currently only has a raw object-storage data lake; slow cold-start for interactive mobile chat unless paired with an operational cache/Postgres layer.

---

## 5. Recommendation & Gate 1
**Recommend Option A** because it directly nails FreshFizz's three non-negotiables:
1. **Cost-conscious** (precomputed batch visit plans + small/fast LLM only for Q&A + caching),
2. **Never invents a scheme** (HITL PDF-to-JSON rule engine + active-date filtering),
3. **3-month realistic delivery** with airtight per-rep Row-Level Security.

**Next Step (Gate 1):** Confirm whether you want to lock in **Option A** (or combine elements of B/C), and confirm that our Stage 2 & Stage 3 outputs should target your graded **`YourName_Architecture.docx` (4–6 pages, Sections 1–10 + Section 11)** along with clean rendered architecture diagrams and walkthrough talking points.
