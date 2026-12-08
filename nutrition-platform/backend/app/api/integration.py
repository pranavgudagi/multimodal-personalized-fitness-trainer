from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from app.db import get_db
from app.config import settings
from app.schemas.workout import WorkoutResultIn, WorkoutSessionOut
from app.services import workout_service

router = APIRouter(prefix="/api/integration", tags=["integration"])


def _check_key(x_integration_key: str | None):
    if settings.integration_api_key and x_integration_key != settings.integration_api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Integration-Key header")


@router.post("/workout-result", response_model=WorkoutSessionOut)
def receive_workout_result(
    data: WorkoutResultIn,
    db: Session = Depends(get_db),
    x_integration_key: str | None = Header(default=None),
):
    """
    The real ML pipeline (Python, e.g. inference.py) POSTs its standardized
    output here. Extra/future fields (e.g. EMG-derived data in Phase 3) are
    accepted automatically — see WorkoutResultIn (extra="allow").
    """
    _check_key(x_integration_key)
    payload = data.model_dump()
    session = workout_service.ingest_api_workout(db, payload)
    return WorkoutSessionOut(
        id=session.id, user_id=session.user_id, exercise_type=session.exercise_type,
        duration_minutes=session.duration_minutes, repetitions=session.repetitions, sets=session.sets,
        intensity=session.intensity, calories_burned=session.calories_burned,
        trained_muscles=session.trained_muscles, form_score=session.form_score,
        source=session.source, extra_fields=session.extra_fields,
    )
