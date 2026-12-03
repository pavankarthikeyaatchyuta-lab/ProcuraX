"""Offline invoice & bill OCR pipeline using local RapidOCR, PyMuPDF, and existing Ollama models."""

from __future__ import annotations

import base64
import io
import json
import os
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import httpx
from PIL import Image

from .db import today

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
    return os.getenv("OFFLINE_OCR_MODEL", "qwen3.5:4b").strip() or "qwen3.5:4b"


def _get_rapidocr():
    global _RAPID_OCR
    if _RAPID_OCR is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR = RapidOCR()
    return _RAPID_OCR


def _list_ollama_models(timeout: float = 0.8) -> list[dict]:
    try:
        resp = httpx.get(f"{_ollama_url()}/api/tags", timeout=timeout)
        if resp.status_code == 200:
            return resp.json().get("models", []) or []
    except Exception:
        pass
    return []


def _pick_ollama_model(models: list[dict], require_vision: bool = False) -> tuple[str | None, bool]:
    if not models:
        return None, False
    preferred = _configured_model()
    by_name = {m.get("name", ""): m for m in models if m.get("name")}
    vision_hints = ("qwen3.5", "qwen2.5vl", "qwen2-vl", "qwen3-vl", "gemma4", "llava", "moondream", "vision", "minicpm-v")

    def supports_vision(m: dict) -> bool:
        caps = m.get("capabilities") or []
        if "vision" in caps:
            return True
        name = (m.get("name") or "").lower()
        return any(h in name for h in vision_hints)

    candidates = []
    if preferred in by_name:
        candidates.append(by_name[preferred])
    for name in ("qwen3.5:4b", "llama3.2:latest", "gemma4:12b"):
        if name in by_name and by_name[name] not in candidates:
            candidates.append(by_name[name])
    for m in models:
        if m not in candidates:
            candidates.append(m)

    if require_vision:
        for m in candidates:
            if supports_vision(m):
                return m["name"], True
        return None, False

    chosen = candidates[0]
    return chosen["name"], supports_vision(chosen)


def offline_ocr_status() -> dict:
    enabled = offline_ocr_enabled()
    models = _list_ollama_models(timeout=0.4) if enabled else []
    selected, has_vision = _pick_ollama_model(models)
    try:
        import rapidocr_onnxruntime  # noqa: F401

        rapidocr_ok = True
    except Exception:
        rapidocr_ok = False
    try:
        import fitz  # noqa: F401

        pymupdf_ok = True
    except Exception:
        pymupdf_ok = False
    return {
        "enabled": enabled,
        "configured_model": _configured_model(),
        "active_model": selected,
        "vision_capable": has_vision,
        "ollama_reachable": bool(models),
        "rapidocr_available": rapidocr_ok,
        "pymupdf_available": pymupdf_ok,
    }


def _normalize_image_bytes(raw: bytes, max_dim: int = 1600) -> bytes:
    img = Image.open(io.BytesIO(raw))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    elif img.mode == "L":
        img = img.convert("RGB")
    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _extract_images_and_text(content: bytes, mime: str) -> tuple[str, list[bytes]]:
    if mime == "application/pdf":
        import fitz

        doc = fitz.open(stream=content, filetype="pdf")
        text_chunks = []
        images = []
        for idx, page in enumerate(doc):
            txt = (page.get_text("text") or "").strip()
            if txt:
                text_chunks.append(txt)
            if idx < 2:
                pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
                images.append(_normalize_image_bytes(pix.tobytes("png")))
        return "\n".join(text_chunks).strip(), images

    return "", [_normalize_image_bytes(content)]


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


