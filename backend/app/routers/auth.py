import secrets
from datetime import datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from eth_account import Account

from ..config import settings
from ..database import get_db
from ..models import User, TrustScore
from ..schemas import (
    RegisterRequest,
    LoginRequest,
    RefreshRequest,
    WalletLinkRequest,
    UserOut,
    TokenResponse,
)
from ..auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_wallet_signature,
    get_current_user,
)
from ..chain_service import chain_service, HARDHAT_ACCOUNTS
from ..trust_engine import compute_beta_score_from_events
from ..services.event_service import (
    build_user_out,
    create_security_alert,
    record_event_and_recompute_trust,
)

router = APIRouter(prefix="/auth", tags=["Module 0: Authentication & Identity"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == req.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    if req.role not in ("owner", "consumer", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role; choose owner, consumer, or admin")

    user_count = db.query(User).count()
    if not settings.IS_PRODUCTION and user_count < len(HARDHAT_ACCOUNTS):
        wallet_addr, wallet_pk = HARDHAT_ACCOUNTS[user_count]
    else:
        acct = Account.create()
        wallet_addr, wallet_pk = acct.address, acct.key.hex()

    user = User(
        email=req.email.lower().strip(),
        name=req.name or req.email.split("@")[0],
        password_hash=hash_password(req.password),
        role=req.role,
        wallet_address=wallet_addr,
        wallet_private_key_dev=wallet_pk,
        status="active",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    role_map = {"owner": 1, "consumer": 2, "admin": 3}
    tx_info = chain_service.register_user_onchain(wallet_addr, role_map.get(req.role, 1))

    init_calc = compute_beta_score_from_events([])
    db.add(
        TrustScore(
            entity_type="user",
            entity_id=str(user.id),
            wallet_address=user.wallet_address,
            score=init_calc["score"],
            a=init_calc["a"],
            b=init_calc["b"],
            evidence_hash=init_calc["evidence_hash"],
            evidence_events_json="[]",
            tx_hash=tx_info["tx_hash"],
        )
    )
    db.commit()

    access_token = create_access_token(user.id, user.email, user.role)
    refresh_token = create_refresh_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_user_out(db, user),
    )


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email.lower().strip()).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    now = datetime.now(timezone.utc)

    # Account lockout check (5 failed logins in 10 minutes)
    if user.locked_until:
        locked_until_utc = (
            user.locked_until.replace(tzinfo=timezone.utc)
            if user.locked_until.tzinfo is None
            else user.locked_until
        )
        if now < locked_until_utc:
            remaining_sec = int((locked_until_utc - now).total_seconds())
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account temporarily locked due to 5 failed login attempts. Try again in {remaining_sec}s.",
            )
        else:
            user.locked_until = None
            user.failed_login_attempts = 0
            db.commit()

    if not verify_password(req.password, user.password_hash):
        if user.last_failed_login:
            last_fail_utc = (
                user.last_failed_login.replace(tzinfo=timezone.utc)
                if user.last_failed_login.tzinfo is None
                else user.last_failed_login
            )
            if (now - last_fail_utc).total_seconds() > 600:
                user.failed_login_attempts = 0

        user.failed_login_attempts += 1
        user.last_failed_login = now

        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=10)
            db.commit()

            tx = chain_service._sim_tx(f"lockout:{user.email}")
            record_event_and_recompute_trust(
                db=db,
                event_type="FAILED_LOGIN_REPEATED",
                entity_type="user",
                entity_identifier=user.email,
                user=user,
                tx_hash=tx["tx_hash"],
                block_number=tx["block_number"],
                payload={"reason": "5 failed logins in 10 minutes", "locked_minutes": 10},
            )
            create_security_alert(
                db=db,
                alert_type="ACCOUNT_LOCKOUT",
                severity="high",
                entity=user.email,
                message=f"Account {user.email} locked for 10 minutes after 5 consecutive failed login attempts.",
                tx_hash=tx["tx_hash"],
            )
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account locked for 10 minutes after 5 failed login attempts.",
            )

        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid email or password ({5 - user.failed_login_attempts} attempts remaining before lockout)",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()

    access_token = create_access_token(user.id, user.email, user.role)
    refresh_token = create_refresh_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_user_out(db, user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_access_token(req: RefreshRequest, db: Session = Depends(get_db)):
    payload = decode_token(req.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user_id = int(payload.get("sub", 0))
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return TokenResponse(
        access_token=create_access_token(user.id, user.email, user.role),
        refresh_token=create_refresh_token(user.id, user.email, user.role),
        user=build_user_out(db, user),
    )


@router.post("/nonce")
def generate_wallet_nonce(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    nonce = secrets.token_hex(16)
    current_user.wallet_nonce = nonce
    db.commit()
    message = (
        f"TrustCloud Sign-In With Ethereum\n"
        f"Account: {current_user.email}\n"
        f"Nonce: {nonce}"
    )
    return {"nonce": nonce, "message": message}


@router.post("/link-wallet", response_model=UserOut)
def link_wallet(
    req: WalletLinkRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.signature and req.message:
        if not verify_wallet_signature(req.wallet_address, req.message, req.signature):
            raise HTTPException(status_code=400, detail="Invalid wallet signature")

    current_user.wallet_address = req.wallet_address
    db.commit()
    db.refresh(current_user)

    role_map = {"owner": 1, "consumer": 2, "admin": 3}
    chain_service.register_user_onchain(req.wallet_address, role_map.get(current_user.role, 1))
    return build_user_out(db, current_user)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_out(db, current_user)


@router.get("/users", response_model=List[UserOut])
def list_directory_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id.asc()).all()
    return [build_user_out(db, u) for u in users]
