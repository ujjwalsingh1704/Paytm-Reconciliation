import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Check } from "lucide-react";
import { Eyebrow, MarketingShell, PageIntro } from "@/src/components/marketing/MarketingShell";

export const metadata: Metadata = { title: "Pricing" };

export default function PricingPage() {
  return (
    <MarketingShell>
      <PageIntro label="PRICING" title="A plan shaped around your reconciliation workload.">
        RupeeSutra pricing is scoped directly around your monthly order volume, COD vs prepaid complexity, and connected sources instead of arbitrary per-seat surcharges.
      </PageIntro>

      <section className="pricing-panel">
        <div className="pricing-main">
          <Eyebrow>EARLY ACCESS PILOT</Eyebrow>
          <h2>Start with a verified reconciliation audit.</h2>
          <p>
            Share your workflow and sample exports. We walk through your 3-way or 4-way reconciliation match rate, data gaps, and recovery scope before any commercial commitment.
          </p>
          <Link className="marketing-button primary" href="/contact">
            Discuss a pilot <ArrowRight size={15} />
          </Link>
        </div>
        <div className="pricing-includes">
          {[
            "Unified COD (4-way) and Prepaid (3-way) reconciliation",
            "Multi-file CSV, Excel, and PDF upload with column mapping",
            "Human-gated Match Review and data-gap detection",
            "Refund anomaly tracking & evidence-backed recovery cases",
            "Scheduled CSV/Excel reports & deterministic AI assistant",
            "Commercial model options: Volume SaaS or Hybrid SaaS + Verified Recovery Fee",
          ].map((item) => (
            <div key={item}>
              <Check size={16} />
              <span>{item}</span>
            </div>
          ))}
        </div>
      </section>

      <p className="pricing-footnote">
        No fixed public price, guaranteed recovery percentage, or SLA is implied here. Pilot scope and commercial terms are confirmed directly in writing.
      </p>
    </MarketingShell>
  );
}
