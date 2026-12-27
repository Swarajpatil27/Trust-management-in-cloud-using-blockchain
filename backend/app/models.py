from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    BigInteger,
)
from sqlalchemy.orm import relationship
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False, default="Cloud User")
    password_hash = Column(String(512), nullable=False)
    role = Column(String(50), nullable=False, default="owner")  # owner | consumer | admin
    wallet_address = Column(String(64), unique=True, index=True, nullable=True)
    wallet_private_key_dev = Column(String(128), nullable=True)  # Local dev signer helper
    wallet_nonce = Column(String(128), nullable=True)
    totp_secret = Column(String(128), nullable=True)
    status = Column(String(50), nullable=False, default="active")  # active | restricted | blocked | flagged
    failed_login_attempts = Column(Integer, nullable=False, default=0)
    last_failed_login = Column(DateTime(timezone=True), nullable=True)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    files = relationship("FileRecord", back_populates="owner")


class FileRecord(Base):
    __tablename__ = "files"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    file_id_onchain = Column(String(66), unique=True, index=True, nullable=False)
    name = Column(String(512), nullable=False)
    size = Column(BigInteger, nullable=False)
    mime = Column(String(255), nullable=False, default="application/octet-stream")
    storage_key = Column(String(512), unique=True, nullable=False)
    wrapped_data_key = Column(Text, nullable=False)  # JSON hex of envelope-encrypted DEK
    file_iv_hex = Column(String(64), nullable=False)
    file_tag_hex = Column(String(64), nullable=False)
    plaintext_sha256 = Column(String(66), nullable=False)
    sha256_hash = Column(String(66), nullable=False)  # Ciphertext SHA-256 recorded on-chain
    storage_ref_hash = Column(String(66), nullable=False)
    tx_hash = Column(String(66), nullable=False)
    block_number = Column(Integer, nullable=False, default=0)
    integrity_status = Column(String(50), nullable=False, default="verified")  # verified | compromised
    last_verified_at = Column(DateTime(timezone=True), default=utcnow, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    owner = relationship("User", back_populates="files")
    shares = relationship("ShareRecord", back_populates="file", cascade="all, delete-orphan")


class ShareRecord(Base):
    __tablename__ = "shares"

    id = Column(Integer, primary_key=True, index=True)
    file_id = Column(Integer, ForeignKey("files.id"), nullable=False, index=True)
    grantee_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    expiry = Column(BigInteger, nullable=False, default=0)  # Unix epoch seconds (0 = never)
    tx_hash = Column(String(66), nullable=False)
    status = Column(String(50), nullable=False, default="active")  # active | revoked | expired
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    file = relationship("FileRecord", back_populates="shares")
    grantee = relationship("User")


class ChainEvent(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String(100), nullable=False, index=True)
    entity = Column(String(128), nullable=False, index=True)  # wallet address or user email/provider
    entity_type = Column(String(50), nullable=False, default="user")  # user | provider
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    file_id = Column(Integer, ForeignKey("files.id"), nullable=True, index=True)
    tx_hash = Column(String(66), nullable=True, index=True)
    block_number = Column(Integer, nullable=True, default=0)
    payload_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class TrustScore(Base):
    __tablename__ = "trust_scores"

    id = Column(Integer, primary_key=True, index=True)
    entity_type = Column(String(50), nullable=False, index=True)  # user | provider
    entity_id = Column(String(128), nullable=False, index=True)  # user.id string or "provider"
    wallet_address = Column(String(64), nullable=True, index=True)
    score = Column(Float, nullable=False, default=50.0)
    a = Column(Float, nullable=False, default=1.0)
    b = Column(Float, nullable=False, default=1.0)
    evidence_hash = Column(String(66), nullable=False)
    evidence_events_json = Column(Text, nullable=False, default="[]")
    tx_hash = Column(String(66), nullable=True)
    computed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    type = Column(String(100), nullable=False, index=True)
    severity = Column(String(50), nullable=False, default="high")  # low | medium | high | critical
    entity = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    tx_hash = Column(String(66), nullable=True)
    status = Column(String(50), nullable=False, default="open")  # open | resolved
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value = Column(String(255), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
