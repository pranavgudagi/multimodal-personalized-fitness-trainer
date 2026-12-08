from abc import ABC, abstractmethod
from app.schemas.workout import WorkoutResultIn


class WorkoutDataAdapter(ABC):
    """
    Contract every workout data source implements (mock generator, manual
    form input, or the real ML pipeline's API call). Nothing downstream
    (NutritionService, providers, frontend) should ever know which one
    produced a given WorkoutResultIn — that's the whole point of this file.
    """

    @abstractmethod
    def get_workout_result(self, **kwargs) -> WorkoutResultIn:
        raise NotImplementedError
