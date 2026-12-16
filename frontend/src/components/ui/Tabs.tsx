"use client";

export type TabOption = {
  id: string;
  label: string;
  count?: number;
};

export function Tabs({
  options,
  value,
  onChange,
  ariaLabel = "Sections",
}: {
  options: TabOption[];
  value: string;
  onChange: (id: string) => void;
  ariaLabel?: string;
}) {
  return (
    <div className="rt-tabs" role="tablist" aria-label={ariaLabel}>
      {options.map((option) => {
        const active = option.id === value;
        return (
          <button
            key={option.id}
            type="button"
            role="tab"
            aria-selected={active}
            className={`rt-tab ${active ? "active" : ""}`}
            onClick={() => onChange(option.id)}
          >
            <span>{option.label}</span>
            {option.count !== undefined && <span className="rt-tab-count">{option.count}</span>}
          </button>
        );
      })}
    </div>
  );
}
