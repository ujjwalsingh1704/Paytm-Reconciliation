"use client";

import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Check, ShieldCheck } from "lucide-react";
import { api } from "@/src/lib/api";
import { BrandMark } from "@/src/components/BrandMark";

type SettingsResponse = { organization: { name: string; monthlyOrders: string; codShare: string; platforms?: string[] } };
const platformOptions = ["Shopify", "Razorpay", "Cashfree", "Shiprocket", "Delhivery", "Bank statement"];
const orderVolumes = ["Under 1,000", "1,000–5,000", "5,000–10,000", "10,000–50,000", "Over 50,000"];
const codOptions = ["Mostly prepaid", "About one quarter", "About half", "Mostly COD", "Not sure yet"];

export function OnboardingWizard({ token, organizationName, initialStep, onComplete }: {
  token: string; organizationName: string; initialStep: number; onComplete: (businessName: string) => void;
}) {
  const [step, setStep] = useState(Math.min(Math.max(initialStep, 0), 3));
  const [businessName, setBusinessName] = useState(organizationName);
  const [monthlyOrders, setMonthlyOrders] = useState("");
  const [codShare, setCodShare] = useState("");
  const [platforms, setPlatforms] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [processingWorkspace, setProcessingWorkspace] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api<SettingsResponse>("/settings", token).then((result) => {
      if (!active) return;
      setBusinessName(result.organization.name || organizationName);
      setMonthlyOrders(result.organization.monthlyOrders || "");
      setCodShare(result.organization.codShare || "");
      setPlatforms(result.organization.platforms || []);
    }).catch(() => { /* The wizard can proceed with the signup defaults. */ });
    return () => { active = false; };
  }, [organizationName, token]);

  async function save(nextStep: number, complete = false) {
    setBusy(true); setError("");
    try {
      await api("/onboarding", token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ step: nextStep, complete, businessName, monthlyOrders, codShare, platforms: platforms.map((value) => value.toLowerCase().replaceAll(" ", "_")) }),
      });
      if (complete) {
        setProcessingWorkspace(true);
        window.setTimeout(() => onComplete(businessName.trim()), 900);
      } else setStep(nextStep);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "We couldn’t save this step.");
    } finally { setBusy(false); }
  }

  function togglePlatform(value: string) {
    const key = value.toLowerCase().replaceAll(" ", "_");
    setPlatforms((current) => current.includes(key) ? current.filter((item) => item !== key) : [...current, key]);
  }

  return <main className="onboarding-page"><header className="onboarding-header"><div className="onboarding-brand"><BrandMark size={28} />RupeeSutra</div><span className="onboarding-security"><ShieldCheck size={15}/> Private workspace setup</span></header><section className="onboarding-card"><div className="onboarding-progress"><span>WORKSPACE SETUP</span><strong>{step + 1}<small> / 4</small></strong></div><div className="onboarding-progress-track"><i style={{ width: `${((step + 1) / 4) * 100}%` }}/></div>
    {step === 0 && <div className="onboarding-step"><span className="onboarding-kicker">FIRST, THE BASICS</span><h1>Tell us about your business.</h1><p>This helps RupeeSutra label the workspace and understand the size of the reconciliation workload.</p><label>Business name<input value={businessName} onChange={(event) => setBusinessName(event.target.value)} minLength={2} maxLength={200} required/></label><label>Approximate monthly orders<select value={monthlyOrders} onChange={(event) => setMonthlyOrders(event.target.value)}><option value="">Choose a range</option>{orderVolumes.map((option) => <option key={option}>{option}</option>)}</select></label><label>How much of your business is COD?<select value={codShare} onChange={(event) => setCodShare(event.target.value)}><option value="">Choose an estimate</option>{codOptions.map((option) => <option key={option}>{option}</option>)}</select></label></div>}
    {step === 1 && <div className="onboarding-step"><span className="onboarding-kicker">YOUR DATA SOURCES</span><h1>Which records do you work with?</h1><p>Select what you use. This records your setup preferences; it does not authorize a live provider connection.</p><div className="onboarding-platform-grid">{platformOptions.map((option) => { const key = option.toLowerCase().replaceAll(" ", "_"); const checked = platforms.includes(key); return <button type="button" className={checked ? "selected" : ""} key={key} onClick={() => togglePlatform(option)}><span>{checked ? <Check size={15}/> : <i/>}</span>{option}</button>; })}</div><div className="onboarding-inline-note">Live API sync is not active yet. You can start with exported files while provider access is configured.</div></div>}
    {step === 2 && <div className="onboarding-step"><span className="onboarding-kicker">YOUR FIRST RECONCILIATION</span><h1>Review the file before it changes your numbers.</h1><p>Once setup is complete, Data sources will let you choose orders, provider settlements, or bank transactions. You’ll preview the columns and confirm the mapping before anything is imported.</p><div className="onboarding-inline-note">You can finish setup now and add your first file from Data sources. Bank entries remain out of reconciliation totals until reviewed.</div></div>}
    {step === 3 && <div className="onboarding-step"><span className="onboarding-kicker">READY TO START</span><h1>Your workspace is ready.</h1><p>Here’s the setup you chose. You can update business details and rate cards in Settings and add your first files through the column review in Data sources.</p>{processingWorkspace ? <div className="onboarding-inline-note"><strong>Preparing your Overview…</strong> Initializing tenant ledger, data-gap checks, and reconciliation rules.</div> : <div className="onboarding-review"><div><small>BUSINESS</small><strong>{businessName||"Business name not set"}</strong></div><div><small>MONTHLY ORDERS</small><strong>{monthlyOrders||"Not specified"}</strong></div><div><small>COD MIX</small><strong>{codShare||"Not specified"}</strong></div><div><small>SOURCES</small><strong>{platforms.length?platforms.map((item)=>item.replaceAll("_"," ")).join(", "):"File imports"}</strong></div><div><small>FIRST IMPORT</small><strong>Use Data sources after setup</strong></div></div>}</div>}
    {error&&<div className="onboarding-error" role="alert">{error}</div>}
    <div className="onboarding-actions">{step>0&&<button className="onboarding-back" disabled={busy} onClick={()=>setStep((value)=>value-1)}><ArrowLeft size={15}/> Back</button>}<button className="onboarding-skip" disabled={busy} onClick={()=>void save(4,true)}>Set up later</button>{step<3?<button className="onboarding-next" disabled={busy||(step===0&&businessName.trim().length<2)} onClick={()=>void save(step+1,false)}>{busy?"Saving…":"Continue"}<ArrowRight size={15}/></button>:<button className="onboarding-next" disabled={busy} onClick={()=>void save(4,true)}>{busy?"Finishing…":"Open my overview"}<ArrowRight size={15}/></button>}</div>
  </section><p className="onboarding-footnote">Your selected sources are preferences, not active integrations. Workspace data is private to your organization.</p></main>;
}
