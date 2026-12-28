import React, { useState } from "react";
import {
  Flame,
  RefreshCw,
  AlertTriangle,
  FileSpreadsheet,
  Printer,
  Sliders,
  Users,
  Shield,
} from "lucide-react";
import { UserProfile, shortHash, tierBadgeClass } from "../types";

interface AdminModuleProps {
  currentUser: UserProfile;
  allUsers: UserProfile[];
  alerts: any[];
  trustedThreshold: number;
  restrictedThreshold: number;
  blockedThreshold: number;
  auditRunning: boolean;
  setTrustedThreshold: (val: number) => void;
  setRestrictedThreshold: (val: number) => void;
  setBlockedThreshold: (val: number) => void;
  onRunFullAudit: () => Promise<void>;
  onSimulateAttack: (targetEmail?: string) => Promise<void>;
  onDownloadCsvReport: () => Promise<void>;
  onSaveThresholds: (e: React.FormEvent) => Promise<void>;
  onResolveAlert: (alertId: number) => Promise<void>;
  onUpdateUserStatus: (targetUserId: number, newStatus: string) => Promise<void>;
}

export const AdminModule: React.FC<AdminModuleProps> = ({
  currentUser,
  allUsers,
  alerts,
  trustedThreshold,
  restrictedThreshold,
  blockedThreshold,
  auditRunning,
  setTrustedThreshold,
  setRestrictedThreshold,
  setBlockedThreshold,
  onRunFullAudit,
  onSimulateAttack,
  onDownloadCsvReport,
  onSaveThresholds,
  onResolveAlert,
  onUpdateUserStatus,
}) => {
  const nonAdminUsers = allUsers.filter((u) => u.id !== currentUser.id);
  const [selectedTargetEmail, setSelectedTargetEmail] = useState<string>("");
  const effectiveTarget = selectedTargetEmail || nonAdminUsers[0]?.email || "";

  return (
    <div className="space-y-6">
      {currentUser.role !== "admin" && (
        <div className="p-3.5 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Shield className="w-4 h-4 text-indigo-400 shrink-0" />
            <span>
              <strong>Role Access Control:</strong> Viewing as <strong>{currentUser.name}</strong> ({currentUser.role.toUpperCase()}). You can inspect real-time system alerts, contracts, and thresholds. Administrative actions are restricted to System Administrators.
            </span>
          </div>
        </div>
      )}

      {/* Top Admin Controls & Evaluation Lab */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Live Security Evaluation & Attack Simulator */}
        <div className="lg:col-span-7 bg-slate-900/90 border border-slate-800 rounded-xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <Flame className="w-4 h-4 text-amber-400" />
                <span>Security Governance & Integrity Verification</span>
              </h2>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
            <button
              onClick={onRunFullAudit}
              disabled={auditRunning}
              className="p-3.5 rounded-xl bg-indigo-600/20 hover:bg-indigo-600/30 border border-indigo-500/40 text-left transition"
            >
              <div className="flex items-center gap-2 text-xs font-bold text-indigo-300">
                <RefreshCw className={`w-4 h-4 ${auditRunning ? "animate-spin" : ""}`} />
                <span>Run Full S3 Integrity Audit</span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Re-hashes all stored S3 files, compares with on-chain SHA-256, and anchors provider trust.
              </p>
            </button>

            <div className="p-3.5 rounded-xl bg-rose-600/20 border border-rose-500/40 text-left transition flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2 text-xs font-bold text-rose-300">
                  <AlertTriangle className="w-4 h-4" />
                  <span>Simulate Unauthorized Access</span>
                </div>
                <div className="mt-2">
                  <select
                    value={effectiveTarget}
                    onChange={(e) => setSelectedTargetEmail(e.target.value)}
                    className="w-full text-[11px] px-2 py-1 rounded bg-slate-950 border border-slate-700 text-slate-200"
                  >
                    {nonAdminUsers.map((u) => (
                      <option key={u.id} value={u.email}>
                        Target: {u.name} ({u.email})
                      </option>
                    ))}
                    {nonAdminUsers.length === 0 && (
                      <option value="">No other users registered</option>
                    )}
                  </select>
                </div>
              </div>
              <button
                onClick={() => onSimulateAttack(effectiveTarget)}
                disabled={!effectiveTarget}
                className="mt-2.5 w-full py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 disabled:opacity-50 text-white font-semibold text-xs transition"
              >
                Trigger Attack Event
              </button>
            </div>

            <button
              onClick={onDownloadCsvReport}
              className="p-3.5 rounded-xl bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-left transition"
            >
              <div className="flex items-center gap-2 text-xs font-bold text-emerald-300">
                <FileSpreadsheet className="w-4 h-4" />
                <span>Export Audit Report (CSV)</span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Download full on-chain event log with transaction hashes and timestamps.
              </p>
            </button>

            <button
              onClick={() => window.print()}
              className="p-3.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-left transition"
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-200">
                <Printer className="w-4 h-4" />
                <span>Export PDF / Print Report</span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Generate formatted audit & trust summary for project documentation.
              </p>
            </button>
          </div>
        </div>

        {/* Right: Configurable Trust Thresholds */}
        <div className="lg:col-span-5 bg-slate-900/90 border border-slate-800 rounded-xl p-6">
          <h3 className="text-sm font-bold text-white flex items-center gap-2 mb-3">
            <Sliders className="w-4 h-4 text-indigo-400" />
            <span>Smart Contract Trust Thresholds</span>
          </h3>
          <form onSubmit={onSaveThresholds} className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-300">Trusted Tier Minimum (≥):</span>
              <input
                type="number"
                value={trustedThreshold}
                onChange={(e) => setTrustedThreshold(Number(e.target.value))}
                className="w-20 px-2.5 py-1.5 rounded bg-slate-950 border border-slate-800 text-white font-mono"
              />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-300">Restricted Access Cutoff (&lt;):</span>
              <input
                type="number"
                value={restrictedThreshold}
                onChange={(e) => setRestrictedThreshold(Number(e.target.value))}
                className="w-20 px-2.5 py-1.5 rounded bg-slate-950 border border-slate-800 text-white font-mono"
              />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-300">Blocked Account Cutoff (&lt;):</span>
              <input
                type="number"
                value={blockedThreshold}
                onChange={(e) => setBlockedThreshold(Number(e.target.value))}
                className="w-20 px-2.5 py-1.5 rounded bg-slate-950 border border-slate-800 text-white font-mono"
              />
            </div>
            <button
              type="submit"
              className="w-full mt-2 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold transition"
            >
              Sync Thresholds to Smart Contract (Admin Role)
            </button>
          </form>
        </div>
      </div>

      {/* Security Alerts Center */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-400" />
            <span>Real-Time Security & Integrity Alerts ({alerts.length})</span>
          </h3>
        </div>
        {alerts.length === 0 ? (
          <div className="p-6 text-xs text-slate-400">No security alerts triggered yet.</div>
        ) : (
          <div className="divide-y divide-slate-800 max-h-80 overflow-y-auto">
            {alerts.map((al) => (
              <div key={al.id} className="p-4 flex items-center justify-between gap-4">
                <div className="flex items-start gap-3">
                  <span
                    className={`mt-0.5 px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                      al.severity === "critical"
                        ? "bg-rose-500 text-white"
                        : "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                    }`}
                  >
                    {al.severity}
                  </span>
                  <div>
                    <div className="text-xs font-bold text-white">
                      {al.type} — <span className="text-indigo-300">{al.entity}</span>
                    </div>
                    <div className="text-xs text-slate-300 mt-0.5">{al.message}</div>
                    <div className="text-[11px] font-mono text-slate-500 mt-1">
                      Tx: {shortHash(al.tx_hash)} • {new Date(al.created_at).toLocaleTimeString()}
                    </div>
                  </div>
                </div>
                <div>
                  {al.status === "open" ? (
                    <button
                      onClick={() => onResolveAlert(al.id)}
                      className="px-3 py-1 rounded bg-slate-800 hover:bg-emerald-600 text-xs text-slate-200 hover:text-white transition"
                    >
                      Resolve
                    </button>
                  ) : (
                    <span className="text-[11px] font-mono text-slate-500 uppercase">{al.status}</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* User Trust & Governance Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-800">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <Users className="w-4 h-4 text-indigo-400" />
            <span>Registered Entities & Trust Governance</span>
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-950/60 text-slate-400 border-b border-slate-800 uppercase text-[11px]">
                <th className="py-3 px-4">User</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Linked EVM Wallet</th>
                <th className="py-3 px-4">Trust Score</th>
                <th className="py-3 px-4">Tier</th>
                <th className="py-3 px-4">Account Status</th>
                <th className="py-3 px-4 text-right">Admin Governance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {allUsers.map((u) => (
                <tr key={u.id} className="hover:bg-slate-800/30">
                  <td className="py-3 px-4">
                    <div className="font-semibold text-white">{u.name}</div>
                    <div className="text-slate-400 font-mono text-[11px]">{u.email}</div>
                  </td>
                  <td className="py-3 px-4 uppercase font-mono text-[11px]">{u.role}</td>
                  <td className="py-3 px-4 font-mono text-[11px] text-slate-300">
                    {shortHash(u.wallet_address)}
                  </td>
                  <td className="py-3 px-4 font-mono font-bold text-sm text-white">
                    {u.trust_score.toFixed(1)}
                  </td>
                  <td className="py-3 px-4">
                    <span className={`px-2 py-0.5 rounded border text-[11px] font-semibold ${tierBadgeClass(u.trust_tier)}`}>
                      {u.trust_tier}
                    </span>
                  </td>
                  <td className="py-3 px-4 uppercase font-mono text-[11px]">
                    <span
                      className={
                        u.status === "active"
                          ? "text-emerald-400"
                          : u.status === "restricted"
                          ? "text-amber-400"
                          : "text-rose-400"
                      }
                    >
                      {u.status}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <div className="inline-flex gap-1.5">
                      <button
                        onClick={() => onUpdateUserStatus(u.id, "active")}
                        className="px-2 py-1 rounded bg-emerald-500/15 hover:bg-emerald-500/30 text-emerald-300 text-[11px]"
                      >
                        Unblock / Active
                      </button>
                      <button
                        onClick={() => onUpdateUserStatus(u.id, "flagged")}
                        className="px-2 py-1 rounded bg-amber-500/15 hover:bg-amber-500/30 text-amber-300 text-[11px]"
                      >
                        Flag
                      </button>
                      <button
                        onClick={() => onUpdateUserStatus(u.id, "blocked")}
                        className="px-2 py-1 rounded bg-rose-500/15 hover:bg-rose-500/30 text-rose-300 text-[11px]"
                      >
                        Block
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
