from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class WorkoutResultIn(BaseModel):
    """
    Standardized contract the ML pipeline (or mock/manual input) submits.
    Unknown/future fields are accepted and preserved via `model_config`
    (extra="allow") so a future Phase 3 model version (e.g. EMG-derived
    fields) does not break this contract — they just ride along in
    `extra_fields` when persisted. See docs/INTEGRATION_GUIDE.md.
    """
    model_config = ConfigDict(extra="allow")

    sessionId: Optional[str] = None
    userId: Optional[str] = None
    exerciseType: str
    durationMinutes: float = Field(ge=0, le=600)
    repetitions: int = Field(default=0, ge=0)
    sets: int = Field(default=0, ge=0)
    intensity: str = Field(default="moderate")  # low | moderate | high
    caloriesBurned: Optional[float] = Field(default=None, ge=0)
    trainedMuscles: List[str] = Field(default_factory=list)
    formScore: Optional[float] = Field(default=None, ge=0, le=100)
    timestamp: Optional[str] = None


class WorkoutSessionOut(BaseModel):
    id: str
    user_id: Optional[str]
    exercise_type: str
    duration_minutes: float
    repetitions: int
    sets: int
    intensity: str
    calories_burned: Optional[float]
    trained_muscles: List[str]
    form_score: Optional[float]
    source: str
    extra_fields: Dict[str, Any] = {}
