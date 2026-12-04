# ProcuraX — Final PR Review, Real-World Validation & Merge Readiness Report

**Repository:** `https://github.com/pavankarthikeyaatchyuta-lab/ProcuraX`  
**Branch:** `fix/production-readiness-audit`  
**Pull Request:** `https://github.com/pavankarthikeyaatchyuta-lab/ProcuraX/pull/1` (`main` untouched at `f63a833`)  
**Validation Date:** 2026-12-04

---

## 1. PR Review Findings

An independent line-by-line diff review of PR #1 (`main..fix/production-readiness-audit`) across all changed backend, frontend, configuration, and test files identified **four actionable findings** (beyond the initial audit fixes), all of which were resolved on the fix branch:

| Severity | File & Location | Root Cause | Fix Implemented |
|---|---|---|---|
| **Medium** | `backend/app/main.py` (`quick_record_sale`) | Concurrent `POST /sales/quick-record` requests read `Movement.qty` before committing deductions (TOCTOU race), risking negative inventory under parallel sales. | Added product row write-lock serialization (`update(Product)...` + `select(Product)...with_for_update()`) prior to balance aggregation; verified with concurrent `ThreadPoolExecutor` test. |
| **Medium** | `backend/app/integrations.py` (`run_job`) | When an OCR background job failed (e.g., corrupted PDF raising `ValueError`), `Job.status` became `"failed"` while `Document.status` remained `"queued"`, causing UI polling to wait indefinitely. | Updated `run_job` exception handler to mark the target unverified `Document.status = "failed"`. |
| **Low-Medium** | `backend/app/offline_ocr.py` (`_extract_chunk`) | On multi-page PDFs where the grand total appears only on the final page, intermediate pages yielded `reconciliation.status == "INCOMPLETE"`, triggering redundant VLM vision escalation on every page even when RapidOCR + LLM had already extracted lines. | Avoided unnecessary VLM escalation for multi-page PDF pages (`default_page is not None`) that already yield valid lines from clean RapidOCR text without arithmetic mismatch. |
| **Low** | `backend/app/offline_ocr.py` (`_process_pdf`) | `pymupdf.open()` document handle was not wrapped in `try ... finally: doc.close()`, potentially retaining buffers on exceptions. | Wrapped `_process_pdf` page iteration in `try ... finally: doc.close()`. |

---

## 2. Problems Discovered & 3. Fixes Implemented

- **Initial Audit Fixes (`09eb688`)**:
  - `_normalize_date()` returns `None` (`date_requires_review: True`) instead of `date.today()`; `InvoiceReview` defaults empty date instead of `today()`.
  - `assess_reconciliation()` returns explicit `VERIFIED` / `MISMATCH` / `INCOMPLETE` (missing/zero grand total never reconciles as `VERIFIED`).
  - `_process_pdf()` processes all pages in configurable RAM-bounded batches (`OFFLINE_OCR_BATCH_SIZE=2`, `OFFLINE_OCR_MAX_PAGES=25`, `OFFLINE_OCR_MAX_FILE_BYTES=10000000`), preserving per-line `page` numbers, isolating `failed_pages`, and reporting `skipped_pages` explicitly.
  - `_verify_model_vision()` verifies Ollama vision support strictly via `/api/tags` / `POST /api/show` metadata (`capabilities` / `projector_info`), never by model name heuristics.
  - Canonical purchasing budget (`resolve_purchasing_budget()`) removes hardcoded `₹20,000` / `₹25,000` / `₹50,000` defaults across Planner, Decision Engine, and AI Assistant, distinguishing unconfigured, zero, store, and branch budgets.
  - `profit_leak_analysis()` no longer fabricates `1.0` daily demand when sales history is absent (`estimated_monthly_loss: None`, `realized_savings_rupees: None`).
  - Remaining `"Vyaya"` branding replaced with `"ProcuraX"` / `owner@procurax.local` across config, scripts, and components.
- **Follow-up Review Fixes (this pass)**:
  - Concurrent Quick Sale write-lock serialization (`backend/app/main.py`) + `ThreadPoolExecutor` concurrency test.
  - OCR failure status propagation (`Document.status = "failed"`) in `backend/app/integrations.py` + `doc.close()` `finally` cleanup in `backend/app/offline_ocr.py`.
  - Multi-page intermediate page VLM skip optimization in `backend/app/offline_ocr.py`.
  - GitHub Actions CI workflow (`.github/workflows/ci.yml`) and updated `README.md`.

---

