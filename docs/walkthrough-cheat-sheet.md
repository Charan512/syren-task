# 15-Minute No-Notes Walkthrough Cheat Sheet (1:30 PM)

> **Rule:** No slides or notes in the 1:30 PM walkthrough. Know these **3 core pillars**, **2 data flows**, and **9 sharp panel questions** in plain English.

---

## 1. Your 2-Minute Opening Pitch
1. **The Problem:** 2,000 FreshFizz reps visit 30–40 kirana/bakery/pan shops a day across Telangana & AP (out of 50,000 outlets total). Today they waste an hour every morning checking sheets and monthly PDFs, and managers wait a week for Excel sales reports.
2. **Core Design Idea:** Keep **math, ranking, and access control deterministic** in code and PostgreSQL; use **AI only where language is needed** (understanding English/Telugu/Hindi questions and explaining verified database results).
3. **Three Pillars:**
   - **6:00 AM Batch Job + Redis:** Pre-builds today's 30–40 outlet list from each rep's ~150–200 outlet beat and picks which products to pitch—loads in <50 ms at 8:30 AM at **$0 AI cost**.
   - **Approved Rules + Slabs + Placeholders:** Monthly PDFs go into `scheme_rules` + `scheme_slabs`, checked by an admin. The AI uses placeholders like `{discount}` that Python fills directly from the database → **zero invented discounts**.
   - **End-to-End Access Control:** PostgreSQL Row-Level Security isolates reps to their own outlets; **Apache Superset RLS filters** isolate managers to their own territories; Redis keys are region/rep-scoped and cleared on every scheme approval.

---

## 2. Two Flows in 30 Seconds Each
- **Morning Visit Plan:** Nightly sync updates outlets, orders, and stock → 6:00 AM job scores each rep's ~150–200 beat → picks top 30–40 outlets + picks products (bought before but overdue, popular at nearby similar shops, or on active scheme—filtered to in-stock) → saved to Redis → phone loads & caches offline.
- **Scheme Q&A:** Rep asks in Telugu/Hindi/Tenglish → backend locks Postgres to `rep_id` from login token → Flash-class AI normalizes intent & language → backend checks Redis (`region`+`channel`) or queries active `scheme_rules`/`scheme_slabs` + multilingual `pgvector` search → AI writes reply with `{discount}`/`{min_qty}` placeholders → Python fills exact numbers from DB.

---

## 3. Panel Grill Questions & Crisp Plain-English Answers

1. **"Wait—2,000 reps × 30–40 visits is 60k–80k visits, but there are 50,000 outlets. How does that add up?"**
   - *Answer:* Outlets are visited more than once a week (or reps share beats). Each rep owns a weekly/bi-weekly beat of ~150–200 outlets, and the 6:00 AM job picks today's top 30–40 from that larger beat. I also flagged this as a question for the customer—and noted it in Section 11 as a catch I fixed from the initial AI draft!
2. **"How does the system pick *which products* to recommend at each shop?"**
   - *Answer:* Three simple deterministic signals: (1) products that shop bought before but hasn't reordered recently, (2) top sellers at similar nearby shops (kirana/bakery/pan), and (3) products with an active scheme—all filtered to items currently in warehouse stock.
3. **"How do you guarantee the AI NEVER invents a discount or breaks on Telugu/Hindi number words?"**
   - *Answer:* First, schemes live in approved `scheme_rules` + `scheme_slabs` (handling tiered slabs, buy-10-get-1-free, combos, and exclusions). Second, the AI never writes discount numbers at all—it writes sentences with `{min_qty}` and `{benefit}` placeholders, and our Python code fills them straight from the DB row, plus a secondary `%` check and a non-AI fallback card.
4. **"What happens if a corrected scheme circular comes out mid-month?"**
   - *Answer:* Admin uploads and approves the correction → the old version automatically switches to `expired` with a `superseded_by` link (so only **one version** is ever active per scheme) → Redis scheme cache is cleared immediately so nobody sees the old rule.
5. **"How do you stop a BI tool from bypassing your database Row-Level Security for managers?"**
   - *Answer:* Since BI tools usually connect with one service account, we use **Apache Superset** because it has **built-in RLS filters** free and open-source (unlike Metabase, where RLS is paid), binding each manager's logged-in territory to every chart query.
6. **"What about Redis? It sits outside PostgreSQL RLS."**
   - *Answer:* Every Redis key is scoped: morning visit plans are keyed by `rep_id`, and scheme Q&A cache keys include `region` and `channel`—plus all scheme keys flush automatically whenever an admin approves a circular.
7. **"How do you hit 99.5% uptime with one database, and who is the source of truth for orders?"**
   - *Answer:* We run **managed PostgreSQL with a standby replica** (automatic failover + daily backups). For orders, the mobile app writes **first to PostgreSQL** (using `client_order_id` to prevent offline duplicate submits) for near-real-time dashboards, then syncs back to the data lake hourly/nightly.
8. **"How much will the AI actually cost per month?"**
   - *Answer:* Morning visit plans cost **$0 in AI** (batch job). Only Q&A hits the small Flash-class model: ~20,000 queries/day × ~2,000 tokens is just **a few dollars a day (~$100–$150/month)**, plus Redis caching cuts repeat questions further.
9. **"What did the AI tools get wrong when you designed this?"**
   - *Answer:* Four things I caught and fixed: (1) it missed the 60k–80k visits vs. 50k outlets math mismatch, (2) it initially suggested live AI for visit plans & open Text-to-SQL, (3) its first scheme schema couldn't handle "buy 10 get 1 free" or tiered slabs and relied on fragile regex number checks instead of placeholders, and (4) it suggested Metabase without noticing Metabase's RLS is a paid feature—so I switched to Apache Superset.
