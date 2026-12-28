import json
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from ..config import settings
from ..database import Base, engine, SessionLocal
from ..models import (
    User,
    FileRecord,
    ShareRecord,
    ChainEvent,
    TrustScore,
    Alert,
    SystemSetting,
)
from ..schemas import UserOut
from ..auth import hash_password
from ..chain_service import chain_service, HARDHAT_ACCOUNTS
from ..trust_engine import (
    compute_beta_score_from_events,
    get_trust_thresholds,
    classify_trust_tier,
)
from ..realtime import realtime_manager


def get_user_current_score(db: Session, user: User) -> float:
    latest = (
        db.query(TrustScore)
        .filter(TrustScore.entity_type == "user", TrustScore.entity_id == str(user.id))
        .order_by(TrustScore.id.desc())
        .first()
    )
    return latest.score if latest else 50.0


def build_user_out(db: Session, user: User) -> UserOut:
    score = get_user_current_score(db, user)
    thresholds = get_trust_thresholds(db)
    tier = classify_trust_tier(score, thresholds)
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        wallet_address=user.wallet_address,
        status=user.status,
        trust_score=score,
        trust_tier=tier,
        created_at=user.created_at,
    )


def create_security_alert(
    db: Session,
    alert_type: str,
    severity: str,
    entity: str,
    message: str,
    tx_hash: Optional[str] = None,
) -> Alert:
    alert = Alert(
        type=alert_type,
        severity=severity,
        entity=entity,
        message=message,
        tx_hash=tx_hash,
        status="open",
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)

    realtime_manager.publish_sync(
        {
            "channel": "alert",
            "alert": {
                "id": alert.id,
                "type": alert.type,
                "severity": alert.severity,
                "entity": alert.entity,
                "message": alert.message,
                "tx_hash": alert.tx_hash,
                "status": alert.status,
                "created_at": alert.created_at.isoformat(),
            },
        }
    )
    return alert


