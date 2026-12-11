# FreshFizz Smart Sales Assistant — System Architecture

**Role:** AI Engineer (Graduate) · Syren Cloud Assignment | **Prepared by:** Sriram Charan

---

## 1. Assumptions and questions

### Key Assumptions
1. **Rep Beat Size & Visit Cycle:** Since 2,000 reps × 30–40 visits/day equals 60,000–80,000 daily visits across 50,000 outlets, outlets are visited more than once a week. I assume each rep owns a **weekly/bi-weekly beat of ~150–200 outlets** (or overlapping route coverage), and the morning planner selects **today's top 30–40** from that beat.
2. **Data Lake & Order Ownership:** FreshFizz's data lake refreshes historical orders, outlets, and stock nightly. For near-real-time dashboards, **new orders from the mobile app write first to our PostgreSQL database** (operational source of truth for the day) and sync back to the data lake in scheduled batches.
3. **Mobile App Upgradability:** The existing mobile app can call REST APIs, cache today's 30–40 outlet list locally for offline kirana visits, send orders with a unique `client_order_id`, and host a simple chat screen within the 3-month window.
4. **Monthly Scheme PDFs:** Circulars are digital or clean scanned PDFs (in English with occasional Telugu text). Extracted rules are checked by a staff member before going live.
5. **Languages & Roles:** V1 supports typed English, Telugu, and Hindi (including Romanized Tenglish/Hinglish); voice input is Phase 2. Login tokens carry verified `role` (`rep`, `manager`, `admin`), `rep_id`, and `territory_id`.

### Questions I Would Ask the Customer
1. How large is each rep's full outlet beat, and are outlets ever shared across reps or visited multiple times a week?
2. Who owns and maintains the existing mobile app, and can that team deliver offline plan caching and a chat tab inside 3 months?
3. What tech powers the existing data lake, and should our new database or the data lake be the primary record for intra-day orders?
4. Do monthly PDF circulars vary by district/region, and who approves extracted scheme rules (including mid-month corrections)?
5. Is a 5–15 minute refresh sufficient for managers, and what is the monthly cloud/AI budget ceiling?

---

## 2. Requirements

### Functional Requirements
- **Daily Visit Plan:** Before 8:00 AM, give each of the 2,000 reps today's top 30–40 outlets from their beat, plus specific product and scheme pitches for each shop.
- **Plain-Language Q&A Assistant:** Answer rep questions (*"What scheme applies to this outlet?"*, *"Why did this outlet's orders drop?"*) in English, Telugu, or Hindi without inventing discounts.
- **Scheme Circular Ingestion:** Read monthly PDFs (and mid-month updates) into structured rules, require admin sign-off, and expire superseded versions.
- **Near-Real-Time Manager Dashboard:** Show sales by area, rep, and product within 5–15 minutes instead of a week-late Excel sheet.

### Non-Functional Requirements
- **Scale:** 50,000 outlets, 2,000 reps, 60,000–80,000 visits/day; morning login spike (8:00–9:30 AM) for visit plans; ~15,000–20,000 Q&A queries/day.
- **Speed:** Visit plan loads in **under 200 ms**; Q&A replies in **under 2.5 seconds**; manager dashboard loads in **under 500 ms**.
- **Security:** Reps see **only their own outlets** (enforced inside PostgreSQL); managers see **only their assigned territories**.
- **Availability & Cost:** **99.5% uptime** during field hours (7 AM–9 PM) using a standby database replica and safe AI fallbacks. Target **V1 in 3 months** and low AI cost: ~20,000 queries/day × ~2,000 tokens on a small Flash-class model is roughly **a few dollars a day (~$100–$150/month)**, while morning visit lists cost **$0** in AI tokens.

---

## 3. Architecture diagram

![FreshFizz Smart Sales Assistant System Architecture](docs/architecture-diagram.png)

---

## 4. Components

