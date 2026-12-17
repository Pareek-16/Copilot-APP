import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, HeartPulse, Info, Sparkles } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";

export function HealthScorePage() {
  const { dataScope } = useApp();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/health-score?data_scope=${dataScope}`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [dataScope]);

  if (loading || !data) {
    return <div className="h-64 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#193B32]">Financial Health Score</h1>
        <p className="text-xs text-[#5A605A]">
          Explainable 0–100 indicator computed from your budget adherence, spending consistency, recurring burden, goal progress, and cashflow balance.
        </p>
      </div>

      {/* Explicit non-credit score disclaimer */}
      <div className="flex items-start gap-2.5 rounded-lg border border-[#DEDCD3] bg-[#EAE7DE] px-4 py-3 text-xs text-[#292D29]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#193B32]" />
        <span>{data.disclaimer}</span>
      </div>

      {!data.sufficient_data ? (
        <div className="rounded-lg border border-[#DEDCD3] bg-white p-6">
          <div className="flex items-center gap-2 text-base font-semibold text-[#C56B4E]">
            <AlertCircle className="h-5 w-5" />
            <span>Insufficient Data to Calculate Score</span>
          </div>
          <p className="mt-2 text-xs text-[#5A605A]">
            Rather than fabricating a score, here are the missing inputs needed:
          </p>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-xs text-[#292D29]">
            {(data.missing_inputs || []).map((m: string, idx: number) => (
              <li key={idx}>{m}</li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          <div className="grid gap-5 lg:grid-cols-12">
            <div className="flex flex-col justify-between rounded-lg border border-[#DEDCD3] bg-white p-6 lg:col-span-4">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-[#5A605A]">
                    Overall Score
                  </span>
                  <HeartPulse className="h-5 w-5 text-[#193B32]" />
                </div>
                <div className="mt-4 flex items-baseline gap-2">
                  <span className="font-display text-5xl font-bold text-[#193B32] num-tabular">
                    {data.overall_score}
                  </span>
                  <span className="text-sm text-[#5A605A]">/ 100</span>
                </div>
                <span className="mt-3 inline-block rounded bg-[#527C5A]/15 px-2.5 py-1 text-xs font-semibold text-[#527C5A]">
                  {data.rating_band}
                </span>
              </div>
              <p className="mt-4 border-t border-[#DEDCD3] pt-3 text-[11px] text-[#5A605A]">
                {data.methodology}
              </p>
            </div>

            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-8">
              <h2 className="font-display text-sm font-semibold text-[#193B32]">
                Individual Factor Breakdown
              </h2>
              <div className="mt-4 space-y-3.5">
                {(data.factors || []).map((f: any) => {
                  const pct = Math.round((f.score / f.max_score) * 100);
                  return (
                    <div key={f.name}>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-[#292D29]">
                          {f.name}{" "}
                          <span className="font-normal text-[#5A605A]">({f.metric})</span>
                        </span>
                        <span className="font-bold text-[#193B32] num-tabular">
                          {f.score} / {f.max_score}
                        </span>
                      </div>
                      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-[#EAE7DE]">
                        <div className="h-full bg-[#193B32]" style={{ width: `${pct}%` }} />
                      </div>
                      <p className="mt-1 text-[11px] text-[#5A605A]">{f.explanation}</p>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-12">
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-6">
              <div className="flex items-center gap-2 font-display text-sm font-semibold text-[#193B32]">
                <Sparkles className="h-4 w-4 text-[#C56B4E]" />
                <span>Improvement Recommendations</span>
              </div>
              <ul className="mt-3 list-disc space-y-2 pl-5 text-xs text-[#292D29]">
                {(data.recommendations || []).map((r: string, i: number) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
              {data.missing_inputs?.length > 0 && (
                <div className="mt-4 rounded border border-[#DEDCD3] bg-[#F5F2EA] p-3 text-[11px] text-[#5A605A]">
                  <strong>Partial input note:</strong> {data.missing_inputs.join(" ")}
                </div>
              )}
            </div>

            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 lg:col-span-6">
              <h2 className="font-display text-sm font-semibold text-[#193B32]">
                Historical Score Trend
              </h2>
              {data.history?.length > 0 ? (
                <div className="mt-3 h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.history}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="score"
                        stroke="#193B32"
                        strokeWidth={2.5}
                        dot={{ r: 4, fill: "#C56B4E" }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="mt-6 text-xs text-[#5A605A]">
                  Historical monthly snapshots will appear here as multi-month summaries accumulate.
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
