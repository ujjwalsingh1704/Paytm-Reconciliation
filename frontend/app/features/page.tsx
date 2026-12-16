import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  CircleDollarSign,
  FileSpreadsheet,
  GitCompareArrows,
  MessagesSquare,
  RotateCcw,
  Truck,
} from "lucide-react";
import { MarketingShell, PageIntro } from "@/src/components/marketing/MarketingShell";

export const metadata: Metadata = { title: "Product" };

const features = [
  {
    id: "reconciliation",
    icon: GitCompareArrows,
    label: "01 / Reconciliation",
    title: "See every side of a settlement.",
    text: "Compare order-level rate-card expectations, gateway or courier batch reports, and bank statement credits in integer paise precision.",
    rows: [
      ["Expected net (Rate card)", "₹1,19,743.78"],
      ["Provider reported net", "₹1,01,143.78"],
      ["Bank UTR credited", "₹1,01,143.78"],
    ],
  },
  {
    id: "matching",
    icon: CircleDollarSign,
    label: "02 / Match review",
    title: "Keep uncertain matches in human hands.",
    text: "Tiered deterministic matching checks UTRs, provider aliases, and date windows. Low-confidence candidates stay in Match Review until confirmed.",
    rows: [
      ["Exact UTR match", "100% confidence"],
      ["Composite window candidate", "Needs review"],
      ["Unidentified credit", "Excluded from totals"],
    ],
  },
  {
    id: "refunds",
    icon: RotateCcw,
    label: "03 / Refunds & returns",
    title: "Spot refund leakage before it compounds.",
    text: "Flag duplicate refunds, stuck pending payouts, refunds without return scans, and unreversed COD fees with provider and city breakdowns.",
    rows: [
      ["Duplicate refund flag", "Same order #"],
      ["Stuck pending (>5 days)", "Escalation ready"],
      ["Amount mismatch", "Expected vs issued"],
    ],
  },
  {
    id: "recovery",
    icon: Truck,
    label: "04 / COD & recovery",
    title: "Turn discrepancies into evidence-backed cases.",
    text: "Track cases from Found to Recovered, download JSON evidence packs, and edit dispute drafts—without auto-sending external messages.",
    rows: [
      ["Case workflow", "Found → Approved → Recovered"],
      ["Evidence pack", "Orders + UTR + Rate card"],
      ["Outbound send gate", "Explicit approval required"],
    ],
  },
  {
    id: "reports",
    icon: FileSpreadsheet,
    label: "05 / Reports",
    title: "Preview and schedule audit-ready exports.",
    text: "Filter reconciliation, COD, prepaid, refund, and unmatched bank credit reports by date, export CSV or XLSX, and schedule weekly/monthly runs.",
    rows: [
      ["CSV & Excel export", "Formula-injection safe"],
      ["Scheduled cadence", "Weekly / Monthly"],
      ["Audit log", "Every export recorded"],
    ],
  },
  {
    id: "assistant",
    icon: MessagesSquare,
    label: "06 / Financial assistant",
    title: "Ask questions grounded in backend tools.",
    text: "Query pending COD, delayed batches, courier deductions, and data gaps from any screen—backed strictly by deterministic SQL calculations.",
    rows: [
      ["Calculations", "Deterministic backend only"],
      ["Prompt-injection guard", "Sanitized & policy-checked"],
      ["Missing data", "Disclosed explicitly"],
    ],
  },
  {
    id: "overview",
    icon: BarChart3,
    label: "07 / Overview",
    title: "Understand your cash position in five seconds.",
    text: "See Expected, Received, Pending (not yet due), and Needs Attention totals side by side, with COD vs Prepaid flow splits and weekly risk trends.",
    rows: [
      ["Expected vs Received", "Period comparison"],
      ["Pending vs Delayed", "Separated by T+N due date"],
      ["Data-gap alerts", "Shown above totals"],
    ],
  },
];

export default function FeaturesPage() {
  return (
    <MarketingShell>
      <PageIntro label="PRODUCT WORKSPACE" title="The details behind every rupee, in one workspace.">
        A focused financial operations workspace for Indian e-commerce: deterministic matching, explicit data gaps, and human review where accuracy matters.
      </PageIntro>

      <section className="marketing-feature-list">
        {features.map(({ id, icon: Icon, label, title, text, rows }, index) => (
          <article id={id} className={index % 2 ? "feature-row reverse" : "feature-row"} key={id}>
            <div className="feature-row-copy">
              <span className="feature-row-label">{label}</span>
              <h2>{title}</h2>
              <p>{text}</p>
            </div>
            <div className="feature-row-visual">
              <div className="feature-visual-head">
                <span><Icon size={20} /></span>
                <strong>{label.split(" / ")[1]} Snapshot</strong>
              </div>
              <div className="feature-visual-list">
                {rows.map(([k, v]) => (
                  <div className="feature-visual-item" key={k}>
                    <span>{k}</span>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
            </div>
          </article>
        ))}
      </section>

      <div className="marketing-page-cta">
        <div>
          <h2>Start from the exports you already have.</h2>
          <p>Upload Orders, Settlements, Bank Statements, and Refunds together in Data sources.</p>
        </div>
        <Link className="marketing-button primary" href="/app?mode=signup">
          Open RupeeSutra <ArrowRight size={15} />
        </Link>
      </div>
    </MarketingShell>
  );
}
