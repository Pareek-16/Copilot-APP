import React, { useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { Lock, ShieldCheck } from "lucide-react";
import { useApp } from "../context/AppContext";

export function AuthPage() {
  const [searchParams] = useSearchParams();
  const [mode, setMode] = useState<"login" | "register">(
    searchParams.get("mode") === "register" ? "register" : "login"
  );
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const { login, register, activateDemoWorkspace, systemStatus } = useApp();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "register") {
        await register(email, password, fullName);
      } else {
        await login(email, password);
      }
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleInstantDemo = async () => {
    setError("");
    setLoading(true);
    const demoEmail = "demo.judge@upicopilot.in";
    const demoPass = "DemoJudge2026!";
    try {
      try {
        await login(demoEmail, demoPass);
      } catch {
        await register(demoEmail, demoPass, "Hackathon Reviewer");
      }
      await activateDemoWorkspace();
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.message || "Could not launch demo workspace");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-[#F5F2EA] px-4 py-10">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-6 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#193B32] text-xs font-bold text-white">
              UC
            </div>
            <span className="font-display text-base font-bold text-[#193B32]">UPI Spend Copilot</span>
          </Link>
          <span className="rounded border border-[#DEDCD3] bg-white px-2 py-0.5 text-[11px] text-[#5A605A]">
            {systemStatus
              ? systemStatus.supabase_configured
                ? "Supabase Auth"
                : "Local Secure Auth"
              : "Backend Offline (Port 8000)"}
          </span>
        </div>

        <div className="rounded-lg border border-[#DEDCD3] bg-white p-6">
          <div className="flex rounded-md border border-[#DEDCD3] bg-[#F5F2EA] p-1">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
              }}
              className={`flex-1 rounded py-1.5 text-xs font-semibold transition-colors ${
                mode === "login" ? "bg-[#193B32] text-white" : "text-[#292D29]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
              }}
              className={`flex-1 rounded py-1.5 text-xs font-semibold transition-colors ${
                mode === "register" ? "bg-[#193B32] text-white" : "text-[#292D29]"
              }`}
            >
              Create Account
            </button>
          </div>

          <h1 className="mt-5 font-display text-xl font-semibold text-[#292D29]">
            {mode === "login" ? "Welcome back" : "Create your financial workspace"}
          </h1>
          <p className="mt-1 text-xs text-[#5A605A]">
            {mode === "login"
              ? "Sign in to access your isolated UPI ledger, budgets, and AI Copilot."
              : "Set up your private personal finance workspace."}
          </p>

          {error && (
            <div className="mt-4 rounded-md border border-[#B94D45]/40 bg-[#B94D45]/10 px-3 py-2 text-xs text-[#B94D45]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-4 space-y-3.5">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-[#292D29]">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Ananya Rao"
                  className="mt-1 w-full rounded-md border border-[#DEDCD3] bg-white px-3 py-2 text-sm focus:border-[#193B32] focus:outline-none"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-medium text-[#292D29]">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.in"
                className="mt-1 w-full rounded-md border border-[#DEDCD3] bg-white px-3 py-2 text-sm focus:border-[#193B32] focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#292D29]">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="mt-1 w-full rounded-md border border-[#DEDCD3] bg-white px-3 py-2 text-sm focus:border-[#193B32] focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#193B32] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#132E27] disabled:opacity-60"
            >
              <Lock className="h-3.5 w-3.5" />
              <span>{loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}</span>
            </button>
          </form>

          <div className="my-5 flex items-center gap-3">
            <div className="h-px flex-1 bg-[#DEDCD3]" />
            <span className="text-[11px] uppercase tracking-wider text-[#5A605A]">Or evaluate instantly</span>
            <div className="h-px flex-1 bg-[#DEDCD3]" />
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={handleInstantDemo}
            className="w-full rounded-lg border border-[#C56B4E] bg-[#F5F2EA] px-4 py-2.5 text-xs font-semibold text-[#C56B4E] transition-colors hover:bg-[#EAE7DE]"
          >
            Sign In with Demo Evaluator Account & Sample UPI Data
          </button>

          <div className="mt-4 flex items-center gap-2 text-[11px] text-[#5A605A]">
            <ShieldCheck className="h-4 w-4 shrink-0 text-[#527C5A]" />
            <span>
              We never request UPI PINs, OTPs, or netbanking passwords.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
