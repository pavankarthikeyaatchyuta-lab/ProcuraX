"use client";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import {
  Plus,
  X,
  Check,
  ArrowRight,
  Download,
  ShieldCheck,
} from "lucide-react";
import { Badge, Table } from "./ui";
import { today, useWorkspace, type Row } from "./workspace";
export function ImportWizard({
  api,
  base,
  done,
}: {
  api: (p: string, m?: string, b?: unknown) => Promise<Row>;
  base: string;
  done: () => Promise<void>;
}) {
  const [kind, setKind] = useState("products"),
    [preview, setPreview] = useState<Row | null>(null),
    [mapping, setMapping] = useState<Row>({}),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function upload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const fd = new FormData(e.currentTarget);
      const p = await api(base + "/imports/preview", "POST", fd);
      setPreview(p);
      setMapping(p.mapping);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="wizard">
      <p>
        Imports are atomic: if a row fails validation, nothing is posted. Stable
        source keys prevent duplicate imports.
      </p>
      {!preview ? (
        <form onSubmit={upload}>
          <label>
            Data type
            <select
              name="kind"
              value={kind}
              onChange={(e) => setKind(e.target.value)}
            >
              {[
                "products",
                "suppliers",
                "opening_stock",
                "purchases",
                "sales",
                "returns",
                "adjustments",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <a
            className="text-button"
            href={"/api/v1" + base + "/imports/templates/" + kind}
          >
            <Download size={15} />
            Download CSV template
          </a>
          <label>
            CSV or XLSX
            <input type="file" name="file" accept=".csv,.xlsx" required />
          </label>
          <button className="primary" disabled={busy}>
            {busy ? "Validating…" : "Preview & map columns"}
          </button>
        </form>
      ) : (
        <>
          <Badge>{preview.total_rows} rows</Badge>
          <div className="form-grid">
            {preview.fields.map((f: string) => (
              <label key={f}>
                {f}
                <select
                  value={mapping[f] || ""}
                  onChange={(e) =>
                    setMapping({ ...mapping, [f]: e.target.value })
                  }
                >
                  <option value="">Not mapped</option>
                  {preview.columns.map((c: string) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <Table heads={preview.columns}>
            {preview.preview.slice(0, 5).map((r: Row, i: number) => (
              <tr key={i}>
                {preview.columns.map((c: string) => (
                  <td key={c}>{r[c]}</td>
                ))}
              </tr>
            ))}
          </Table>
          <button
            className="primary"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              setError("");
              try {
                await api(base + `/imports/${preview.id}/commit`, "POST", {
                  mapping,
                });
                await done();
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            Commit validated import
          </button>
        </>
      )}
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
export function DocumentUpload({
  api,
  base,
  consent,
  done,
}: {
  api: (p: string, m?: string, b?: unknown) => Promise<Row>;
  base: string;
  consent: boolean;
  done: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        try {
          await api(base + "/documents", "POST", new FormData(e.currentTarget));
          await done();
        } catch (e) {
          setError((e as Error).message);
        } finally {
          setBusy(false);
        }
      }}
    >
      <div className="info">
        <ShieldCheck size={20} />
        <span>
          <strong>Offline AI OCR & GST e-invoice extraction active.</strong>{" "}
          PDF bills, camera photos, and GST e-invoice JSON are processed locally on-device.
          {!consent && (
            <>
              {" "}
              <Link href="/administration/settings" style={{ textDecoration: "underline", color: "inherit", fontWeight: 600 }}>
                Settings
              </Link>
            </>
          )}
        </span>
      </div>
      <label>
        Supplier invoice · up to 10 MB
        <input
          type="file"
          name="file"
          accept=".json,.pdf,.jpg,.jpeg,.png"
          required
        />
      </label>
      {error && <div className="error">{error}</div>}
      <button className="primary" disabled={busy}>
        {busy ? "Uploading…" : "Upload for verification"}
      </button>
    </form>
  );
}

export function InvoiceReview({
  document: d,
  products,
  suppliers,
  base,
  api,
  done,
}: {
  document: Row;
  products: Row[];
  suppliers: Row[];
  base: string;
  api: (p: string, m?: string, b?: unknown) => Promise<Row>;
  done: (v: Row) => Promise<unknown>;
}) {
  const { branch } = useWorkspace();
  const ocrMeta = d.extracted || {};
  const e =
      d.status === "verified"
        ? [...d.versions].reverse().find((v: Row) => v.verified)?.verified ||
          ocrMeta
        : ocrMeta,
    matchedSupplierId =
      e.supplier_id ||
      suppliers.find(
        (s) =>
          (e.supplier_gstin && s.gstin === e.supplier_gstin) ||
          (e.supplier_name && s.name?.toLowerCase() === e.supplier_name?.toLowerCase()),
      )?.id ||
      (e.supplier_name ? "__new__" : ""),
    [supplierChoice, setSupplierChoice] = useState<string>(matchedSupplierId),
    [newSupplierName, setNewSupplierName] = useState<string>(e.supplier_name || ""),
    [newSupplierGstin, setNewSupplierGstin] = useState<string>(e.supplier_gstin || ""),
    [invoiceDate, setInvoiceDate] = useState<string>(e.date || ""),
    [invoiceTotal, setInvoiceTotal] = useState<string>(
      e.total !== null && e.total !== undefined && e.total !== "" ? String(e.total) : "",
    ),
    [showRawOcr, setShowRawOcr] = useState(false),
    [lines, setLines] = useState<Row[]>(
      e.lines?.length
        ? e.lines.map((l: Row) => ({
            ...l,
            product_id: l.product_id || (l.raw_description ? "__new__" : ""),
            new_name: l.new_name || l.raw_description || "",
            new_sku: l.new_sku || "",
            sell_price: l.sell_price ?? "",
            reorder_level: l.reorder_level ?? "",
            factor: l.factor || 1,
            unit: l.unit || "unit",
            raw_description: l.raw_description || "",
            discount: l.discount || 0,
            tax_pct: l.tax_pct || 0,
            freight: l.freight || 0,
          }))
        : [
            {
              product_id: "__new__",
              new_name: "",
              new_sku: "",
              sell_price: "",
              reorder_level: "",
              raw_description: "",
              qty: 1,
              rate: 0,
              unit: "unit",
              factor: 1,
              discount: 0,
              tax_pct: 0,
              freight: 0,
            },
          ],
    ),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [lineSuggestions, setLineSuggestions] = useState<Record<number, Row[]>>({});
  const update = (i: number, key: string, value: string | boolean) =>
    setLines(lines.map((l, n) => (n === i ? { ...l, [key]: value } : l)));

  // Calculate live reconciled totals across explicit states: VERIFIED / MISMATCH / INCOMPLETE
  const calculatedGrandTotal = lines.reduce((sum, l) => {
    const qty = Number(l.qty) || 0;
    const rate = Number(l.rate) || 0;
    const discount = Number(l.discount) || 0;
    const taxPct = Number(l.tax_pct) || 0;
    const freight = Number(l.freight) || 0;
    const baseAmount = Math.max(0, qty * rate - discount);
    const taxAmount = (baseAmount * taxPct) / 100;
    return sum + baseAmount + taxAmount + freight;
  }, 0);
  const parsedInvoiceTotal =
    invoiceTotal.trim() === "" ? null : Number(invoiceTotal);
  const hasValidStatedTotal =
    parsedInvoiceTotal !== null &&
    Number.isFinite(parsedInvoiceTotal) &&
    parsedInvoiceTotal > 0;
  const totalDifference = hasValidStatedTotal
    ? Math.abs(calculatedGrandTotal - parsedInvoiceTotal)
    : null;
  const liveReconStatus: "VERIFIED" | "MISMATCH" | "INCOMPLETE" =
    !hasValidStatedTotal || lines.length === 0
      ? "INCOMPLETE"
      : totalDifference !== null && totalDifference <= 0.02
        ? "VERIFIED"
        : "MISMATCH";
  const initialReconStatus: string = e.reconciliation?.status || liveReconStatus;
  const skippedPages: number[] = Array.isArray(e.skipped_pages) ? e.skipped_pages : [];
  const failedPages: Array<{ page?: number; error?: string }> = Array.isArray(e.failed_pages) ? e.failed_pages : [];
  const missingDateReview = !invoiceDate || Boolean(e.date_requires_review && invoiceDate === (e.date || ""));
  const missingTotalReview = !hasValidStatedTotal || initialReconStatus === "INCOMPLETE";

  return (
    <div className="review-layout">
      <div className="document-preview">
        {d.mime === "application/json" ? (
          <pre>{JSON.stringify(e.source_json || e, null, 2)}</pre>
        ) : d.mime?.startsWith("image/") ? (
          <img
            src={"/api/v1" + base + `/documents/${d.id}/file?branch_id=${branch}`}
            alt="Original invoice"
            style={{ width: "100%", height: "auto", maxHeight: "100%", objectFit: "contain", borderRadius: "8px" }}
          />
        ) : (
          <iframe
            title="Original invoice"
            src={
              "/api/v1" + base + `/documents/${d.id}/file?branch_id=${branch}`
            }
          />
        )}
      </div>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setError("");
          const values = Object.fromEntries(new FormData(event.currentTarget));
          try {
            await done({
              ...values,
              supplier_id: supplierChoice,
              new_supplier_name: supplierChoice === "__new__" ? newSupplierName : "",
              new_supplier_gstin: supplierChoice === "__new__" ? (newSupplierGstin || null) : null,
              version: d.version,
              lines: lines.map((l) => ({
                product_id: l.product_id || "",
                create_product: l.product_id === "__new__" || !l.product_id,
                new_sku: l.product_id === "__new__" ? (l.new_sku || "") : "",
                new_name: l.product_id === "__new__" ? (l.new_name || l.raw_description || "") : "",
                sell_price:
                  l.product_id === "__new__" && l.sell_price !== "" && l.sell_price !== null
                    ? l.sell_price
                    : null,
                reorder_level:
                  l.product_id === "__new__" && l.reorder_level !== "" && l.reorder_level !== null
                    ? l.reorder_level
                    : null,
                raw_description: l.raw_description,
                qty: l.qty,
                factor: l.factor || 1,
                unit: l.unit || "unit",
                rate: l.rate,
                discount: l.discount || 0,
                tax_pct: l.tax_pct || 0,
                freight: l.freight || 0,
              })),
            });
          } catch (err) {
            setError((err as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        {(ocrMeta.ocr_engine || ocrMeta.processing_mode || ocrMeta.selected_model || Number(ocrMeta.page_count || 0) > 1) && (
          <div style={{ marginBottom: "12px", display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
            {ocrMeta.ocr_engine && <Badge tone="blue">OCR Engine: {ocrMeta.ocr_engine}</Badge>}
            {ocrMeta.processing_mode && <Badge tone="blue">Mode: {ocrMeta.processing_mode}</Badge>}
            {ocrMeta.selected_model && <Badge tone="blue">Vision Model: {ocrMeta.selected_model}</Badge>}
            {Number(ocrMeta.page_count || 0) > 1 && (
              <Badge tone="blue">
                {ocrMeta.processed_pages ?? ocrMeta.page_count}/{ocrMeta.page_count} pages processed
              </Badge>
            )}
            <Badge
              tone={
                liveReconStatus === "VERIFIED"
                  ? "green"
                  : liveReconStatus === "MISMATCH"
                    ? "amber"
                    : "amber"
              }
            >
              Reconciliation: {liveReconStatus}
            </Badge>
            {lines.some((l) => l.product_id === "__new__") && (
              <Badge tone="green">New products will be added to Catalog & Inventory</Badge>
            )}
          </div>
        )}
        {(skippedPages.length > 0 || failedPages.length > 0 || e.truncated_reason) && (
          <div
            role="alert"
            style={{
              marginBottom: "12px",
              padding: "10px 14px",
              background: "#fef2f2",
              border: "1px solid #fecaca",
              borderRadius: "8px",
              fontSize: "12.5px",
              color: "#991b1b",
            }}
          >
            <strong>Page Processing Notice:</strong>{" "}
            {e.truncated_reason && <span>{e.truncated_reason} </span>}
            {skippedPages.length > 0 && (
              <span>Skipped pages: {skippedPages.join(", ")}. </span>
            )}
            {failedPages.length > 0 && (
              <span>
                Failed pages:{" "}
                {failedPages
                  .map((fp) => `Page ${fp.page ?? "?"} (${fp.error || "unreadable"})`)
                  .join("; ")}
                .
              </span>
            )}
          </div>
        )}
        {(missingDateReview || missingTotalReview || e.requires_manual_review) && (
          <div
            style={{
              marginBottom: "12px",
              padding: "10px 14px",
              background: "#fffbeb",
              border: "1px solid #fde68a",
              borderRadius: "8px",
              fontSize: "12.5px",
              color: "#92400e",
            }}
          >
            <strong>Manual Verification Required:</strong>{" "}
            {!invoiceDate && "Invoice date was not reliably extracted and must be entered. "}
            {!hasValidStatedTotal && "Grand total is missing or zero and must be confirmed. "}
            {initialReconStatus === "MISMATCH" && "Extracted totals do not reconcile with line arithmetic."}
          </div>
        )}
        <div className="form-grid">
          <label>
            <span style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap", marginBottom: "4px" }}>
              <span>Supplier</span>
              {e.supplier_name && (
                <span style={{ fontSize: "11px", color: "#2563eb", background: "#eff6ff", padding: "2px 8px", borderRadius: "10px", border: "1px solid #dbeafe", fontWeight: 500 }}>
                  Extracted: {e.supplier_name} {e.supplier_gstin ? `(${e.supplier_gstin})` : ""}
                </span>
              )}
            </span>
            <select
              name="supplier_id"
              required
              value={supplierChoice}
              onChange={(ev) => setSupplierChoice(ev.target.value)}
            >
              <option value="">Map supplier…</option>
              <option value="__new__">
                + Add new supplier{e.supplier_name ? `: ${e.supplier_name}` : ""}
              </option>
              {suppliers.map((s) => (
                <option value={s.id} key={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          {supplierChoice === "__new__" && (
            <>
              <label>
                New supplier name *
                <input
                  value={newSupplierName}
                  onChange={(ev) => setNewSupplierName(ev.target.value)}
                  placeholder="Enter supplier name"
                  required
                />
              </label>
              <label>
                Supplier GSTIN (optional)
                <input
                  value={newSupplierGstin}
                  onChange={(ev) => setNewSupplierGstin(ev.target.value.toUpperCase())}
                  placeholder="e.g. 27AAACM1234A1Z5"
                />
              </label>
            </>
          )}
          <label>
            Invoice number
            <input
              name="invoice_no"
              defaultValue={e.invoice_no || ""}
              required
            />
          </label>
          <label>
            <span style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px" }}>
              <span>Invoice date</span>
              {missingDateReview && (
                <span style={{ fontSize: "11px", color: "#b45309", background: "#fef3c7", padding: "1px 7px", borderRadius: "9999px", fontWeight: 600 }}>
                  Manual verify
                </span>
              )}
            </span>
            <input
              name="date"
              type="date"
              value={invoiceDate}
              onChange={(ev) => setInvoiceDate(ev.target.value)}
              required
            />
          </label>
          <label>
            <span style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "6px" }}>
              <span>Invoice grand total (₹)</span>
              {missingTotalReview && (
                <span style={{ fontSize: "11px", color: "#b45309", background: "#fef3c7", padding: "1px 7px", borderRadius: "9999px", fontWeight: 600 }}>
                  {initialReconStatus}
                </span>
              )}
            </span>
            <input
              name="total"
              type="number"
              step=".01"
              value={invoiceTotal}
              onChange={(ev) => setInvoiceTotal(ev.target.value)}
              required
            />
          </label>
        </div>
        <p className="muted">
          Confirm the exact variant and base-unit conversion. Low-confidence
          fields remain your responsibility to verify.
        </p>
        {lines.map((l, i) => (
          <div className="review-line" key={i}>
            <div className="line-heading">
              <strong>Line {i + 1}</strong>
              {l.page != null && <Badge tone="blue">Page {l.page}</Badge>}
              <Badge tone={l.confidence >= 0.9 ? "green" : "amber"}>
                {l.confidence != null
                  ? `${Math.round(l.confidence * 100)}% parser confidence`
                  : "Manual entry"}
              </Badge>
              <button
                type="button"
                className="icon-button"
                aria-label={`Remove line ${i + 1}`}
                onClick={() => setLines(lines.filter((_, n) => n !== i))}
              >
                <X size={15} />
              </button>
            </div>
            <label>
              Raw description
              <input
                value={l.raw_description}
                onChange={(e) => update(i, "raw_description", e.target.value)}
              />
            </label>
            <label>
              Canonical product
              <select
                value={l.product_id || ""}
                required
                onChange={(e) => {
                  const val = e.target.value;
                  setLines(
                    lines.map((row, n) =>
                      n === i
                        ? {
                            ...row,
                            product_id: val,
                            new_name:
                              val === "__new__" && !row.new_name
                                ? row.raw_description || ""
                                : row.new_name,
                          }
                        : row,
                    ),
                  );
                }}
              >
                <option value="">Confirm product…</option>
                <option value="__new__">
                  + Add as new product to catalog & inventory
                </option>
                {products.map((p) => (
                  <option value={p.id} key={p.id}>
                    {[p.name, p.size, p.variant].filter(Boolean).join(" · ")}
                  </option>
                ))}
              </select>
            </label>
            {l.product_id === "__new__" && (
              <div
                style={{
                  margin: "8px 0 12px",
                  padding: "12px",
                  background: "#f0fdf4",
                  border: "1px solid #bbf7d0",
                  borderRadius: "8px",
                }}
              >
                <div style={{ fontSize: "12px", fontWeight: 700, color: "#15803d", marginBottom: "8px" }}>
                  New Product Registration & Dynamic Inventory Entry
                </div>
                <div className="form-grid">
                  <label>
                    Product name *
                    <input
                      value={l.new_name || l.raw_description || ""}
                      onChange={(e) => update(i, "new_name", e.target.value)}
                      placeholder="Catalog product name"
                      required
                    />
                  </label>
                  <label>
                    SKU (optional)
                    <input
                      value={l.new_sku || ""}
                      onChange={(e) => update(i, "new_sku", e.target.value)}
                      placeholder="Auto-generated if blank"
                    />
                  </label>
                  <label>
                    Base unit
                    <input
                      value={l.unit || "unit"}
                      onChange={(e) => update(i, "unit", e.target.value)}
                      placeholder="packet / kg / L / unit"
                    />
                  </label>
                  <label>
                    Selling price (₹, optional)
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={l.sell_price ?? ""}
                      onChange={(e) => update(i, "sell_price", e.target.value)}
                      placeholder="Retail price per base unit"
                    />
                  </label>
                  <label>
                    Reorder level (optional)
                    <input
                      type="number"
                      step="1"
                      min="0"
                      value={l.reorder_level ?? ""}
                      onChange={(e) => update(i, "reorder_level", e.target.value)}
                      placeholder="Minimum stock alert threshold"
                    />
                  </label>
                </div>
              </div>
            )}
            <div style={{ margin: "6px 0 10px" }}>
              <button
                type="button"
                className="text-button"
                style={{ fontSize: "12px", color: "#2563eb", fontWeight: 600, padding: "2px 0" }}
                onClick={async () => {
                  try {
                    const suggestions = await api(
                      base +
                        "/products/match/suggest?text=" +
                        encodeURIComponent(l.raw_description),
                    );
                    setLineSuggestions((prev) => ({
                      ...prev,
                      [i]: (suggestions as unknown as Row[]) || [],
                    }));
                  } catch (err) {
                    setError((err as Error).message);
                  }
                }}
              >
                Suggest a mapping
              </button>
              {lineSuggestions[i] && lineSuggestions[i].length > 0 && (
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "6px" }}>
                  <span style={{ fontSize: "11px", color: "#64748b", alignSelf: "center" }}>Click to map:</span>
                  {lineSuggestions[i].map((s: Row) => (
                    <button
                      key={s.product_id || s.name}
                      type="button"
                      onClick={() => update(i, "product_id", s.product_id || "")}
                      style={{
                        background: l.product_id === s.product_id ? "#2563eb" : "#eff6ff",
                        color: l.product_id === s.product_id ? "#ffffff" : "#2563eb",
                        border: "1px solid #bfdbfe",
                        borderRadius: "14px",
                        padding: "3px 10px",
                        fontSize: "11.5px",
                        cursor: "pointer",
                        fontWeight: 500,
                      }}
                    >
                      {s.name || s.product_id} ({Math.round((s.confidence || 0) * 100)}%)
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="form-grid">
              {[
                ["qty", "Invoice quantity"],
                ["factor", "Base units / invoice unit"],
                ["rate", "Rate / invoice unit (₹)"],
                ["discount", "Line discount (₹)"],
                ["tax_pct", "GST %"],
                ["freight", "Allocated freight (₹)"],
              ].map(([key, label]) => (
                <label key={key}>
                  {label}
                  <input
                    type="number"
                    step="any"
                    value={l[key]}
                    onChange={(e) => update(i, key, e.target.value)}
                    required
                  />
                </label>
              ))}
            </div>
          </div>
        ))}
        <button
          type="button"
          className="secondary"
          onClick={() =>
            setLines([
              ...lines,
              {
                product_id: "",
                raw_description: "",
                qty: 1,
                rate: 0,
                factor: 1,
                unit: "unit",
                discount: 0,
                tax_pct: 0,
                freight: 0,
              },
            ])
          }
        >
          <Plus size={15} />
          Add line
        </button>

        {/* Live Arithmetic Reconciliation Summary */}
        <div
          style={{
            margin: "18px 0 10px",
            padding: "14px 18px",
            background:
              liveReconStatus === "VERIFIED"
                ? "#f0fdf4"
                : liveReconStatus === "MISMATCH"
                  ? "#fef2f2"
                  : "#fefce8",
            border: `1px solid ${
              liveReconStatus === "VERIFIED"
                ? "#bbf7d0"
                : liveReconStatus === "MISMATCH"
                  ? "#fecaca"
                  : "#fef08a"
            }`,
            borderRadius: "10px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "10px",
          }}
        >
          <div>
            <div
              style={{
                fontSize: "11px",
                fontWeight: 700,
                textTransform: "uppercase",
                letterSpacing: "0.04em",
                color:
                  liveReconStatus === "VERIFIED"
                    ? "#15803d"
                    : liveReconStatus === "MISMATCH"
                      ? "#b91c1c"
                      : "#a16207",
              }}
            >
              Reconciliation Status: {liveReconStatus}
            </div>
            <div style={{ fontSize: "13px", color: "#334155", marginTop: "2px" }}>
              Calculated Lines Total: <strong>₹{calculatedGrandTotal.toFixed(2)}</strong>
              {hasValidStatedTotal ? (
                <span style={{ marginLeft: "12px", color: "#64748b" }}>
                  Invoice Stated Total: <strong>₹{parsedInvoiceTotal!.toFixed(2)}</strong>
                </span>
              ) : (
                <span style={{ marginLeft: "12px", color: "#b45309" }}>
                  Invoice Stated Total: <strong>Missing / Requires Entry</strong>
                </span>
              )}
            </div>
          </div>
          <div
            style={{
              fontSize: "12px",
              fontWeight: 600,
              color:
                liveReconStatus === "VERIFIED"
                  ? "#15803d"
                  : liveReconStatus === "MISMATCH"
                    ? "#b91c1c"
                    : "#a16207",
            }}
          >
            {liveReconStatus === "VERIFIED"
              ? "Totals match source document within ₹0.02 tolerance"
              : liveReconStatus === "MISMATCH" && totalDifference !== null
                ? `Mismatch: ₹${totalDifference.toFixed(2)} difference`
                : "Incomplete: enter grand total & confirm lines"}
          </div>
        </div>

        {(ocrMeta.raw_ocr_text || ocrMeta.ai_structured) && (
          <div style={{ margin: "12px 0 14px", border: "1px solid #e2e8f0", borderRadius: "8px", overflow: "hidden" }}>
            <button
              type="button"
              onClick={() => setShowRawOcr((v) => !v)}
              style={{
                width: "100%",
                textAlign: "left",
                padding: "10px 14px",
                background: "#f8fafc",
                border: "none",
                fontSize: "12.5px",
                fontWeight: 600,
                color: "#334155",
                cursor: "pointer",
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>Original OCR Output vs AI Structured Comparison</span>
              <span>{showRawOcr ? "Hide" : "Show"}</span>
            </button>
            {showRawOcr && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px", padding: "12px", background: "#ffffff" }}>
                <div>
                  <div style={{ fontSize: "11px", fontWeight: 700, color: "#475569", marginBottom: "6px" }}>
                    RAW OCR TEXT (UNMODIFIED)
                  </div>
                  <pre style={{ margin: 0, maxHeight: "220px", overflow: "auto", fontSize: "11.5px", background: "#f8fafc", padding: "8px", borderRadius: "6px", whiteSpace: "pre-wrap" }}>
                    {ocrMeta.raw_ocr_text || "(No raw OCR text captured for this format)"}
                  </pre>
                </div>
                <div>
                  <div style={{ fontSize: "11px", fontWeight: 700, color: "#475569", marginBottom: "6px" }}>
                    AI / PARSER STRUCTURED OUTPUT
                  </div>
                  <pre style={{ margin: 0, maxHeight: "220px", overflow: "auto", fontSize: "11.5px", background: "#f8fafc", padding: "8px", borderRadius: "6px", whiteSpace: "pre-wrap" }}>
                    {JSON.stringify(ocrMeta.ai_structured || { supplier_name: ocrMeta.supplier_name, invoice_no: ocrMeta.invoice_no, date: ocrMeta.date, total: ocrMeta.total, lines: ocrMeta.lines }, null, 2)}
                  </pre>
                </div>
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        <button className="primary" disabled={busy || !lines.length}>
          {busy ? "Verifying…" : "Verify & record purchase"}
          <Check size={16} />
        </button>
      </form>
    </div>
  );
}
