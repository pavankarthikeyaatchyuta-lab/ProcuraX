"""Offline invoice & bill OCR pipeline using local RapidOCR, PyMuPDF, and Ollama."""

from __future__ import annotations

import base64
import io
import json
import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable

import httpx
from PIL import Image

_RAPID_OCR = None


def offline_ocr_enabled() -> bool:
    return os.getenv("OFFLINE_OCR_ENABLED", "true").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


def _ollama_url() -> str:
    return os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")


def _configured_model() -> str:
    return (
        os.getenv("OFFLINE_OCR_MODEL") or os.getenv("OLLAMA_OCR_MODEL") or "qwen3.5:4b"
    ).strip() or "qwen3.5:4b"


def _max_pdf_pages() -> int:
    try:
        return max(1, int(os.getenv("OFFLINE_OCR_MAX_PAGES", "25")))
    except ValueError:
        return 25


def _pdf_batch_size() -> int:
    try:
        return max(1, int(os.getenv("OFFLINE_OCR_BATCH_SIZE", "2")))
    except ValueError:
        return 2


def _max_file_bytes() -> int:
    try:
        return max(1, int(os.getenv("OFFLINE_OCR_MAX_FILE_BYTES", "10000000")))
    except ValueError:
        return 10_000_000


def _get_rapidocr():
    global _RAPID_OCR
    if _RAPID_OCR is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR = RapidOCR()
    return _RAPID_OCR


def _rapidocr_models_present() -> bool:
    try:
        import rapidocr_onnxruntime

        pkg_dir = Path(rapidocr_onnxruntime.__file__).resolve().parent
        models_dir = pkg_dir / "models"
        if not models_dir.is_dir():
            return False
        onnx_files = list(models_dir.glob("*.onnx"))
        return len(onnx_files) >= 2
    except Exception:
        return False


def _list_ollama_models(timeout: float = 0.8) -> tuple[list[dict], str | None]:
    try:
        resp = httpx.get(f"{_ollama_url()}/api/tags", timeout=timeout)
        if resp.status_code == 200:
            return (resp.json().get("models", []) or []), None
        return [], f"Ollama returned HTTP {resp.status_code}"
    except Exception as exc:
        return [], f"Ollama unavailable: {type(exc).__name__}"


def _verify_model_vision(model_name: str, tag_entry: dict | None = None, timeout: float = 1.0) -> bool:
    """Verify multimodal vision capability strictly from Ollama metadata (never infer from model name)."""
    if tag_entry:
        caps = tag_entry.get("capabilities")
        if isinstance(caps, list):
            return "vision" in [str(c).lower() for c in caps]
    try:
        resp = httpx.post(
            f"{_ollama_url()}/api/show",
            json={"model": model_name},
            timeout=timeout,
        )
        if resp.status_code == 200:
            info = resp.json()
            caps = info.get("capabilities")
            if isinstance(caps, list):
                return "vision" in [str(c).lower() for c in caps]
            if info.get("projector_info"):
                return True
    except Exception:
        pass
    return False


def _pick_ollama_model(
    models: list[dict], require_vision: bool = False
) -> tuple[str | None, bool, str | None]:
    """Select an available Ollama model and verify capabilities via metadata."""
    if not models:
        return None, False, "No Ollama models available"

    preferred = _configured_model()
    by_name = {m.get("name", ""): m for m in models if m.get("name")}
    missing_preferred_note = None
    candidates: list[dict] = []

    if preferred in by_name:
        candidates.append(by_name[preferred])
    else:
        missing_preferred_note = f"Configured model '{preferred}' is not downloaded in Ollama"

    for m in models:
        if m not in candidates:
            candidates.append(m)

    if require_vision:
        for m in candidates:
            name = m.get("name", "")
            if name and _verify_model_vision(name, m):
                return name, True, missing_preferred_note
        return (
            None,
            False,
            missing_preferred_note or "No downloaded Ollama model reports vision capability",
        )

    chosen = candidates[0]
    chosen_name = chosen.get("name", "")
    has_vision = _verify_model_vision(chosen_name, chosen) if chosen_name else False
    return chosen_name, has_vision, missing_preferred_note


