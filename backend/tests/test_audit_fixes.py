import io
import json
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

import pymupdf
import pytest

from app import domain, integrations, offline_ocr
from app.db import today
from app.models import Audit, Branch, Business, Document, Line, Movement, Product, Quote, Stock, Supplier, Transaction


def _make_multipage_pdf(num_pages: int, *, image_only: bool = False) -> bytes:
    """Create a synthetic N-page supplier invoice PDF in memory."""
    doc = pymupdf.open()
    for p in range(1, num_pages + 1):
        page = doc.new_page(width=595, height=842)
        lines = []
        if p == 1:
            lines.extend(
                [
                    "TAX INVOICE",
                    "Metro Wholesale Traders",
                    "GSTIN: 27AAACM1234A1Z5",
                    "Invoice No: INV-MP-2026-001",
                    "Invoice Date: 02/12/2026",
                ]
            )
        lines.append(f"Amul Milk Item P{p}   {p}   25.00   {p * 25:.2f}")
        if p == num_pages:
            grand_total = sum(k * 25 for k in range(1, num_pages + 1))
            lines.append(f"Grand Total: {grand_total:.2f}")
        text = "\n".join(lines)
        if image_only:
            tmp = pymupdf.open()
            tp = tmp.new_page(width=595, height=400)
            tp.insert_text((40, 40), text, fontsize=14)
            png = tp.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).tobytes("png")
            tmp.close()
            page.insert_image(pymupdf.Rect(20, 20, 575, 420), stream=png)
        else:
            page.insert_text((40, 50), text, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


# ---------------------------------------------------------------------------
# Phase 1: Date Extraction, Reconciliation States, Multi-Page PDF, Preservation
# ---------------------------------------------------------------------------


def test_normalize_date_returns_none_instead_of_today():
    assert offline_ocr._normalize_date("") is None
    assert offline_ocr._normalize_date("not-a-date") is None
    assert offline_ocr._normalize_date("99/99/2026") is None
    assert offline_ocr._normalize_date(None) is None
    assert offline_ocr._normalize_date("04/12/2026") == "2026-12-04"
    assert offline_ocr._normalize_date("2026-11-30") == "2026-11-30"


def test_reconciliation_states_verified_mismatch_incomplete():
    # Missing total must NEVER return VERIFIED
    missing_total = {
        "date": "2026-12-01",
        "total": None,
        "lines": [{"qty": "10", "rate": "25.00", "discount": "0", "tax_pct": "5", "freight": "0"}],
    }
    res_missing = offline_ocr.assess_reconciliation(missing_total)
    assert res_missing["status"] == "INCOMPLETE"
    assert res_missing["stated_total"] is None
    assert "total" in res_missing["missing_fields"]
    assert offline_ocr._totals_reconcile(missing_total) is False

    # Zero total is also INCOMPLETE, not VERIFIED
    zero_total = {**missing_total, "total": "0.00"}
    assert offline_ocr.assess_reconciliation(zero_total)["status"] == "INCOMPLETE"

    # Matching arithmetic with discount, tax, freight -> VERIFIED (10*25 - 10 = 240; +5% = 252; +8 freight = 260.00)
    exact = {
        "date": "2026-12-01",
        "total": "260.00",
        "lines": [{"qty": "10", "rate": "25.00", "discount": "10.00", "tax_pct": "5", "freight": "8.00"}],
    }
    res_ok = offline_ocr.assess_reconciliation(exact)
    assert res_ok["status"] == "VERIFIED"
    assert res_ok["subtotal"] == "250.00"
    assert res_ok["discount_total"] == "10.00"
    assert res_ok["tax_total"] == "12.00"
    assert res_ok["freight_total"] == "8.00"
    assert res_ok["computed_total"] == "260.00"
    assert offline_ocr._totals_reconcile(exact) is True

    # Mismatch exceeding rounding tolerance -> MISMATCH
    mismatch = {**exact, "total": "285.00"}
    res_bad = offline_ocr.assess_reconciliation(mismatch)
    assert res_bad["status"] == "MISMATCH"
    assert Decimal(res_bad["difference"]) == Decimal("-25.00")


def test_missing_date_and_total_preserved_in_normalized_output():
    raw_text = "Supplier ABC Traders\nInvoice No: ABC-10\n2 Qty Tea @ 50\n"
    normalized = offline_ocr._normalize_extracted(
        {"supplier_name": "ABC Traders", "invoice_no": "ABC-10", "lines": [{"raw_description": "Tea", "qty": "2", "rate": "50"}]},
        "inv.pdf",
        "heuristic-test",
        raw_ocr_text=raw_text,
        processing_mode="offline_ocr_heuristic",
    )
    assert normalized["date"] is None
    assert normalized["date_requires_review"] is True
    assert normalized["total"] is None
    assert normalized["reconciliation"]["status"] == "INCOMPLETE"
    assert normalized["raw_ocr_text"] == raw_text
    assert normalized["requires_manual_review"] is True
    assert "date" in normalized["field_confidence"]
    assert normalized["field_confidence"]["date"]["requires_manual_review"] is True


@pytest.mark.parametrize("page_count", [1, 2, 3, 5, 10])
def test_multipage_pdf_processing_all_pages_and_progress(page_count, monkeypatch):
    monkeypatch.setenv("OFFLINE_OCR_MAX_PAGES", "25")
    monkeypatch.setenv("OFFLINE_OCR_BATCH_SIZE", "2")
    pdf_bytes = _make_multipage_pdf(page_count, image_only=False)
    progress_updates = []

    with patch.object(offline_ocr, "_list_ollama_models", return_value=([], "disabled for unit test")):
        result = offline_ocr.run_offline_ocr(
            pdf_bytes,
            "application/pdf",
            f"bill-{page_count}p.pdf",
            progress_cb=lambda info: progress_updates.append(info),
        )

    assert result is not None
    assert result["page_count"] == page_count
    assert result["processed_pages"] == page_count
    assert result["skipped_pages"] == []
    assert result["failed_pages"] == []
    assert len(result["page_results"]) == page_count
    pages_seen = {line["page"] for line in result["lines"]}
    assert pages_seen == set(range(1, page_count + 1))
    assert progress_updates[-1]["processed_pages"] == page_count


def test_multipage_pdf_enforces_max_pages_and_reports_skipped_and_failed(monkeypatch):
    monkeypatch.setenv("OFFLINE_OCR_MAX_PAGES", "3")
    monkeypatch.setenv("OFFLINE_OCR_BATCH_SIZE", "2")
    pdf_bytes = _make_multipage_pdf(5, image_only=False)

    with patch.object(offline_ocr, "_list_ollama_models", return_value=([], "disabled")):
        limited = offline_ocr.run_offline_ocr(pdf_bytes, "application/pdf", "five-pages.pdf")

    assert limited is not None
    assert limited["page_count"] == 5
    assert limited["processed_pages"] == 3
    assert limited["skipped_pages"] == [4, 5]
    assert limited["truncated_reason"] is not None
    assert "3" in limited["truncated_reason"]

    # Corrupt page 2 independently while pages 1 & 3 succeed
    monkeypatch.setenv("OFFLINE_OCR_MAX_PAGES", "5")
    orig_open = pymupdf.open

    class _WrappedDoc:
        def __init__(self, real):
            self._real = real

        def __len__(self):
            return len(self._real)

        def __getitem__(self, idx):
            if idx == 1:
                raise RuntimeError("corrupt page stream")
            return self._real[idx]

        def close(self):
            self._real.close()

    pdf3 = _make_multipage_pdf(3, image_only=False)
    with patch("pymupdf.open", side_effect=lambda *a, **kw: _WrappedDoc(orig_open(*a, **kw))), \
         patch.object(offline_ocr, "_list_ollama_models", return_value=([], "disabled")):
        partial = offline_ocr.run_offline_ocr(pdf3, "application/pdf", "corrupt-p2.pdf")

    assert partial is not None
    assert [f["page"] for f in partial["failed_pages"]] == [2]
    assert {l["page"] for l in partial["lines"]} == {1, 3}


def test_file_size_limit_enforced(monkeypatch):
    monkeypatch.setenv("OFFLINE_OCR_MAX_FILE_BYTES", "128")
    with pytest.raises(ValueError, match="OFFLINE_OCR_MAX_FILE_BYTES"):
        offline_ocr.run_offline_ocr(b"x" * 200, "image/png", "oversize.png")


# ---------------------------------------------------------------------------
# Phase 3: Ollama Vision Capability Verification & Privacy / Offline Scenarios
# ---------------------------------------------------------------------------


def test_ollama_vision_verification_and_five_scenarios(monkeypatch):
    # Scenario D: Name looks like vision ("llava-fake"), metadata lacks "vision" -> MUST reject
    fake_models = [{"name": "llava-fake:latest", "capabilities": ["completion"]}]
    selected, has_vision, note = offline_ocr._pick_ollama_model(fake_models, require_vision=True)
    assert selected is None
    assert has_vision is False

    # Scenario A: Generic name ("store-extractor:v1") WITH vision capability in metadata -> accepted
    good_models = [
        {"name": "llava-fake:latest", "capabilities": ["completion"]},
        {"name": "store-extractor:v1", "capabilities": ["completion", "vision"]},
    ]
    selected_ok, has_vision_ok, _ = offline_ocr._pick_ollama_model(good_models, require_vision=True)
    assert selected_ok == "store-extractor:v1"
    assert has_vision_ok is True

    # Scenario C: Configured model missing -> reports note and picks fallback verified vision model
    monkeypatch.setenv("OLLAMA_OCR_MODEL", "missing-vlm:latest")
    sel_fallback, hv_fallback, fallback_note = offline_ocr._pick_ollama_model(good_models, require_vision=True)
    assert sel_fallback == "store-extractor:v1"
    assert hv_fallback is True
    assert fallback_note and "not downloaded" in fallback_note

    # Scenario B: Ollama unavailable -> offline_ocr_status exposes unreachable without crashing
    with patch("app.offline_ocr.httpx.get", side_effect=OSError("connection refused")):
        st = offline_ocr.offline_ocr_status()
        assert st["ollama_reachable"] is False
        assert st["vision_verified"] is False
        assert "Ollama unavailable" in (st["status_note"] or "")


def test_cloud_document_ai_never_called_without_consent(setup, tmp_path, monkeypatch):
    import types, sys
    _, factory, ids = setup
    bid = ids["business"]
    monkeypatch.setenv("GOOGLE_DOCUMENT_AI_PROCESSOR", "projects/p/locations/eu/processors/x")
    doc_file = tmp_path / "bill.pdf"
    doc_file.write_bytes(_make_multipage_pdf(1, image_only=False))

    cloud_called = {"count": 0}
    fake_docai = types.ModuleType("documentai_v1")

    class _FakeClient:
        def __init__(self, *a, **kw):
            cloud_called["count"] += 1

    fake_docai.DocumentProcessorServiceClient = _FakeClient
    fake_gcp = types.ModuleType("google")
    fake_gcp_cloud = types.ModuleType("cloud")
    fake_gcp_cloud.documentai_v1 = fake_docai
    fake_gcp.cloud = fake_gcp_cloud

    with factory() as db:
        b = db.get(Business, bid)
        b.settings = {**(b.settings or {}), "ocr_consent": False}
        d = Document(
            business_id=bid,
            name="bill.pdf",
            sha256="sha-no-consent-1",
            mime="application/pdf",
            path=str(doc_file),
            extracted={},
            status="queued",
            versions=[],
        )
        db.add(d)
        db.commit()
        did = d.id

    with patch.dict(
        sys.modules,
        {"google": fake_gcp, "google.cloud": fake_gcp_cloud, "google.cloud.documentai_v1": fake_docai},
    ), patch.object(offline_ocr, "_list_ollama_models", return_value=([], "offline")):
        with factory() as db:
            d = db.get(Document, did)
            integrations.extract_document(db, d)
            db.commit()
            db.refresh(d)
            assert cloud_called["count"] == 0
            assert d.extracted.get("processing_mode") != "cloud_document_ai"
            assert d.status == "review"


# ---------------------------------------------------------------------------
# Phase 2: Canonical Purchasing Budget Consistency & Branch Isolation
# ---------------------------------------------------------------------------


def test_canonical_purchasing_budget_unconfigured_zero_configured_branch(setup):
    client, factory, ids = setup
    bid = ids["business"]

    # Default unconfigured: planner/decision-engine and AI assistant must both report budget_configured=False
    r_dec = client.get(f"/api/v1/businesses/{bid}/decision-engine")
    assert r_dec.status_code == 200
    d0 = r_dec.json()
    assert d0["budget_configured"] is False
    assert d0["budget_amount"] is None
    assert d0["budget_status"] == "unconfigured"

    r_ast = client.post(
        f"/api/v1/businesses/{bid}/assistant/ask",
        json={"query": "What is my suggested order cost and budget?"},
    )
    assert r_ast.status_code == 200
    a0 = r_ast.json()
    assert a0["grounding_status"] == "insufficient_data"
    assert "20,000" not in a0["response"] and "25,000" not in a0["response"]

    # Zero budget configured via Settings -> paused recommendations, distinct from unconfigured
    ov = client.get(f"/api/v1/businesses/{bid}/overview").json()
    ver = ov["business"]["version"]
    put_zero = client.put(
        f"/api/v1/businesses/{bid}/settings",
        json={"version": ver, "purchasing_budget": 0},
    )
    assert put_zero.status_code == 200, put_zero.text

    d_zero = client.get(f"/api/v1/businesses/{bid}/decision-engine").json()
    assert d_zero["budget_configured"] is True
    assert d_zero["budget_status"] == "zero"
    assert d_zero["recommendations"] == []

    # Configured positive budget -> identical across decision engine & assistant
    put_pos = client.put(
        f"/api/v1/businesses/{bid}/settings",
        json={"version": ver + 1, "purchasing_budget": 15000},
    )
    assert put_pos.status_code == 200
    d_pos = client.get(f"/api/v1/businesses/{bid}/decision-engine").json()
    assert d_pos["budget_configured"] is True
    assert Decimal(d_pos["budget_amount"]) == Decimal("15000")
    assert d_pos["budget_source"] == "store"

    a_pos = client.post(
        f"/api/v1/businesses/{bid}/assistant/ask",
        json={"query": "How much budget impact for suggested order?"},
    ).json()
    assert "15,000" in a_pos["response"] or "15000" in a_pos["response"]

    # Branch budget isolation (distinct from single-store budget)
    with factory() as db:
        b1 = Branch(business_id=bid, code="NORTH", name="Branch North", budget=Decimal("9000"))
        b2 = Branch(business_id=bid, code="SOUTH", name="Branch South", budget=Decimal("12000"))
        db.add_all([b1, b2])
        db.commit()
        b1_id, b2_id = b1.id, b2.id

    d_b1 = client.get(f"/api/v1/businesses/{bid}/decision-engine?branch_id={b1_id}").json()
    d_b2 = client.get(f"/api/v1/businesses/{bid}/decision-engine?branch_id={b2_id}").json()
    d_store = client.get(f"/api/v1/businesses/{bid}/decision-engine").json()
    assert d_b1["budget_source"] == "branch"
    assert Decimal(d_b1["budget_amount"]) == Decimal("9000")
    assert d_b2["budget_source"] == "branch"
    assert Decimal(d_b2["budget_amount"]) == Decimal("12000")
    assert d_store["budget_source"] == "store"
    assert Decimal(d_store["budget_amount"]) == Decimal("15000")


# ---------------------------------------------------------------------------
# Phase 4 & 5: Inventory Integrity, Quick-Sale Idempotency, Profit Leak Honesty
# ---------------------------------------------------------------------------


def test_quick_sale_idempotency_and_failure_isolation(setup):
    client, factory, ids = setup
    bid = ids["business"]

    # Opening stock in fixture is 12
    before = client.get(f"/api/v1/businesses/{bid}/inventory").json()
    assert Decimal(before[0]["on_hand"]) == Decimal("12")

    # Unknown / unstocked product must NOT create a ghost 0-stock SKU with negative balance
    unknown = client.post(
        f"/api/v1/businesses/{bid}/sales/quick-record",
        json={"product_name": "Ghost Unstocked Item", "qty": 5, "unit_price": 50, "idempotency_key": "sale-ghost-1"},
    )
    assert unknown.status_code == 422
    assert len(client.get(f"/api/v1/businesses/{bid}/products").json()) == 1

    # Insufficient stock failure (99 > 12) -> 422, stock unchanged
    bad = client.post(
        f"/api/v1/businesses/{bid}/sales/quick-record",
        json={"product_name": "MILK", "qty": 99, "unit_price": 30, "idempotency_key": "sale-fail-1"},
    )
    assert bad.status_code == 422
    after_bad = client.get(f"/api/v1/businesses/{bid}/inventory").json()
    assert Decimal(after_bad[0]["on_hand"]) == Decimal("12")

    # Successful sale with idempotency key -> deducts 4 once
    ok1 = client.post(
        f"/api/v1/businesses/{bid}/sales/quick-record",
        json={"product_name": "MILK", "qty": 4, "unit_price": 30, "idempotency_key": "sale-idem-1"},
    )
    assert ok1.status_code == 201, ok1.text
    tx_id = ok1.json()["transaction_id"]

    # Duplicate retry with same idempotency_key returns existing tx without double-deducting
    ok2 = client.post(
        f"/api/v1/businesses/{bid}/sales/quick-record",
        json={"product_name": "MILK", "qty": 4, "unit_price": 30, "idempotency_key": "sale-idem-1"},
    )
    assert ok2.status_code == 200
    assert ok2.json()["transaction_id"] == tx_id
    assert ok2.json().get("idempotent_replay") is True

    after_ok = client.get(f"/api/v1/businesses/{bid}/inventory").json()
    assert Decimal(after_ok[0]["on_hand"]) == Decimal("8")


def test_profit_leak_never_invents_daily_demand_and_handles_zero_order_scorecard(setup):
    client, factory, ids = setup
    bid = ids["business"]
    pid = ids["product"]
    sid = ids["supplier"]

    with factory() as db:
        # Clear manual_demand on fixture product so ZERO sales/demand history exists
        prod = db.get(Product, pid)
        prod.manual_demand = None
        # Two chronological purchases with price spike (20 -> 35, above sell_price 30), ZERO sales history
        t1 = Transaction(
            business_id=bid,
            source="manual",
            source_key="p-old-key",
            kind="purchase",
            invoice_no="P-OLD",
            date=today() - timedelta(days=5),
            supplier_id=sid,
            total=Decimal("200"),
            active=True,
        )
        t2 = Transaction(
            business_id=bid,
            source="manual",
            source_key="p-new-key",
            kind="purchase",
            invoice_no="P-NEW",
            date=today() - timedelta(days=1),
            supplier_id=sid,
            total=Decimal("350"),
            active=True,
        )
        db.add_all([t1, t2])
        db.flush()
        db.add_all(
            [
                Line(business_id=bid, transaction_id=t1.id, product_id=pid, qty=Decimal("10"), unit_cost=Decimal("20"), cash_unit=Decimal("20")),
                Line(business_id=bid, transaction_id=t2.id, product_id=pid, qty=Decimal("10"), unit_cost=Decimal("35"), cash_unit=Decimal("35")),
            ]
        )
        db.commit()

        sc = domain.scorecards(db, bid)
        assert isinstance(sc, list)

    leaks = client.get(f"/api/v1/businesses/{bid}/profit-leaks").json()
    assert leaks["realized_savings_rupees"] is None
    assert leaks["leaks"], "Expected price spike & below-cost leaks to be flagged"
    for item in leaks["leaks"]:
        assert item["estimated_monthly_loss"] is None
        assert item["impact_basis"] == "per_unit_insufficient_sales_history"


# ---------------------------------------------------------------------------
# Phase 3, 4, 5, 7: Negative OCR Scenarios, Concurrent Sales, Tenant Isolation
# ---------------------------------------------------------------------------


def test_negative_invoice_verification_and_duplicate_block(setup):
    client, factory, ids = setup
    bid = ids["business"]
    pid = ids["product"]
    sid = ids["supplier"]

    # Upload an e-invoice JSON and test negative /verify cases before valid verification
    einvoice_payload = {
        "SellerDtls": {"Gstin": "27AAACM1234A1Z5", "LglNm": "Supplier A"},
        "DocDtls": {"No": "NEG-INV-01", "Dt": "01/12/2026"},
        "ValDtls": {"TotInvVal": 210.00},
        "ItemList": [
            {"PrdDesc": "Milk 500 ml", "Qty": 10, "Unit": "NOS", "UnitPrice": 20.0, "Discount": 0, "GstRt": 5}
        ],
    }
    up = client.post(
        f"/api/v1/businesses/{bid}/documents",
        files={"file": ("neg.json", json.dumps(einvoice_payload).encode("utf-8"), "application/json")},
    )
    assert up.status_code == 201, up.text
    doc_id = up.json()["id"]

    # Duplicate identical document upload is idempotent (does not create a second document or stock entry)
    dup = client.post(
        f"/api/v1/businesses/{bid}/documents",
        files={"file": ("neg.json", json.dumps(einvoice_payload).encode("utf-8"), "application/json")},
    )
    assert dup.status_code in (200, 409)
    assert len(client.get(f"/api/v1/businesses/{bid}/documents").json()) == 1

    # Before verification, stock must remain 12
    assert Decimal(client.get(f"/api/v1/businesses/{bid}/inventory").json()[0]["on_hand"]) == Decimal("12")

    doc = client.get(f"/api/v1/businesses/{bid}/documents/{doc_id}").json()
    ver = doc["version"]

    # 1. Missing date -> 422
    bad_missing_date = {
        "supplier_id": sid,
        "invoice_no": "NEG-INV-01",
        "total": "210.00",
        "version": ver,
        "lines": [{"product_id": pid, "qty": "10", "rate": "20", "tax_pct": "5"}],
    }
    assert client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=bad_missing_date).status_code == 422

    # 2. Future/invalid date -> 422
    bad_future_date = {**bad_missing_date, "date": (today() + timedelta(days=5)).isoformat()}
    assert client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=bad_future_date).status_code == 422

    # 3. Arithmetic mismatch -> 422
    bad_mismatch = {**bad_missing_date, "date": today().isoformat(), "total": "999.00"}
    assert client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=bad_mismatch).status_code == 422

    # 4. Invalid quantity (<= 0) and invalid negative unit price -> 422
    bad_qty = {**bad_missing_date, "date": today().isoformat(), "lines": [{"product_id": pid, "qty": "0", "rate": "20"}]}
    assert client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=bad_qty).status_code == 422
    bad_rate = {**bad_missing_date, "date": today().isoformat(), "lines": [{"product_id": pid, "qty": "10", "rate": "-5"}]}
    assert client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=bad_rate).status_code == 422

    # Stock STILL untouched after all rejected attempts
    assert Decimal(client.get(f"/api/v1/businesses/{bid}/inventory").json()[0]["on_hand"]) == Decimal("12")

    # 5. Valid owner-verified submission updates stock once and double-verify returns 409
    good = {**bad_missing_date, "date": today().isoformat()}
    ok = client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=good)
    assert ok.status_code == 200, ok.text
    assert Decimal(client.get(f"/api/v1/businesses/{bid}/inventory").json()[0]["on_hand"]) == Decimal("22")
    assert client.post(f"/api/v1/businesses/{bid}/documents/{doc_id}/verify", json=good).status_code == 409


