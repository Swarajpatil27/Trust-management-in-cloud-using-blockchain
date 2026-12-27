import React, { useState } from "react";
import { Shield, Lock, Database, Activity, AlertTriangle, CheckCircle2 } from "lucide-react";

interface AuthModuleProps {
  onLogin: (email: string, password: string) => Promise<void>;
  onRegister: (
    email: string,
    password: string,
    name: string,
    role: string
  ) => Promise<boolean>;
  authError: string | null;
  authLoading: boolean;
}

export const AuthModule: React.FC<AuthModuleProps> = ({
  onLogin,
  onRegister,
  authError,
  authLoading,
}) => {
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [emailInput, setEmailInput] = useState("");
  const [passwordInput, setPasswordInput] = useState("");
  const [nameInput, setNameInput] = useState("");
  const [roleInput, setRoleInput] = useState("owner");
  const [registrationSuccess, setRegistrationSuccess] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setRegistrationSuccess(null);
    if (authMode === "login") {
      await onLogin(emailInput, passwordInput);
    } else {
      const registeredEmail = emailInput;
      const success = await onRegister(emailInput, passwordInput, nameInput || "Cloud User", roleInput);
      if (success) {
        setRegistrationSuccess(
          `Account for '${registeredEmail}' created successfully! Please sign in with your password to access the dashboard.`
        );
        setAuthMode("login");
        setPasswordInput("");
      }
    }
  };

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col justify-center items-center p-6">
      <div className="max-w-4xl w-full grid grid-cols-1 lg:grid-cols-12 bg-slate-900/90 border border-slate-800 rounded-2xl shadow-2xl overflow-hidden">
        {/* Left Hero Column */}
        <div className="lg:col-span-6 p-8 bg-gradient-to-br from-indigo-950/80 via-slate-900 to-slate-950 border-b lg:border-b-0 lg:border-r border-slate-800 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2.5 px-3 py-1.5 rounded-full bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 text-xs font-medium mb-6">
              <Shield className="w-4 h-4" />
              <span>EVM Smart Contracts • AES-256-GCM • Trust Management</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-white mb-3">
              Trust Management in Cloud Using Blockchain
            </h1>
            <p className="text-sm text-slate-400 leading-relaxed mb-6">
              Encrypted cloud object storage where every upload, access grant, revocation, and SHA-256
              integrity check leaves an immutable on-chain record—powering real-time, explainable
              reputation trust scores.
            </p>

            <div className="space-y-3 text-xs text-slate-300">
              <div className="flex items-start gap-2.5">
                <Lock className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
                <span>
                  <strong>Envelope Encryption:</strong> Per-file 256-bit DEK with AES-256-GCM wrapped by KMS Master Key.
                </span>
              </div>
              <div className="flex items-start gap-2.5">
                <Database className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>
                  <strong>On-Chain Access & Integrity:</strong> Solidity smart contract enforces permissions & detects bit-rot tampering.
                </span>
              </div>
              <div className="flex items-start gap-2.5">
                <Activity className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                <span>
                  <strong>Beta Trust Engine:</strong> Dynamic reputation scoring with temporal decay based on verified on-chain actions.
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Right Form Column */}
        <div className="lg:col-span-6 p-8 flex flex-col justify-center">
          <div className="flex gap-2 mb-6 bg-slate-950 p-1 rounded-lg border border-slate-800">
            <button
              type="button"
              onClick={() => {
                setAuthMode("login");
                setRegistrationSuccess(null);
              }}
              className={`flex-1 py-2 text-xs font-semibold rounded-md transition ${
                authMode === "login" ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setAuthMode("register");
                setRegistrationSuccess(null);
              }}
              className={`flex-1 py-2 text-xs font-semibold rounded-md transition ${
                authMode === "register" ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Register Account
            </button>
          </div>

          {registrationSuccess && (
            <div className="mb-4 p-3 rounded-lg bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{registrationSuccess}</span>
            </div>
          )}

          {authError && (
            <div className="mb-4 p-3 rounded-lg bg-rose-500/15 border border-rose-500/40 text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{authError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {authMode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={nameInput}
                  onChange={(e) => setNameInput(e.target.value)}
                  placeholder="e.g. Rohan Kulkarni"
                  className="w-full px-3.5 py-2.5 rounded-lg bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Email Address</label>
              <input
                type="email"
                required
                value={emailInput}
                onChange={(e) => setEmailInput(e.target.value)}
                placeholder="e.g. user@organization.com"
                className="w-full px-3.5 py-2.5 rounded-lg bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Password
              </label>
              <input
                type="password"
                required
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3.5 py-2.5 rounded-lg bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
              />
            </div>

            {authMode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Role</label>
                <select
                  value={roleInput}
                  onChange={(e) => setRoleInput(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-lg bg-slate-950 border border-slate-800 text-sm text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="owner">Data Owner (Upload, Share, Revoke)</option>
                  <option value="consumer">Data Consumer (Request & Download Shared Files)</option>
                  <option value="admin">System Administrator (Monitor, Audit, Thresholds)</option>
                </select>
              </div>
            )}

            <button
              type="submit"
              disabled={authLoading}
              className="w-full py-2.5 px-4 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-sm transition shadow-lg shadow-indigo-600/25"
            >
              {authLoading
                ? "Authenticating..."
                : authMode === "login"
                ? "Sign In to TrustCloud"
                : "Register & Provision On-Chain Identity"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