def offline_ocr_status() -> dict:
    enabled = offline_ocr_enabled()
    models, ollama_err = _list_ollama_models(timeout=0.4) if enabled else ([], "Offline OCR disabled")
    selected, has_vision, selection_note = (
        _pick_ollama_model(models, require_vision=False)
        if models
        else (None, False, ollama_err)
    )
    try:
        import rapidocr_onnxruntime  # noqa: F401

        rapidocr_ok = True
    except Exception:
        rapidocr_ok = False
    try:
        import pymupdf  # noqa: F401

        pymupdf_ok = True
    except Exception:
        pymupdf_ok = False
    onnx_present = _rapidocr_models_present() if rapidocr_ok else False
    return {
        "enabled": enabled,
        "configured_model": _configured_model(),
        "active_model": selected,
        "vision_capable": has_vision,
        "vision_verified": has_vision,
        "ollama_reachable": bool(models) and ollama_err is None,
        "rapidocr_available": rapidocr_ok,
        "rapidocr_models_present": onnx_present,
        "pymupdf_available": pymupdf_ok,
        "fully_offline_ready": bool(enabled and rapidocr_ok and onnx_present and pymupdf_ok),
        "max_pages": _max_pdf_pages(),
        "batch_size": _pdf_batch_size(),
        "status_note": selection_note,
    }


def _normalize_image_bytes(raw: bytes, max_dim: int = 1600) -> bytes:
    img = Image.open(io.BytesIO(raw))
    if img.mode != "RGB":
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        img = img.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))),
            Image.Resampling.LANCZOS,
        )
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _run_rapidocr_grouped(images: list[bytes]) -> str:
    if not images:
        return ""
    ocr = _get_rapidocr()
    all_lines: list[str] = []
    for img_bytes in images:
        result, _ = ocr(img_bytes)
        if not result:
            continue
        items = []
        for entry in result:
            box, text, score = entry[0], str(entry[1]).strip(), float(entry[2])
            if not text or score < 0.35:
                continue
            ys = [pt[1] for pt in box]
            xs = [pt[0] for pt in box]
            cy = sum(ys) / len(ys)
            lx = min(xs)
            items.append((cy, lx, text))
        items.sort(key=lambda t: (t[0], t[1]))
        rows: list[list[tuple[float, float, str]]] = []
        for item in items:
            if not rows or abs(item[0] - rows[-1][0][0]) > 14:
                rows.append([item])
            else:
                rows[-1].append(item)
        for r in rows:
            r.sort(key=lambda t: t[1])
            all_lines.append("  ".join(t[2] for t in r))
    return "\n".join(all_lines).strip()


def _dec_str(value, default: str = "0") -> str:
    if value is None or value == "":
        return default
    cleaned = re.sub(r"[^\d.\-]", "", str(value))
    if not cleaned or cleaned in ("-", ".", "-."):
        return default
    try:
        d = Decimal(cleaned)
        if not d.is_finite():
            return default
        return format(d, "f")
    except InvalidOperation:
        return default


def _dec_optional(value) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    cleaned = re.sub(r"[^\d.\-]", "", str(value))
    if not cleaned or cleaned in ("-", ".", "-."):
        return None
    try:
        d = Decimal(cleaned)
        if not d.is_finite():
            return None
        return d
    except InvalidOperation:
        return None


