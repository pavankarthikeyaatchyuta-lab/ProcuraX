# ProcuraX — AI Procurement & Retail Intelligence Platform

[![Build Status](https://img.shields.io/badge/build-passing-brightgreen.svg)]()
[![Tests](https://img.shields.io/badge/pytest-40%2F40%20passed-success.svg)]()
[![Frontend](https://img.shields.io/badge/frontend-Next.js%2016%20%7C%20React%2019-blue.svg)]()
[![Backend](https://img.shields.io/badge/backend-FastAPI%20%7C%20Python%203.13-teal.svg)]()
[![License](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)

> **Autonomous procurement intelligence, handwritten & printed bill processing, double-entry stock auditing, and supplier profit leak detection built specifically for retail supermarkets, Kirana stores, and MSMEs.**

---

## 📌 Table of Contents
1. [⚡ Quick Start (2-Minute Setup)](#-quick-start-2-minute-setup)
2. [🔑 Demo Login Credentials](#-demo-login-credentials)
3. [💡 Why ProcuraX? (The Problem We Solve)](#-why-procurax-the-problem-we-solve)
4. [🔄 End-to-End System Architecture](#-end-to-end-system-architecture)
5. [🌟 Key Features & Capabilities](#-key-features--capabilities)
   - [1. Printed & Handwritten Bill Ingestion](#1-printed--handwritten-bill-ingestion)
   - [2. Side-by-Side Verification & Reconciliation Workspace](#2-side-by-side-verification--reconciliation-workspace)
   - [3. Formula-Driven Smart Replenishment Engine](#3-formula-driven-smart-replenishment-engine)
   - [4. Profit Leak & Price Gouge Detection](#4-profit-leak--price-gouge-detection)
   - [5. Audited Double-Entry Stock Ledger](#5-audited-double-entry-stock-ledger)
   - [6. Fast POS Counter & Customer Demand Register](#6-fast-pos-counter--customer-demand-register)
   - [7. Grounded Multi-Lingual AI Assistant](#7-grounded-multi-lingual-ai-assistant)
   - [8. Realtime Multi-Device WebSocket Sync](#8-realtime-multi-device-websocket-sync)
6. [🛠️ Technology Stack](#-technology-stack)
7. [📁 Repository Directory Map](#-repository-directory-map)
8. [🧪 Automated Testing & Health Verification](#-automated-testing--health-verification)
9. [❓ Frequently Asked Questions (FAQ)](#-frequently-asked-questions-faq)
10. [📄 License](#-license)

---

## ⚡ Quick Start (2-Minute Setup)

### Prerequisites
- **Python 3.11+** installed (`python --version`)
- **Node.js 18+** & **npm** installed (`node -v`)
- **Git**

---

### Step 1: Start Backend API (Terminal 1)

```powershell
# In project root:
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

# Initialize database & seed realistic retail sample store:
Set-Location backend
python -m app.cli init
python -m app.cli seed

# Launch FastAPI server with auto-reload:
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- **Backend URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Health Check Endpoint:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

### Step 2: Start Next.js Frontend (Terminal 2)

```powershell
# In project root:
Set-Location frontend
npm install
npm run dev -- -p 3001
```
- **Application URL:** [http://localhost:3001](http://localhost:3001)

---

## 🔑 Demo Login Credentials

Navigate to [http://localhost:3001/login](http://localhost:3001/login):

| Field | Value | Notes |
| :--- | :--- | :--- |
| **Email** | `owner@procurax.local` | Pre-configured Store Owner |
| **Password** | `procurax123` | Demo password |
| **Pre-loaded Store** | *Balaji Kirana & General Store* | 50+ retail SKUs, sales records, vendor quotes, and inventory |

> *Tip: You can reset to a pristine demo state at any time using the **Reset to Clean Slate** button in the top navigation banner.*

---

## 💡 Why ProcuraX? (The Problem We Solve)

Independent supermarket and grocery store owners process dozens of paper invoices weekly from different distributors. In practice:
- **Handwritten Mandi Slips:** Over 40% of fresh produce, spices, and local staples arrive on handwritten slips (*kaccha* bills) with shorthand item names and no barcodes.
- **Silent Margin Leaks:** Wholesale distributors quietly raise prices by 4–8% on invoices. Store owners unknowingly continue selling at old retail prices, leading to negative margins.
- **Cash Flow Bottlenecks:** Store owners over-order slow-moving inventory while running out of fast-moving essentials.
- **Unmet Customer Requests:** When a shopper asks for an out-of-stock brand, it is quickly forgotten rather than cataloged.

**ProcuraX automates this entire procurement and replenishment loop in a single, unified interface.**

---

## 🔄 End-to-End System Architecture

```mermaid
flowchart TD
    subgraph Ingestion["1. Document Ingestion"]
        A1["Camera Capture\n(Mobile / Tablet / Webcam)"] --> Ingest["Upload Pipeline\n(PDF, JPG, PNG, JSON)"]
        A2["Printed Invoices\n(Wholesalers & Distributors)"] --> Ingest
        A3["Handwritten Bills\n(Kaccha Mandi Slips)"] --> Ingest
    end

    subgraph Extraction["2. AI OCR & Line Extraction"]
        Ingest --> OCR["OCR & Document AI Engine\n(Items, Batches, Rates, Quantities, Taxes)"]
    end

    subgraph Verification["3. Review & Reconciliation"]
        OCR --> Workspace["Side-by-Side Review Workspace"]
        Workspace --> Suggest["Smart SKU Catalog Matching (Confidence %)"]
        Workspace --> MathCheck["Arithmetic Cross-Check\n(Calculated vs Invoice Total)"]
    end

    subgraph CoreEngine["4. Stock Ledger & Analytics"]
        MathCheck --> Ledger["Double-Entry Stock Ledger\n(Audited On-Hand Balance)"]
        Ledger --> Replenish["Smart Replenishment Engine\n(Sales Velocity + Lead Times + Budget)"]
        Ledger --> ProfitLeak["Profit Leak Detector\n(Wholesale Hikes vs Retail Margins)"]
    end

    subgraph Output["5. Operations & Assistant"]
        Replenish --> PO["Automated Purchase Orders"]
        ProfitLeak --> Alert["Price Gouge Alerts & Negotiation Points"]
        CoreEngine --> Chat["Grounded Multilingual AI Assistant\n(English, Telugu, Hindi)"]
    end
```

---

## 🌟 Key Features & Capabilities

### 1. Printed & Handwritten Bill Ingestion
- **Camera Scan Mode:** Snap photos of paper receipts directly from your smartphone or tablet browser without needing a native mobile app.
- **Full File Type Support:** Ingest PDF distributor invoices, JPG/PNG mobile photos, and standard GST e-invoice JSON files (up to 10 MB per document).
- **Handwritten Slip Recognition:** Specialized line parsing handles cursive and abbreviated *kaccha* slips from local agricultural markets (*mandis*).
- **Malware & Integrity Scan:** Every uploaded file is scanned for security and processed in isolated temporary workspaces.

### 2. Side-by-Side Verification & Reconciliation Workspace
- **True Split-Screen Review:** Inspect the original document on the left alongside editable line items on the right.
- **Interactive SKU Matching Chips:** When an extracted vendor item differs from your catalog name (e.g. *"Tata Salt 1kg"* vs *"Tata Salt Iodized 1000g"*), the engine displays one-click matching chips with confidence percentages.
- **Live Arithmetic Cross-Check:** Instantly compares:
  $$\sum (\text{Rate} \times \text{Quantity} + \text{GST}) \quad \text{vs.} \quad \text{Invoice Header Total}$$
  Flags any discrepancies in red to prevent distributor billing overcharges.

### 3. Formula-Driven Smart Replenishment Engine
- **Accurate Mathematical Reordering:**
  $$Q = \max\Big(0, d \cdot (L + R) + S - I - P\Big)$$
  Where:
  - $d$ = Daily sales velocity (units/day)
  - $L$ = Supplier lead time (days)
  - $R$ = Review interval cycle (days)
  - $S$ = Safety stock buffer
  - $I$ = Current stock on hand
  - $P$ = Open purchase orders in transit
- **Supplier Pack & MOQ Rounding:** Automatically rounds order suggestions up to full case packs (e.g. 12, 24 units) and respects distributor Minimum Order Quantities.
- **Budget Allocator:** Allocate your available capital (e.g. ₹50,000) to maximize stock coverage and prevent top-revenue stockouts.

### 4. Profit Leak & Price Gouge Detection
- **Wholesale Price Spike Alerts:** Automatically compares new purchase rates against historical averages; flags increases >5%.
- **Negative Margin Alarms:** Alerts immediately when a distributor's price hike causes retail gross profit margin to drop below zero.
- **Rupee Impact Estimation:** Calculates monthly profit erosion if retail selling prices are not revised.
- **Distributor Negotiation Points:** Generates factual negotiation statements citing dates, batch numbers, and historical price points.

### 5. Audited Double-Entry Stock Ledger
- **Append-Only Immutability:** Stock movements are recorded with tamper-proof timestamps, reference types (`PURCHASE`, `SALE`, `ADJUSTMENT`, `RETURN`), and user tracking.
- **Reversal & Replacement:** Human counting errors are corrected through offsetting reversal entries, preserving full audit history.
- **Packaging Unit Conversion:** Converts wholesale bulk sacks (e.g., 25 kg basmati rice) into individual retail consumer units (1 kg bags) automatically upon invoice approval.

### 6. Fast POS Counter & Customer Demand Register
- **Quick Counter Sale Entry:** Log sales in 2 clicks with instant stock decrement and live profit margin display.
- **Shopper Demand Logger:** Track customer requests for products you do not currently stock.
- **Opportunity Scoring:** AI calculates demand scores based on request frequency, category margins, and estimated turnover to recommend trial order quantities.

### 7. Grounded Multi-Lingual AI Assistant
- **Zero Hallucination Guarantee:** Answers are strictly grounded in your store's live database records. If data does not exist, the assistant says so plainly.
- **Multilingual Query Support:** Ask questions fluently in:
  - **English:** *"Which items are selling below cost?"*
  - **తెలుగు (Telugu):** *"ఈ వారం ఏ వస్తువులు ఎక్కువ అమ్ముడయ్యాయి?"*
  - **हिन्दी (Hindi):** *"किस सप्लायर ने इस महीने रेट बढ़ाया है?"*
- **Evidence Drawer:** Every AI answer includes clickable database citations displaying the exact rows and tables referenced.

### 8. Realtime Multi-Device WebSocket Sync
- **Instant Synchronization:** Counter sales entered on a cashier's phone immediately update stock levels and dashboards on backoffice laptops.
- **Live Connection Badge:** Displays green pulse status for active WebSocket sessions with automatic reconnect logic.

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend Framework** | **Next.js 16** (App Router) | Server-rendered pages with Turbopack for sub-second hot reload |
| **UI & Styling** | **Tailwind CSS + React 19** | Responsive, mobile-first design tokens with compact 32px touch targets |
| **Iconography** | **Lucide React** | Clean, accessible SVG iconography |
| **Backend API** | **FastAPI (Python 3.13)** | High-throughput asynchronous REST API with automatic OpenAPI generation |
| **Database ORM** | **SQLAlchemy 2.0 + SQLite** | Strict schema validation, typed models, and transaction management |
| **Realtime Sync** | **WebSockets (`/api/v1/ws/{id}`)** | Real-time bi-directional messaging between cashier and management |
| **Security & Auth** | **Argon2id + HTTP-Only Cookies** | Secure password hashing, CSRF tokens, and tenant isolation |
| **OCR Pipeline** | **Document AI + Local Parser** | High-accuracy document parsing with offline fallback for local environments |

---

## 📁 Repository Directory Map

```text
CSP Project/
├── backend/
│   ├── app/
│   │   ├── main.py              # Application entrypoint & REST API endpoints
│   │   ├── models.py            # SQLAlchemy database tables & relational schemas
│   │   ├── operations.py        # Core ledger transactions & inventory math
│   │   ├── operations_api.py    # POS sales, customer demand & decision endpoints
│   │   ├── integrations.py      # OCR parsing, invoice line extraction & ClamAV
│   │   ├── security.py          # Argon2 authentication, session tokens & CSRF
│   │   ├── realtime.py          # WebSocket connection pool & pub/sub broadcaster
│   │   └── cli.py               # Database management (init, drop, seed commands)
│   ├── tests/                   # 40 comprehensive unit & integration tests
│   ├── procurement.db           # Local SQLite database (auto-generated)
│   └── requirements.txt         # Pinned backend dependencies
│
├── frontend/
│   ├── app/
│   │   ├── layout.tsx           # Global HTML shell, fonts & responsive providers
│   │   ├── design.css           # ProcuraX design system, theme tokens & typography
│   │   ├── login/               # Secure sign-in page with demo credentials
│   │   ├── overview/            # High-level retail KPI command center
│   │   ├── purchasing/          # Invoices dropzone, review workspace & planner
│   │   ├── inventory/           # Stock ledger, catalog & adjustment manager
│   │   └── intelligence/        # Profit leak engine & unmet demand register
│   ├── components/
│   │   ├── shell.tsx            # Desktop sidebar & mobile bottom navigation dock
│   │   ├── quick-actions.tsx    # POS counter sale & customer request modal
│   │   ├── invoices.tsx         # Invoice table, camera trigger & file dropzone
│   │   ├── invoice-tools.tsx    # Split-screen review workspace & line reconciliation
│   │   ├── procurement.tsx      # Smart replenishment calculator & budget optimizer
│   │   └── workspace.tsx        # Store context provider & WebSocket state sync
│   ├── next.config.ts           # Next.js build configuration & security headers
│   └── package.json             # Pinned frontend dependencies & scripts
│
└── README.md                    # Project documentation
```

---

## 🧪 Automated Testing & Health Verification

All backend and frontend systems include automated test suites. Run checks locally with the following commands:

### 1. Backend Test Suite (Pytest)
```powershell
Set-Location backend
..\.venv\Scripts\python -m pytest tests -q
```
*Output: **40 passed** in ~20 seconds.*

### 2. Frontend TypeScript Typecheck
```powershell
Set-Location frontend
npm run typecheck
```
*Output: **0 errors**, strict type safety verified.*

### 3. API & Web Endpoint Health Check
```powershell
# In PowerShell:
(Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing).StatusCode
# 200 OK

(Invoke-WebRequest -Uri 'http://localhost:3001/login' -UseBasicParsing).StatusCode
# 200 OK
```

---

## ❓ Frequently Asked Questions (FAQ)

<details>
<summary><strong>Can I use my mobile phone to scan invoices?</strong></summary>

**Yes.** Connect your phone to the same Wi-Fi network as your computer, find your computer's local IP address (e.g. `192.168.1.15`), and open `http://192.168.1.15:3001` in your mobile browser. Tap the central **Camera Scan** button in the bottom dock to snap physical bills directly.
</details>

<details>
<summary><strong>Does ProcuraX support handwritten bills from local mandis?</strong></summary>

**Yes.** ProcuraX's ingestion pipeline is specifically built to parse both formatted distributor GST invoices and informal handwritten *kaccha* receipts. Line items are extracted into the Review Workspace where you can quickly confirm quantities and prices before posting to inventory.
</details>

<details>
<summary><strong>Is my store's pricing data kept private and secure?</strong></summary>

**Yes.** All inventory quantities, supplier purchase rates, customer requests, and financial metrics are stored strictly in your local database. The AI assistant answers queries using direct, verified SQL queries against your local machine without sending your data to external public models.
</details>

<details>
<summary><strong>How do I wipe the database and start fresh with my own store?</strong></summary>

Run the following command in your terminal:
```powershell
Set-Location backend
python -m app.cli init --drop
```
This drops all existing tables and re-initializes an empty, clean database ready for your business.
</details>

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
