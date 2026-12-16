"use client";

import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  FileSearch,
  Send,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import Link from "next/link";

type ScenarioId = "short-payout" | "mdr-leakage" | "bank-utr";

interface Scenario {
  id: ScenarioId;
  label: string;
  prompt: string;
  steps: string[];
  findingTitle: string;
  findingSummary: string;
  recoveredAmount: string;
  confidence: string;
  paytmAdvantage: string;
}

const SCENARIOS: Scenario[] = [
  {
    id: "short-payout",
    label: "Short Settlement Trace",
    prompt: "Why was Tuesday's Paytm PG settlement short by ₹18,400?",
    steps: [
      "Parsed Paytm Settlement Batch #SET-481 (42 orders, ₹2,48,500 gross)",
      "Cross-referenced HDFC Bank Statement PDF (UTR ending 8421)",
      "Isolated 2 unlinked refund holdbacks (ORD-9042, ORD-9088) + ₹1,120 GST/MDR variance",
    ],
    findingTitle: "Root Cause: 2 Refund Holdbacks + ₹1,120 MDR Variance",
    findingSummary:
      "₹17,280 was held for 2 pending customer refunds; ₹1,120 was over-deducted on RuPay/UPI-linked credit card routing. Dispute packet #DSP-209 drafted.",
    recoveredAmount: "₹18,400",
    confidence: "99.4% semantic match",
    paytmAdvantage: "Paytm-native orders reconcile in 0.4s vs. 4.5 hrs manual CSV VLOOKUP.",
  },
  {
    id: "mdr-leakage",
    label: "MDR & Fee Leakage Audit",
    prompt: "Audit effective MDR & GST deductions across our payment mix this week.",
    steps: [
      "Audited 1,284 transactions across Paytm POS, Paytm PG, and secondary gateways",
      "Compared applied MDR against contracted merchant rate card (1.85% CC / 0% UPI)",
      "Flagged 47 transactions on secondary gateway billed at 2.40% fallback slab",
    ],
    findingTitle: "Silent Fee Leakage Detected on Secondary Gateway",
    findingSummary:
      "47 corporate card transactions were billed at 2.40% instead of 1.85%. Routing this volume to Paytm PG saves ₹14,650/week.",
    recoveredAmount: "₹14,650 / wk",
    confidence: "100% rate-card verified",
    paytmAdvantage: "Shifting 20% more mix to Paytm recovers ₹58,600/month in margin.",
  },
  {
    id: "bank-utr",
    label: "Unstructured Bank PDF Match",
    prompt: "Match 14 unlinked NEFT/IMPS credits in this month's bank PDF.",
    steps: [
      "Extracted 14 unstructured narration lines from ICICI Bank PDF",
      "Matched partial UTRs & split-settlements against pending order batches",
      "Resolved 13/14 credits automatically; flagged 1 duplicate ₹4,200 debit for review",
    ],
    findingTitle: "13/14 Bank Credits Auto-Reconciled + 1 Duplicate Flagged",
    findingSummary:
      "AI semantic matching linked ₹3,84,200 in previously unmapped bank credits and caught a ₹4,200 duplicate chargeback debit.",
    recoveredAmount: "₹4,200",
    confidence: "97.8% fuzzy UTR match",
    paytmAdvantage: "Eliminates end-of-month finance close bottlenecks for Paytm merchants.",
  },
];

