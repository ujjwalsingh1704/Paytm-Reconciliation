export function Skeleton({ rows = 4 }: { rows?: number }) {
  return <div className="table-loading" aria-label="Loading"><span className="sr-only">Loading data</span>{Array.from({ length: rows }, (_, index) => <i key={index} />)}</div>;
}
