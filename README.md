# ProcuraX

ProcuraX is a procurement and inventory management web application built for retail grocery stores and small businesses. It brings supplier invoices, stock movements, demand forecasting, purchase planning, payables, and branch transfers into one workspace backed by a relational ledger.

## Project overview

Store owners often track supplier deliveries across paper bills, GST e-invoices, spreadsheets, and point-of-sale tools. Because wholesale prices change quietly between deliveries and stock counts drift, margin leaks and stockouts usually go unnoticed until cash is tight.

ProcuraX handles the core workflow in one workspace:

### Invoice intake and verification
Staff can upload PDF distributor bills, camera photos, or GST e-invoice JSON files (up to 10 MB). When Google Document AI is configured it extracts lines from scans; otherwise local parsing handles JSON and CSV tables and opens a side-by-side review screen. Operators match extracted items to catalog SKUs and verify arithmetic totals before any inventory or payable entry is posted.

### Double-entry stock ledger
Opening balances, purchases, sales, returns, transfers, and physical count adjustments are stored as append-only movements instead of overwriting stock totals in place. Pack-to-unit conversions (for example, buying a 12-pack carton and selling single retail packets) apply automatically from the invoice line's unit factor.

### Demand forecasting and purchase planning
Daily demand estimates use historical sales (moving average, weekly baseline, exponential smoothing, or Croston-SBA depending on available history and intermittency) or a manual override. From there, the planner computes order quantities against lead time, review cycle, safety days, current stock, case packs, minimum order quantities, and a user-set cash budget.

### Profit leak checks and POS quick actions
The leak detector compares recent purchase unit costs against historical prices and current selling prices to flag cost increases above 5% and negative retail margins. Counter staff can also log quick POS sales that immediately deduct stock and record unmet customer requests so repeated out-of-stock asks show up during purchasing.

### Multi-branch controls and assistant
Branches track their own budgets, manager approval limits, RFQs, goods receipts, payables, supplier credits, and inter-branch stock transfers, with live WebSocket updates across open sessions. An assistant view answers store questions in English, Telugu, or Hindi directly from database records and lists the matching rows as evidence.

## Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.0, Alembic, SQLite (default `backend/procurement.db`, configurable via `DATABASE_URL` for PostgreSQL), Argon2id password hashing, HTTP-only sessions with CSRF tokens, optional TOTP MFA.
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
│   │   ├── integrations.py        # Zoho Books client, GST e-invoice parser, Document AI / ClamAV
│   │   ├── imports.py             # CSV/XLSX preview, mapping, and atomic batch import
│   │   ├── security.py            # Argon2id hashing, session/CSRF helpers, encryption, rate limit
│   │   ├── realtime.py            # WebSocket connection manager
│   │   ├── cli.py                 # CLI commands: init, seed, reset MFA, create user
│   │   └── db.py, schemas.py, operations_schemas.py, branch_scope.py, metrics.py, scheduler.py
│   ├── migrations/                # Alembic schema migrations
│   └── tests/                     # Pytest suite (40 tests)
├── frontend/
│   ├── app/
│   │   ├── design.css             # Application styling and layout rules
│   │   ├── login/page.tsx         # Sign-in screen
│   │   └── (workspace)/           # Protected routes (overview, purchasing, inventory, intelligence, administration, notifications)
│   ├── components/                # Page and form modules (shell, overview, procurement, inventory, invoices, finance, intelligence, platform-intelligence, catalog, administration, quick-actions, realtime-provider, workspace, ui)
│   ├── lib/realtime.ts            # Reconnecting WebSocket client
│   └── tests/operations.spec.ts   # Playwright end-to-end test
├── docs/                          # COVERAGE.md, OPERATIONS.md, VERIFICATION.md
├── samples/                       # CSV and e-invoice JSON import templates
└── scripts/                       # setup.ps1, backup.ps1, restore.ps1, verify-backup.ps1
```

## Local setup

Requirements: Python 3.11+, Node.js 18+, npm, and Git.

### 1. Start the backend API

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

Set-Location backend
python -m app.cli init
python -m app.cli seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

If you run Next.js against a different backend port, set `API_URL` before starting the frontend (defaults to `http://127.0.0.1:8000` in `frontend/next.config.ts`).

Useful endpoints once running:
- Health check: `http://127.0.0.1:8000/health`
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
..\.venv\Scripts\python -m app.cli init --drop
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
# Backend suite (40 tests)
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
