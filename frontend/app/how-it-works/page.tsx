import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Banknote, FileCheck2, GitCompareArrows, ScanSearch, ShieldCheck } from "lucide-react";
import { Eyebrow, MarketingShell, PageIntro } from "@/src/components/marketing/MarketingShell";

export const metadata: Metadata = { title: "How it works" };

const steps = [
  { number: "01", icon: FileCheck2, title: "Upload all source documents together", text: "Upload store orders, payment gateway settlements, courier COD remittances, refunds, and bank statements in CSV, Excel, or PDF format. Files are sorted in dependency order automatically." },
  { number: "02", icon: ScanSearch, title: "Normalize columns & flag data gaps", text: "Map columns once with versioned templates. RupeeSutra checks for missing rate cards, stale syncs, duplicate file hashes, and low-confidence PDF extractions before calculating totals." },
  { number: "03", icon: GitCompareArrows, title: "Run 3-way or 4-way comparison", text: "Line up expected net payouts (from your active rate card), provider-reported settlements or remittances, and actual bank credits linked by UTR or batch reference." },
  { number: "04", icon: Banknote, title: "Review unmatched credits & anomalies", text: "Inspect unmatched bank credits, duplicate refunds, and lower-confidence match candidates in Match Review. Ambiguous lines are never auto-confirmed." },
  { number: "05", icon: ShieldCheck, title: "Track recovery with evidence & audit trail", text: "Confirmed shortfalls and delayed payouts open traceable recovery cases with order references, downloadable evidence packs, and editable dispute drafts." },
];

export default function HowItWorksPage() {
  return (
    <MarketingShell>
      <PageIntro label="HOW IT WORKS" title="A finance workflow you can follow, step by step.">
        Start with the exports you already have. RupeeSutra automatically adapts between 2-way, 3-way, and 4-way verification based on the documents uploaded to your workspace.
      </PageIntro>

      <section className="marketing-compare-grid">
        <article className="marketing-compare-card">
          <Eyebrow>PREPAID / ONLINE FLOW</Eyebrow>
          <h3>3-Way Verification</h3>
          <p>Verifies online payments against gateway MDR, GST, refunds, and bank UTR credits.</p>
          <div className="compare-chain">
            <span>1. Store Orders</span> → <span>2. Gateway Settlement</span> → <span>3. Bank Credit</span>
          </div>
        </article>
        <article className="marketing-compare-card">
          <Eyebrow>CASH ON DELIVERY FLOW</Eyebrow>
          <h3>4-Way Verification</h3>
          <p>Tracks COD orders through courier AWB delivery, remittance deductions, and bank deposits.</p>
          <div className="compare-chain">
            <span>1. Store Orders</span> → <span>2. Courier COD</span> → <span>3. Remittance Batch</span> → <span>4. Bank Credit</span>
          </div>
        </article>
      </section>

      <section className="marketing-process">
        {steps.map(({ number, icon: Icon, title, text }) => (
          <article key={number}>
            <span className="process-number">{number}</span>
            <span className="process-icon"><Icon size={20} /></span>
            <div>
              <h2>{title}</h2>
              <p>{text}</p>
            </div>
            <span className="process-end"><ArrowRight size={16} /></span>
          </article>
        ))}
      </section>

      <section className="marketing-note-panel">
        <strong>Human-in-the-loop financial safety</strong>
        <span>
          Uncertain PDF lines and low-confidence bank matches stay out of verified received totals until a reviewer confirms them. External disputes are never auto-sent without an explicit integration and approval.
        </span>
      </section>

      <div className="marketing-page-cta">
        <div>
          <h2>Bring your exports into view.</h2>
          <p>Create a workspace and test 3-way or 4-way reconciliation with sample or real CSV files.</p>
        </div>
        <Link className="marketing-button primary" href="/app?mode=signup">
          Create a workspace <ArrowRight size={15} />
        </Link>
      </div>
    </MarketingShell>
  );
}