def _normalize_date(value: object) -> str | None:
    """Parse an invoice date strictly without ever fabricating today's date."""
    s = str(value or "").strip()
    if not s:
        return None
    for fmt in (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%Y/%m/%d",
        "%d %b %Y",
        "%d %B %Y",
    ):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", s)
    if iso_match:
        try:
            return datetime.strptime(iso_match.group(1), "%Y-%m-%d").date().isoformat()
        except ValueError:
            pass
    dmy_match = re.search(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", s)
    if dmy_match:
        token = dmy_match.group(1).replace("-", "/")
        for fmt in ("%d/%m/%Y", "%d/%m/%y"):
            try:
                return datetime.strptime(token, fmt).date().isoformat()
            except ValueError:
                continue
    return None


def assess_reconciliation(normalized: dict) -> dict:
    """Compute VERIFIED / MISMATCH / INCOMPLETE state across line items, taxes, discounts, and stated total."""
    lines = normalized.get("lines") or []
    stated_total = _dec_optional(normalized.get("total"))
    missing_fields: list[str] = []
    if not lines:
        missing_fields.append("lines")
    if stated_total is None or stated_total <= 0:
        missing_fields.append("total")
    if not normalized.get("date"):
        missing_fields.append("date")

    subtotal = Decimal("0")
    discount_total = Decimal("0")
    tax_total = Decimal("0")
    freight_total = Decimal("0")
    computed_total = Decimal("0")
    incomplete_line = False
    line_checks = []

    for idx, line in enumerate(lines, 1):
        qty = _dec_optional(line.get("qty"))
        rate = _dec_optional(line.get("rate"))
        discount = _dec_optional(line.get("discount")) or Decimal("0")
        tax_pct = _dec_optional(line.get("tax_pct")) or Decimal("0")
        freight = _dec_optional(line.get("freight")) or Decimal("0")
        if qty is None or qty <= 0 or rate is None or rate < 0:
            incomplete_line = True
            line_checks.append(
                {"line": idx, "status": "INCOMPLETE", "computed_line_total": None}
            )
            continue
        gross = qty * rate
        net = gross - discount
        tax_amt = net * tax_pct / Decimal("100")
        line_tot = net + tax_amt + freight
        subtotal += gross
        discount_total += discount
        tax_total += tax_amt
        freight_total += freight
        computed_total += line_tot
        line_checks.append(
            {
                "line": idx,
                "gross": f"{gross.quantize(Decimal('0.01')):.2f}",
                "discount": f"{discount.quantize(Decimal('0.01')):.2f}",
                "tax_amount": f"{tax_amt.quantize(Decimal('0.01')):.2f}",
                "freight": f"{freight.quantize(Decimal('0.01')):.2f}",
                "computed_line_total": f"{line_tot.quantize(Decimal('0.01')):.2f}",
                "status": "OK",
            }
        )

    if not lines or incomplete_line or stated_total is None or stated_total <= 0:
        status = "INCOMPLETE"
        diff = None
    else:
        diff_val = computed_total.quantize(Decimal("0.01")) - stated_total.quantize(
            Decimal("0.01")
        )
        diff = f"{diff_val:.2f}"
        status = "VERIFIED" if abs(diff_val) <= Decimal("0.50") else "MISMATCH"

    return {
        "status": status,
        "subtotal": f"{subtotal.quantize(Decimal('0.01')):.2f}",
        "discount_total": f"{discount_total.quantize(Decimal('0.01')):.2f}",
        "tax_total": f"{tax_total.quantize(Decimal('0.01')):.2f}",
        "freight_total": f"{freight_total.quantize(Decimal('0.01')):.2f}",
        "computed_total": f"{computed_total.quantize(Decimal('0.01')):.2f}",
        "stated_total": f"{stated_total.quantize(Decimal('0.01')):.2f}"
        if stated_total is not None and stated_total > 0
        else None,
        "difference": diff,
        "missing_fields": missing_fields,
        "line_checks": line_checks,
    }


def _totals_reconcile(normalized: dict) -> bool:
    return assess_reconciliation(normalized).get("status") == "VERIFIED"


def _build_field_confidence(
    raw: dict,
    parsed_date: str | None,
    supplier_name: str,
    supplier_inferred_from_filename: bool,
    gstin: str,
    invoice_no: str,
    stated_total: Decimal | None,
    reconciliation_status: str,
) -> dict:
    return {
        "supplier_name": {
            "value": supplier_name or None,
            "raw_value": str(raw.get("supplier_name") or ""),
            "confidence": 0.35 if supplier_inferred_from_filename else (0.9 if supplier_name else 0.0),
            "status": "needs_review" if (supplier_inferred_from_filename or not supplier_name) else "verified",
            "requires_manual_review": bool(supplier_inferred_from_filename or not supplier_name),
        },
        "supplier_gstin": {
            "value": gstin or None,
            "raw_value": str(raw.get("supplier_gstin") or ""),
            "confidence": 0.98 if gstin else 0.0,
            "status": "verified" if gstin else "missing",
            "requires_manual_review": not bool(gstin),
        },
        "invoice_no": {
            "value": invoice_no or None,
            "raw_value": str(raw.get("invoice_no") or ""),
            "confidence": 0.9 if invoice_no else 0.0,
            "status": "verified" if invoice_no else "missing",
            "requires_manual_review": not bool(invoice_no),
        },
        "date": {
            "value": parsed_date,
            "raw_value": str(raw.get("date") or ""),
            "confidence": 0.92 if parsed_date else 0.0,
            "status": "verified" if parsed_date else "missing",
            "requires_manual_review": parsed_date is None,
        },
        "total": {
            "value": f"{stated_total.quantize(Decimal('0.01')):.2f}" if stated_total is not None and stated_total > 0 else None,
            "raw_value": str(raw.get("total") or ""),
            "confidence": (
                0.95
                if reconciliation_status == "VERIFIED"
                else (0.55 if reconciliation_status == "MISMATCH" else 0.0)
            ),
            "status": reconciliation_status.lower(),
            "requires_manual_review": reconciliation_status != "VERIFIED",
        },
    }


def _normalize_extracted(
    raw: dict,
    filename: str,
    engine: str,
    *,
    processing_mode: str = "offline_ocr",
    selected_model: str | None = None,
    raw_ocr_text: str = "",
    ai_structured: dict | None = None,
    default_page: int | None = None,
) -> dict:
    clean_lines = []
    for item in raw.get("lines") or []:
        if not isinstance(item, dict):
            continue
        desc = str(
            item.get("raw_description")
            or item.get("description")
            or item.get("name")
            or item.get("item")
            or ""
        ).strip()
        qty = _dec_str(item.get("qty") or item.get("quantity"), "0")
        rate_opt = _dec_optional(
            item.get("rate") if item.get("rate") is not None else (item.get("unit_price") or item.get("price"))
        )
        rate = format(rate_opt, "f") if rate_opt is not None else "0"
        discount = _dec_str(item.get("discount"), "0")
        tax_pct = _dec_str(item.get("tax_pct") or item.get("gst_pct") or item.get("tax"), "0")
        freight = _dec_str(item.get("freight"), "0")
        if not desc or Decimal(qty) <= 0:
            continue
        unit = str(item.get("unit") or "unit").strip() or "unit"
        conf_raw = item.get("confidence", 0.9 if selected_model else 0.78)
        try:
            confidence = max(0.0, min(1.0, float(conf_raw)))
        except (TypeError, ValueError):
            confidence = 0.85

        line_total_val = (
            (Decimal(qty) * Decimal(rate) - Decimal(discount))
            * (Decimal(1) + Decimal(tax_pct) / Decimal(100))
            + Decimal(freight)
        ).quantize(Decimal("0.01"))

        entry = {
            "raw_description": desc,
            "qty": qty,
            "rate": rate,
            "unit": unit,
            "factor": _dec_str(item.get("factor"), "1")
            if Decimal(_dec_str(item.get("factor"), "1")) > 0
            else "1",
            "product_id": "",
            "discount": discount,
            "tax_pct": tax_pct,
            "freight": freight,
            "line_total": f"{line_total_val:.2f}",
            "confidence": confidence,
            "requires_manual_review": rate_opt is None or confidence < 0.8,
            "raw": item,
        }
        page_num = item.get("page", default_page)
        if page_num is not None:
            entry["page"] = int(page_num)
        if item.get("sell_price") is not None and _dec_str(item.get("sell_price"), "0") != "0":
            entry["sell_price"] = _dec_str(item.get("sell_price"), "0")
        clean_lines.append(entry)

    stated_total = _dec_optional(raw.get("total"))
    if stated_total is not None and stated_total <= 0:
        stated_total = None

    raw_supplier = str(raw.get("supplier_name") or "").strip()
    supplier_inferred = False
    if raw_supplier:
        supplier_name = raw_supplier
    else:
        supplier_name = ""

    gstin = re.sub(r"\s+", "", str(raw.get("supplier_gstin") or "").upper())
    if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9]", gstin):
        gstin = ""

    invoice_no = str(raw.get("invoice_no") or "").strip()
    parsed_date = _normalize_date(raw.get("date"))

    payload = {
        "invoice_no": invoice_no,
        "date": parsed_date,
        "raw_date": str(raw.get("date") or "").strip(),
        "date_requires_review": parsed_date is None,
        "supplier_name": supplier_name,
        "supplier_gstin": gstin,
        "total": f"{stated_total.quantize(Decimal('0.01')):.2f}" if stated_total is not None else None,
        "raw_total": str(raw.get("total") or "").strip(),
        "lines": clean_lines,
        "ocr_engine": engine,
        "processing_mode": processing_mode,
        "selected_model": selected_model,
        "raw_ocr_text": raw_ocr_text,
        "ai_structured": ai_structured,
    }
    recon = assess_reconciliation(payload)
    payload["reconciliation"] = recon
    payload["field_confidence"] = _build_field_confidence(
        raw,
        parsed_date,
        supplier_name,
        supplier_inferred,
        gstin,
        invoice_no,
        stated_total,
        recon["status"],
    )
    payload["requires_manual_review"] = (
        parsed_date is None
        or recon["status"] != "VERIFIED"
        or not supplier_name
        or not invoice_no
        or any(l.get("requires_manual_review") for l in clean_lines)
    )
    return payload


