# ProcuraX — AI Procurement Intelligence Platform

> **AI-powered procurement, inventory intelligence, and price leak protection for retail stores and MSMEs.**

---

## ⚡ Quick Start (Run in 2 Minutes)

### 1. Start Backend (Terminal 1)
```powershell
# Open terminal in project root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt

# Initialize & start server
Set-Location backend
python -m app.cli init
python -m app.cli seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
> **Backend URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000) · **API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

### 2. Start Frontend (Terminal 2)
```powershell
# Open a second terminal in project root
Set-Location frontend
npm install
npm run dev -- -p 3001
```
> **Application URL:** [http://localhost:3001](http://localhost:3001)

---

### 🔑 Demo Login Credentials

Once the frontend is running, open [http://localhost:3001/login](http://localhost:3001/login):

| Field | Value |
| :--- | :--- |
| **Email** | `owner@vyaya.local` |
| **Password** | `password123` |
| **Sample Store** | Pre-loaded with retail products, sales history, supplier quotes & inventory |

---

## 💡 What is ProcuraX?

Running a retail store or supermarket involves hundreds of supplier bills, constantly fluctuating purchase prices, stockouts on popular items, and guesswork reordering.

**ProcuraX** solves this with an all-in-one AI platform:
1. **Snap or Upload Bills** ➔ Automatically extract line items, prices, quantities, and GST.
2. **Detect Profit Leaks** ➔ Spot hidden supplier price hikes and items selling below cost.
3. **Smart Purchasing** ➔ Automatically calculate exact reorder quantities based on sales velocity and budget.
4. **Capture Shopper Demand** ➔ Log customer requests for out-of-stock items and score new product opportunities.
5. **Ask Your Data** ➔ Chat with your store records in English, Telugu, or Hindi (zero hallucinations).

---

## 🔄 How It Works (End-to-End Workflow)

```mermaid
flowchart LR
    A["1. Snap or Upload Bill\n(Camera / PDF / JPG / JSON)"] --> B["2. AI Line-Item Extraction\n(Items, Quantities & GST)"]
    B --> C["3. Review & Reconcile\n(Verify Totals & Map SKUs)"]
    C --> D["4. Update Stock Ledger\n(Double-Entry Audited)"]
    D --> E["5. Smart Replenishment\n(Budget-Aware PO Generation)"]
    E --> F["6. Profit Leak Alerts\n(Supplier Price Hike Alerts)"]
