import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest, getStoredToken, setStoredToken } from "../lib/api";

export type DataScope = "real" | "demo";
export type DatePreset = "this_week" | "this_month" | "last_month" | "last_3_months" | "custom";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone_hint?: string;
  monthly_income_target?: number;
  currency?: string;
  avatar_initials?: string;
}

export interface UserPreferences {
  id: string;
  budget_alert_pct: number;
  anomaly_sensitivity: "conservative" | "balanced" | "sensitive";
  notify_budget_alerts: boolean;
  notify_anomalies: boolean;
  notify_recurring: boolean;
  notify_monthly_reports: boolean;
  preferred_categories: string[];
  merchant_category_overrides: Record<string, string>;
  risk_notes: string;
  llm_provider_preference: "auto" | "nvidia" | "groq";
}

export interface SystemStatus {
  database_mode: string;
  llm_provider: string;
  supabase_configured: boolean;
}

interface AppContextValue {
  user: UserProfile | null;
  preferences: UserPreferences | null;
  systemStatus: SystemStatus | null;
  loadingAuth: boolean;
  dataScope: DataScope;
  setDataScope: (scope: DataScope) => void;
  datePreset: DatePreset;
  setDatePreset: (preset: DatePreset) => void;
  customStart: string;
  setCustomStart: (v: string) => void;
  customEnd: string;
  setCustomEnd: (v: string) => void;
  unreadAlerts: number;
  refreshUnreadAlerts: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => void;
  refreshMe: () => Promise<void>;
  activateDemoWorkspace: () => Promise<void>;
  buildDateQuery: () => string;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [preferences, setPreferences] = useState<UserPreferences | null>(null);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [loadingAuth, setLoadingAuth] = useState<boolean>(true);
  const [dataScope, setDataScopeState] = useState<DataScope>(
    () => (localStorage.getItem("upi_copilot_scope") as DataScope) || "real"
  );
  const [datePreset, setDatePreset] = useState<DatePreset>("this_month");
  const [customStart, setCustomStart] = useState<string>(() => {
    const d = new Date();
    d.setDate(1);
    return d.toISOString().slice(0, 10);
  });
  const [customEnd, setCustomEnd] = useState<string>(() => new Date().toISOString().slice(0, 10));
  const [unreadAlerts, setUnreadAlerts] = useState<number>(0);

  const setDataScope = useCallback((scope: DataScope) => {
    setDataScopeState(scope);
    localStorage.setItem("upi_copilot_scope", scope);
  }, []);

  const refreshSystemStatus = useCallback(async () => {
    try {
      const s = await apiRequest<SystemStatus>("/api/system/status");
      setSystemStatus(s);
    } catch {
      // ignore if offline
    }
  }, []);

  const refreshUnreadAlerts = useCallback(async () => {
    if (!getStoredToken()) return;
    try {
      const res = await apiRequest<{ unread_count: number }>(`/api/alerts?data_scope=${dataScope}`);
      setUnreadAlerts(res.unread_count || 0);
    } catch {
      // ignore
    }
  }, [dataScope]);

  const refreshMe = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setPreferences(null);
      setLoadingAuth(false);
      return;
    }
    try {
      const res = await apiRequest<{ user: UserProfile; preferences: UserPreferences }>("/api/auth/me");
      setUser(res.user);
      setPreferences(res.preferences);
    } catch {
      setStoredToken(null);
      setUser(null);
      setPreferences(null);
    } finally {
      setLoadingAuth(false);
    }
  }, []);

  useEffect(() => {
    refreshSystemStatus();
    refreshMe();
  }, [refreshSystemStatus, refreshMe]);

  useEffect(() => {
    if (user) {
      refreshUnreadAlerts();
    }
  }, [user, dataScope, refreshUnreadAlerts]);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<{ access_token: string; user: UserProfile }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    await refreshMe();
  };

  const register = async (email: string, password: string, fullName: string) => {
    const res = await apiRequest<{ access_token: string; user: UserProfile }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name: fullName }),
    });
    setStoredToken(res.access_token);
    await refreshMe();
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
    setPreferences(null);
    setUnreadAlerts(0);
  };

  const activateDemoWorkspace = async () => {
    await apiRequest("/api/demo/seed", { method: "POST" });
    setDataScope("demo");
    await refreshUnreadAlerts();
  };

  const buildDateQuery = useCallback(() => {
    const params = new URLSearchParams();
    params.set("date_preset", datePreset);
    params.set("data_scope", dataScope);
    if (datePreset === "custom" && customStart && customEnd) {
      params.set("start_date", customStart);
      params.set("end_date", customEnd);
    }
    return params.toString();
  }, [datePreset, dataScope, customStart, customEnd]);

  return (
    <AppContext.Provider
      value={{
        user,
        preferences,
        systemStatus,
        loadingAuth,
        dataScope,
        setDataScope,
        datePreset,
        setDatePreset,
        customStart,
        setCustomStart,
        customEnd,
        setCustomEnd,
        unreadAlerts,
        refreshUnreadAlerts,
        login,
        register,
        logout,
        refreshMe,
        activateDemoWorkspace,
        buildDateQuery,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
