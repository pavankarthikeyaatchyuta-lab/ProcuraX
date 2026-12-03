from decimal import Decimal
from app.models import Business, Product, Supplier, Stock, Transaction, UnmetDemandRequest
from app.domain import (
    profit_leak_analysis,
    local_demand_analysis,
    ai_assistant_query,
    unified_decision_summary,
)


def test_zero_data_domain_safety(setup):
    client, factory, ids = setup
    with factory() as db:
        # Create an isolated brand new business with 0 products, 0 sales, 0 demand
        b = Business(name="Pristine Empty Store")
        db.add(b)
        db.commit()
        db.refresh(b)

        # 1. Profit leak analysis on empty store
        leaks = profit_leak_analysis(db, b)
        assert leaks["total_monthly_leakage_rupees"] == "0.00"
        assert leaks["leaks"] == []

        # 2. Local demand analysis on empty store
        demand = local_demand_analysis(db, b)
        assert demand["unmet_requests_count"] == 0
        assert demand["opportunities"] == []
        assert "insufficient" in demand["local_network"]["cross_shop_network_status"].lower()

        # 3. AI assistant on empty store
        answer = ai_assistant_query(db, b, "What is selling the fastest?", "en")
        assert len(answer["response"]) > 0

        # 4. Decision engine on empty store
        decision = unified_decision_summary(db, b, Decimal("10000"))
        assert decision["recommended_lines_count"] == 0
        assert decision["running_low_count"] == 0


def test_clean_slate_reset_api(setup):
    from datetime import date as dt_date
    from app.models import Movement, Line, Basket, Notification, Branch, Audit
    client, factory, ids = setup
    business_id = ids["business"]

    # Seed transactional records with foreign key references (transactions -> movements/lines, baskets, notifications)
    with factory() as db:
        branch = db.query(Branch).filter(Branch.business_id == business_id).first()
        product = db.query(Product).filter(Product.business_id == business_id).first()
        tx = Transaction(
            business_id=business_id,
            branch_id=branch.id if branch else None,
            source="pos",
            source_key="reset-fk-test-1",
            kind="sale",
            invoice_no="POS-991",
            date=dt_date.today(),
            total=Decimal("56.00"),
        )
        db.add(tx)
        db.flush()
        db.add(
            Line(
                business_id=business_id,
                branch_id=branch.id if branch else None,
                transaction_id=tx.id,
                product_id=product.id,
                qty=Decimal("2"),
                unit_cost=Decimal("28"),
                cash_unit=Decimal("28"),
            )
        )
        db.add(
            Movement(
                business_id=business_id,
                branch_id=branch.id if branch else None,
                product_id=product.id,
                transaction_id=tx.id,
                qty=Decimal("-2"),
                kind="sale",
                reason="pos_sale",
            )
        )
        db.add(
            Basket(
                business_id=business_id,
                branch_id=branch.id if branch else None,
                budget=Decimal("5000"),
            )
        )
        if branch:
            branch.committed = Decimal("1250.00")
        db.commit()

    # First add a customer demand request
    resp = client.post(
        f"/api/v1/businesses/{business_id}/local-demand/requests",
        json={
            "product_name": "Temporary Test Item",
            "request_count": 5,
            "category": "Snacks",
            "status": "logged",
        },
    )
    assert resp.status_code == 201

    # Call reset data endpoint (transactions only)
    reset_resp = client.post(
        f"/api/v1/businesses/{business_id}/reset-data",
        params={"wipe_catalog": False},
    )
    assert reset_resp.status_code == 200
    assert reset_resp.json()["status"] == "success"

    # Verify transactional & FK-dependent records were purged cleanly, demo cleared, and committed reset
    with factory() as db:
        assert db.query(UnmetDemandRequest).filter(UnmetDemandRequest.business_id == business_id).count() == 0
        assert db.query(Transaction).filter(Transaction.business_id == business_id).count() == 0
        assert db.query(Movement).filter(Movement.business_id == business_id).count() == 0
        assert db.query(Line).filter(Line.business_id == business_id).count() == 0
        assert db.query(Basket).filter(Basket.business_id == business_id).count() == 0
        assert db.query(Notification).filter(Notification.business_id == business_id).count() == 0
        assert db.query(Product).filter(Product.business_id == business_id).count() > 0
        b = db.get(Business, business_id)
        assert b.demo is False
        branch = db.query(Branch).filter(Branch.business_id == business_id).first()
        if branch:
            assert branch.committed == Decimal("0")
        assert db.query(Audit).filter(Audit.business_id == business_id, Audit.action == "reset_data").count() == 1

    # Verify wipe_catalog=True also succeeds cleanly
    wipe_resp = client.post(
        f"/api/v1/businesses/{business_id}/reset-data",
        params={"wipe_catalog": True},
    )
    assert wipe_resp.status_code == 200
    with factory() as db:
        assert db.query(Product).filter(Product.business_id == business_id).count() == 0
        assert db.query(Supplier).filter(Supplier.business_id == business_id).count() == 0


