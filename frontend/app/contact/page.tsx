import type { Metadata } from "next";
import { Mail, MessageCircle } from "lucide-react";
import { ContactForm } from "@/src/components/marketing/ContactForm";
import { Eyebrow, MarketingShell, PageIntro } from "@/src/components/marketing/MarketingShell";

export const metadata: Metadata = { title: "Contact" };

export default function ContactPage() {
  return <MarketingShell><PageIntro label="CONTACT & DEMO" title="Show us the reconciliation work behind your close.">Tell us what data sources you use and where records stop lining up. We’ll follow up with product context and a walkthrough.</PageIntro><section className="contact-layout"><div className="contact-side"><div className="contact-side-card"><span><MessageCircle size={19}/></span><h2>Book a product walkthrough</h2><p>We can review the current workflow, source formats, and the pieces that still need provider-specific setup.</p></div><div className="contact-side-card"><span><Mail size={19}/></span><h2>Direct, practical follow-up</h2><p>Share an email address where our team can reply. No fictional calendar link or response-time promise.</p></div><div className="contact-integrity-note"><Eyebrow>REAL CUSTOMER STORIES</Eyebrow><p>Have used RupeeSutra? We only publish a quote with your explicit approval of its text and attribution.</p></div></div><ContactForm/></section></MarketingShell>;
}
