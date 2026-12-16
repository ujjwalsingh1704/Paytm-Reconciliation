"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Bell,
  Check,
  Download,
  FileDown,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  WalletCards,
  XCircle,
} from "lucide-react";
import { api } from "@/src/lib/api";
import { formatDate, formatInteger, formatMoney, formatStatus } from "@/src/lib/format";
import { DataTable } from "@/src/components/ui/DataTable";
import type { Column } from "@/src/components/ui/DataTable";
import { EmptyState } from "@/src/components/ui/EmptyState";
import { Money } from "@/src/components/ui/Money";
import { Sheet } from "@/src/components/ui/Sheet";
import { Skeleton } from "@/src/components/ui/Skeleton";
import { StatusBadge } from "@/src/components/ui/StatusBadge";
import { useToast } from "@/src/components/ui/Toast";

type RefundRow = {
  id: string;
  refundCode: string;
  orderNumber: string;
  provider: string;
  paymentType: string;
  date: string;
  amountPaise: number;
  expectedPaise: number;
  returnStatus: string;
  paymentStatus: string;
  issue: string | null;
  courier: string | null;
  note: string;
};
type BreakdownItem = { label: string; paise: number };
type RefundResponse = {
  summary: { totalPaise: number; count: number; rateBps: number; duplicatePaise: number; stuckPaise: number };
  breakdowns?: {
    byProvider: BreakdownItem[];
    byCourier: BreakdownItem[];
    byCity: BreakdownItem[];
    byFlow: BreakdownItem[];
  };
  items: RefundRow[];
  total: number;
  page: number;
  pageSize: number;
  hasMore: boolean;
};
type CaseRow = {
  id: string;
  caseCode: string;
  amountPaise: number;
  issueType: string;
  counterparty: string;
  deadline: string;
  status: string;
  owner: string;
  orderNumbers: string;
  batchId: string | null;
};
type CaseDetail = CaseRow & {
  evidence: unknown[];
  draft: string;
  notes: string;
  approvedForSend: boolean;
  events: { at: string; actor: string; action: string }[];
};
type UnmatchedCredit = {
  id: string;
  date: string;
  amountPaise: number;
  utr: string;
  description: string;
  confidence: number;
  matchRule?: string;
  suggestedProvider: string;
  confirmed: boolean;
  reviewStatus: string;
};
type BatchOption = { id: string; batchCode: string; provider: string; batchDate: string; flow: string; expectedPaise: number };

