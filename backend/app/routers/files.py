import time
import secrets
import json
from datetime import datetime, timezone
from typing import Dict, Any
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Response,
    status,
)
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User, FileRecord, ShareRecord, ChainEvent
from ..schemas import ShareFileRequest
from ..auth import get_current_user, require_roles
from ..crypto_service import crypto_service
from ..storage_service import storage_service
from ..chain_service import chain_service
from ..trust_engine import get_trust_thresholds
from ..realtime import realtime_manager
from ..services.event_service import (
    get_user_current_score,
    serialize_file,
    record_event_and_recompute_trust,
    create_security_alert,
)

router = APIRouter(prefix="/files", tags=["Module 1: Encrypted Cloud Storage & Access Control"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    thresholds = get_trust_thresholds(db)
    user_score = get_user_current_score(db, current_user)
    if user_score < thresholds["restricted_threshold"] or current_user.status in ("restricted", "blocked"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Upload denied: Your trust score ({user_score:.1f}) is below the required threshold ({thresholds['restricted_threshold']}).",
        )

    raw_bytes = await file.read()
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Cannot upload an empty file")
    if len(raw_bytes) > settings.MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 100 MB limit")

    enc_result = crypto_service.encrypt_file(raw_bytes)

    unique_token = secrets.token_hex(8)
    storage_key = f"user-{current_user.id}/{unique_token}-{file.filename}.enc"
    s3_uri = storage_service.put_encrypted_object(storage_key, enc_result["encrypted_blob"])

    file_id_onchain = chain_service.generate_file_id_bytes32(f"{current_user.id}:{storage_key}:{time.time_ns()}")
    storage_ref_hash = crypto_service.sha256_bytes32_hex(s3_uri.encode("utf-8"))

    tx_receipt = chain_service.register_file_onchain(
        file_id_hex=file_id_onchain,
        sha256_hex=enc_result["sha256_hash"],
        storage_ref_hex=storage_ref_hash,
        owner_private_key=current_user.wallet_private_key_dev,
        owner_wallet=current_user.wallet_address,
    )

    file_rec = FileRecord(
        owner_id=current_user.id,
        file_id_onchain=file_id_onchain,
        name=file.filename,
        size=len(raw_bytes),
        mime=file.content_type or "application/octet-stream",
        storage_key=storage_key,
        wrapped_data_key=enc_result["wrapped_data_key"],
        file_iv_hex=enc_result["file_iv_hex"],
        file_tag_hex=enc_result["file_tag_hex"],
        plaintext_sha256=enc_result["plaintext_sha256"],
        sha256_hash=enc_result["sha256_hash"],
        storage_ref_hash=storage_ref_hash,
        tx_hash=tx_receipt["tx_hash"],
        block_number=tx_receipt["block_number"],
        integrity_status="verified",
    )
    db.add(file_rec)
    db.commit()
    db.refresh(file_rec)

    record_event_and_recompute_trust(
        db=db,
        event_type="FILE_UPLOADED",
        entity_type="user",
        entity_identifier=current_user.email,
        user=current_user,
        file_id=file_rec.id,
        tx_hash=tx_receipt["tx_hash"],
        block_number=tx_receipt["block_number"],
        payload={
            "file_name": file_rec.name,
            "size": file_rec.size,
            "file_id_onchain": file_rec.file_id_onchain,
            "sha256_hash": file_rec.sha256_hash,
            "encryption": "AES-256-GCM + KMS Envelope",
        },
    )

    return serialize_file(db, file_rec)


@router.get("")
def list_files(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    my_files = (
        db.query(FileRecord)
        .filter(FileRecord.owner_id == current_user.id)
        .order_by(FileRecord.id.desc())
        .all()
    )

    shared_records = (
        db.query(ShareRecord)
        .filter(ShareRecord.grantee_id == current_user.id)
        .order_by(ShareRecord.id.desc())
        .all()
    )
    shared_files = []
    for sr in shared_records:
        f = db.query(FileRecord).filter(FileRecord.id == sr.file_id).first()
        if f:
            item = serialize_file(db, f)
            item["my_share_status"] = sr.status
            item["my_share_expiry"] = sr.expiry
            item["my_share_tx_hash"] = sr.tx_hash
            shared_files.append(item)

    all_catalog = []
    if current_user.role == "admin":
        all_rows = db.query(FileRecord).order_by(FileRecord.id.desc()).all()
        all_catalog = [serialize_file(db, r) for r in all_rows]
    else:
        other_rows = (
            db.query(FileRecord)
            .filter(FileRecord.owner_id != current_user.id)
            .order_by(FileRecord.id.desc())
            .all()
        )
        all_catalog = [serialize_file(db, r) for r in other_rows]

    return {
        "my_files": [serialize_file(db, f) for f in my_files],
        "shared_with_me": shared_files,
        "discoverable_files": all_catalog,
    }


@router.get("/{file_id}")
def get_file_details(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    f = db.query(FileRecord).filter(FileRecord.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    return serialize_file(db, f)


@router.post("/{file_id}/share")
def share_file(
    file_id: int,
    req: ShareFileRequest,
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    f = db.query(FileRecord).filter(FileRecord.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    if f.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the file owner can grant access")

    thresholds = get_trust_thresholds(db)
    user_score = get_user_current_score(db, current_user)
    if user_score < thresholds["restricted_threshold"]:
        raise HTTPException(
            status_code=403,
            detail=f"Cannot share files while trust score ({user_score:.1f}) is in Restricted tier (<{thresholds['restricted_threshold']})",
        )

    target = req.grantee_email_or_wallet.strip()
    grantee = (
        db.query(User)
        .filter((User.email == target.lower()) | (User.wallet_address == target))
        .first()
    )
    if not grantee:
        raise HTTPException(status_code=404, detail=f"User '{target}' not found")
    if grantee.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot share a file with yourself")

    expiry_ts = 0
    if req.expiry_hours and req.expiry_hours > 0:
        expiry_ts = int(time.time() + req.expiry_hours * 3600)

    tx_receipt = chain_service.grant_access_onchain(
        file_id_hex=f.file_id_onchain,
        grantee_wallet=grantee.wallet_address,
        expiry_ts=expiry_ts,
        owner_private_key=current_user.wallet_private_key_dev,
    )

    existing_share = (
        db.query(ShareRecord)
        .filter(ShareRecord.file_id == f.id, ShareRecord.grantee_id == grantee.id)
        .first()
    )
    if existing_share:
        existing_share.status = "active"
        existing_share.expiry = expiry_ts
        existing_share.tx_hash = tx_receipt["tx_hash"]
    else:
        existing_share = ShareRecord(
            file_id=f.id,
            grantee_id=grantee.id,
            expiry=expiry_ts,
            tx_hash=tx_receipt["tx_hash"],
            status="active",
        )
        db.add(existing_share)
    db.commit()

    record_event_and_recompute_trust(
        db=db,
        event_type="FILE_SHARED",
        entity_type="user",
        entity_identifier=current_user.email,
        user=current_user,
        file_id=f.id,
        tx_hash=tx_receipt["tx_hash"],
        block_number=tx_receipt["block_number"],
        payload={
            "file_name": f.name,
            "grantee_email": grantee.email,
            "grantee_wallet": grantee.wallet_address,
            "expiry": expiry_ts,
        },
    )

    return serialize_file(db, f)


@router.delete("/{file_id}/share/{grantee_user_id}")
def revoke_file_share(
    file_id: int,
    grantee_user_id: int,
    current_user: User = Depends(require_roles("owner", "admin")),
    db: Session = Depends(get_db),
):
    f = db.query(FileRecord).filter(FileRecord.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    if f.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the file owner can revoke access")

    grantee = db.query(User).filter(User.id == grantee_user_id).first()
    if not grantee:
        raise HTTPException(status_code=404, detail="Grantee user not found")

    share_rec = (
        db.query(ShareRecord)
        .filter(ShareRecord.file_id == f.id, ShareRecord.grantee_id == grantee.id)
        .first()
    )
    if not share_rec:
        raise HTTPException(status_code=404, detail="Share grant not found")

    owner_user = db.query(User).filter(User.id == f.owner_id).first()
    tx_receipt = chain_service.revoke_access_onchain(
        file_id_hex=f.file_id_onchain,
        grantee_wallet=grantee.wallet_address,
        owner_private_key=owner_user.wallet_private_key_dev if owner_user else None,
    )

    share_rec.status = "revoked"
    share_rec.tx_hash = tx_receipt["tx_hash"]
    db.commit()

    ev = ChainEvent(
        type="ACCESS_REVOKED",
        entity=current_user.email,
        entity_type="user",
        user_id=current_user.id,
        file_id=f.id,
        tx_hash=tx_receipt["tx_hash"],
        block_number=tx_receipt["block_number"],
        payload_json=json.dumps(
            {
                "file_name": f.name,
                "revoked_user": grantee.email,
                "revoked_wallet": grantee.wallet_address,
            }
        ),
    )
    db.add(ev)
    db.commit()

    realtime_manager.publish_sync(
        {
            "channel": "chain_event",
            "event": {
                "id": ev.id,
                "type": "ACCESS_REVOKED",
                "entity": current_user.email,
                "file_id": f.id,
                "tx_hash": tx_receipt["tx_hash"],
                "block_number": tx_receipt["block_number"],
                "payload": {
                    "file_name": f.name,
                    "revoked_user": grantee.email,
                },
                "created_at": ev.created_at.isoformat(),
            },
        }
    )

    return serialize_file(db, f)


@router.get("/{file_id}/download")
def download_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    f = db.query(FileRecord).filter(FileRecord.id == file_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")

    thresholds = get_trust_thresholds(db)
    user_score = get_user_current_score(db, current_user)

    is_owner = f.owner_id == current_user.id
    share_rec = (
        db.query(ShareRecord)
        .filter(ShareRecord.file_id == f.id, ShareRecord.grantee_id == current_user.id)
        .first()
    )

    now_ts = int(time.time())
    is_revoked_attempt = share_rec is not None and share_rec.status == "revoked"
    is_expired_attempt = (
        share_rec is not None
        and share_rec.status == "active"
        and share_rec.expiry != 0
        and now_ts >= share_rec.expiry
    )
    has_db_grant = (
        is_owner
        or (
            share_rec is not None
            and share_rec.status == "active"
            and (share_rec.expiry == 0 or now_ts < share_rec.expiry)
        )
    )
    onchain_allowed = chain_service.check_can_access_onchain(
        f.file_id_onchain, current_user.wallet_address
    )

    access_tx = chain_service.log_access_onchain(
        f.file_id_onchain,
        current_user.wallet_address,
        action_code=1 if has_db_grant else 3,
    )

    if (
        user_score < thresholds["restricted_threshold"]
        or not has_db_grant
        or onchain_allowed is False
    ):
        penalty_event_type = (
            "REVOKED_ACCESS_ATTEMPT"
            if (is_revoked_attempt or is_expired_attempt)
            else "UNAUTHORIZED_ACCESS"
        )
        record_event_and_recompute_trust(
            db=db,
            event_type=penalty_event_type,
            entity_type="user",
            entity_identifier=current_user.email,
            user=current_user,
            file_id=f.id,
            tx_hash=access_tx["tx_hash"],
            block_number=access_tx["block_number"],
            payload={
                "file_name": f.name,
                "reason": (
                    "Trust score below threshold"
                    if user_score < thresholds["restricted_threshold"]
                    else ("Access was revoked/expired" if (is_revoked_attempt or is_expired_attempt) else "No smart contract permission")
                ),
            },
        )
        create_security_alert(
            db=db,
            alert_type=penalty_event_type,
            severity="high",
            entity=current_user.email,
            message=f"Smart contract denied download of '{f.name}' by {current_user.email} ({penalty_event_type}).",
            tx_hash=access_tx["tx_hash"],
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Smart Contract Access Denied ({penalty_event_type}): Trust score or grant check failed.",
        )

    try:
        stored_encrypted_blob = storage_service.get_encrypted_object(f.storage_key)
    except Exception as exc:
        tx_fail = chain_service.report_integrity_onchain(f.file_id_onchain, False)
        record_event_and_recompute_trust(
            db=db,
            event_type="DOWNLOAD_FAILURE",
            entity_type="provider",
            entity_identifier="Cloud Storage Provider (MinIO/S3)",
            file_id=f.id,
            tx_hash=tx_fail["tx_hash"],
            block_number=tx_fail["block_number"],
            payload={"file_name": f.name, "error": str(exc)},
        )
        raise HTTPException(status_code=503, detail="Storage provider unavailable")

    computed_ciphertext_hash = crypto_service.sha256_bytes32_hex(stored_encrypted_blob)
    f.last_verified_at = datetime.now(timezone.utc)

    if computed_ciphertext_hash.lower() != f.sha256_hash.lower():
        f.integrity_status = "compromised"
        db.commit()

        integrity_tx = chain_service.report_integrity_onchain(f.file_id_onchain, False)
        record_event_and_recompute_trust(
            db=db,
            event_type="HASH_MISMATCH",
            entity_type="provider",
            entity_identifier="Cloud Storage Provider (MinIO/S3)",
            file_id=f.id,
            tx_hash=integrity_tx["tx_hash"],
            block_number=integrity_tx["block_number"],
            payload={
                "file_name": f.name,
                "expected_onchain_sha256": f.sha256_hash,
                "actual_storage_sha256": computed_ciphertext_hash,
            },
        )
        create_security_alert(
            db=db,
            alert_type="HASH_MISMATCH",
            severity="critical",
            entity=f"File: {f.name}",
            message=(
                f"CRITICAL INTEGRITY FAILURE: Stored object '{f.name}' SHA-256 ({computed_ciphertext_hash[:18]}...) "
                f"does not match on-chain hash ({f.sha256_hash[:18]}...). File tampering detected!"
            ),
            tx_hash=integrity_tx["tx_hash"],
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "INTEGRITY_HASH_MISMATCH",
                "message": "On-chain SHA-256 verification failed! The file in cloud storage has been modified or tampered with.",
                "expected_sha256": f.sha256_hash,
                "actual_sha256": computed_ciphertext_hash,
                "tx_hash": integrity_tx["tx_hash"],
            },
        )

    try:
        decrypted_bytes = crypto_service.decrypt_file(stored_encrypted_blob, f.wrapped_data_key)
    except Exception:
        f.integrity_status = "compromised"
        db.commit()
        raise HTTPException(status_code=409, detail="AES-256-GCM authentication tag verification failed")

    f.integrity_status = "verified"
    db.commit()

    record_event_and_recompute_trust(
        db=db,
        event_type="AUTHORIZED_ACCESS",
        entity_type="user",
        entity_identifier=current_user.email,
        user=current_user,
        file_id=f.id,
        tx_hash=access_tx["tx_hash"],
        block_number=access_tx["block_number"],
        payload={"file_name": f.name, "action": "Verified Decrypt & Download"},
    )
    record_event_and_recompute_trust(
        db=db,
        event_type="POSITIVE_FEEDBACK",
        entity_type="provider",
        entity_identifier="Cloud Storage Provider (MinIO/S3)",
        file_id=f.id,
        tx_hash=access_tx["tx_hash"],
        block_number=access_tx["block_number"],
        payload={"file_name": f.name, "integrity_verified": True},
    )

    headers = {
        "Content-Disposition": f'attachment; filename="{f.name}"',
        "X-OnChain-Tx-Hash": access_tx["tx_hash"],
        "X-Integrity-SHA256": f.sha256_hash,
    }
    return Response(content=decrypted_bytes, media_type=f.mime, headers=headers)
