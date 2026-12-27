import csv
import io
import json
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, FileRecord, ChainEvent, Alert, SystemSetting
from ..schemas import ThresholdUpdateRequest, UserStatusUpdateRequest, UserOut
from ..auth import get_current_user, require_roles
from ..crypto_service import crypto_service
from ..storage_service import storage_service
from ..chain_service import chain_service
from ..trust_engine import get_trust_thresholds
from ..services.event_service import (
    build_user_out,
    get_entity_trust_summary,
    record_event_and_recompute_trust,
    create_security_alert,
)

router = APIRouter(tags=["Module 3 & 4: Admin Monitoring, Alerts & Attack Lab"])


# =============================================================================
# Admin Monitoring & Governance
# =============================================================================

@router.get("/admin/events")
def get_all_events(
    limit: int = Query(default=200, le=1000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(ChainEvent).order_by(ChainEvent.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "type": r.type,
            "entity": r.entity,
            "entity_type": r.entity_type,
            "user_id": r.user_id,
            "file_id": r.file_id,
            "tx_hash": r.tx_hash,
            "block_number": r.block_number,
            "payload": json.loads(r.payload_json or "{}"),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/admin/alerts")
def get_alerts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(Alert).order_by(Alert.id.desc()).limit(200).all()
    return [
        {
            "id": a.id,
            "type": a.type,
            "severity": a.severity,
            "entity": a.entity,
            "message": a.message,
            "tx_hash": a.tx_hash,
            "status": a.status,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.patch("/admin/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.status = "resolved"
    db.commit()
    return {"status": "resolved", "id": alert.id}


@router.patch("/admin/users/{user_id}/status", response_model=UserOut)
def admin_update_user_status(
    user_id: int,
    req: UserStatusUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if req.status not in ("active", "restricted", "blocked", "flagged"):
        raise HTTPException(status_code=400, detail="Invalid status")

    user.status = req.status
    user.locked_until = None
    user.failed_login_attempts = 0
    db.commit()
    db.refresh(user)
    return build_user_out(db, user)


@router.put("/admin/thresholds")
def update_trust_thresholds(
    req: ThresholdUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    updates = {
        "trusted_threshold": str(req.trusted_threshold),
        "restricted_threshold": str(req.restricted_threshold),
        "blocked_threshold": str(req.blocked_threshold),
    }
    for k, v in updates.items():
        row = db.query(SystemSetting).filter(SystemSetting.key == k).first()
        if row:
            row.value = v
        else:
            db.add(SystemSetting(key=k, value=v))
    db.commit()

    tx = chain_service.set_threshold_onchain(req.restricted_threshold)
    return {"thresholds": get_trust_thresholds(db), "tx_hash": tx["tx_hash"]}


@router.post("/admin/audit-all")
def run_full_integrity_audit(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    files = db.query(FileRecord).all()
    results = []
    passed_count = 0
    failed_count = 0

    for f in files:
        try:
            blob = storage_service.get_encrypted_object(f.storage_key)
            actual_hash = crypto_service.sha256_bytes32_hex(blob)
            passed = actual_hash.lower() == f.sha256_hash.lower()
        except Exception as exc:
            actual_hash = f"ERROR: {exc}"
            passed = False

        f.last_verified_at = datetime.now(timezone.utc)
        f.integrity_status = "verified" if passed else "compromised"
        db.commit()

        tx = chain_service.report_integrity_onchain(f.file_id_onchain, passed)

        if passed:
            passed_count += 1
            record_event_and_recompute_trust(
                db=db,
                event_type="INTEGRITY_PASSED",
                entity_type="provider",
                entity_identifier="Cloud Storage Provider (MinIO/S3)",
                file_id=f.id,
                tx_hash=tx["tx_hash"],
                block_number=tx["block_number"],
                payload={"file_name": f.name, "sha256_hash": actual_hash},
            )
        else:
            failed_count += 1
            record_event_and_recompute_trust(
                db=db,
                event_type="HASH_MISMATCH",
                entity_type="provider",
                entity_identifier="Cloud Storage Provider (MinIO/S3)",
                file_id=f.id,
                tx_hash=tx["tx_hash"],
                block_number=tx["block_number"],
                payload={
                    "file_name": f.name,
                    "expected_sha256": f.sha256_hash,
                    "actual_sha256": actual_hash,
                },
            )
            create_security_alert(
                db=db,
                alert_type="HASH_MISMATCH",
                severity="critical",
                entity=f"File: {f.name}",
                message=(
                    f"Integrity audit detected tampering on '{f.name}'! "
                    f"Expected {f.sha256_hash[:18]}..., found {actual_hash[:18]}..."
                ),
                tx_hash=tx["tx_hash"],
            )

        results.append(
            {
                "file_id": f.id,
                "name": f.name,
                "passed": passed,
                "expected_sha256": f.sha256_hash,
                "actual_sha256": actual_hash,
                "tx_hash": tx["tx_hash"],
            }
        )

    return {
        "total_checked": len(files),
        "passed": passed_count,
        "failed": failed_count,
        "results": results,
        "provider_trust": get_entity_trust_summary(db, "provider", "provider"),
    }


@router.get("/admin/report")
def export_admin_audit_report(
    format: str = Query(default="json"),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    users = [build_user_out(db, u) for u in db.query(User).order_by(User.id.asc()).all()]
    provider_trust = get_entity_trust_summary(db, "provider", "provider")
    events = db.query(ChainEvent).order_by(ChainEvent.id.desc()).limit(500).all()
    alerts = db.query(Alert).order_by(Alert.id.desc()).limit(200).all()

    if format.lower() == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Event ID", "Timestamp", "Type", "Entity", "Entity Type", "File ID", "Block", "Tx Hash", "Payload"])
        for e in events:
            writer.writerow([
                e.id,
                e.created_at.isoformat(),
                e.type,
                e.entity,
                e.entity_type,
                e.file_id or "",
                e.block_number or 0,
                e.tx_hash or "",
                e.payload_json,
            ])
        csv_bytes = output.getvalue().encode("utf-8")
        return StreamingResponse(
            io.BytesIO(csv_bytes),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="trustcloud_audit_report.csv"'},
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider_trust": provider_trust,
        "users": users,
        "total_events": len(events),
        "open_alerts": sum(1 for a in alerts if a.status == "open"),
    }


# =============================================================================
# Interactive Demo & Attack Simulators
# =============================================================================

@router.post("/demo/tamper/{file_id}")
def demo_tamper_file(
    file_id: int,
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    f = db.query(FileRecord).filter(FileRecord.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    if current_user.role != "admin" and f.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the file owner or admin can simulate faults on this file")

    tampered_bytes = storage_service.simulate_tamper_object(f.storage_key)
    corrupted_hash = crypto_service.sha256_bytes32_hex(tampered_bytes)
    return {
        "status": "tampered_in_storage",
        "file_id": f.id,
        "file_name": f.name,
        "onchain_sha256": f.sha256_hash,
        "corrupted_storage_sha256": corrupted_hash,
        "message": (
            f"Simulated bit-rot/tampering in S3 storage for '{f.name}'. "
            "Run Integrity Audit or try downloading the file to watch the on-chain HashMismatch detection!"
        ),
    }


@router.post("/demo/restore/{file_id}")
def demo_restore_file(
    file_id: int,
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    f = db.query(FileRecord).filter(FileRecord.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    if current_user.role != "admin" and f.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the file owner or admin can restore this file")

    restored = storage_service.restore_tampered_object(f.storage_key)
    if restored:
        f.integrity_status = "verified"
        db.commit()
    return {"status": "restored" if restored else "unchanged", "file_id": f.id}


@router.post("/demo/simulate-attack")
def demo_simulate_unauthorized_attack(
    target_user_email: Optional[str] = Query(default="mallory@trustcloud.io"),
    attempts: int = Query(default=2, ge=1, le=10),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    attacker = db.query(User).filter(User.email == target_user_email.lower()).first()
    if not attacker:
        attacker = current_user

    first_file = db.query(FileRecord).first()
    file_id_hex = first_file.file_id_onchain if first_file else ("0x" + "a1" * 32)
    file_db_id = first_file.id if first_file else None
    file_name = first_file.name if first_file else "confidential-cloud-key.pem"

    score_progression = []
    for i in range(attempts):
        tx = chain_service.log_access_onchain(file_id_hex, attacker.wallet_address, action_code=3)
        ws_ev = record_event_and_recompute_trust(
            db=db,
            event_type="UNAUTHORIZED_ACCESS",
            entity_type="user",
            entity_identifier=attacker.email,
            user=attacker,
            file_id=file_db_id,
            tx_hash=tx["tx_hash"],
            block_number=tx["block_number"],
            payload={
                "file_name": file_name,
                "attempt_number": i + 1,
                "attack_simulation": True,
            },
        )
        score_progression.append(ws_ev["trust_update"])

    create_security_alert(
        db=db,
        alert_type="UNAUTHORIZED_ACCESS_BURST",
        severity="critical",
        entity=attacker.email,
        message=(
            f"Detected {attempts} unauthorized file access attempts by {attacker.email}. "
            f"Trust score dropped to {score_progression[-1]['score']:.1f} ({score_progression[-1]['tier']})."
        ),
        tx_hash=score_progression[-1]["anchor_tx_hash"],
    )

    return {
        "attacker": attacker.email,
        "attempts": attempts,
        "final_score": score_progression[-1]["score"],
        "final_tier": score_progression[-1]["tier"],
        "user_status": attacker.status,
        "progression": score_progression,
    }
