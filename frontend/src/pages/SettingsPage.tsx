import React, { useEffect, useState } from "react";
import { Plus, Save, Trash2 } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { formatINR } from "../lib/format";

export function SettingsPage() {
  const { user, preferences, refreshMe, dataScope, setDataScope, activateDemoWorkspace, systemStatus } =
    useApp();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [incomeTarget, setIncomeTarget] = useState(String(user?.monthly_income_target || 0));
  const [budgetAlertPct, setBudgetAlertPct] = useState(String(preferences?.budget_alert_pct || 80));
  const [sensitivity, setSensitivity] = useState(preferences?.anomaly_sensitivity || "balanced");
  const [llmPref, setLlmPref] = useState(preferences?.llm_provider_preference || "auto");
  const [notifyBudget, setNotifyBudget] = useState(preferences?.notify_budget_alerts ?? true);
  const [notifyAnom, setNotifyAnom] = useState(preferences?.notify_anomalies ?? true);
  const [notifyRec, setNotifyRec] = useState(preferences?.notify_recurring ?? true);
  const [savedMsg, setSavedMsg] = useState("");

  // Financial Goals
  const [goals, setGoals] = useState<any[]>([]);
  const [goalTitle, setGoalTitle] = useState("");
  const [goalTarget, setGoalTarget] = useState("");
  const [goalCurrent, setGoalCurrent] = useState("0");

  const loadGoals = async () => {
    const res = await apiRequest(`/api/goals?data_scope=${dataScope}`);
    setGoals(res.goals || []);
  };

  useEffect(() => {
    setFullName(user?.full_name || "");
    setIncomeTarget(String(user?.monthly_income_target || 0));
    setBudgetAlertPct(String(preferences?.budget_alert_pct || 80));
    setSensitivity(preferences?.anomaly_sensitivity || "balanced");
    setLlmPref(preferences?.llm_provider_preference || "auto");
    setNotifyBudget(preferences?.notify_budget_alerts ?? true);
    setNotifyAnom(preferences?.notify_anomalies ?? true);
    setNotifyRec(preferences?.notify_recurring ?? true);
  }, [user, preferences]);

  useEffect(() => {
    loadGoals();
  }, [dataScope]);

  const handleSaveProfileAndPrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg("");
    await apiRequest("/api/profile", {
      method: "PUT",
      body: JSON.stringify({
        full_name: fullName,
        monthly_income_target: Number(incomeTarget || 0),
      }),
    });
    await apiRequest("/api/preferences", {
      method: "PUT",
      body: JSON.stringify({
        budget_alert_pct: Number(budgetAlertPct),
        anomaly_sensitivity: sensitivity,
        llm_provider_preference: llmPref,
        notify_budget_alerts: notifyBudget,
        notify_anomalies: notifyAnom,
        notify_recurring: notifyRec,
      }),
    });
    await refreshMe();
    setSavedMsg("Profile and preferences updated.");
  };

  const handleAddGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest(`/api/goals?data_scope=${dataScope}`, {
      method: "POST",
      body: JSON.stringify({
        title: goalTitle,
        target_amount: Number(goalTarget),
        current_amount: Number(goalCurrent || 0),
        priority: "high",
      }),
    });
    setGoalTitle("");
    setGoalTarget("");
    setGoalCurrent("0");
    loadGoals();
  };

  const handleDeleteGoal = async (id: string) => {
    await apiRequest(`/api/goals/${id}`, { method: "DELETE" });
    loadGoals();
  };

  const handleClearDemo = async () => {
    await apiRequest("/api/demo/clear", { method: "DELETE" });
    setDataScope("real");
    setSavedMsg("Sample demo dataset cleared. Your real imported data is untouched.");
  };

  const overrides = preferences?.merchant_category_overrides || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#193B32]">Settings & Profile</h1>
        <p className="text-xs text-[#5A605A]">
          Manage profile details, financial alert thresholds, savings goals, AI provider preference, and learned merchant memory.
        </p>
      </div>

      {savedMsg && (
        <div className="rounded-lg border border-[#527C5A]/40 bg-[#527C5A]/10 px-4 py-2.5 text-xs font-medium text-[#527C5A]">
          {savedMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleSaveProfileAndPrefs}
          className="space-y-4 rounded-lg border border-[#DEDCD3] bg-white p-5 text-xs lg:col-span-6"
        >
          <h2 className="font-display text-sm font-semibold text-[#193B32]">
            Profile & Intelligence Preferences
          </h2>
          <div>
            <label className="font-medium">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 w-full rounded border border-[#DEDCD3] px-3 py-2"
            />
          </div>
          <div>
            <label className="font-medium">Monthly Income Target (₹)</label>
            <input
              type="number"
              min="0"
              value={incomeTarget}
              onChange={(e) => setIncomeTarget(e.target.value)}
              className="mt-1 w-full rounded border border-[#DEDCD3] px-3 py-2"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="font-medium">Budget Alert Threshold (%)</label>
              <input
                type="number"
                min="10"
                max="100"
                value={budgetAlertPct}
                onChange={(e) => setBudgetAlertPct(e.target.value)}
                className="mt-1 w-full rounded border border-[#DEDCD3] px-3 py-2"
              />
            </div>
            <div>
              <label className="font-medium">Anomaly Sensitivity</label>
              <select
                value={sensitivity}
                onChange={(e) => setSensitivity(e.target.value as any)}
                className="mt-1 w-full rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2.5 py-2"
              >
                <option value="conservative">Conservative</option>
                <option value="balanced">Balanced</option>
                <option value="sensitive">Sensitive</option>
              </select>
            </div>
          </div>

          <div>
            <label className="font-medium">AI Inference Provider Preference</label>
            <select
              value={llmPref}
              onChange={(e) => setLlmPref(e.target.value as any)}
              className="mt-1 w-full rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2.5 py-2"
            >
              <option value="auto">Auto (NVIDIA NIM Primary, Groq Fallback)</option>
              <option value="nvidia">NVIDIA NIM</option>
              <option value="groq">Groq</option>
            </select>
            <p className="mt-1 text-[11px] text-[#5A605A]">
              Active runtime status: DB={systemStatus?.database_mode} · LLM={systemStatus?.llm_provider}
            </p>
          </div>

          <div className="space-y-2 pt-1">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={notifyBudget}
                onChange={(e) => setNotifyBudget(e.target.checked)}
                className="accent-[#193B32]"
              />
              Enable budget threshold alerts
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={notifyAnom}
                onChange={(e) => setNotifyAnom(e.target.checked)}
                className="accent-[#193B32]"
              />
              Enable anomaly & duplicate detection alerts
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={notifyRec}
                onChange={(e) => setNotifyRec(e.target.checked)}
                className="accent-[#193B32]"
              />
              Enable upcoming recurring payment reminders
            </label>
          </div>

          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#193B32] px-4 py-2 font-semibold text-white hover:bg-[#132E27]"
          >
            <Save className="h-3.5 w-3.5" />
            Save Preferences
          </button>
        </form>

        {/* Financial Goals & Memory */}
        <div className="space-y-5 lg:col-span-6">
          <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 text-xs">
            <h2 className="font-display text-sm font-semibold text-[#193B32]">
              Financial Goals ({dataScope === "demo" ? "Sample Workspace" : "My Workspace"})
            </h2>
            <form onSubmit={handleAddGoal} className="mt-3 grid grid-cols-3 gap-2">
              <input
                type="text"
                required
                placeholder="Goal title"
                value={goalTitle}
                onChange={(e) => setGoalTitle(e.target.value)}
                className="col-span-3 rounded border border-[#DEDCD3] px-2.5 py-1.5 sm:col-span-1"
              />
              <input
                type="number"
                required
                min="100"
                placeholder="Target ₹"
                value={goalTarget}
                onChange={(e) => setGoalTarget(e.target.value)}
                className="rounded border border-[#DEDCD3] px-2.5 py-1.5"
              />
              <div className="flex gap-1.5">
                <input
                  type="number"
                  min="0"
                  placeholder="Saved ₹"
                  value={goalCurrent}
                  onChange={(e) => setGoalCurrent(e.target.value)}
                  className="w-full rounded border border-[#DEDCD3] px-2 py-1.5"
                />
                <button
                  type="submit"
                  className="rounded bg-[#193B32] px-2.5 py-1.5 text-white"
                  title="Add Goal"
                >
                  <Plus className="h-4 w-4" />
                </button>
              </div>
            </form>

            <div className="mt-3 space-y-2">
              {goals.map((g) => (
                <div
                  key={g.id}
                  className="flex items-center justify-between rounded border border-[#DEDCD3] bg-[#F5F2EA] px-3 py-2"
                >
                  <div>
                    <div className="font-semibold text-[#292D29]">{g.title}</div>
                    <div className="text-[11px] text-[#5A605A] num-tabular">
                      {formatINR(g.current_amount)} / {formatINR(g.target_amount)}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeleteGoal(g.id)}
                    className="rounded p-1 text-[#5A605A] hover:text-[#B94D45]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 text-xs">
            <h2 className="font-display text-sm font-semibold text-[#193B32]">
              Learned Categorisation Memory
            </h2>
            <p className="mt-1 text-[11px] text-[#5A605A]">
              When you edit a transaction's category, the Categorisation Agent stores the merchant mapping here for future imports.
            </p>
            {Object.keys(overrides).length === 0 ? (
              <p className="mt-3 text-[11px] text-[#5A605A]">No custom merchant overrides learned yet.</p>
            ) : (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {Object.entries(overrides).map(([m, cat]) => (
                  <span
                    key={m}
                    className="rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1 text-[11px]"
                  >
                    <strong>{m}</strong> → {cat}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-[#DEDCD3] bg-white p-5 text-xs">
            <h2 className="font-display text-sm font-semibold text-[#193B32]">
              Sample Demo Dataset Controls
            </h2>
            <p className="mt-1 text-[11px] text-[#5A605A]">
              Demo records are isolated from your imported transactions via strict scope separation.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={activateDemoWorkspace}
                className="rounded-lg border border-[#193B32] px-3 py-1.5 font-semibold text-[#193B32] hover:bg-[#EAE7DE]"
              >
                Load / Switch to Sample Demo Dataset
              </button>
              <button
                type="button"
                onClick={handleClearDemo}
                className="rounded-lg border border-[#B94D45]/40 px-3 py-1.5 font-semibold text-[#B94D45] hover:bg-[#B94D45]/10"
              >
                Clear Sample Demo Data
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
