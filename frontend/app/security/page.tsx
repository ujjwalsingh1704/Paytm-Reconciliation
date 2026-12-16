import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Fingerprint, KeyRound, LockKeyhole, ScrollText, ShieldCheck } from "lucide-react";
import { MarketingShell, PageIntro } from "@/src/components/marketing/MarketingShell";

export const metadata: Metadata = { title: "Security" };

const controls = [
  {
    icon: Fingerprint,
    title: "Tenant & Row-Level Isolation",
    text: "Every tenant-owned query passes through scoped org_id helpers and PostgreSQL Row-Level Security policies (FORCE ROW LEVEL SECURITY) using a restricted app database role.",
  },
  {
    icon: KeyRound,
    title: "Authentication & Encryption at Rest",
    text: "HttpOnly session cookies, PBKDF2-SHA256 password hashing, TOTP MFA with Fernet-encrypted secrets at rest, encrypted provider credentials, and Redis-backed rate limiting.",
  },
  {
    icon: ScrollText,
    title: "Immutable Audit Visibility",
    text: "Manual bank matches, PDF verifications, rate card updates, API key changes, recovery transitions, and exports are logged and filterable by owners and admins.",
  },
  {
    icon: LockKeyhole,
    title: "Production Guardrails",
    text: "Production startup fails closed if JWT secrets, Fernet keys, PostgreSQL, Redis, SMTP, HTTPS origins, or disabled demo seeding are missing.",
  },
];

export default function SecurityPage() {
  return (
    <MarketingShell>
      <PageIntro label="SECURITY & DATA HANDLING" title="Clear controls. Honest boundaries.">
        Financial records demand explicit access boundaries and deterministic math. Here is what RupeeSutra enforces in code today and what deployment operators configure in production.
      </PageIntro>

      <section className="security-controls">
        {controls.map(({ icon: Icon, title, text }) => (
          <article key={title}>
            <span><Icon size={20} /></span>
            <div>
              <h2>{title}</h2>
              <p>{text}</p>
            </div>
          </article>
        ))}
      </section>

      <section className="security-callout">
        <ShieldCheck size={20} />
        <div>
          <strong>No unearned compliance certifications.</strong>
          <p>
            RupeeSutra does not claim SOC 2, ISO 27001, or independent security certification until formally audited. Production deployments require HTTPS termination, managed backups, and reviewed secrets management.
          </p>
        </div>
      </section>

      <div className="marketing-page-cta">
        <div>
          <h2>Have a security or architecture question?</h2>
          <p>Ask about tenant isolation, data retention, or deployment setup before sharing exports.</p>
        </div>
        <Link className="marketing-button primary" href="/contact">
          Contact the team <ArrowRight size={15} />
        </Link>
      </div>
    </MarketingShell>
  );
}