export function MatchReviewView({ token, canEdit }: { token: string; canEdit: boolean }) {
  const { pushToast } = useToast();
  const [credits, setCredits] = useState<UnmatchedCredit[]>([]);
  const [batches, setBatches] = useState<BatchOption[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [selection, setSelection] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const load = async () => {
    try {
      const [unmatched, choices] = await Promise.all([
        api<{ unmatched: UnmatchedCredit[]; total: number }>(`/reconciliation/batches?tab=unmatched&page=${page}&pageSize=25`, token),
        api<{ items: BatchOption[] }>("/reconciliation/batches?page=1&pageSize=100", token),
      ]);
      setCredits(unmatched.unmatched);
      setTotal(unmatched.total);
      setBatches(choices.items);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t load unmatched credits.");
    }
  };

  useEffect(() => {
    void load();
  }, [page, token]);

  const link = async (id: string) => {
    const batchId = selection[id];
    if (!batchId) return;
    setBusy(id);
    setError("");
    try {
      await api(`/bank-transactions/${id}/link`, token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ batchId }),
      });
      setCredits((current) => current.filter((credit) => credit.id !== id));
      setTotal((current) => Math.max(0, current - 1));
      pushToast("Bank credit linked and reconciliation updated.", "success");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t link this credit.");
    } finally {
      setBusy("");
    }
  };

  const confirmLine = async (id: string) => {
    setBusy(id);
    setError("");
    try {
      const updated = await api<UnmatchedCredit>(`/bank-transactions/${id}/confirm`, token, { method: "POST" });
      setCredits((current) => current.map((c) => (c.id === id ? updated : c)));
      pushToast("Bank line confirmed.", "success");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t confirm this credit.");
    } finally {
      setBusy("");
    }
  };

  const rejectCandidate = async (id: string) => {
    setBusy(id);
    setError("");
    try {
      const updated = await api<UnmatchedCredit>(`/bank-transactions/${id}/reject`, token, { method: "POST" });
      setCredits((current) => current.map((c) => (c.id === id ? updated : c)));
      pushToast("Candidate suggestion rejected.", "info");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t reject this candidate.");
    } finally {
      setBusy("");
    }
  };

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">HUMAN MATCH REVIEW</div>
          <h1>Unmatched bank credits</h1>
          <p className="muted">Review a bank credit and select a batch only when the reference is clear.</p>
        </div>
      </div>
      {error && <div className="inline-error">{error}</div>}
      <section className="panel table-panel">
        <div className="panel-heading">
          <div>
            <h2>Review queue</h2>
            <p>Suggested provider and confidence are hints. Low-confidence lines are never auto-confirmed.</p>
          </div>
          <span className="small-pill">{formatInteger(total)} open</span>
        </div>
        {credits.length ? (
          <div className="match-list">
            {credits.map((credit) => (
              <article className="match-row" key={credit.id}>
                <div className="match-main">
                  <div className="match-amount">
                    <Money amountPaise={credit.amountPaise} />
                    <StatusBadge status={credit.confirmed ? "confirmed_unmatched" : "needs_review"} />
                  </div>
                  <strong>{credit.utr || "No UTR in statement"}</strong>
                  <span>{formatDate(credit.date)} · {credit.description || "No bank description"}</span>
                  <small>
                    Suggested {credit.suggestedProvider || "provider unknown"} · confidence {credit.confidence}%
                    {credit.matchRule ? ` · ${formatStatus(credit.matchRule)}` : ""} · {formatStatus(credit.reviewStatus)}
                  </small>
                </div>
                <div className="match-actions">
                  {canEdit ? (
                    <>
                      {!credit.confirmed && (
                        <button
                          type="button"
                          className="button secondary"
                          disabled={busy === credit.id}
                          onClick={() => void confirmLine(credit.id)}
                        >
                          <Check size={14} /> Confirm row
                        </button>
                      )}
                      {credit.suggestedProvider && (
                        <button
                          type="button"
                          className="button secondary"
                          disabled={busy === credit.id}
                          onClick={() => void rejectCandidate(credit.id)}
                        >
                          <XCircle size={14} /> Reject hint
                        </button>
                      )}
                      <select
                        aria-label={`Choose batch for ${credit.utr || credit.id}`}
                        value={selection[credit.id] || ""}
                        onChange={(event) => setSelection((current) => ({ ...current, [credit.id]: event.target.value }))}
                      >
                        <option value="">Select a batch…</option>
                        {batches.map((batch) => (
                          <option key={batch.id} value={batch.id}>
                            {batch.batchCode} · {formatStatus(batch.provider)} · {formatDate(batch.batchDate)}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="button primary"
                        disabled={!selection[credit.id] || busy === credit.id}
                        onClick={() => void link(credit.id)}
                      >
                        {busy === credit.id ? "Linking…" : "Review & link"}
                      </button>
                    </>
                  ) : (
                    <span className="muted">Ask a finance admin to review</span>
                  )}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<Check size={20} />}
            title="No unmatched bank credits"
            description="Unlinked bank credits will appear here after a statement is imported."
          />
        )}
        <Pagination page={page} pageSize={25} total={total} onChange={setPage} />
      </section>
    </>
  );
}

export function RefundsView({ token }: { token: string }) {
  const [data, setData] = useState<RefundResponse | null>(null);
  const [issueFilter, setIssueFilter] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    const params = new URLSearchParams({ page: String(page), pageSize: "25" });
    if (issueFilter) params.set("issue", issueFilter);
    api<RefundResponse>(`/refunds?${params.toString()}`, token)
      .then((value) => {
        if (alive) {
          setData(value);
          setError("");
        }
      })
      .catch((cause) => {
        if (alive) setError(cause instanceof Error ? cause.message : "Couldn’t load refunds.");
      });
    return () => {
      alive = false;
    };
  }, [page, issueFilter, token]);

  const columns: Column<RefundRow>[] = [
    {
      key: "refund",
      header: "Refund",
      render: (row) => (
        <div className="batch-code">
          <span className="provider-badge">R</span>
          <span>
            <strong>{row.refundCode}</strong>
            <small>Order {row.orderNumber}</small>
          </span>
        </div>
      ),
    },
    { key: "provider", header: "Provider", render: (row) => formatStatus(row.provider) },
    { key: "flow", header: "Flow", render: (row) => <span className={`flow-tag ${row.paymentType}`}>{formatStatus(row.paymentType)}</span> },
    { key: "amount", header: "Refund amount", className: "money-cell", render: (row) => <Money amountPaise={row.amountPaise} /> },
    { key: "date", header: "Refund date", render: (row) => formatDate(row.date) },
    { key: "return", header: "Return", render: (row) => formatStatus(row.returnStatus || "unknown") },
    { key: "payment", header: "Payment", render: (row) => formatStatus(row.paymentStatus || "unknown") },
    { key: "issue", header: "Issue", render: (row) => (row.issue ? <StatusBadge status={row.issue} /> : <span className="muted">No issue</span>) },
  ];

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">REFUNDS & RETURNS</div>
          <h1>Refund control</h1>
          <p className="muted">Review customer refunds against payment and return records. Flags require human verification.</p>
        </div>
      </div>
      {error && <div className="inline-error">{error}</div>}
      <div className="metric-grid three-metrics">
        {[
          ["Refunded", data?.summary.totalPaise],
          ["Potential duplicates", data?.summary.duplicatePaise],
          ["Stuck refunds", data?.summary.stuckPaise],
        ].map(([label, value]) => (
          <article className="metric-card" key={String(label)}>
            <div className="metric-top">
              <span>{label}</span>
              <span className="metric-icon rose"><ShieldAlert size={17} /></span>
            </div>
            <strong className="metric-value">{typeof value === "number" ? formatMoney(value) : "—"}</strong>
            <div className="metric-bottom">
              <span className="metric-hint">
                {data ? `${formatInteger(data.summary.count)} records · ${((data.summary.rateBps || 0) / 100).toFixed(2)}% refund rate` : "From this workspace’s records"}
              </span>
            </div>
          </article>
        ))}
      </div>

      {data?.breakdowns && (
        <div className="content-grid" style={{ marginBottom: "14px" }}>
          <BreakdownCard title="By gateway / provider" items={data.breakdowns.byProvider} />
          <BreakdownCard title="By city & flow" items={[...data.breakdowns.byFlow, ...data.breakdowns.byCity.slice(0, 3)]} />
        </div>
      )}

      <div className="filter-bar">
        <select
          aria-label="Filter refunds by issue"
          value={issueFilter}
          onChange={(event) => {
            setIssueFilter(event.target.value);
            setPage(1);
          }}
        >
          <option value="">All refund records</option>
          {["duplicate_refund", "refund_without_return", "stuck_refund", "amount_mismatch", "fee_not_reversed"].map((flag) => (
            <option key={flag} value={flag}>
              {formatStatus(flag)}
            </option>
          ))}
        </select>
      </div>

      <section className="panel table-panel">
        <div className="panel-heading">
          <div>
            <h2>Refund records</h2>
            <p>Flags are based on the stored payment and return status.</p>
          </div>
          <span className="small-pill">{formatInteger(data?.total)} total</span>
        </div>
        {data ? <DataTable rows={data.items} columns={columns} /> : <Skeleton rows={5} />}
        <Pagination page={page} pageSize={25} total={data?.total || 0} onChange={setPage} />
      </section>
      {data && data.items.length === 0 && (
        <div className="empty-panel">
          <EmptyState
            icon={<WalletCards size={20} />}
            title="No refund records match"
            description="Adjust your issue filter or import payment/return reports."
          />
        </div>
      )}
    </>
  );
}

