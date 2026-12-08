from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.nutrition import RecommendationRequest, RecommendationResponse
from app.services import nutrition_service, workout_service
from app.repositories import user_repository, recommendation_repository

router = APIRouter(prefix="/api/nutrition", tags=["nutrition"])


@router.post("/recommend", response_model=RecommendationResponse)
def recommend(req: RecommendationRequest, db: Session = Depends(get_db)):
    workout = workout_service.get_workout(db, req.sessionId)
    if not workout:
        raise HTTPException(status_code=404, detail="Workout session not found — submit or generate one first")

    profile = user_repository.get_profile(db, req.userId) if req.userId else None
    result = nutrition_service.build_recommendation(db, workout, profile, force_provider=req.forceProvider)
    return result


@router.get("/{session_id}", response_model=RecommendationResponse)
def get_recommendation(session_id: str, db: Session = Depends(get_db)):
    rec = recommendation_repository.get_latest_for_session(db, session_id)
    if not rec:
        raise HTTPException(status_code=404, detail="No recommendation generated yet for this session")
    return rec.payload
