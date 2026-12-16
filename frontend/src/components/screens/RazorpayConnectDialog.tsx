"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, LockKeyhole, X } from "lucide-react";
import { api } from "@/src/lib/api";

export function RazorpayConnectDialog({ token, onClose, onConnected }: { token: string; onClose: () => void; onConnected: (mode: string) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function connect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const values = new FormData(event.currentTarget);
    try {
      const result = await api<{ mode: string }>("/data-sources/razorpay/connect", token, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keyId: values.get("keyId"), keySecret: values.get("keySecret") }),
      });
      onConnected(result.mode);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Razorpay could not be connected."); }
    finally { setBusy(false); }
  }

  return <div className="mapping-scrim" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <section className="mapping-dialog razorpay-dialog" role="dialog" aria-modal="true" aria-labelledby="razorpay-connect-title">
      <header className="mapping-heading"><span className="mapping-icon">R</span><div><span className="eyebrow">READ-ONLY CONNECTION</span><h2 id="razorpay-connect-title">Connect Razorpay</h2></div><button className="icon-button" onClick={onClose} aria-label="Close"><X size={17}/></button></header>
      <p className="mapping-help">Use a Razorpay API key pair with permission to read settlements. RupeeSutra verifies the credentials, encrypts them for this workspace, and never displays the secret again.</p>
      <form className="razorpay-connect-form" onSubmit={(event) => void connect(event)}>
        <label>API key ID<input name="keyId" required minLength={8} maxLength={120} autoComplete="off" placeholder="rzp_test_… or rzp_live_…"/></label>
        <label>API key secret<input name="keySecret" type="password" required minLength={8} maxLength={200} autoComplete="new-password" placeholder="Paste your key secret"/></label>
        <div className="razorpay-secure-note"><LockKeyhole size={14}/> Sent over your app session and encrypted before storage. No payment or payout actions are enabled.</div>
        {error&&<div className="form-error" role="alert">{error}</div>}
        <footer className="mapping-actions"><button className="button secondary" type="button" onClick={onClose} disabled={busy}>Cancel</button><button className="button primary" disabled={busy}>{busy?"Verifying…":"Verify and connect"}<ArrowRight size={15}/></button></footer>
      </form>
    </section>
  </div>;
}
