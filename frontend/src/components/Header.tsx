import React from "react";
import {
  Shield,
  FileText,
  Activity,
  Terminal,
  LogOut,
  Wallet,
  Database,
} from "lucide-react";
import {
  UserProfile,
  shortHash,
  tierBadgeClass,
} from "../types";

interface HeaderProps {
  user: UserProfile;
  systemHealth: any;
  providerTrustData: any;
  wsConnected: boolean;
  chainEventsCount: number;
  openAlertsCount: number;
  activeTab: "files" | "trust" | "activity" | "admin";
  onTabChange: (tab: "files" | "trust" | "activity" | "admin") => void;
  onOpenWalletModal: () => void;
  onLogout: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  user,
  systemHealth,
  providerTrustData,
  wsConnected,
  chainEventsCount,
  openAlertsCount,
  activeTab,
  onTabChange,
  onOpenWalletModal,
  onLogout,
}) => {
  return (
    <header className="border-b border-slate-800/80 bg-slate-900/75 backdrop-blur-md sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
        {/* Brand + Chain Status */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-indigo-600 flex items-center justify-center shadow-md shadow-indigo-600/30">
            <Shield className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-bold text-base tracking-tight text-white">TrustCloud</span>
              <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-800 border border-slate-700 font-mono text-slate-300">
                {systemHealth?.blockchain_connected
                  ? systemHealth?.chain_id
                    ? `EVM Chain #${systemHealth.chain_id}`
                    : "EVM Live"
                  : "EVM Simulator"}
              </span>
              <span
                className={`inline-flex items-center gap-1.5 text-[11px] px-2 py-0.5 rounded-full border ${
                  wsConnected
                    ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                    : "bg-amber-500/10 text-amber-400 border-amber-500/30"
                }`}
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    wsConnected ? "bg-emerald-400 animate-ping" : "bg-amber-400"
                  }`}
                />
                {wsConnected ? "WS LIVE" : "RECONNECTING"}
              </span>
            </div>
            <div className="text-[11px] text-slate-400 font-mono">
              Contract:{" "}
              {systemHealth?.contract_address
                ? shortHash(systemHealth.contract_address)
                : "Simulator Mode"}
            </div>
          </div>
        </div>

        {/* Right User & Provider Trust Badges */}
        <div className="flex items-center gap-3">
          {providerTrustData && (
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-xs">
              <Database className="w-3.5 h-3.5 text-indigo-400" />
              <span className="text-slate-400">Provider Trust:</span>
              <span className="font-mono font-bold text-white">
                {providerTrustData.current_score.toFixed(1)}
              </span>
              <span
                className={`text-[10px] px-1.5 py-0.5 rounded border ${tierBadgeClass(
                  providerTrustData.tier
                )}`}
              >
                {providerTrustData.tier}
              </span>
            </div>
          )}

          <button
            onClick={onOpenWalletModal}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-950 hover:bg-slate-800 border border-slate-800 text-xs font-mono text-slate-300 transition"
            title="Link or Verify Ethereum Wallet (SIWE)"
          >
            <Wallet className="w-3.5 h-3.5 text-indigo-400" />
            <span>{shortHash(user.wallet_address)}</span>
          </button>

          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800">
            <div className="text-right">
              <div className="text-xs font-semibold text-white leading-none">{user.name}</div>
              <div className="text-[10px] text-slate-400 uppercase font-mono mt-0.5">
                {user.role} • Score {user.trust_score.toFixed(1)}
              </div>
            </div>
            <span className={`text-[10px] px-2 py-0.5 rounded border font-semibold ${tierBadgeClass(user.trust_tier)}`}>
              {user.trust_tier}
            </span>
          </div>

          <button
            onClick={onLogout}
            className="p-2 rounded-lg bg-slate-950 hover:bg-rose-500/20 border border-slate-800 text-slate-400 hover:text-rose-300 transition"
            title="Sign Out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Sub-Navigation Bar */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center gap-2 overflow-x-auto border-t border-slate-800/60">
        <button
          onClick={() => onTabChange("files")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
            activeTab === "files"
              ? "border-indigo-500 text-indigo-400"
              : "border-transparent text-slate-400 hover:text-white"
          }`}
        >
          <FileText className="w-4 h-4" />
          <span>Encrypted Cloud Storage & Access Control</span>
        </button>

        <button
          onClick={() => onTabChange("trust")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
            activeTab === "trust"
              ? "border-indigo-500 text-indigo-400"
              : "border-transparent text-slate-400 hover:text-white"
          }`}
        >
          <Activity className="w-4 h-4" />
          <span>Dynamic Beta Trust Engine & Explainability</span>
        </button>

        <button
          onClick={() => onTabChange("activity")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
            activeTab === "activity"
              ? "border-indigo-500 text-indigo-400"
              : "border-transparent text-slate-400 hover:text-white"
          }`}
        >
          <Terminal className="w-4 h-4" />
          <span>On-Chain Audit Ledger ({chainEventsCount})</span>
        </button>

        <button
          onClick={() => onTabChange("admin")}
          className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition ${
            activeTab === "admin"
              ? "border-indigo-500 text-indigo-400"
              : "border-transparent text-slate-400 hover:text-white"
          }`}
        >
          <Shield className="w-4 h-4" />
          <span>Admin Monitoring, Alerts & Governance</span>
          {openAlertsCount > 0 && (
            <span className="px-1.5 py-0.2 rounded-full bg-rose-500 text-white text-[10px] font-bold">
              {openAlertsCount}
            </span>
          )}
        </button>
      </div>
    </header>
  );
};
