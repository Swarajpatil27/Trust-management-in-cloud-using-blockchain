from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..auth import get_current_user
from ..services.event_service import get_entity_trust_summary

router = APIRouter(prefix="/trust", tags=["Module 2: Dynamic Beta Reputation Trust Engine"])


@router.get("/me")
def get_my_trust(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_entity_trust_summary(db, "user", str(current_user.id))


@router.get("/{entity}/history")
def get_entity_trust_history(
    entity: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if entity.lower() == "provider":
        return get_entity_trust_summary(db, "provider", "provider")

    user = None
    if entity.isdigit():
        user = db.query(User).filter(User.id == int(entity)).first()
    if not user:
        user = (
            db.query(User)
            .filter((User.email == entity.lower()) | (User.wallet_address == entity))
            .first()
        )
    if not user:
        raise HTTPException(status_code=404, detail="Entity not found")

    return get_entity_trust_summary(db, "user", str(user.id))