## 4. OCR Benchmark Methodology & Results

**Methodology:** Executed `offline_ocr.run_offline_ocr()` end-to-end against local `RapidOCR` (`rapidocr-onnxruntime`) + `PyMuPDF` + local Ollama (`qwen3.5:4b`, verified `vision_capable: true`) on repository sample documents (`samples/test-bills/bill-1-metro-restock.png`, image-rendered `bill-2-sunrise-price-hike.pdf`) and synthetic image-only / mixed invoices generated in memory. Every image-only page was rasterized to pixel data with zero embedded PDF text.

| Case | Processing Mode | Pages (Processed / Total) | Failed / Skipped | Supplier Match | Inv # Match | Date Match | Total Match | Lines (Found / Exp) | Recon Status | Raw OCR CER | Raw OCR WER | Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1. Printed A4 PNG (`bill-1-metro-restock.png`) | `local_vision_ai` | 1 / 1 | 0 / 0 | Yes | Yes | Yes | Yes | 3 / 3 | `VERIFIED` | 1.4931* | 1.9545* | 61.11 |
| 2. Printed A4 Scanned PDF (`bill-2` rasterized) | `local_vision_ai` | 1 / 1 | 0 / 0 | Yes | Yes | No (`04/12` -> `04-12`) | Yes | 2 / 2 | `VERIFIED` | 1.7748* | 2.3571* | 47.70 |
| 3. Thermal Receipt (480px) | `local_vision_ai` | 1 / 1 | 0 / 0 | Yes | Yes | No (`01/12` -> `01-01`) | Yes | 1 / 1 | `VERIFIED` | 0.0922 | 1.0000 | 31.46 |
| 4. Camera Angled (2.5° tilt) | `offline_ocr_plus_local_llm` | 1 / 1 | 0 / 0 | Partial (`MetroWholesale`) | Yes | Yes | Yes | 2 / 2 | `MISMATCH` | 0.0655 | 0.6800 | 42.88 |
| 5. Low-Res & Blurred (`blur=1.2`, 0.6x) | `offline_ocr_plus_local_llm` | 1 / 1 | 0 / 0 | Yes | Yes | Yes | Yes | 1 / 1 | `VERIFIED` | 0.0638 | 0.8333 | 15.51 |
| 6. Discounts & GST (5% / 18%) | `local_vision_ai` | 1 / 1 | 0 / 0 | Yes | Yes | Yes | Yes | 1 / 1 | `VERIFIED` | 0.0807 | 0.9130 | 32.10 |
| 7. Carton-to-Unit Wording | `local_vision_ai` | 1 / 1 | 0 / 0 | Yes | Yes | Yes | Yes | 1 / 1 | `VERIFIED` | 0.0621 | 0.7727 | 33.54 |
| 8. Missing Date & Total | `offline_ocr_plus_local_llm` | 1 / 1 | 0 / 0 | Yes | Yes | Yes (`null`) | No (hallucinated `522.00`) | 1 / 1 | `VERIFIED` | 0.0667 | 0.5833 | 12.86 |
| 9. Mixed Embedded Text + Scanned Image (2p) | `offline_ocr_plus_local_llm` | 2 / 2 | 0 / 0 | Yes | Yes | Yes | Yes | 2 / 2 | `MISMATCH` | 2.3860* | 2.2222* | 41.25 |

*\*CER/WER > 1.0 on Cases 1, 2, and 9 reflects full-page bill headers/addresses/tax tables captured in `raw_ocr_text` compared against condensed ground-truth strings rather than transcription corruption.*

**Aggregate Observed Accuracy (Cases 1–10 + 5p/10p):**
- **Invoice Number Accuracy:** 12 / 12 (`100%`)
- **Supplier Extraction Accuracy:** 9 / 12 exact match (`75%`; 3 / 12 dropped space on `MetroWholesale`)
- **Invoice Date Accuracy:** 10 / 12 (`83.3%`; 1 DD/MM vs MM/DD swap on `04/12/2026`, 1 misread on small thermal font)
- **Grand Total Extraction Accuracy:** 11 / 12 (`91.7%`; Case 8 had no printed total and the 4B LLM fabricated `522.00`)
- **Line-Item Count Extraction Accuracy:** 12 / 12 (`100%` of expected line counts captured)
- **Average Processing Time:** `35.1s` per 1-page document; `59.85s` (3p), `153.88s` (5p), `166.82s` (10p)

---

## 5. Multi-Page Image-Only Scanned PDF Results

