# Verification Notes

## Automated checks

- **Backend tests (`pytest`):** All 41 tests in `backend/tests/` pass, covering tenant and role isolation, CSRF checks, session-bound MFA, double-entry inventory movements, pack/MOQ/budget/cover calculations, duplicate invoice detection, offline OCR + dynamic new-product/supplier invoice verification, goods receipt and payables reconciliation, atomic CSV/XLSX imports, malicious upload rejection, sparse forecasting without future-data leakage, Zoho OAuth refresh/pagination mocks, and clean-slate resets (`POST /api/v1/businesses/{id}/reset-data`).
- **Frontend checks:** `npm run typecheck` (`tsc --noEmit`) passes with zero TypeScript errors, and the Next.js production build configuration supports standalone Linux deployment.
- **End-to-end Playwright suite:** `frontend/tests/operations.spec.ts` exercises login, purchase order approval and receiving, GST e-invoice JSON verification, payables payment posting, RFQ quoting and awarding, branch creation and inter-branch stock transfers, plus horizontal-overflow and console-error checks across routes.

## UI and responsive review

Desktop (1280x720) and mobile (390x844) views were checked with Playwright and local browser runs for navigation layout, table overflow scrolling, monetary formatting, modal Escape/backdrop dismissal, empty-state rendering after data resets, and live WebSocket updates. Reference captures are kept under `docs/screenshots/`.

## Backup and restore rehearsal

`scripts/backup.ps1` quiesces application writer services before creating a database dump and document archive, then restarts the previously running containers. Restore verification confirmed matching record counts (1 business, 8 products, 8 documents, 8 baskets, 48 audit events) and SHA-256 integrity for all restored document files in an isolated database without touching primary data.

## External integration boundaries

- Zoho Books and Google Document AI API credentials are optional and remain unconfigured in local development; provider integration tests validate retry, pagination, and uncertain-write reconciliation logic using mock HTTP transports.
- Known Zoho connector boundaries (alternate unit groups, invoice-level landed charges, freight-bearing PO writeback, and credit-note API gaps) are documented in `docs/COVERAGE.md` and `README.md`.
- Local HTTP defaults are intended for development; internet-facing deployments require HTTPS and `COOKIE_SECURE=true`.
