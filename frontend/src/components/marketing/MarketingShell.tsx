"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { BrandMark } from "@/src/components/BrandMark";

const nav = [
  ["How it works", "/how-it-works"],
  ["Product", "/features"],
  ["Security", "/security"],
  ["Pricing", "/pricing"],
] as const;

export function MarketingShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="marketing-site">
      <header className="marketing-header">
        <div className="marketing-header-inner">
          <Link className="marketing-brand" href="/" aria-label="RupeeSutra home">
            <BrandMark size={30} />
            <strong>RupeeSutra</strong>
          </Link>

          <nav aria-label="Main navigation" className="marketing-nav">
            {nav.map(([label, href]) => {
              const active = pathname === href;
              return (
                <Link
                  key={href}
                  href={href}
                  className={active ? "marketing-nav-link active" : "marketing-nav-link"}
                  aria-current={active ? "page" : undefined}
                >
                  {label}
                </Link>
              );
            })}
          </nav>

          <div className="marketing-header-actions">
            <Link className="marketing-login" href="/app?mode=login">
              Sign in
            </Link>
            <Link className="marketing-button small" href="/app?mode=signup">
              Get started <span aria-hidden="true">↗</span>
            </Link>
          </div>
        </div>
      </header>

      <main>{children}</main>

      <footer className="marketing-footer">
        <div className="marketing-footer-main">
          <div>
            <Link className="marketing-brand" href="/">
              <BrandMark size={28} />
              <strong>RupeeSutra</strong>
            </Link>
            <p>The single thread of financial clarity across COD and prepaid commerce.</p>
          </div>
          <div className="marketing-footer-links">
            <Link href="/how-it-works">How it works</Link>
            <Link href="/features">Product</Link>
            <Link href="/pricing">Pricing</Link>
            <Link href="/security">Security</Link>
            <Link href="/about">About</Link>
            <Link href="/contact">Contact</Link>
          </div>
          <Link className="marketing-button" href="/contact">
            Talk to our team <span aria-hidden="true">↗</span>
          </Link>
        </div>
        <div className="marketing-footer-bottom">
          <span>© {new Date().getFullYear()} RupeeSutra</span>
          <span>Deterministic reconciliation built on verifiable records.</span>
          <Link href="/app?mode=signup">Open your workspace</Link>
        </div>
      </footer>
    </div>
  );
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return (
    <span className="marketing-eyebrow">
      <i aria-hidden="true" />
      {children}
    </span>
  );
}

export function PageIntro({ label, title, children }: { label: string; title: string; children: ReactNode }) {
  return (
    <section className="marketing-page-intro">
      <Eyebrow>{label}</Eyebrow>
      <h1>{title}</h1>
      <p>{children}</p>
    </section>
  );
}
