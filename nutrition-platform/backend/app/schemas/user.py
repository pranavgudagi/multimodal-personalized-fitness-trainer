from typing import Optional, List
from pydantic import BaseModel, Field


class UserProfileIn(BaseModel):
    name: str = ""
    age: Optional[int] = Field(default=None, ge=10, le=100)
    weight_kg: Optional[float] = Field(default=None, gt=0, le=400)
    height_cm: Optional[float] = Field(default=None, gt=0, le=260)
    goal: str = Field(default="maintenance")  # muscle_gain | fat_loss | maintenance | endurance
    diet_type: str = Field(default="omnivore")  # omnivore | vegetarian | vegan | high_protein_veg
    allergies: List[str] = Field(default_factory=list)
    dislikes: List[str] = Field(default_factory=list)


class UserProfileOut(UserProfileIn):
    id: str
    bmi: Optional[float] = None