```

---

## 📱 Key Features & Modules

### 1. Supplier Invoice Processing
- **Drag & Drop Upload:** Accepts PDF, JPG, PNG, and GST e-invoice JSON files (up to 10 MB).
- **Built-in Camera Scanner:** Snap physical paper bills directly from mobile phones or tablet cameras.
- **Side-by-Side Verification:** View the original invoice image alongside extracted line items.
- **One-Click Product Mapping:** AI suggests matching catalog products with confidence percentages.
- **Math Check:** Automatically compares calculated line totals (rates × qty + GST) against stated bill totals.

### 2. Smart Replenishment & Decision Engine
- **Formula-Driven Reordering:**
  $$\text{Reorder Qty } Q = \max\Big(0, d \cdot (L + R) + S - I - P\Big)$$
  *(Calculated from daily sales velocity $d$, lead time $L$, review days $R$, safety stock $S$, on-hand inventory $I$, and pending orders $P$)*
- **Supplier Pack & MOQ Rounding:** Rounds up to full case packs and supplier Minimum Order Quantities.
- **Budget Prioritizer:** Distributes your working capital (e.g. ₹50,000) to top-priority stockout risks.
- **Negotiation Talking Points:** Generates factual cost comparisons to negotiate discounts with distributors.

### 3. Profit Leak Detector
- **Supplier Price Surge Alerts:** Highlights products where distributor costs increased without warning.
- **Negative Margin Warning:** Flags products where purchase price now exceeds current retail price.
- **Monthly Rupee Impact:** Shows exact estimated rupee loss if prices are not adjusted.

### 4. Transaction-Safe Stock Ledger
- **Audit-Proof Movements:** Purchases increment stock, POS sales decrement stock, and manual counts record auditable variances.
- **Reversal & Replacement:** Mistakes are corrected by appending reversal entries, never by silently rewriting history.
- **Unit Conversions:** Converts bulk packaging (e.g. 50 kg sack, 12-pack carton) into individual store sale units.

### 5. Local Market Demand Intelligence
- **Shopper Request Register:** Quickly log customer requests for unstocked brands or sizes at the counter.
- **Opportunity Score:** Evaluates demand frequency, category margin, and stocking risk to recommend trial orders.
- **Seasonal Alerts:** Highlights festival demand surges and weather trends in your region.

### 6. Grounded AI Assistant (Multi-Lingual)
- **Strictly Grounded:** Answers questions strictly using verified database records—never makes up data.
- **Multi-Lingual:** Ask questions in **English**, **తెలుగు (Telugu)**, or **हिन्दी (Hindi)**.
- **Evidence Drawer:** Every answer includes clickable database citations showing the exact records used.

### 7. Mobile-Optimized Interface
- **Touch-First Design:** Compact 32px touch targets and full screen adaptation for smartphones.
- **Bottom Navigation Dock:** Instant navigation between Overview, Planner, Camera Scan, and Inventory.
- **Zero Horizontal Scrolling:** Tables fit cleanly on small viewports with frozen primary columns.

---

## 🛠️ Tech Stack & Architecture

| Layer | Technologies | Details |
| :--- | :--- | :--- |
| **Frontend** | **Next.js 16 (Turbopack)**, React 19, TypeScript | App Router, Tailwind CSS, Lucide Icons, Custom Design Tokens |
| **Backend** | **FastAPI**, Python 3.13, Uvicorn | High-performance asynchronous REST API |
| **Database** | **SQLite** (Dev) / **PostgreSQL** (Prod) | SQLAlchemy 2.0 ORM with strict migration tracking |
| **Realtime** | **WebSockets** (`/api/v1/ws/{id}`) | Bi-directional state sync with live connection indicator |
| **Security** | **Argon2**, CSRF Protection, HttpOnly Cookies | Role-based permissions and isolated tenant data |
| **OCR Pipeline**| Document AI + Local Fallback Parser | Offline-safe fallback parsing for development environments |

---

## 📁 Project Structure

```text
CSP Project/
├── backend/
│   ├── app/
│   │   ├── main.py              # API routes & server initialization
│   │   ├── models.py            # Database tables & schemas (SQLAlchemy)
│   │   ├── operations.py        # Sales, stock movements & inventory ledger
│   │   ├── operations_api.py    # Quick POS, demand register & decision engine
│   │   ├── integrations.py      # Invoice OCR parser & document processors
│   │   ├── security.py          # Authentication, password hashing & CSRF
│   │   ├── realtime.py          # WebSocket live event manager
│   │   └── cli.py               # Database init, migrations & demo seed
│   ├── procurement.db           # SQLite database
│   └── requirements.txt         # Python dependencies
│
├── frontend/
│   ├── app/
│   │   ├── layout.tsx           # Global shell & responsive layout
│   │   ├── design.css           # Design tokens, responsive grids & UI themes
│   │   ├── login/               # Sign-in page with demo credentials
│   │   ├── overview/            # Executive KPI dashboard
│   │   ├── purchasing/          # Invoices dropzone, review workspace & planner
│   │   ├── inventory/           # Stock ledger & product catalog
│   │   └── intelligence/        # Profit leaks & unmet customer demand
│   ├── components/
│   │   ├── shell.tsx            # Navigation sidebar & mobile dock
│   │   ├── quick-actions.tsx    # POS counter sale & customer request modal
│   │   ├── invoices.tsx         # Supplier invoice list & camera scanner
│   │   ├── invoice-tools.tsx    # Document review & math reconciliation
│   │   ├── procurement.tsx      # Replenishment planner & budget engine
│   │   └── workspace.tsx        # Global store context & API client
│   └── next.config.ts           # Next.js config & security headers
│
└── README.md                    # Project documentation
```

---

## 🧪 Testing & Verification

Run verification checks with standard commands:

```powershell
# Frontend TypeScript check
Set-Location frontend
npm run typecheck

# Backend unit test suite
Set-Location backend
..\.venv\Scripts\python -m pytest tests -q

# End-to-end browser tests
Set-Location frontend
npm run test:e2e
```

---

## ❓ Frequently Asked Questions (FAQ)

<details>
<summary><strong>How do I reset to clean slate / wipe demo data?</strong></summary>

Inside the app, click the **Reset to Clean Slate** button in the top banner, or run:
```powershell
Set-Location backend
python -m app.cli init --drop
python -m app.cli seed
```
</details>

<details>
<summary><strong>Can I use my mobile phone camera to scan bills?</strong></summary>

Yes! Open `http://<your-computer-ip>:3001` on your mobile phone on the same Wi-Fi network. Tap the central **Camera Scan** button in the bottom dock to snap invoices directly.
</details>

<details>
<summary><strong>Does ProcuraX send my financial records to third-party AI?</strong></summary>

No. All business records, sales, prices, and stock movements are processed and stored locally on your own machine/server. The AI assistant operates strictly on verified SQL records from your local database.
</details>

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
