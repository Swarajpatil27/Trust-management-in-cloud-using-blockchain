import React from "react";
import { Activity, CheckCircle2 } from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import { shortHash, tierBadgeClass } from "../types";

interface TrustModuleProps {
  myTrustData: any;
  providerTrustData: any;
  trustedThreshold: number;
  restrictedThreshold: number;
}

export const TrustModule: React.FC<TrustModuleProps> = ({
  myTrustData,
  providerTrustData,
  trustedThreshold,
  restrictedThreshold,
}) => {
  if (!myTrustData || !providerTrustData) return null;

  return (
    <div className="space-y-6">
      {/* Formula & On-Chain Verification Banner */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Activity className="w-4 h-4 text-indigo-400" />
              <span>Dynamic Beta Reputation Trust Engine</span>
            </h2>
          </div>
          <div className="px-3.5 py-2 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" />
            <span>
              Independent Recomputation Match:{" "}
              <strong>
                {myTrustData.recomputed_verification?.verified_match ? "100% VERIFIED" : "MISMATCH"}
              </strong>
            </span>
          </div>
        </div>

        {/* Dual Charts: User Trust History vs Provider Trust History */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
          {/* User Score Chart */}
          <div className="bg-slate-950/80 border border-slate-800 rounded-xl p-4">
            <div className="flex items-center justify-between mb-3">
              <div>
                <div className="text-xs font-bold text-white">
                  User Trust Score Trend ({myTrustData.entity_label})
                </div>
                <div className="text-[11px] text-slate-400 font-mono">
                  a = {myTrustData.a} | b = {myTrustData.b} | Score = {myTrustData.current_score}
                </div>
              </div>
              <span className={`text-xs px-2 py-0.5 rounded border font-semibold ${tierBadgeClass(myTrustData.tier)}`}>
                {myTrustData.tier}
              </span>
            </div>

            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={myTrustData.history.map((h: any, idx: number) => ({
                    step: `#${idx + 1}`,
                    score: h.score,
                  }))}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="step" stroke="#64748b" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      fontSize: "12px",
                    }}
                  />
                  <ReferenceLine y={trustedThreshold} stroke="#10b981" strokeDasharray="3 3" />
                  <ReferenceLine y={restrictedThreshold} stroke="#f59e0b" strokeDasharray="3 3" />
                  <Area
                    type="monotone"
                    dataKey="score"
                    stroke="#6366f1"
                    fill="#6366f1"
                    fillOpacity={0.2}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Provider Score Chart */}
          <div className="bg-slate-950/80 border border-slate-800 rounded-xl p-4">
            <div className="flex items-center justify-between mb-3">
              <div>
                <div className="text-xs font-bold text-white">
                  Cloud Storage Provider Trust Trend (MinIO / S3)
                </div>
                <div className="text-[11px] text-slate-400 font-mono">
                  a = {providerTrustData.a} | b = {providerTrustData.b} | Score ={" "}
                  {providerTrustData.current_score}
                </div>
              </div>
              <span
                className={`text-xs px-2 py-0.5 rounded border font-semibold ${tierBadgeClass(
                  providerTrustData.tier
                )}`}
              >
                {providerTrustData.tier}
              </span>
            </div>

            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={providerTrustData.history.map((h: any, idx: number) => ({
                    step: `#${idx + 1}`,
                    score: h.score,
                  }))}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="step" stroke="#64748b" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      fontSize: "12px",
                    }}
                  />
                  <ReferenceLine y={trustedThreshold} stroke="#10b981" strokeDasharray="3 3" />
                  <ReferenceLine y={restrictedThreshold} stroke="#f59e0b" strokeDasharray="3 3" />
                  <Area
                    type="monotone"
                    dataKey="score"
                    stroke="#10b981"
                    fill="#10b981"
                    fillOpacity={0.2}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>

      {/* Evidence Breakdown Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-white">
              Verifiable Evidence Chain for {myTrustData.entity_label}
            </h3>
            <p className="text-xs text-slate-400 font-mono">
              On-Chain Evidence Hash: {myTrustData.evidence_hash} • Anchor Tx:{" "}
              {shortHash(myTrustData.anchor_tx_hash)}
            </p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-950/60 text-slate-400 border-b border-slate-800 uppercase text-[11px]">
                <th className="py-3 px-4">Event ID</th>
                <th className="py-3 px-4">Evidence Type</th>
                <th className="py-3 px-4">Beta Parameter</th>
                <th className="py-3 px-4">Base Weight</th>
                <th className="py-3 px-4">Time Decay Factor</th>
                <th className="py-3 px-4">Net Effect</th>
                <th className="py-3 px-4">On-Chain Tx</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {myTrustData.evidence_items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="p-6 text-center text-slate-400">
                    No evidence events recorded yet; using prior a = 1.0, b = 1.0 (Score = 50.0).
                  </td>
                </tr>
              ) : (
                myTrustData.evidence_items.map((item: any) => (
                  <tr key={item.id} className="hover:bg-slate-800/30">
                    <td className="py-3 px-4 font-mono">#{item.id}</td>
                    <td className="py-3 px-4 font-semibold text-white">{item.type}</td>
                    <td className="py-3 px-4 font-mono">
                      {item.param === "a" ? (
                        <span className="text-emerald-400">Positive (a)</span>
                      ) : (
                        <span className="text-rose-400">Negative (b)</span>
                      )}
                    </td>
                    <td className="py-3 px-4 font-mono">{item.base_weight}</td>
                    <td className="py-3 px-4 font-mono">{item.decay}</td>
                    <td className="py-3 px-4 font-mono font-bold">
                      {item.param === "a" ? `+${item.delta} to a` : `+${item.delta} to b`}
                    </td>
                    <td className="py-3 px-4 font-mono text-indigo-400">
                      {shortHash(item.tx_hash)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
