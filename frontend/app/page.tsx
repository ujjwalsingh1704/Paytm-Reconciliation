import Link from "next/link";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  Banknote,
  CheckCircle2,
  CircleCheck,
  FileCheck2,
  Landmark,
  Lock,
  LockKeyhole,
  ScanSearch,
  ShieldCheck,
  Star,
  WalletCards,
  Wifi,
  Workflow,
} from "lucide-react";
import { Eyebrow, MarketingShell } from "@/src/components/marketing/MarketingShell";
import { PaytmAiCopilotDemo } from "@/src/components/marketing/PaytmAiCopilotDemo";
import { VideoShowcase } from "@/src/components/marketing/VideoShowcase";

const trustGuarantees = [
  {
    icon: WalletCards,
    title: "Integer-Paise Deterministic Math",
    text: "Every rupee is stored as exact integer paise—no floating-point rounding drift and no AI-guessed numbers.",
  },
  {
    icon: ShieldCheck,
    title: "Human-Gated Financial Decisions",
    text: "Ambiguous bank matches, PDF lines, and outbound dispute drafts always require explicit human review before confirmation.",
  },
  {
    icon: LockKeyhole,
    title: "Tenant & Row-Level Isolation",
    text: "Scoped API queries, PostgreSQL Row-Level Security, Fernet-encrypted MFA/credentials, and immutable audit logs.",
  },
  {
    icon: CheckCircle2,
    title: "Honest Data-Gap Warnings",
    text: "When a bank statement date range or rate card is missing, RupeeSutra flags the gap instead of showing false 100% completion.",
  },
];