def test_corrupted_pdf_marks_document_failed_and_ocr_timeout_falls_back(setup, tmp_path):
    import httpx
    from app.models import Job

    _, factory, ids = setup
    bid = ids["business"]
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\n%%corrupted-binary-garbage")

    with factory() as db:
        d = Document(
            business_id=bid,
            name="corrupt.pdf",
            sha256="sha-corrupt-pdf-1",
            mime="application/pdf",
            path=str(bad_pdf),
            extracted={},
            status="queued",
            versions=[],
        )
        db.add(d)
        db.flush()
        j = Job(business_id=bid, kind="ocr", payload={"document_id": d.id})
        db.add(j)
        db.commit()
        did, jid = d.id, j.id

    # Patch SessionLocal used by run_job to share test DB engine
    with patch.object(integrations, "SessionLocal", factory):
        integrations.run_job(jid)

    with factory() as db:
        j_after = db.get(Job, jid)
        d_after = db.get(Document, did)
        assert j_after.status == "failed"
        assert "corrupt" in j_after.error.lower() or "unreadable" in j_after.error.lower()
        assert d_after.status == "failed"

    # Timeout from Ollama falls back cleanly to heuristic RapidOCR extraction without crashing
    with patch("app.offline_ocr.httpx.post", side_effect=httpx.ReadTimeout("timed out")):
        models = [{"name": "qwen3.5:4b", "capabilities": ["completion", "vision"]}]
        extracted, err = offline_ocr._extract_chunk(
            "Metro Wholesale\nInvoice No: TO-100\nTata Salt   2   22.00   44.00\nGrand Total: 44.00",
            [b"fake-img"],
            "timeout.png",
            models,
        )
        assert extracted is not None
        assert extracted["processing_mode"] == "offline_ocr"
        assert extracted["invoice_no"] == "TO-100"
        assert err and "ReadTimeout" in err


