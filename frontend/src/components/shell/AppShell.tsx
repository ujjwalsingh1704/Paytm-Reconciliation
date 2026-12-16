"use client";

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useRouter } from "next/navigation";
import { BrandMark } from "@/src/components/BrandMark";
import {
  Activity,
  ArrowRight,
  Bell,
  ChevronDown,
  CircleHelp,
  Command,
  CreditCard,
  FileDown,
  FileUp,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings2,
  Sparkles,
  Sun,
  WalletCards,
  X,
} from "lucide-react";
import { api } from "@/src/lib/api";
import { Dialog } from "@/src/components/ui/Dialog";
import { formatStatus } from "@/src/lib/format";

const navigation = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Reconciliation", icon: Activity },
  { label: "Match review", icon: WalletCards },
  { label: "Data sources", icon: FileUp },
  { label: "Refunds", icon: CreditCard },
  { label: "Recovery", icon: WalletCards },
  { label: "Reports", icon: FileDown },
  { label: "Assistant", icon: Sparkles },
];

type SearchResultItem = {
  kind: string;
  label: string;
  detail: string;
  href: string;
};

export function AppShell({
  children,
  userName,
  orgName,
  role,
  active,
  batchCount = 0,
  unreadNotifications = 0,
  search,
  onSearch,
  onNavigate,
  onOpenAssistant,
  onSignOut,
}: {
  children: ReactNode;
  userName: string;
  orgName: string;
  role: string;
  active: string;
  batchCount?: number;
  unreadNotifications?: number;
  search: string;
  onSearch: (value: string) => void;
  onNavigate: (label: string) => void;
  onOpenAssistant?: () => void;
  onSignOut: () => void;
}) {
  const router = useRouter();
  const cmdInputRef = useRef<HTMLInputElement>(null);
  const [dark, setDark] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [cmdQuery, setCmdQuery] = useState("");
  const [cmdResults, setCmdResults] = useState<SearchResultItem[]>([]);
  const [cmdBusy, setCmdBusy] = useState(false);

  useEffect(() => {
    const storedDark = localStorage.getItem("rupeetrace-theme") === "dark";
    setDark(storedDark);
    document.documentElement.classList.toggle("dark", storedDark);

    const storedCollapsed = localStorage.getItem("rupeetrace-sidebar-collapsed") === "true";
    setCollapsed(storedCollapsed);
  }, []);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("rupeetrace-theme", next ? "dark" : "light");
  };

  const toggleCollapse = () => {
    const next = !collapsed;
    setCollapsed(next);
    localStorage.setItem("rupeetrace-sidebar-collapsed", String(next));
  };

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (!paletteOpen) return;
    window.setTimeout(() => cmdInputRef.current?.focus(), 20);
  }, [paletteOpen]);

  useEffect(() => {
    if (!paletteOpen) return;
    const trimmed = cmdQuery.trim();
    if (trimmed.length < 2) {
      setCmdResults([]);
      setCmdBusy(false);
      return;
    }
    let alive = true;
    setCmdBusy(true);
    const timer = window.setTimeout(() => {
      api<{ items: SearchResultItem[] }>(`/search?q=${encodeURIComponent(trimmed)}&pageSize=12`)
        .then((res) => {
          if (alive) setCmdResults(res.items || []);
        })
        .catch(() => {
          if (alive) setCmdResults([]);
        })
        .finally(() => {
          if (alive) setCmdBusy(false);
        });
    }, 180);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [cmdQuery, paletteOpen]);

  const navigateResult = (href: string) => {
    setPaletteOpen(false);
    setCmdQuery("");
    router.push(href);
  };

  return (
    <div className={`shell ${collapsed ? "sidebar-collapsed" : ""} ${mobileOpen ? "nav-open" : ""}`}>
      <aside className={`sidebar ${mobileOpen ? "open" : ""}`} id="app-sidebar">
        <div className="sidebar-brand">
          <BrandMark size={30} />
          {!collapsed && <span>RupeeSutra</span>}
          <button
            type="button"
            className="icon-button sidebar-collapse-btn"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={toggleCollapse}
          >
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
          <button
            type="button"
            className="icon-button sidebar-close"
            aria-label="Close menu"
            onClick={() => setMobileOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <button
          type="button"
          className="workspace-switch"
          onClick={() => {
            onNavigate("Settings");
            setMobileOpen(false);
          }}
          title={orgName || "My workspace"}
        >
          <div className="workspace-avatar">{orgName.slice(0, 1) || "W"}</div>
          {!collapsed && (
            <>
              <div className="workspace-meta">
                <strong>{orgName || "My workspace"}</strong>
                <span>Workspace</span>
              </div>
              <ChevronDown size={15} />
            </>
          )}
        </button>

        {!collapsed && <div className="nav-label">WORKSPACE</div>}
        <nav aria-label="Workspace sections">
          {navigation.map(({ label, icon: Icon }) => (
            <button
              type="button"
              key={label}
              title={collapsed ? label : undefined}
              className={`nav-item ${active === label ? "active" : ""}`}
              onClick={() => {
                onNavigate(label);
                setMobileOpen(false);
              }}
            >
              <Icon size={18} />
              {!collapsed && <span>{label}</span>}
              {!collapsed && label === "Reconciliation" && batchCount > 0 && (
                <span className="nav-count">{batchCount}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <button
            type="button"
            className={`nav-item ${active === "Settings" ? "active" : ""}`}
            title={collapsed ? "Settings" : undefined}
            onClick={() => {
              onNavigate("Settings");
              setMobileOpen(false);
            }}
          >
            <Settings2 size={18} />
            {!collapsed && <span>Settings</span>}
          </button>
          <button
            type="button"
            className="nav-item"
            title={collapsed ? "Help & support" : undefined}
            onClick={() => {
              onNavigate("Help & support");
              setMobileOpen(false);
            }}
          >
            <CircleHelp size={18} />
            {!collapsed && <span>Help & support</span>}
          </button>
          <div className="user-card">
            <div className="user-avatar">{userName.slice(0, 1).toUpperCase()}</div>
            {!collapsed && (
              <div className="user-meta">
                <strong>{userName}</strong>
                <span>{role}</span>
              </div>
            )}
            <button type="button" className="icon-button" aria-label="Sign out" onClick={onSignOut}>
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>

      {mobileOpen && (
        <button
          type="button"
          className="nav-scrim"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <main className="main-area">
        <header className="topbar">
          <div className="top-left">
            <button
              type="button"
              className="icon-button mobile-menu"
              aria-label="Open navigation"
              onClick={() => setMobileOpen(true)}
            >
              <Menu size={19} />
            </button>
            <div className="breadcrumb">
              Workspace <span>/</span> <strong>{active}</strong>
            </div>
          </div>

          <div className="top-actions">
            <div className="global-search-group">
              <label className="global-search">
                <Search size={16} />
                <input
                  value={search}
                  onChange={(event) => onSearch(event.target.value)}
                  placeholder="Filter batches or open ⌘K…"
                />
                <button
                  type="button"
                  className="kbd-trigger"
                  aria-label="Open global workspace search"
                  onClick={() => setPaletteOpen(true)}
                >
                  <kbd>
                    <Command size={11} /> K
                  </kbd>
                </button>
              </label>
            </div>

            {onOpenAssistant && (
              <button
                type="button"
                className="button secondary"
                style={{ height: "32px", padding: "0 10px", fontSize: "11px" }}
                onClick={onOpenAssistant}
              >
                <Sparkles size={14} /> Ask AI
              </button>
            )}

            <button
              type="button"
              className="icon-button"
              aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
              onClick={toggleTheme}
            >
              {dark ? <Sun size={17} /> : <Moon size={17} />}
            </button>

            <button
              type="button"
              className="icon-button notification-button"
              aria-label={`Notifications${unreadNotifications > 0 ? ` (${unreadNotifications} unread)` : ""}`}
              onClick={() => onNavigate("Notifications")}
            >
              <Bell size={18} />
              {unreadNotifications > 0 && <span className="notif-badge">{unreadNotifications}</span>}
            </button>

            <div className="top-avatar" aria-hidden="true">
              {userName.slice(0, 1).toUpperCase()}
            </div>
          </div>
        </header>

        <div className="page-content">
          {children}
          <footer className="page-footer">
            <span>
              RupeeSutra <span>·</span> Financial clarity, built on verified data.
            </span>
            <span>
              <span className="shield-symbol">✓</span> Workspace data stays private
            </span>
          </footer>
        </div>
      </main>

      <Dialog
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        title="Search workspace"
        subtitle="Find orders, settlements, UTR references, bank credits, or recovery cases."
        maxWidth="600px"
      >
        <div className="cmd-search-box">
          <Search size={16} />
          <input
            ref={cmdInputRef}
            type="search"
            value={cmdQuery}
            onChange={(event) => setCmdQuery(event.target.value)}
            placeholder="Type an order #, batch code, UTR, or amount (e.g. NS-1102 or HDFCR)…"
            aria-label="Global workspace search"
          />
        </div>
        <div className="cmd-results">
          {cmdQuery.trim().length < 2 ? (
            <p className="cmd-hint">Enter at least 2 characters to search across verified ledger records.</p>
          ) : cmdBusy ? (
            <p className="cmd-hint">Searching ledger…</p>
          ) : cmdResults.length === 0 ? (
            <p className="cmd-hint">No matching orders, batches, bank entries, or recovery cases found.</p>
          ) : (
            cmdResults.map((item, idx) => (
              <button
                key={`${item.kind}-${item.label}-${idx}`}
                type="button"
                className="cmd-result-row"
                onClick={() => navigateResult(item.href)}
              >
                <span className={`cmd-kind cmd-kind-${item.kind}`}>{formatStatus(item.kind)}</span>
                <span className="cmd-main">
                  <strong>{item.label}</strong>
                  <small>{formatStatus(item.detail)}</small>
                </span>
                <ArrowRight size={14} />
              </button>
            ))
          )}
        </div>
      </Dialog>
    </div>
  );
}

export const appNavigation = navigation.map(({ label }) => label);
