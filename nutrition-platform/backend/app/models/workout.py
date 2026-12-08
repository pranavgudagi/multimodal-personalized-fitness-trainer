import uuid
from datetime import datetime

from sqlalchemy import String, Integer, Float, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class WorkoutSession(Base):
    """
    Mirrors the standardized integration contract (see docs/API.md and
    app/schemas/workout.py::WorkoutResultIn). `extra_fields` absorbs any
    keys a future model version adds, so schema changes upstream never
    break persistence here.
    """
    __tablename__ = "workout_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String, nullable=True)
    exercise_type: Mapped[str] = mapped_column(String)
    duration_minutes: Mapped[float] = mapped_column(Float, default=0)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    sets: Mapped[int] = mapped_column(Integer, default=0)
    intensity: Mapped[str] = mapped_column(String, default="moderate")
    calories_burned: Mapped[float] = mapped_column(Float, nullable=True)
    trained_muscles: Mapped[list] = mapped_column(JSON, default=list)
    form_score: Mapped[float] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String, default="manual")  # manual | mock | api
    extra_fields: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
