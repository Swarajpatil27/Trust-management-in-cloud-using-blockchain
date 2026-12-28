import React, { useState, useEffect, useCallback } from "react";
import { AlertTriangle, CheckCircle2, Sparkles } from "lucide-react";
import { ethers } from "ethers";
import {
  apiRequest,
  uploadFileWithProgress,
  WS_URL,
  API_BASE_URL,
} from "./api";
import {
  UserProfile,
  FileItem,
  ActionBannerState,
  ToastState,
  shortHash,
} from "./types";
import { Header } from "./components/Header";
import {
  ShareModal,
  TxInspectorModal,
  WalletModal,
} from "./components/modals";
import {
  AuthModule,
  StorageModule,
  TrustModule,
  AuditModule,
  AdminModule,
} from "./modules";

export default function App() {
  // Authentication & Session State
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem("tc_token")
  );
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);

  // Navigation & Real-Time Status
  const [activeTab, setActiveTab] = useState<"files" | "trust" | "activity" | "admin">(
    "files"
  );
  const [wsConnected, setWsConnected] = useState(false);
  const [liveToast, setLiveToast] = useState<ToastState | null>(null);
  const [actionBanner, setActionBanner] = useState<ActionBannerState | null>(null);

  // Active Modals
  const [selectedTxModal, setSelectedTxModal] = useState<any | null>(null);
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [shareModalFile, setShareModalFile] = useState<FileItem | null>(null);

  // Core Data State
  const [systemHealth, setSystemHealth] = useState<any>(null);
  const [myFiles, setMyFiles] = useState<FileItem[]>([]);
  const [sharedWithMe, setSharedWithMe] = useState<FileItem[]>([]);
  const [discoverableFiles, setDiscoverableFiles] = useState<FileItem[]>([]);
  const [myTrustData, setMyTrustData] = useState<any>(null);
  const [providerTrustData, setProviderTrustData] = useState<any>(null);
  const [allUsers, setAllUsers] = useState<UserProfile[]>([]);
  const [chainEvents, setChainEvents] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);

  // Upload Progress & Admin Thresholds
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadStage, setUploadStage] = useState<string>("");
  const [trustedThreshold, setTrustedThreshold] = useState(70);
  const [restrictedThreshold, setRestrictedThreshold] = useState(40);
  const [blockedThreshold, setBlockedThreshold] = useState(20);
  const [auditRunning, setAuditRunning] = useState(false);

  const showToast = useCallback(
    (title: string, subtitle: string, type = "info") => {
      setLiveToast({ title, subtitle, type });
      setTimeout(() => {
        setLiveToast((prev) => (prev?.title === title ? null : prev));
      }, 5000);
    },
    []
  );

  // Fetch all dashboard data
  const refreshAllData = useCallback(
    async (activeToken?: string | null) => {
      const tk = activeToken ?? token;
      if (!tk) return;
      try {
        const [
          healthRes,
          meRes,
          filesRes,
          trustMeRes,
          trustProvRes,
          usersRes,
          eventsRes,
          alertsRes,
        ] = await Promise.all([
          apiRequest("/health", {}, tk),
          apiRequest<UserProfile>("/auth/me", {}, tk),
          apiRequest("/files", {}, tk),
          apiRequest("/trust/me", {}, tk),
          apiRequest("/trust/provider/history", {}, tk),
          apiRequest<UserProfile[]>("/auth/users", {}, tk),
          apiRequest<any[]>("/admin/events?limit=150", {}, tk),
          apiRequest<any[]>("/admin/alerts", {}, tk),
        ]);

        setSystemHealth(healthRes);
        if (healthRes.thresholds) {
          setTrustedThreshold(healthRes.thresholds.trusted_threshold);
          setRestrictedThreshold(healthRes.thresholds.restricted_threshold);
          setBlockedThreshold(healthRes.thresholds.blocked_threshold);
        }
        setUser(meRes);
        setMyFiles(filesRes.my_files || []);
        setSharedWithMe(filesRes.shared_with_me || []);
        setDiscoverableFiles(filesRes.discoverable_files || []);
        setMyTrustData(trustMeRes);
        setProviderTrustData(trustProvRes);
        setAllUsers(usersRes);
        setChainEvents(eventsRes);
        setAlerts(alertsRes);
      } catch (err: any) {
        if (err.status === 401) {
          localStorage.removeItem("tc_token");
          setToken(null);
          setUser(null);
        }
      }
    },
    [token]
  );

  useEffect(() => {
    if (token) {
      refreshAllData(token);
    }
  }, [token, refreshAllData]);


  // Real-Time WebSocket Telemetry Stream (PRD F7)
  useEffect(() => {
    if (!token || !WS_URL) return;
    let ws: WebSocket | null = null;
    let reconnectTimer: any = null;
    let isUnmounted = false;

    const connectWs = () => {
      if (isUnmounted) return;
      ws = new WebSocket(WS_URL);

      ws.onopen = () => {
        setWsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.channel === "chain_event") {
            const ev = data.event;
            const tu = data.trust_update;
            showToast(
              `On-Chain Event: ${ev.type}`,
              `${ev.entity} • Tx ${shortHash(ev.tx_hash)}${
                tu ? ` • Score → ${tu.score} (${tu.tier})` : ""
              }`,
              ev.type.includes("MISMATCH") ||
                ev.type.includes("UNAUTHORIZED") ||
                ev.type.includes("REVOKED")
                ? "danger"
                : "success"
            );
            refreshAllData();
          } else if (data.channel === "alert") {
            showToast(
              `Security Alert: ${data.alert.type}`,
              data.alert.message,
              "danger"
            );
            refreshAllData();
          }
        } catch {
          // ignore non-json messages
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        if (!isUnmounted) {
          reconnectTimer = setTimeout(connectWs, 2000);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connectWs();

    return () => {
      isUnmounted = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [token, refreshAllData, showToast]);

  // Auth Operations
  const handleLogin = async (email: string, pass: string) => {
    setAuthError(null);
    setAuthLoading(true);
    try {
      const res = await apiRequest("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password: pass }),
      });
      localStorage.setItem("tc_token", res.access_token);
      setToken(res.access_token);
      setUser(res.user);
      setActiveTab(res.user.role === "admin" ? "admin" : "files");
    } catch (err: any) {
      setAuthError(err.message || "Authentication failed");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleRegister = async (
    email: string,
    pass: string,
    name: string,
    role: string
  ): Promise<boolean> => {
    setAuthError(null);
    setAuthLoading(true);
    try {
      await apiRequest("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password: pass, name, role }),
      });
      // Do not store token or auto-authenticate. User must explicitly sign in.
      return true;
    } catch (err: any) {
      setAuthError(err.message || "Registration failed");
      return false;
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("tc_token");
    setToken(null);
    setUser(null);
  };

  // Cryptographic SIWE Wallet Linking
  const handleLinkWallet = async () => {
    if (!token) return;
    try {
      const nonceRes = await apiRequest<{ nonce: string; message: string }>(
        "/auth/nonce",
        { method: "POST" },
        token
      );
      let address = "";
      let signature = "";

      const ethWin = (window as any).ethereum;
      if (ethWin) {
        const provider = new ethers.BrowserProvider(ethWin);
        const signer = await provider.getSigner();
        address = await signer.getAddress();
        signature = await signer.signMessage(nonceRes.message);
      } else {
        const wallet = ethers.Wallet.createRandom();
        address = wallet.address;
        signature = await wallet.signMessage(nonceRes.message);
      }

      await apiRequest(
        "/auth/link-wallet",
        {
          method: "POST",
          body: JSON.stringify({
            wallet_address: address,
            message: nonceRes.message,
            signature,
          }),
        },
        token
      );
      setWalletModalOpen(false);
      setActionBanner({
        type: "success",
        text: `Cryptographically verified EIP-191 signature and linked wallet ${address}`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  // Storage Operations
  const handleFileUpload = async (file: File) => {
    if (!token) return;
    if (user?.role === "consumer") {
      setActionBanner({
        type: "error",
        text: "Role Access Denied: Only Data Owners (or Administrators) can upload and anchor files. Data Consumers are authorized for retrieval and decryption only.",
      });
      return;
    }
    setActionBanner(null);
    setUploadProgress(5);
    setUploadStage("Generating 256-bit DEK & Encrypting with AES-256-GCM...");

    try {
      const uploaded = await uploadFileWithProgress(file, token, (pct) => {
        setUploadProgress(pct);
        if (pct < 60) {
          setUploadStage("Uploading AES-256-GCM ciphertext to MinIO/S3...");
        } else {
          setUploadStage("Mining registerFile(fileId, sha256Hash, storageRefHash) on EVM...");
        }
      });

      setUploadProgress(100);
      setUploadStage("Confirmed on Blockchain!");
      setActionBanner({
        type: "success",
        text: `Encrypted & anchored '${uploaded.name}' on-chain! Tx: ${shortHash(
          uploaded.tx_hash
        )} (Block #${uploaded.block_number})`,
      });
      await refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    } finally {
      setTimeout(() => {
        setUploadProgress(null);
        setUploadStage("");
      }, 1500);
    }
  };

  const handleShareSubmit = async (
    granteeEmailOrWallet: string,
    expiryHours: number
  ) => {
    if (!shareModalFile || !token) return;
    try {
      await apiRequest(
        `/files/${shareModalFile.id}/share`,
        {
          method: "POST",
          body: JSON.stringify({
            grantee_email_or_wallet: granteeEmailOrWallet,
            expiry_hours: expiryHours,
          }),
        },
        token
      );
      setActionBanner({
        type: "success",
        text: `Smart contract grantAccess confirmed for '${shareModalFile.name}' → ${granteeEmailOrWallet}`,
      });
      setShareModalFile(null);
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleRevokeShare = async (
    fileId: number,
    granteeId: number,
    granteeEmail: string
  ) => {
    if (!token) return;
    try {
      await apiRequest(`/files/${fileId}/share/${granteeId}`, { method: "DELETE" }, token);
      setActionBanner({
        type: "warning",
        text: `Smart contract revokeAccess confirmed for ${granteeEmail}. Next request will be denied immediately.`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleDownloadFile = async (f: FileItem) => {
    if (!token) return;
    setActionBanner(null);
    try {
      const res = await fetch(`${API_BASE_URL}/files/${f.id}/download`, {
        headers: { Authorization: `Bearer ${token}` },
      });

      if (!res.ok) {
        let errMsg = `Download denied (${res.status})`;
        try {
          const errJson = await res.json();
          if (errJson.detail && typeof errJson.detail === "object") {
            errMsg = `${errJson.detail.error}: ${errJson.detail.message} (Expected: ${shortHash(
              errJson.detail.expected_sha256
            )}, Found: ${shortHash(errJson.detail.actual_sha256)})`;
          } else if (errJson.detail) {
            errMsg = errJson.detail;
          }
        } catch {
          // ignore
        }
        setActionBanner({ type: "error", text: errMsg });
        refreshAllData();
        return;
      }

      const txHash = res.headers.get("X-OnChain-Tx-Hash");
      const sha256 = res.headers.get("X-Integrity-SHA256");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = f.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);

      setActionBanner({
        type: "success",
        text: `Integrity Verified (SHA-256 ${shortHash(
          sha256
        )}) & AES-256-GCM Decrypted! Access logged on-chain: ${shortHash(txHash)}`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleTamperFile = async (f: FileItem) => {
    if (!token) return;
    try {
      const res = await apiRequest(`/demo/tamper/${f.id}`, { method: "POST" }, token);
      setActionBanner({
        type: "warning",
        text: res.message,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleRestoreFile = async (f: FileItem) => {
    if (!token) return;
    try {
      await apiRequest(`/demo/restore/${f.id}`, { method: "POST" }, token);
      setActionBanner({
        type: "success",
        text: `Restored original uncorrupted ciphertext in S3 storage for '${f.name}'.`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  // Admin Operations
  const handleRunFullAudit = async () => {
    if (!token) return;
    if (user?.role !== "admin") {
      setActionBanner({
        type: "error",
        text: "Role Access Denied: Only System Administrators can run full storage integrity audits.",
      });
      return;
    }
    setAuditRunning(true);
    try {
      const res = await apiRequest("/admin/audit-all", { method: "POST" }, token);
      setActionBanner({
        type: res.failed > 0 ? "error" : "success",
        text: `Full S3 Integrity Audit Complete: ${res.passed} Verified, ${res.failed} Tampered/Mismatch Detected! Provider Trust Score: ${res.provider_trust.current_score}/100`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    } finally {
      setAuditRunning(false);
    }
  };

  const handleSimulateAttack = async (targetEmail = "mallory@trustcloud.io") => {
    if (!token) return;
    if (user?.role !== "admin") {
      setActionBanner({
        type: "error",
        text: "Role Access Denied: Only System Administrators can trigger attack simulations.",
      });
      return;
    }
    try {
      const res = await apiRequest(
        `/demo/simulate-attack?target_user_email=${encodeURIComponent(targetEmail)}&attempts=2`,
        { method: "POST" },
        token
      );
      setActionBanner({
        type: "warning",
        text: `Attack Simulation Executed: ${res.attacker} performed ${res.attempts} unauthorized access attempts. Trust score dropped to ${res.final_score} (${res.final_tier}) — Account status: ${res.user_status.toUpperCase()}`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleSaveThresholds = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    if (user?.role !== "admin") {
      setActionBanner({
        type: "error",
        text: "Role Access Denied: Only System Administrators can configure smart contract thresholds.",
      });
      return;
    }
    try {
      const res = await apiRequest(
        "/admin/thresholds",
        {
          method: "PUT",
          body: JSON.stringify({
            trusted_threshold: Number(trustedThreshold),
            restricted_threshold: Number(restrictedThreshold),
            blocked_threshold: Number(blockedThreshold),
          }),
        },
        token
      );
      setActionBanner({
        type: "success",
        text: `Updated Smart Contract & Trust Engine thresholds! Tx: ${shortHash(res.tx_hash)}`,
      });
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleResolveAlert = async (alertId: number) => {
    if (!token) return;
    if (user?.role !== "admin") {
      setActionBanner({
        type: "error",
        text: "Role Access Denied: Only System Administrators can resolve security alerts.",
      });
      return;
    }
    try {
      await apiRequest(`/admin/alerts/${alertId}/resolve`, { method: "PATCH" }, token);
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleUpdateUserStatus = async (
    targetUserId: number,
    newStatus: string
  ) => {
    if (!token) return;
    if (user?.role !== "admin") {
      setActionBanner({
        type: "error",
        text: "Role Access Denied: Only System Administrators can modify user governance statuses.",
      });
      return;
    }
    try {
      await apiRequest(
        `/admin/users/${targetUserId}/status`,
        {
          method: "PATCH",
          body: JSON.stringify({ status: newStatus }),
        },
        token
      );
      refreshAllData();
    } catch (err: any) {
      setActionBanner({ type: "error", text: err.message });
    }
  };

  const handleDownloadCsvReport = async () => {
    if (!token) return;
    const res = await fetch(`${API_BASE_URL}/admin/report?format=csv`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "trustcloud_blockchain_audit_report.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  // If unauthenticated, render Module 0 (Auth Screen)
  if (!token || !user) {
    return (
      <AuthModule
        onLogin={handleLogin}
        onRegister={handleRegister}
        authError={authError}
        authLoading={authLoading}
      />
    );
  }

  const openAlertsCount = alerts.filter((a) => a.status === "open").length;

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col">
      {/* Real-Time WebSocket Toast Notification */}
      {liveToast && (
        <div className="fixed bottom-5 right-5 z-50 max-w-md bg-slate-900/95 border border-indigo-500/50 rounded-xl p-4 shadow-2xl backdrop-blur-md animate-bounce">
          <div className="flex items-start gap-3">
            {liveToast.type === "danger" ? (
              <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
            ) : (
              <Sparkles className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
            )}
            <div>
              <div className="text-xs font-bold uppercase tracking-wider text-indigo-300">
                {liveToast.title}
              </div>
              <div className="text-xs text-slate-300 mt-1">{liveToast.subtitle}</div>
            </div>
          </div>
        </div>
      )}

      {/* Global Navigation Header Component */}
      <Header
        user={user}
        systemHealth={systemHealth}
        providerTrustData={providerTrustData}
        wsConnected={wsConnected}
        chainEventsCount={chainEvents.length}
        openAlertsCount={openAlertsCount}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        onOpenWalletModal={() => setWalletModalOpen(true)}
        onLogout={handleLogout}
      />

      {/* Main Container */}
      <main className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 flex-1 space-y-6">
        {/* Action Feedback Banner */}
        {actionBanner && (
          <div
            className={`p-4 rounded-xl border flex items-center justify-between gap-3 text-xs ${
              actionBanner.type === "success"
                ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-300"
                : actionBanner.type === "warning"
                ? "bg-amber-500/10 border-amber-500/40 text-amber-300"
                : "bg-rose-500/10 border-rose-500/40 text-rose-300"
            }`}
          >
            <div className="flex items-center gap-2.5">
              {actionBanner.type === "success" ? (
                <CheckCircle2 className="w-4 h-4 shrink-0" />
              ) : (
                <AlertTriangle className="w-4 h-4 shrink-0" />
              )}
              <span className="font-medium">{actionBanner.text}</span>
            </div>
            <button
              onClick={() => setActionBanner(null)}
              className="text-slate-400 hover:text-white"
            >
              ✕
            </button>
          </div>
        )}

        {/* Module 1: Encrypted Cloud Storage & Access Control */}
        {activeTab === "files" && (
          <StorageModule
            user={user}
            myFiles={myFiles}
            sharedWithMe={sharedWithMe}
            discoverableFiles={discoverableFiles}
            myTrustData={myTrustData}
            restrictedThreshold={restrictedThreshold}
            uploadProgress={uploadProgress}
            uploadStage={uploadStage}
            onFileUpload={handleFileUpload}
            onOpenShareModal={(f) => setShareModalFile(f)}
            onRevokeShare={handleRevokeShare}
            onDownloadFile={handleDownloadFile}
            onTamperFile={handleTamperFile}
            onRestoreFile={handleRestoreFile}
            onInspectTx={(f) => setSelectedTxModal(f)}
          />
        )}

        {/* Module 2: Dynamic Beta Trust Engine & Explainability */}
        {activeTab === "trust" && (
          <TrustModule
            myTrustData={myTrustData}
            providerTrustData={providerTrustData}
            trustedThreshold={trustedThreshold}
            restrictedThreshold={restrictedThreshold}
          />
        )}

        {/* Module 3: Immutable On-Chain Audit Ledger */}
        {activeTab === "activity" && (
          <AuditModule
            chainEvents={chainEvents}
            onRefresh={() => refreshAllData()}
            onInspectTx={(ev) => setSelectedTxModal(ev)}
          />
        )}

        {/* Module 4: Admin Monitoring, Alerts, Audit & Attack Lab */}
        {activeTab === "admin" && (
          <AdminModule
            currentUser={user}
            allUsers={allUsers}
            alerts={alerts}
            trustedThreshold={trustedThreshold}
            restrictedThreshold={restrictedThreshold}
            blockedThreshold={blockedThreshold}
            auditRunning={auditRunning}
            setTrustedThreshold={setTrustedThreshold}
            setRestrictedThreshold={setRestrictedThreshold}
            setBlockedThreshold={setBlockedThreshold}
            onRunFullAudit={handleRunFullAudit}
            onSimulateAttack={handleSimulateAttack}
            onDownloadCsvReport={handleDownloadCsvReport}
            onSaveThresholds={handleSaveThresholds}
            onResolveAlert={handleResolveAlert}
            onUpdateUserStatus={handleUpdateUserStatus}
          />
        )}
      </main>

      {/* Share File Modal */}
      {shareModalFile && (
        <ShareModal
          file={shareModalFile}
          currentUser={user}
          allUsers={allUsers}
          onClose={() => setShareModalFile(null)}
          onShare={handleShareSubmit}
        />
      )}

      {/* On-Chain Transaction Inspector Modal */}
      {selectedTxModal && (
        <TxInspectorModal
          txData={selectedTxModal}
          contractAddress={systemHealth?.contract_address}
          onClose={() => setSelectedTxModal(null)}
        />
      )}

      {/* SIWE Wallet Linking Modal */}
      {walletModalOpen && (
        <WalletModal
          user={user}
          onClose={() => setWalletModalOpen(false)}
          onLinkWallet={handleLinkWallet}
        />
      )}
    </div>
  );
}
