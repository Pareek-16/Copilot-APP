import React, { useEffect, useState } from "react";
import { Check, RefreshCw, Repeat, X } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatDateShort, formatINR } from "../lib/format";
import { EmptyState } from "../components/EmptyState";

export function RecurringPage() {
  const { dataScope } = useApp();
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiRequest(`/api/recurring?data_scope=${dataScope}`);
      setItems(res.recurring_payments || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [dataScope]);

  const handleScan = async () => {
    setScanning(true);
    try {
      const res = await apiRequest(`/api/recurring/scan?data_scope=${dataScope}`, { method: "POST" });
      setItems(res.recurring_payments || []);
    } finally {
      setScanning(false);
    }
  };

  const updateStatus = async (id: string, status: "confirmed" | "dismissed") => {
    await apiRequest(`/api/recurring/${id}?status=${status}`, { method: "PATCH" });
    load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">Recurring Payments</h1>
          <p className="text-xs text-[#5A605A]">
            Detected subscriptions, rent, and utility cycles. Estimated next dates are predictions—confirm or dismiss each pattern.
          </p>
        </div>
        <button
          type="button"
          onClick={handleScan}
          disabled={scanning}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#193B32] px-4 py-2 text-xs font-semibold text-white hover:bg-[#132E27]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${scanning ? "animate-spin" : ""}`} />
          {scanning ? "Scanning Patterns..." : "Scan Transactions"}
        </button>
      </div>

      {loading ? (
        <div className="h-56 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Repeat className="h-5 w-5" />}
          title="No recurring payment patterns detected"
          description="At least 2 repeated debit transactions to a merchant at regular intervals are required. Click Scan Transactions after importing statements."
          actionLabel="Scan Transactions"
          onAction={handleScan}
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#DEDCD3] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#DEDCD3] bg-[#EAE7DE] text-[11px] font-semibold uppercase tracking-wider text-[#5A605A]">
              <tr>
                <th className="px-4 py-3">Merchant</th>
                <th className="px-4 py-3">Expected Amount</th>
                <th className="px-4 py-3">Frequency</th>
                <th className="px-4 py-3">Last Payment</th>
                <th className="px-4 py-3">Est. Next Payment (Prediction)</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DEDCD3]">
              {items.map((r) => (
                <tr key={r.id} className={r.status === "dismissed" ? "opacity-55" : ""}>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-[#292D29]">{r.merchant}</div>
                    <div className="text-[11px] text-[#5A605A]">{r.category}</div>
                  </td>
                  <td className="px-4 py-3 font-semibold num-tabular">
                    {formatINR(r.expected_amount, 2)}
                  </td>
                  <td className="px-4 py-3 capitalize">{r.frequency}</td>
                  <td className="px-4 py-3 text-[#5A605A]">{formatDateShort(r.last_payment_date)}</td>
                  <td className="px-4 py-3">
                    <span className="font-medium text-[#193B32]">
                      {formatDateShort(r.estimated_next_date)}
                    </span>
                    <span className="ml-1.5 rounded bg-[#EAE7DE] px-1.5 py-0.5 text-[10px] text-[#5A605A]">
                      Prediction
                    </span>
                  </td>
                  <td className="px-4 py-3 num-tabular">{Math.round(r.confidence * 100)}%</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        r.status === "confirmed"
                          ? "bg-[#527C5A]/15 text-[#527C5A]"
                          : r.status === "dismissed"
                          ? "bg-[#EAE7DE] text-[#5A605A]"
                          : "bg-[#C28A39]/15 text-[#C28A39]"
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    {r.status !== "confirmed" && (
                      <button
                        type="button"
                        onClick={() => updateStatus(r.id, "confirmed")}
                        className="mr-1.5 inline-flex items-center gap-1 rounded border border-[#527C5A] px-2 py-1 text-[11px] font-medium text-[#527C5A] hover:bg-[#527C5A]/10"
                      >
                        <Check className="h-3 w-3" /> Confirm
                      </button>
                    )}
                    {r.status !== "dismissed" && (
                      <button
                        type="button"
                        onClick={() => updateStatus(r.id, "dismissed")}
                        className="inline-flex items-center gap-1 rounded border border-[#DEDCD3] px-2 py-1 text-[11px] font-medium text-[#5A605A] hover:bg-[#EAE7DE]"
                      >
                        <X className="h-3 w-3" /> Dismiss
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
