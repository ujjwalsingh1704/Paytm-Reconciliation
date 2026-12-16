"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, CheckCircle2, KeyRound } from "lucide-react";
import { api } from "@/src/lib/api";
import { BrandMark } from "@/src/components/BrandMark";

export function AccountAction({ mode }: { mode: "reset" | "verify" }) {
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    const value = new URLSearchParams(window.location.search).get("token") || "";
    setToken(value);
    if (mode === "verify" && value) {
      setBusy(true);
      api("/auth/verify-email?token=" + encodeURIComponent(value), undefined, { method: "POST" })
        .then(() => setMessage("Your email is verified. You can continue to your workspace."))
        .catch((cause) => setError(cause instanceof Error ? cause.message : "This verification link is invalid or expired."))
        .finally(() => setBusy(false));
    }
  }, [mode]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setMessage("");
    if (password !== confirm) { setError("The passwords don’t match."); return; }
    setBusy(true);
    try {
      await api("/auth/reset-password", undefined, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, password }) });
      setMessage("Your password has been reset. Sign in with the new password."); setPassword(""); setConfirm("");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "This reset link is invalid or expired."); }
    finally { setBusy(false); }
  }

  return <main className="account-action"><Link className="account-action-brand" href="/"><BrandMark size={28} />RupeeSutra</Link><section className="account-action-card"><span className="account-action-icon">{mode === "reset"?<KeyRound size={19}/>:<CheckCircle2 size={19}/>}</span><div className="eyebrow">ACCOUNT SECURITY</div><h1>{mode === "reset"?"Choose a new password":"Verify your email"}</h1><p>{mode === "reset"?"Create a new password for your RupeeSutra account.":"Confirm that this email address belongs to you."}</p>
    {mode === "reset"&&token&&<form onSubmit={submit}><label>New password<input type="password" required minLength={8} maxLength={200} autoComplete="new-password" value={password} onChange={(event)=>setPassword(event.target.value)}/></label><label>Confirm password<input type="password" required minLength={8} maxLength={200} autoComplete="new-password" value={confirm} onChange={(event)=>setConfirm(event.target.value)}/></label><button className="marketing-button primary" disabled={busy}>{busy?"Saving…":"Reset password"}<ArrowRight size={15}/></button></form>}
    {mode === "verify"&&busy&&<p className="account-action-note">Checking your verification link…</p>}
    {!token&&<p className="account-action-error" role="alert">This link is missing its token. Request a fresh link and try again.</p>}
    {error&&<p className="account-action-error" role="alert">{error}</p>}{message&&<p className="account-action-success" role="status"><CheckCircle2 size={15}/>{message}</p>}
    <Link className="account-action-back" href="/app?mode=login">Continue to sign in <ArrowRight size={14}/></Link></section></main>;
}
