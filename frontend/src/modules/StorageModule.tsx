import React, { useRef } from "react";
import {
  Upload,
  Download,
  Share2,
  CheckCircle2,
  XCircle,
  ExternalLink,
} from "lucide-react";
import {
  FileItem,
  UserProfile,
  formatBytes,
  shortHash,
  tierBadgeClass,
} from "../types";

interface StorageModuleProps {
  user: UserProfile;
  myFiles: FileItem[];
  sharedWithMe: FileItem[];
  discoverableFiles: FileItem[];
  myTrustData: any;
  restrictedThreshold: number;
  uploadProgress: number | null;
  uploadStage: string;
  onFileUpload: (file: File) => Promise<void>;
  onOpenShareModal: (file: FileItem) => void;
  onRevokeShare: (fileId: number, granteeId: number, granteeEmail: string) => Promise<void>;
  onDownloadFile: (file: FileItem) => Promise<void>;
  onTamperFile: (file: FileItem) => Promise<void>;
  onRestoreFile: (file: FileItem) => Promise<void>;
  onInspectTx: (txData: any) => void;
}

export const StorageModule: React.FC<StorageModuleProps> = ({
  user,
  myFiles,
  sharedWithMe,
  discoverableFiles,
  myTrustData,
  restrictedThreshold,
  uploadProgress,
  uploadStage,
  onFileUpload,
  onOpenShareModal,
  onRevokeShare,
  onDownloadFile,
  onTamperFile,
  onRestoreFile,
  onInspectTx,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleInputChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) {
      await onFileUpload(selected);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Upload & Security Summary Card */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-slate-900/90 border border-slate-800 rounded-xl p-6 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Upload className="w-4 h-4 text-indigo-400" />
              <span>Upload Encrypted File</span>
            </h2>
            <span className="text-[10px] px-2 py-0.5 rounded border font-mono uppercase bg-indigo-500/10 text-indigo-300 border-indigo-500/30">
              Role: Data Owner
            </span>
          </div>

          <div className="mt-5">
            <input
              ref={fileInputRef}
              type="file"
              onChange={handleInputChange}
              className="hidden"
              id="encrypted-file-upload"
            />
            <label
              htmlFor="encrypted-file-upload"
              className="cursor-pointer border-2 border-dashed border-slate-700 hover:border-indigo-500 rounded-xl p-6 flex flex-col items-center justify-center text-center transition bg-slate-950/60 hover:bg-indigo-950/20"
            >
              <Upload className="w-7 h-7 text-indigo-400 mb-2" />
              <span className="text-xs font-semibold text-white">
                Click to Select a File to Encrypt & Register On-Chain
              </span>
              <span className="text-[11px] text-slate-400 mt-1">
                Max 100 MB • Automatic SHA-256 Digest & Smart Contract Registration
              </span>
            </label>

            {uploadProgress !== null && (
              <div className="mt-4 space-y-1.5">
                <div className="flex justify-between text-xs font-mono">
                  <span className="text-indigo-300">{uploadStage}</span>
                  <span className="text-white">{uploadProgress}%</span>
                </div>
                <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-indigo-500 transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right Live Trust & Access Status Card */}
        <div className="lg:col-span-5 bg-slate-900/90 border border-slate-800 rounded-xl p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                My On-Chain Trust Standing
              </span>
              <span className={`text-xs px-2.5 py-0.5 rounded-full border font-semibold ${tierBadgeClass(user.trust_tier)}`}>
                {user.trust_tier} Tier
              </span>
            </div>
            <div className="mt-3 flex items-baseline gap-3">
              <span className="text-4xl font-bold font-mono text-white">
                {user.trust_score.toFixed(1)}
              </span>
              <span className="text-xs text-slate-400">/ 100.0 Beta Reputation Score</span>
            </div>
            {myTrustData && (
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs bg-slate-950 p-3 rounded-lg border border-slate-800 font-mono">
                <div>
                  <span className="text-slate-400">Positive (a): </span>
                  <span className="text-emerald-400 font-semibold">{myTrustData.a}</span>
                </div>
                <div>
                  <span className="text-slate-400">Negative (b): </span>
                  <span className="text-rose-400 font-semibold">{myTrustData.b}</span>
                </div>
                <div className="col-span-2 text-[11px] text-slate-400 truncate">
                  Evidence Hash: {myTrustData.evidence_hash}
                </div>
              </div>
            )}
          </div>

          <div className="mt-4 pt-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
            <span>Smart Contract Min Threshold:</span>
            <span className="font-mono font-semibold text-amber-300">
              {restrictedThreshold}.0 (Below = Restricted)
            </span>
          </div>
        </div>
      </div>

      {/* My Uploaded Files Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white">My Encrypted Cloud Files ({myFiles.length})</h3>
            </div>
          </div>

        {myFiles.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-400">
            No files uploaded by {user.email} yet. Upload a file above to get started.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-slate-950/60 text-slate-400 border-b border-slate-800 uppercase text-[11px]">
                  <th className="py-3 px-4">File Name & Size</th>
                  <th className="py-3 px-4">On-Chain SHA-256 Digest</th>
                  <th className="py-3 px-4">Registration Tx</th>
                  <th className="py-3 px-4">Integrity Status</th>
                  <th className="py-3 px-4">Active Smart Contract Grants</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {myFiles.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-800/30 transition">
                    <td className="py-3.5 px-4">
                      <div className="font-semibold text-white">{f.name}</div>
                      <div className="text-[11px] text-slate-400 font-mono">
                        {formatBytes(f.size)} • ID {shortHash(f.file_id_onchain)}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px] text-slate-300">
                      <div>Cipher: {shortHash(f.sha256_hash)}</div>
                      <div className="text-slate-500">Plain: {shortHash(f.plaintext_sha256)}</div>
                    </td>
                    <td className="py-3.5 px-4 font-mono text-[11px]">
                      <button
                        onClick={() => onInspectTx(f)}
                        className="text-indigo-400 hover:underline flex items-center gap-1"
                      >
                        <span>{shortHash(f.tx_hash)}</span>
                        <ExternalLink className="w-3 h-3" />
                      </button>
                      <div className="text-slate-500">Block #{f.block_number}</div>
                    </td>
                    <td className="py-3.5 px-4">
                      {f.integrity_status === "verified" ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 text-[11px] font-semibold">
                          <CheckCircle2 className="w-3 h-3" /> VERIFIED
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-400 border border-rose-500/30 text-[11px] font-semibold">
                          <XCircle className="w-3 h-3" /> HASH MISMATCH
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex flex-wrap gap-1.5">
                        {f.shares.filter((s) => s.status === "active").length === 0 && (
                          <span className="text-slate-500 text-[11px]">Private (Owner only)</span>
                        )}
                        {f.shares
                          .filter((s) => s.status === "active")
                          .map((s) => (
                            <div
                              key={s.id}
                              className="inline-flex items-center gap-1.5 px-2 py-1 rounded bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 text-[11px]"
                            >
                              <span>{s.grantee_email}</span>
                              <button
                                onClick={() => onRevokeShare(f.id, s.grantee_id, s.grantee_email)}
                                className="text-rose-400 hover:text-rose-200 font-bold ml-1"
                                title="Revoke Smart Contract Access"
                              >
                                Revoke
                              </button>
                            </div>
                          ))}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => onOpenShareModal(f)}
                          className="px-2.5 py-1.5 rounded-lg bg-indigo-600/20 hover:bg-indigo-600 text-indigo-300 hover:text-white border border-indigo-500/40 font-semibold transition flex items-center gap-1"
                        >
                          <Share2 className="w-3.5 h-3.5" /> Share
                        </button>
                        <button
                          onClick={() => onDownloadFile(f)}
                          className="px-2.5 py-1.5 rounded-lg bg-emerald-600/20 hover:bg-emerald-600 text-emerald-300 hover:text-white border border-emerald-500/40 font-semibold transition flex items-center gap-1"
                        >
                          <Download className="w-3.5 h-3.5" /> Download
                        </button>
                        <button
                          onClick={() => onTamperFile(f)}
                          className="px-2.5 py-1.5 rounded-lg bg-amber-500/15 hover:bg-amber-500/30 text-amber-300 border border-amber-500/30 font-semibold transition"
                          title="Simulate storage fault to test hash verification"
                        >
                          Simulate Fault
                        </button>
                        {f.integrity_status === "compromised" && (
                          <button
                            onClick={() => onRestoreFile(f)}
                            className="px-2 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
                          >
                            Restore
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Files Shared With Me & Network Files */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Shared With Me */}
        <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-800">
            <h3 className="text-sm font-bold text-white">
              Files Shared With Me ({sharedWithMe.length})
            </h3>
          </div>

          {sharedWithMe.length === 0 ? (
            <div className="p-6 text-xs text-slate-400">
              No files shared with {user.email} yet.
            </div>
          ) : (
            <div className="divide-y divide-slate-800">
              {sharedWithMe.map((f) => (
                <div key={f.id} className="p-4 flex items-center justify-between gap-4">
                  <div>
                    <div className="font-semibold text-sm text-white">{f.name}</div>
                    <div className="text-xs text-slate-400">
                      Owner: <span className="text-slate-200">{f.owner_email}</span> • Status:{" "}
                      <span
                        className={
                          f.my_share_status === "active"
                            ? "text-emerald-400 font-semibold"
                            : "text-rose-400 font-semibold"
                        }
                      >
                        {f.my_share_status?.toUpperCase()}
                      </span>
                    </div>
                    <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                      Grant Tx: {shortHash(f.my_share_tx_hash)}
                    </div>
                  </div>
                  <button
                    onClick={() => onDownloadFile(f)}
                    className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5 shrink-0"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Verify & Download</span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Other Network Files */}
        <div className="bg-slate-900/90 border border-slate-800 rounded-xl overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-800">
            <h3 className="text-sm font-bold text-white">
              Other On-Chain Registered Files ({discoverableFiles.length})
            </h3>
          </div>

          {discoverableFiles.length === 0 ? (
            <div className="p-6 text-xs text-slate-400">No external files registered yet.</div>
          ) : (
            <div className="divide-y divide-slate-800">
              {discoverableFiles.map((f) => (
                <div key={f.id} className="p-4 flex items-center justify-between gap-4">
                  <div>
                    <div className="font-semibold text-sm text-white">{f.name}</div>
                    <div className="text-xs text-slate-400">
                      Owner: {f.owner_email} • SHA-256: <span className="font-mono">{shortHash(f.sha256_hash)}</span>
                    </div>
                  </div>
                  <button
                    onClick={() => onDownloadFile(f)}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-rose-600/30 border border-slate-700 hover:border-rose-500/40 text-slate-200 text-xs font-semibold shrink-0 transition"
                  >
                    Attempt Access
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