def _call_ollama_extract(
    model: str, ocr_text: str, images: list[bytes] | None = None
) -> tuple[dict | None, str | None]:
    prompt = (
        "You are an invoice OCR extraction parser for Indian retail and wholesale bills. "
        "Extract accurate structured JSON from the invoice data below.\n"
        "Rules:\n"
        "1. Return ONLY a single valid JSON object with keys: "
        '"invoice_no", "date" (YYYY-MM-DD or empty string if not visible), "supplier_name", "supplier_gstin", "total", "lines".\n'
        '2. Each element in "lines" must have: "raw_description" (exact product name/size), '
        '"qty" (numeric), "rate" (unit price before tax), "unit" (e.g. unit, packet, kg, L, box), '
        '"discount" (numeric, 0 if none), "tax_pct" (numeric GST percentage such as 5, 12, 18 or 0), '
        '"freight" (numeric, 0 if none).\n'
        "3. If an invoice-level GST percentage applies (e.g., GST 5%) so line totals + GST match grand total, put that percentage in tax_pct on each taxable line.\n"
        "4. Check arithmetic carefully: for each line, qty * rate - discount + tax should match the line amount, and the sum across all lines must match the invoice total. Never confuse pack sizes like 1kg or 500ml with the line qty.\n"
        "5. Never invent a missing date, invoice total, or product not visible in the bill. Use empty string or null for missing header fields.\n"
    )
    if ocr_text.strip():
        prompt += f"\nDetected OCR text lines:\n{ocr_text.strip()}\n"

    msg: dict = {"role": "user", "content": prompt}
    if images:
        msg["images"] = [base64.b64encode(img).decode("ascii") for img in images]

    try:
        resp = httpx.post(
            f"{_ollama_url()}/api/chat",
            json={
                "model": model,
                "stream": False,
                "think": False,
                "format": "json",
                "keep_alive": "10m",
                "options": {"temperature": 0},
                "messages": [msg],
            },
            timeout=90.0,
        )
        if resp.status_code != 200:
            return None, f"Ollama returned HTTP {resp.status_code}"
        content = resp.json().get("message", {}).get("content", "").strip()
        if not content:
            return None, "Ollama returned an empty response"
        return json.loads(content), None
    except Exception as exc:
        return None, f"Ollama request failed: {type(exc).__name__}"


