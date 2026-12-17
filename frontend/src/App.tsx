import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider, useApp } from "./context/AppContext";
import { AppShell } from "./components/AppShell";
import { LandingPage } from "./pages/LandingPage";
import { AuthPage } from "./pages/AuthPage";
import { DashboardPage } from "./pages/DashboardPage";
import { TransactionsPage } from "./pages/TransactionsPage";
import { CopilotPage } from "./pages/CopilotPage";
import { BudgetsPage } from "./pages/BudgetsPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { RecurringPage } from "./pages/RecurringPage";
import { AlertsPage } from "./pages/AlertsPage";
import { SimulatorPage } from "./pages/SimulatorPage";
import { HealthScorePage } from "./pages/HealthScorePage";
import { ReportsPage } from "./pages/ReportsPage";
import { AgentsMonitorPage } from "./pages/AgentsMonitorPage";
import { SettingsPage } from "./pages/SettingsPage";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loadingAuth } = useApp();
  if (loadingAuth) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F5F2EA] text-sm text-[#5A605A]">
        Loading workspace...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/auth" element={<AuthPage />} />
          <Route
            element={
              <ProtectedRoute>
                <AppShell />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/transactions" element={<TransactionsPage />} />
            <Route path="/copilot" element={<CopilotPage />} />
            <Route path="/budgets" element={<BudgetsPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route path="/recurring" element={<RecurringPage />} />
            <Route path="/alerts" element={<AlertsPage />} />
            <Route path="/simulator" element={<SimulatorPage />} />
            <Route path="/health-score" element={<HealthScorePage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/agents" element={<AgentsMonitorPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
}

export default App;
