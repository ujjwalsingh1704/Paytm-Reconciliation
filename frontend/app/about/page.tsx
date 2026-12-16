import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Eye, Layers3, Scale } from "lucide-react";
import { MarketingShell, PageIntro } from "@/src/components/marketing/MarketingShell";

export const metadata: Metadata = { title: "About" };

export default function AboutPage() {
  return <MarketingShell><PageIntro label="ABOUT RUPEESUTRA" title="Built around a practical question: where did the money go?">RupeeSutra is being developed as a financial reconciliation workspace for commerce teams working across orders, payment providers, couriers, refunds, and bank statements.</PageIntro><section className="about-principles"><article><span><Eye size={19}/></span><h2>Show the source</h2><p>Every total should point to the records and assumptions behind it.</p></article><article><span><Scale size={19}/></span><h2>Make the gap visible</h2><p>Missing data and uncertain matches should be called out, not hidden in a confident total.</p></article><article><span><Layers3 size={19}/></span><h2>Keep the workflow useful</h2><p>Start with file imports, then add integrations and automation where the provider access is real and maintainable.</p></article></section><section className="about-note"><span>IN DEVELOPMENT</span><p>RupeeSutra is an active product build. Public customer stories, provider integrations, and deployment certifications will be added only when verified.</p></section><div className="marketing-page-cta"><div><h2>Want to shape the workflow?</h2><p>Share how your team handles settlements and remittances.</p></div><Link className="marketing-button primary" href="/contact">Get in touch <ArrowRight size={15}/></Link></div></MarketingShell>;
}