def _parse_ocr_text_heuristic(
    ocr_text: str, filename: str, *, default_page: int | None = None
) -> dict:
    lines_text = [ln.strip() for ln in ocr_text.splitlines() if ln.strip()]
    gstin_match = re.search(
        r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9])\b",
        ocr_text.upper(),
    )
    inv_match = re.search(
        r"(?:inv(?:oice)?\s*(?:no|#|number)?[:.\-\s]+)([A-Z0-9\-/]{3,30})",
        ocr_text,
        re.IGNORECASE,
    )
    date_match = re.search(
        r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        ocr_text,
    )
    gst_match = re.search(r"GST\s*(\d{1,2}(?:\.\d+)?)\s*%", ocr_text, re.IGNORECASE)
    default_tax = gst_match.group(1) if gst_match else "0"

    total_match = re.search(
        r"(?:grand\s*total|net\s*amount|total\s*amount|bill\s*total|total)\s*(?:\([^)]*\))?\s*[:=\s₹Rs.]*([0-9][0-9,]*\.?\d*)",
        ocr_text,
        re.IGNORECASE,
    )
    supplier_name = ""
    for ln in lines_text[:5]:
        low = ln.lower()
        if any(
            k in low
            for k in (
                "gstin",
                "invoice",
                "date",
                "bill",
                "tax",
                "phone",
                "mob",
                "qty",
                "rate",
            )
        ):
            continue
        if len(ln) >= 3 and re.search(r"[A-Za-z]{3,}", ln):
            supplier_name = ln
            break

    parsed_lines = []
    skip_words = (
        "total",
        "gst",
        "cgst",
        "sgst",
        "igst",
        "subtotal",
        "round",
        "invoice",
        "gstin",
        "date",
        "qty",
        "rate",
        "amount",
        "discount",
        "balance",
        "cash",
    )
    row_pattern = re.compile(
        r"^([A-Za-z][A-Za-z0-9\s\-\./&()]{2,}?)\s{1,}(\d+(?:\.\d+)?)\s+(?:[A-Za-z]{1,6}\s+)?(\d+(?:\.\d+)?)(?:\s+\d+(?:\.\d+)?)?$"
    )
    for ln in lines_text:
        if any(ln.lower().startswith(sw) or f" {sw}" in ln.lower() for sw in skip_words):
            continue
        m = row_pattern.match(ln)
        if m:
            desc, qty, rate = m.group(1).strip(), m.group(2), m.group(3)
            if Decimal(qty) > 0 and Decimal(rate) >= 0:
                entry = {
                    "raw_description": desc,
                    "qty": qty,
                    "rate": rate,
                    "unit": "unit",
                    "discount": "0",
                    "tax_pct": default_tax,
                    "freight": "0",
                    "confidence": 0.78,
                }
                if default_page is not None:
                    entry["page"] = default_page
                parsed_lines.append(entry)

    raw_struct = {
        "invoice_no": inv_match.group(1) if inv_match else "",
        "date": date_match.group(1) if date_match else "",
        "supplier_name": supplier_name,
        "supplier_gstin": gstin_match.group(1) if gstin_match else "",
        "total": total_match.group(1).replace(",", "") if total_match else "",
        "lines": parsed_lines,
    }
    return _normalize_extracted(
        raw_struct,
        filename,
        "offline:rapidocr",
        processing_mode="offline_ocr",
        selected_model=None,
        raw_ocr_text=ocr_text,
        ai_structured=None,
        default_page=default_page,
    )


