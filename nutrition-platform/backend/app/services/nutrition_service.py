from sqlalchemy.orm import Session

from app.models.user import UserProfile
from app.models.workout import WorkoutSession
from app.providers.llm_provider import get_nutrition_provider
from app.providers.mock_provider import MockNutritionProvider
from app.services.personalization_service import personalize
from app.repositories.recommendation_repository import save_recommendation


def build_recommendation(
    db: Session,
    workout: WorkoutSession,
    profile: UserProfile | None,
    force_provider: str | None = None,
) -> dict:
    mistakes = workout.extra_fields.get("mistakes", []) if isinstance(workout.extra_fields, dict) else []

    rules_result = personalize(profile, workout, mistakes)

    diet_type = profile.diet_type if profile else "omnivore"
    dislikes = profile.dislikes.split(",") if profile and profile.dislikes else []
    allergies = profile.allergies.split(",") if profile and getattr(profile, "allergies", None) else []

    # Rich context so the LLM can reason over the user + the specific session,
    # not just spit out a generic "high protein" answer.
    context = {
        # Who is eating
        "name": profile.name if profile else None,
        "age": profile.age if profile else None,
        "weight_kg": profile.weight_kg if profile else None,
        "height_cm": profile.height_cm if profile else None,
        "goal": profile.goal if profile else "maintenance",
        "diet_type": diet_type,
        "allergies": allergies,
        "dislikes": dislikes,
        # What they just did
        "exercise_type": workout.exercise_type,
        "intensity": workout.intensity,
        "duration_minutes": workout.duration_minutes,
        "repetitions": workout.repetitions,
        "calories_burned": workout.calories_burned,
        "form_score": getattr(workout, "form_score", None),
        "mistakes": mistakes,
        # Rules-derived targets (LLM should respect these numeric targets)
        "protein_target_g": rules_result.protein_target_g,
    }

    provider = MockNutritionProvider() if force_provider == "mock" else get_nutrition_provider()
    meals = provider.generate_meals(context)
    # Honest source label:
    #   "mock"         -> MockNutritionProvider was used directly
    #   "llm"          -> LLM call succeeded and meals came from the LLM
    #   "llm_fallback" -> LLM was configured but its call failed; meals came from the mock fallback
    if isinstance(provider, MockNutritionProvider):
        provider_name = "mock"
    else:
        provider_name = getattr(provider, "last_source", "llm")

    explanation = (
        f"Built from a {workout.intensity}-intensity {workout.exercise_type} session "
        f"({workout.duration_minutes:g} min, {workout.repetitions} reps). "
        f"Protein target scales with your goal and this session's estimated load"
        + (f"; BMI band ({rules_result.bmi_band}) also factored in." if rules_result.bmi_band else ".")
    )

    response = {
        "sessionId": workout.id,
        "summary": rules_result.coaching_line,
        "workoutAnalysis": {
            "exerciseType": workout.exercise_type,
            "durationMinutes": workout.duration_minutes,
            "intensity": workout.intensity,
            "caloriesBurned": workout.calories_burned,
            "mistakesFlagged": mistakes,
        },
        "nutritionGoals": {
            "proteinPriority": rules_result.protein_priority,
            "hydrationPriority": rules_result.hydration_priority,
            "recoveryPriority": rules_result.recovery_priority,
        },
        "recommendations": meals,
        "hydration": f"{rules_result.hydration_l} L within the next few hours",
        "recoveryTips": _recovery_tips(rules_result, mistakes),
        "explanation": explanation,
        "provider": provider_name,
        "disclaimer": (
            "This is an automated fitness/nutrition guidance tool, not a medical or "
            "clinical recommendation. Estimated values (calories, macros) are "
            "approximations. Consult a qualified dietitian or doctor for "
            "individualized medical or nutritional advice."
        ),
    }

    save_recommendation(db, session_id=workout.id, user_id=workout.user_id, provider=provider_name, payload=response)
    return response


def _recovery_tips(rules_result, mistakes: list[str]) -> list[str]:
    tips = [f"Refuel window: {rules_result.refuel_window} post-session for best glycogen/protein uptake."]
    if rules_result.recovery_priority:
        tips.append("This session leaned recovery-priority — favor rest and easily digestible food today.")
    mistake_notes = {
        "elbow_flare": "Elbow flare was flagged — a lighter load next session will help form recover faster than nutrition alone.",
        "partial_rep": "Partial reps were flagged — often local muscular fatigue; prioritize the protein window above.",
        "asymmetry": "Arm asymmetry was flagged — treat the weaker side as a full-recovery day before training it again.",
    }
    for m in mistakes:
        if m in mistake_notes:
            tips.append(mistake_notes[m])
    return tips
