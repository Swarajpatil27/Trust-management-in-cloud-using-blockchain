from typing import Optional, List, Any, Dict
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=6)
    name: Optional[str] = "Cloud User"
    role: str = Field(default="owner")  # owner | consumer | admin


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class WalletLinkRequest(BaseModel):
    wallet_address: str
    signature: Optional[str] = None
    message: Optional[str] = None


class ShareFileRequest(BaseModel):
    grantee_email_or_wallet: str
    expiry_hours: Optional[int] = 0  # 0 = never expires


class ThresholdUpdateRequest(BaseModel):
    trusted_threshold: int = Field(default=70, ge=1, le=100)
    restricted_threshold: int = Field(default=40, ge=1, le=100)
    blocked_threshold: int = Field(default=20, ge=0, le=100)


class UserStatusUpdateRequest(BaseModel):
    status: str  # active | restricted | blocked | flagged


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    role: str
    wallet_address: Optional[str] = None
    status: str
    trust_score: float = 50.0
    trust_tier: str = "Neutral"
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
