from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.workout import WorkoutResultIn, WorkoutSessionOut
from app.services import workout_service

router = APIRouter(prefix="/api/workouts", tags=["workouts"])


@router.post("", response_model=WorkoutSessionOut)
def create_workout(data: WorkoutResultIn, db: Session = Depends(get_db)):
    """Manual workout entry — used by the 'manual input' mode in the UI."""
    session = workout_service.ingest_manual_workout(db, data)
    return _to_out(session)


@router.post("/mock", response_model=WorkoutSessionOut)
def generate_mock_workout(
    weight_kg: float = Query(default=70),
    exercise: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Generates a plausible session so the app is demoable before the real model is wired in."""
    session = workout_service.create_mock_workout(db, weight_kg=weight_kg, exercise=exercise)
    return _to_out(session)


@router.get("/{workout_id}", response_model=WorkoutSessionOut)
def get_workout(workout_id: str, db: Session = Depends(get_db)):
    session = workout_service.get_workout(db, workout_id)
    if not session:
        raise HTTPException(status_code=404, detail="Workout session not found")
    return _to_out(session)


@router.get("", response_model=list[WorkoutSessionOut])
def list_workouts(user_id: str | None = None, db: Session = Depends(get_db)):
    sessions = workout_service.list_workouts(db, user_id)
    return [_to_out(s) for s in sessions]


def _to_out(s) -> WorkoutSessionOut:
    return WorkoutSessionOut(
        id=s.id, user_id=s.user_id, exercise_type=s.exercise_type,
        duration_minutes=s.duration_minutes, repetitions=s.repetitions, sets=s.sets,
        intensity=s.intensity, calories_burned=s.calories_burned,
        trained_muscles=s.trained_muscles, form_score=s.form_score,
        source=s.source, extra_fields=s.extra_fields,
    )
