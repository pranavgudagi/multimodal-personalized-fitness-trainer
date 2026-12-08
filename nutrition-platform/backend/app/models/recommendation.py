import uuid
from datetime import datetime

from sqlalchemy import String, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class NutritionRecommendation(Base):
    __tablename__ = "nutrition_recommendations"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String, index=True)
    user_id: Mapped[str] = mapped_column(String, nullable=True)
    provider: Mapped[str] = mapped_column(String, default="mock")  # mock | llm
    payload: Mapped[dict] = mapped_column(JSON)  # the full structured recommendation object
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
