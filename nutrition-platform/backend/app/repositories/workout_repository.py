from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.workout import WorkoutSession
from app.schemas.workout import WorkoutResultIn


def save_workout(db: Session, data: WorkoutResultIn, source: str) -> WorkoutSession:
    known_keys = {
        "sessionId", "userId", "exerciseType", "durationMinutes", "repetitions",
        "sets", "intensity", "caloriesBurned", "trainedMuscles", "formScore", "timestamp",
    }
    dumped = data.model_dump()
    extra = {k: v for k, v in dumped.items() if k not in known_keys}

    session = WorkoutSession(
        id=data.sessionId or None,
        user_id=data.userId,
        exercise_type=data.exerciseType,
        duration_minutes=data.durationMinutes,
        repetitions=data.repetitions,
        sets=data.sets,
        intensity=data.intensity,
        calories_burned=data.caloriesBurned,
        trained_muscles=data.trainedMuscles,
        form_score=data.formScore,
        source=source,
        extra_fields=extra,
    )
    if session.id is None:
        db.add(session)
    else:
        # allow caller-supplied sessionId (e.g. from the ML pipeline)
        existing = db.get(WorkoutSession, session.id)
        if existing:
            db.delete(existing)
            db.flush()
        db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_workout(db: Session, session_id: str) -> WorkoutSession | None:
    return db.get(WorkoutSession, session_id)


def list_workouts(db: Session, user_id: str | None = None, limit: int = 50) -> list[WorkoutSession]:
    stmt = select(WorkoutSession).order_by(WorkoutSession.created_at.desc()).limit(limit)
    if user_id:
        stmt = stmt.where(WorkoutSession.user_id == user_id)
    return list(db.scalars(stmt))
