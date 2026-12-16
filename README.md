# RupeeTrace for Paytm — AI-Native Payment Reconciliation & MDR Recovery

> **Paytm Build for India AI Hackathon (Mumbai Edition)** · Theme: **Win the Merchant's Payment Mix**

RupeeTrace is an AI-core financial reconciliation and revenue recovery engine built for Paytm merchants. It connects **Paytm PG/POS/Soundbox settlements**, **third-party gateways**, **orders/COD**, and **bank statements** into one explainable workspace—detecting silent MDR leakage, matching unstructured bank PDFs, and drafting one-click recovery packets.

---

## Why This Is Important (The Real-World Problem)

- **Multi-Gateway Reality:** Growing Indian D2C brands, omnichannel retailers, and SMBs use **2–3 payment gateways + COD couriers + multiple bank accounts**, so settlements never land in one clean line.
- **Manual Excel Hell:** Finance teams spend **15–30 hours every week** downloading CSVs and bank PDFs to do manual VLOOKUPs just to close their books.
- **1–3% of GMV Lost Silently:** Real money gets stuck or lost in **unlinked bank credits, delayed refunds, COD remittance mismatches, and silent MDR overcharges** (e.g., gateways billing at higher fallback slabs)—and most SMBs lack the bandwidth to audit every transaction.

---

## System & AI Reconciliation Workflow

```mermaid
flowchart LR
    A["Paytm PG / POS / Soundbox"] --> D["Ingestion & Normalization"]
    B["Orders & Logistics (CSV / Excel)"] --> D
    C["Bank Statements (CSV / PDF / AA)"] --> D
    D --> E["AI Semantic Matcher + Integer-Paise Ledger"]
    E --> F["MDR & Fee-Leakage Auditor"]
    E --> G["Human-Gated Match Review"]
    F --> H["Live Gemini Finance Copilot"]
    G --> I["Recovery & Dispute Packets"]
```

---

## Live AI Copilot Flow

```mermaid
sequenceDiagram
    participant M as Merchant / Finance Team
    participant UI as Next.js UI (/ & /app)
    participant API as FastAPI Backend (/api/v1/assistant/demo)
    participant AI as Gemini 3.5 Flash

    M->>UI: Asks "Why was Paytm Settlement #SET-481 short by ₹18,400?"
    UI->>API: POST /api/v1/assistant/demo
    API->>AI: Sends ledger context + contracted MDR slabs
    AI-->>API: Returns root cause (ORD-9042, ORD-9088, MDR variance)
    API-->>UI: Streams structured ₹ breakdown & Paytm Mix recommendation
```

---

## Key Features

| Module | What It Does |
| :--- | :--- |
| **Overview Dashboard** | Expected vs. Received vs. Pending vs. Needs Attention cards, Money Flow strip, Data Gap alerts, and Recovery Progress. |
| **Live AI Copilot** | Conversational finance assistant powered by **Gemini (`gemini-3.5-flash`)** for root-cause settlement traces and MDR audits. |
| **Reconciliation & Match Review** | Aggregates settlement batches by payout reference and holds unconfirmed bank statement lines for human review. |
| **Data Sources** | CSV, Excel, and bank statement PDF ingestion with persisted column mappings. |
| **Refunds & Recovery** | Tracks stuck refunds, deductions, and recovery case statuses (`Found`, `In review / claimed`, `Recovered`). |
| **Reports** | Date-filtered reconciliation snapshots with CSV/Excel export. |

---

## Quick Start (Local Development)

### 1. Backend (FastAPI)
```powershell
cd backend
$env:GEMINI_API_KEY="your-gemini-api-key"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health/ready`

### 2. Frontend (Next.js)
```powershell
cd frontend
npm install
npm run dev
```
- Landing Page & Live AI Copilot Demo: `http://localhost:3000`
- Workspace (Sign up / Sign in): `http://localhost:3000/app`

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── routers/          # overview, reconciliation, recovery, refunds, reports, assistant
│   │   ├── assistant.py      # In-app assistant logic
│   │   ├── matching.py       # Semantic & deterministic matching engine
│   │   └── models.py         # PostgreSQL / SQLAlchemy models with tenant isolation
│   └── migrations/           # Alembic schema migrations
├── frontend/
│   ├── app/                  # Next.js App Router pages (/, /app, /features, /security)
│   └── src/components/
│       ├── marketing/        # PaytmAiCopilotDemo, MarketingShell, VideoShowcase
│       └── AppPage.tsx       # Workspace (Overview, Reconciliation, Match review, etc.)
└── docs/
    ├── paytm-hackathon-notes.md
    └── paytm-voiceover-script.md
```
