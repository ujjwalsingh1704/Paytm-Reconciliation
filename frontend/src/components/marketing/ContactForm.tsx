"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { api } from "@/src/lib/api";

export function ContactForm() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState<"sent" | "recorded" | "">("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    setBusy(true); setError(""); setSent("");
    try {
      const result = await api<{ delivery: string }>("/public/contact", undefined, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: fields.get("name"), email: fields.get("email"), company: fields.get("company"), message: fields.get("message") }) });
      form.reset(); setSent(result.delivery === "sent" ? "sent" : "recorded");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Your message couldn’t be sent. Please try again.");
    } finally { setBusy(false); }
  }

  return <form className="contact-form" onSubmit={submit}>
    <label>Your name<input name="name" required minLength={2} maxLength={200} autoComplete="name" placeholder="Asha Rao"/></label>
    <label>Work email<input name="email" type="email" required maxLength={255} autoComplete="email" placeholder="asha@company.com"/></label>
    <label>Company<input name="company" required minLength={2} maxLength={200} autoComplete="organization" placeholder="Your company"/></label>
    <label>What are you trying to reconcile?<textarea name="message" required minLength={10} maxLength={4000} rows={5} placeholder="Tell us about the files, providers, or follow-up work your team handles."/></label>
    {error&&<p className="contact-error" role="alert">{error}</p>}
    {sent&&<p className="contact-success" role="status"><CheckCircle2 size={16}/>{sent === "sent" ? "Thanks — your message reached the RupeeSutra team." : "Thanks — your message was saved. Contact email delivery isn’t configured here yet."}</p>}
    <button className="marketing-button primary" disabled={busy}>{busy?"Sending…":"Send a message"}<ArrowRight size={15}/></button>
    <small>We’ll use these details only to respond to your enquiry.</small>
  </form>;
}
