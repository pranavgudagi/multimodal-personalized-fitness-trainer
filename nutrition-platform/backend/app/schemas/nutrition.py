from typing import Optional, List
from pydantic import BaseModel


class RecommendationRequest(BaseModel):
    sessionId: str
    userId: Optional[str] = None
    forceProvider: Optional[str] = None  # "mock" | "llm" — override for testing


class MealItem(BaseModel):
    meal: str
    reason: str
    protein: str
    carbohydrates: str
    fat: str
    calories: str


class WorkoutAnalysis(BaseModel):
    exerciseType: str
    durationMinutes: float
    intensity: str
    caloriesBurned: Optional[float] = None
    mistakesFlagged: List[str] = []


class NutritionGoals(BaseModel):
    proteinPriority: bool
    hydrationPriority: bool
    recoveryPriority: bool


class RecommendationResponse(BaseModel):
    sessionId: str
    summary: str
    workoutAnalysis: WorkoutAnalysis
    nutritionGoals: NutritionGoals
    recommendations: List[MealItem]
    hydration: str
    recoveryTips: List[str]
    explanation: str
    provider: str  # "mock" | "llm"
    disclaimer: str = (
        "This is an automated fitness/nutrition guidance tool, not a medical "
        "or clinical recommendation. Estimated values (calories, macros) are "
        "approximations. Consult a qualified dietitian or doctor for "
        "individualized medical or nutritional advice."
    )
