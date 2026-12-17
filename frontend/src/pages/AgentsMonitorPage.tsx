import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Activity, CheckCircle2, Clock, RefreshCw, XCircle } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatDateTime } from "../lib/format";
import { EmptyState } from "../components/EmptyState";

export function AgentsMonitorPage() {
  const { dataScope } = useApp();
  const [searchParams, setSearchParams] = useSearchParams();
  const traceFilter = searchParams.get("trace") || "";
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadLogs = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      if (traceFilter) p.set("trace_id", traceFilter);
      else p.set("data_scope", dataScope);
      const res = await apiRequest(`/api/agents/logs?${p.toString()}`);
      setLogs(res.logs || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, [dataScope, traceFilter]);

  // Group logs by trace_id preserving recency
  const groupedTraces: { trace_id: string; steps: any[] }[] = [];
  const map = new Map<string, any[]>();
  for (const log of logs) {
    if (!map.has(log.trace_id)) {
      const arr: any[] = [];
      map.set(log.trace_id, arr);
      groupedTraces.push({ trace_id: log.trace_id, steps: arr });
    }
    map.get(log.trace_id)!.push(log);
  }
  for (const g of groupedTraces) {
    g.steps.sort((a, b) => a.step_order - b.step_order);
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">Agent Activity Monitor</h1>
          <p className="text-xs text-[#5A605A]">
            Live backend execution traces from the LangGraph Central Orchestrator and all 6 specialised agents. Every entry is a genuine database log.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {traceFilter && (
            <button
              type="button"
              onClick={() => setSearchParams({})}
              className="rounded-lg border border-[#DEDCD3] bg-white px-3 py-2 text-xs font-medium text-[#292D29]"
            >
              Show All Traces
            </button>
          )}
          <button
            type="button"
            onClick={loadLogs}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#193B32] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#132E27]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Logs
          </button>
        </div>
      </div>

      {loading ? (
        <div className="h-64 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />
      ) : groupedTraces.length === 0 ? (
        <EmptyState
          icon={<Activity className="h-5 w-5" />}
          title="No agent execution logs recorded yet"
          description="Ask a question in AI Financial Copilot, upload a CSV statement, or run a recurring scan to observe real multi-agent execution steps here."
        />
      ) : (
        <div className="space-y-4">
          {groupedTraces.map((trace) => (
            <div key={trace.trace_id} className="rounded-lg border border-[#DEDCD3] bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DEDCD3] pb-3">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-[#193B32] px-2 py-0.5 font-mono text-[11px] font-semibold text-white">
                    {trace.trace_id}
                  </span>
                  <span className="text-xs font-semibold text-[#292D29]">
                    {trace.steps.length} Execution Step(s)
                  </span>
                </div>
                <span className="text-[11px] text-[#5A605A]">
                  {formatDateTime(trace.steps[0]?.created_at)}
                </span>
              </div>

              <div className="mt-3 space-y-2.5">
                {trace.steps.map((step) => (
                  <div
                    key={step.id}
                    className="rounded-md border border-[#DEDCD3] bg-[#F5F2EA] p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-[#193B32] text-[10px] font-bold text-white num-tabular">
                          {step.step_order}
                        </span>
                        <span className="font-display font-semibold text-[#193B32]">
                          {step.agent_name}
                        </span>
                        {step.status === "completed" ? (
                          <span className="inline-flex items-center gap-1 rounded bg-[#527C5A]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#527C5A]">
                            <CheckCircle2 className="h-3 w-3" /> Completed
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded bg-[#B94D45]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#B94D45]">
                            <XCircle className="h-3 w-3" /> {step.status}
                          </span>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 text-[11px] text-[#5A605A] num-tabular">
                        <Clock className="h-3 w-3" /> {step.duration_ms} ms
                      </span>
                    </div>

                    <div className="mt-2 font-medium text-[#292D29]">{step.task_received}</div>

                    <div className="mt-2 grid gap-2 text-[11px] text-[#5A605A] sm:grid-cols-2">
                      <div>
                        <strong className="text-[#292D29]">Input Summary:</strong>{" "}
                        {step.input_summary || "—"}
                      </div>
                      <div>
                        <strong className="text-[#292D29]">Output Summary:</strong>{" "}
                        {step.output_summary || "—"}
                      </div>
                    </div>

                    {Array.isArray(step.tools_used) && step.tools_used.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {step.tools_used.map((tool: string, i: number) => (
                          <span
                            key={i}
                            className="rounded border border-[#DEDCD3] bg-white px-2 py-0.5 font-mono text-[10px] text-[#193B32]"
                          >
                            {tool}
                          </span>
                        ))}
                      </div>
                    )}

                    {step.error_message && (
                      <div className="mt-2 rounded bg-[#B94D45]/10 px-2.5 py-1.5 text-[11px] text-[#B94D45]">
                        Error: {step.error_message}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
