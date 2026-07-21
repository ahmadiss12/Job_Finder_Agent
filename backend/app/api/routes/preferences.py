from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api import schemas
from app.api.deps import get_current_user
from app.db.models import Preferences, User
from app.db.session import get_db

router = APIRouter(prefix="/preferences", tags=["preferences"])


def _get_or_create(db: Session, user: User) -> Preferences:
    preferences = db.execute(
        select(Preferences).where(Preferences.user_id == user.id)
    ).scalar_one_or_none()

    if preferences is None:
        preferences = Preferences(user_id=user.id)
        db.add(preferences)
        db.commit()
        db.refresh(preferences)

    return preferences


@router.get("", response_model=schemas.PreferencesRead)
def read_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Preferences:
    return _get_or_create(db, current_user)


@router.put("", response_model=schemas.PreferencesRead)
def update_preferences(
    body: schemas.PreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Preferences:
    preferences = _get_or_create(db, current_user)

    for field, value in body.model_dump().items():
        setattr(preferences, field, value)

    db.commit()
    db.refresh(preferences)
    return preferences
