"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  ArrowDownLeft,
  ArrowRight,
  Bookmark,
  Check,
  ChevronDown,
  CreditCard,
  FileDown,
  FileUp,
  LockKeyhole,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  WalletCards,
} from "lucide-react";
import { api } from "@/src/lib/api";
import { formatDate, formatInteger, formatMoney, formatStatus } from "@/src/lib/format";
import { AppShell } from "@/src/components/shell/AppShell";
import { BrandMark } from "@/src/components/BrandMark";
import { DataTable } from "@/src/components/ui/DataTable";
import type { Column } from "@/src/components/ui/DataTable";
import { DateRangePicker, type DateRangeValue } from "@/src/components/ui/DateRangePicker";
import { EmptyState } from "@/src/components/ui/EmptyState";
import { Money } from "@/src/components/ui/Money";
import { Sheet } from "@/src/components/ui/Sheet";
import { Skeleton } from "@/src/components/ui/Skeleton";
import { StatusBadge } from "@/src/components/ui/StatusBadge";
import { Tabs } from "@/src/components/ui/Tabs";
import { useToast } from "@/src/components/ui/Toast";
import {
  AssistantView,
  MatchReviewView,
  NotificationsView,
  RecoveryView,
  RefundsView,
  ReportsView,
} from "@/src/components/screens/FinancialScreens";
import { OnboardingWizard } from "@/src/components/marketing/OnboardingWizard";
import { SettingsView } from "@/src/components/screens/SettingsView";
import { ImportMappingDialog, type ImportColumnMapping, type ImportType } from "@/src/components/screens/ImportMappingDialog";
import { RazorpayConnectDialog } from "@/src/components/screens/RazorpayConnectDialog";

type UserInfo = { id: string; name: string; email: string; mfaEnabled?: boolean };
type SessionInfo = {
  token: string;
  user: UserInfo;
  organization: { id: string; name: string; onboardingComplete?: boolean; onboardingStep?: number };
  role: string;
};
type Batch = {
  id: string;
  batchCode: string;
  flow: string;
  provider: string;
  batchDate: string;
  dueDate: string;
  utr?: string;
  expectedPaise: number;
  sourcePaise: number;
  bankPaise: number;
  expectedVsBankPaise: number;
  orderCount: number;
  status: string;
  reason: string;
};
type Summary = { paise: number; deltaPaise: number; hint: string };
type Overview = {
  range?: { start: string; end: string };
  cards: { expected: Summary; received: Summary; pending: Summary; attention: Summary };
  flow: { stage: string; paise: number }[];
  cod: { batches: number; expectedPaise: number; bankPaise: number; pendingPaise: number };
  prepaid: { batches: number; expectedPaise: number; bankPaise: number; pendingPaise: number };
  recovery: { foundPaise: number; claimedPaise: number; recoveredPaise: number; rejectedPaise: number };
  alerts: { title: string; body: string; severity: string }[];
  orderCount: number;
  trend?: { week: string; attentionPaise: number }[];
  issues: { id: string; type: string; amountPaise: number; provider: string; date: string; status: string; href?: string }[];
};
type DocumentCoverage = {
  comparisonMode: "4-way" | "3-way" | "2-way" | "incomplete";
  comparisonLabel: string;
  legs: {
    orders: { present: boolean; count: number };
    gatewaySettlements: { present: boolean; count: number };
    courierRemittances: { present: boolean; count: number };
    bankStatement: { present: boolean; count: number };
    refunds: { present: boolean; count: number };
  };
};
type Imports = {
  coverage?: DocumentCoverage;
  providers: { id: string; provider: string; status: string; lastSyncAt: string | null; lastError: string | null; credentialsHint?: string }[];
  jobs: { id: string; status: string; importType?: string; message: string; rowsRead: number; rowsSaved: number; detectedSource: string; needsReview: boolean; progressPercent?: number; createdAt: string | null }[];
  gaps: { id: string; severity: string; title: string; impact: string; action: string }[];
};
type StagedUploadFile = { file: File; kind: ImportType };
type BatchDetail = Batch & {
  feesPaise: number;
  extraPaise: number;
  missingData: boolean;
  missingNote: string;
  orders: OrderRow[];
  bankTransactions: { id: string; date: string; amountPaise: number; utr: string; description: string }[];
  timeline: { at: string; action: string }[];
};
type OrderRow = {
  id: string;
  orderNumber: string;
  orderDate: string;
  paymentType: string;
  provider: string;
  grossPaise: number;
  expectedPaise: number;
  actualPaise: number;
  differencePaise: number;
  reason: string;
  status: string;
  timeline: { stage: string; at: string; source: string; reference: string; amountPaise?: number; status: string; detail: string }[];
};
type UnmatchedCredit = {
  id: string;
  date: string;
  amountPaise: number;
  utr: string;
  description: string;
  bankName?: string;
  confidence: number;
  suggestedProvider: string;
  reviewStatus: string;
  confirmed: boolean;
};
type SavedFilterItem = {
  id: string;
  name: string;
  payload: { tab?: string; status?: string; provider?: string; q?: string };
};

function defaultDateRange(): DateRangeValue {
  const end = new Date().toISOString().slice(0, 10);
  const startDate = new Date();
  startDate.setDate(startDate.getDate() - 90);
  return { start: startDate.toISOString().slice(0, 10), end, preset: "90d" };
}

