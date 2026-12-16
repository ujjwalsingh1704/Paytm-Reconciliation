"use client";

import { useEffect, useState } from "react";
import { ArrowRight, FileSpreadsheet, LoaderCircle, X } from "lucide-react";
import { api } from "@/src/lib/api";

export type ImportType = "orders" | "settlements" | "bank" | "refunds";
export type ImportColumnMapping = Partial<Record<string, string>>;
type Preview = { filename: string; headers: string[]; sample: Record<string, string>[]; suggestedMapping: Record<string, string> };
const fields: Record<ImportType, { key: string; label: string; required?: boolean }[]> = {
  orders: [
    { key: "order_number", label: "Order number", required: true }, { key: "amount", label: "Order amount (₹)", required: true },
    { key: "payment_type", label: "Payment type" }, { key: "order_date", label: "Order date", required: true }, { key: "city", label: "City" },
    { key: "sku", label: "Product / SKU" }, { key: "provider", label: "Payment provider" }, { key: "courier", label: "Courier" },
    { key: "awb", label: "Tracking / AWB" }, { key: "payment_id", label: "Payment reference" }, { key: "fulfillment", label: "Fulfillment status" },
  ],
  settlements: [
    { key: "batch_code", label: "Settlement / payout reference", required: true }, { key: "net_amount", label: "Net settlement amount (₹)", required: true },
    { key: "flow", label: "COD or prepaid", required: true }, { key: "order_number", label: "Order number (for linking)" }, { key: "provider", label: "Payment provider" },
    { key: "batch_date", label: "Settlement date", required: true }, { key: "due_date", label: "Expected date" }, { key: "utr", label: "Bank reference / UTR" },
    { key: "fees", label: "Fees (₹)" }, { key: "deductions", label: "Other deductions (₹)" },
  ],
  bank: [
    { key: "txn_date", label: "Transaction date", required: true }, { key: "amount", label: "Transaction amount (₹)", required: true },
    { key: "description", label: "Description / narration" }, { key: "utr", label: "Reference / UTR" },
    { key: "bank_name", label: "Bank / account" }, { key: "direction", label: "Debit or credit" },
  ],
  refunds: [
    { key: "refund_code", label: "Refund ID", required: true }, { key: "order_number", label: "Order number", required: true },
    { key: "amount", label: "Refund amount (₹)", required: true }, { key: "expected_amount", label: "Expected refund (₹)" },
    { key: "refund_date", label: "Refund date", required: true }, { key: "provider", label: "Provider" },
    { key: "payment_type", label: "COD or prepaid" }, { key: "return_status", label: "Return status" },
    { key: "payment_status", label: "Payment status" }, { key: "city", label: "City" }, { key: "courier", label: "Courier" },
    { key: "note", label: "Note / reason" },
  ],
};

export function ImportMappingDialog({ token, file, onCancel, onImport }: { token: string; file: File; onCancel: () => void; onImport: (mapping: ImportColumnMapping, kind: ImportType) => Promise<void> }) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [kind, setKind] = useState<ImportType>("orders");
  const [mapping, setMapping] = useState<ImportColumnMapping>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const form = new FormData();
    form.set("file", file);
    form.set("kind", kind);
    api<Preview>("/uploads/preview", token, { method: "POST", body: form })
      .then((data) => { if (active) { setPreview(data); setMapping(data.suggestedMapping); } })
      .catch((cause) => { if (active) setError(cause instanceof Error ? cause.message : "Couldn’t read the file preview."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [file, kind, token]);

  async function submit() {
    if (fields[kind].some((field) => field.required && !mapping[field.key])) return;
    setBusy(true); setError("");
    try { await onImport(mapping, kind); } catch (cause) { setError(cause instanceof Error ? cause.message : "Couldn’t import this file."); }
    finally { setBusy(false); }
  }

  return <div className="mapping-scrim" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onCancel(); }}>
    <section className="mapping-dialog" role="dialog" aria-modal="true" aria-labelledby="mapping-title">
      <header className="mapping-heading"><span className="mapping-icon"><FileSpreadsheet size={18}/></span><div><span className="eyebrow">FINANCIAL DATA IMPORT</span><h2 id="mapping-title">Review your columns</h2></div><button className="icon-button" onClick={onCancel} aria-label="Close"><X size={17}/></button></header>
      <p className="mapping-file-name">{file.name} · {preview?.headers.length ?? "—"} columns · {preview?.sample.length ?? "—"} sample rows</p>
      {loading ? <div className="mapping-loading"><LoaderCircle size={17}/> Reading your column headings…</div> : preview && <>
        <label className="mapping-kind">What does this file contain?<select value={kind} onChange={(event) => { setKind(event.target.value as ImportType); setPreview(null); setLoading(true); }}><option value="orders">Commerce orders</option><option value="settlements">Provider settlements / courier remittances</option><option value="bank">Bank transactions</option><option value="refunds">Refunds &amp; returns</option></select></label>
        <p className="mapping-help">{kind === "orders" ? "Map commerce order fields. Duplicate orders are skipped." : kind === "settlements" ? "Map payout or remittance fields. Each settlement reference is imported once." : kind === "refunds" ? "Map refund and return fields. Duplicate, stuck, and mismatched refunds are flagged automatically." : "Map bank statement fields. Imported entries stay out of totals until someone reviews them."} These choices apply to this import only.</p>
        <div className="mapping-fields">{fields[kind].map((field) => <label className="mapping-field" key={field.key}><span>{field.label}{field.required && <b>Required</b>}</span><select value={mapping[field.key] ?? ""} onChange={(event) => setMapping((current) => ({ ...current, [field.key]: event.target.value }))}><option value="">{field.required ? "Choose a column" : "Not included"}</option>{preview.headers.map((header) => <option value={header} key={header}>{header}</option>)}</select></label>)}</div>
        {preview.sample.length > 0 && <div className="mapping-sample"><strong>Sample from your file</strong><div className="mapping-table-wrap"><table><thead><tr>{preview.headers.slice(0, 5).map((header) => <th key={header}>{header}</th>)}</tr></thead><tbody>{preview.sample.slice(0, 3).map((row, index) => <tr key={index}>{preview.headers.slice(0, 5).map((header) => <td key={header}>{row[header] || "—"}</td>)}</tr>)}</tbody></table></div></div>}
      </>}
      {error && <div className="form-error" role="alert">{error}</div>}
      <footer className="mapping-actions"><button className="button secondary" onClick={onCancel} disabled={busy}>Cancel</button><button className="button primary" onClick={() => void submit()} disabled={loading || busy || !preview || fields[kind].some((field) => field.required && !mapping[field.key])}>{busy ? "Importing…" : `Import ${kind === "bank" ? "bank entries" : kind}` }<ArrowRight size={15}/></button></footer>
    </section>
  </div>;
}