def _normalize_date(value: object) -> str:
    s = str(value or "").strip()
    if not s:
        return today().isoformat()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", s)
    if iso_match:
        return iso_match.group(1)
    dmy_match = re.search(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", s)
    if dmy_match:
        token = dmy_match.group(1).replace("-", "/")
        for fmt in ("%d/%m/%Y", "%d/%m/%y"):
            try:
                return datetime.strptime(token, fmt).date().isoformat()
            except ValueError:
                continue
    return today().isoformat()


def _normalize_extracted(raw: dict, filename: str, engine: str) -> dict:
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
        rate = _dec_str(item.get("rate") or item.get("unit_price") or item.get("price"), "0")
        discount = _dec_str(item.get("discount"), "0")
        tax_pct = _dec_str(item.get("tax_pct") or item.get("gst_pct") or item.get("tax"), "0")
        freight = _dec_str(item.get("freight"), "0")
        if not desc or Decimal(qty) <= 0:
            continue
        unit = str(item.get("unit") or "unit").strip() or "unit"
        conf_raw = item.get("confidence", 0.9)
        try:
            confidence = max(0.0, min(1.0, float(conf_raw)))
        except (TypeError, ValueError):
            confidence = 0.9
        entry = {
            "raw_description": desc,
            "qty": qty,
            "rate": rate,
            "unit": unit,
            "factor": _dec_str(item.get("factor"), "1") if Decimal(_dec_str(item.get("factor"), "1")) > 0 else "1",
            "product_id": "",
            "discount": discount,
            "tax_pct": tax_pct,
            "freight": freight,
            "confidence": confidence,
            "raw": item,
        }
        if item.get("sell_price") is not None and _dec_str(item.get("sell_price"), "0") != "0":
            entry["sell_price"] = _dec_str(item.get("sell_price"), "0")
        clean_lines.append(entry)

    computed_total = sum(
        (
            (Decimal(l["qty"]) * Decimal(l["rate"]) - Decimal(l["discount"]))
            * (Decimal(1) + Decimal(l["tax_pct"]) / Decimal(100))
            + Decimal(l["freight"])
            for l in clean_lines
        ),
        Decimal("0"),
    )
    stated_total = Decimal(_dec_str(raw.get("total"), "0"))
    if stated_total <= 0 and computed_total > 0:
        stated_total = computed_total.quantize(Decimal("0.01"))

    supplier_name = str(raw.get("supplier_name") or "").strip()
    if not supplier_name:
        stem = Path(filename or "").stem.replace("_", " ").replace("-", " ").strip().title()
        supplier_name = "Supplier Invoice" if stem.lower() in ("", "image", "file", "document", "upload", "blob", "invoice") else stem

    gstin = re.sub(r"\s+", "", str(raw.get("supplier_gstin") or "").upper())
    if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9]", gstin):
        gstin = ""

    invoice_no = str(raw.get("invoice_no") or "").strip()
    return {
        "invoice_no": invoice_no,
        "date": _normalize_date(raw.get("date")),
        "supplier_name": supplier_name,
        "supplier_gstin": gstin,
        "total": f"{stated_total:.2f}",
        "lines": clean_lines,
        "ocr_engine": engine,
    }


def _call_ollama_extract(
    model: str, ocr_text: str, images: list[bytes] | None = None
) -> dict | None:
    prompt = (
        "You are an invoice OCR extraction parser for Indian retail and wholesale bills. "
        "Extract accurate structured JSON from the invoice data below.\n"
        "Rules:\n"
        "1. Return ONLY a single valid JSON object with keys: "
        '"invoice_no", "date" (YYYY-MM-DD), "supplier_name", "supplier_gstin", "total", "lines".\n'
        '2. Each element in "lines" must have: "raw_description" (exact product name/size), '
        '"qty" (numeric), "rate" (unit price before tax), "unit" (e.g. unit, packet, kg, L, box), '
        '"discount" (numeric, 0 if none), "tax_pct" (numeric GST percentage such as 5, 12, 18 or 0), '
        '"freight" (numeric, 0 if none).\n'
        "3. If an invoice-level GST percentage applies (e.g., GST 5%) so line totals + GST match grand total, put that percentage in tax_pct on each taxable line.\n"
        "4. Check arithmetic carefully: for each line, qty * rate - discount + tax should match the line amount, and the sum across all lines must match the invoice total. Never confuse pack sizes like 1kg or 500ml with the line qty.\n"
        "5. Never invent products that are not present in the bill.\n"
    )
    if ocr_text.strip():
        prompt += f"\nDetected OCR text lines:\n{ocr_text.strip()}\n"

    msg: dict = {"role": "user", "content": prompt}
    if images:
        msg["images"] = [base64.b64encode(img).decode("ascii") for img in images[:2]]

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
            return None
        content = resp.json().get("message", {}).get("content", "").strip()
        if not content:
            return None
        return json.loads(content)
    except Exception:
        return None


