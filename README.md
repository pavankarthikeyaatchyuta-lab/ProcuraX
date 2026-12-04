# ProcuraX — Procurement & Retail Intelligence Platform

ProcuraX is a procurement and inventory management web application built for retail grocery stores and small businesses. It brings supplier invoices, stock movements, demand forecasting, purchase planning, payables, and branch transfers into one workspace backed by a relational ledger.

## Project overview

Store owners often track supplier deliveries across paper bills, GST e-invoices, spreadsheets, and point-of-sale tools. Because wholesale prices change quietly between deliveries and stock counts drift, margin leaks and stockouts usually go unnoticed until cash is tight.

ProcuraX handles the core workflow in one workspace:

### Invoice intake, offline OCR, and dynamic inventory
Staff can upload PDF distributor bills, camera photos, CSV/text slips, or GST e-invoice JSON files (up to 10 MB). Locally, `backend/app/offline_ocr.py` extracts printed and scanned bills on-device using `RapidOCR` (`rapidocr-onnxruntime`) and `PyMuPDF`, pairs the extracted lines with a local Ollama model (`qwen3.5:4b`), checks line-vs-invoice arithmetic totals, and falls back to `qwen3.5:4b` vision recognition when scans are handwritten or totals diverge (cloud Google Document AI remains optional when configured).

During side-by-side verification, extracted items are matched automatically against the catalog and supplier aliases. If a bill contains an item or supplier that is not registered yet, operators can add the new product (with optional SKU, unit, retail selling price, and reorder threshold) or new supplier directly on the review screen; verifying the bill creates the catalog/alias records and posts purchase stock movements into live inventory at once.

### Double-entry stock ledger & customer sales deductions
Opening balances, supplier purchases, customer sales, returns, branch transfers, and physical count adjustments are stored as append-only movements instead of overwriting stock totals in place. Supplier invoices add stock (converting bulk packs into retail base units from the line unit factor), while customer sales deduct stock automatically through **Record Quick Sale** in the top Quick Actions bar (`POST /sales/quick-record`), bulk **`sales` CSV/XLSX imports** (`Purchasing -> Invoices & Receipts -> Import`), or manual **Signed stock adjustments** (`/inventory/stock/adjust`).

### Demand forecasting and purchase planning
Daily demand estimates use historical sales (moving average, weekly baseline, exponential smoothing, or Croston-SBA depending on available history and intermittency) or a manual override. From there, the planner computes order quantities against lead time, review cycle, safety days, current stock, case packs, minimum order quantities, and a user-set cash budget.

### Profit leak checks and customer demand register
The leak detector compares recent purchase unit costs against historical prices and current selling prices to flag cost increases above 5% and negative retail margins. Counter staff can also log unmet customer requests for unstocked items so repeated requests factor into purchasing decisions.

### Multi-branch controls and assistant
Branches track their own budgets, manager approval limits, RFQs, goods receipts, payables, supplier credits, and inter-branch stock transfers, with live WebSocket updates across open sessions. An assistant view answers store questions in English, Telugu, or Hindi directly from database records and lists the matching rows as evidence.

## Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, SQLite (default `backend/procurement.db`, configurable via `DATABASE_URL` for PostgreSQL), Argon2id password hashing, HTTP-only sessions with CSRF tokens, optional TOTP MFA.
- **Offline OCR & integrations:** `rapidocr-onnxruntime`, `pymupdf` (`fitz`), Pillow, local Ollama HTTP API (`qwen3.5:4b` with vision escalation), optional Google Document AI & Zoho Books OAuth sync.
- **Frontend:** Next.js 16 (App Router), React 19, TypeScript, custom CSS variables (`frontend/app/design.css`), Lucide icons.
- **Testing & ops:** Pytest with FastAPI TestClient, TypeScript (`tsc --noEmit`), Playwright E2E smoke test, PowerShell backup/restore scripts, Docker Compose configuration.

## Repository layout

```text
CSP Project/
├── backend/
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                # Auth, catalog, documents, imports, baskets, settings, reset API
│   │   ├── operations_api.py      # Branches, RFQs, POs, receipts, payables, transfers, reports
│   │   ├── operations.py          # Transactional state transitions and branch rules
│   │   ├── domain.py              # Stock ledger, forecasts, planner math, leaks, assistant queries
│   │   ├── models.py              # SQLAlchemy tables and foreign-key relationships
│   │   ├── offline_ocr.py         # Local RapidOCR + PyMuPDF + Ollama (qwen3.5:4b) extraction pipeline
│   │   ├── integrations.py        # Zoho Books client, catalog matching, Document AI / ClamAV / jobs
│   │   ├── imports.py             # CSV/XLSX import, dynamic product creation & ledger posting
│   │   ├── security.py            # Argon2id hashing, session/CSRF helpers, encryption, rate limit
│   │   ├── realtime.py            # WebSocket connection manager
│   │   ├── cli.py                 # CLI commands: init, seed, reset MFA, create user
│   │   └── db.py, schemas.py, operations_schemas.py, branch_scope.py, metrics.py, scheduler.py
│   ├── migrations/                # Alembic schema migrations
│   └── tests/                     # Pytest suite (41 tests)
├── frontend/
│   ├── app/
│   │   ├── design.css             # Application styling and layout rules
│   │   ├── login/page.tsx         # Sign-in screen
│   │   └── (workspace)/           # Protected routes (overview, purchasing, inventory, intelligence, administration, notifications)
│   ├── components/                # Page and form modules (shell, overview, procurement, inventory, invoices, invoice-tools, finance, intelligence, platform-intelligence, catalog, administration, quick-actions, realtime-provider, workspace, ui)
│   ├── lib/realtime.ts            # Reconnecting WebSocket client
│   └── tests/operations.spec.ts   # Playwright end-to-end test
├── docs/                          # COVERAGE.md, OPERATIONS.md, VERIFICATION.md
├── samples/                       # CSV templates, e-invoice JSON, and ready-to-upload test bills (samples/test-bills/)
└── scripts/                       # setup.ps1, backup.ps1, restore.ps1, verify-backup.ps1
```

