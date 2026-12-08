from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.recommendation import NutritionRecommendation


def save_recommendation(db: Session, session_id: str, user_id: str | None, provider: str, payload: dict) -> NutritionRecommendation:
    rec = NutritionRecommendation(session_id=session_id, user_id=user_id, provider=provider, payload=payload)
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_latest_for_session(db: Session, session_id: str) -> NutritionRecommendation | None:
    stmt = (
        select(NutritionRecommendation)
        .where(NutritionRecommendation.session_id == session_id)
        .order_by(NutritionRecommendation.created_at.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()