def _extract_chunk(
    chunk_text: str,
    chunk_images: list[bytes],
    filename: str,
    models: list[dict],
    default_page: int | None = None,
) -> tuple[dict | None, str | None]:
    text_candidate = None
    last_error = None

    if models:
        if len(chunk_text) >= 40 and len(chunk_text.splitlines()) >= 2:
            model_name, _, note = _pick_ollama_model(models, require_vision=False)
            if note:
                last_error = note
            if model_name:
                parsed, err = _call_ollama_extract(model_name, chunk_text, images=None)
                if err:
                    last_error = err
                elif parsed and (parsed.get("lines") or parsed.get("invoice_no") or parsed.get("supplier_name")):
                    text_candidate = _normalize_extracted(
                        parsed,
                        filename,
                        f"offline:{model_name}+rapidocr",
                        processing_mode="offline_ocr_plus_local_llm",
                        selected_model=model_name,
                        raw_ocr_text=chunk_text,
                        ai_structured=parsed,
                        default_page=default_page,
                    )
                    if text_candidate["reconciliation"]["status"] == "VERIFIED":
                        return text_candidate, last_error
                    # On multi-page PDFs, intermediate pages often omit the final grand total;
                    # avoid escalating to slow VLM vision when clean RapidOCR text already yielded lines.
                    if (
                        default_page is not None
                        and text_candidate.get("lines")
                        and text_candidate["reconciliation"]["status"] != "MISMATCH"
                    ):
                        return text_candidate, last_error

        vision_model, has_vision, v_note = _pick_ollama_model(models, require_vision=True)
        if v_note:
            last_error = v_note
        if vision_model and has_vision and chunk_images:
            parsed, err = _call_ollama_extract(vision_model, chunk_text, images=chunk_images)
            if err:
                last_error = err
            elif parsed and (parsed.get("lines") or parsed.get("invoice_no") or parsed.get("supplier_name")):
                vision_candidate = _normalize_extracted(
                    parsed,
                    filename,
                    f"offline:{vision_model}-vision",
                    processing_mode="local_vision_ai",
                    selected_model=vision_model,
                    raw_ocr_text=chunk_text,
                    ai_structured=parsed,
                    default_page=default_page,
                )
                if (
                    vision_candidate["reconciliation"]["status"] == "VERIFIED"
                    or not text_candidate
                    or len(vision_candidate["lines"]) > len(text_candidate["lines"])
                ):
                    return vision_candidate, last_error

    if text_candidate:
        return text_candidate, last_error

    if chunk_text.strip():
        heuristic = _parse_ocr_text_heuristic(chunk_text, filename, default_page=default_page)
        if (
            heuristic.get("lines")
            or heuristic.get("invoice_no")
            or heuristic.get("supplier_gstin")
            or heuristic.get("supplier_name")
        ):
            return heuristic, last_error

    return None, last_error