export default function MarketingHome() {
  return <MarketingShell>
    <div className="marketing-hero-stage">
      <section className="marketing-hero">
        <div className="marketing-hero-copy"><Eyebrow>AI-NATIVE RECONCILIATION FOR PAYTM MERCHANTS</Eyebrow><h1>Win the merchant&apos;s <em>payment mix</em> with AI.</h1><p>RupeeTrace turns Paytm POS, Soundbox, and Payment Gateway settlements into an autonomous AI finance engine—detecting MDR leakage, matching messy bank PDFs, and recovering lost rupees.</p><div className="marketing-hero-actions"><Link className="marketing-button primary" href="/app?mode=signup">Launch AI Workspace <ArrowUpRight size={16}/></Link><Link className="marketing-text-link" href="/app?mode=login">Sign in <ArrowRight size={15}/></Link><Link className="marketing-text-link" href="#ai-copilot-demo">Try AI Copilot Demo <ArrowRight size={15}/></Link></div><div className="marketing-hero-note"><ShieldCheck size={15}/> Built for RBI PA norms, Account Aggregator &amp; DPDP Act compliance.</div></div>
        <div className="tablet-showcase" aria-label="Illustrative reconciliation preview on tablet">
          <div className="tablet-device">
            <span className="tablet-hw-btn tablet-hw-power" aria-hidden="true" />
            <span className="tablet-hw-btn tablet-hw-vol-up" aria-hidden="true" />
            <span className="tablet-hw-btn tablet-hw-vol-down" aria-hidden="true" />
            <div className="tablet-camera" aria-hidden="true">
              <i />
            </div>

            <div className="tablet-screen">
              <div className="tablet-statusbar" aria-hidden="true">
                <span>9:41 AM</span>
                <div className="tablet-url-pill">
                  <Lock size={10} />
                  <span>app.rupeesutra.in/reconciliation</span>
                </div>
                <div className="tablet-status-icons">
                  <Wifi size={12} />
                  <span className="tablet-battery">
                    <i />
                  </span>
                </div>
              </div>

              <div className="marketing-hero-art">
                <div className="hero-art-caption">
                  <span>RECONCILIATION VIEW</span>
                  <span className="art-dot" />
                  ILLUSTRATIVE DATA
                </div>
                <div className="hero-art-title">
                  <div>
                    <small>SETTLEMENT TRACE</small>
                    <strong>Three records. One answer.</strong>
                  </div>
                  <span className="art-status">
                    <i />
                    Matched
                  </span>
                </div>
                <div className="art-flow">
                  <div className="art-flow-node">
                    <span>
                      <Banknote size={17} />
                    </span>
                    <small>Expected</small>
                    <strong>₹2,48,500</strong>
                    <em>Orders · 42 records</em>
                  </div>
                  <ArrowRight className="art-flow-arrow" size={17} />
                  <div className="art-flow-node">
                    <span>
                      <FileCheck2 size={17} />
                    </span>
                    <small>Reported</small>
                    <strong>₹2,45,870</strong>
                    <em>Gateway · SET-481</em>
                  </div>
                  <ArrowRight className="art-flow-arrow" size={17} />
                  <div className="art-flow-node">
                    <span>
                      <Landmark size={17} />
                    </span>
                    <small>Received</small>
                    <strong>₹2,45,870</strong>
                    <em>Bank · UTR ending 8421</em>
                  </div>
                </div>
                <div className="art-reconcile">
                  <span>
                    <CircleCheck size={15} /> Source report matches bank credit
                  </span>
                  <strong>
                    ₹2,630 <small>fees &amp; adjustments</small>
                  </strong>
                </div>
                <div className="art-row">
                  <span>Traceable records</span>
                  <span>
                    <b />
                    Order file
                  </span>
                  <span>
                    <b />
                    Settlement report
                  </span>
                  <span>
                    <b />
                    Bank statement
                  </span>
                </div>
              </div>

              <div className="tablet-home-bar" aria-hidden="true" />
              <div className="tablet-glass-sheen" aria-hidden="true" />
            </div>
          </div>
        </div>
      </section>
    </div>

    <section className="marketing-proofline"><span>Built around the Paytm merchant money flow</span><div><b>PAYTM PG &amp; POS</b><i/><b>UPI &amp; CARDS</b><i/><b>MDR AUDIT AI</b><i/><b>BANK CREDITS</b></div></section>

    <PaytmAiCopilotDemo />

    <section className="marketing-section marketing-workflow"><div className="marketing-section-heading"><Eyebrow>A CLEARER WORKFLOW</Eyebrow><h2>From scattered files<br/>to a <em>traceable</em> answer.</h2><p>Bring sources together, review the differences, and keep the evidence with the decision.</p></div><div className="marketing-steps">{[["01","Bring in the records","Upload order, gateway, courier, and bank files."],["02","Normalize the details","Map dates, references, amounts, and provider fields."],["03","Match with context","See suggested links, confidence, and why records connect."],["04","Review what differs","Compare expected, source-reported, and bank amounts."],["05","Keep the decision","Track follow-ups, evidence, and recovery status." ]].map(([number,title,body],index)=><article className="marketing-step" key={number}><span className="step-number">{number}</span><div><h3>{title}</h3><p>{body}</p></div>{index<4&&<ArrowDown className="step-down" size={16}/>}</article>)}</div></section>

    <section className="marketing-section marketing-feature-section"><div className="marketing-section-heading centered"><Eyebrow>ONE FINANCIAL PICTURE</Eyebrow><h2>Built for the details<br/>behind the daily total.</h2></div><div className="marketing-feature-grid"><article><span className="feature-icon mint"><Workflow size={19}/></span><h3>COD & prepaid reconciliation</h3><p>Compare order expectations with gateway settlements, courier remittances, and bank credits.</p><Link href="/features#reconciliation">Explore reconciliation <ArrowRight size={14}/></Link></article><article><span className="feature-icon blue"><ScanSearch size={19}/></span><h3>Reviewable matching</h3><p>Inspect unmatched credits and suggested matches before a person confirms the link.</p><Link href="/features#matching">Explore match review <ArrowRight size={14}/></Link></article><article><span className="feature-icon amber"><BadgeCheck size={19}/></span><h3>Refunds & recovery</h3><p>Track stuck refunds, deductions, and recovery work with supporting records close at hand.</p><Link href="/features#recovery">Explore recovery <ArrowRight size={14}/></Link></article><article><span className="feature-icon violet"><Landmark size={19}/></span><h3>Reports that show their work</h3><p>Preview date-filtered reports and export CSV or Excel for your finance workflow.</p><Link href="/features#reports">Explore reports <ArrowRight size={14}/></Link></article></div></section>

    <VideoShowcase />

    <section id="trust-guarantees" className="marketing-section" style={{ paddingTop: "12px" }}>
      <div className="marketing-section-heading centered">
        <Eyebrow>VERIFIABLE TRUST GUARANTEES</Eyebrow>
        <h2>Why finance teams trust <em>the numbers.</em></h2>
      </div>

      <div className="security-controls" style={{ paddingLeft: 0, paddingRight: 0 }}>
        {trustGuarantees.map(({ icon: Icon, title, text }) => (
          <article key={title}>
            <span><Icon size={20} /></span>
            <div>
              <h2>{title}</h2>
              <p>{text}</p>
            </div>
          </article>
        ))}
      </div>
    </section>

    <section className="security-callout">
      <Star size={20} />
      <div>
        <strong>Pilot Customer Transparency</strong>
        <p>
          The walkthrough reels and persona quotes above illustrate realistic D2C workflows using our seeded demo dataset. Verified customer logos, testimonials, and recovered-rupee case studies will be published only after written customer sign-off.
        </p>
      </div>
    </section>

    <section className="marketing-security-band"><div className="security-band-icon"><ShieldCheck size={22}/></div><div><Eyebrow>CONTROL & TRACEABILITY</Eyebrow><h2>Financial decisions should be explainable.</h2><p>Workspace-scoped access, role checks, MFA support, and audit events help teams understand who changed what. Deployment safeguards are documented plainly.</p></div><Link href="/security">Our security approach <ArrowRight size={15}/></Link></section>

    <section className="marketing-faq"><div><Eyebrow>COMMON QUESTIONS</Eyebrow><h2>Start with the records you have.</h2><p>Use file imports today. Live provider connections can be added after provider access and credentials are configured.</p><Link className="marketing-text-link" href="/contact">Talk through your setup <ArrowRight size={15}/></Link></div><div className="faq-list"><details><summary>What data can we start with?<span>+</span></summary><p>CSV, Excel, and supported bank statement PDFs. File mapping and connector coverage depend on the source export.</p></details><details><summary>Does it send disputes automatically?<span>+</span></summary><p>No. Recovery drafts are editable and the current product does not submit disputes to providers.</p></details><details><summary>Are live integrations available?<span>+</span></summary><p>Provider cards are prepared for the workflow, while live API authorization and sync still need provider-specific setup.</p></details></div></section>

    <section className="marketing-final-cta"><div><Eyebrow>JOIN OUR 3–5 BRAND PILOT COHORT</Eyebrow><h2>Start with one settlement.<br/><em>Follow it all the way through.</em></h2></div><Link className="marketing-button primary" href="/app?mode=signup">Create a workspace <ArrowUpRight size={16}/></Link></section>
  </MarketingShell>;
}