def test_concurrent_sales_never_cause_negative_inventory(setup):
    from concurrent.futures import ThreadPoolExecutor

    client, _, ids = setup
    bid = ids["business"]

    # Fixture has 12 units of MILK. Two concurrent sales of 8 units each -> at most one can succeed (12 - 8 = 4), never -4.
    def _sell(idx: int):
        return client.post(
            f"/api/v1/businesses/{bid}/sales/quick-record",
            json={"product_name": "MILK", "qty": 8, "unit_price": 30, "idempotency_key": f"conc-{idx}"},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(_sell, [1, 2]))

    assert sorted(statuses) == [201, 422], f"Expected one 201 and one 422, got {statuses}"
    on_hand = Decimal(client.get(f"/api/v1/businesses/{bid}/inventory").json()[0]["on_hand"])
    assert on_hand == Decimal("4")


def test_cross_tenant_isolation_blocks_other_business(setup):
    client, _, ids = setup
    other_id = ids["other"]
    assert client.get(f"/api/v1/businesses/{other_id}/decision-engine").status_code == 404
    assert client.post(f"/api/v1/businesses/{other_id}/assistant/ask", json={"query": "budget"}).status_code == 404
    assert client.get(f"/api/v1/businesses/{other_id}/profit-leaks").status_code == 404
    assert client.get(f"/api/v1/businesses/{other_id}/documents").status_code == 404