def test_websocket_connection_and_handshake(setup):
    client, factory, ids = setup
    business_id = ids["business"]

    with client.websocket_connect(f"/api/v1/ws/{business_id}") as websocket:
        data = websocket.receive_json()
        assert data["type"] == "SYSTEM_STATUS"
        assert data["title"] == "Real-Time Connected"

        # Send ping
        websocket.send_text("ping")
        pong = websocket.receive_text()
        assert pong == "pong"


def test_offline_ocr_and_dynamic_product_inventory_creation(setup, monkeypatch, tmp_path):
    import io
    from datetime import date as dt_date
    from PIL import Image, ImageDraw
    from app.models import Document, Alias

    client, factory, ids = setup
    business_id = ids["business"]
    monkeypatch.setattr("app.integrations.SessionLocal", factory)
    monkeypatch.setattr("app.main.DATA", tmp_path)

    # Render an actual synthetic wholesale invoice PNG image
    img = Image.new("RGB", (900, 480), "white")
    draw = ImageDraw.Draw(img)
    bill_lines = [
        "DECCAN FRESH WHOLESALERS",
        "GSTIN: 36AAACD5678E1Z2",
        f"Invoice No: DFW-108   Date: {dt_date.today().isoformat()}",
        "Item                        Qty   Rate   Amount",
        "Organic Brown Rice 5kg        6  320.00  1920.00",
        "Cold Pressed Sesame Oil 1L    4  240.00   960.00",
        "Grand Total: 2880.00",
    ]
    for idx, line in enumerate(bill_lines):
        draw.text((24, 24 + idx * 42), line, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()

    # Upload PNG invoice without requiring EU cloud consent (runs local offline OCR)
    up = client.post(
        f"/api/v1/businesses/{business_id}/documents",
        files={"file": ("deccan-bill.png", png_bytes, "image/png")},
    )
    assert up.status_code == 202
    doc_id = up.json()["payload"]["document_id"]

    doc_resp = client.get(f"/api/v1/businesses/{business_id}/documents/{doc_id}")
    assert doc_resp.status_code == 200
    doc_data = doc_resp.json()
    assert doc_data["status"] == "review"
    extracted = doc_data["extracted"]
    assert extracted.get("ocr_engine", "").startswith("offline:")
    assert extracted.get("lines")

    # Verify the bill registering both a new supplier and new products dynamically
    verify_payload = {
        "version": doc_data["version"],
        "supplier_id": "__new__",
        "new_supplier_name": "Deccan Fresh Wholesalers",
        "new_supplier_gstin": "36AAACD5678E1Z2",
        "invoice_no": "DFW-108",
        "date": dt_date.today().isoformat(),
        "total": "2880.00",
        "lines": [
            {
                "product_id": "__new__",
                "create_product": True,
                "new_name": "Organic Brown Rice 5kg",
                "new_sku": "OBR-5KG",
                "sell_price": "390.00",
                "reorder_level": "5",
                "raw_description": "Organic Brown Rice 5kg",
                "qty": "6",
                "factor": "1",
                "unit": "bag",
                "rate": "320.00",
                "discount": "0",
                "tax_pct": "0",
                "freight": "0",
            },
            {
                "product_id": "__new__",
                "create_product": True,
                "new_name": "Cold Pressed Sesame Oil 1L",
                "sell_price": "295.00",
                "raw_description": "Cold Pressed Sesame Oil 1L",
                "qty": "4",
                "factor": "1",
                "unit": "bottle",
                "rate": "240.00",
                "discount": "0",
                "tax_pct": "0",
                "freight": "0",
            },
        ],
    }
    ver = client.post(
        f"/api/v1/businesses/{business_id}/documents/{doc_id}/verify",
        json=verify_payload,
    )
    assert ver.status_code == 200

    # Confirm catalog products, aliases, and dynamic inventory balances updated immediately
    inv = client.get(f"/api/v1/businesses/{business_id}/workspace/inventory").json()
    inv_by_name = {row["name"]: row for row in inv}
    assert Decimal(inv_by_name["Organic Brown Rice 5kg"]["available"]) == Decimal("6")
    assert Decimal(inv_by_name["Organic Brown Rice 5kg"]["reorder_point"]) == Decimal("5")
    assert Decimal(inv_by_name["Cold Pressed Sesame Oil 1L"]["available"]) == Decimal("4")

    with factory() as db:
        assert db.query(Product).filter(Product.business_id == business_id, Product.sku == "OBR-5KG").count() == 1
        assert db.query(Supplier).filter(Supplier.business_id == business_id, Supplier.gstin == "36AAACD5678E1Z2").count() == 1
        assert db.query(Alias).filter(Alias.business_id == business_id, Alias.text == "Organic Brown Rice 5kg").count() == 1
        d = db.get(Document, doc_id)
        assert d.status == "verified"
