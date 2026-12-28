const rawApiBase = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

export const API_BASE_URL =
  rawApiBase || (import.meta.env.DEV ? "http://localhost:8000" : "");

function deriveWsUrl(apiBase: string): string {
  const explicitWs = (import.meta.env.VITE_WS_URL || "").trim().replace(/\/+$/, "");
  if (explicitWs) return explicitWs;
  if (apiBase) {
    if (apiBase.startsWith("https://")) {
      return apiBase.replace(/^https:\/\//, "wss://") + "/ws";
    }
    if (apiBase.startsWith("http://")) {
      return apiBase.replace(/^http:\/\//, "ws://") + "/ws";
    }
  }
  return import.meta.env.DEV ? "ws://localhost:8000/ws" : "";
}

export const WS_URL = deriveWsUrl(API_BASE_URL);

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

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let errDetail: any = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      errDetail = data.detail || data;
    } catch {
      errDetail = await res.text();
    }
    const err: any = new Error(
      typeof errDetail === "string"
        ? errDetail
        : errDetail.message || JSON.stringify(errDetail)
    );
    err.status = res.status;
    err.detail = errDetail;
    throw err;
  }

  return res.json();
}

export function uploadFileWithProgress(
  file: File,
  token: string,
  onProgress: (percent: number) => void
): Promise<FileItem> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/files`);
    xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable) {
        const pct = Math.round((ev.loaded / ev.total) * 100);
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText));
        } catch (e) {
          reject(e);
        }
      } else {
        try {
          const parsed = JSON.parse(xhr.responseText);
          reject(new Error(parsed.detail || `Upload failed (${xhr.status})`));
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`));
        }
      }
    };

    xhr.onerror = () => reject(new Error("Network error during encrypted upload"));

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}