def _process_pdf(
    content: bytes,
    filename: str,
    models: list[dict],
    progress_cb: Callable[[dict], None] | None = None,
) -> dict | None:
    import pymupdf

    max_pages = _max_pdf_pages()
    batch_size = _pdf_batch_size()

    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ValueError(f"Unreadable or corrupted PDF: {type(exc).__name__}")

    total_pages = len(doc)
    pages_to_process = min(total_pages, max_pages)
    skipped_pages = list(range(max_pages + 1, total_pages + 1))

    page_results: list[dict] = []
    failed_pages: list[dict] = []
    all_lines: list[dict] = []
    raw_text_parts: list[str] = []
    ai_pages: list[dict] = []

    merged_header = {
        "invoice_no": "",
        "date": None,
        "raw_date": "",
        "supplier_name": "",
        "supplier_gstin": "",
        "total": None,
        "raw_total": "",
    }
    engines_used: list[str] = []
    modes_used: list[str] = []
    models_used: list[str] = []
    model_notes: list[str] = []

    try:
        if progress_cb:
            progress_cb(
                {
                    "stage": "pdf_ocr",
                    "total_pages": total_pages,
                    "pages_planned": pages_to_process,
                    "processed_pages": 0,
                }
            )

        for batch_start in range(0, pages_to_process, batch_size):
            batch_end = min(batch_start + batch_size, pages_to_process)
            batch_page_records: list[tuple[int, str, bytes | None]] = []

            for idx in range(batch_start, batch_end):
                page_num = idx + 1
                try:
                    page = doc[idx]
                    pdf_txt = (page.get_text("text") or "").strip()
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(2.0, 2.0), alpha=False)
                    img_bytes = _normalize_image_bytes(pix.tobytes("png"))
                    rapid_txt = ""
                    if len(pdf_txt) < 40:
                        rapid_txt = _run_rapidocr_grouped([img_bytes])
                    combined_page_text = "\n".join(
                        p for p in (pdf_txt, rapid_txt) if p
                    ).strip()
                    batch_page_records.append((page_num, combined_page_text, img_bytes))
                except Exception as exc:
                    err_msg = f"{type(exc).__name__}: {exc}"
                    failed_pages.append({"page": page_num, "error": err_msg})
                    page_results.append(
                        {
                            "page": page_num,
                            "status": "failed",
                            "error": err_msg,
                            "line_count": 0,
                        }
                    )

            # Process rendered pages in this batch, keeping RAM bounded per batch
            for page_num, page_text, img_bytes in batch_page_records:
                if page_text:
                    raw_text_parts.append(f"--- Page {page_num} ---\n{page_text}")
                extracted_page, note = _extract_chunk(
                    page_text,
                    [img_bytes] if img_bytes else [],
                    filename,
                    models,
                    default_page=page_num,
                )
                if note and note not in model_notes:
                    model_notes.append(note)

                if extracted_page:
                    if extracted_page.get("ocr_engine"):
                        engines_used.append(extracted_page["ocr_engine"])
                    if extracted_page.get("processing_mode"):
                        modes_used.append(extracted_page["processing_mode"])
                    if extracted_page.get("selected_model"):
                        models_used.append(extracted_page["selected_model"])
                    if extracted_page.get("ai_structured"):
                        ai_pages.append({"page": page_num, "data": extracted_page["ai_structured"]})

                    if not merged_header["invoice_no"] and extracted_page.get("invoice_no"):
                        merged_header["invoice_no"] = extracted_page["invoice_no"]
                    if not merged_header["date"] and extracted_page.get("date"):
                        merged_header["date"] = extracted_page["date"]
                    if not merged_header["raw_date"] and extracted_page.get("raw_date"):
                        merged_header["raw_date"] = extracted_page["raw_date"]
                    if not merged_header["supplier_name"] and extracted_page.get("supplier_name"):
                        merged_header["supplier_name"] = extracted_page["supplier_name"]
                    if not merged_header["supplier_gstin"] and extracted_page.get("supplier_gstin"):
                        merged_header["supplier_gstin"] = extracted_page["supplier_gstin"]
                    # Grand total on multi-page bills commonly lives on the final page
                    if extracted_page.get("total"):
                        merged_header["total"] = extracted_page["total"]
                        merged_header["raw_total"] = extracted_page.get("raw_total") or ""

                    page_lines = extracted_page.get("lines") or []
                    for l in page_lines:
                        l["page"] = page_num
                        all_lines.append(l)

                    page_results.append(
                        {
                            "page": page_num,
                            "status": "ok",
                            "line_count": len(page_lines),
                            "text_length": len(page_text),
                            "ocr_engine": extracted_page.get("ocr_engine"),
                            "processing_mode": extracted_page.get("processing_mode"),
                            "page_total": extracted_page.get("total"),
                        }
                    )
                else:
                    page_results.append(
                        {
                            "page": page_num,
                            "status": "no_data",
                            "line_count": 0,
                            "text_length": len(page_text),
                        }
                    )

            # Explicitly drop batch image references before loading next batch
            batch_page_records.clear()
            if progress_cb:
                progress_cb(
                    {
                        "stage": "pdf_ocr",
                        "total_pages": total_pages,
                        "pages_planned": pages_to_process,
                        "processed_pages": batch_end,
                        "lines_extracted": len(all_lines),
                    }
                )
    finally:
        doc.close()

    for sp in skipped_pages:
        page_results.append(
            {
                "page": sp,
                "status": "skipped_limit",
                "line_count": 0,
                "error": f"Exceeded configured OFFLINE_OCR_MAX_PAGES ({max_pages})",
            }
        )

    raw_ocr_text = "\n\n".join(raw_text_parts).strip()
    if not all_lines and not merged_header["invoice_no"] and not merged_header["supplier_gstin"] and not raw_ocr_text and not failed_pages:
        return None

    primary_engine = engines_used[0] if engines_used else "offline:rapidocr"
    primary_mode = modes_used[0] if modes_used else "offline_ocr"
    primary_model = models_used[0] if models_used else None

    result = _normalize_extracted(
        {
            "invoice_no": merged_header["invoice_no"],
            "date": merged_header["date"] or merged_header["raw_date"],
            "supplier_name": merged_header["supplier_name"],
            "supplier_gstin": merged_header["supplier_gstin"],
            "total": merged_header["total"],
            "lines": all_lines,
        },
        filename,
        primary_engine,
        processing_mode=primary_mode,
        selected_model=primary_model,
        raw_ocr_text=raw_ocr_text,
        ai_structured={"pages": ai_pages} if ai_pages else None,
    )
    if merged_header["date"] is None and merged_header["raw_date"]:
        result["raw_date"] = merged_header["raw_date"]

    result.update(
        {
            "page_count": total_pages,
            "total_pages": total_pages,
            "processed_pages": len([p for p in page_results if p["status"] in ("ok", "no_data")]),
            "page_results": page_results,
            "failed_pages": failed_pages,
            "skipped_pages": skipped_pages,
            "max_pages_limit": max_pages,
            "batch_size": batch_size,
            "truncated_reason": (
                f"PDF has {total_pages} pages; processed {max_pages} pages and explicitly skipped pages {skipped_pages[0]}-{skipped_pages[-1]}."
                if skipped_pages
                else None
            ),
            "model_diagnostics": model_notes,
        }
    )
    return result