## Local setup

Requirements: Python 3.11+, Node.js 18+, npm, Git, and Ollama (optional for offline LLM/vision parsing; falls back to RapidOCR text extraction if Ollama is stopped). No external cloud API keys are required for core OCR, inventory, forecasting, or assistant features.

### 1. Start the backend API

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

Set-Location backend
..\.venv\Scripts\python -m app.cli init
..\.venv\Scripts\python -m app.cli seed
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Offline OCR settings in `.env`:

```env
OFFLINE_OCR_ENABLED=true
OLLAMA_BASE_URL=http://127.0.0.1:11434
OFFLINE_OCR_MODEL=qwen3.5:4b
```

If Ollama is not running as a background service, start it with `ollama serve`. If you run Next.js against a different backend port, set `API_URL` before starting the frontend (defaults to `http://127.0.0.1:8000` in `frontend/next.config.ts`).

Useful endpoints once running:
- Health check (includes `offline_ocr` model and runtime status): `http://127.0.0.1:8000/health`
- OpenAPI docs: `http://127.0.0.1:8000/docs`

### 2. Start the frontend

In a second PowerShell terminal:

```powershell
Set-Location frontend
npm install
npm run dev -- -p 3001
```

Open `http://localhost:3001/login`.

## Demo credentials and clean-slate reset

Running `python -m app.cli seed` creates a sample store (`Asha Daily Mart`, 8 grocery items, 3 suppliers, and historical sales/purchase records) accessible with:

- **Email:** `owner@procurax.local`
- **Password:** `procurax123` (or `DEMO_PASSWORD` from `.env`)

When you want to clear out test or sample records and start using real store data, use **Reset to Clean Slate** from the top banner or go to **Administration -> Business Settings -> System Preferences**:
- **Clean Transactions Only:** Clears purchase orders, invoices, sales, stock movements, notifications, and unmet demand requests while keeping your registered products, branches, and suppliers.
- **Complete Wipe:** Removes the catalog and suppliers as well so the workspace starts empty while keeping user logins intact.

To rebuild the SQLite database completely from scratch via CLI:

```powershell
Set-Location backend
Remove-Item -Force procurement.db -ErrorAction SilentlyContinue
..\.venv\Scripts\python -m app.cli init
```

## Replenishment calculation

Order recommendations in `backend/app/domain.py` follow a periodic-review replenishment calculation bounded by shelf cover, storage limits, supplier pack size, MOQ, and available cash budget:

```text
Target Stock = daily_demand * (lead_days + review_days + safety_days)
Needed Units = max(0, Target Stock - available_on_hand - on_order)
```

Quantities are rounded up to full supplier pack multiples, checked against storage caps and maximum cover days, and allocated across feasible supplier quotes using contribution per rupee spent.

## Verification

Run automated checks locally with:

```powershell
# Backend suite (41 tests)
Set-Location backend
..\.venv\Scripts\python -m pytest tests -q

# Frontend TypeScript check
Set-Location frontend
npm run typecheck
```

Quick HTTP health checks in PowerShell:

```powershell
(Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing).StatusCode
(Invoke-WebRequest -Uri 'http://localhost:3001/login' -UseBasicParsing).StatusCode
```

External connector limits (unconfigured Zoho Books and Google Document AI keys, greedy budget optimizer bounds, and deployment hardening notes) are documented in [docs/COVERAGE.md](docs/COVERAGE.md) and [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Project team and context

Developed as a B.Tech III Year Community Service Project in the Department of CSE (AI & ML), Ramachandra College of Engineering (Autonomous), Eluru (field engagement at Vatluru, Sri Ram Nagar, Andhra Pradesh – 534007).

- **Team:** Atchyuta Pavan Karthikeya (`24ME1A4206`), Busireddy Mohan Narayana Reddy (`24ME1A4213`), Ganedi Chandrakanth (`24ME1A4218`), Maddula Hemanth (`24ME1A4232`)
- **Faculty Guide & HoD:** Dr. B. Saradha | **Principal:** Dr. M. Muralidhara Rao
- **Repository:** `https://github.com/pavankarthikeyaatchyuta-lab/ProcuraX`
