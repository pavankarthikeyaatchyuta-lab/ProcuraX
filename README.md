<div align="center">

# 📦 ProcuraX

### **AI Procurement Intelligence & Smart Replenishment Platform for Retail MSMEs**

[![Next.js](https://img.shields.io/badge/Next.js-16.4-black?style=for-the-badge&logo=next.js)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python)](https://python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-Zero_Config-003B57?style=for-the-badge&logo=sqlite)](https://sqlite.org/)
[![WebSockets](https://img.shields.io/badge/Realtime-WebSocket_Sync-2563EB?style=for-the-badge)](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald?style=for-the-badge)](LICENSE)

*Know what to buy. When to buy. How much to buy and where.*

[Key Modules](#-key-modules--capabilities) • [Live Demos & Credentials](#-default-demo-credentials) • [Quick Start](#-quick-start-guide) • [Architecture](#-architecture--tech-stack) • [API & Workflows](#-core-workflows)

</div>

---

## 🌟 Executive Overview

**ProcuraX** (formerly *Vyaya*) is an enterprise-grade, transaction-safe AI procurement intelligence and smart replenishment system purpose-built for independent grocery stores, supermarkets, pharmacies, and wholesale retail MSMEs.

Small retail businesses frequently suffer from **profit erosion, unexpected supplier price surges, stockouts on high-velocity items, and dead stock accumulation** due to fragmented operations and guesswork purchasing. 

ProcuraX unifies **supplier invoice processing, live inventory ledger, counter POS sales, local market demand, and price anomaly detection** into an integrated, cash-flow-aware AI decision workspace.

---

## 🎯 What Problems ProcuraX Solves

| Challenge in Retail MSMEs | ProcuraX Intelligent Solution |
| :--- | :--- |
| **Manual Bill Entry Overhead** | **Smart Invoice Extraction**: Drag-and-drop or camera snap supplier bills (PDF, JPG, PNG, GST e-invoice JSON). Extracts line items, HSN, taxes, and quantities automatically with side-by-side reconciliation. |
| **Silent Supplier Price Surges** | **Profit Leak Detector**: Flags supplier rate increases, below-cost retail sales, and price divergence against historical baselines before committing bills. |
| **Stockouts & Overstocking** | **Cash-Aware Smart Replenishment**: Computes mathematical reorder quantities using $Q = \max(0, d(L+R) + S - I - P)$ with pack sizes, supplier MOQs, and cash budget constraints. |
| **Uncaptured Customer Demand** | **Unmet Demand Register**: Logs unstocked item requests at checkout and scores commercial trial opportunities via weighted multi-factor scoring. |
| **Scattered Business Records** | **Grounded AI Business Assistant**: Factual conversational query engine grounded strictly in verified SQLite/PostgreSQL store records with multi-lingual support (English, Telugu, Hindi). |
| **Mobile Counter Friction** | **Adaptive Mobile UI/UX**: Compact touch-first interface with bottom navigation, elevated camera bill scanner, 32px action buttons, and zero horizontal scroll. |

---

## 🚀 Key Modules & Capabilities

### 1. 🧾 Supplier Invoice & Receipt OCR Intelligence
- **Universal Bill Ingestion**: Upload scanned receipts, PDF invoices, JPEG/PNG photos, or structured GST e-invoice JSON files.
- **Built-in Device Camera Scanner**: Live camera viewfinder with edge alignment guides and instant snap-and-extract capabilities for mobile counter staff.
- **Side-by-Side Review Workspace**: Renders the original source document alongside extracted line items for verification.
- **Interactive Product Mapping Chips**: One-click suggested match pills (with confidence score) immediately assign the canonical catalog SKU.
- **Live Arithmetic Reconciliation**: Validates calculated line subtotals, GST allocations, freight, and discounts against the stated grand total, preventing invoice accounting mismatches.

### 2. 📊 Executive Dashboard & Live Operations
- **Real-Time KPI Tracking**: Inbound deliveries, stock health, price anomaly alerts, active customer requests, and purchasing volume.
- **Dynamic Today's Priorities**: Real-time action cards (reorders, price alerts, customer demand) synced reactively to live store data.
- **Context-Aware Quick Actions**: Record rapid counter sales, capture customer product requests, or launch the purchasing planner in one click without redundant page buttons.
- **Bi-directional WebSocket Live Sync**: Dynamic connection badge with live tickers ("just now", "12s ago") ensuring multi-terminal inventory parity.

### 3. 📦 Transaction-Safe Stock Ledger
- **Strict Double-Entry Movements**: Purchases increment physical stock, sales decrement stock, physical audits record auditable discrepancies.
- **Non-Destructive Corrections**: Inventory changes never mutate historical rows; corrections append reversal and replacement entries for rigorous financial auditability.
- **Unit Conversion & Multiples**: Converts supplier invoice units (e.g. cartons, sacks, bags) into store retail units (e.g. packets, bottles, kg).

### 4. 🧠 Cash-Flow-Aware Smart Replenishment Planner
- **Stockout-Aware Reorder Formula**:
  $$\text{Reorder Quantity } Q = \max\Big(0, d \cdot (L + R) + S - I - P\Big)$$
  *Where $d$ is average daily velocity, $L$ is lead time, $R$ is review frequency, $S$ is safety stock, $I$ is on-hand inventory, and $P$ is open purchase orders.*
- **Supplier MOQ & Pack Multiples**: Automatically rounds quantities up to supplier Minimum Order Quantities (MOQ) and case pack counts.
- **Budget Optimization**: Prioritizes stock replenishment within a user-declared working capital budget (e.g. ₹50,000) to maximize stock coverage and prevent cash-flow traps.
- **Supplier Negotiation Points**: Auto-generates factual talking points (historical volume, competitor pricing) with one-click copy for phone or WhatsApp ordering.

### 5. 🔍 Profit Leak & Price Surge Detector
- **Supplier Cost Divergence**: Compares current invoice prices against historical quotes and alerts shop owners of silent price hikes.
- **Negative Margin Warning**: Identifies items where supplier price increases exceed current retail selling prices.
- **Quantified Rupee Impact**: Estimates monthly rupee losses caused by unpassed price surges.

### 6. 🛍️ Local Market Demand Intelligence
- **Unmet Customer Demand Register**: Fast cashier logging of customer requests for unstocked brands or package sizes.
- **Product Opportunity Scoring**:
  $$\text{Score } S = 0.40 \cdot S_{\text{freq}} + 0.25 \cdot S_{\text{category}} + 0.25 \cdot S_{\text{margin}} - 0.10 \cdot S_{\text{risk}}$$
  *Scores trial viability and forecasts potential monthly incremental revenue.*
- **Seasonal & Local Signals**: Alerts retailers to regional festivals, weather transitions, and bulk demand trends.

### 7. 🤖 Grounded AI Business Assistant
- **Zero Hallucination Guarantee**: All answers cite verified SQL database tables with expandable evidence inspection drawers.
- **Multi-Lingual Natural Language**: Chat with your store records in **English**, **తెలుగు (Telugu)**, or **हिन्दी (Hindi)**.
- **Actionable Insights**: Ask *"Which supplier gave me the best price for sunflower oil?"* or *"What products are running out this week?"* and receive verified tables and recommendations.

### 8. 📱 Mobile-First PWA Experience
- **Bottom Navigation Dock**: Quick switching between Overview, Planner, Camera Scan, Inventory, and Navigation Drawer.
- **Elevated Scan Action Button**: Prominent center scan button for immediate counter receipt snapping.
- **Compact UI Standards**: Clean 32px touch targets, sticky horizontal table scrolling with frozen primary columns, and full responsive layout down to 360px viewports.

---

## 🏛️ Architecture & Tech Stack

```mermaid
flowchart TD
    subgraph Frontend["Frontend Client (Next.js 16 + Turbopack)"]
        UI["Modern Responsive UI\n(App Router / TypeScript / Design Tokens)"]
        Scanner["Camera Document Scanner\n(MediaDevices API / Canvas Capture)"]
        WSClient["WebSocket Live Client\n(Realtime State Synchronization)"]
    end

    subgraph Backend["Backend API (FastAPI + Python 3.13)"]
        API["REST Endpoints (/api/v1)\n(Uvicorn ASGI)"]
        WSServer["WebSocket Hub (/ws/{id})\n(Event Broadcasting)"]
        OCR["Document Parser Pipeline\n(Document AI + Safe Fallback Engine)"]
        DecisionEngine["Decision & Replenishment Engine\n(MOQ, Formulas & Cash Budget)"]
    end

    subgraph Persistence["Storage & Data Layer"]
        DB[("Database\n(SQLite / PostgreSQL via SQLAlchemy 2.0)")]
        DiskStorage[("Encrypted Local Document Vault\n(Invoices / Images / Receipts)")]
    end

    UI --> API
    Scanner --> API
    WSClient <--> WSServer
    API --> OCR
    API --> DecisionEngine
    API --> DB
    API --> DiskStorage
    WSServer --> DB
```

### Technology Highlights
- **Frontend**: Next.js 16 (App Router), React 19, TypeScript, Lucide Icons, Custom Design Tokens (`design.css`).
- **Backend**: FastAPI, SQLAlchemy 2.0 ORM, Pydantic v2, Argon2 Password Hashing, Uvicorn ASGI Server.
- **Real-Time Communication**: Bi-directional WebSockets (`/api/v1/ws/{business_id}`) with automatic reconnection.
- **Document Processing**: Google Document AI Invoice Parser support with intelligent offline fallback parser for local environments.
- **Security & Privacy**: Zero-cloud dependency requirement, strict CSRF token validation, Same-Origin headers, session cookies, and local database isolation.

---

## 🔑 Default Demo Credentials

The platform includes a pre-seeded, realistic retail grocery store dataset (*"My Retail Store"* / *"Asha Daily Mart"*):

| Field | Value |
| :--- | :--- |
| **Login URL** | `http://localhost:3001/login` |
| **Email Address** | `owner@vyaya.local` |
| **Password** | `password123` |
| **Workspace Mode** | Pre-configured with sample inventory, suppliers, sales history, and price benchmarks |
| **Clean Slate Reset** | Available at any time via the top header banner (`Reset to Clean Slate`) |

---

## 💻 Quick Start Guide

### Prerequisites
- **Python**: 3.12 or 3.13 installed
- **Node.js**: 20.x or higher installed (`npm` 10+)
- **Git**

---

### Native Local Setup (Recommended for Development)

#### 1. Clone the Repository
```bash
git clone https://github.com/pavankarthikeyaatchyuta-lab/ProcuraX.git
cd ProcuraX
```

#### 2. Backend Setup (FastAPI)
```powershell
# Create and activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -r backend/requirements.txt

# Initialize database and seed demo data
Set-Location backend
python -m app.cli init
python -m app.cli seed

# Start the FastAPI backend server
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
> The FastAPI backend will be live at: **`http://127.0.0.1:8000`** (Interactive Swagger docs: `http://127.0.0.1:8000/docs`).

#### 3. Frontend Setup (Next.js)
Open a new terminal window:
```powershell
Set-Location frontend

# Install Node dependencies
npm install

# Start Next.js development server on port 3001
npm run dev -- -p 3001
```
> The ProcuraX web application will be live at: **`http://localhost:3001`**.

---

### Docker Compose Setup

If you prefer containerized deployment:

```powershell
# Build and run containers in detached mode
docker compose up --build -d

# Check running services
docker compose ps

# View backend logs
docker compose logs -f api
```

Access the containerized web UI at `http://localhost:3000`.

---

## 📂 Project Directory Structure

```text
ProcuraX/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app definition & primary routing
│   │   ├── models.py            # SQLAlchemy 2.0 ORM database models
│   │   ├── db.py                # Database engine, SessionLocal & helpers
│   │   ├── security.py          # Argon2 authentication, sessions & CSRF
│   │   ├── integrations.py      # Document OCR parser, ClamAV & external integrations
│   │   ├── operations.py        # Sales, stock movements, and ledger operations
│   │   ├── operations_api.py    # POS sales, unmet demand & decision engine routes
│   │   ├── cli.py               # Database migrations, seeding & administration
│   │   ├── branch_scope.py      # Multi-branch data isolation listeners
│   │   ├── metrics.py           # Procurement analytics & savings computations
│   │   ├── realtime.py          # WebSocket connection manager & broadcaster
│   │   └── schemas.py           # Pydantic validation schemas
│   ├── tests/                   # Backend pytest test suite
│   ├── procurement.db           # SQLite database file (local zero-config)
│   └── requirements.txt         # Python dependencies
│
├── frontend/
│   ├── app/
│   │   ├── layout.tsx           # Global HTML layout & font provisioning
│   │   ├── design.css           # Design tokens, responsive grids & UI styling
│   │   ├── login/               # Authentication page & demo credentials
│   │   ├── overview/            # Executive KPI dashboard & priorities
│   │   ├── purchasing/          # Invoices dropzone, review workspace & planner
│   │   ├── inventory/           # Stock counts, movement ledger & product catalog
│   │   └── intelligence/        # Profit leak detector & unmet demand register
│   ├── components/
│   │   ├── shell.tsx            # Desktop sidebar & mobile navigation shell
│   │   ├── quick-actions.tsx    # Counter sales & demand logging modal
│   │   ├── invoices.tsx         # Supplier invoice list & camera dropzone
│   │   ├── invoice-tools.tsx    # Document review, suggestion chips & reconciliation
│   │   ├── inventory.tsx        # Stock ledger & product catalog components
│   │   ├── overview.tsx         # Executive dashboard widgets & trend charts
│   │   ├── procurement.tsx      # Smart replenishment planner & budget engine
│   │   ├── ui.tsx               # Reusable UI controls (DataTable, Panel, Form)
│   │   └── workspace.tsx        # React context, auth profile & API client
│   ├── next.config.ts           # Turbopack config, API proxies & security headers
│   └── package.json             # Frontend dependencies & scripts
│
├── docs/                        # Specifications, verification reports & manuals
└── README.md                    # Project documentation
```

---

## 🧪 Testing & Verification

### Run Frontend Typecheck
```powershell
Set-Location frontend
npm run typecheck
```

### Run Backend Unit Tests
```powershell
Set-Location backend
..\.venv\Scripts\python -m pytest tests -q
```

### Run End-to-End Browser Tests
```powershell
Set-Location frontend
npm run test:e2e
```

---

## 🔒 Security & Privacy Principles

1. **Local-First Isolation**: Business records, invoice scans, and financial transactions are stored locally on the host database. Zero data is shared with public third-party LLMs.
2. **Deterministic Ledger**: Stock movements cannot be deleted or forged; historical audits maintain full traceability with user identity and timestamp stamps.
3. **Session & CSRF Protection**: Every mutating HTTP request (`POST`, `PUT`, `DELETE`) is guarded by cryptographically secure CSRF tokens and HttpOnly session cookies.
4. **Document Access Control**: Uploaded bills and receipts are bound to verified business session access tokens and cannot be retrieved across unauthorized workspaces.

---

## 📄 License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for complete details.

---

<div align="center">
<sub>Crafted with precision for retail MSMEs. ProcuraX Platform © 2026.</sub>
</div>
