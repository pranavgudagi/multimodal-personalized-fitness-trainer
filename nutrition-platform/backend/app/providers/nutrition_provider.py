from abc import ABC, abstractmethod
from typing import Any, Dict


class NutritionProvider(ABC):
    """
    Anything that can turn (profile + workout + rule output) into a list
    of meal suggestions implements this. Swap providers via config —
    nothing else in the app needs to change.
    """

    @abstractmethod
    def generate_meals(self, context: Dict[str, Any]) -> list[dict]:
        """
        `context` contains: diet_type, goal, protein_target_g, intensity,
        exercise_type, mistakes, allergies, dislikes.
        Must return a list of dicts shaped like schemas.nutrition.MealItem.
        """
        raise NotImplementedError
