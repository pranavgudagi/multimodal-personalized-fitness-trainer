import random
from app.integrations.workout_data_adapter import WorkoutDataAdapter
from app.schemas.workout import WorkoutResultIn

_EXERCISES = {
    "Bicep Curl": (["Biceps", "Forearms"], 3.5),
    "Squat": (["Quadriceps", "Glutes", "Core"], 5.5),
    "Push-up": (["Pectorals", "Triceps", "Core"], 4.0),
    "Deadlift": (["Hamstrings", "Glutes", "Erector spinae"], 6.0),
    "Lunge": (["Quadriceps", "Glutes", "Hip stabilizers"], 4.5),
}
_INTENSITIES = ["low", "moderate", "high"]


class MockWorkoutAdapter(WorkoutDataAdapter):
    """Stands in for the real ML pipeline output until it's wired in."""

    def get_workout_result(self, weight_kg: float = 70, exercise: str | None = None, **kwargs) -> WorkoutResultIn:
        name = exercise or random.choice(list(_EXERCISES.keys()))
        muscles, met = _EXERCISES.get(name, (["General"], 4.0))
        duration = round(random.uniform(20, 45), 1)
        intensity = random.choice(_INTENSITIES)
        calories = round(met * weight_kg * (duration / 60) * 1.05, 1)

        return WorkoutResultIn(
            exerciseType=name,
            durationMinutes=duration,
            repetitions=random.randint(20, 80),
            sets=random.randint(3, 5),
            intensity=intensity,
            caloriesBurned=calories,
            trainedMuscles=muscles,
            formScore=round(random.uniform(60, 97), 1),
        )
