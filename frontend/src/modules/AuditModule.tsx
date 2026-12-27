import React from "react";
import { RefreshCw, ExternalLink } from "lucide-react";
import { shortHash } from "../types";

interface AuditModuleProps {
  chainEvents: any[];
  onRefresh: () => void;
  onInspectTx: (eventData: any) => void;
}

export const AuditModule: React.FC<AuditModuleProps> = ({
  chainEvents,
  onRefresh,
  onInspectTx,
}) => {
  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
      <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-bold text-white">
            Immutable On-Chain Event Ledger ({chainEvents.length} Events)
          </h2>
        </div>
        <button
          onClick={onRefresh}
          className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium flex items-center gap-1.5"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="bg-slate-950/60 text-slate-400 border-b border-slate-800 uppercase text-[11px]">
              <th className="py-3 px-4">ID</th>
              <th className="py-3 px-4">Event Type</th>
              <th className="py-3 px-4">Entity</th>
              <th className="py-3 px-4">Block #</th>
              <th className="py-3 px-4">Transaction Hash</th>
              <th className="py-3 px-4">Details</th>
              <th className="py-3 px-4">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {chainEvents.map((ev) => (
              <tr key={ev.id} className="hover:bg-slate-800/30">
                <td className="py-3 px-4 font-mono text-slate-400">#{ev.id}</td>
                <td className="py-3 px-4">
                  <span
                    className={`px-2 py-0.5 rounded font-mono text-[11px] font-semibold ${
                      ev.type.includes("MISMATCH") ||
                      ev.type.includes("UNAUTHORIZED") ||
                      ev.type.includes("REVOKED") ||
                      ev.type.includes("FAILED")
                        ? "bg-rose-500/15 text-rose-400 border border-rose-500/30"
                        : "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30"
                    }`}
                  >
                    {ev.type}
                  </span>
                </td>
                <td className="py-3 px-4 font-medium text-white">{ev.entity}</td>
                <td className="py-3 px-4 font-mono text-slate-300">#{ev.block_number}</td>
                <td className="py-3 px-4 font-mono">
                  <button
                    onClick={() => onInspectTx(ev)}
                    className="text-indigo-400 hover:underline flex items-center gap-1"
                  >
                    <span>{shortHash(ev.tx_hash)}</span>
                    <ExternalLink className="w-3 h-3" />
                  </button>
                </td>
                <td className="py-3 px-4 font-mono text-[11px] text-slate-400 max-w-xs truncate">
                  {JSON.stringify(ev.payload)}
                </td>
                <td className="py-3 px-4 text-slate-400">
                  {new Date(ev.created_at).toLocaleTimeString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