def record_event_and_recompute_trust(
    db: Session,
    event_type: str,
    entity_type: str,
    entity_identifier: str,
    user: Optional[User] = None,
    file_id: Optional[int] = None,
    tx_hash: Optional[str] = None,
    block_number: int = 0,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    1. Records an event in the `events` table (mirroring on-chain evidence).
    2. Recomputes the entity's Beta reputation trust score from all historical events.
    3. Anchors the new trust score and `evidenceHash` on-chain via `updateTrustScore`.
    4. Updates user status if score crosses Restricted (<40) or Blocked (<20) thresholds.
    5. Pushes real-time event and trust score change over Redis Pub/Sub & WebSockets.
    """
    ev = ChainEvent(
        type=event_type,
        entity=entity_identifier,
        entity_type=entity_type,
        user_id=user.id if user else None,
        file_id=file_id,
        tx_hash=tx_hash,
        block_number=block_number,
        payload_json=json.dumps(payload or {}),
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)

    if entity_type == "user" and user:
        history_rows = (
            db.query(ChainEvent)
            .filter(ChainEvent.entity_type == "user", ChainEvent.user_id == user.id)
            .order_by(ChainEvent.id.asc())
            .all()
        )
        entity_id_str = str(user.id)
        wallet_addr = user.wallet_address
    else:
        history_rows = (
            db.query(ChainEvent)
            .filter(ChainEvent.entity_type == "provider")
            .order_by(ChainEvent.id.asc())
            .all()
        )
        entity_id_str = "provider"
        wallet_addr = settings.PROVIDER_ENTITY_ADDRESS

    event_dicts = [
        {
            "id": r.id,
            "type": r.type,
            "tx_hash": r.tx_hash,
            "created_at": r.created_at,
        }
        for r in history_rows
    ]

    calc = compute_beta_score_from_events(event_dicts)
    anchor_tx = chain_service.anchor_trust_score_onchain(
        wallet_addr, calc["score_uint8"], calc["evidence_hash"]
    )

    ts_row = TrustScore(
        entity_type=entity_type,
        entity_id=entity_id_str,
        wallet_address=wallet_addr,
        score=calc["score"],
        a=calc["a"],
        b=calc["b"],
        evidence_hash=calc["evidence_hash"],
        evidence_events_json=json.dumps(calc["evidence_items"]),
        tx_hash=anchor_tx["tx_hash"],
    )
    db.add(ts_row)

    thresholds = get_trust_thresholds(db)
    tier = classify_trust_tier(calc["score"], thresholds)

    if entity_type == "user" and user and user.role != "admin":
        old_status = user.status
        if calc["score"] < thresholds["blocked_threshold"]:
            user.status = "blocked"
        elif calc["score"] < thresholds["restricted_threshold"]:
            user.status = "restricted"
        elif user.status in ("restricted", "active"):
            user.status = "active"

        if old_status != user.status and user.status in ("restricted", "blocked"):
            create_security_alert(
                db=db,
                alert_type="TRUST_THRESHOLD_BREACH",
                severity="critical" if user.status == "blocked" else "high",
                entity=user.email,
                message=(
                    f"User {user.email} trust score dropped to {calc['score']:.1f} ({tier}). "
                    f"Account automatically moved to '{user.status.upper()}' status."
                ),
                tx_hash=anchor_tx["tx_hash"],
            )

    if entity_type == "provider" and calc["score"] < thresholds["trusted_threshold"]:
        create_security_alert(
            db=db,
            alert_type="PROVIDER_TRUST_DEGRADED",
            severity="critical" if calc["score"] < thresholds["restricted_threshold"] else "high",
            entity="Cloud Storage Provider (MinIO/S3)",
            message=f"Storage Provider trust score dropped to {calc['score']:.1f} ({tier}) due to integrity evidence.",
            tx_hash=anchor_tx["tx_hash"],
        )

    db.commit()
    db.refresh(ts_row)

    ws_payload = {
        "channel": "chain_event",
        "event": {
            "id": ev.id,
            "type": ev.type,
            "entity": ev.entity,
            "entity_type": ev.entity_type,
            "file_id": ev.file_id,
            "tx_hash": ev.tx_hash,
            "block_number": ev.block_number,
            "payload": payload or {},
            "created_at": ev.created_at.isoformat(),
        },
        "trust_update": {
            "entity_type": entity_type,
            "entity_id": entity_id_str,
            "entity_label": user.email if user else "Cloud Storage Provider",
            "score": calc["score"],
            "tier": tier,
            "a": calc["a"],
            "b": calc["b"],
            "evidence_hash": calc["evidence_hash"],
            "anchor_tx_hash": anchor_tx["tx_hash"],
        },
    }
    realtime_manager.publish_sync(ws_payload)
    return ws_payload


def serialize_file(db: Session, f: FileRecord) -> Dict[str, Any]:
    owner = db.query(User).filter(User.id == f.owner_id).first()
    shares_out = []
    for s in f.shares:
        grantee = db.query(User).filter(User.id == s.grantee_id).first()
        shares_out.append(
            {
                "id": s.id,
                "grantee_id": s.grantee_id,
                "grantee_email": grantee.email if grantee else "",
                "grantee_name": grantee.name if grantee else "",
                "grantee_wallet": grantee.wallet_address if grantee else "",
                "expiry": s.expiry,
                "tx_hash": s.tx_hash,
                "status": s.status,
                "created_at": s.created_at.isoformat(),
            }
        )
    return {
        "id": f.id,
        "owner_id": f.owner_id,
        "owner_email": owner.email if owner else "",
        "owner_wallet": owner.wallet_address if owner else "",
        "file_id_onchain": f.file_id_onchain,
        "name": f.name,
        "size": f.size,
        "mime": f.mime,
        "storage_key": f.storage_key,
        "plaintext_sha256": f.plaintext_sha256,
        "sha256_hash": f.sha256_hash,
        "storage_ref_hash": f.storage_ref_hash,
        "tx_hash": f.tx_hash,
        "block_number": f.block_number,
        "integrity_status": f.integrity_status,
        "last_verified_at": f.last_verified_at.isoformat() if f.last_verified_at else None,
        "created_at": f.created_at.isoformat(),
        "shares": shares_out,
    }


def get_entity_trust_summary(db: Session, entity_type: str, entity_id: str) -> Dict[str, Any]:
    thresholds = get_trust_thresholds(db)
    scores = (
        db.query(TrustScore)
        .filter(TrustScore.entity_type == entity_type, TrustScore.entity_id == entity_id)
        .order_by(TrustScore.id.asc())
        .all()
    )
    latest = scores[-1] if scores else None

    if entity_type == "user":
        user = db.query(User).filter(User.id == int(entity_id)).first()
        events = (
            db.query(ChainEvent)
            .filter(ChainEvent.entity_type == "user", ChainEvent.user_id == int(entity_id))
            .order_by(ChainEvent.id.asc())
            .all()
        )
        label = user.email if user else f"User #{entity_id}"
        wallet = user.wallet_address if user else ""
    else:
        events = (
            db.query(ChainEvent)
            .filter(ChainEvent.entity_type == "provider")
            .order_by(ChainEvent.id.asc())
            .all()
        )
        label = "Cloud Storage Provider (MinIO/S3)"
        wallet = settings.PROVIDER_ENTITY_ADDRESS

    recomputed = compute_beta_score_from_events(
        [
            {"id": e.id, "type": e.type, "tx_hash": e.tx_hash, "created_at": e.created_at}
            for e in events
        ]
    )

    current_score = latest.score if latest else recomputed["score"]
    tier = classify_trust_tier(current_score, thresholds)

    return {
        "entity_type": entity_type,
        "entity_id": entity_id,
        "entity_label": label,
        "wallet_address": wallet,
        "current_score": current_score,
        "tier": tier,
        "a": latest.a if latest else recomputed["a"],
        "b": latest.b if latest else recomputed["b"],
        "formula": "score = 100 * a / (a + b) with 0.5^(age_days/30) decay",
        "evidence_hash": latest.evidence_hash if latest else recomputed["evidence_hash"],
        "anchor_tx_hash": latest.tx_hash if latest else None,
        "recomputed_verification": {
            "verified_match": (
                (latest.evidence_hash == recomputed["evidence_hash"]) if latest else True
            ),
            "recomputed_score": recomputed["score"],
            "recomputed_evidence_hash": recomputed["evidence_hash"],
            "evidence_count": len(recomputed["evidence_items"]),
        },
        "evidence_items": recomputed["evidence_items"],
        "history": [
            {
                "id": s.id,
                "score": s.score,
                "a": s.a,
                "b": s.b,
                "evidence_hash": s.evidence_hash,
                "tx_hash": s.tx_hash,
                "computed_at": s.computed_at.isoformat(),
            }
            for s in scores
        ],
    }


def seed_initial_data():
    """Creates tables and seeds default demo accounts & initial provider trust score."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Ensure default thresholds exist
        for k, v in [("trusted_threshold", "70"), ("restricted_threshold", "40"), ("blocked_threshold", "20")]:
            if not db.query(SystemSetting).filter(SystemSetting.key == k).first():
                db.add(SystemSetting(key=k, value=v))
        db.commit()

        # Seed default demo users only when explicitly enabled (disabled in production)
        if settings.SEED_DEMO_USERS and db.query(User).count() == 0:
            demo_users = [
                {
                    "email": "admin@trustcloud.io",
                    "name": "Dr. Vikram Rao (Admin)",
                    "password": "Password123!",
                    "role": "admin",
                    "wallet": HARDHAT_ACCOUNTS[0][0],
                    "pk": HARDHAT_ACCOUNTS[0][1],
                },
                {
                    "email": "alice@trustcloud.io",
                    "name": "Alice Sharma (Data Owner)",
                    "password": "Password123!",
                    "role": "owner",
                    "wallet": HARDHAT_ACCOUNTS[1][0],
                    "pk": HARDHAT_ACCOUNTS[1][1],
                },
                {
                    "email": "bob@trustcloud.io",
                    "name": "Bob Verma (Data Consumer)",
                    "password": "Password123!",
                    "role": "consumer",
                    "wallet": HARDHAT_ACCOUNTS[2][0],
                    "pk": HARDHAT_ACCOUNTS[2][1],
                },
                {
                    "email": "mallory@trustcloud.io",
                    "name": "Mallory Singh (External User)",
                    "password": "Password123!",
                    "role": "consumer",
                    "wallet": HARDHAT_ACCOUNTS[3][0],
                    "pk": HARDHAT_ACCOUNTS[3][1],
                },
            ]

            for u in demo_users:
                user_obj = User(
                    email=u["email"],
                    name=u["name"],
                    password_hash=hash_password(u["password"]),
                    role=u["role"],
                    wallet_address=u["wallet"],
                    wallet_private_key_dev=u["pk"],
                    status="active",
                )
                db.add(user_obj)
                db.commit()
                db.refresh(user_obj)

                init_calc = compute_beta_score_from_events([])
                db.add(
                    TrustScore(
                        entity_type="user",
                        entity_id=str(user_obj.id),
                        wallet_address=user_obj.wallet_address,
                        score=init_calc["score"],
                        a=init_calc["a"],
                        b=init_calc["b"],
                        evidence_hash=init_calc["evidence_hash"],
                        evidence_events_json="[]",
                        tx_hash="0x" + "0" * 64,
                    )
                )
            db.commit()

        # Ensure provider has an initial trust score record
        prov_score = (
            db.query(TrustScore)
            .filter(TrustScore.entity_type == "provider")
            .first()
        )
        if not prov_score:
            for i in range(4):
                record_event_and_recompute_trust(
                    db=db,
                    event_type="INTEGRITY_PASSED",
                    entity_type="provider",
                    entity_identifier="Cloud Storage Provider (MinIO/S3)",
                    tx_hash=chain_service._sim_tx(f"genesis-provider-audit-{i}")["tx_hash"],
                    block_number=1 + i,
                    payload={"audit": "Genesis Storage Node Verification", "check": i + 1},
                )
    finally:
        db.close()
