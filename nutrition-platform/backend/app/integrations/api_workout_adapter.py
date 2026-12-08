from app.integrations.workout_data_adapter import WorkoutDataAdapter
from app.schemas.workout import WorkoutResultIn


class ApiWorkoutAdapter(WorkoutDataAdapter):
    """
    Used by POST /api/integration/workout-result. The ML pipeline calls
    that endpoint with a WorkoutResultIn-shaped JSON body; this adapter
    just normalizes/passes it through so the rest of the system treats it
    identically to mock or manual input.
    """

    def get_workout_result(self, payload: dict | None = None, **kwargs) -> WorkoutResultIn:
        if payload is None:
            raise ValueError("ApiWorkoutAdapter requires a payload")
        return WorkoutResultIn(**payload)
