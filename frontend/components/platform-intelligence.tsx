"use client";
import Link from "next/link";
import { useState, useEffect } from "react";
import { useRealtime } from "./realtime-provider";
import {
  ShieldAlert,
  Sparkles,
  Bot,
  Plus,
  Send,
  RefreshCw,
  TrendingUp,
} from "lucide-react";
import {
  useResource,
  useWorkspace,
  money,
  type Row,
} from "./workspace";
import {
  DataTable,
  Button,
} from "./ui";

// =================================================================
// Page 6: Profit Leak Detector Component (Spec Match)
// =================================================================
export function ProfitLeakDetector() {
  const w = useWorkspace();
  const resource = useResource(w.business ? "/profit-leaks" : null);
  const { client } = useRealtime();
  const [tab, setTab] = useState<"price_alerts" | "margin_risks">("price_alerts");

  useEffect(() => {
    if (!client) return;
    const unsub = client.subscribe(() => {
      resource.reload();
    });
    return unsub;
  }, [client, resource]);

  const allLeaks = Array.isArray(resource.data?.leaks) ? resource.data.leaks : [];
  const priceAlerts = allLeaks.filter((l: any) =>
    ["unpassed_cost_increase", "supplier_variance"].includes(l.category),
  );
  const marginRisks = allLeaks.filter((l: any) =>
    ["below_cost", "margin_compression"].includes(l.category),
  );
  const totalMonthlyLeakage = Number(resource.data?.total_monthly_leakage_rupees || 0);

  return (
    <div className="profit-leaks-page">
      <div className="overview-header" style={{ marginBottom: "20px" }}>
        <div>
          <h1 className="overview-title">Profit Leak Detector</h1>
          <p className="overview-subtitle">
            Real-time margin & purchase cost anomaly detection{totalMonthlyLeakage > 0 ? ` — Est. ${money(totalMonthlyLeakage)}/month at risk` : ""}.
          </p>
        </div>
        <div className="overview-header-actions">
          <Button variant="ghost" onClick={resource.reload}>
            <RefreshCw size={15} />
            Recalculate
          </Button>
        </div>
      </div>

      {resource.data?.distinction_note && (
        <div
          style={{
            marginBottom: "14px",
            padding: "10px 14px",
            background: "#f8fafc",
            border: "1px solid #e2e8f0",
            borderRadius: "8px",
            fontSize: "12.5px",
            color: "#475569",
          }}
        >
          {resource.data.distinction_note}
        </div>
      )}

      <div className="card-panel">
        <div style={{ display: "flex", gap: "8px", borderBottom: "1px solid #e2e8f0", paddingBottom: "12px", marginBottom: "16px" }}>
          <button
            type="button"
            className={"pill-nav-item " + (tab === "price_alerts" ? "active" : "")}
            onClick={() => setTab("price_alerts")}
          >
            Price Alerts ({priceAlerts.length})
          </button>
          <button
            type="button"
            className={"pill-nav-item " + (tab === "margin_risks" ? "active" : "")}
            onClick={() => setTab("margin_risks")}
          >
            Margin Risks ({marginRisks.length})
          </button>
        </div>

        {tab === "price_alerts" && (
          priceAlerts.length > 0 ? (
            <DataTable
              rows={priceAlerts}
              searchable={false}
              columns={[
                {
                  key: "name",
                  label: "Product",
                  render: (r) => (
                    <div>
                      <strong>{r.name}</strong>
                      <div style={{ fontSize: "12px", color: "#64748b" }}>{r.explanation}</div>
                    </div>
                  ),
                },
                {
                  key: "prev_cost",
                  label: "Benchmark / Prev",
                  numeric: true,
                  render: (r) => money(r.prev_cost ?? r.cheapest_cost ?? 0),
                },
                {
                  key: "unit_cost",
                  label: "Latest Cost",
                  numeric: true,
                  render: (r) => <strong>{money(r.unit_cost ?? 0)}</strong>,
                },
                {
                  key: "estimated_monthly_loss",
                  label: "Est. Monthly Leak",
                  numeric: true,
                  render: (r) =>
                    r.estimated_monthly_loss != null ? (
                      <span style={{ color: "#ef4444", fontWeight: 700 }}>
                        {money(r.estimated_monthly_loss)}
                      </span>
                    ) : (
                      <span style={{ fontSize: "12px", color: "#64748b" }}>
                        {r.unit_leak != null ? `₹${Number(r.unit_leak).toFixed(2)}/unit` : "N/A"} · Insufficient sales history
                      </span>
                    ),
                },
                {
                  key: "severity",
                  label: "Impact",
                  render: (r) =>
                    r.severity === "high" || r.severity === "critical" ? (
                      <span style={{ color: "#ef4444", fontWeight: 700, fontSize: "12px", background: "#fef2f2", padding: "3px 8px", borderRadius: "9999px" }}>
                        ● {r.severity}
                      </span>
                    ) : (
                      <span style={{ color: "#d97706", fontWeight: 700, fontSize: "12px", background: "#fffbeb", padding: "3px 8px", borderRadius: "9999px" }}>
                        ● {r.severity || "medium"}
                      </span>
                    ),
                },
              ]}
            />
          ) : (
            <div style={{ padding: "40px 20px", textAlign: "center", color: "#64748b" }}>
              <ShieldAlert size={32} style={{ margin: "0 auto 10px", color: "#10b981" }} />
              <h4 style={{ margin: "0 0 4px", color: "#0f172a" }}>No Supplier Price Hikes Detected</h4>
              <p style={{ fontSize: "13px", margin: 0 }}>
                {resource.data?.history_status === "no_purchases"
                  ? "Verify supplier invoices to track purchase cost spikes and multi-supplier price discrepancies."
                  : "All recent supplier purchase rates remain within historical cost benchmarks."}
              </p>
            </div>
          )
        )}

        {tab === "margin_risks" && (
          marginRisks.length > 0 ? (
            <DataTable
              rows={marginRisks}
              searchable={false}
              columns={[
                {
                  key: "name",
                  label: "Product",
                  render: (r) => (
                    <div>
                      <strong>{r.name}</strong>
                      <div style={{ fontSize: "12px", color: "#64748b" }}>{r.remedy || r.explanation}</div>
                    </div>
                  ),
                },
                {
                  key: "unit_cost",
                  label: "Purchase Cost",
                  numeric: true,
                  render: (r) => money(r.unit_cost ?? 0),
                },
                {
                  key: "sell_price",
                  label: "Selling Price",
                  numeric: true,
                  render: (r) => <strong>{money(r.sell_price ?? 0)}</strong>,
                },
                {
                  key: "margin_pct",
                  label: "Gross Margin",
                  numeric: true,
                  render: (r) => (
                    <span style={{ color: Number(r.margin_pct) <= 0 ? "#ef4444" : "#d97706", fontWeight: 700 }}>
                      {r.margin_pct}%
                    </span>
                  ),
                },
                {
                  key: "estimated_monthly_loss",
                  label: "Monthly Impact",
                  numeric: true,
                  render: (r) =>
                    r.estimated_monthly_loss != null ? (
                      <strong>{money(r.estimated_monthly_loss)}</strong>
                    ) : (
                      <span style={{ fontSize: "12px", color: "#64748b" }}>
                        {r.unit_leak != null ? `₹${Number(r.unit_leak).toFixed(2)}/unit` : "N/A"} · Insufficient sales history
                      </span>
                    ),
                },
              ]}
            />
          ) : (
            <div style={{ padding: "40px 20px", textAlign: "center", color: "#64748b" }}>
              <TrendingUp size={32} style={{ margin: "0 auto 10px", color: "#10b981" }} />
              <h4 style={{ margin: "0 0 4px", color: "#0f172a" }}>No Negative Margin Risks Detected</h4>
              <p style={{ fontSize: "13px", margin: 0 }}>
                No items are currently selling below verified purchase cost or showing margin compression.
              </p>
            </div>
          )
        )}
      </div>
    </div>
  );
}

