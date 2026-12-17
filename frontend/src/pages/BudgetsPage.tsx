import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, Info, Plus, Trash2 } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { EXPENSE_CATEGORIES, formatINR } from "../lib/format";
import { StatCard } from "../components/StatCard";

export function BudgetsPage() {
  const { dataScope } = useApp();
  const [forecasts, setForecasts] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState("Food and Dining");
  const [monthlyLimit, setMonthlyLimit] = useState("5000");
  const [thresholdPct, setThresholdPct] = useState("80");
  const [saving, setSaving] = useState(false);

  const loadBudgets = async () => {
    setLoading(true);
    try {
      const res = await apiRequest(`/api/budgets?data_scope=${dataScope}`);
      setForecasts(res.forecasts);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBudgets();
  }, [dataScope]);

  const handleSaveBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest(`/api/budgets?data_scope=${dataScope}`, {
        method: "POST",
        body: JSON.stringify({
          category,
          monthly_limit: Number(monthlyLimit),
          alert_threshold_pct: Number(thresholdPct),
          month_key: "default",
          is_demo: dataScope === "demo",
        }),
      });
      await loadBudgets();
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    await apiRequest(`/api/budgets/${id}`, { method: "DELETE" });
    loadBudgets();
  };

  if (loading || !forecasts) {
    return <div className="h-64 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />;
  }

  const overall = forecasts.overall || {};
  const catForecasts = forecasts.category_forecasts || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#193B32]">
          Budgets & Predictive Intelligence
        </h1>
        <p className="text-xs text-[#5A605A]">
          Monitor category budgets for {forecasts.month_label} ({forecasts.days_elapsed} days elapsed,{" "}
          {forecasts.remaining_days} days remaining).
        </p>
      </div>

      {/* Overall Forecast KPIs */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Current Month Spend"
          value={formatINR(overall.current_spending)}
          subtitle={`Across ${forecasts.days_elapsed} elapsed days`}
        />
        <StatCard
          label="Average Daily Spend"
          value={formatINR(overall.avg_daily_expenditure)}
          subtitle="Current month daily burn"
          accent="terracotta"
        />
        <StatCard
          label="Projected EOM Spend"
          value={formatINR(overall.projected_expenditure)}
          subtitle={
            overall.expected_utilization_pct !== null
              ? `${overall.expected_utilization_pct}% of total budgets`
              : "Set category budgets to compare"
          }
          accent={
            overall.total_budget_limit > 0 && overall.projected_expenditure > overall.total_budget_limit
              ? "danger"
              : "default"
          }
        />
        <StatCard
          label="Total Monthly Budget"
          value={formatINR(overall.total_budget_limit)}
          subtitle={`${forecasts.remaining_days} days left in month`}
          accent="success"
        />
      </div>

      {/* Uncertainty Disclosure */}
      {forecasts.uncertainty && (
        <div className="flex items-start gap-2.5 rounded-lg border border-[#DEDCD3] bg-[#EAE7DE] px-4 py-3 text-xs text-[#292D29]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#193B32]" />
          <div>
            <span className="font-semibold">
              Forecast Confidence ({forecasts.uncertainty.level.toUpperCase()} variance):{" "}
            </span>
            {forecasts.uncertainty.disclosure}
          </div>
        </div>
      )}

      {/* Forecast Chart */}
      <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
        <h2 className="font-display text-sm font-semibold text-[#193B32]">
          Actual vs Projected Cumulative Expenditure ({forecasts.month_label})
        </h2>
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={forecasts.forecast_series || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
              <XAxis dataKey="day_num" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: any) => formatINR(Number(v))} />
              <Legend />
              <Line
                type="monotone"
                dataKey="actual_cumulative"
                name="Actual Spend"
                stroke="#193B32"
                strokeWidth={2.5}
                dot={false}
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="projected_cumulative"
                name="Projected Spend"
                stroke="#C56B4E"
                strokeDasharray="5 5"
                strokeWidth={2}
                dot={false}
                connectNulls={false}
              />
              {overall.total_budget_limit > 0 && (
                <ReferenceLine
                  y={overall.total_budget_limit}
                  stroke="#B94D45"
                  strokeDasharray="3 3"
                  label={{ value: "Total Budget Limit", position: "insideTopLeft", fontSize: 11, fill: "#B94D45" }}
                />
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Category Budgets & Overrun Predictions */}
        <div className="space-y-3 lg:col-span-8">
          <h2 className="font-display text-base font-semibold text-[#193B32]">
            Category Budgets & End-of-Month Projections
          </h2>
          {catForecasts.length === 0 ? (
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-6 text-xs text-[#5A605A]">
              No category budgets configured yet. Add one using the form on the right.
            </div>
          ) : (
            catForecasts.map((cf: any) => {
              const barColor =
                cf.current_utilization_pct >= 100
                  ? "bg-[#B94D45]"
                  : cf.will_exceed
                  ? "bg-[#C28A39]"
                  : "bg-[#527C5A]";
              return (
                <div key={cf.id} className="rounded-lg border border-[#DEDCD3] bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-display text-sm font-semibold text-[#292D29]">
                        {cf.category}
                      </div>
                      <div className="text-xs text-[#5A605A] num-tabular">
                        Spent: <strong>{formatINR(cf.current_spending)}</strong> of{" "}
                        {formatINR(cf.monthly_limit)} ({cf.current_utilization_pct}%) · Projected:{" "}
                        <strong className={cf.will_exceed ? "text-[#B94D45]" : "text-[#193B32]"}>
                          {formatINR(cf.projected_expenditure)}
                        </strong>{" "}
                        ({cf.projected_utilization_pct}%)
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1 text-[11px] font-medium num-tabular">
                        Safe pace: {formatINR(cf.safe_daily_allowance)}/day
                      </span>
                      <button
                        type="button"
                        onClick={() => handleDelete(cf.id)}
                        className="rounded p-1 text-[#5A605A] hover:bg-[#B94D45]/10 hover:text-[#B94D45]"
                        title="Delete budget"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-[#EAE7DE]">
                    <div
                      className={`h-full ${barColor}`}
                      style={{ width: `${Math.min(100, cf.current_utilization_pct)}%` }}
                    />
                  </div>
                  {cf.warning_message && (
                    <div className="mt-2.5 flex items-start gap-2 rounded bg-[#C28A39]/10 px-3 py-2 text-xs text-[#8C5B15]">
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C28A39]" />
                      <span>{cf.warning_message}</span>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        {/* Add / Update Budget Form */}
        <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-4">
          <h2 className="font-display text-sm font-semibold text-[#193B32]">
            Set or Update Category Budget
          </h2>
          <form onSubmit={handleSaveBudget} className="mt-4 space-y-3 text-xs">
            <div>
              <label className="font-medium text-[#292D29]">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 w-full rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2.5 py-2"
              >
                {EXPENSE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="font-medium text-[#292D29]">Monthly Limit (₹)</label>
              <input
                type="number"
                min="100"
                step="100"
                required
                value={monthlyLimit}
                onChange={(e) => setMonthlyLimit(e.target.value)}
                className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
              />
            </div>
            <div>
              <label className="font-medium text-[#292D29]">Alert Threshold (%)</label>
              <input
                type="number"
                min="10"
                max="100"
                required
                value={thresholdPct}
                onChange={(e) => setThresholdPct(e.target.value)}
                className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
              />
            </div>
            <button
              type="submit"
              disabled={saving}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#193B32] px-4 py-2.5 font-semibold text-white hover:bg-[#132E27]"
            >
              <Plus className="h-4 w-4" />
              <span>{saving ? "Saving..." : "Save Monthly Budget"}</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
