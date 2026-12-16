"use client";

import { Calendar } from "lucide-react";

export type DateRangeValue = {
  start: string;
  end: string;
  preset?: "7d" | "30d" | "90d" | "custom";
};

function daysAgoIso(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

export function DateRangePicker({
  value,
  onChange,
}: {
  value: DateRangeValue;
  onChange: (next: DateRangeValue) => void;
}) {
  const applyPreset = (preset: "7d" | "30d" | "90d") => {
    const end = new Date().toISOString().slice(0, 10);
    const days = preset === "7d" ? 7 : preset === "30d" ? 30 : 90;
    onChange({ start: daysAgoIso(days), end, preset });
  };

  return (
    <div className="rt-date-picker" role="group" aria-label="Date range selector">
      <Calendar size={14} aria-hidden="true" />
      <div className="rt-date-presets">
        {(["7d", "30d", "90d"] as const).map((preset) => (
          <button
            key={preset}
            type="button"
            className={`rt-date-preset ${value.preset === preset ? "active" : ""}`}
            onClick={() => applyPreset(preset)}
          >
            {preset.toUpperCase()}
          </button>
        ))}
      </div>
      <label className="rt-date-field">
        <span className="sr-only">Start date</span>
        <input
          type="date"
          value={value.start}
          onChange={(event) => onChange({ ...value, start: event.target.value, preset: "custom" })}
        />
      </label>
      <span className="rt-date-sep">to</span>
      <label className="rt-date-field">
        <span className="sr-only">End date</span>
        <input
          type="date"
          value={value.end}
          onChange={(event) => onChange({ ...value, end: event.target.value, preset: "custom" })}
        />
      </label>
    </div>
  );
}
