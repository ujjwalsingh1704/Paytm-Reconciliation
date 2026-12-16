"use client";

import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/src/lib/api";
import { formatDate, formatStatus } from "@/src/lib/format";
import { Bell, Key, KeyRound, Plus, Save, ShieldCheck, Trash2, Users, WalletCards } from "lucide-react";
import { useToast } from "@/src/components/ui/Toast";

type Member = { id: string; name: string; email: string; role: string };
type RateCard = { id: string; provider: string; label: string; feeBps: number; fixedFeePaise: number; gstPercent: number; settlementDays: number; effectiveFrom: string; version?: number };
type AuditEntry = { id: string; at: string; actor: string; role: string; action: string; summary: string };
type ApiKeyItem = { id: string; name: string; prefix: string; revokedAt: string | null; createdAt: string };
type NotificationPrefs = { emailDelays: boolean; emailFailedImports: boolean; emailDeadlines: boolean; emailReports: boolean };
type SettingsData = {
  organization: { name: string; timezone: string; currency: string; dateFormat: string; monthlyOrders: string; codShare: string; platforms: string[] };
  members: Member[];
  rateCards: RateCard[];
  audit: AuditEntry[];
  apiKeys?: ApiKeyItem[];
  notificationPreferences?: NotificationPrefs;
};

