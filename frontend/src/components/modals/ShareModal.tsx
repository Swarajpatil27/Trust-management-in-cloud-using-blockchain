import React, { useState } from "react";
import { Share2 } from "lucide-react";
import { FileItem, UserProfile } from "../../types";

interface ShareModalProps {
  file: FileItem;
  currentUser: UserProfile;
  allUsers: UserProfile[];
  onClose: () => void;
  onShare: (granteeEmailOrWallet: string, expiryHours: number) => Promise<void>;
}

export const ShareModal: React.FC<ShareModalProps> = ({
  file,
  currentUser,
  allUsers,
  onClose,
  onShare,
}) => {
  const eligibleUsers = allUsers.filter((u) => u.id !== currentUser.id);
  const [grantee, setGrantee] = useState<string>(
    eligibleUsers[0]?.email || ""
  );
  const [expiryHours, setExpiryHours] = useState<number>(24);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await onShare(grantee, Number(expiryHours));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <Share2 className="w-4 h-4 text-indigo-400" />
            <span>Grant Smart Contract Access</span>
          </h3>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white"
          >
            ✕
          </button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          <div>
            <label className="block text-slate-300 mb-1 font-medium">
              Select Recipient User
            </label>
            <select
              value={grantee}
              onChange={(e) => setGrantee(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white"
            >
              {eligibleUsers.map((u) => (
                <option key={u.id} value={u.email}>
                  {u.name} ({u.email}) — Score: {u.trust_score.toFixed(1)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-slate-300 mb-1 font-medium">
              Access Expiry Duration (Hours, 0 = Never Expires)
            </label>
            <input
              type="number"
              min={0}
              value={expiryHours}
              onChange={(e) => setExpiryHours(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-white font-mono"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
            >
              {loading ? "Broadcasting..." : "Sign & Broadcast grantAccess()"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