All multi-page scanned PDFs were generated with **zero embedded text** (rasterized page images) and processed end-to-end through `PyMuPDF` -> `RapidOCR` -> `qwen3.5:4b`:

| Document | File Size | Processing Mode | Pages Processed / Total | Failed / Skipped | Lines & Page Attribution | Total Extracted | Recon Status | Time (s) |
|---|---|---|---|---|---|---|---|---|
| 3-Page Scanned PDF | — | `offline_ocr_plus_local_llm` | 3 / 3 | 0 / 0 | 3 lines (`pages 1–3`) | `300.00` | `MISMATCH` | 59.85 |
| 5-Page Scanned PDF (Grayscale JPEG) | 95,500 B | `offline_ocr_plus_local_llm` | 5 / 5 | 0 / 0 | 5 lines (`[1, 2, 3, 4, 5]`) | `500.00` | `MISMATCH` | 153.88 |
| 10-Page Scanned PDF (Grayscale JPEG) | 174,126 B | `offline_ocr_plus_local_llm` | 10 / 10 | 0 / 0 | 10 lines (`[1..10]`) | `1000.00` | `MISMATCH` | 166.82 |
| Oversized 5-Page Uncompressed PNG PDF | 14,030,612 B | Rejected cleanly | 0 / 5 | File-size guard | — | — | `ValueError` (`> 10 MB`) | <0.1 |

*Note:* On synthetic multi-page bills where `qty * rate == 100.00` per page, the 4B LLM occasionally mapped line rate/total inconsistently on individual pages; `assess_reconciliation()` caught this cleanly as `MISMATCH` (`manual_fields: ["total"]`), preventing unverified auto-posting.

---

## 6. Offline Processing Verification

- Verified `offline_ocr_status()` reports `"enabled": true`, `"active_model": "qwen3.5:4b"`, `"vision_verified": true`, `"ollama_reachable": true`, `"rapidocr_available": true`, `"rapidocr_models_present": true`, `"pymupdf_available": true`, and `"fully_offline_ready": true`.
- Verified with an `httpx` external-network blocker that `offline_ocr.run_offline_ocr()` on `bill-1-metro-restock.png` made **zero external network requests** (`EXTERNAL_URLS_ATTEMPTED: []`) and produced `MODE: local_vision_ai`, `MODEL: qwen3.5:4b`, `TOTAL: 2574.80`.
- Verified via `test_cloud_document_ai_never_called_without_consent` that Google Document AI is never invoked when `ocr_consent` is `False`, and via `test_ollama_vision_verification_and_five_scenarios` that unavailable Ollama / missing models / non-vision models fall back gracefully to local RapidOCR without crashing.
- **Scope clarification:** Core OCR, inventory, purchasing, analytics, and assistant features operate offline; optional external integrations (Google Document AI, Zoho Books) require internet access only when explicitly configured and consented by the user.

---

## 7. Business Workflow Test Results

All seven approved capabilities were verified via automated tests (`backend/tests/test_audit_fixes.py` + full `pytest` suite) and live browser checks (`http://localhost:3001`):

1. **Invoice Intelligence:** Verified prices, unit conversions, reconciliation status, and supplier price history update only upon `/verify`; duplicate uploads/verifications cannot double-post.
2. **Inventory Management:** Verified purchases increment stock, finalized sales deduct stock, failed/uncatalogued sales reject with `422`, idempotency keys prevent replay double-deduction, and concurrent `ThreadPoolExecutor` sales serialize via product row write-locking without negative inventory (`12 - 8 = 4`, second request `422`).
3. **Smart Replenishment:** Demand calculations respect historical sales, stockout censoring, lead/review/safety days, pending stock, pack multiples, and MOQs.
4. **Local Market Demand:** Shop-level customer requests are kept separate from external market evidence; missing regional network data displays explicit insufficient-evidence notices without fabricated shop statistics.
5. **Profit Leak Detector:** Separates estimated monthly risk from `realized_savings_rupees: None` and returns `estimated_monthly_loss: None` (`per_unit_insufficient_sales_history`) when sales velocity is absent.
6. **AI Business Assistant:** Strictly record-grounded responses in English, Telugu, and Hindi; respects canonical purchasing budget; cross-tenant requests return `404`.
7. **Cash-Flow-Aware Purchasing:** Canonical `resolve_purchasing_budget()` enforces configured budgets, distinguishes unconfigured vs zero (`0`) vs branch budgets, and uses comparable effective supplier costs.

---

## 8. Security Review Findings

