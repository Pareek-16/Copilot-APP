import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bell,
  Bot,
  Calculator,
  Database,
  FileText,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Menu,
  PieChart,
  Repeat,
  Settings,
  ShieldCheck,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/transactions", label: "Transactions", icon: ArrowLeftRight },
  { to: "/copilot", label: "AI Financial Copilot", icon: Bot },
  { to: "/budgets", label: "Budgets & Forecasts", icon: PieChart },
  { to: "/analytics", label: "Analytics & Insights", icon: BarChart3 },
  { to: "/recurring", label: "Recurring Payments", icon: Repeat },
  { to: "/alerts", label: "Alerts & Notifications", icon: Bell },
  { to: "/simulator", label: "What-If Simulator", icon: Calculator },
  { to: "/health-score", label: "Financial Health Score", icon: HeartPulse },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/agents", label: "Agent Activity Monitor", icon: Activity },
  { to: "/settings", label: "Settings & Profile", icon: Settings },
];

export function AppShell() {
  const {
    user,
    dataScope,
    setDataScope,
    unreadAlerts,
    logout,
    activateDemoWorkspace,
    systemStatus,
  } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [seedingDemo, setSeedingDemo] = useState(false);
  const navigate = useNavigate();

  const handleToggleScope = async (nextScope: "real" | "demo") => {
    if (nextScope === "demo") {
      setSeedingDemo(true);
      try {
        await activateDemoWorkspace();
      } finally {
        setSeedingDemo(false);
      }
    } else {
      setDataScope("real");
    }
  };

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const SidebarContent = () => (
    <div className="flex h-full flex-col border-r border-[#DEDCD3] bg-white">
      <div className="flex items-center justify-between border-b border-[#DEDCD3] px-5 py-4">
        <button
          type="button"
          onClick={() => navigate("/dashboard")}
          className="flex items-center gap-2.5 text-left"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#193B32] text-xs font-bold text-white">
            UC
          </div>
          <div>
            <div className="font-display text-sm font-bold tracking-tight text-[#193B32]">
              UPI Spend Copilot
            </div>
            <div className="text-[11px] text-[#5A605A]">Personal Finance Intelligence</div>
          </div>
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-[#5A605A] lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isAlerts = item.to === "/alerts";
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between rounded-md px-3 py-2 text-[13px] font-medium transition-colors ${
                  isActive
                    ? "bg-[#193B32] text-white"
                    : "text-[#292D29] hover:bg-[#EAE7DE]"
                }`
              }
            >
              <span className="flex items-center gap-2.5">
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </span>
              {isAlerts && unreadAlerts > 0 && (
                <span className="rounded-full bg-[#C56B4E] px-1.5 py-0.5 text-[10px] font-semibold text-white num-tabular">
                  {unreadAlerts}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="border-t border-[#DEDCD3] p-3">
        <div className="rounded-md border border-[#DEDCD3] bg-[#F5F2EA] p-2.5 text-[11px] text-[#5A605A]">
          <div className="flex items-center gap-1.5 font-medium text-[#193B32]">
            <ShieldCheck className="h-3.5 w-3.5" />
            <span>Read-Only Decision Support</span>
          </div>
          <p className="mt-1 leading-relaxed">
            Never collects UPI PINs or OTPs. Never initiates payments.
          </p>
        </div>
        <div className="mt-3 flex items-center justify-between px-1">
          <div className="min-w-0">
            <div className="truncate text-xs font-semibold text-[#292D29]">
              {user?.full_name || "Account"}
            </div>
            <div className="truncate text-[11px] text-[#5A605A]">{user?.email}</div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            className="rounded-md p-1.5 text-[#5A605A] hover:bg-[#EAE7DE] hover:text-[#B94D45]"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F5F2EA] text-[#292D29]">
      {/* Desktop persistent sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/30" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 w-64 max-w-[80vw]">
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top utility bar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-[#DEDCD3] bg-white px-4 py-3 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-md border border-[#DEDCD3] p-1.5 text-[#292D29] lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs text-[#5A605A]">
              <Database className="h-3.5 w-3.5 text-[#193B32]" />
              <span className="hidden sm:inline">Workspace:</span>
              <div className="inline-flex rounded-md border border-[#DEDCD3] bg-[#F5F2EA] p-0.5">
                <button
                  type="button"
                  onClick={() => handleToggleScope("real")}
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    dataScope === "real"
                      ? "bg-[#193B32] text-white"
                      : "text-[#292D29] hover:bg-[#EAE7DE]"
                  }`}
                >
                  My Imported Data
                </button>
                <button
                  type="button"
                  disabled={seedingDemo}
                  onClick={() => handleToggleScope("demo")}
                  className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                    dataScope === "demo"
                      ? "bg-[#C56B4E] text-white"
                      : "text-[#292D29] hover:bg-[#EAE7DE]"
                  }`}
                >
                  {seedingDemo ? "Loading Sample..." : "Sample Demo Dataset"}
                </button>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 text-xs">
            {systemStatus && (
              <span className="hidden rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2.5 py-1 text-[11px] text-[#5A605A] md:inline-block">
                DB: {systemStatus.supabase_configured ? "Supabase" : "Local SQLite"} · LLM:{" "}
                {systemStatus.llm_provider === "deterministic_fallback"
                  ? "Deterministic Engine"
                  : systemStatus.llm_provider.toUpperCase()}
              </span>
            )}
            <button
              type="button"
              onClick={() => navigate("/alerts")}
              className="relative rounded-md border border-[#DEDCD3] bg-white p-1.5 text-[#292D29] hover:bg-[#EAE7DE]"
              aria-label="Alerts"
            >
              <Bell className="h-4 w-4" />
              {unreadAlerts > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#C56B4E] px-1 text-[10px] font-bold text-white">
                  {unreadAlerts}
                </span>
              )}
            </button>
          </div>
        </header>

        {/* Clear isolation banner when viewing Demo Sample Dataset */}
        {dataScope === "demo" && (
          <div className="border-b border-[#DEDCD3] bg-[#EAE7DE] px-4 py-2 text-xs text-[#292D29] lg:px-6">
            <span className="mr-2 inline-block rounded bg-[#C56B4E] px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
              Sample Data
            </span>
            You are viewing the isolated 4-month Indian UPI demonstration dataset. Your real imported records remain completely separate.
          </div>
        )}

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 lg:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
