import React from "react";
import { useApp, DatePreset } from "../context/AppContext";
import { Calendar } from "lucide-react";

const PRESETS: { id: DatePreset; label: string }[] = [
  { id: "this_week", label: "This Week" },
  { id: "this_month", label: "This Month" },
  { id: "last_month", label: "Last Month" },
  { id: "last_3_months", label: "Last 3 Months" },
  { id: "custom", label: "Custom Range" },
];

export function DateFilterBar() {
  const { datePreset, setDatePreset, customStart, setCustomStart, customEnd, setCustomEnd } = useApp();

  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="inline-flex items-center gap-1.5 rounded-lg border border-[#DEDCD3] bg-white p-1">
        <Calendar className="ml-2 h-3.5 w-3.5 text-[#5A605A]" />
        {PRESETS.map((p) => {
          const active = datePreset === p.id;
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => setDatePreset(p.id)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                active
                  ? "bg-[#193B32] text-white"
                  : "text-[#292D29] hover:bg-[#EAE7DE]"
              }`}
            >
              {p.label}
            </button>
          );
        })}
      </div>
      {datePreset === "custom" && (
        <div className="flex items-center gap-2 rounded-lg border border-[#DEDCD3] bg-white px-2.5 py-1 text-xs">
          <input
            type="date"
            value={customStart}
            onChange={(e) => setCustomStart(e.target.value)}
            className="border-none bg-transparent text-[#292D29] focus:outline-none"
          />
          <span className="text-[#5A605A]">to</span>
          <input
            type="date"
            value={customEnd}
            onChange={(e) => setCustomEnd(e.target.value)}
            className="border-none bg-transparent text-[#292D29] focus:outline-none"
          />
        </div>
      )}
    </div>
  );
}
