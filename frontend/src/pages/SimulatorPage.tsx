import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, Calculator, CheckCircle2, ShieldAlert } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { EXPENSE_CATEGORIES, formatINR } from "../lib/format";

export function SimulatorPage() {
  const { dataScope } = useApp();
  const [amount, setAmount] = useState(5000);
  const [category, setCategory] = useState("Shopping");
  const [description, setDescription] = useState("New Electronics / Purchase");
  const [isRecurring, setIsRecurring] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const runSimulation = async (amt = amount, cat = category, desc = description, rec = isRecurring) => {
    if (amt <= 0) return;
    setLoading(true);
    try {
      const res = await apiRequest("/api/simulator/what-if", {
        method: "POST",
        body: JSON.stringify({
          amount: amt,
          category: cat,
          description: desc || "Hypothetical UPI Expense",
          is_recurring_monthly: rec,
          data_scope: dataScope,
        }),
      });
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => {
      runSimulation();
    }, 180);
    return () => clearTimeout(t);
  }, [amount, category, isRecurring, dataScope]);

  const riskBadge =
    result?.risk_level === "high"
      ? "border-[#B94D45]/40 bg-[#B94D45]/10 text-[#B94D45]"
      : result?.risk_level === "medium"
      ? "border-[#C28A39]/40 bg-[#C28A39]/10 text-[#C28A39]"
      : "border-[#527C5A]/40 bg-[#527C5A]/10 text-[#527C5A]";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#193B32]">
          Financial What-If Simulator
        </h1>
        <p className="text-xs text-[#5A605A]">
          Test hypothetical spending decisions against your real current month cashflow and category budgets. Simulation only—never executes transactions.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Controls */}
        <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#193B32]">
            <Calculator className="h-4 w-4" />
            <span>Hypothetical Expense Scenario</span>
          </div>

          <div className="mt-4 space-y-4 text-xs">
            <div>
              <label className="font-medium text-[#292D29]">Scenario Description</label>
              <input
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="mt-1 w-full rounded border border-[#DEDCD3] bg-[#F5F2EA] px-3 py-2"
              />
            </div>

            <div>
              <label className="font-medium text-[#292D29]">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="mt-1 w-full rounded border border-[#DEDCD3] bg-[#F5F2EA] px-3 py-2"
              >
                {EXPENSE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="font-medium text-[#292D29]">Hypothetical Amount (₹)</label>
                <span className="font-display text-sm font-bold text-[#193B32] num-tabular">
                  {formatINR(amount)}
                </span>
              </div>
              <input
                type="range"
                min={100}
                max={50000}
                step={250}
                value={Math.min(50000, amount)}
                onChange={(e) => setAmount(Number(e.target.value))}
                className="mt-2 w-full accent-[#193B32]"
              />
              <input
                type="number"
                min={1}
                step={100}
                value={amount}
                onChange={(e) => setAmount(Math.max(1, Number(e.target.value)))}
                className="mt-2 w-full rounded border border-[#DEDCD3] px-3 py-2 num-tabular"
              />
            </div>

            <label className="flex items-center gap-2 font-medium text-[#292D29]">
              <input
                type="checkbox"
                checked={isRecurring}
                onChange={(e) => setIsRecurring(e.target.checked)}
                className="accent-[#193B32]"
              />
              Treat as recurring monthly commitment (shows 12-month impact)
            </label>

            <div className="rounded border border-[#DEDCD3] bg-[#F5F2EA] p-3 text-[11px] text-[#5A605A]">
              <div className="flex items-center gap-1.5 font-semibold text-[#193B32]">
                <ShieldAlert className="h-3.5 w-3.5" />
                Read-Only Simulation
              </div>
              <p className="mt-1">
                Changing values recalculates impact immediately without modifying stored transactions or budgets.
              </p>
            </div>
          </div>
        </div>

        {/* Results */}
        <div className="space-y-4 lg:col-span-7">
          {result && (
            <>
              <div className={`flex items-start gap-2.5 rounded-lg border p-4 text-sm ${riskBadge}`}>
                {result.exceeds_category_budget || result.risk_level === "high" ? (
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
                ) : (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
                )}
                <div>
                  <div className="font-display font-semibold">{result.verdict}</div>
                  {isRecurring && (
                    <div className="mt-1 text-xs">
                      Annualized commitment impact: <strong>{formatINR(result.scenario.annualized_impact)}</strong> / year
                    </div>
                  )}
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-[#DEDCD3] bg-white p-4 text-xs">
                  <div className="font-semibold uppercase tracking-wider text-[#5A605A]">
                    Before Simulation
                  </div>
                  <div className="mt-2 space-y-1.5">
                    <div className="flex justify-between">
                      <span>{category} Spent:</span>
                      <strong className="num-tabular">{formatINR(result.before.category_spent)}</strong>
                    </div>
                    <div className="flex justify-between">
                      <span>Category Utilization:</span>
                      <strong className="num-tabular">
                        {result.before.category_utilization_pct !== null
                          ? `${result.before.category_utilization_pct}%`
                          : "No budget"}
                      </strong>
                    </div>
                    <div className="flex justify-between">
                      <span>Remaining Net Funds:</span>
                      <strong className="num-tabular">
                        {result.before.remaining_funds !== null
                          ? formatINR(result.before.remaining_funds)
                          : "No income recorded"}
                      </strong>
                    </div>
                  </div>
                </div>

                <div className="rounded-lg border border-[#193B32]/40 bg-white p-4 text-xs">
                  <div className="font-semibold uppercase tracking-wider text-[#193B32]">
                    After Simulated Expense {loading ? "(Updating...)" : ""}
                  </div>
                  <div className="mt-2 space-y-1.5">
                    <div className="flex justify-between">
                      <span>{category} Projected Spend:</span>
                      <strong className="text-[#C56B4E] num-tabular">
                        {formatINR(result.after.category_spent)}
                      </strong>
                    </div>
                    <div className="flex justify-between">
                      <span>New Category Utilization:</span>
                      <strong
                        className={`num-tabular ${
                          result.exceeds_category_budget ? "text-[#B94D45]" : "text-[#193B32]"
                        }`}
                      >
                        {result.after.category_utilization_pct !== null
                          ? `${result.after.category_utilization_pct}%`
                          : "No budget"}
                      </strong>
                    </div>
                    <div className="flex justify-between">
                      <span>Remaining Net Funds:</span>
                      <strong className="num-tabular">
                        {result.after.remaining_funds !== null
                          ? formatINR(result.after.remaining_funds)
                          : "No income recorded"}
                      </strong>
                    </div>
                  </div>
                </div>
              </div>

              <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
                <h2 className="font-display text-sm font-semibold text-[#193B32]">
                  {category} Spend vs Monthly Budget Comparison
                </h2>
                <div className="mt-4 h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={result.comparison_chart || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                      <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                      <Legend />
                      <Bar dataKey="spent" name="Category Spend" fill="#C56B4E" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="budget" name="Monthly Budget" fill="#193B32" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
