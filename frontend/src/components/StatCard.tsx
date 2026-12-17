import React from "react";

interface StatCardProps {
  label: string;
  value: string;
  subtitle?: string;
  accent?: "default" | "success" | "terracotta" | "warning" | "danger";
  icon?: React.ReactNode;
}

export function StatCard({ label, value, subtitle, accent = "default", icon }: StatCardProps) {
  const accentText =
    accent === "success"
      ? "text-[#527C5A]"
      : accent === "terracotta"
      ? "text-[#C56B4E]"
      : accent === "warning"
      ? "text-[#C28A39]"
      : accent === "danger"
      ? "text-[#B94D45]"
      : "text-[#193B32]";

  return (
    <div className="rounded-lg border border-[#DEDCD3] bg-white p-4">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-[#5A605A]">{label}</span>
        {icon && <span className="text-[#5A605A]">{icon}</span>}
      </div>
      <div className={`mt-2 font-display text-2xl font-semibold tracking-tight num-tabular ${accentText}`}>
        {value}
      </div>
      {subtitle && <p className="mt-1 text-xs text-[#5A605A]">{subtitle}</p>}
    </div>
  );
}