def _parse_ocr_text_heuristic(ocr_text: str, filename: str) -> dict:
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
        r"(?:grand\s*total|net\s*amount|total\s*amount|bill\s*total|total)\s*[:=\s₹Rs.]*([0-9][0-9,]*\.?\d*)",
        ocr_text,
        re.IGNORECASE,
    )
    supplier_name = ""
    for ln in lines_text[:5]:
        low = ln.lower()
        if any(k in low for k in ("gstin", "invoice", "date", "bill", "tax", "phone", "mob", "qty", "rate")):
            continue
        if len(ln) >= 3 and re.search(r"[A-Za-z]{3,}", ln):
            supplier_name = ln
            break

    parsed_lines = []
    skip_words = ("total", "gst", "cgst", "sgst", "igst", "subtotal", "round", "invoice", "gstin", "date", "qty", "rate", "amount", "discount", "balance", "cash")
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
                parsed_lines.append(
                    {
                        "raw_description": desc,
                        "qty": qty,
                        "rate": rate,
                        "unit": "unit",
                        "discount": "0",
                        "tax_pct": default_tax,
                        "freight": "0",
                        "confidence": 0.78,
                    }
                )

    return _normalize_extracted(
        {
            "invoice_no": inv_match.group(1) if inv_match else "",
            "date": date_match.group(1) if date_match else "",
            "supplier_name": supplier_name,
            "supplier_gstin": gstin_match.group(1) if gstin_match else "",
            "total": total_match.group(1).replace(",", "") if total_match else "0",
            "lines": parsed_lines,
        },
        filename,
        "offline:rapidocr",
    )


def _totals_reconcile(normalized: dict) -> bool:
    lines = normalized.get("lines") or []
    if not lines:
        return False
    try:
        stated = Decimal(str(normalized.get("total") or "0"))
    except Exception:
        return False
    if stated <= 0:
        return True
    computed = sum(
        (
            (Decimal(l["qty"]) * Decimal(l["rate"]) - Decimal(l["discount"]))
            * (Decimal(1) + Decimal(l["tax_pct"]) / Decimal(100))
            + Decimal(l["freight"])
            for l in lines
        ),
        Decimal("0"),
    )
    return abs(computed - stated) <= Decimal("0.50")


def run_offline_ocr(content: bytes, mime: str, filename: str = "") -> dict | None:
    if not offline_ocr_enabled():
        return None
    if not (mime == "application/pdf" or mime.startswith("image/")):
        return None

    pdf_text, images = _extract_images_and_text(content, mime)
    rapid_text = _run_rapidocr_grouped(images)
    combined_text = "\n".join(part for part in (pdf_text, rapid_text) if part).strip()

    models = _list_ollama_models(timeout=1.0)
    text_candidate = None
    if models:
        # Step 1: fast text-grounded extraction when RapidOCR/PDF yielded readable text
        if len(combined_text) >= 40 and len(combined_text.splitlines()) >= 2:
            model_name, _ = _pick_ollama_model(models, require_vision=False)
            if model_name:
                parsed = _call_ollama_extract(model_name, combined_text, images=None)
                if parsed and (parsed.get("lines") or parsed.get("invoice_no")):
                    text_candidate = _normalize_extracted(
                        parsed, filename, f"offline:{model_name}+rapidocr"
                    )
                    if _totals_reconcile(text_candidate):
                        return text_candidate

        # Step 2: vision-grounded extraction for handwritten bills, sparse text, or arithmetic mismatches
        vision_model, has_vision = _pick_ollama_model(models, require_vision=True)
        if vision_model and has_vision and images:
            parsed = _call_ollama_extract(vision_model, combined_text, images=images)
            if parsed and (parsed.get("lines") or parsed.get("invoice_no")):
                vision_candidate = _normalize_extracted(
                    parsed, filename, f"offline:{vision_model}-vision"
                )
                if _totals_reconcile(vision_candidate) or not text_candidate:
                    return vision_candidate

    if text_candidate:
        return text_candidate

    if combined_text:
        heuristic = _parse_ocr_text_heuristic(combined_text, filename)
        if heuristic.get("lines") or heuristic.get("invoice_no") or heuristic.get("supplier_gstin"):
            return heuristic

    return None
