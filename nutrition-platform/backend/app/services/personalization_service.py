from app.rules.rules_engine import apply_rules, PersonalizationResult
from app.models.user import UserProfile
from app.models.workout import WorkoutSession


def personalize(profile: UserProfile | None, workout: WorkoutSession, mistakes: list[str] | None = None) -> PersonalizationResult:
    weight = (profile.weight_kg if profile and profile.weight_kg else 70)
    height = profile.height_cm if profile else None
    goal = profile.goal if profile else "maintenance"

    return apply_rules(
        weight_kg=weight,
        height_cm=height,
        goal=goal,
        intensity=workout.intensity,
        duration_minutes=workout.duration_minutes,
        form_score=workout.form_score,
        mistakes=mistakes or [],
    )