export function SettingsView({ token, role, mfaEnabled, onMfaEnabled }: { token: string; role: string; mfaEnabled: boolean; onMfaEnabled: () => void }) {
  const { pushToast } = useToast();
  const [data, setData] = useState<SettingsData | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [inviteLink, setInviteLink] = useState("");
  const [busy, setBusy] = useState(false);
  const [mfaSecret, setMfaSecret] = useState("");
  const [mfaUri, setMfaUri] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [auditAction, setAuditAction] = useState("");
  const [auditQuery, setAuditQuery] = useState("");
  const [newKeyName, setNewKeyName] = useState("");
  const [createdKeySecret, setCreatedKeySecret] = useState("");
  const canAdmin = ["owner", "admin"].includes(role);
  const canManageRates = ["owner", "finance", "admin"].includes(role);

  async function load(action = auditAction, query = auditQuery) {
    setError("");
    const params = new URLSearchParams();
    if (action) params.set("auditAction", action);
    if (query.trim()) params.set("auditQuery", query.trim());
    try {
      setData(await api<SettingsData>(`/settings${params.size ? `?${params.toString()}` : ""}`, token));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t load workspace settings.");
    }
  }

  useEffect(() => {
    void load();
  }, [token, auditAction]);

  async function submit(event: FormEvent<HTMLFormElement>, path: string, message: string) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    setInviteLink("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const payload = Object.fromEntries(fields.entries());
      const result = await api<{ delivery?: string; devSetupToken?: string }>(path, token, {
        method: path.includes("organization") ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (path.includes("invites")) {
        setNotice(
          result.delivery === "sent"
            ? "Member invitation sent by email."
            : result.delivery === "recorded"
              ? "Member added, but the setup email was not delivered. Configure SMTP and invite them again."
              : "Member role updated.",
        );
        if (result.devSetupToken) setInviteLink(`/reset-password?token=${encodeURIComponent(result.devSetupToken)}`);
      } else setNotice(message);
      await load();
      if (path.includes("invites") || path.includes("rate-cards")) form.reset();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t save these settings.");
    } finally {
      setBusy(false);
    }
  }

  async function startMfa() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api<{ secret: string; otpauthUri: string }>("/auth/mfa", token, { method: "POST" });
      setMfaSecret(result.secret);
      setMfaUri(result.otpauthUri);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t start MFA setup.");
    } finally {
      setBusy(false);
    }
  }

  async function verifyMfa() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api("/auth/mfa/verify", token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: mfaCode }),
      });
      setMfaSecret("");
      setMfaUri("");
      setMfaCode("");
      onMfaEnabled();
      setNotice("Multi-factor authentication is enabled.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "That authenticator code was not accepted.");
    } finally {
      setBusy(false);
    }
  }

  async function createApiKey() {
    if (!newKeyName.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await api<{ secretKey: string }>("/settings/api-keys", token, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: newKeyName.trim() }),
      });
      setCreatedKeySecret(res.secretKey);
      setNewKeyName("");
      pushToast("API key created. Copy it now—it won’t be shown again.", "success");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t create API key.");
    } finally {
      setBusy(false);
    }
  }

  async function revokeApiKey(id: string) {
    setBusy(true);
    setError("");
    try {
      await api(`/settings/api-keys/${id}`, token, { method: "DELETE" });
      pushToast("API key revoked.", "info");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t revoke API key.");
    } finally {
      setBusy(false);
    }
  }

  async function togglePref(key: keyof NotificationPrefs) {
    if (!data?.notificationPreferences) return;
    const next = { ...data.notificationPreferences, [key]: !data.notificationPreferences[key] };
    setData({ ...data, notificationPreferences: next });
    try {
      await api("/settings/notification-preferences", token, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(next),
      });
      pushToast("Notification preference saved.", "success");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Couldn’t update preference.");
    }
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">WORKSPACE CONTROL</div>
          <h1>Settings</h1>
          <p className="muted">Manage your organization, team, versioned rate cards, API keys, and sign-in security.</p>
        </div>
      </div>
      {error && <div className="inline-error" role="alert">{error}</div>}
      {notice && (
        <div className="inline-success" role="status">
          <ShieldCheck size={15} />
          {notice}
          {inviteLink && <a href={inviteLink}>Open password setup</a>}
        </div>
      )}

      <section className="panel settings-panel">
        <div className="panel-heading">
          <div>
            <h2>Organization</h2>
            <p>Workspace details and reporting defaults</p>
          </div>
        </div>
        {data && (
          <form className="settings-form" onSubmit={(event) => void submit(event, "/settings/organization", "Organization settings saved.")}>
            <label>Business name<input name="name" defaultValue={data.organization.name} disabled={!canAdmin} required /></label>
            <label>Timezone<input name="timezone" defaultValue={data.organization.timezone} disabled={!canAdmin} required /></label>
            <label>Currency<input name="currency" defaultValue={data.organization.currency} disabled={!canAdmin} maxLength={8} /></label>
            <label>Date format<input name="dateFormat" defaultValue={data.organization.dateFormat} disabled={!canAdmin} /></label>
            <div className="settings-form-actions">
              <span>{data.organization.platforms.length ? `Sources: ${data.organization.platforms.map(formatStatus).join(", ")}` : "No source preferences saved"}</span>
              {canAdmin && <button className="button primary" disabled={busy}><Save size={14} /> Save organization</button>}
            </div>
          </form>
        )}
      </section>

      <section className="settings-grid">
        <section className="panel settings-panel">
          <div className="panel-heading">
            <div>
              <h2><Users size={16} /> Team access</h2>
              <p>Workspace members and roles</p>
            </div>
          </div>
          {data && (
            <div className="settings-member-list">
              {data.members.map((member) => (
                <div className="settings-member" key={member.id}>
                  <span className="settings-member-avatar">{member.name.slice(0, 1).toUpperCase()}</span>
                  <div><strong>{member.name}</strong><small>{member.email}</small></div>
                  <span className={`settings-role ${member.role}`}>{formatStatus(member.role)}</span>
                </div>
              ))}
            </div>
          )}
          {canAdmin && (
            <form className="settings-inline-form" onSubmit={(event) => void submit(event, "/settings/invites", "Member access was updated.")}>
              <strong>Invite or update a member</strong>
              <input name="name" minLength={2} placeholder="Full name" required />
              <input name="email" type="email" placeholder="Work email" required />
              <select name="role" defaultValue="finance">
                <option value="finance">Finance</option>
                <option value="operations">Operations</option>
                <option value="admin">Admin</option>
                <option value="owner">Owner</option>
              </select>
              <button className="button secondary" disabled={busy}><Plus size={14} /> Add member</button>
              <small>New members receive a 24-hour password setup link. Configure SMTP to deliver invitations outside development.</small>
            </form>
          )}
        </section>

        <section className="panel settings-panel">
          <div className="panel-heading">
            <div>
              <h2><KeyRound size={16} /> Sign-in security</h2>
              <p>Authenticator-based second factor (encrypted at rest)</p>
            </div>
          </div>
          <div className="mfa-setting">
            <span className={mfaEnabled ? "mfa-state enabled" : "mfa-state"}>{mfaEnabled ? "Enabled" : "Not enabled"}</span>
            <p>Use an authenticator app to add a second step when signing in.</p>
            {!mfaEnabled && !mfaSecret && (
              <button type="button" className="button secondary" onClick={() => void startMfa()} disabled={busy}>Set up MFA</button>
            )}
            {mfaSecret && (
              <div className="mfa-enrollment">
                <label>Authenticator setup key<code>{mfaSecret}</code></label>
                <details><summary>Show authenticator link</summary><code className="mfa-uri">{mfaUri}</code></details>
                <label>
                  6-digit authenticator code
                  <input inputMode="numeric" maxLength={6} value={mfaCode} onChange={(event) => setMfaCode(event.target.value.replace(/\D/g, "").slice(0, 6))} />
                </label>
                <button type="button" className="button primary" onClick={() => void verifyMfa()} disabled={busy || mfaCode.length !== 6}>Verify and enable</button>
              </div>
            )}
          </div>
        </section>
      </section>

      <section className="settings-grid">
        <section className="panel settings-panel">
          <div className="panel-heading">
            <div>
              <h2><Bell size={16} /> Notification preferences</h2>
              <p>Choose which operational alerts trigger email notifications</p>
            </div>
          </div>
          {data?.notificationPreferences && (
            <div style={{ display: "grid", gap: "10px", marginTop: "8px" }}>
              {[
                ["emailDelays", "Delayed settlement & COD remittance alerts"],
                ["emailFailedImports", "Failed or partial file import warnings"],
                ["emailDeadlines", "Approaching recovery case deadlines"],
                ["emailReports", "Scheduled weekly/monthly report delivery"],
              ].map(([key, label]) => (
                <label key={key} style={{ display: "flex", alignItems: "center", gap: "10px", fontSize: "12px", cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={Boolean(data.notificationPreferences?.[key as keyof NotificationPrefs])}
                    onChange={() => void togglePref(key as keyof NotificationPrefs)}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
          )}
        </section>

        {canAdmin && (
          <section className="panel settings-panel">
            <div className="panel-heading">
              <div>
                <h2><Key size={16} /> API keys</h2>
                <p>Programmatic access tokens for automated exports</p>
              </div>
            </div>
            {createdKeySecret && (
              <div className="inline-success" style={{ flexDirection: "column", alignItems: "flex-start" }}>
                <strong>Copy your new API key (shown once):</strong>
                <code>{createdKeySecret}</code>
              </div>
            )}
            <div style={{ display: "flex", gap: "8px", marginBottom: "10px" }}>
              <input
                value={newKeyName}
                onChange={(event) => setNewKeyName(event.target.value)}
                placeholder="Key name (e.g. Tally sync)"
                style={{ flex: 1, height: "34px", border: "1px solid var(--line)", borderRadius: "8px", padding: "0 10px" }}
              />
              <button type="button" className="button secondary" disabled={busy || newKeyName.trim().length < 2} onClick={() => void createApiKey()}>
                <Plus size={14} /> Create key
              </button>
            </div>
            <div className="settings-member-list">
              {(data?.apiKeys ?? []).map((key) => (
                <div className="settings-member" key={key.id}>
                  <div>
                    <strong>{key.name}</strong>
                    <small>{key.prefix}… · {key.revokedAt ? "Revoked" : "Active"}</small>
                  </div>
                  {!key.revokedAt && (
                    <button type="button" className="button secondary" disabled={busy} onClick={() => void revokeApiKey(key.id)}>
                      <Trash2 size={13} /> Revoke
                    </button>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}
      </section>

      <section className="panel settings-panel">
        <div className="panel-heading">
          <div>
            <h2><WalletCards size={16} /> Provider rate cards</h2>
            <p>Versioned rules used to compute expected fees and net payouts</p>
          </div>
        </div>
        {data && (
          <div className="table-scroll">
            <table>
              <thead>
                <tr><th>Provider</th><th>Version</th><th>Rate card</th><th>Fee (bps)</th><th>Fixed fee</th><th>GST</th><th>Settlement</th><th>Effective</th></tr>
              </thead>
              <tbody>
                {data.rateCards.map((card) => (
                  <tr key={card.id}>
                    <td>{formatStatus(card.provider)}</td>
                    <td><span className="small-pill">v{card.version ?? 1}</span></td>
                    <td>{card.label}</td>
                    <td>{card.feeBps}</td>
                    <td>{(card.fixedFeePaise / 100).toLocaleString("en-IN", { style: "currency", currency: "INR" })}</td>
                    <td>{card.gstPercent}%</td>
                    <td>{card.settlementDays} days</td>
                    <td>{formatDate(card.effectiveFrom)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {canManageRates && (
          <form className="rate-card-form" onSubmit={(event) => void submit(event, "/settings/rate-cards", "Rate card added and reconciliation refreshed.")}>
            <label>Provider<input name="provider" placeholder="razorpay" required /></label>
            <label>Label<input name="label" placeholder="Standard gateway fee" required /></label>
            <label>Fee bps<input name="feeBps" type="number" min="0" required /></label>
            <label>Fixed paise<input name="fixedFeePaise" type="number" min="0" required /></label>
            <label>GST %<input name="gstPercent" type="number" min="0" required /></label>
            <label>Settlement days<input name="settlementDays" type="number" min="0" required /></label>
            <label>Effective from<input name="effectiveFrom" type="date" required /></label>
            <button className="button secondary" disabled={busy}><Plus size={14} /> Add rate card</button>
          </form>
        )}
      </section>

      {canAdmin && (
        <section className="panel settings-panel">
          <div className="panel-heading">
            <div>
              <h2>Audit log</h2>
              <p>Filterable record of workspace changes, manual overrides, and exports</p>
            </div>
          </div>
          <div className="filter-bar">
            <select aria-label="Filter audit by action" value={auditAction} onChange={(event) => setAuditAction(event.target.value)}>
              <option value="">All actions</option>
              {["LOGIN", "RATE_CARD_UPDATED", "MANUAL_BANK_MATCH", "PDF_ROW_VERIFIED", "RECOVERY_STATUS", "DATA_EXPORT", "API_KEY_CREATED", "API_KEY_REVOKED", "MFA_ENABLED"].map((act) => (
                <option key={act} value={act}>{act.replaceAll("_", " ")}</option>
              ))}
            </select>
            <input
              aria-label="Search audit events"
              value={auditQuery}
              onChange={(event) => setAuditQuery(event.target.value)}
              placeholder="Search actor or summary…"
            />
            <button type="button" className="button secondary" onClick={() => void load(auditAction, auditQuery)}>Filter</button>
          </div>
          <div className="settings-audit-list">
            {(data?.audit ?? []).map((item) => (
              <div key={item.id}>
                <time>{new Date(item.at).toLocaleString("en-IN")}</time>
                <strong>{item.action.replaceAll("_", " ")}</strong>
                <span>{item.actor} · {item.summary}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
