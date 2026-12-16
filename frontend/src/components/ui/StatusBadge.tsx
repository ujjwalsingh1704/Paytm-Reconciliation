import { formatStatus } from "@/src/lib/format";

export function StatusBadge({ status }: { status: string }) {
  return <span className={`status-tag ${status}`}><i aria-hidden="true" />{formatStatus(status)}</span>;
}
