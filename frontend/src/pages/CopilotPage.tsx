import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, Bot, MessageSquarePlus, Send, Sparkles } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatDateShort, formatINR } from "../lib/format";
import { DateFilterBar } from "../components/DateFilterBar";

const SUGGESTED_QUESTIONS = [
  "How much did I spend this month?",
  "Where did most of my money go?",
  "Compare my spending with last month.",
  "How much did I spend on food?",
  "Show transactions above ₹1,000.",
  "Find possible duplicate payments.",
  "Identify recurring subscriptions.",
  "Am I exceeding my monthly budget?",
  "How much can I spend on shopping?",
  "Why did my expenses increase?",
  "Give me suggestions to reduce unnecessary spending.",
];

export function CopilotPage() {
  const { dataScope, datePreset, customStart, customEnd } = useApp();
  const [sessions, setSessions] = useState<any[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();

  const loadSessions = async () => {
    const res = await apiRequest(`/api/copilot/sessions?data_scope=${dataScope}`);
    setSessions(res.sessions || []);
  };

  useEffect(() => {
    setActiveSessionId(null);
    setMessages([]);
    loadSessions();
  }, [dataScope]);

  const selectSession = async (sid: string) => {
    setActiveSessionId(sid);
    const res = await apiRequest(`/api/copilot/sessions/${sid}/messages`);
    setMessages(res.messages || []);
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const sendQuery = async (questionText?: string) => {
    const q = (questionText ?? input).trim();
    if (!q || sending) return;
    if (!questionText) setInput("");

    const optimisticUser = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: q,
      structured_payload: {},
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setSending(true);

    try {
      const res = await apiRequest("/api/copilot/query", {
        method: "POST",
        body: JSON.stringify({
          message: q,
          session_id: activeSessionId,
          date_preset: datePreset,
          start_date: datePreset === "custom" ? customStart : null,
          end_date: datePreset === "custom" ? customEnd : null,
          data_scope: dataScope,
        }),
      });
      setActiveSessionId(res.session_id);
      setMessages((prev) => [
        ...prev,
        {
          id: `resp-${Date.now()}`,
          role: "assistant",
          content: res.answer,
          trace_id: res.trace_id,
          structured_payload: res,
        },
      ]);
      loadSessions();
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: `Error: ${err.message || "Unable to reach multi-agent orchestrator."}`,
          structured_payload: {},
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">AI Financial Copilot</h1>
          <p className="text-xs text-[#5A605A]">
            Multi-agent LangGraph assistant grounded in Python/SQL calculations and your Financial Memory.
          </p>
        </div>
        <DateFilterBar />
      </div>

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Session History */}
        <div className="rounded-lg border border-[#DEDCD3] bg-white p-3 lg:col-span-3">
          <button
            type="button"
            onClick={() => {
              setActiveSessionId(null);
              setMessages([]);
            }}
            className="flex w-full items-center justify-center gap-1.5 rounded-md bg-[#193B32] px-3 py-2 text-xs font-semibold text-white hover:bg-[#132E27]"
          >
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New Conversation
          </button>
          <div className="mt-3 text-[11px] font-semibold uppercase tracking-wider text-[#5A605A]">
            Recent Sessions
          </div>
          <div className="mt-2 max-h-[520px] space-y-1 overflow-y-auto">
            {sessions.length === 0 ? (
              <p className="py-3 text-xs text-[#5A605A]">No prior sessions yet.</p>
            ) : (
              sessions.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => selectSession(s.id)}
                  className={`w-full truncate rounded-md px-2.5 py-2 text-left text-xs transition-colors ${
                    activeSessionId === s.id
                      ? "bg-[#EAE7DE] font-semibold text-[#193B32]"
                      : "text-[#292D29] hover:bg-[#F5F2EA]"
                  }`}
                >
                  {s.title}
                </button>
              ))
            )}
          </div>
        </div>

        {/* Main Chat Area */}
        <div className="flex h-[680px] flex-col rounded-lg border border-[#DEDCD3] bg-white lg:col-span-9">
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.length === 0 && (
              <div className="space-y-4">
                <div className="rounded-lg border border-[#DEDCD3] bg-[#F5F2EA] p-4">
                  <div className="flex items-center gap-2 text-sm font-semibold text-[#193B32]">
                    <Bot className="h-4 w-4" />
                    <span>Ask anything about your UPI spending, budgets, or recurring bills</span>
                  </div>
                  <p className="mt-1 text-xs text-[#5A605A]">
                    Every query activates our Central Orchestrator and specialised backend agents. Select a
                    suggested prompt below or type your own question.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendQuery(q)}
                      className="rounded-md border border-[#DEDCD3] bg-white px-3 py-1.5 text-left text-xs font-medium text-[#292D29] transition-colors hover:border-[#193B32] hover:bg-[#EAE7DE]"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => {
              const payload = m.structured_payload || {};
              const isUser = m.role === "user";
              return (
                <div key={m.id} className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[90%] rounded-lg px-4 py-3 text-sm ${
                      isUser
                        ? "bg-[#193B32] text-white"
                        : "w-full border border-[#DEDCD3] bg-[#F5F2EA] text-[#292D29]"
                    }`}
                  >
                    <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>

                    {!isUser && payload.metrics_cards?.length > 0 && (
                      <div className="mt-3 grid gap-2 sm:grid-cols-4">
                        {payload.metrics_cards.map((mc: any, idx: number) => (
                          <div key={idx} className="rounded border border-[#DEDCD3] bg-white p-2.5">
                            <div className="text-[10px] uppercase tracking-wider text-[#5A605A]">
                              {mc.label}
                            </div>
                            <div className="mt-0.5 font-display text-sm font-bold text-[#193B32] num-tabular">
                              {mc.value}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {!isUser && payload.chart_data?.data?.length > 0 && (
                      <div className="mt-3 rounded border border-[#DEDCD3] bg-white p-3">
                        <div className="text-xs font-semibold text-[#193B32]">
                          {payload.chart_data.title}
                        </div>
                        <div className="mt-2 h-44">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={payload.chart_data.data}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#EAE7DE" />
                              <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                              <YAxis tick={{ fontSize: 10 }} />
                              <Tooltip formatter={(v: any) => formatINR(Number(v))} />
                              <Bar dataKey="amount" fill="#193B32" radius={[3, 3, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    )}

                    {!isUser && payload.referenced_transactions?.length > 0 && (
                      <div className="mt-3 rounded border border-[#DEDCD3] bg-white p-3">
                        <div className="text-[11px] font-semibold text-[#5A605A]">
                          Referenced Transactions
                        </div>
                        <div className="mt-1.5 divide-y divide-[#DEDCD3]">
                          {payload.referenced_transactions.slice(0, 5).map((t: any) => (
                            <div key={t.id} className="flex items-center justify-between py-1 text-xs">
                              <span>
                                <span className="text-[#5A605A]">{formatDateShort(t.txn_date)}</span> ·{" "}
                                <span className="font-medium">{t.merchant}</span> ({t.category})
                              </span>
                              <span className="font-semibold num-tabular">{formatINR(t.amount, 2)}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {!isUser && payload.recommendations?.length > 0 && (
                      <div className="mt-3 rounded border border-[#DEDCD3] bg-white p-3">
                        <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#C56B4E]">
                          <Sparkles className="h-3.5 w-3.5" />
                          Recommendations
                        </div>
                        <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[#292D29]">
                          {payload.recommendations.map((r: string, i: number) => (
                            <li key={i}>{r}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {!isUser && payload.agents_invoked?.length > 0 && (
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#DEDCD3] pt-2 text-[11px] text-[#5A605A]">
                        <div className="flex flex-wrap gap-1">
                          {payload.agents_invoked.map((ag: string) => (
                            <span
                              key={ag}
                              className="rounded border border-[#DEDCD3] bg-white px-1.5 py-0.5 text-[10px] font-medium text-[#193B32]"
                            >
                              {ag}
                            </span>
                          ))}
                        </div>
                        {payload.trace_id && (
                          <button
                            type="button"
                            onClick={() => navigate(`/agents?trace=${payload.trace_id}`)}
                            className="inline-flex items-center gap-1 font-medium text-[#193B32] hover:underline"
                          >
                            <Activity className="h-3 w-3" />
                            Inspect Agent Trace
                          </button>
                        )}
                      </div>
                    )}

                    {!isUser && payload.data_sufficiency_note && (
                      <div className="mt-2 text-[10px] text-[#5A605A]">
                        Note: {payload.data_sufficiency_note}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {sending && (
              <div className="rounded-lg border border-[#DEDCD3] bg-[#F5F2EA] px-4 py-3 text-xs text-[#5A605A]">
                Central Orchestrator coordinating specialised agents...
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuery();
            }}
            className="flex items-center gap-2 border-t border-[#DEDCD3] bg-white p-3"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about monthly spend, food budget, duplicates, or recurring bills..."
              className="flex-1 rounded-md border border-[#DEDCD3] bg-[#F5F2EA] px-3 py-2 text-sm focus:border-[#193B32] focus:bg-white focus:outline-none"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#193B32] px-4 py-2 text-sm font-semibold text-white hover:bg-[#132E27] disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              <span>Send</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
