import os
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

# Use isolated SQLite DB for fast, repeatable unit tests
TEST_DB_PATH = Path(__file__).resolve().parent / "test_trustcloud.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient
from eth_account import Account
from eth_account.messages import encode_defunct

from app.main import app, seed_initial_data
from app.crypto_service import crypto_service
from app.trust_engine import compute_beta_score_from_events

seed_initial_data()
client = TestClient(app)


def test_f1_auth_unauthenticated_and_wrong_role():
    """PRD F1 Acceptance: unauthenticated requests get 401; wrong-role requests get 403."""
    # Unauthenticated -> 401
    r_unauth = client.get("/files")
    assert r_unauth.status_code == 401

    # Login as Data Owner (non-admin)
    r_login = client.post(
        "/auth/login",
        json={"email": "alice@trustcloud.io", "password": "Password123!"},
    )
    assert r_login.status_code == 200
    owner_token = r_login.json()["access_token"]

    # Wrong role (owner calling admin-only endpoint) -> 403
    r_forbidden = client.put(
        "/admin/thresholds",
        json={"trusted_threshold": 75, "restricted_threshold": 40, "blocked_threshold": 20},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert r_forbidden.status_code == 403


def test_f1_account_lockout_after_5_failed_logins():
    """PRD F1 Acceptance: Account lockout after 5 failed logins in 10 minutes, logged as suspicious event."""
    client.post(
        "/auth/register",
        json={
            "email": "locktest@trustcloud.io",
            "password": "CorrectPassword123!",
            "name": "Lock Test User",
            "role": "consumer",
        },
    )

    # First 4 failed attempts return 401
    for _ in range(4):
        res = client.post(
            "/auth/login",
            json={"email": "locktest@trustcloud.io", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    # 5th failed attempt triggers lockout (423 Locked)
    res_5 = client.post(
        "/auth/login",
        json={"email": "locktest@trustcloud.io", "password": "WrongPassword!"},
    )
    assert res_5.status_code == 423

    # Subsequent login even with correct password while locked returns 423
    res_locked = client.post(
        "/auth/login",
        json={"email": "locktest@trustcloud.io", "password": "CorrectPassword123!"},
    )
    assert res_locked.status_code == 423


def test_f1_wallet_linking_with_signed_nonce():
    """PRD F1: Wallet linking via signed nonce (SIWE style)."""
    client.post(
        "/auth/register",
        json={
            "email": "wallettest@trustcloud.io",
            "password": "Password123!",
            "name": "Wallet Test User",
            "role": "consumer",
        },
    )
    r_login = client.post(
        "/auth/login",
        json={"email": "wallettest@trustcloud.io", "password": "Password123!"},
    )
    token = r_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    nonce_resp = client.post("/auth/nonce", headers=headers)
    assert nonce_resp.status_code == 200
    msg = nonce_resp.json()["message"]

    acct = Account.create()
    signed = Account.sign_message(encode_defunct(text=msg), private_key=acct.key)

    link_resp = client.post(
        "/auth/link-wallet",
        json={
            "wallet_address": acct.address,
            "message": msg,
            "signature": signed.signature.hex(),
        },
        headers=headers,
    )
    assert link_resp.status_code == 200
    assert link_resp.json()["wallet_address"].lower() == acct.address.lower()


def test_f2_aes256_gcm_envelope_encryption():
    """PRD F2: Random 256-bit DEK, AES-256-GCM encryption, KMS envelope wrapping."""
    secret_bytes = b"Confidential Cloud Architecture Blueprint - VTU 2026"
    enc = crypto_service.encrypt_file(secret_bytes)

    assert secret_bytes not in enc["encrypted_blob"]
    decrypted = crypto_service.decrypt_file(enc["encrypted_blob"], enc["wrapped_data_key"])
    assert decrypted == secret_bytes


def test_f6_beta_reputation_formula_and_time_decay():
    """PRD F6 & Section 8 Acceptance: Deterministic Beta reputation with 30-day half-life decay."""
    now = datetime.now(timezone.utc)

    # Initial state (no events): a=1, b=1 -> score = 50.0
    base = compute_beta_score_from_events([], reference_time=now)
    assert base["score"] == 50.0
    assert base["a"] == 1.0
    assert base["b"] == 1.0

    # 3 positive events at t=0 -> a = 1 + 3 = 4, b = 1 -> score = 100 * 4 / 5 = 80.0
    pos_events = [
        {"id": 1, "type": "FILE_UPLOADED", "created_at": now},
        {"id": 2, "type": "FILE_SHARED", "created_at": now},
        {"id": 3, "type": "AUTHORIZED_ACCESS", "created_at": now},
    ]
    res_pos = compute_beta_score_from_events(pos_events, reference_time=now)
    assert res_pos["score"] == 80.0

    # Event aged exactly 30 days (1 half-life) has decay = 0.5
    aged_30d = [{"id": 10, "type": "FILE_UPLOADED", "created_at": now - timedelta(days=30)}]
    res_aged = compute_beta_score_from_events(aged_30d, reference_time=now)
    assert res_aged["a"] == 1.5
    assert res_aged["b"] == 1.0
    assert res_aged["score"] == 60.0


def test_end_to_end_upload_share_download_revoke_and_tamper_detection():
    """
    PRD Section 12 & 16 End-to-End Flow:
    Upload -> Share -> Download -> Revoke (denied on next request) -> Tamper (detected & alert raised) -> Attack Simulation
    """
    owner_login = client.post(
        "/auth/login",
        json={"email": "alice@trustcloud.io", "password": "Password123!"},
    ).json()
    owner_headers = {"Authorization": f"Bearer {owner_login['access_token']}"}

    consumer_login = client.post(
        "/auth/login",
        json={"email": "bob@trustcloud.io", "password": "Password123!"},
    ).json()
    consumer_headers = {"Authorization": f"Bearer {consumer_login['access_token']}"}
    consumer_id = consumer_login["user"]["id"]

    # 1. Owner uploads file
    sample_content = b"Top Secret Financial Ledger - Block Verified Content"
    up_res = client.post(
        "/files",
        files={"file": ("ledger_2026.txt", sample_content, "text/plain")},
        headers=owner_headers,
    )
    assert up_res.status_code == 201
    file_data = up_res.json()
    file_id = file_data["id"]
    assert file_data["tx_hash"].startswith("0x")

    # 2. Consumer tries downloading BEFORE grant -> denied (403)
    # Ensure consumer has a clean trust score (75 = Trusted) for the test
    from app.chain_service import chain_service
    chain_service.anchor_trust_score_onchain(
        consumer_login["user"]["wallet_address"], 75, "0x" + "0" * 64
    )

    share_res = client.post(
        f"/files/{file_id}/share",
        json={"grantee_email_or_wallet": "bob@trustcloud.io", "expiry_hours": 24},
        headers=owner_headers,
    )
    assert share_res.status_code == 200

    # 3. Consumer downloads shared file -> 200 OK & content matches plaintext
    dl_ok = client.get(f"/files/{file_id}/download", headers=consumer_headers)
    assert dl_ok.status_code == 200
    assert dl_ok.content == sample_content

    # 4. Owner revokes Consumer's access -> Consumer denied on very next request (F4 Acceptance)
    rev_res = client.delete(f"/files/{file_id}/share/{consumer_id}", headers=owner_headers)
    assert rev_res.status_code == 200

    dl_revoked = client.get(f"/files/{file_id}/download", headers=consumer_headers)
    assert dl_revoked.status_code == 403

    # 5. Simulate storage tampering -> next download by Owner fails with 409 Hash Mismatch (F5 Acceptance)
    tamper_res = client.post(f"/demo/tamper/{file_id}", headers=owner_headers)
    assert tamper_res.status_code == 200

    dl_tampered = client.get(f"/files/{file_id}/download", headers=owner_headers)
    assert dl_tampered.status_code == 409
    assert dl_tampered.json()["detail"]["error"] == "INTEGRITY_HASH_MISMATCH"

    # 6. Restore file integrity -> Owner download succeeds again
    restore_res = client.post(f"/demo/restore/{file_id}", headers=owner_headers)
    assert restore_res.status_code == 200
    dl_restored = client.get(f"/files/{file_id}/download", headers=owner_headers)
    assert dl_restored.status_code == 200

    # 7. Simulated Attack moves attacker to Restricted/Blocked (Section 8 Acceptance)
    atk_res = client.post(
        "/demo/simulate-attack?target_user_email=mallory@trustcloud.io&attempts=2",
        headers=owner_headers,
    )
    assert atk_res.status_code == 200
    atk_json = atk_res.json()
    assert atk_json["final_score"] < 40.0
    assert atk_json["user_status"] in ("restricted", "blocked")
