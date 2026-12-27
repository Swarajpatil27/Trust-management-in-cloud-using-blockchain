# Trust Management in Cloud Using Blockchain

**VTU / AITM Belagavi (2025–26) — Full-Stack Web Application**

Encrypted cloud storage where every upload, access grant, revocation, download, and SHA-256 integrity verification is recorded on an Ethereum-compatible (EVM) blockchain, and a deterministic Beta Reputation Trust Engine computes live, explainable trust scores from verifiable evidence.

---

## Architecture & Tech Stack

| Layer | Technology | Role |
|---|---|---|
| **Frontend** | React 18, Vite, TypeScript, Tailwind CSS, Recharts, ethers.js | Real-time User & Admin SOC Dashboards, SIWE Wallet Linking, Trust Charts |
| **Backend** | Python FastAPI (REST + WebSockets), SQLAlchemy, Pydantic | Envelope Encryption, Chain Relayer/Listener, Trust Engine, Integrity Verifier |
| **Blockchain** | Solidity 0.8.24, Hardhat EVM Node, OpenZeppelin v5 | `TrustCloudRegistry.sol` (`UserRegistry`, `FileRegistry`, `AccessControlManager`, `TrustRegistry`) |
| **Database & Pub/Sub** | PostgreSQL 16 + Redis 7 (Docker Compose) | Off-chain index of on-chain events, user profiles, alerts, and sub-second WebSocket pub/sub |
| **Object Storage & Crypto** | S3 / MinIO + AES-256-GCM + KMS Envelope Encryption + Argon2id | Stores only encrypted ciphertext blobs with wrapped 256-bit per-file data keys |

---

## Quick Start

### 1. Start Infrastructure & Application Services
Run the included PowerShell startup script from the repository root:
```powershell
.\start-all.ps1
```
Or start each component manually:
```powershell
# 1. Start PostgreSQL & Redis in Docker
docker compose up -d postgres redis

# 2. Start Local Hardhat EVM Node & Deploy Smart Contracts
cd contracts
npx hardhat node
# (In a new terminal)
npx hardhat run scripts/deploy.js --network localhost

# 3. Start FastAPI Backend (http://localhost:8000)
cd ../backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 4. Start React Frontend (http://localhost:5173)
cd ../frontend
npm run dev
```

---

## Default Demo Accounts (One-Click Switch in UI)

| Persona | Email | Password | Role |
|---|---|---|---|
| **Data Owner** | `alice@trustcloud.io` | `Password123!` | `owner` (Upload, Share, Revoke, Tamper Demo) |
| **Data Consumer** | `bob@trustcloud.io` | `Password123!` | `consumer` (Download Shared Files, Verify SHA-256) |
| **External / Attacker** | `mallory@trustcloud.io` | `Password123!` | `consumer` (Used in Attack Simulation) |
| **System Admin** | `admin@trustcloud.io` | `Password123!` | `admin` (Alerts, Full S3 Audit, Thresholds, CSV/PDF Report) |

---

## Running Automated Tests & Evaluation Suite

```powershell
# 1. Smart Contract Unit Tests (16 tests)
cd contracts
npx hardhat test

# 2. Backend Pytest Suite (Auth 401/403/Lockout, AES-256-GCM, Trust Engine, E2E Flow)
cd ../backend
python -m pytest tests/test_backend.py -v

# 3. Experimental Evaluation & Benchmark Suite
python evaluate_system.py
```

See [CONTEXT.md](file:///f:/Trust%20management%20in%20cloud%20using%20blockchain/CONTEXT.md) for architectural decisions and [EVALUATION.md](file:///f:/Trust%20management%20in%20cloud%20using%20blockchain/EVALUATION.md) for full experimental results.
