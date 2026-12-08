from sqlalchemy.orm import Session
from app.integrations.mock_workout_adapter import MockWorkoutAdapter
from app.integrations.api_workout_adapter import ApiWorkoutAdapter
from app.repositories import workout_repository
from app.schemas.workout import WorkoutResultIn
from app.models.workout import WorkoutSession

_mock_adapter = MockWorkoutAdapter()
_api_adapter = ApiWorkoutAdapter()


def create_mock_workout(db: Session, weight_kg: float = 70, exercise: str | None = None) -> WorkoutSession:
    result = _mock_adapter.get_workout_result(weight_kg=weight_kg, exercise=exercise)
    return workout_repository.save_workout(db, result, source="mock")


def ingest_manual_workout(db: Session, data: WorkoutResultIn) -> WorkoutSession:
    return workout_repository.save_workout(db, data, source="manual")


def ingest_api_workout(db: Session, payload: dict) -> WorkoutSession:
    result = _api_adapter.get_workout_result(payload=payload)
    return workout_repository.save_workout(db, result, source="api")


def get_workout(db: Session, session_id: str) -> WorkoutSession | None:
    return workout_repository.get_workout(db, session_id)


def list_workouts(db: Session, user_id: str | None = None) -> list[WorkoutSession]:
    return workout_repository.list_workouts(db, user_id)
