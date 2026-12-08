from sqlalchemy.orm import Session
from app.models.user import UserProfile
from app.schemas.user import UserProfileIn


def create_profile(db: Session, data: UserProfileIn) -> UserProfile:
    profile = UserProfile(
        name=data.name,
        age=data.age,
        weight_kg=data.weight_kg,
        height_cm=data.height_cm,
        goal=data.goal,
        diet_type=data.diet_type,
        allergies=",".join(data.allergies),
        dislikes=",".join(data.dislikes),
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def get_profile(db: Session, profile_id: str) -> UserProfile | None:
    return db.get(UserProfile, profile_id)
