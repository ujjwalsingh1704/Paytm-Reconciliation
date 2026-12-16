import { formatMoney } from "@/src/lib/format";

export function Money({ amountPaise, className = "" }: { amountPaise: number; className?: string }) {
  return <span className={`tabular-nums ${className}`}>{formatMoney(amountPaise)}</span>;
}
