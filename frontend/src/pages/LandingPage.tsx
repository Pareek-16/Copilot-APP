import React from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  BarChart3,
  Bot,
  Calculator,
  CheckCircle2,
  FileSpreadsheet,
  Lock,
  ShieldCheck,
} from "lucide-react";
import { useApp } from "../context/AppContext";

const CAPABILITIES = [
  {
    icon: FileSpreadsheet,
    title: "Pandas UPI Statement Engine",
    description:
      "Flexible CSV column mapping, Indian date/INR normalisation, merchant extraction, and duplicate review without auto-discarding records.",
  },
  {
    icon: Bot,
    title: "LangGraph Multi-Agent Orchestrator",
    description:
      "Six specialised agents handle transaction parsing, categorisation, analysis, budgeting, recurring reminders, and PDF reporting.",
  },
  {
    icon: BarChart3,
    title: "Predictive Budget Intelligence",
    description:
      "Tracks daily burn rate against monthly category limits, forecasts end-of-month overruns, and discloses historical uncertainty.",
  },
  {
    icon: Calculator,
    title: "What-If Decision Simulator",
    description:
      "Test hypothetical purchases against your real cashflow and budgets before spending—purely read-only and risk-free.",
  },
  {
    icon: Activity,
    title: "Observable Agent Activity Monitor",
    description:
      "Inspect every orchestrator plan, tool invocation, execution timestamp, and agent output trace in real time.",
  },
  {
    icon: Lock,
    title: "Financial Safety by Design",
    description:
      "Never collects UPI PINs, OTPs, or banking passwords. Never initiates payments. Strict user-level database isolation.",
  },
];

export function LandingPage() {
  const { user } = useApp();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-[#F5F2EA] text-[#292D29]">
      <header className="border-b border-[#DEDCD3] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#193B32] text-xs font-bold text-white">
              UC
            </div>
            <span className="font-display text-base font-bold tracking-tight text-[#193B32]">
              UPI Spend Copilot
            </span>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <button
                type="button"
                onClick={() => navigate("/dashboard")}
                className="rounded-lg bg-[#193B32] px-4 py-2 text-sm font-medium text-white hover:bg-[#132E27]"
              >
                Open Dashboard
              </button>
            ) : (
              <>
                <Link
                  to="/auth"
                  className="rounded-lg border border-[#DEDCD3] bg-white px-4 py-2 text-sm font-medium text-[#292D29] hover:bg-[#EAE7DE]"
                >
                  Sign In
                </Link>
                <Link
                  to="/auth?mode=register"
                  className="rounded-lg bg-[#193B32] px-4 py-2 text-sm font-medium text-white hover:bg-[#132E27]"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-12 lg:py-16">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-md border border-[#DEDCD3] bg-white px-3 py-1 text-xs font-medium text-[#193B32]">
              <ShieldCheck className="h-3.5 w-3.5 text-[#527C5A]" />
              Agentic Financial Intelligence for Indian UPI Workflows
            </div>
            <h1 className="mt-4 font-display text-3xl font-bold tracking-tight text-[#193B32] sm:text-4xl">
              Turn raw UPI statements into proactive financial clarity.
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-[#5A605A]">
              UPI Spend Copilot combines deterministic Python and Pandas financial calculations with a
              LangGraph multi-agent architecture. Categorise merchants, detect recurring obligations,
              flag spending anomalies, forecast budget overruns, and simulate decisions without ever
              sharing banking credentials.
            </p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => navigate(user ? "/dashboard" : "/auth")}
                className="inline-flex items-center gap-2 rounded-lg bg-[#193B32] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#132E27]"
              >
                <span>{user ? "Go to Dashboard" : "Launch Workspace"}</span>
                <ArrowRight className="h-4 w-4" />
              </button>
              <Link
                to="/auth"
                className="rounded-lg border border-[#DEDCD3] bg-white px-5 py-2.5 text-sm font-medium text-[#292D29] hover:bg-[#EAE7DE]"
              >
                Explore Sample UPI Dataset
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-lg border border-[#DEDCD3] bg-white p-5">
              <div className="flex items-center justify-between border-b border-[#DEDCD3] pb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-[#5A605A]">
                  Verified Calculation Architecture
                </span>
                <span className="rounded bg-[#EAE7DE] px-2 py-0.5 text-[11px] font-medium text-[#193B32]">
                  No Hallucinated Figures
                </span>
              </div>
              <div className="mt-4 space-y-3 text-sm">
                <div className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#527C5A]" />
                  <div>
                    <div className="font-medium text-[#292D29]">Python & SQL Grounding</div>
                    <p className="text-xs text-[#5A605A]">
                      Every rupee figure, percentage delta, and forecast comes directly from stored records.
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#527C5A]" />
                  <div>
                    <div className="font-medium text-[#292D29]">Structured Financial Memory</div>
                    <p className="text-xs text-[#5A605A]">
                      Remembers your merchant category corrections, prior month budget overruns, and goals.
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#527C5A]" />
                  <div>
                    <div className="font-medium text-[#292D29]">Isolated Sample Mode</div>
                    <p className="text-xs text-[#5A605A]">
                      Test with a 4-month Indian UPI dataset without ever mixing sample data into your real ledger.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <section className="mt-14">
          <h2 className="font-display text-xl font-semibold text-[#193B32]">
            Platform Architecture & Capabilities
          </h2>
          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {CAPABILITIES.map((cap) => {
              const Icon = cap.icon;
              return (
                <div key={cap.title} className="rounded-lg border border-[#DEDCD3] bg-white p-5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-md border border-[#DEDCD3] bg-[#F5F2EA] text-[#193B32]">
                    <Icon className="h-4 w-4" />
                  </div>
                  <h3 className="mt-3.5 font-display text-sm font-semibold text-[#292D29]">
                    {cap.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#5A605A]">{cap.description}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>
    </div>
  );
}
