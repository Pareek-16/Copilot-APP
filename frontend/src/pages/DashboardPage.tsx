import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Bot,
  FileSpreadsheet,
  Info,
  Receipt,
  Sparkles,
  Target,
  Wallet,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { CATEGORY_COLORS, formatINR } from "../lib/format";
import { DateFilterBar } from "../components/DateFilterBar";
import { StatCard } from "../components/StatCard";
import { EmptyState } from "../components/EmptyState";

export function DashboardPage() {
  const { buildDateQuery, dataScope, activateDemoWorkspace } = useApp();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const navigate = useNavigate();

  const loadDashboard = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest(`/api/dashboard?${buildDateQuery()}`);
      setData(res);
    } catch (err: any) {
      setError(err.message || "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [buildDateQuery]);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-9 w-64 animate-pulse rounded bg-[#EAE7DE]" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-28 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-[#B94D45]/40 bg-white p-6 text-sm text-[#B94D45]">
        {error}
      </div>
    );
  }

  const summary = data?.summary || {};
  const charts = data?.charts || {};
  const insights = data?.insights || [];
  const goals = data?.goals || [];
  const isEmpty = summary.transaction_count === 0 && (charts.monthly_trends || []).length === 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-[#193B32]">
            Financial Overview
          </h1>
          <p className="text-xs text-[#5A605A]">
            Period: <span className="font-medium text-[#292D29]">{data?.date_range?.label}</span> (
            {data?.date_range?.start_date} to {data?.date_range?.end_date})
          </p>
        </div>
        <DateFilterBar />
      </div>

      {isEmpty ? (
        <EmptyState
          icon={<FileSpreadsheet className="h-5 w-5" />}
          title={
            dataScope === "real"
              ? "No imported transactions yet in My Imported Data"
              : "Sample dataset is not loaded yet"
          }
          description="Upload a UPI/bank CSV statement, add transactions manually, or switch to the isolated 4-month Indian UPI Sample Dataset to explore analytics."
          actionLabel="Import CSV Statement"
          onAction={() => navigate("/transactions")}
          secondaryActionLabel="Load Sample UPI Dataset"
          onSecondaryAction={async () => {
            await activateDemoWorkspace();
          }}
        />
      ) : (
        <>
          {/* 5 Financial Summary Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <StatCard
              label="Total Income"
              value={formatINR(summary.total_income)}
              subtitle="Recorded credits"
              accent="success"
              icon={<ArrowUpRight className="h-4 w-4 text-[#527C5A]" />}
            />
            <StatCard
              label="Total Expenses"
              value={formatINR(summary.total_expenses)}
              subtitle={`Avg ₹${Math.round(summary.average_expense || 0).toLocaleString("en-IN")}/txn`}
              accent="terracotta"
              icon={<ArrowDownRight className="h-4 w-4 text-[#C56B4E]" />}
            />
            <StatCard
              label="Remaining Budget"
              value={
                summary.remaining_budget !== null && summary.remaining_budget !== undefined
                  ? formatINR(summary.remaining_budget)
                  : "No Budgets"
              }
              subtitle={
                summary.total_budget_limit > 0
                  ? `Of ${formatINR(summary.total_budget_limit)} monthly limit`
                  : "Set budgets on Budgets page"
              }
              accent={
                summary.remaining_budget !== null && summary.remaining_budget < 0
                  ? "danger"
                  : "default"
              }
              icon={<Target className="h-4 w-4" />}
            />
            <StatCard
              label="Savings Estimate"
              value={
                summary.has_sufficient_savings_data
                  ? formatINR(summary.savings_estimate)
                  : "Need Income"
              }
              subtitle={
                summary.has_sufficient_savings_data
                  ? "Income minus expenses"
                  : "Import credit entries to calculate"
              }
              accent={
                summary.savings_estimate !== null && summary.savings_estimate >= 0
                  ? "success"
                  : "warning"
              }
              icon={<Wallet className="h-4 w-4" />}
            />
            <StatCard
              label="Transactions"
              value={String(summary.transaction_count)}
              subtitle="Verified in selected range"
              icon={<Receipt className="h-4 w-4" />}
            />
          </div>

          {/* Automatically Generated Intelligent Insights */}
          {insights.length > 0 && (
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[#C56B4E]" />
                  <h2 className="font-display text-sm font-semibold text-[#193B32]">
                    Intelligent Data-Backed Insights
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => navigate("/copilot")}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-[#193B32] hover:underline"
                >
                  <Bot className="h-3.5 w-3.5" />
                  Ask AI Copilot about this
                </button>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {insights.map((ins: any, idx: number) => {
                  const borderColor =
                    ins.severity === "critical"
                      ? "border-[#B94D45]/40 bg-[#B94D45]/5"
                      : ins.severity === "warning"
                      ? "border-[#C28A39]/40 bg-[#C28A39]/5"
                      : "border-[#DEDCD3] bg-[#F5F2EA]";
                  return (
                    <div key={idx} className={`rounded-md border p-3 ${borderColor}`}>
                      <div className="flex items-start gap-2">
                        {ins.severity === "critical" || ins.severity === "warning" ? (
                          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#C56B4E]" />
                        ) : (
                          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#193B32]" />
                        )}
                        <div>
                          <div className="text-xs font-semibold text-[#292D29]">{ins.title}</div>
                          <p className="mt-1 text-[11px] leading-relaxed text-[#5A605A]">
                            {ins.summary}
                          </p>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Charts Row 1: Income vs Expenses + Monthly Trends */}
          <div className="grid gap-5 lg:grid-cols-12">
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-4">
              <h2 className="font-display text-sm font-semibold text-[#193B32]">
                Income vs Expenses ({data?.date_range?.label})
              </h2>
              <div className="mt-4 h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.income_vs_expenses || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#292D29" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#5A605A" }} />
                    <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                    <Bar dataKey="amount" radius={[4, 4, 0, 0]}>
                      {(charts.income_vs_expenses || []).map((entry: any, i: number) => (
                        <Cell
                          key={entry.name}
                          fill={i === 0 ? "#527C5A" : "#C56B4E"}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-8">
              <h2 className="font-display text-sm font-semibold text-[#193B32]">
                Monthly Spending & Income Trends
              </h2>
              <div className="mt-4 h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts.monthly_trends || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#292D29" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#5A605A" }} />
                    <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                    <Bar dataKey="income" name="Income" fill="#A8B5A0" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="expenses" name="Expenses" fill="#193B32" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Charts Row 2: Category-Wise Expenses + Daily Expenditure */}
          <div className="grid gap-5 lg:grid-cols-12">
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-5">
              <h2 className="font-display text-sm font-semibold text-[#193B32]">
                Category-Wise Expenses
              </h2>
              {charts.category_expenses?.length > 0 ? (
                <div className="mt-3 grid items-center gap-4 sm:grid-cols-2">
                  <div className="h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={charts.category_expenses.slice(0, 7)}
                          dataKey="amount"
                          nameKey="category"
                          innerRadius={45}
                          outerRadius={78}
                          paddingAngle={2}
                        >
                          {charts.category_expenses.slice(0, 7).map((entry: any) => (
                            <Cell
                              key={entry.category}
                              fill={CATEGORY_COLORS[entry.category] || "#193B32"}
                            />
                          ))}
                        </Pie>
                        <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="space-y-2">
                    {charts.category_expenses.slice(0, 6).map((c: any) => (
                      <div key={c.category} className="flex items-center justify-between text-xs">
                        <span className="flex items-center gap-2 truncate">
                          <span
                            className="h-2.5 w-2.5 shrink-0 rounded-sm"
                            style={{ backgroundColor: CATEGORY_COLORS[c.category] || "#193B32" }}
                          />
                          <span className="truncate text-[#292D29]">{c.category}</span>
                        </span>
                        <span className="font-medium text-[#292D29] num-tabular">
                          {formatINR(c.amount)} ({c.share_pct}%)
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="mt-6 text-xs text-[#5A605A]">No debit transactions in this period.</p>
              )}
            </div>

            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-7">
              <h2 className="font-display text-sm font-semibold text-[#193B32]">
                Daily Expenditure Pattern
              </h2>
              <div className="mt-4 h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={charts.daily_expenditure || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                    <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#5A605A" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#5A605A" }} />
                    <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                    <Line
                      type="monotone"
                      dataKey="amount"
                      name="Daily Spend"
                      stroke="#C56B4E"
                      strokeWidth={2}
                      dot={{ r: 3, fill: "#193B32" }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Budget Utilization + Financial Goals */}
          <div className="grid gap-5 lg:grid-cols-12">
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-7">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-sm font-semibold text-[#193B32]">
                  Current Month Budget Utilization
                </h2>
                <button
                  type="button"
                  onClick={() => navigate("/budgets")}
                  className="text-xs font-medium text-[#193B32] hover:underline"
                >
                  Manage Budgets
                </button>
              </div>
              {charts.budget_utilization?.length > 0 ? (
                <div className="mt-4 space-y-3">
                  {charts.budget_utilization.slice(0, 6).map((b: any) => {
                    const barColor =
                      b.status === "exceeded"
                        ? "bg-[#B94D45]"
                        : b.status === "warning"
                        ? "bg-[#C28A39]"
                        : "bg-[#527C5A]";
                    return (
                      <div key={b.id}>
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-[#292D29]">{b.category}</span>
                          <span className="text-[#5A605A] num-tabular">
                            {formatINR(b.spent)} / {formatINR(b.monthly_limit)} ({b.utilization_pct}%)
                          </span>
                        </div>
                        <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-[#EAE7DE]">
                          <div
                            className={`h-full ${barColor}`}
                            style={{ width: `${Math.min(100, b.utilization_pct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="mt-4 text-xs text-[#5A605A]">
                  No category budgets configured yet. Visit Budgets & Forecasts to set limits.
                </p>
              )}
            </div>

            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-5">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-sm font-semibold text-[#193B32]">
                  Savings Goals
                </h2>
                <button
                  type="button"
                  onClick={() => navigate("/settings")}
                  className="text-xs font-medium text-[#193B32] hover:underline"
                >
                  Configure Goals
                </button>
              </div>
              {goals.length > 0 ? (
                <div className="mt-4 space-y-3.5">
                  {goals.map((g: any) => {
                    const pct = Math.min(100, Math.round((g.current_amount / g.target_amount) * 100));
                    return (
                      <div key={g.id} className="rounded-md border border-[#DEDCD3] bg-[#F5F2EA] p-3">
                        <div className="flex items-center justify-between text-xs font-semibold text-[#292D29]">
                          <span>{g.title}</span>
                          <span className="num-tabular text-[#193B32]">{pct}%</span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#DEDCD3]">
                          <div className="h-full bg-[#193B32]" style={{ width: `${pct}%` }} />
                        </div>
                        <div className="mt-1.5 text-[11px] text-[#5A605A] num-tabular">
                          {formatINR(g.current_amount)} saved of {formatINR(g.target_amount)}
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="mt-4 text-xs text-[#5A605A]">
                  No savings goals created yet. Add a goal in Settings & Profile.
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