function BreakdownCard({ title, items }: { title: string; items: BreakdownItem[] }) {
  const max = Math.max(...items.map((item) => item.paise), 1);
  return (
    <section className="panel" style={{ padding: "16px 18px" }}>
      <div className="panel-heading" style={{ marginBottom: "10px" }}>
        <h2>{title}</h2>
      </div>
      {items.length === 0 ? (
        <p className="muted" style={{ fontSize: "12px" }}>No data yet.</p>
      ) : (
        <div style={{ display: "grid", gap: "8px" }}>
          {items.slice(0, 5).map((item) => (
            <div key={item.label} style={{ display: "grid", gap: "4px" }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "11px" }}>
                <strong>{formatStatus(item.label)}</strong>
                <Money amountPaise={item.paise} />
              </div>
              <div style={{ height: "6px", borderRadius: "999px", background: "rgba(148,163,184,0.2)", overflow: "hidden" }}>
                <div style={{ height: "100%", width: `${Math.max(4, (item.paise / max) * 100)}%`, background: "var(--blue)", borderRadius: "999px" }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export function RecoveryView({ token, canEdit }: { token: string; canEdit: boolean }) {
  const { pushToast } = useToast();
  const [rows, setRows] = useState<CaseRow[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<CaseDetail | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkTarget, setBulkTarget] = useState("ready_for_review");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  const load = async (nextPage = page) => {
    try {
      const result = await api<{ items: CaseRow[]; total: number }>(`/recovery-cases?page=${nextPage}&pageSize=25`, token);
      setRows(result.items);
      setTotal(result.total);
      setError("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t load recovery cases.");
    }
  };

  useEffect(() => {
    void load(page);
  }, [page, token]);

  const open = async (row: CaseRow) => {
    setBusy(true);
    try {
      setSelected(await api<CaseDetail>(`/recovery-cases/${row.id}`, token));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t open this case.");
    } finally {
      setBusy(false);
    }
  };

  const changeStatus = async (status: string) => {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      await api(`/recovery-cases/${selected.id}/status`, token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      await load();
      setSelected({ ...selected, status });
      pushToast(`Case ${selected.caseCode} updated to ${formatStatus(status)}.`, "success");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Status update failed.");
    } finally {
      setBusy(false);
    }
  };

  const applyBulkStatus = async () => {
    if (!selectedIds.length) return;
    setBusy(true);
    setError("");
    try {
      await api("/recovery-cases/bulk-status", token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ caseIds: selectedIds, status: bulkTarget }),
      });
      pushToast(`Updated ${selectedIds.length} case(s) to ${formatStatus(bulkTarget)}.`, "success");
      setSelectedIds([]);
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Bulk update failed.");
    } finally {
      setBusy(false);
    }
  };

  const downloadEvidencePack = async (caseId: string, caseCode: string) => {
    try {
      const pack = await api<Record<string, unknown>>(`/recovery-cases/${caseId}/evidence-pack`, token);
      const blob = new Blob([JSON.stringify(pack, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${caseCode.toLowerCase()}-evidence-pack.json`;
      link.click();
      URL.revokeObjectURL(url);
      pushToast(`Downloaded evidence pack for ${caseCode}.`, "success");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t export evidence pack.");
    }
  };

  const saveNote = async () => {
    if (!selected || !note.trim()) return;
    setBusy(true);
    try {
      await api(`/recovery-cases/${selected.id}/notes`, token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note: note.trim() }),
      });
      setSelected({ ...selected, notes: `${selected.notes ? `${selected.notes}\n` : ""}${note.trim()}` });
      setNote("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t save note.");
    } finally {
      setBusy(false);
    }
  };

  const generateDraft = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const result = await api<{ draft: string }>(`/recovery-cases/${selected.id}/regenerate`, token, { method: "POST" });
      setSelected({ ...selected, draft: result.draft });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t generate draft.");
    } finally {
      setBusy(false);
    }
  };

  const saveDraft = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api(`/recovery-cases/${selected.id}/draft`, token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft: selected.draft }),
      });
      pushToast("Dispute draft saved.", "success");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t save draft.");
    } finally {
      setBusy(false);
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  };

  const columns: Column<CaseRow>[] = [
    ...(canEdit
      ? [
          {
            key: "select",
            header: "Select",
            render: (row: CaseRow) => (
              <input
                type="checkbox"
                aria-label={`Select ${row.caseCode}`}
                checked={selectedIds.includes(row.id)}
                onClick={(event) => event.stopPropagation()}
                onChange={() => toggleSelect(row.id)}
              />
            ),
          },
        ]
      : []),
    {
      key: "case",
      header: "Case",
      render: (row) => (
        <div className="batch-code">
          <span className="provider-badge">C</span>
          <span>
            <strong>{row.caseCode}</strong>
            <small>{formatStatus(row.issueType)}</small>
          </span>
        </div>
      ),
    },
    { key: "amount", header: "Amount", className: "money-cell", render: (row) => <Money amountPaise={row.amountPaise} /> },
    { key: "counterparty", header: "Counterparty", render: (row) => row.counterparty },
    { key: "deadline", header: "Deadline", render: (row) => formatDate(row.deadline) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
    { key: "owner", header: "Owner", render: (row) => row.owner || "Unassigned" },
  ];

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">RECOVERY WORKSPACE</div>
          <h1>Recovery cases</h1>
          <p className="muted">Track discrepancies from review through resolution. Nothing is sent externally without human approval.</p>
        </div>
      </div>
      {error && <div className="inline-error">{error}</div>}

      {canEdit && selectedIds.length > 0 && (
        <div className="filter-bar">
          <span><strong>{selectedIds.length}</strong> selected</span>
          <select aria-label="Bulk status target" value={bulkTarget} onChange={(event) => setBulkTarget(event.target.value)}>
            {["found", "ready_for_review", "approved", "awaiting_response", "recovered", "rejected", "written_off"].map((st) => (
              <option key={st} value={st}>
                {formatStatus(st)}
              </option>
            ))}
          </select>
          <button type="button" className="button primary" disabled={busy} onClick={() => void applyBulkStatus()}>
            Apply bulk status
          </button>
        </div>
      )}

      <section className="panel table-panel">
        <div className="panel-heading">
          <div>
            <h2>Case register</h2>
            <p>Open a case to review evidence and the dispute draft.</p>
          </div>
          <span className="small-pill">{formatInteger(total)} cases</span>
        </div>
        {rows.length ? (
          <DataTable rows={rows} columns={columns} onRowClick={open} />
        ) : (
          <EmptyState
            icon={<WalletCards size={20} />}
            title="No recovery cases yet"
            description="Potential recoveries will appear after reconciliation identifies a supported discrepancy."
          />
        )}
        <Pagination page={page} pageSize={25} total={total} onChange={setPage} />
      </section>

      <Sheet
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        eyebrow="RECOVERY CASE"
        title={selected?.caseCode || ""}
        subtitle={selected ? `${formatStatus(selected.issueType)} · ${selected.counterparty}` : undefined}
      >
        {selected && (
          <>
            <div className="three-way">
              <div><span>Potential recovery</span><Money amountPaise={selected.amountPaise} /></div>
              <div><span>Deadline</span><strong>{formatDate(selected.deadline)}</strong></div>
              <div><span>Owner</span><strong>{selected.owner || "Unassigned"}</strong></div>
            </div>
            <section className="drawer-section">
              <div className="panel-heading">
                <h3>Case status</h3>
                <button
                  type="button"
                  className="button secondary"
                  onClick={() => void downloadEvidencePack(selected.id, selected.caseCode)}
                >
                  <Download size={14} /> Evidence pack
                </button>
              </div>
              <div className="status-actions">
                {canEdit ? (
                  <>
                    <select
                      aria-label="Recovery case status"
                      value={selected.status}
                      onChange={(event) => void changeStatus(event.target.value)}
                      disabled={busy}
                    >
                      {[
                        "found",
                        "ready_for_review",
                        "approved",
                        "awaiting_response",
                        "recovered",
                        "rejected",
                        "written_off",
                        "more_information",
                        "not_yet_due",
                        "legitimate_variance",
                        "under_review",
                      ].map((status) => (
                        <option key={status} value={status}>
                          {formatStatus(status)}
                        </option>
                      ))}
                    </select>
                    <span className="status-help">External submission stays disabled until an outbound integration is configured.</span>
                  </>
                ) : (
                  <StatusBadge status={selected.status} />
                )}
              </div>
            </section>
            <section className="drawer-section">
              <h3>Evidence</h3>
              {selected.evidence.length ? (
                <ul className="evidence-list">
                  {selected.evidence.map((item, index) => (
                    <li key={index}>
                      <FileText size={15} />
                      <span>
                        {typeof item === "string"
                          ? item
                          : Object.entries(item as Record<string, unknown>)
                              .map(([key, value]) => `${formatStatus(key)}: ${String(value)}`)
                              .join(" · ")}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted small-copy">No evidence records are attached to this case.</p>
              )}
            </section>
            <section className="drawer-section">
              <div className="panel-heading">
                <h3>Dispute draft</h3>
                <button type="button" className="text-button" onClick={() => void generateDraft()} disabled={!canEdit || busy}>
                  <Sparkles size={14} /> Generate
                </button>
              </div>
              <textarea
                className="draft-editor"
                value={selected.draft || ""}
                onChange={(event) => setSelected({ ...selected, draft: event.target.value })}
                placeholder="Generate or write a factual dispute draft from this case’s evidence."
                disabled={!canEdit}
              />
              <button type="button" className="button secondary" onClick={() => void saveDraft()} disabled={!canEdit || busy}>
                Save draft
              </button>
            </section>
            <section className="drawer-section">
              <h3>Internal notes</h3>
              <div className="note-box">{selected.notes || "No notes yet."}</div>
              {canEdit && (
                <div className="note-compose">
                  <textarea value={note} onChange={(event) => setNote(event.target.value)} placeholder="Add a review note…" />
                  <button type="button" className="button primary" onClick={() => void saveNote()} disabled={busy || !note.trim()}>
                    Add note
                  </button>
                </div>
              )}
            </section>
            <section className="drawer-section">
              <h3>Activity</h3>
              <div className="activity-timeline">
                {selected.events.map((event, index) => (
                  <div className="activity-item" key={`${event.at}-${index}`}>
                    <i />
                    <div>
                      <strong>{event.action}</strong>
                      <span>{event.actor} · {new Date(event.at).toLocaleString("en-IN")}</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
            {busy && (
              <div className="drawer-busy">
                <RefreshCw size={15} /> Saving…
              </div>
            )}
          </>
        )}
      </Sheet>
    </>
  );
}

export function AssistantView({
  token,
  contextId,
  contextLabel,
  compact = false,
}: {
  token: string;
  contextId?: string;
  contextLabel?: string;
  compact?: boolean;
}) {
  const router = useRouter();
  type Message = { id: string; role: "user" | "assistant"; content: string; payload: Record<string, unknown> };
  const [messages, setMessages] = useState<Message[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    Promise.all([
      api<{ items: Message[] }>("/assistant/messages", token),
      api<{ items: string[] }>("/assistant/suggestions", token),
    ])
      .then(([history, prompts]) => {
        if (alive) {
          setMessages(history.items);
          setSuggestions(prompts.items);
        }
      })
      .catch((cause) => {
        if (alive) setError(cause instanceof Error ? cause.message : "Couldn’t load assistant history.");
      });
    return () => {
      alive = false;
    };
  }, [token]);

  const ask = async (question = input) => {
    if (!question.trim() || busy) return;
    const outgoing: Message = { id: `local-${Date.now()}`, role: "user", content: question, payload: {} };
    setMessages((current) => [...current, outgoing]);
    setInput("");
    setBusy(true);
    setError("");
    try {
      const result = await api<{
        explanation: string;
        figures: { label: string; value: string }[];
        table: Record<string, string>[];
        links: { href: string; label: string }[];
        actions: string[];
        missing: string[];
        toolsCalled?: string[];
      }>("/assistant", token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: question, ...(contextId ? { contextId } : {}) }),
      });
      setMessages((current) => [
        ...current,
        { id: `assistant-${Date.now()}`, role: "assistant", content: result.explanation, payload: result },
      ]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Assistant request failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {!compact && (
        <div className="page-heading">
          <div>
            <div className="eyebrow">VERIFIED WORKSPACE ANSWERS</div>
            <h1>Financial assistant</h1>
            <p className="muted">Answers use deterministic backend ledger tools and disclose missing data gaps.</p>
          </div>
        </div>
      )}
      {contextLabel && (
        <div className="inline-success" style={{ marginBottom: "10px" }}>
          <Sparkles size={14} /> Context attached: <strong>{contextLabel}</strong>
        </div>
      )}
      {error && <div className="inline-error">{error}</div>}
      <section className="panel assistant-panel">
        <div className="assistant-messages">
          {messages.length === 0 && !busy && (
            <div className="assistant-welcome">
              <span className="assistant-spark"><Sparkles size={20} /></span>
              <h2>Ask about your financial operations</h2>
              <p>Figures come strictly from verified backend tools. Gaps are disclosed instead of estimated.</p>
              <div className="suggestions">
                {suggestions.map((item) => (
                  <button type="button" key={item} onClick={() => void ask(item)}>
                    {item} <ArrowRight size={14} />
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((message) => (
            <article className={`chat-message ${message.role}`} key={message.id}>
              <div className="chat-avatar">{message.role === "assistant" ? <Sparkles size={15} /> : "You"}</div>
              <div className="chat-content">
                <p>{message.content}</p>
                {message.role === "assistant" && Array.isArray(message.payload.figures) && (message.payload.figures as unknown[]).length > 0 && (
                  <div className="answer-figures">
                    {(message.payload.figures as { label: string; value: string }[]).map((figure, index) => (
                      <div key={index}>
                        <span>{figure.label}</span>
                        <strong>{figure.value}</strong>
                      </div>
                    ))}
                  </div>
                )}
                {message.role === "assistant" && Array.isArray(message.payload.links) && (message.payload.links as { href: string; label: string }[]).length > 0 && (
                  <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "6px" }}>
                    {(message.payload.links as { href: string; label: string }[]).map((link) => (
                      <button
                        key={link.href}
                        type="button"
                        className="filter-chip"
                        onClick={() => router.push(link.href)}
                      >
                        {link.label} <ArrowRight size={11} />
                      </button>
                    ))}
                  </div>
                )}
                {message.role === "assistant" &&
                  Array.isArray(message.payload.missing) &&
                  (message.payload.missing as string[]).map((item, index) => (
                    <div className="answer-warning" key={index}>
                      <ShieldAlert size={14} />
                      {item}
                    </div>
                  ))}
              </div>
            </article>
          ))}
          {busy && (
            <div className="assistant-pending">
              <span /><span /><span /> Querying verified ledger tools…
            </div>
          )}
        </div>
        <div className="assistant-compose">
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void ask();
              }
            }}
            placeholder={contextLabel ? `Ask about ${contextLabel}…` : "Ask about a settlement, remittance, refund, or recovery…"}
          />
          <button type="button" className="button primary" onClick={() => void ask()} disabled={!input.trim() || busy}>
            <Send size={15} /> Ask
          </button>
        </div>
        <div className="assistant-disclaimer">The assistant queries verified backend tools only and cannot approve matches or send disputes.</div>
      </section>
    </>
  );
}

export function ReportsView({ token }: { token: string }) {
  type Report = { id: string; name: string };
  type Preview = { columns: string[]; rows: Record<string, string>[]; total: number };
  type Schedule = {
    id: string;
    reportId: string;
    cadence: string;
    dateRange: string;
    recipients: string[];
    active: boolean;
    nextRunAt: string;
    lastRunAt: string | null;
    lastStatus: string;
    lastDeliveryStatus: string;
    hasExport: boolean;
  };
  const [reports, setReports] = useState<Report[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [selected, setSelected] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [cadence, setCadence] = useState("weekly");
  const [dateRange, setDateRange] = useState("last_30_days");
  const [recipients, setRecipients] = useState("");
  const [busy, setBusy] = useState(false);
  const [scheduleBusy, setScheduleBusy] = useState(false);
  const [error, setError] = useState("");

  const loadSchedules = async () => {
    const result = await api<{ items: Schedule[] }>("/reports/schedules", token);
    setSchedules(result.items);
  };

  useEffect(() => {
    let alive = true;
    Promise.all([api<{ items: Report[] }>("/reports", token), api<{ items: Schedule[] }>("/reports/schedules", token)])
      .then(([catalog, scheduled]) => {
        if (alive) {
          setReports(catalog.items);
          setSelected(catalog.items[0]?.id || "");
          setSchedules(scheduled.items);
        }
      })
      .catch((cause) => {
        if (alive) setError(cause instanceof Error ? cause.message : "Couldn’t load reports.");
      });
    return () => {
      alive = false;
    };
  }, [token]);

  const loadPreview = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    const params = new URLSearchParams();
    if (start) params.set("start", start);
    if (end) params.set("end", end);
    try {
      setPreview(await api<Preview>(`/reports/${selected}${params.size ? `?${params.toString()}` : ""}`, token));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t create this preview.");
    } finally {
      setBusy(false);
    }
  };

  const createSchedule = async () => {
    if (!selected) return;
    setScheduleBusy(true);
    setError("");
    try {
      await api("/reports/schedules", token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reportId: selected,
          cadence,
          dateRange,
          recipients: recipients.split(",").map((email) => email.trim()).filter(Boolean),
        }),
      });
      await loadSchedules();
      setRecipients("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t schedule this report.");
    } finally {
      setScheduleBusy(false);
    }
  };

  const cancelSchedule = async (id: string) => {
    setError("");
    try {
      await api(`/reports/schedules/${id}`, token, { method: "DELETE" });
      await loadSchedules();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t cancel this schedule.");
    }
  };

  const download = () => {
    if (!selected) return;
    const params = new URLSearchParams();
    if (start) params.set("start", start);
    if (end) params.set("end", end);
    window.location.assign(`/api/v1/reports/${selected}/export${params.size ? `?${params.toString()}` : ""}`);
  };

  const downloadExcel = () => {
    if (!selected) return;
    const params = new URLSearchParams();
    if (start) params.set("start", start);
    if (end) params.set("end", end);
    window.location.assign(`/api/v1/reports/${selected}/export.xlsx${params.size ? `?${params.toString()}` : ""}`);
  };

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">REPORTING & EXPORTS</div>
          <h1>Reports</h1>
          <p className="muted">Preview the records that will be exported, then download CSV or Excel.</p>
        </div>
      </div>
      {error && <div className="inline-error">{error}</div>}
      <section className="panel report-filters">
        <label>
          Report
          <select value={selected} onChange={(event) => { setSelected(event.target.value); setPreview(null); }}>
            {reports.map((report) => (
              <option key={report.id} value={report.id}>
                {report.name}
              </option>
            ))}
          </select>
        </label>
        <label>From<input type="date" value={start} onChange={(event) => setStart(event.target.value)} /></label>
        <label>To<input type="date" value={end} onChange={(event) => setEnd(event.target.value)} /></label>
        <div className="report-actions">
          <button type="button" className="button secondary" onClick={() => void loadPreview()} disabled={busy || !selected}>
            <FileText size={15} />{busy ? "Preparing…" : "Preview"}
          </button>
          <button type="button" className="button primary" onClick={download} disabled={!selected}>
            <FileDown size={15} /> Download CSV
          </button>
          <button type="button" className="button secondary" onClick={downloadExcel} disabled={!selected}>
            <FileSpreadsheet size={15} /> Excel
          </button>
        </div>
      </section>
      {preview && (
        <section className="panel table-panel">
          <div className="panel-heading">
            <div>
              <h2>{reports.find((report) => report.id === selected)?.name}</h2>
              <p>Preview of first 100 of {formatInteger(preview.total)} filtered records</p>
            </div>
            <span className="small-pill">CSV export</span>
          </div>
          {preview.rows.length ? (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>{preview.columns.map((column) => <th key={column}>{formatStatus(column)}</th>)}</tr>
                </thead>
                <tbody>
                  {preview.rows.map((row, index) => (
                    <tr key={index}>
                      {preview.columns.map((column) => <td key={column}>{row[column] ?? "—"}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              icon={<FileDown size={20} />}
              title="No rows in this period"
              description="Choose a different date range or import more source data."
            />
          )}
        </section>
      )}
      <section className="panel schedules-panel">
        <div className="panel-heading">
          <div>
            <h2>Scheduled exports</h2>
            <p>Recurring CSVs are generated in your workspace; email recipients are optional.</p>
          </div>
        </div>
        <div className="schedule-create">
          <span className="schedule-context">{reports.find((report) => report.id === selected)?.name || "Choose a report"}</span>
          <select aria-label="Report frequency" value={cadence} onChange={(event) => setCadence(event.target.value)}>
            <option value="weekly">Every week</option>
            <option value="monthly">Every month</option>
          </select>
          <select aria-label="Report date range" value={dateRange} onChange={(event) => setDateRange(event.target.value)}>
            <option value="last_7_days">Last 7 days</option>
            <option value="last_30_days">Last 30 days</option>
            <option value="last_90_days">Last 90 days</option>
            <option value="previous_month">Previous month</option>
          </select>
          <input
            aria-label="Email recipients"
            className="schedule-email"
            type="text"
            placeholder="Emails, separated by commas (optional)"
            value={recipients}
            onChange={(event) => setRecipients(event.target.value)}
          />
          <button type="button" className="button primary" disabled={!selected || scheduleBusy} onClick={() => void createSchedule()}>
            {scheduleBusy ? "Scheduling…" : "Schedule report"}
          </button>
        </div>
        {schedules.length ? (
          <div className="schedule-list">
            {schedules.map((item) => (
              <div className="schedule-row" key={item.id}>
                <div className="schedule-info">
                  <strong>{reports.find((report) => report.id === item.reportId)?.name || item.reportId}</strong>
                  <span>
                    {item.cadence} · {item.dateRange.replaceAll("_", " ")} ·{" "}
                    {item.active ? `Next run ${new Date(item.nextRunAt).toLocaleString()}` : "Paused"}
                  </span>
                  {item.recipients.length > 0 && (
                    <small>{item.recipients.join(", ")} · email {item.lastDeliveryStatus.replaceAll("_", " ")}</small>
                  )}
                  {item.lastRunAt && (
                    <small>Last run {new Date(item.lastRunAt).toLocaleString()} · {item.lastStatus}</small>
                  )}
                </div>
                {item.hasExport && (
                  <button
                    type="button"
                    className="button secondary"
                    onClick={() => window.location.assign(`/api/v1/reports/schedules/${item.id}/download`)}
                  >
                    <FileDown size={14} /> Latest CSV
                  </button>
                )}
                {item.active && (
                  <button type="button" className="button secondary" onClick={() => void cancelSchedule(item.id)}>
                    Cancel
                  </button>
                )}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<FileText size={19} />}
            title="No scheduled exports"
            description="Choose a report and frequency to create the first one."
          />
        )}
      </section>
    </>
  );
}

export function NotificationsView({ token }: { token: string }) {
  type Notice = { id: string; title: string; body: string; href: string; read: boolean; kind: string };
  const [items, setItems] = useState<Notice[]>([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");

  const load = async (nextPage = page) => {
    try {
      const result = await api<{ items: Notice[]; total: number }>(`/notifications?page=${nextPage}&pageSize=25`, token);
      setItems(result.items);
      setTotal(result.total);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t load notifications.");
    }
  };

  useEffect(() => {
    void load(page);
  }, [page, token]);

  const markRead = async (item: Notice) => {
    try {
      await api(`/notifications/${item.id}/read`, token, { method: "POST" });
      setItems((current) => current.map((row) => (row.id === item.id ? { ...row, read: true } : row)));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t update this notification.");
    }
  };

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">WORKSPACE UPDATES</div>
          <h1>Notifications</h1>
          <p className="muted">Delayed settlements, import alerts, and scheduled report updates for this workspace.</p>
        </div>
      </div>
      {error && <div className="inline-error">{error}</div>}
      <section className="panel notifications-panel">
        {items.length ? (
          items.map((item) => (
            <article className={`notification-row ${item.read ? "read" : "unread"}`} key={item.id}>
              <span><Bell size={16} /></span>
              <div>
                <strong>{item.title}</strong>
                <p>{item.body}</p>
                <small>{formatStatus(item.kind)}</small>
              </div>
              {!item.read && (
                <button type="button" className="button secondary" onClick={() => void markRead(item)}>
                  Mark read
                </button>
              )}
            </article>
          ))
        ) : (
          <EmptyState
            icon={<Bell size={20} />}
            title="You’re all caught up"
            description="New import and scheduled report updates will show here."
          />
        )}
        <Pagination page={page} pageSize={25} total={total} onChange={setPage} />
      </section>
    </>
  );
}

function Pagination({ page, pageSize, total, onChange }: { page: number; pageSize: number; total: number; onChange: (page: number) => void }) {
  return (
    <div className="pagination">
      <span>Page {page} · {formatInteger(total)} records</span>
      <div>
        <button type="button" className="button secondary" disabled={page === 1} onClick={() => onChange(Math.max(1, page - 1))}>
          Previous
        </button>
        <button type="button" className="button secondary" disabled={page * pageSize >= total} onClick={() => onChange(page + 1)}>
          Next
        </button>
      </div>
    </div>
  );
}