- **Sales Rep Mobile App:** Displays today's 30–40 prioritized outlets (cached offline), submits shop orders, and hosts the 3-language Q&A chat.
- **Manager Dashboard (Apache Superset):** Connects via territory-scoped **Row-Level Security (RLS) filters** so managers only see their assigned area, rep, and product sales.
- **Admin / Ops Portal:** Web screen for Trade Marketing to upload monthly or corrected PDFs and review/approve extracted scheme rules.
- **Login & Access Gate:** Validates login tokens, reads verified `rep_id` and `role`, applies rate limits, and blocks unauthorized access.
- **Backend Server (Python + FastAPI):** Serves visit plans, records orders, runs safe Q&A database tools, and fills `{discount}` placeholders directly from database values.
- **6:00 AM Batch Job:** Scores every rep's full ~150–200 outlet beat, picks today's top 30–40 shops, and selects products to pitch—with zero AI cost.
- **Data & PDF Workers:** Syncs data lake changes, parses PDFs into draft scheme tables + multilingual vectors, and refreshes 5-minute sales summary tables.
- **Fast Memory Cache (Redis):** Caches morning plans (by `rep_id`) and common scheme Q&A (by `region` + `channel`), cleared immediately whenever a scheme is approved.
- **Managed PostgreSQL 16 + `pgvector`:** Primary + standby replica storing business data, scheme rules/slabs, multilingual circular vectors, rollups, and per-rep access rules.
- **Cloud File Storage:** Cheaply stores original PDF circulars and archived audit logs.
- **Managed AI Model (Small, Low-Cost Tier — Flash-class):** Understands English, Telugu, and Hindi, selects safe backend tools, and writes replies using placeholders.

---

## 5. Data flow

### Scenario A: Rep's Morning Visit Plan Being Generated
1. **Night Sync:** Before 6:00 AM, the Data Worker syncs updated outlet, historical order, and warehouse stock tables from the data lake into PostgreSQL.
2. **6:00 AM Beat & Product Scoring:** For each rep's ~150–200 outlet beat, the Batch Job scores outlets by overdue reorder cycle, recent order drops, and visit recency, selecting **today's top 30–40 outlets**. For each selected outlet, it picks **what products to pitch** using three clear signals: (a) products that shop bought before but not recently, (b) top sellers at similar nearby shops (kirana/bakery/pan), and (c) products with an active scheme—all filtered to items currently in warehouse stock.
3. **Cache & Mobile Load:** Plans are saved in PostgreSQL and Redis (`visit_plan:{rep_id}:{date}`). At 8:30 AM, the mobile app loads the list in **<50 ms** and saves it offline.

### Scenario B: Rep Asking a Question About a Scheme
1. **Query & Identity Lock:** Rep asks in Telugu, Hindi, or English (e.g., *"Ee shop ki ee month scheme enti?"*) for an outlet. FastAPI reads `rep_id` from the login token and locks the PostgreSQL session so only that rep's outlets are visible.
2. **Language & Intent Parsing:** The small Flash-class AI detects the reply language (`te`, `hi`, or `en`) and extracts a structured English request (`scheme_lookup` + `outlet_id`).
3. **Cache & Database Lookup:** Backend checks Redis (keyed by `region`, `channel`, and `month_version`). On a miss, it queries **active `scheme_rules` + `scheme_slabs`** matching that outlet's type/region and warehouse stock, plus a keyword + **multilingual vector search** over active circular text for edge rules.
4. **Placeholder Reply & Safety Check:** The AI writes the Telugu explanation using placeholders like `{min_qty}` and `{benefit}` (never writing raw discount numbers itself). Python fills those placeholders directly from the database row and runs a second check to ensure no unverified `%` appears before sending.

---

## 6. Data

### Main Entities (Managed PostgreSQL 16 + `pgvector`)

