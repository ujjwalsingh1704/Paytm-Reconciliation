# RupeeTrace for Paytm
### AI-Native Payment Reconciliation & MDR Recovery

> **Live App:** https://paytm-reconciliation-1.onrender.com

> Close your books in minutes, not days, and recover the revenue your gateways quietly take.

RupeeTrace is an AI-powered reconciliation and revenue-recovery engine built for Paytm merchants. It unifies Paytm PG, POS, and Soundbox settlements, third-party gateways, orders and COD data, and bank statements into a single, explainable workspace.

It automatically:

- **Detects silent MDR leakage** by flagging transactions billed above your contracted rate
- **Matches unstructured bank PDFs** to settlements and orders without manual lookups
- **Drafts one-click recovery packets** with evidence, ready to send to gateways or banks

---

## The Problem

### Settlements never land in one clean line
Growing D2C brands, omnichannel retailers, and SMBs typically run 2-3 payment gateways, COD courier partners, and multiple bank accounts. Money arrives from many sources, on different schedules, in different formats.

### Reconciliation is still manual
Finance teams spend **15-30 hours every week** downloading CSVs and bank PDFs and stitching them together with VLOOKUPs just to close the books.

### 1-3% of GMV leaks silently
Revenue is lost or stuck in places that are hard to see:

- Unlinked bank credits
- Delayed or missing refunds
- COD remittance mismatches
- MDR overcharges, such as gateways billing at higher fallback slabs

Most SMBs don't have the bandwidth to audit every transaction, so this money is never recovered.

> **AI as the wedge:** Using AI to handle messy bank PDFs, fuzzy UTRs, and automated dispute packets is what separates RupeeTrace from legacy Excel-style reconciliation tools.

---

## Key Features

| Feature | What it does |
|---|---|
| **Unified Reconciliation** | Connects PG, POS, Soundbox, third-party gateways, orders/COD, and bank data |
| **MDR Leakage Detection** | Compares charged MDR against contracted rates and flags deviations |
| **Bank PDF Matching** | Extracts and matches credits from unstructured bank statements |
| **Explainable Results** | Every match and mismatch comes with a clear reason |
| **Recovery Packets** | Generates ready-to-send dispute documents with supporting evidence |

---

## How It Works

1. **Ingest**: Pull in settlements, orders, COD remittances, and bank statements
2. **Match**: Link transactions across sources using AI-assisted matching
3. **Detect**: Surface MDR overcharges, missing credits, and refund delays
4. **Recover**: Generate and send recovery packets in one click

### Reconciliation & AI Workflow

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

### Live AI Copilot Flow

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

## Getting Started

```bash
# Clone the repository
git clone https://github.com/ujjwalsingh1704/Paytm-Reconciliation.git
cd Paytm-Reconciliation

# Start Backend (FastAPI)
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Start Frontend (Next.js)
cd ../frontend
npm install
npm run dev
```

---

## Tech Stack

- **Frontend:** Next.js 15, React 19, TypeScript, Tailwind CSS
- **Backend:** FastAPI, Python, SQLAlchemy, Alembic
- **AI / Copilot:** Google Gemini (`gemini-3.5-flash`)
- **Database & Cache:** PostgreSQL (Row-Level Security), Redis

## Roadmap

- [ ] Direct Paytm Merchant Settlement API & Webhook sync
- [ ] Account Aggregator (AA) automated bank statement ingestion
- [ ] One-click outbound dispute submission

## Contributing

Contributions are welcome. Please open an issue to discuss major changes before submitting a pull request.

## License

MIT
