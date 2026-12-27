# CONTEXT.md — Trust Management in Cloud Using Blockchain

## Project Overview
- **Title:** Trust Management in Cloud Using Blockchain
- **Institution Context:** VTU, AITM Belagavi (2025–26)
- **Architecture:** Hybrid decentralized-verifiable cloud storage system:
  - **Frontend:** React + Vite + TypeScript + Tailwind CSS + Recharts + ethers.js
  - **Backend:** Python FastAPI (REST + WebSockets) + SQLAlchemy + PostgreSQL + Redis Pub/Sub
  - **Object Storage:** MinIO (S3-compatible) storing only AES-256-GCM encrypted objects with envelope-encrypted data keys
  - **Blockchain:** Ethereum-compatible EVM (Hardhat node locally / Sepolia-ready) running Solidity smart contracts (`TrustCloudRegistry.sol`) with OpenZeppelin `AccessControl`

## Architectural Decisions Recorded
1. **Chain Family:** Ethereum Virtual Machine (EVM) with Solidity 0.8.24 and OpenZeppelin v5 contracts.
2. **Database:** PostgreSQL 16 (via Docker Compose) as the off-chain index/cache of on-chain events, user profiles, and trust score history.
3. **Object Storage:** MinIO S3-compatible storage in Docker (`trustcloud-bucket`). Files are encrypted using AES-256-GCM with a unique per-file 256-bit Data Encryption Key (DEK), wrapped via AES-256-GCM envelope encryption using the KMS Master Key.
4. **Trust Model:** Beta reputation system with exponential time decay:
   - Initial prior: $a = 1.0, b = 1.0 \implies \text{Score} = 50.0$
   - Time decay factor: $0.5^{\text{age\_days} / 30}$ (30-day half-life)
   - Score formula: $\text{Score} = \text{round}\left(100 \times \frac{a}{a + b}\right)$
   - Anchored on-chain via `updateTrustScore(entity, score, evidenceHash)` where `evidenceHash = keccak256/sha256(canonical_event_ids)`.
5. **Interactive Demo & Evaluation Capabilities:** Built-in endpoints and dashboard controls to simulate storage bit-rot/tampering in MinIO S3 and repeated unauthorized access attacks, enabling live demonstration of smart contract enforcement, hash mismatch detection, alert generation, and dynamic trust score degradation.