export function PaytmAiCopilotDemo() {
  const [activeId, setActiveId] = useState<ScenarioId>("short-payout");
  const [customPrompt, setCustomPrompt] = useState("");
  const [liveAnswer, setLiveAnswer] = useState<string | null>(null);
  const [liveMode, setLiveMode] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const active = SCENARIOS.find((s) => s.id === activeId) ?? SCENARIOS[0];

  async function handleAskLive(e: React.FormEvent) {
    e.preventDefault();
    const q = customPrompt.trim();
    if (!q || loading) return;
    setLoading(true);
    setLiveAnswer(null);
    try {
      const res = await fetch("/api/v1/assistant/demo", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: q }),
      });
      const data = await res.json();
      setLiveAnswer(data.answer || "No response received.");
      setLiveMode(data.mode || "demo");
    } catch {
      setLiveAnswer("Could not reach /api/v1/assistant/demo. Ensure the backend is running on port 8000.");
      setLiveMode("error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section
      id="ai-copilot-demo"
      className="marketing-section"
      style={{ paddingTop: "24px", paddingBottom: "36px" }}
    >
      <div className="marketing-section-heading centered">
        <span
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "6px",
            fontSize: "12px",
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#00BAF2",
            marginBottom: "8px",
          }}
        >
          <Sparkles size={14} /> LIVE AI CORE PREVIEW
        </span>
        <h2>
          Ask the Finance Copilot. <em>Watch AI trace every rupee.</em>
        </h2>
        <p>
          Remove the AI and the product stops working: semantic PDF matching, autonomous MDR
          auditing, and instant dispute drafting—built to win the merchant&apos;s payment mix.
        </p>
      </div>

      <div
        style={{
          maxWidth: "980px",
          margin: "28px auto 0",
          borderRadius: "18px",
          border: "1px solid rgba(0, 46, 110, 0.14)",
          background: "#ffffff",
          boxShadow: "0 18px 45px rgba(0, 46, 110, 0.08)",
          overflow: "hidden",
        }}
      >
        {/* Top bar */}
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "12px",
            padding: "14px 20px",
            background: "linear-gradient(90deg, #002970 0%, #0047AB 100%)",
            color: "#ffffff",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <Bot size={18} color="#00BAF2" />
            <strong style={{ fontSize: "14px", letterSpacing: "0.01em" }}>
              RupeeTrace AI Copilot · Paytm Merchant Engine
            </strong>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
            {SCENARIOS.map((scenario) => {
              const isSelected = scenario.id === active.id;
              return (
                <button
                  key={scenario.id}
                  type="button"
                  onClick={() => setActiveId(scenario.id)}
                  style={{
                    padding: "6px 12px",
                    borderRadius: "999px",
                    fontSize: "12px",
                    fontWeight: 600,
                    cursor: "pointer",
                    border: isSelected
                      ? "1px solid #00BAF2"
                      : "1px solid rgba(255,255,255,0.28)",
                    background: isSelected ? "#00BAF2" : "rgba(255,255,255,0.1)",
                    color: isSelected ? "#002970" : "#ffffff",
                    transition: "all 0.15s ease",
                  }}
                >
                  {scenario.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Body */}
        <div style={{ padding: "22px 24px", display: "grid", gap: "18px" }}>
          {/* Prompt */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "10px",
              padding: "12px 16px",
              borderRadius: "12px",
              background: "#f4f8ff",
              border: "1px solid #dbe7ff",
              fontSize: "14px",
              color: "#0f172a",
              fontWeight: 500,
            }}
          >
            <FileSearch size={17} color="#0047AB" />
            <span>&ldquo;{active.prompt}&rdquo;</span>
          </div>

          {/* AI Reasoning Steps */}
          <div style={{ display: "grid", gap: "8px" }}>
            {active.steps.map((step, idx) => (
              <div
                key={idx}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "10px",
                  fontSize: "13px",
                  color: "#334155",
                }}
              >
                <CheckCircle2 size={15} color="#059669" style={{ flexShrink: 0 }} />
                <span>{step}</span>
              </div>
            ))}
          </div>

          {/* Result Card */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
              gap: "14px",
              padding: "16px",
              borderRadius: "12px",
              background: "#f8fafc",
              border: "1px solid #e2e8f0",
            }}
          >
            <div style={{ gridColumn: "1 / -1" }}>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "8px",
                  fontSize: "14px",
                  fontWeight: 700,
                  color: "#0f172a",
                  marginBottom: "4px",
                }}
              >
                <AlertTriangle size={15} color="#d97706" />
                {active.findingTitle}
              </div>
              <p style={{ fontSize: "13px", color: "#475569", margin: 0, lineHeight: 1.5 }}>
                {active.findingSummary}
              </p>
            </div>

            <div
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                background: "#ffffff",
                border: "1px solid #e2e8f0",
              }}
            >
              <div style={{ fontSize: "11px", color: "#64748b", fontWeight: 600 }}>
                RECOVERABLE / SAVED
              </div>
              <div style={{ fontSize: "18px", fontWeight: 800, color: "#059669" }}>
                {active.recoveredAmount}
              </div>
              <div style={{ fontSize: "11px", color: "#64748b" }}>{active.confidence}</div>
            </div>

            <div
              style={{
                padding: "10px 12px",
                borderRadius: "8px",
                background: "#ffffff",
                border: "1px solid #e2e8f0",
              }}
            >
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "4px",
                  fontSize: "11px",
                  color: "#0047AB",
                  fontWeight: 700,
                }}
              >
                <TrendingUp size={12} /> PAYTM PAYMENT MIX IMPACT
              </div>
              <div style={{ fontSize: "13px", fontWeight: 600, color: "#0f172a", marginTop: "4px" }}>
                {active.paytmAdvantage}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: "16px" }}>
            <Link className="marketing-text-link" href="/app?mode=login">
              Already have an account? Sign in <ArrowRight size={14} />
            </Link>
            <Link className="marketing-button primary" href="/app?mode=signup">
              Launch Live Workspace <ArrowRight size={15} />
            </Link>
          </div>

          {/* Live AI Question Box */}
          <form
            onSubmit={handleAskLive}
            style={{
              display: "flex",
              gap: "10px",
              paddingTop: "12px",
              borderTop: "1px solid #e2e8f0",
            }}
          >
            <input
              type="text"
              value={customPrompt}
              onChange={(e) => setCustomPrompt(e.target.value)}
              placeholder="Ask live AI anything about Paytm settlements, MDR leakage, or bank UTRs..."
              style={{
                flex: 1,
                padding: "10px 14px",
                borderRadius: "10px",
                border: "1px solid #cbd5e1",
                fontSize: "13px",
                outline: "none",
              }}
            />
            <button
              type="submit"
              disabled={loading || !customPrompt.trim()}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "6px",
                padding: "10px 16px",
                borderRadius: "10px",
                border: "none",
                background: "#002970",
                color: "#ffffff",
                fontSize: "13px",
                fontWeight: 600,
                cursor: loading ? "wait" : "pointer",
              }}
            >
              <Send size={14} /> {loading ? "Analyzing..." : "Ask AI"}
            </button>
          </form>

          {liveAnswer && (
            <div
              style={{
                padding: "14px 16px",
                borderRadius: "12px",
                background: "#eff6ff",
                border: "1px solid #bfdbfe",
                fontSize: "13px",
                color: "#0f172a",
                whiteSpace: "pre-wrap",
                lineHeight: 1.55,
              }}
            >
              <div style={{ fontSize: "11px", fontWeight: 700, color: "#1d4ed8", marginBottom: "4px" }}>
                LIVE AI RESPONSE ({liveMode?.toUpperCase()})
              </div>
              {liveAnswer}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