export default function Home() {
  const router = useRouter();
  const pathname = usePathname();
  const { pushToast } = useToast();
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [ready, setReady] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "signup" | "forgot">("login");
  const [view, setView] = useState("Overview");
  const [dateRange, setDateRange] = useState<DateRangeValue>(defaultDateRange);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [unmatchedCredits, setUnmatchedCredits] = useState<UnmatchedCredit[]>([]);
  const [batchTotal, setBatchTotal] = useState(0);
  const [batchPage, setBatchPage] = useState(1);
  const [reconTab, setReconTab] = useState("all");
  const [statusFilter, setStatusFilter] = useState("");
  const [providerFilter, setProviderFilter] = useState("");
  const [savedFilters, setSavedFilters] = useState<SavedFilterItem[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [imports, setImports] = useState<Imports | null>(null);
  const [selectedBatch, setSelectedBatch] = useState<BatchDetail | null>(null);
  const [selectedOrder, setSelectedOrder] = useState<OrderRow | null>(null);
  const [detailBusy, setDetailBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [authNotice, setAuthNotice] = useState("");
  const [devResetToken, setDevResetToken] = useState("");
  const [mappingFile, setMappingFile] = useState<File | null>(null);
  const [razorpayConnectOpen, setRazorpayConnectOpen] = useState(false);
  const [assistantDrawerOpen, setAssistantDrawerOpen] = useState(false);
  const [stagedFiles, setStagedFiles] = useState<StagedUploadFile[]>([]);
  const [confirmExactUtr, setConfirmExactUtr] = useState(true);
  const [batchResults, setBatchResults] = useState<{ filename: string; kind: string; status: string; rowsSaved: number; message: string }[]>([]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const mode = params.get("mode");
    if (mode === "signup") setAuthMode("signup");
    if (mode === "login") setAuthMode("login");
    const tab = params.get("tab");
    if (tab && ["all", "prepaid", "cod", "unmatched"].includes(tab)) {
      setReconTab(tab);
    }
  }, [pathname]);

  useEffect(() => {
    const routeView = pathname.includes("reconciliation")
      ? "Reconciliation"
      : pathname.includes("data-sources") || pathname.includes("sources")
        ? "Data sources"
        : pathname.includes("match-review")
          ? "Match review"
          : pathname.includes("refunds")
            ? "Refunds"
            : pathname.includes("recovery")
              ? "Recovery"
              : pathname.includes("assistant")
                ? "Assistant"
                : pathname.includes("reports")
                  ? "Reports"
                  : pathname.includes("settings")
                    ? "Settings"
                    : pathname.includes("notifications")
                      ? "Notifications"
                      : "Overview";
    setView(routeView);
  }, [pathname]);

  useEffect(() => {
    let active = true;
    try {
      const saved = localStorage.getItem("rupeetrace-session");
      if (saved) {
        const parsed = JSON.parse(saved) as SessionInfo;
        if (parsed.token) {
          localStorage.removeItem("rupeetrace-session");
        } else {
          setSession(parsed);
          api<SessionInfo>("/me")
            .then((fresh) => {
              if (!active) return;
              const synced = { ...fresh, token: "" };
              localStorage.setItem("rupeetrace-session", JSON.stringify(synced));
              setSession(synced);
            })
            .catch(() => {});
        }
      }
    } catch {
      localStorage.removeItem("rupeetrace-session");
    }
    setReady(true);
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onExpired = (event: Event) => {
      const detail = (event as CustomEvent<{ message?: string }>).detail;
      localStorage.removeItem("rupeetrace-session");
      setSession(null);
      setOverview(null);
      setAuthNotice(detail?.message || "Your session expired. Sign in again to continue.");
    };
    window.addEventListener("rupeetrace:session-expired", onExpired);
    return () => window.removeEventListener("rupeetrace:session-expired", onExpired);
  }, []);

  const loadData = useCallback(
    async (token: string, page = batchPage) => {
      try {
        const batchParams = new URLSearchParams({ page: String(page), pageSize: "25", tab: reconTab });
        if (query) batchParams.set("q", query);
        if (statusFilter) batchParams.set("status", statusFilter);
        if (providerFilter) batchParams.set("provider", providerFilter);

        const overviewParams = new URLSearchParams();
        if (dateRange.start) overviewParams.set("start", dateRange.start);
        if (dateRange.end) overviewParams.set("end", dateRange.end);

        const [summary, list, sourceList, filterList, noteList] = await Promise.all([
          api<Overview>(`/overview?${overviewParams.toString()}`, token),
          api<{ items: Batch[]; unmatched?: UnmatchedCredit[]; total: number }>(`/reconciliation/batches?${batchParams.toString()}`, token),
          api<Imports>("/data-sources", token),
          api<{ items: SavedFilterItem[] }>("/reconciliation/filters", token),
          api<{ items: { read: boolean }[] }>("/notifications?page=1&pageSize=25", token),
        ]);
        setOverview(summary);
        setBatches(list.items);
        setUnmatchedCredits(list.unmatched || []);
        setBatchTotal(list.total);
        setImports(sourceList);
        setSavedFilters(filterList.items);
        setUnreadNotifications(noteList.items.filter((item) => !item.read).length);
        setError("");
      } catch (cause) {
        if (cause instanceof Error && /session|sign in/i.test(cause.message)) {
          localStorage.removeItem("rupeetrace-session");
          setSession(null);
        } else {
          setError(cause instanceof Error ? cause.message : "Couldn’t load your workspace.");
        }
      }
    },
    [batchPage, query, reconTab, statusFilter, providerFilter, dateRange.start, dateRange.end],
  );

  useEffect(() => {
    if (session) void loadData(session.token, batchPage);
  }, [session?.user.id, session?.token, batchPage, loadData]);

  useEffect(() => {
    if (
      !session ||
      (!imports?.jobs.some((job) => ["queued", "processing"].includes(job.status)) &&
        !imports?.providers.some((provider) => provider.status === "syncing"))
    ) {
      return;
    }
    const timer = window.setInterval(() => void loadData(session.token, batchPage), 1800);
    return () => window.clearInterval(timer);
  }, [view, session?.token, imports, loadData, batchPage]);

  // Deep-link support for /app/reconciliation/<batchId> or ?order=<orderId>
  useEffect(() => {
    if (!session) return;
    const match = pathname.match(/\/app\/reconciliation\/([^/]+)$/);
    if (match?.[1]) {
      setDetailBusy(true);
      api<BatchDetail>(`/reconciliation/batches/${match[1]}`, session.token)
        .then((detail) => setSelectedBatch(detail))
        .catch(() => {})
        .finally(() => setDetailBusy(false));
    }
    const orderId = new URLSearchParams(window.location.search).get("order");
    if (orderId) {
      setDetailBusy(true);
      api<OrderRow>(`/orders/${orderId}`, session.token)
        .then((order) => setSelectedOrder(order))
        .catch(() => {})
        .finally(() => setDetailBusy(false));
    }
  }, [pathname, session?.user.id]);

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setAuthNotice("");
    const fields = new FormData(event.currentTarget);
    if (authMode === "forgot") {
      try {
        const result = await api<{ message: string; devResetToken?: string }>("/auth/forgot-password", undefined, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: fields.get("email") }),
        });
        setAuthNotice(result.message);
        setDevResetToken(result.devResetToken || "");
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Couldn’t request a password reset.");
      } finally {
        setBusy(false);
      }
      return;
    }
    const payload =
      authMode === "signup"
        ? {
            name: fields.get("name"),
            email: fields.get("email"),
            password: fields.get("password"),
            businessName: fields.get("business"),
          }
        : {
            email: fields.get("email"),
            password: fields.get("password"),
            ...(mfaCode ? { mfaCode } : {}),
          };
    try {
      const result = await api<SessionInfo>(`/auth/${authMode}`, undefined, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const browserSession = { ...result, token: "" };
      localStorage.setItem("rupeetrace-session", JSON.stringify(browserSession));
      setSession(browserSession);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(file?: File): Promise<boolean> {
    if (!file || !session) return false;
    setBusy(true);
    setError("");
    setNotice("");
    const data = new FormData();
    data.set("file", file);
    try {
      await api("/uploads", session.token, { method: "POST", body: data });
      const msg = `${file.name} was received. Processing status will appear in Data sources.`;
      setNotice(msg);
      pushToast(msg, "success");
      await loadData(session.token);
      return true;
    } catch (cause) {
      const msg = cause instanceof Error ? cause.message : "Upload failed.";
      setError(msg);
      pushToast(msg, "error");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function prepareUpload(file?: File) {
    if (!file || !session) return;
    const extension = file.name.toLowerCase().split(".").pop();
    if (extension === "csv" || extension === "xlsx" || extension === "xlsm") {
      setMappingFile(file);
      return;
    }
    await uploadFile(file);
  }

  function detectKindByName(filename: string): ImportType {
    const low = filename.toLowerCase();
    if (low.includes("refund")) return "refunds";
    if (low.includes("bank") || low.includes("statement") || low.includes("hdfc") || low.includes("icici")) return "bank";
    if (low.includes("settle") || low.includes("payout") || low.includes("remit")) return "settlements";
    return "orders";
  }

  function stageMultiFiles(fileList: FileList | null) {
    if (!fileList || fileList.length === 0) return;
    const next: StagedUploadFile[] = Array.from(fileList).map((file) => ({
      file,
      kind: detectKindByName(file.name),
    }));
    setStagedFiles((current) => [...current, ...next]);
    setBatchResults([]);
  }

  async function uploadBatchAndCompare() {
    if (!session || stagedFiles.length === 0) return;
    setBusy(true);
    setError("");
    setNotice("");
    const data = new FormData();
    stagedFiles.forEach((item) => data.append("files", item.file));
    data.set("kinds", JSON.stringify(stagedFiles.map((item) => item.kind)));
    data.set("confirmExactUtr", String(confirmExactUtr));
    try {
      const res = await api<{
        results: { filename: string; kind: string; status: string; rowsSaved: number; message: string }[];
        coverage: DocumentCoverage;
        comparison: { comparisonMode: string; batchesCompared: number; discrepanciesFound: number; recoveryCasesTotal: number; refundsFlagged: number };
      }>("/uploads/batch", session.token, { method: "POST", body: data });
      setBatchResults(res.results);
      setStagedFiles([]);
      const msg = `${res.coverage.comparisonMode.toUpperCase()} comparison complete: ${res.comparison.batchesCompared} batch(es), ${res.comparison.discrepanciesFound} discrepancies, ${res.comparison.recoveryCasesTotal} recovery case(s).`;
      setNotice(msg);
      pushToast(msg, "success");
      await loadData(session.token, 1);
    } catch (cause) {
      const msg = cause instanceof Error ? cause.message : "Batch upload failed.";
      setError(msg);
      pushToast(msg, "error");
    } finally {
      setBusy(false);
    }
  }

  async function importMappedFile(file: File, mapping: ImportColumnMapping, kind: ImportType) {
    if (!session) return;
    setBusy(true);
    setError("");
    setNotice("");
    const data = new FormData();
    data.set("file", file);
    data.set("mapping", JSON.stringify(mapping));
    data.set("kind", kind);
    try {
      await api("/uploads", session.token, { method: "POST", body: data });
      setMappingFile(null);
      const msg = `${file.name} was received. Import status will update as it is processed.`;
      setNotice(msg);
      pushToast(msg, "success");
      await loadData(session.token);
    } catch (cause) {
      throw cause instanceof Error ? cause : new Error("Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function syncProvider(provider: string) {
    if (!session) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api<{ status: string }>(`/data-sources/${provider}/sync`, session.token, { method: "POST" });
      const msg =
        result.status === "queued"
          ? `${formatStatus(provider)} sync is queued. Status will refresh here.`
          : `${formatStatus(provider)} sync completed.`;
      setNotice(msg);
      pushToast(msg, "success");
      await loadData(session.token);
    } catch (cause) {
      const msg = cause instanceof Error ? cause.message : "Couldn’t sync this provider.";
      setError(msg);
      pushToast(msg, "error");
    } finally {
      setBusy(false);
    }
  }

  async function saveCurrentFilter() {
    if (!session) return;
    const label = window.prompt("Name this filter view (e.g. Delayed COD):");
    if (!label || !label.trim()) return;
    try {
      await api("/reconciliation/filters", session.token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: label.trim(),
          payload: { tab: reconTab, status: statusFilter, provider: providerFilter, q: query },
        }),
      });
      pushToast(`Saved filter "${label.trim()}".`, "success");
      await loadData(session.token, batchPage);
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : "Couldn’t save filter.", "error");
    }
  }

  function applySavedFilter(item: SavedFilterItem) {
    setReconTab(item.payload.tab || "all");
    setStatusFilter(item.payload.status || "");
    setProviderFilter(item.payload.provider || "");
    setQuery(item.payload.q || "");
    setBatchPage(1);
  }

  async function runComparison() {
    if (!session) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api<{
        batchesCompared: number;
        discrepanciesFound: number;
        recoveryCasesTotal: number;
        refundsFlagged: number;
      }>("/reconciliation/run", session.token, { method: "POST" });
      const msg = `Compared ${res.batchesCompared} batch(es): ${res.discrepanciesFound} discrepancies, ${res.recoveryCasesTotal} recovery case(s), ${res.refundsFlagged} flagged refund(s).`;
      setNotice(msg);
      pushToast(msg, "success");
      await loadData(session.token, batchPage);
    } catch (cause) {
      const msg = cause instanceof Error ? cause.message : "Couldn’t run comparison.";
      setError(msg);
      pushToast(msg, "error");
    } finally {
      setBusy(false);
    }
  }

  async function loadSampleDataset() {
    if (!session) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api<{ filesImported: number; batchesCompared: number; refundsFlagged: number }>(
        "/workspace/load-sample",
        session.token,
        { method: "POST" },
      );
      const msg = `Loaded sample D2C dataset (${res.filesImported} file(s), ${res.batchesCompared} batch(es) compared, ${res.refundsFlagged} refund anomalies flagged).`;
      setNotice(msg);
      pushToast(msg, "success");
      await loadData(session.token, 1);
    } catch (cause) {
      const msg = cause instanceof Error ? cause.message : "Couldn’t load sample dataset.";
      setError(msg);
      pushToast(msg, "error");
    } finally {
      setBusy(false);
    }
  }

  async function openBatch(batch: Batch) {
    if (!session) return;
    setDetailBusy(true);
    setSelectedOrder(null);
    try {
      setSelectedBatch(await api<BatchDetail>(`/reconciliation/batches/${batch.id}`, session.token));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t open this batch.");
    } finally {
      setDetailBusy(false);
    }
  }

  async function openCaseFromBatch(batch: BatchDetail) {
    if (!session) return;
    setDetailBusy(true);
    try {
      const created = await api<{ id: string; caseCode: string; alreadyExists?: boolean }>(
        `/recovery-cases/from-batch/${batch.id}`,
        session.token,
        { method: "POST" },
      );
      pushToast(
        created.alreadyExists ? `Opened existing case ${created.caseCode}.` : `Created recovery case ${created.caseCode}.`,
        "success",
      );
      setSelectedBatch(null);
      router.push("/app/recovery");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : "Couldn’t create recovery case.", "error");
    } finally {
      setDetailBusy(false);
    }
  }

  async function openOrder(order: OrderRow) {
    if (!session) return;
    setDetailBusy(true);
    try {
      setSelectedOrder(await api<OrderRow>(`/orders/${order.id}`, session.token));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t open this order.");
    } finally {
      setDetailBusy(false);
    }
  }

  async function signOut() {
    try {
      await api("/auth/logout", undefined, { method: "POST" });
    } catch {
      /* A local sign-out still clears this browser. */
    }
    localStorage.removeItem("rupeetrace-session");
    setSession(null);
    setOverview(null);
    router.push("/");
  }

  function searchBatches(value: string) {
    setQuery(value);
    setBatchPage(1);
  }

  const providersInBatches = useMemo(() => {
    const set = new Set<string>(["razorpay", "cashfree", "shiprocket", "delhivery"]);
    batches.forEach((b) => set.add(b.provider));
    return Array.from(set);
  }, [batches]);

  if (!ready) {
    return (
      <div className="boot">
        <span className="brand-mark">₹</span>
      </div>
    );
  }

  if (!session) {
    return (
      <main className="auth-page">
        <section className="auth-visual">
          <div className="auth-brand">
            <BrandMark size={30} />
            <span>RupeeSutra</span>
          </div>
          <div className="visual-copy">
            <span className="eyebrow">FINANCIAL OPERATIONS, IN FOCUS</span>
            <h1>Know where every rupee stands.</h1>
            <p>Bring orders, settlements, remittances, and bank credits together in one clear view.</p>
            <div className="visual-card">
              <div className="visual-card-head">
                <span>Your financial picture</span>
                <span className="live-dot">Verified data</span>
              </div>
              <div className="visual-amount">Clear, connected, accountable.</div>
              <div className="visual-sub">Follow each amount back to its source record.</div>
              <div className="visual-bars">
                <i /><i /><i /><i /><i /><i /><i /><i /><i /><i />
                <i /><i /><i /><i /><i /><i /><i /><i /><i /><i />
              </div>
              <div className="visual-foot">
                <span><b className="green-dot" /> Source linked</span>
                <strong>Traceable</strong>
              </div>
            </div>
          </div>
          <div className="auth-note">
            <ShieldCheck size={16} /> Financial calculations stay transparent and traceable.
          </div>
        </section>

        <section className="auth-form-side">
          <form className="auth-form" onSubmit={authenticate}>
            <div className="mobile-brand">
              <BrandMark size={30} /> RupeeSutra
            </div>
            <span className="eyebrow">YOUR WORKSPACE</span>
            <h2>
              {authMode === "login"
                ? "Welcome back"
                : authMode === "signup"
                  ? "Create your workspace"
                  : "Reset your password"}
            </h2>
            <p className="muted">
              {authMode === "login"
                ? "Sign in to see your reconciliation overview."
                : authMode === "signup"
                  ? "Start bringing your financial data together."
                  : "We’ll email a time-limited password reset link if the account exists."}
            </p>
            {authMode === "signup" && (
              <label>
                Your name
                <input name="name" required minLength={2} autoComplete="name" placeholder="Asha Rao" />
              </label>
            )}
            {authMode === "signup" && (
              <label>
                Business name
                <input name="business" required minLength={2} placeholder="Acme Commerce" />
              </label>
            )}
            <label>
              Work email
              <input name="email" type="email" required autoComplete="email" placeholder="you@company.com" />
            </label>
            {authMode !== "forgot" && (
              <label>
                Password
                <input
                  name="password"
                  type="password"
                  required
                  minLength={8}
                  autoComplete={authMode === "login" ? "current-password" : "new-password"}
                  placeholder="At least 8 characters"
                />
              </label>
            )}
            {authMode === "login" && (
              <label>
                Authenticator code <span className="optional-label">optional</span>
                <input
                  value={mfaCode}
                  onChange={(event) => setMfaCode(event.target.value.replace(/\D/g, "").slice(0, 6))}
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  placeholder="6-digit code, if enabled"
                />
              </label>
            )}
            {error && <div className="form-error" role="alert">{error}</div>}
            {authNotice && (
              <div className="auth-notice" role="status">
                {authNotice}
                {devResetToken && <a href={`/reset-password?token=${encodeURIComponent(devResetToken)}`}>Open reset link</a>}
              </div>
            )}
            <button className="button primary full" disabled={busy}>
              {busy ? "Please wait…" : authMode === "login" ? "Sign in" : authMode === "signup" ? "Create account" : "Send reset link"}
              <ArrowRight size={17} />
            </button>
            {authMode === "login" && (
              <button
                className="auth-forgot"
                type="button"
                onClick={() => {
                  setAuthMode("forgot");
                  setError("");
                  setAuthNotice("");
                }}
              >
                Forgot password?
              </button>
            )}
            <div className="auth-switch">
              {authMode === "signup"
                ? "Already have a workspace?"
                : authMode === "forgot"
                  ? "Remembered your password?"
                  : "New to RupeeTrace?"}{" "}
              <button
                type="button"
                onClick={() => {
                  setAuthMode(authMode === "login" ? "signup" : "login");
                  setError("");
                  setAuthNotice("");
                  setDevResetToken("");
                }}
              >
                {authMode === "login" ? "Create an account" : "Sign in"}
              </button>
            </div>
            <div className="secure-note">
              <LockKeyhole size={14} /> Your workspace data is private to your organization.
            </div>
          </form>
        </section>
      </main>
    );
  }

  if (session.organization.onboardingComplete === false) {
    return (
      <OnboardingWizard
        token={session.token}
        organizationName={session.organization.name}
        initialStep={session.organization.onboardingStep ?? 0}
        onComplete={(businessName) =>
          setSession((current) => {
            if (!current) return current;
            const nextSession: SessionInfo = {
              ...current,
              organization: {
                ...current.organization,
                name: businessName || current.organization.name,
                onboardingComplete: true,
                onboardingStep: 4,
              },
            };
            localStorage.setItem("rupeetrace-session", JSON.stringify(nextSession));
            return nextSession;
          })
        }
      />
    );
  }

  function navigate(label: string) {
    const segment = label === "Overview" ? "overview" : label.toLowerCase().replaceAll(" & ", "-").replaceAll(" ", "-");
    router.push(`/app/${segment}`);
  }

  const cards = overview
    ? [
        { label: "Expected", data: overview.cards.expected, icon: WalletCards, tone: "blue", delta: "vs previous period" },
        { label: "Received", data: overview.cards.received, icon: ArrowDownLeft, tone: "green", delta: "vs previous period" },
        { label: "Pending", data: overview.cards.pending, icon: CreditCard, tone: "amber", delta: "not yet due or blocked" },
        { label: "Needs attention", data: overview.cards.attention, icon: Activity, tone: "rose", delta: "late, short, or unidentified" },
      ]
    : [];
  const shown = view === "Reconciliation" ? batches : batches.slice(0, 5);

  const unmatchedColumns: Column<UnmatchedCredit>[] = [
    { key: "date", header: "Credit date", render: (row) => formatDate(row.date) },
    { key: "utr", header: "UTR / Ref", render: (row) => <strong>{row.utr || "—"}</strong> },
    { key: "description", header: "Bank narration", render: (row) => row.description || "—" },
    { key: "provider", header: "Suggested", render: (row) => formatStatus(row.suggestedProvider || "unknown") },
    { key: "amount", header: "Amount", className: "money-cell", render: (row) => <Money amountPaise={row.amountPaise} /> },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.confirmed ? "confirmed_unmatched" : "needs_review"} /> },
  ];

  return (
    <AppShell
      userName={session.user.name}
      orgName={session.organization?.name || "My workspace"}
      role={session.role}
      active={view}
      batchCount={batchTotal}
      unreadNotifications={unreadNotifications}
      search={query}
      onSearch={searchBatches}
      onNavigate={navigate}
      onOpenAssistant={() => setAssistantDrawerOpen(true)}
      onSignOut={() => void signOut()}
    >
      {view === "Overview" && (
        <>
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                {new Intl.DateTimeFormat("en-IN", { weekday: "long", day: "2-digit", month: "long", year: "numeric" })
                  .format(new Date())
                  .toUpperCase()}
              </div>
              <h1>
                Good to see you, {session.user.name.split(" ")[0]}
              </h1>
              <p className="muted">AI-audited settlements, MDR leakage, and bank credits across your Paytm &amp; multi-gateway mix.</p>
            </div>
            <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
              <DateRangePicker value={dateRange} onChange={setDateRange} />
              <button type="button" className="button primary" disabled={busy} onClick={() => void runComparison()}>
                <Sparkles size={15} /> {busy ? "Comparing…" : "Compare & find discrepancies"}
              </button>
              {batchTotal === 0 && ["owner", "finance", "admin"].includes(session.role) && (
                <button type="button" className="button secondary" disabled={busy} onClick={() => void loadSampleDataset()}>
                  <FileUp size={15} /> Load sample D2C data
                </button>
              )}
              <button type="button" className="button secondary" onClick={() => void loadData(session.token)}>
                <Activity size={16} /> Refresh
              </button>
            </div>
          </div>

          {error && <div className="inline-error">{error}</div>}
          {notice && <div className="inline-success"><Check size={16} />{notice}</div>}

          <div className="metric-grid">
            {cards.map(({ label, data, icon: Icon, tone, delta }) => (
              <article className="metric-card" key={label}>
                <div className="metric-top">
                  <span>{label}</span>
                  <span className={`metric-icon ${tone}`}><Icon size={17} /></span>
                </div>
                <strong className="metric-value">{data ? <Money amountPaise={data.paise} /> : "—"}</strong>
                <div className="metric-bottom">
                  <span className="metric-hint">{delta}</span>
                  <span className={`delta ${data?.deltaPaise && data.deltaPaise > 0 ? "positive" : "neutral"}`}>
                    {data ? `${data.deltaPaise > 0 ? "+" : ""}${formatMoney(data.deltaPaise)}` : ""}
                  </span>
                </div>
              </article>
            ))}
          </div>

          {(overview?.alerts?.length ?? 0) > 0 && (
            <section
              className="data-gap-banner"
              style={{
                display: "flex",
                flexWrap: "wrap",
                alignItems: "center",
                justifyContent: "space-between",
                gap: "12px",
                padding: "14px 18px",
                borderRadius: "12px",
                background: "#fffbeb",
                border: "1px solid #fde68a",
                marginTop: "16px",
              }}
            >
              <div style={{ display: "grid", gap: "4px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "8px", color: "#92400e", fontSize: "14px" }}>
                  <ShieldAlert size={17} />
                  <strong>Data gaps affect reconciliation</strong>
                </div>
                {overview?.alerts?.slice(0, 2).map((alert, index) => (
                  <p key={`${alert.title}-${index}`} style={{ margin: 0, fontSize: "13px", color: "#78350f" }}>
                    <b>{alert.title}:</b> {alert.body}
                  </p>
                ))}
              </div>
              <button
                type="button"
                className="button secondary"
                onClick={() => navigate("Data sources")}
                style={{ whiteSpace: "nowrap" }}
              >
                Review sources <ArrowRight size={14} />
              </button>
            </section>
          )}

          <section
            className="money-flow-strip"
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
              gap: "12px",
              marginTop: "16px",
            }}
          >
            {(overview?.flow ?? []).map((step) => (
              <div
                className="money-flow-step"
                key={step.stage}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: "4px",
                  padding: "14px 16px",
                  borderRadius: "12px",
                  background: "#ffffff",
                  border: "1px solid #e2e8f0",
                }}
              >
                <span style={{ fontSize: "12px", color: "#64748b", fontWeight: 600 }}>{step.stage}</span>
                <strong style={{ fontSize: "18px", color: "#0f172a" }}><Money amountPaise={step.paise} /></strong>
              </div>
            ))}
          </section>

          <div className="content-grid">
            <section className="panel movement-panel">
              <div className="panel-heading" style={{ padding: "4px 6px 0" }}>
                <div>
                  <h2>Weekly items needing attention</h2>
                  <p>Open discrepancy value by batch week</p>
                </div>
                <button type="button" className="text-button" onClick={() => navigate("Reconciliation")}>
                  View reconciliation <ArrowRight size={15} />
                </button>
              </div>
              <AttentionChart trend={overview?.trend ?? []} />
            </section>

            <section className="panel flow-panel">
              <div className="panel-heading" style={{ padding: "4px 6px 0" }}>
                <div>
                  <h2>COD and prepaid</h2>
                  <p>Verified batch amounts in this period</p>
                </div>
                <ChevronDown size={17} />
              </div>
              <div className="flow-row">
                <div className="flow-icon blue"><WalletCards size={17} /></div>
                <div className="flow-label">
                  <strong>COD</strong>
                  <span>{formatInteger(overview?.cod?.batches)} batches · pending <Money amountPaise={overview?.cod?.pendingPaise ?? 0} /></span>
                </div>
                <div className="flow-stat">
                  <strong><Money amountPaise={overview?.cod?.bankPaise ?? 0} /></strong>
                  <span>received</span>
                </div>
              </div>
              <div className="flow-row">
                <div className="flow-icon purple"><CreditCard size={17} /></div>
                <div className="flow-label">
                  <strong>Prepaid</strong>
                  <span>{formatInteger(overview?.prepaid?.batches)} batches · pending <Money amountPaise={overview?.prepaid?.pendingPaise ?? 0} /></span>
                </div>
                <div className="flow-stat">
                  <strong><Money amountPaise={overview?.prepaid?.bankPaise ?? 0} /></strong>
                  <span>received</span>
                </div>
              </div>
              <div className="flow-footer">
                <span>Orders in range</span>
                <strong>{formatInteger(overview?.orderCount)}</strong>
              </div>
              <div className="flow-cta">
                <Sparkles size={15} />
                <span>Each amount comes from saved order, provider, and bank records.</span>
              </div>
            </section>
          </div>

          <section className="panel table-panel">
            <div className="panel-heading">
              <div>
                <h2>Recent reconciliations</h2>
                <p>Your latest settlement and remittance batches</p>
              </div>
              <button type="button" className="text-button" onClick={() => navigate("Reconciliation")}>
                See all batches <ArrowRight size={15} />
              </button>
            </div>
            <BatchTable batches={shown} loading={!overview} onSelect={openBatch} />
          </section>

          <div className="bottom-grid">
            <section className="panel attention-panel">
              <div className="panel-heading" style={{ padding: "4px 6px 0" }}>
                <div>
                  <h2>Needs your attention</h2>
                  <p>Top 5 items requiring review</p>
                </div>
                <span className="small-pill">{overview?.issues?.length ?? 0} items</span>
              </div>
              {overview?.issues?.length ? (
                overview.issues.slice(0, 5).map((issue) => (
                  <button
                    type="button"
                    className="issue-row"
                    style={{ width: "100%", border: 0, background: "transparent", textAlign: "left" }}
                    key={issue.id}
                    onClick={() => (issue.href ? router.push(issue.href) : navigate("Reconciliation"))}
                  >
                    <div className="issue-mark"><Activity size={16} /></div>
                    <div className="issue-desc">
                      <strong>{formatStatus(issue.type)}</strong>
                      <span>{issue.provider} · {issue.date}</span>
                    </div>
                    <strong className="issue-value"><Money amountPaise={issue.amountPaise} /></strong>
                    <ArrowRight size={15} className="issue-arrow" />
                  </button>
                ))
              ) : (
                <div className="empty-compact">
                  <ShieldCheck size={19} />
                  <span>{overview ? "No urgent issues in this period." : "Loading your open items…"}</span>
                </div>
              )}
            </section>

            <section className="panel recovery-summary">
              <div className="panel-heading" style={{ padding: "4px 6px 0" }}>
                <div>
                  <h2>Recovery progress</h2>
                  <p>Amounts recorded by case status</p>
                </div>
                <button type="button" className="text-button" onClick={() => navigate("Recovery")}>
                  View cases <ArrowRight size={14} />
                </button>
              </div>
              <div
                className="recovery-metrics"
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
                  gap: "12px",
                  marginTop: "12px",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    padding: "12px 14px",
                    borderRadius: "10px",
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                  }}
                >
                  <span style={{ fontSize: "12px", color: "#64748b", fontWeight: 600 }}>Found</span>
                  <strong style={{ fontSize: "17px", color: "#0f172a" }}><Money amountPaise={overview?.recovery?.foundPaise ?? 0} /></strong>
                </div>
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    padding: "12px 14px",
                    borderRadius: "10px",
                    background: "#fffbeb",
                    border: "1px solid #fde68a",
                  }}
                >
                  <span style={{ fontSize: "12px", color: "#92400e", fontWeight: 600 }}>In review / claimed</span>
                  <strong style={{ fontSize: "17px", color: "#78350f" }}><Money amountPaise={overview?.recovery?.claimedPaise ?? 0} /></strong>
                </div>
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "4px",
                    padding: "12px 14px",
                    borderRadius: "10px",
                    background: "#ecfdf5",
                    border: "1px solid #a7f3d0",
                  }}
                >
                  <span style={{ fontSize: "12px", color: "#065f46", fontWeight: 600 }}>Recovered</span>
                  <strong style={{ fontSize: "17px", color: "#047857" }}><Money amountPaise={overview?.recovery?.recoveredPaise ?? 0} /></strong>
                </div>
              </div>
            </section>
          </div>
        </>
      )}

      {view === "Reconciliation" && (
        <>
          <div className="page-heading">
            <div>
              <div className="eyebrow">FINANCIAL CONTROL</div>
              <h1>Reconciliation</h1>
              <p className="muted">Compare expected amounts, provider reports, and bank credits.</p>
            </div>
            <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
              <button type="button" className="button secondary" disabled={busy} onClick={() => void runComparison()}>
                <Sparkles size={15} /> {busy ? "Comparing…" : "Compare & find discrepancies"}
              </button>
              <label className="button primary upload-button">
                <FileUp size={16} /> Upload data
                <input
                  type="file"
                  accept=".csv,.xlsx,.xlsm,.pdf"
                  onChange={(event) => void prepareUpload(event.target.files?.[0])}
                  disabled={busy}
                />
              </label>
            </div>
          </div>

          {error && <div className="inline-error">{error}</div>}
          {notice && <div className="inline-success"><Check size={16} />{notice}</div>}

          <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "12px", marginBottom: "14px" }}>
            <Tabs
              ariaLabel="Reconciliation views"
              value={reconTab}
              onChange={(next) => {
                setReconTab(next);
                setBatchPage(1);
              }}
              options={[
                { id: "all", label: "All batches" },
                { id: "prepaid", label: "Online settlements" },
                { id: "cod", label: "COD remittances" },
                { id: "unmatched", label: "Unmatched bank credits" },
              ]}
            />
            <button type="button" className="button secondary" onClick={() => void saveCurrentFilter()}>
              <Bookmark size={14} /> Save filter
            </button>
          </div>

          <div className="filter-bar">
            <select
              aria-label="Filter by provider"
              value={providerFilter}
              onChange={(event) => {
                setProviderFilter(event.target.value);
                setBatchPage(1);
              }}
            >
              <option value="">All providers</option>
              {providersInBatches.map((prov) => (
                <option key={prov} value={prov}>
                  {formatStatus(prov)}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by match status"
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value);
                setBatchPage(1);
              }}
            >
              <option value="">All statuses</option>
              {["fully_matched", "partly_matched", "confirmed_discrepancy", "delayed", "not_yet_due", "waiting_missing_data", "legitimate_variance"].map((st) => (
                <option key={st} value={st}>
                  {formatStatus(st)}
                </option>
              ))}
            </select>

            {(statusFilter || providerFilter || query) && (
              <button
                type="button"
                className="button secondary"
                onClick={() => {
                  setStatusFilter("");
                  setProviderFilter("");
                  setQuery("");
                  setBatchPage(1);
                }}
              >
                Clear filters
              </button>
            )}

            {savedFilters.length > 0 && (
              <div className="saved-filter-chips">
                {savedFilters.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className="filter-chip"
                    onClick={() => applySavedFilter(item)}
                  >
                    {item.name}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="recon-summary">
            <div><span>Total matching</span><strong>{formatInteger(batchTotal)}</strong></div>
            <div><span>COD · this page</span><strong>{batches.filter((b) => b.flow === "cod").length}</strong></div>
            <div><span>Prepaid · this page</span><strong>{batches.filter((b) => b.flow === "prepaid").length}</strong></div>
            <div>
              <span>Need review · this page</span>
              <strong>{batches.filter((b) => !["fully_matched", "legitimate_variance", "not_yet_due"].includes(b.status)).length}</strong>
            </div>
          </div>

          <section className="panel table-panel">
            <div className="panel-heading">
              <div>
                <h2>{reconTab === "unmatched" ? "Unmatched bank credits" : "Settlement & remittance batches"}</h2>
                <p>{reconTab === "unmatched" ? "Bank inflows not yet linked to a batch" : "Three-way settlement verification"}</p>
              </div>
              <label className="table-search">
                <input
                  value={query}
                  onChange={(event) => searchBatches(event.target.value)}
                  placeholder="Filter batch or UTR"
                />
              </label>
            </div>
            {reconTab === "unmatched" ? (
              unmatchedCredits.length ? (
                <DataTable
                  rows={unmatchedCredits}
                  columns={unmatchedColumns}
                  onRowClick={() => navigate("Match review")}
                />
              ) : (
                <EmptyState
                  icon={<Check size={20} />}
                  title="No unmatched bank credits"
                  description="Unidentified bank statement credits will appear here for manual review."
                />
              )
            ) : (
              <BatchTable batches={batches} onSelect={openBatch} />
            )}
            <div className="pagination">
              <span>Page {batchPage} · {formatInteger(batchTotal)} records</span>
              <div>
                <button
                  type="button"
                  className="button secondary"
                  disabled={batchPage === 1}
                  onClick={() => setBatchPage((current) => Math.max(1, current - 1))}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="button secondary"
                  disabled={batchPage * 25 >= batchTotal}
                  onClick={() => setBatchPage((current) => current + 1)}
                >
                  Next
                </button>
              </div>
            </div>
          </section>
        </>
      )}

      {view === "Data sources" && (
        <>
          <div className="page-heading">
            <div>
              <div className="eyebrow">IMPORTS & CONNECTIONS</div>
              <h1>Data sources</h1>
              <p className="muted">Bring your commerce, settlement, remittance, and bank data together.</p>
            </div>
            <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
              {["owner", "finance", "admin"].includes(session.role) && (
                <button type="button" className="button secondary" disabled={busy} onClick={() => void loadSampleDataset()}>
                  <Sparkles size={15} /> Load sample D2C dataset
                </button>
              )}
              <label className="button primary upload-button">
                <FileUp size={16} /> Upload a file
                <input
                  type="file"
                  accept=".csv,.xlsx,.xlsm,.pdf"
                  onChange={(event) => void prepareUpload(event.target.files?.[0])}
                  disabled={busy}
                />
              </label>
            </div>
          </div>
          <div className="filter-bar" style={{ marginBottom: "14px" }}>
            <span className="muted" style={{ fontSize: "12px" }}>Download sample CSV templates:</span>
            {["orders.csv", "settlements.csv", "bank_statement.csv", "refunds.csv"].map((fname) => (
              <a key={fname} className="filter-chip" style={{ display: "inline-flex", alignItems: "center", gap: "5px", textDecoration: "none" }} href={`/api/v1/samples/${fname}`}>
                <FileDown size={12} /> {fname}
              </a>
            ))}
          </div>
          {notice && <div className="inline-success"><Check size={16} />{notice}</div>}
          {error && <div className="inline-error">{error}</div>}

          {imports?.coverage && (
            <section className="panel" style={{ padding: "18px", marginBottom: "16px" }}>
              <div className="panel-heading" style={{ marginBottom: "12px" }}>
                <div>
                  <h2>Document coverage &amp; comparison mode</h2>
                  <p>{imports.coverage.comparisonLabel}</p>
                </div>
                <StatusBadge
                  status={
                    imports.coverage.comparisonMode === "4-way" || imports.coverage.comparisonMode === "3-way"
                      ? "fully_matched"
                      : imports.coverage.comparisonMode === "2-way"
                        ? "partly_matched"
                        : "waiting_missing_data"
                  }
                />
              </div>
              <div className="recon-summary" style={{ margin: 0 }}>
                <div>
                  <span>1. Store Orders</span>
                  <strong>{imports.coverage.legs.orders.present ? `${formatInteger(imports.coverage.legs.orders.count)} rows` : "Missing"}</strong>
                </div>
                <div>
                  <span>2. Gateway Settlements (Prepaid)</span>
                  <strong>{imports.coverage.legs.gatewaySettlements.present ? `${formatInteger(imports.coverage.legs.gatewaySettlements.count)} batches` : "Missing"}</strong>
                </div>
                <div>
                  <span>3. Courier Remittances (COD)</span>
                  <strong>{imports.coverage.legs.courierRemittances.present ? `${formatInteger(imports.coverage.legs.courierRemittances.count)} batches` : "Missing"}</strong>
                </div>
                <div>
                  <span>4. Bank Statement Credits</span>
                  <strong>{imports.coverage.legs.bankStatement.present ? `${formatInteger(imports.coverage.legs.bankStatement.count)} lines` : "Missing"}</strong>
                </div>
              </div>
            </section>
          )}

          <section className="panel" style={{ padding: "18px", marginBottom: "16px" }}>
            <div className="panel-heading" style={{ marginBottom: "12px" }}>
              <div>
                <h2>Upload all documents &amp; run comparison</h2>
                <p>Select Orders, Gateway Settlements, Courier Remittances, Bank Statement, and Refunds together. Files are processed in dependency order automatically.</p>
              </div>
              <label className="button secondary upload-button">
                <FileUp size={15} /> Add multiple files
                <input
                  type="file"
                  multiple
                  accept=".csv,.xlsx,.xlsm,.pdf"
                  onChange={(event) => {
                    stageMultiFiles(event.target.files);
                    event.target.value = "";
                  }}
                  disabled={busy}
                />
              </label>
            </div>

            {stagedFiles.length > 0 && (
              <div style={{ display: "grid", gap: "10px" }}>
                {stagedFiles.map((item, idx) => (
                  <div key={`${item.file.name}-${idx}`} style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap", padding: "8px 10px", border: "1px solid var(--line)", borderRadius: "8px" }}>
                    <strong style={{ fontSize: "12px", flex: 1 }}>{item.file.name}</strong>
                    <select
                      aria-label={`Document type for ${item.file.name}`}
                      value={item.kind}
                      onChange={(event) =>
                        setStagedFiles((cur) =>
                          cur.map((entry, i) => (i === idx ? { ...entry, kind: event.target.value as ImportType } : entry)),
                        )
                      }
                      style={{ height: "32px", border: "1px solid var(--line)", borderRadius: "6px", padding: "0 8px", fontSize: "12px" }}
                    >
                      <option value="orders">1. Store Orders</option>
                      <option value="settlements">2/3. Gateway Settlements or Courier COD Remittances</option>
                      <option value="bank">4. Bank Statement</option>
                      <option value="refunds">5. Refunds &amp; Returns</option>
                    </select>
                    <button
                      type="button"
                      className="button secondary"
                      onClick={() => setStagedFiles((cur) => cur.filter((_, i) => i !== idx))}
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <label style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "12px", cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={confirmExactUtr}
                    onChange={(event) => setConfirmExactUtr(event.target.checked)}
                  />
                  <span>Confirm exact UTR matches from uploaded bank statement immediately (unmatched or non-UTR lines still stay in Match review)</span>
                </label>
                <div style={{ display: "flex", gap: "10px" }}>
                  <button type="button" className="button primary" disabled={busy} onClick={() => void uploadBatchAndCompare()}>
                    <Sparkles size={15} /> {busy ? "Importing & comparing…" : `Upload ${stagedFiles.length} file(s) & run multi-way comparison`}
                  </button>
                  <button type="button" className="button secondary" disabled={busy} onClick={() => setStagedFiles([])}>
                    Clear queue
                  </button>
                </div>
              </div>
            )}

            {batchResults.length > 0 && (
              <div style={{ display: "grid", gap: "6px", marginTop: "12px" }}>
                {batchResults.map((res, idx) => (
                  <div key={`${res.filename}-${idx}`} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px", fontSize: "12px", padding: "6px 10px", borderRadius: "7px", border: "1px solid var(--line)" }}>
                    <span><strong>{res.filename}</strong> ({res.kind}) · {res.rowsSaved} row(s) — {res.message}</span>
                    <StatusBadge status={res.status} />
                  </div>
                ))}
              </div>
            )}
          </section>
          <section className="source-grid">
            {(imports?.providers ?? []).map((source, i) => (
              <article className="panel source-card" key={source.id}>
                <div className={`source-logo source-${i}`}>{source.provider.slice(0, 1).toUpperCase()}</div>
                <strong>{formatStatus(source.provider)}</strong>
                <span className="muted">
                  {source.provider === "razorpay" ? "Read-only settlement sync" : "Manual file imports available"}
                </span>
                <span className={`source-status ${source.status}`}>
                  <i /> {formatStatus(source.status)}
                  {source.provider === "razorpay" && source.credentialsHint ? ` · ${formatStatus(source.credentialsHint)} mode` : ""}
                </span>
                {source.lastError && <span className="source-error">{source.lastError}</span>}
                {source.provider === "razorpay" ? (
                  <>
                    <button type="button" className="button secondary" onClick={() => setRazorpayConnectOpen(true)}>
                      {source.status === "connected" ? "Update credentials" : "Connect Razorpay"}
                      <ArrowRight size={14} />
                    </button>
                    {source.status === "connected" && (
                      <button type="button" className="button secondary" disabled={busy} onClick={() => void syncProvider("razorpay")}>
                        {busy ? "Syncing…" : "Sync now"}
                        <ArrowRight size={14} />
                      </button>
                    )}
                  </>
                ) : (
                  <button
                    type="button"
                    className="button secondary"
                    onClick={() =>
                      setNotice(
                        `Live ${formatStatus(source.provider)} synchronization is not configured yet. Upload its reports to reconcile the data today.`,
                      )
                    }
                  >
                    Connection details <ArrowRight size={14} />
                  </button>
                )}
              </article>
            ))}
          </section>
          <section className="panel table-panel">
            <div className="panel-heading">
              <div>
                <h2>Recent imports</h2>
                <p>Uploads and processing status</p>
              </div>
              <FileDown size={18} className="muted-icon" />
            </div>
            {imports?.jobs.length ? (
              <div className="import-list">
                {imports.jobs.map((job) => (
                  <div className="import-row" key={job.id}>
                    <div className="provider-badge"><FileUp size={13} /></div>
                    <div className="import-main">
                      <strong>{job.detectedSource || "Uploaded file"}{job.importType ? ` · ${formatStatus(job.importType)}` : ""}</strong>
                      <span>
                        {job.createdAt ? new Date(job.createdAt).toLocaleString("en-IN") : "Recently"} ·{" "}
                        {job.rowsSaved.toLocaleString("en-IN")} rows saved
                        {job.needsReview ? " · review required" : ""}
                      </span>
                      {job.message && <small>{job.message}</small>}
                      <div style={{ height: "4px", width: "100%", maxWidth: "220px", borderRadius: "999px", background: "rgba(148,163,184,0.22)", marginTop: "4px", overflow: "hidden" }}>
                        <div style={{ height: "100%", width: `${job.progressPercent ?? 100}%`, background: job.status === "failed" ? "#c44f63" : "var(--blue)" }} />
                      </div>
                    </div>
                    <StatusBadge status={job.status} />
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<FileUp size={22} />}
                title="No recent imports"
                description="Upload a source file to start your first reconciliation."
              />
            )}
          </section>
          {Boolean(imports?.gaps.length) && (
            <section className="panel gaps-panel">
              <div className="panel-heading" style={{ padding: "4px 6px 0" }}>
                <div>
                  <h2>Data gaps</h2>
                  <p>Known data issues and their impact</p>
                </div>
              </div>
              {imports?.gaps.map((gap) => (
                <div className="gap-row" key={gap.id}>
                  <span className={`gap-severity ${gap.severity}`}>{formatStatus(gap.severity)}</span>
                  <div>
                    <strong>{gap.title}</strong>
                    <span>{gap.impact}</span>
                  </div>
                </div>
              ))}
            </section>
          )}
        </>
      )}

      {view === "Refunds" && <RefundsView token="" />}
      {view === "Recovery" && <RecoveryView token="" canEdit={["owner", "finance"].includes(session.role)} />}
      {view === "Assistant" && <AssistantView token="" />}
      {view === "Match review" && <MatchReviewView token="" canEdit={["owner", "finance", "admin"].includes(session.role)} />}
      {view === "Reports" && <ReportsView token="" />}
      {view === "Notifications" && <NotificationsView token="" />}
      {!["Overview", "Reconciliation", "Data sources", "Refunds", "Recovery", "Assistant", "Match review", "Reports", "Settings", "Notifications"].includes(view) && (
        <section className="panel coming-panel">
          <div className="coming-icon"><Sparkles size={21} /></div>
          <div className="eyebrow">IN YOUR WORKSPACE</div>
          <h1>{view}</h1>
          <p>This workflow is being built. Your reconciliation data remains available from Overview and Reconciliation.</p>
          <button type="button" className="button secondary" onClick={() => navigate("Overview")}>
            Back to overview <ArrowRight size={15} />
          </button>
        </section>
      )}
      {view === "Settings" && (
        <SettingsView
          token=""
          role={session.role}
          mfaEnabled={Boolean(session.user.mfaEnabled)}
          onMfaEnabled={() =>
            setSession((current) => (current ? { ...current, user: { ...current.user, mfaEnabled: true } } : current))
          }
        />
      )}

      {selectedBatch && (
        <BatchDrawer
          batch={selectedBatch}
          onClose={() => {
            setSelectedBatch(null);
            setSelectedOrder(null);
          }}
          onSelectOrder={openOrder}
          onCreateRecovery={["owner", "finance"].includes(session.role) ? () => void openCaseFromBatch(selectedBatch) : undefined}
          busy={detailBusy}
        />
      )}
      {selectedOrder && <OrderDrawer order={selectedOrder} onClose={() => setSelectedOrder(null)} busy={detailBusy} />}
      <Sheet
        open={assistantDrawerOpen}
        onClose={() => setAssistantDrawerOpen(false)}
        eyebrow="VERIFIED ASSISTANT"
        title="Financial assistant"
        subtitle={selectedOrder ? `Context: Order ${selectedOrder.orderNumber}` : selectedBatch ? `Context: Batch ${selectedBatch.batchCode}` : "Workspace-wide ledger queries"}
      >
        <AssistantView
          token={session.token}
          contextId={selectedOrder?.id || selectedBatch?.id}
          contextLabel={selectedOrder?.orderNumber || selectedBatch?.batchCode}
          compact
        />
      </Sheet>
      {mappingFile && (
        <ImportMappingDialog
          token={session.token}
          file={mappingFile}
          onCancel={() => setMappingFile(null)}
          onImport={(mapping, kind) => importMappedFile(mappingFile, mapping, kind)}
        />
      )}
      {razorpayConnectOpen && (
        <RazorpayConnectDialog
          token={session.token}
          onClose={() => setRazorpayConnectOpen(false)}
          onConnected={(mode) => {
            setRazorpayConnectOpen(false);
            pushToast(`Razorpay connected in ${mode} mode.`, "success");
            void loadData(session.token, batchPage);
          }}
        />
      )}
    </AppShell>
  );
}

function BatchTable({
  batches,
  loading = false,
  onSelect,
}: {
  batches: Batch[];
  loading?: boolean;
  onSelect?: (batch: Batch) => void;
}) {
  const columns: Column<Batch>[] = [
    {
      key: "batch",
      header: "Batch",
      render: (batch) => (
        <div className="batch-code">
          <span className="provider-badge">{batch.provider.slice(0, 1).toUpperCase()}</span>
          <span>
            <strong>{batch.batchCode}</strong>
            <small>{batch.utr || batch.id}</small>
          </span>
        </div>
      ),
    },
    {
      key: "flow",
      header: "Flow",
      render: (batch) => <span className={`flow-tag ${batch.flow}`}>{formatStatus(batch.flow)}</span>,
    },
    { key: "provider", header: "Provider", render: (batch) => formatStatus(batch.provider) },
    { key: "date", header: "Batch date", render: (batch) => formatDate(batch.batchDate) },
    { key: "orders", header: "Orders", render: (batch) => formatInteger(batch.orderCount) },
    { key: "expected", header: "Expected", className: "money-cell", render: (batch) => <Money amountPaise={batch.expectedPaise} /> },
    { key: "received", header: "Received", className: "money-cell", render: (batch) => <Money amountPaise={batch.bankPaise} /> },
    { key: "status", header: "Status", render: (batch) => <StatusBadge status={batch.status} /> },
  ];
  if (loading) return <Skeleton rows={4} />;
  if (!batches.length) {
    return (
      <EmptyState
        icon={<FileUp size={22} />}
        title="No reconciliation batches yet"
        description="Upload an order, settlement, remittance, or bank file to get started."
      />
    );
  }
  return <DataTable rows={batches} columns={columns} onRowClick={onSelect} />;
}

function BatchDrawer({
  batch,
  onClose,
  onSelectOrder,
  onCreateRecovery,
  busy,
}: {
  batch: BatchDetail;
  onClose: () => void;
  onSelectOrder: (order: OrderRow) => void;
  onCreateRecovery?: () => void;
  busy: boolean;
}) {
  return (
    <Sheet
      open
      onClose={onClose}
      eyebrow={`${batch.flow === "cod" ? "4-WAY COD" : "3-WAY PREPAID"} · ${formatStatus(batch.provider)}`}
      title={batch.batchCode}
      subtitle={`${formatDate(batch.batchDate)} · due ${formatDate(batch.dueDate)}`}
    >
      {batch.missingData && (
        <div className="drawer-warning">
          <strong>Data needed</strong>
          <span>{batch.missingNote || "This comparison may be incomplete until the missing source file is available."}</span>
        </div>
      )}
      <div className="three-way">
        <div><span>Expected</span><Money amountPaise={batch.expectedPaise} /></div>
        <div><span>Provider report</span><Money amountPaise={batch.sourcePaise} /></div>
        <div><span>Bank received</span><Money amountPaise={batch.bankPaise} /></div>
      </div>
      <div className="variance-line">
        <span>Expected vs bank</span>
        <strong className={batch.expectedVsBankPaise > 0 ? "variance-negative" : "variance-positive"}>
          <Money amountPaise={batch.expectedVsBankPaise} />
        </strong>
        <StatusBadge status={batch.status} />
        {onCreateRecovery && batch.expectedVsBankPaise > 0 && (
          <button type="button" className="button secondary" disabled={busy} onClick={onCreateRecovery}>
            Open recovery case
          </button>
        )}
      </div>
      <section className="drawer-section">
        <div className="panel-heading">
          <div>
            <h3>Orders in this batch</h3>
            <p>{formatInteger(batch.orderCount)} order records</p>
          </div>
        </div>
        {busy ? (
          <Skeleton rows={2} />
        ) : batch.orders.length ? (
          <div className="order-list">
            {batch.orders.map((order) => (
              <button type="button" className="order-list-row" key={order.id} onClick={() => onSelectOrder(order)}>
                <span>
                  <strong>{order.orderNumber}</strong>
                  <small>{formatStatus(order.paymentType)} · expected {formatMoney(order.expectedPaise)}</small>
                </span>
                <span className="order-list-end">
                  <Money amountPaise={order.actualPaise} />
                  <StatusBadge status={order.status} />
                </span>
                <ArrowRight size={15} />
              </button>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<WalletCards size={20} />}
            title="No orders in this batch"
            description="The provider and bank comparison is available above."
          />
        )}
      </section>
      <section className="drawer-section">
        <h3>Bank credits linked ({batch.bankTransactions.length})</h3>
        {batch.bankTransactions.length ? (
          <div className="order-list">
            {batch.bankTransactions.map((txn) => (
              <div className="order-list-row" key={txn.id}>
                <span>
                  <strong>{txn.utr || "Bank entry"}</strong>
                  <small>{formatDate(txn.date)} · {txn.description}</small>
                </span>
                <span className="order-list-end"><Money amountPaise={txn.amountPaise} /></span>
              </div>
            ))}
          </div>
        ) : (
          <p className="muted" style={{ fontSize: "12px" }}>No confirmed bank credit linked yet. Check Match review if a credit arrived.</p>
        )}
      </section>
      <section className="drawer-section">
        <h3>Batch activity</h3>
        <div className="activity-timeline">
          {batch.timeline.map((event, index) => (
            <div className="activity-item" key={`${event.at}-${index}`}>
              <i />
              <div>
                <strong>{event.action}</strong>
                <span>{event.at}</span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </Sheet>
  );
}

function OrderDrawer({ order, onClose, busy }: { order: OrderRow; onClose: () => void; busy: boolean }) {
  return (
    <Sheet
      open
      onClose={onClose}
      eyebrow="ORDER DETAIL"
      title={order.orderNumber}
      subtitle={`${formatDate(order.orderDate)} · ${formatStatus(order.paymentType)}`}
      className="order-drawer"
    >
      <div className="three-way order-values">
        <div><span>Gross</span><Money amountPaise={order.grossPaise} /></div>
        <div><span>Expected net</span><Money amountPaise={order.expectedPaise} /></div>
        <div><span>Received</span><Money amountPaise={order.actualPaise} /></div>
      </div>
      {order.differencePaise > 0 && (
        <div className="drawer-warning">
          <strong>{formatStatus(order.reason || "discrepancy")}</strong>
          <span>Recorded difference: <Money amountPaise={order.differencePaise} /></span>
        </div>
      )}
      <section className="drawer-section">
        <h3>Financial timeline</h3>
        {busy ? (
          <Skeleton rows={3} />
        ) : (
          <div className="activity-timeline">
            {order.timeline.map((event, index) => (
              <div className="activity-item" key={`${event.stage}-${index}`}>
                <i className={event.status} />
                <div>
                  <strong>{event.stage}</strong>
                  <span>
                    {event.at ? new Date(event.at).toLocaleString("en-IN") : ""} · {event.source} · {event.reference}
                  </span>
                  <p>
                    {event.detail}
                    {event.amountPaise !== undefined ? ` · ${formatMoney(event.amountPaise)}` : ""}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </Sheet>
  );
}

function AttentionChart({ trend }: { trend: { week: string; attentionPaise: number }[] }) {
  const points = trend.slice(-10);
  const max = Math.max(...points.map((point) => point.attentionPaise), 0);
  return (
    <>
      <div className="chart-area">
        <div className="chart-y">
          <span>{max ? formatMoney(max) : "—"}</span>
          <span>{max ? formatMoney(Math.round(max / 2)) : "—"}</span>
          <span>{max ? formatMoney(0) : "—"}</span>
        </div>
        <div className="chart">
          <div className="chart-lines"><i /><i /><i /></div>
          <div className="chart-bars">
            {points.map((point) => (
              <div key={point.week} className="chart-column">
                <span
                  title={`${point.week}: ${formatMoney(point.attentionPaise)}`}
                  style={{ height: `${max ? Math.max(point.attentionPaise ? 7 : 2, (point.attentionPaise / max) * 100) : 2}%` }}
                />
              </div>
            ))}
          </div>
          <div className="chart-x">
            {points.length ? (
              [points[0], ...(points.length > 2 ? [points[Math.floor((points.length - 1) / 2)]] : []), ...(points.length > 1 ? [points[points.length - 1]] : [])].map(
                (point, index) => (
                  <span key={`${point.week}-${index}`}>
                    {new Date(`${point.week}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}
                  </span>
                ),
              )
            ) : (
              <span>Upload financial data to see weekly trends</span>
            )}
          </div>
        </div>
      </div>
      <div className="chart-legend">
        <span><i className="legend-blue" /> Open discrepancy value</span>
        <span className="chart-note">Calculated from verified batch records</span>
      </div>
    </>
  );
}