def run_offline_ocr(
    content: bytes,
    mime: str,
    filename: str = "",
    progress_cb: Callable[[dict], None] | None = None,
) -> dict | None:
    if not offline_ocr_enabled():
        return None
    if len(content) > _max_file_bytes():
        raise ValueError(
            f"Document size ({len(content)} bytes) exceeds OFFLINE_OCR_MAX_FILE_BYTES ({_max_file_bytes()} bytes)"
        )
    if not (mime == "application/pdf" or mime.startswith("image/")):
        return None

    models, ollama_err = _list_ollama_models(timeout=1.0)

    if mime == "application/pdf":
        return _process_pdf(content, filename, models, progress_cb=progress_cb)

    if progress_cb:
        progress_cb({"stage": "image_ocr", "total_pages": 1, "processed_pages": 0})
    img_bytes = _normalize_image_bytes(content)
    rapid_text = _run_rapidocr_grouped([img_bytes])
    extracted, note = _extract_chunk(
        rapid_text, [img_bytes], filename, models, default_page=1
    )
    if progress_cb:
        progress_cb({"stage": "image_ocr", "total_pages": 1, "processed_pages": 1})
    if not extracted:
        return None

    notes = [n for n in (ollama_err, note) if n]
    extracted.update(
        {
            "page_count": 1,
            "total_pages": 1,
            "processed_pages": 1,
            "page_results": [
                {
                    "page": 1,
                    "status": "ok",
                    "line_count": len(extracted.get("lines") or []),
                    "text_length": len(rapid_text),
                    "ocr_engine": extracted.get("ocr_engine"),
                    "processing_mode": extracted.get("processing_mode"),
                }
            ],
            "failed_pages": [],
            "skipped_pages": [],
            "model_diagnostics": notes,
        }
    )
    return extracted