// =================================================================
// Page 7: Local Market Demand Intelligence Component (Spec Match)
// =================================================================
export function LocalDemandIntelligence() {
  const w = useWorkspace();
  const resource = useResource(w.business ? "/local-demand" : null);
  const { client } = useRealtime();
  const [tab, setTab] = useState<"requests" | "indicators" | "opportunities">("requests");
  const [modalOpen, setModalOpen] = useState(false);
  const [formData, setFormData] = useState({
    product_name: "",
    brand: "",
    variant: "",
    category: "General",
    request_count: 1,
    requested_qty: "1",
    estimated_sell_price: "",
    customer_notes: "",
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!client) return;
    const unsub = client.subscribe(() => {
      resource.reload();
    });
    return unsub;
  }, [client, resource]);

  const liveRequests = Array.isArray(resource.data?.requests) ? resource.data.requests : [];
  const liveOpportunities = Array.isArray(resource.data?.opportunities) ? resource.data.opportunities : [];
  const liveSignals = Array.isArray(resource.data?.seasonal_signals)
    ? resource.data.seasonal_signals
    : Array.isArray(resource.data?.market_signals)
      ? resource.data.market_signals
      : [];

  return (
    <div className="local-demand-page">
      <div className="overview-header" style={{ marginBottom: "20px" }}>
        <div>
          <h1 className="overview-title">Local Market Demand</h1>
          <p className="overview-subtitle">
            Discover what customers are asking for and potential opportunities.
          </p>
        </div>
        <div className="overview-header-actions">
          <button
            type="button"
            className="upload-invoice-btn"
            onClick={() => setModalOpen(true)}
          >
            <Plus size={15} />
            Log Customer Request
          </button>
        </div>
      </div>

      <div className="card-panel">
        <div style={{ display: "flex", gap: "8px", borderBottom: "1px solid #e2e8f0", paddingBottom: "12px", marginBottom: "16px" }}>
          <button
            type="button"
            className={"pill-nav-item " + (tab === "requests" ? "active" : "")}
            onClick={() => setTab("requests")}
          >
            Customer Requests ({liveRequests.length})
          </button>
          <button
            type="button"
            className={"pill-nav-item " + (tab === "indicators" ? "active" : "")}
            onClick={() => setTab("indicators")}
          >
            Market Indicators ({liveSignals.length})
          </button>
          <button
            type="button"
            className={"pill-nav-item " + (tab === "opportunities" ? "active" : "")}
            onClick={() => setTab("opportunities")}
          >
            Opportunities ({liveOpportunities.length})
          </button>
        </div>

        {tab === "requests" && (
          liveRequests.length > 0 ? (
            <DataTable
              rows={liveRequests}
              searchable={false}
              columns={[
                {
                  key: "product_name",
                  label: "Requested Product",
                  render: (r) => <strong>{r.product_name}</strong>,
                },
                {
                  key: "category",
                  label: "Category",
                  render: (r) => (
                    <span style={{ fontSize: "12px", background: "#f1f5f9", padding: "3px 8px", borderRadius: "4px" }}>
                      {r.category || "General"}
                    </span>
                  ),
                },
                {
                  key: "request_count",
                  label: "Inquiries",
                  numeric: true,
                  render: (r) => <strong>{r.request_count}</strong>,
                },
                {
                  key: "status",
                  label: "Status",
                  render: (r) => (
                    <span style={{ color: "#10b981", fontWeight: 700, fontSize: "12px", background: "#ecfdf5", padding: "3px 10px", borderRadius: "9999px" }}>
                      {r.status || "Logged"}
                    </span>
                  ),
                },
              ]}
            />
          ) : (
            <div style={{ padding: "40px 20px", textAlign: "center", color: "#64748b" }}>
              <Sparkles size={32} style={{ margin: "0 auto 10px", color: "#94a3b8" }} />
              <h4 style={{ margin: "0 0 4px", color: "#0f172a" }}>No Customer Requests Logged Yet</h4>
              <p style={{ fontSize: "13px", margin: "0 0 16px" }}>
                Capture customer inquiries for products you do not stock to identify high-margin new opportunities.
              </p>
              <button
                type="button"
                className="upload-invoice-btn"
                onClick={() => setModalOpen(true)}
              >
                Log First Customer Request
              </button>
            </div>
          )
        )}

        {tab === "indicators" && (
          <div style={{ padding: "8px 0" }}>
            {liveSignals.length > 0 ? (
              <DataTable
                rows={liveSignals.map((s: any) => ({
                  indicator: s.title || s.indicator,
                  category: s.category || "Retail",
                  impact: s.impact_multiplier ? `${s.impact_multiplier}x demand` : (s.impact_summary || s.impact || "Active"),
                  source: s.source || "Recorded Market Signal",
                }))}
                searchable={false}
                columns={[
                  { key: "indicator", label: "Market Indicator", render: (i) => <strong>{i.indicator}</strong> },
                  { key: "category", label: "Affected Category" },
                  { key: "impact", label: "Demand Surge", render: (i) => <span style={{ color: "#10b981", fontWeight: 700 }}>{i.impact}</span> },
                  { key: "source", label: "Evidence Source" },
                ]}
              />
            ) : (
              <div style={{ padding: "40px 20px", textAlign: "center", color: "#64748b" }}>
                <Sparkles size={32} style={{ margin: "0 auto 10px", color: "#94a3b8" }} />
                <h4 style={{ margin: "0 0 4px", color: "#0f172a" }}>No Local Market Signals Recorded</h4>
                <p style={{ fontSize: "13px", margin: 0 }}>
                  {resource.data?.local_network?.cross_shop_network_note || "Seasonal or neighborhood market signals added to your workspace will appear here."}
                </p>
              </div>
            )}
          </div>
        )}

        {tab === "opportunities" && (
          <div style={{ padding: "8px 0" }}>
            {liveOpportunities.length > 0 ? (
              <DataTable
                rows={liveOpportunities}
                searchable={false}
                columns={[
                  { key: "product_name", label: "Opportunity Item", render: (o) => <strong>{o.product_name}</strong> },
                  { key: "category", label: "Category", render: (o) => o.category || "General" },
                  { key: "opportunity_score", label: "Score", render: (o) => <span style={{ color: "#2563eb", fontWeight: 700 }}>★ {o.opportunity_score}/100</span> },
                  {
                    key: "priority",
                    label: "Priority",
                    render: (o) => (
                      <span style={{
                        fontSize: "12px",
                        fontWeight: 600,
                        textTransform: "capitalize",
                        color: o.priority === "high" ? "#dc2626" : o.priority === "medium" ? "#d97706" : "#2563eb",
                        background: o.priority === "high" ? "#fef2f2" : o.priority === "medium" ? "#fffbeb" : "#eff6ff",
                        padding: "3px 8px",
                        borderRadius: "4px"
                      }}>
                        {o.priority || "Normal"}
                      </span>
                    ),
                  },
                  { key: "action_summary", label: "Suggested Action", render: (o) => o.action_summary || o.recommendation || "Trial stocking recommended" },
                ]}
              />
            ) : (
              <div style={{ padding: "40px 20px", textAlign: "center", color: "#64748b" }}>
                <Sparkles size={32} style={{ margin: "0 auto 10px", color: "#94a3b8" }} />
                <h4 style={{ margin: "0 0 4px", color: "#0f172a" }}>Opportunities Calculated from Customer Demand</h4>
                <p style={{ fontSize: "13px", margin: 0 }}>
                  As shoppers ask for unstocked products, AI scores frequency, margins, and trial quantities here.
                </p>
              </div>
            )}
          </div>
        )}
      </div>

      {modalOpen && (
        <div className="modal-overlay">
          <div className="modal-box" style={{ maxWidth: "440px" }}>
            <h3 style={{ marginBottom: "16px", fontSize: "18px" }}>Log Customer Request</h3>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setSaving(true);
                try {
                  const payload = {
                    product_name: formData.product_name,
                    category: formData.category || "Staples & Grains",
                    request_count: Number(formData.request_count) || 1,
                    requested_qty: Number(formData.requested_qty) || 1,
                    estimated_sell_price: formData.estimated_sell_price ? Number(formData.estimated_sell_price) : null,
                    customer_notes: formData.customer_notes || "",
                  };
                  await w.api("/local-demand/requests", "POST", payload);
                  w.setNotice(`Customer demand request logged for ${formData.product_name}.`);
                  setModalOpen(false);
                  resource.reload();
                } catch (err: any) {
                  w.setNotice(err.message || "Failed to log");
                } finally {
                  setSaving(false);
                }
              }}
              style={{ display: "flex", flexDirection: "column", gap: "12px" }}
            >
              <label>
                Product Name *
                <input
                  required
                  placeholder="e.g. Organic Mustard Oil 1L, Bournvita 500g"
                  value={formData.product_name}
                  onChange={(e) => setFormData({ ...formData, product_name: e.target.value })}
                />
              </label>

              <label>
                Category
                <select
                  value={formData.category}
                  onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                >
                  <option value="Staples & Grains">Staples & Grains</option>
                  <option value="Dairy & Beverages">Dairy & Beverages</option>
                  <option value="Snacks & Bakery">Snacks & Bakery</option>
                  <option value="Personal Care">Personal Care</option>
                  <option value="General Retail">General Retail</option>
                </select>
              </label>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
                <label>
                  Customer Inquiries
                  <input
                    type="number"
                    min="1"
                    value={formData.request_count}
                    onChange={(e) => setFormData({ ...formData, request_count: Number(e.target.value) })}
                  />
                </label>
                <label>
                  Est. Selling Price (₹)
                  <input
                    type="number"
                    step="0.01"
                    placeholder="Optional"
                    value={formData.estimated_sell_price}
                    onChange={(e) => setFormData({ ...formData, estimated_sell_price: e.target.value })}
                  />
                </label>
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "8px" }}>
                <Button variant="secondary" onClick={() => setModalOpen(false)}>Cancel</Button>
                <Button type="submit" disabled={saving}>{saving ? "Saving..." : "Save Request"}</Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// =================================================================
