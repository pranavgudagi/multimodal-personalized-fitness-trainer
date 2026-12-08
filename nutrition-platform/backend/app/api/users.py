from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.user import UserProfileIn, UserProfileOut
from app.repositories import user_repository
from app.rules.rules_engine import compute_bmi

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post("/profile", response_model=UserProfileOut)
def create_profile(data: UserProfileIn, db: Session = Depends(get_db)):
    profile = user_repository.create_profile(db, data)
    return _to_out(profile)


@router.get("/profile/{profile_id}", response_model=UserProfileOut)
def get_profile(profile_id: str, db: Session = Depends(get_db)):
    profile = user_repository.get_profile(db, profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _to_out(profile)


def _to_out(profile) -> UserProfileOut:
    return UserProfileOut(
        id=profile.id,
        name=profile.name,
        age=profile.age,
        weight_kg=profile.weight_kg,
        height_cm=profile.height_cm,
        goal=profile.goal,
        diet_type=profile.diet_type,
        allergies=profile.allergies.split(",") if profile.allergies else [],
        dislikes=profile.dislikes.split(",") if profile.dislikes else [],
        bmi=compute_bmi(profile.weight_kg, profile.height_cm),
    )
