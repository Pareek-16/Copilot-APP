import React, { useEffect, useState } from "react";
import { AlertTriangle, Bell, CheckCheck, RefreshCw } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { EmptyState } from "../components/EmptyState";

export function AlertsPage() {
  const { dataScope, refreshUnreadAlerts } = useApp();
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = async (forceRefresh = false) => {
    if (forceRefresh) setRefreshing(true);
    else setLoading(true);
    try {
      const res = await apiRequest(`/api/alerts?data_scope=${dataScope}&refresh=${forceRefresh}`);
      setAlerts(res.alerts || []);
      await refreshUnreadAlerts();
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    load(false);
  }, [dataScope]);

  const markRead = async (id: string, isRead: boolean) => {
    await apiRequest(`/api/alerts/${id}/read?is_read=${isRead}`, { method: "PATCH" });
    setAlerts((prev) => prev.map((a) => (a.id === id ? { ...a, is_read: isRead } : a)));
    refreshUnreadAlerts();
  };

  const markAllRead = async () => {
    await apiRequest(`/api/alerts/mark-all-read?data_scope=${dataScope}`, { method: "POST" });
    setAlerts((prev) => prev.map((a) => ({ ...a, is_read: true })));
    refreshUnreadAlerts();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">Alerts & Anomaly Detection</h1>
          <p className="text-xs text-[#5A605A]">
            Statistical anomalies, duplicate flags, budget threshold warnings, and upcoming bill predictions. Unusual spending is clearly distinguished from confirmed fraud.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => load(true)}
            disabled={refreshing}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#DEDCD3] bg-white px-3.5 py-2 text-xs font-semibold text-[#292D29] hover:bg-[#EAE7DE]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Run Anomaly Scan
          </button>
          {alerts.some((a) => !a.is_read) && (
            <button
              type="button"
              onClick={markAllRead}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#193B32] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#132E27]"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              Mark All Read
            </button>
          )}
        </div>
      </div>

      {loading ? (
        <div className="h-56 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />
      ) : alerts.length === 0 ? (
        <EmptyState
          icon={<Bell className="h-5 w-5" />}
          title="No alerts triggered"
          description="Your recorded spending is currently within normal statistical bounds and configured budget thresholds."
          actionLabel="Run Anomaly Scan"
          onAction={() => load(true)}
        />
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => {
            const sevStyle =
              a.severity === "high"
                ? "bg-[#B94D45]/15 text-[#B94D45]"
                : a.severity === "medium"
                ? "bg-[#C28A39]/15 text-[#C28A39]"
                : "bg-[#527C5A]/15 text-[#527C5A]";
            return (
              <div
                key={a.id}
                className={`rounded-lg border p-4 transition-colors ${
                  a.is_read
                    ? "border-[#DEDCD3] bg-white opacity-80"
                    : "border-[#193B32]/40 bg-white"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle
                      className={`mt-0.5 h-4 w-4 shrink-0 ${
                        a.severity === "high" ? "text-[#B94D45]" : "text-[#C56B4E]"
                      }`}
                    />
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-display text-sm font-semibold text-[#292D29]">
                          {a.title}
                        </span>
                        <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${sevStyle}`}>
                          {a.severity}
                        </span>
                        <span className="rounded border border-[#DEDCD3] bg-[#F5F2EA] px-1.5 py-0.5 text-[10px] text-[#5A605A]">
                          {String(a.alert_type).replace(/_/g, " ")}
                        </span>
                        {!a.is_read && (
                          <span className="rounded bg-[#193B32] px-1.5 py-0.5 text-[10px] font-semibold text-white">
                            Unread
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-xs text-[#292D29]">{a.message}</p>
                      <div className="mt-2 grid gap-2 rounded bg-[#F5F2EA] p-2.5 text-[11px] text-[#5A605A] sm:grid-cols-3">
                        <div>
                          <strong className="text-[#292D29]">Reason:</strong> {a.reason}
                        </div>
                        <div>
                          <strong className="text-[#292D29]">Comparison:</strong>{" "}
                          {a.historical_comparison || "—"}
                        </div>
                        <div>
                          <strong className="text-[#292D29]">Next Action:</strong>{" "}
                          {a.recommended_action || "—"}
                        </div>
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-2 text-[11px] text-[#5A605A]">
                    <span>{formatDateTime(a.created_at)}</span>
                    <button
                      type="button"
                      onClick={() => markRead(a.id, !a.is_read)}
                      className="font-medium text-[#193B32] hover:underline"
                    >
                      {a.is_read ? "Mark Unread" : "Mark Read"}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
