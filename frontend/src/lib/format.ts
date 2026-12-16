import type { MatchStatus, ReasonCode } from "@/src/types/finance";

const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
});

export function formatMoney(paise: number | null | undefined): string {
  return inr.format((paise ?? 0) / 100);
}

export function formatInteger(value: number | null | undefined): string {
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value ?? 0);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(`${value.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric" }).format(date);
}

export function formatStatus(value: MatchStatus | string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function formatReason(value?: ReasonCode | string | null): string {
  return value ? value.replaceAll("_", " ").toLowerCase().replace(/^\w/, (letter) => letter.toUpperCase()) : "—";
}