| Entity | Key Fields | Purpose |
| :--- | :--- | :--- |
| **Reps & Outlets** | `rep_id`, `outlet_id`, `name`, `channel` (kirana/bakery/pan), `region`, `territory_id`, `assigned_rep_id` | Maps beats and enforces per-rep row-level isolation inside PostgreSQL. |
| **Products & Stock** | `sku_id`, `name`, `mrp`, `warehouse_id`, `available_qty`, `updated_at` | Ensures visit pitches and Q&A only push in-stock products. |
| **Orders** | `order_id`, `client_order_id`, `outlet_id`, `rep_id`, `sku_id`, `qty`, `net_amount`, `order_date` | Mobile app writes here first (main daily order record) and syncs to data lake. |
| **Scheme Rules & Slabs** | `scheme_rules`: `scheme_id`, `circular_id`, `benefit_type` (`pct`/`free_goods`/`flat`), `combo_skus`, `excluded_channels`, `version`, `superseded_by`, `status` (`draft`/`active`/`expired`)<br>`scheme_slabs`: `slab_id`, `scheme_id`, `min_qty`, `discount_pct`, `free_qty`, `flat_amount` | Supports tiered slabs (5% at 10 cases, 8% at 25), "buy 10 get 1 free", combos, exclusions, and clean mid-month replacements. |
| **Circular Chunks** | `chunk_id`, `circular_id`, `content`, `embedding` (multilingual vector), `status`, `valid_to` | Searches English + Telugu circular text for policy terms and citations. |
| **Plans, Rollups, Logs** | `daily_visit_plans`, `sales_rollup_5min`, `qa_audit_logs` | Serves morning plans, fast manager BI charts, and full AI audit traces. |

### How Data Moves In
- **Data Lake ↔ PostgreSQL:** Nightly/hourly worker brings historical data lake updates into PostgreSQL; new mobile orders write to PostgreSQL first (triggering 5-minute `sales_rollup_5min` refreshes) and sync back to the data lake hourly/nightly.
- **Monthly & Mid-Month PDFs:** Admin uploads PDF → Worker extracts candidate `scheme_rules` + `scheme_slabs` and multilingual `scheme_chunks` → Admin reviews and clicks **Approve** → new version becomes `active`, superseded scheme moves to `expired` (`superseded_by` linked), and Redis scheme cache clears immediately.

---

## 7. AI design

- **Never Inventing Discounts (Placeholder Design):**
  1. *Approved Rules & Slabs Table:* Discounts, free goods, combos, and exclusions live in approved `scheme_rules` + `scheme_slabs` rows. Mid-month corrections expire the old version so only **one active version** exists per scheme.
  2. *Placeholder Replies:* The AI is instructed to write explanations using blanks (`{min_qty}`, `{benefit}`, `{valid_to}`) rather than typing numbers—avoiding rounding bugs or Telugu/Hindi number-word mismatches. Backend code fills exact database numbers into those blanks and double-checks no extra `%` crept in; if no active rule matches, it states *"No active scheme applies to this outlet."*
- **Safe Order-Drop Analysis:** For *"Why did this outlet's orders drop?"*, the AI calls safe pre-written queries (4-week vs. 8-week SKU trends, recent stock-outs, recently expired schemes) instead of writing free-form SQL.
- **Three Languages & Multilingual Search:** Because circulars contain Telugu text, `scheme_chunks` use **multilingual embeddings**. Mixed Tenglish/Hinglish queries are normalized to English intent for accurate database filtering, then answered in the rep's language with exact DB values injected.
- **Automated Evaluation:** Before pilot, run a **~150-case golden test set** split across **English, Telugu script, Romanized Tenglish, and Hindi** (plus expired-scheme, mid-month correction, and cross-rep access-denial tests).

---

## 8. Technology choices

| Area | Choice | Why This Fits FreshFizz |
| :--- | :--- | :--- |
| **Backend API** | Python 3.12 + FastAPI | Fast 3-month build, great PDF/AI tooling, built-in input/output data checking (Pydantic). |
| **Database + Search** | Managed PostgreSQL 16 + `pgvector` (Primary + Standby) | One database for tables, multilingual vector search, rollups, and per-rep RLS—with standby failover for 99.5% uptime and zero extra vector-DB cost. |
| **Cache** | Redis | Sub-50 ms morning reads for 2,000 reps and cheap FAQ caching (with instant clear on scheme updates). |
| **AI Model** | Small, low-cost model tier (e.g., Gemini Flash-class) | Fast (<1.5s), strong multilingual tool calling, and keeps 20k daily queries to a few dollars/day. |
| **Manager BI** | Apache Superset | Open-source ($0 license) and includes **built-in Row-Level Security filters** for managers (unlike Metabase, where RLS is a paid enterprise feature). |
| **Hosting** | Cloud Run / Azure Container Apps | Serverless scaling for the 8:30 AM spike and scale-to-zero overnight. |

