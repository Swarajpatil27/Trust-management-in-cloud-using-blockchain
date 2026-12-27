import React from "react";
import { Terminal } from "lucide-react";

interface TxInspectorModalProps {
  txData: any;
  contractAddress?: string;
  onClose: () => void;
}

export const TxInspectorModal: React.FC<TxInspectorModalProps> = ({
  txData,
  contractAddress,
  onClose,
}) => {
  return (
    <div className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-xl w-full p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <Terminal className="w-4 h-4 text-emerald-400" />
            <span>EVM Blockchain Transaction & Proof Inspector</span>
          </h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            ✕
          </button>
        </div>
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-4 font-mono text-xs space-y-2 overflow-x-auto">
          <div>
            <span className="text-slate-500">Transaction Hash: </span>
            <span className="text-emerald-400 break-all">{txData.tx_hash}</span>
          </div>
          <div>
            <span className="text-slate-500">Block Number: </span>
            <span className="text-white">#{txData.block_number} (Confirmed)</span>
          </div>
          <div>
            <span className="text-slate-500">Contract Address: </span>
            <span className="text-indigo-300">
              {contractAddress || "0x5FbDB2315678afecb367f032d93F642f64180aa3"}
            </span>
          </div>
          {txData.sha256_hash && (
            <div>
              <span className="text-slate-500">Anchored Ciphertext SHA-256: </span>
              <span className="text-amber-300 break-all">{txData.sha256_hash}</span>
            </div>
          )}
          <div className="pt-2 border-t border-slate-800">
            <div className="text-slate-500 mb-1">Event / Record Payload:</div>
            <pre className="text-[11px] text-slate-300 whitespace-pre-wrap">
              {JSON.stringify(txData, null, 2)}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
};