// Page 8: Grounded AI Business Assistant Component (Spec Match)
// =================================================================
export function AIBusinessAssistant() {
  const w = useWorkspace();
  const [inputQuery, setInputQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<
    Array<{
      sender: "user" | "assistant";
      text: string;
      items?: string[];
      evidence?: any;
      citations?: string[];
      action_link?: string;
    }>
  >([
    {
      sender: "assistant",
      text: "Hello! I am your AI Procurement & Business Assistant, strictly grounded in your verified store records. Ask me anything about low stock, price hikes, supplier quotes, or customer demand in English, Telugu, or Hindi.",
    },
  ]);

  async function handleSend(queryText: string) {
    if (!queryText.trim() || loading) return;
    const userMsg = queryText;
    setInputQuery("");
    setMessages((prev) => [...prev, { sender: "user", text: userMsg }]);
    setLoading(true);

    try {
      const res = await w.api("/assistant/ask", "POST", { query: userMsg });
      setMessages((prev) => [
        ...prev,
        {
          sender: "assistant",
          text: res.response || "Based on your store records, here is the verified assessment:",
          evidence: res.evidence,
          citations: res.citations,
          action_link: res.action_link,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          sender: "assistant",
          text: "I could not retrieve records for that question: " + (err.message || "Service unavailable"),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="assistant-page">
      <div className="overview-header" style={{ marginBottom: "20px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "4px" }}>
            <h1 className="overview-title" style={{ margin: 0 }}>AI Business Assistant</h1>
            <span className="assistant-grounded-pill">
              ● Record-Grounded Mode
            </span>
          </div>
          <p className="overview-subtitle">
            Ask questions about your purchases, stock, sales and demand.
          </p>
        </div>
      </div>

      <div className="card-panel" style={{ minHeight: "420px", display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
        {/* Chat History */}
        <div className="chat-messages" style={{ padding: "10px 0 20px" }}>
          {messages.map((m, idx) => (
            <div key={idx}>
              {m.sender === "user" ? (
                <div className="chat-bubble-user">
                  {m.text}
                </div>
              ) : (
                <div className="chat-bubble-bot">
                  <div style={{ display: "flex", alignItems: "flex-start", gap: "10px", marginBottom: "10px" }}>
                    <div style={{ width: "24px", height: "24px", minWidth: "24px", borderRadius: "50%", background: "#eff6ff", color: "#2563eb", display: "flex", alignItems: "center", justifyContent: "center", marginTop: "2px" }}>
                      <Bot size={14} />
                    </div>
                    <div style={{ flex: 1, fontSize: "14px", lineHeight: 1.6, color: "#1e293b" }}>
                      {m.text}
                    </div>
                  </div>

                  {/* Evidence View */}
                  {m.evidence && (
                    <div style={{ margin: "10px 0", padding: "10px 14px", background: "#f8fafc", borderRadius: "8px", border: "1px solid #e2e8f0", fontSize: "12.5px" }}>
                      <div style={{ fontWeight: 600, color: "#475569", marginBottom: "6px", textTransform: "uppercase", fontSize: "11px", letterSpacing: "0.5px" }}>
                        Verified Store Evidence
                      </div>
                      {Array.isArray(m.evidence) ? (
                        <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                          {m.evidence.map((ev: any, i: number) => (
                            <div key={i} style={{ display: "flex", justifyContent: "space-between", borderBottom: i < m.evidence.length - 1 ? "1px solid #edf2f7" : "none", paddingBottom: "4px" }}>
                              <span style={{ fontWeight: 600, color: "#0f172a" }}>{ev.Product || ev.product || ev.Name || Object.values(ev)[0]}</span>
                              <span style={{ color: "#2563eb", fontWeight: 500 }}>{ev["Current Stock"] || ev["Suggested Reorder"] || ev["Best Rate"] || Object.values(ev)[1] || ""}</span>
                            </div>
                          ))}
                        </div>
                      ) : typeof m.evidence === "object" ? (
                        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: "8px" }}>
                          {Object.entries(m.evidence).map(([k, v]: [string, any], i: number) => (
                            <div key={i} style={{ background: "#ffffff", padding: "6px 10px", borderRadius: "6px", border: "1px solid #e2e8f0" }}>
                              <div style={{ fontSize: "11px", color: "#64748b" }}>{k}</div>
                              <div style={{ fontWeight: 600, color: "#0f172a", fontSize: "13px" }}>{String(v)}</div>
                            </div>
                          ))}
                        </div>
                      ) : null}
                    </div>
                  )}

                  {/* Citations */}
                  {Array.isArray(m.citations) && m.citations.length > 0 && (
                    <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap", margin: "6px 0 10px" }}>
                      <span style={{ fontSize: "11px", color: "#64748b" }}>Citations:</span>
                      {m.citations.map((c: string, ci: number) => (
                        <span key={ci} style={{ fontSize: "11px", background: "#ecfdf5", color: "#059669", padding: "2px 8px", borderRadius: "9999px", fontWeight: 500 }}>
                          ✓ {c}
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="chat-action-pills">
                    <Link href={m.action_link || "/purchasing/planner"} className="chat-action-btn">
                      View In System
                    </Link>
                    <button
                      type="button"
                      className="chat-action-btn"
                      onClick={() => handleSend("Explain this calculation in detail")}
                    >
                      Explain Details
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
          {loading && (
            <div className="chat-bubble-bot" style={{ color: "#64748b" }}>
              Consulting verified business records...
            </div>
          )}
        </div>

        {/* Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend(inputQuery);
          }}
          style={{
            display: "flex",
            alignItems: "center",
            gap: "10px",
            background: "#f8fafc",
            border: "1px solid #e2e8f0",
            borderRadius: "9999px",
            padding: "6px 8px 6px 18px",
          }}
        >
          <input
            style={{
              border: "none",
              background: "transparent",
              outline: "none",
              padding: 0,
              minHeight: "auto",
              fontSize: "13.5px",
              color: "#0f172a",
              flex: 1,
            }}
            placeholder="Ask something about your business..."
            value={inputQuery}
            onChange={(e) => setInputQuery(e.target.value)}
          />
          <button
            type="submit"
            aria-label="Send question"
            disabled={loading || !inputQuery.trim()}
            style={{
              width: "36px",
              height: "36px",
              borderRadius: "50%",
              background: "#2563eb",
              border: "none",
              color: "#ffffff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              cursor: "pointer",
            }}
          >
            <Send size={15} />
          </button>
        </form>
      </div>
    </div>
  );
}