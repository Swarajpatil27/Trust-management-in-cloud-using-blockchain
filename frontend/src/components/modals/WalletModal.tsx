import React, { useState } from "react";
import { Wallet } from "lucide-react";
import { UserProfile } from "../../types";

interface WalletModalProps {
  user: UserProfile;
  onClose: () => void;
  onLinkWallet: () => Promise<void>;
}

export const WalletModal: React.FC<WalletModalProps> = ({
  user,
  onClose,
  onLinkWallet,
}) => {
  const [signing, setSigning] = useState(false);

  const handleSign = async () => {
    setSigning(true);
    try {
      await onLinkWallet();
    } finally {
      setSigning(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <Wallet className="w-4 h-4 text-indigo-400" />
            <span>Cryptographic Wallet Linking (SIWE)</span>
          </h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            ✕
          </button>
        </div>
        <p className="text-xs text-slate-400">
          Current Linked Wallet:{" "}
          <span className="font-mono text-white break-all">
            {user.wallet_address || "None"}
          </span>
        </p>
        <p className="text-xs text-slate-400">
          Signs a cryptographic EIP-191 verification challenge using your Ethereum wallet to anchor your identity on-chain.
        </p>
        <div className="flex justify-end gap-2">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg bg-slate-800 text-xs text-slate-300"
          >
            Close
          </button>
          <button
            onClick={handleSign}
            disabled={signing}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs text-white font-semibold"
          >
            {signing ? "Verifying..." : "Sign Nonce & Link Wallet"}
          </button>
        </div>
      </div>
    </div>
  );
};