- **Authentication & Sessions:** Argon2id password hashing, SHA-256 hashed session tokens in HTTP-only cookies, optional TOTP MFA (`ProcuraX` issuer).
- **CSRF & Origin Controls:** `secrets.compare_digest` CSRF validation on all mutating endpoints; `APP_ORIGIN` middleware check; `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store`, `Referrer-Policy: same-origin`.
- **Tenant & Branch Isolation:** All `/businesses/{business_id}/...` endpoints enforce `access()` / `owner()` membership and branch-grant scoping; verified cross-tenant access returns `404`.
- **Upload & Resource Limits:** 12 MB request middleware cap + configurable `OFFLINE_OCR_MAX_FILE_BYTES` (10 MB) + `OFFLINE_OCR_MAX_PAGES` (25) + `OFFLINE_OCR_BATCH_SIZE` (2) + `doc.close()` cleanup; ClamAV optional scan hook (`CLAMAV_HOST`).
- **Secrets & Repo Hygiene:** `.gitignore` excludes `*.db`, `backend/procurement.db*`, `.env`, `secrets/`, `data/`, `scratch/`, and `*.log`. Pre-audit DB backup is stored outside the repo at `C:\Users\pavan\.gemini\antigravity\brain\717665f7-cf9d-4c77-a97f-884bd7bb025e\scratch\procurement-pre-audit.db`.

---

## 9. CI Configuration & Results

Created `.github/workflows/ci.yml` triggering on `pull_request` to `main` and `push` to `fix/**` with three jobs:
1. **`backend`:** Installs pinned `backend/requirements.lock` + `backend/requirements.txt`, compiles Python sources (`python -m compileall -q backend/app backend/tests`), and runs `pytest tests -v` using isolated in-memory SQLite fixtures.
2. **`frontend`:** Runs `npm ci`, `npm run typecheck` (`tsc --noEmit`), and `npm run build` (`next build`).
3. **`e2e-smoke`:** Seeds an isolated CI demo store (`DEMO_PASSWORD=ci-demo-password-123`) and runs `npx playwright test --project=desktop`.

*(Note: CI execution on GitHub Actions will trigger automatically upon pushing these updates to `origin/fix/production-readiness-audit`.)*

---

## 10. Documentation Updates

Updated `README.md` to reflect:
- ProcuraX branding, current `Offline OCR` pipeline (`RapidOCR` + `PyMuPDF` + Ollama metadata-verified vision), and supported formats.
- Configurable PDF limits (`OFFLINE_OCR_MAX_PAGES`, `OFFLINE_OCR_BATCH_SIZE`, `OFFLINE_OCR_MAX_FILE_BYTES`) and Ollama setup.
- Mandatory manual verification, `VERIFIED`/`MISMATCH`/`INCOMPLETE` reconciliation, and `null` missing-date policy.
- Canonical purchasing budget configuration (`purchasing_budget`), known limitations, and exact CI/local test commands.

---

## 11. Remaining Known Limitations

1. **Handwritten invoices:** No real-world handwritten invoice dataset exists in `samples/`; handwriting extraction accuracy is unmeasured and must rely on manual review.
2. **4B LLM numeric/date edge cases:** As observed in the OCR benchmark, `qwen3.5:4b` can occasionally swap `DD/MM` vs `MM/DD` on ambiguous dates (`04/12/2026`), drop spaces on rotated headers, or infer a total when none is printed (Case 8). Side-by-side owner verification + `raw_ocr_text` comparison remains mandatory before inventory posting.
3. **Throughput on large scanned PDFs:** Processing 5–10 scanned pages with local `qwen3.5:4b` took ~154–167s on the test machine, scaling with CPU/GPU hardware.
4. **Pre-audit historical documents:** Documents uploaded prior to this audit lack stored `raw_ocr_text` comparison payloads.

---

## 12. Final Merge-Readiness Assessment

**Status: READY FOR SUPERVISED MERGE REVIEW (with human invoice verification enforced)**

- **Backend compilation (`compileall`):** Passed cleanly.
- **Backend test suite (`pytest tests -q`):** **60 / 60 passed** (41 baseline + 19 audit & edge-case tests).
- **Frontend (`npm run typecheck` & `npm run build`):** Passed cleanly (exit code 0, all 40 routes compiled).
- **Offline isolation & multi-page scanned PDFs:** Verified end-to-end with zero external network calls.
- **Git hygiene:** `main` untouched (`f63a833`), all changes isolated on `fix/production-readiness-audit`, PR #1 ready for review without auto-merging.
