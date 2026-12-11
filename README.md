# FreshFizz Smart Sales Assistant — Architecture & Working Prototype

Enterprise AI architecture assignment and full-stack working prototype built for **Syren Cloud (Agent Studio — AI Engineer Graduate)**.

---

## Deliverables Overview

| Deliverable | Path | Purpose |
| :--- | :--- | :--- |
| **Submission Word Doc** | [SriramCharan_Architecture.docx](SriramCharan_Architecture.docx) | 4–6 page architecture document (Sections 1–10) + Section 11 AI Usage |
| **System Diagram** | [docs/architecture-diagram.png](docs/architecture-diagram.png) | Clean 4-column visual system architecture |
| **Walkthrough Prep** | [docs/walkthrough-cheat-sheet.md](docs/walkthrough-cheat-sheet.md) | 15-minute no-notes walkthrough pitch & panel Q&A defense |
| **Frozen API Contract** | [docs/api-contract.json](docs/api-contract.json) | Machine-readable REST contract shared across backend & frontend |
| **DB & Schema Spec** | [docs/schemas.md](docs/schemas.md) | PostgreSQL 16 + `pgvector` + Row-Level Security (RLS) DDL |
| **Backend Prototype** | [backend/](backend/) | Python + FastAPI + Pydantic + local PostgreSQL 14 (with native RLS) + `pytest` + evals |
| **Frontend Prototype** | [frontend/](frontend/) | React 18 + TypeScript + Vite + Tailwind + TanStack Query (Apple UI principles) |

---

## Quick Start (Run Prototype Locally)

### 1. Start the Backend (Port 8000)
```bash
cd backend
/usr/bin/python3 -m uvicorn app.main:app --reload --port 8000
```
- API Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/v1/health`

### 2. Start the Frontend (Port 5173)
```bash
cd frontend
PATH="/opt/homebrew/bin:$PATH" npm run dev -- --port 5173
```
- Open `http://localhost:5173` in your browser.
- Use the top-right **Persona Switcher** to switch between `REP_101` (Telangana), `REP_102` (Vijayawada), `MGR_01` (Area Manager), and `ADM_01` (Trade Marketing Admin).

---

## Tests & Agent Evals

```bash
# 1. Backend unit + API integration tests (10 passed)
/usr/bin/python3 -m pytest backend/tests -v

# 2. Multilingual AI + RLS + Guardrail eval suite (14/14 passed)
/usr/bin/python3 backend/evals/run_evals.py

# 3. Frontend TypeScript & Vite production build
cd frontend && PATH="/opt/homebrew/bin:$PATH" npx tsc --noEmit && PATH="/opt/homebrew/bin:$PATH" npm run build
```

---

## Core Design Decisions & Failure Modes Covered
1. **6:00 AM Batch Visit Engine + Redis Cache:** Scores each rep's ~150–200 outlet beat and picks today's top 30–40 outlets + 3-signal product recommendations (`bought_before_overdue`, `similar_outlet_popular`, `active_scheme`) filtered to in-stock SKUs — `$0` LLM cost for 80,000 daily outlet pitches and `<50 ms` 8:30 AM mobile load.
2. **Zero-Hallucination Scheme Engine:** Monthly/mid-month circulars parse into relational `scheme_rules` + `scheme_slabs` requiring admin approval. The AI responds using `{min_qty}` / `{benefit}` placeholders filled straight from the database + a secondary numeric guard and a non-AI fallback card.
3. **End-to-End Access Control (RLS):** Rep isolation is enforced at the data layer from the verified login identity (never prompt-only); manager summaries enforce territory RLS filters; Redis Q&A keys are region/channel-scoped and cleared automatically upon scheme approval.