---

## 9. Security and failure handling

### Access Control
- **Rep Isolation (Database RLS):** FastAPI reads `rep_id` strictly from the verified login token and sets it on the PostgreSQL session. Even under prompt injection, PostgreSQL returns zero rows for another rep's shops.
- **Manager Territory Isolation:** Because BI tools connect with a service account, **Apache Superset RLS filters** bind each logged-in manager's territory claim to every dashboard query.
- **Cache Isolation:** Redis lives outside Postgres RLS, so visit-plan keys always include `rep_id`, and Q&A cache keys include `region` and `channel` (never global) and purge on every scheme approval.

### When Something Breaks
- **AI Slow (>6s) or Down:** Retry once; on failure, skip AI phrasing and return a clean **verified scheme card or order-trend summary** straight from PostgreSQL.
- **Database Failover:** Managed PostgreSQL automatically switches to its standby replica with daily automated backups to protect the 99.5% uptime target.
- **Poor Mobile Signal & Sync Delays:** Mobile app uses its offline cached plan and queues orders with `client_order_id` (preventing duplicates). If the data lake lags, the 6:00 AM job uses the latest healthy snapshot and shows a freshness timestamp.

---

## 10. Plan

### First 3-Month Release (V1)
- **Month 1 — Data & Scheme Foundation:** Managed PostgreSQL + `pgvector` + standby + RLS; data lake sync + direct mobile order saving; PDF-to-rules + `scheme_slabs` extraction and admin approval screen.
- **Month 2 — Visit Plans & Manager BI:** 6:00 AM beat + product recommendation batch job, Redis cache + automatic cache clearing, offline-ready mobile APIs, and Apache Superset dashboard with manager RLS.
- **Month 3 — Multilingual AI & Rollout:** FastAPI 3-language assistant with placeholder injection and safe fallback cards; 150-case EN/TE/Tenglish/HI test suite; 100-rep pilot (Week 10) → 2,000-rep rollout (Week 12).

### Phase 2 (After V1)
- **Voice Input:** Telugu and Hindi speech-to-text for hands-free field use.
- **Geo-Route Optimization:** Map clustering across the 30–40 daily stops.
- **Proactive Manager Alerts:** Automated alerts on sharp territory drops or sudden SKU stock-outs.

---

\newpage

## 11. AI usage

*(Excluded from the 4–6 page limit as instructed)*

- **AI Tools Used:** Google Antigravity / Gemini for requirements gap analysis, drafting the 11-section structure, creating the SVG architecture diagram, and formatting the Word document.
- **What AI Helped With:** Structuring the architecture cleanly, computing rough scale/token costs, mapping data entities, and keeping technical choices easy to explain.
- **What I Changed or Rejected from AI Output:**
  1. *Caught a beat-math contradiction:* The initial draft copied "2,000 reps × 30–40 visits/day" alongside "50,000 outlets" without noticing that 60k–80k daily visits exceed 50,000 outlets and leave nothing to prioritize if each rep only has 30–40 shops. I added an explicit **~150–200 outlet beat** assumption and customer question.
  2. *Rejected live LLM calls for morning visit plans and open Text-to-SQL:* Replaced them with a **6:00 AM rule-based batch job** (for outlets + SKU picks) and **pre-written safe diagnostic queries** to keep costs low and prevent SQL/data leaks.
  3. *Hardened scheme accuracy & BI security:* Replaced simple `%`-only rules and regex number checking with **structured `scheme_slabs`**, **placeholder-based AI replies** (`{discount}` filled by code), **Redis purge on approval**, and **Apache Superset manager RLS** (replacing a tool where RLS requires paid licenses).
  4. *Toned down heavy jargon:* Rewrote dense buzzwords into clear, plain engineering language for a confident walkthrough.
