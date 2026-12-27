export interface UserProfile {
  id: number;
  email: string;
  name: string;
  role: "owner" | "consumer" | "admin";
  wallet_address?: string;
  status: string;
  trust_score: number;
  trust_tier: "Trusted" | "Neutral" | "Restricted" | "Blocked";
  created_at: string;
}

export interface ShareGrant {
  id: number;
  grantee_id: number;
  grantee_email: string;
  grantee_name: string;
  grantee_wallet: string;
  expiry: number;
  tx_hash: string;
  status: string;
  created_at: string;
}

export interface FileItem {
  id: number;
  owner_id: number;
  owner_email: string;
  owner_wallet: string;
  file_id_onchain: string;
  name: string;
  size: number;
  mime: string;
  storage_key: string;
  plaintext_sha256: string;
  sha256_hash: string;
  storage_ref_hash: string;
  tx_hash: string;
  block_number: number;
  integrity_status: "verified" | "compromised";
  last_verified_at?: string;
  created_at: string;
  shares: ShareGrant[];
  my_share_status?: string;
  my_share_expiry?: number;
  my_share_tx_hash?: string;
}

export interface DemoAccount {
  label: string;
  email: string;
  role: string;
  badge: string;
}

export interface ActionBannerState {
  type: "success" | "error" | "warning";
  text: string;
}

export interface ToastState {
  title: string;
  subtitle: string;
  type: string;
}

export function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
}

export function shortHash(hash?: string | null): string {
  if (!hash) return "N/A";
  if (hash.length <= 16) return hash;
  return `${hash.slice(0, 10)}...${hash.slice(-6)}`;
}

export function tierBadgeClass(tier: string): string {
  switch (tier) {
    case "Trusted":
      return "bg-emerald-500/15 text-emerald-400 border-emerald-500/40";
    case "Neutral":
      return "bg-sky-500/15 text-sky-400 border-sky-500/40";
    case "Restricted":
      return "bg-amber-500/15 text-amber-400 border-amber-500/40";
    case "Blocked":
      return "bg-rose-500/15 text-rose-400 border-rose-500/40";
    default:
      return "bg-slate-500/15 text-slate-300 border-slate-500/40";
  }
}
