import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatINR } from "../lib/format";
import { DateFilterBar } from "../components/DateFilterBar";

export function AnalyticsPage() {
  const { buildDateQuery } = useApp();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/dashboard?${buildDateQuery()}`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [buildDateQuery]);

  if (loading || !data) {
    return <div className="h-64 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />;
  }

  const charts = data.charts || {};
  const topMerchants = charts.top_merchants || [];
  const categories = charts.category_expenses || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">Analytics & Insights</h1>
          <p className="text-xs text-[#5A605A]">
            Merchant concentration, category share, and monthly savings behaviour for {data.date_range?.label}.
          </p>
        </div>
        <DateFilterBar />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
          <h2 className="font-display text-sm font-semibold text-[#193B32]">
            Top Merchants by Spend
          </h2>
          {topMerchants.length > 0 ? (
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topMerchants} layout="vertical" margin={{ left: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="merchant" type="category" width={110} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                  <Bar dataKey="amount" fill="#193B32" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="mt-6 text-xs text-[#5A605A]">No merchant spending recorded in this period.</p>
          )}
        </div>

        <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
          <h2 className="font-display text-sm font-semibold text-[#193B32]">
            Category Concentration Table
          </h2>
          {categories.length > 0 ? (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#DEDCD3] bg-[#EAE7DE] text-[11px] font-semibold uppercase text-[#5A605A]">
                  <tr>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2 text-right">Txns</th>
                    <th className="px-3 py-2 text-right">Spend</th>
                    <th className="px-3 py-2 text-right">Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DEDCD3]">
                  {categories.map((c: any) => (
                    <tr key={c.category}>
                      <td className="px-3 py-2 font-medium">{c.category}</td>
                      <td className="px-3 py-2 text-right num-tabular">{c.count}</td>
                      <td className="px-3 py-2 text-right font-semibold num-tabular">
                        {formatINR(c.amount, 2)}
                      </td>
                      <td className="px-3 py-2 text-right text-[#5A605A] num-tabular">
                        {c.share_pct}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="mt-6 text-xs text-[#5A605A]">No expense categories in selected range.</p>
          )}
        </div>
      </div>

      {/* Monthly Net Savings History */}
      <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
        <h2 className="font-display text-sm font-semibold text-[#193B32]">
          Monthly Income, Expense & Net Cashflow
        </h2>
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={charts.monthly_trends || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: any) => formatINR(Number(v))} />
              <Bar dataKey="income" name="Income" fill="#A8B5A0" radius={[3, 3, 0, 0]} />
              <Bar dataKey="expenses" name="Expenses" fill="#C56B4E" radius={[3, 3, 0, 0]} />
              <Bar dataKey="savings" name="Net Savings" fill="#193B32" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
