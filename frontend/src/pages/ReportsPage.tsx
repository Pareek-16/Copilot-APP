import React, { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatINR } from "../lib/format";
import { DateFilterBar } from "../components/DateFilterBar";
import { StatCard } from "../components/StatCard";

export function ReportsPage() {
  const { buildDateQuery } = useApp();
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/reports/monthly?${buildDateQuery()}`)
      .then(setReport)
      .finally(() => setLoading(false));
  }, [buildDateQuery]);

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      const blob = await apiRequest<Blob>(`/api/reports/monthly/pdf?${buildDateQuery()}`);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `upi-spend-copilot-report.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } finally {
      setDownloading(false);
    }
  };

  if (loading || !report) {
    return <div className="h-64 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />;
  }

  const analytics = report.analytics || {};
  const summary = analytics.summary || {};
  const cats = analytics.charts?.category_expenses || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">Automated Reports</h1>
          <p className="text-xs text-[#5A605A]">
            Comprehensive financial report with embedded vector charts, category breakdowns, recurring bills, and recommendations.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <DateFilterBar />
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={downloading}
            className="inline-flex items-center gap-2 rounded-lg bg-[#193B32] px-4 py-2 text-xs font-semibold text-white hover:bg-[#132E27]"
          >
            <Download className="h-4 w-4" />
            {downloading ? "Generating PDF..." : "Download PDF Report"}
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Income" value={formatINR(summary.total_income)} accent="success" />
        <StatCard label="Total Expenses" value={formatINR(summary.total_expenses)} accent="terracotta" />
        <StatCard
          label="Net Savings Estimate"
          value={
            summary.has_sufficient_savings_data
              ? formatINR(summary.savings_estimate)
              : "Insufficient Data"
          }
        />
        <StatCard label="Transactions Included" value={String(summary.transaction_count)} />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
          <div className="flex items-center gap-2 font-display text-sm font-semibold text-[#193B32]">
            <FileText className="h-4 w-4" />
            <span>Category-Wise Breakdown ({analytics.date_range?.label})</span>
          </div>
          {cats.length > 0 ? (
            <div className="mt-3 space-y-2 text-xs">
              {cats.map((c: any) => (
                <div key={c.category} className="flex items-center justify-between border-b border-[#DEDCD3]/60 py-1.5">
                  <span className="font-medium">{c.category}</span>
                  <span className="num-tabular">
                    {formatINR(c.amount, 2)} ({c.share_pct}%)
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-4 text-xs text-[#5A605A]">No category expenses in this range.</p>
          )}
        </div>

        <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
          <h2 className="font-display text-sm font-semibold text-[#193B32]">
            Personalised Report Recommendations & Anomalies
          </h2>
          <div className="mt-3 space-y-3 text-xs">
            {(report.recommendations || []).map((rec: string, i: number) => (
              <div key={i} className="rounded border border-[#DEDCD3] bg-[#F5F2EA] p-2.5">
                {rec}
              </div>
            ))}
            {(report.anomalies || []).slice(0, 3).map((a: any, i: number) => (
              <div key={i} className="rounded border border-[#C56B4E]/30 bg-[#C56B4E]/5 p-2.5">
                <div className="font-semibold text-[#C56B4E]">{a.title}</div>
                <div className="mt-0.5 text-[#5A605A]">{a.reason}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
