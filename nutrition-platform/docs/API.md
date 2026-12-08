# API Reference

Base URL (local dev): `http://localhost:8000`
Interactive docs: `http://localhost:8000/docs` (Swagger, auto-generated)

All endpoints return JSON. Errors return `{"detail": "message"}` with an
appropriate HTTP status — the API never leaks stack traces (see
`app/main.py`'s global exception handler).

---

## GET /api/health
```json
200 → { "status": "ok" }
```

---

## POST /api/users/profile
Request:
```json
{
  "name": "Hasan",
  "age": 24,
  "weight_kg": 70,
  "height_cm": 175,
  "goal": "muscle_gain",
  "diet_type": "vegetarian",
  "allergies": [],
  "dislikes": ["mushrooms"]
}
```
Response `200`:
```json
{
  "id": "a92aed66-...",
  "name": "Hasan",
  "age": 24,
  "weight_kg": 70.0,
  "height_cm": 175.0,
  "goal": "muscle_gain",
  "diet_type": "vegetarian",
  "allergies": [],
  "dislikes": ["mushrooms"],
  "bmi": 22.9
}
```

## GET /api/users/profile/{id}
Same shape as above. `404` if not found.

---

## POST /api/workouts
Manual workout entry. Body is the standardized contract (see below).
Response `200`: the persisted `WorkoutSessionOut`.

## POST /api/workouts/mock?weight_kg=70&exercise=Squat
Generates a plausible session without any real model. `exercise` is optional
(random if omitted). Response `200`: `WorkoutSessionOut`.

## GET /api/workouts/{id}
`200` → `WorkoutSessionOut`, `404` if not found.

## GET /api/workouts?user_id=...
`200` → list of `WorkoutSessionOut`, most recent first (optional `user_id` filter).

---

## POST /api/nutrition/recommend
Request:
```json
{ "sessionId": "6fdf3634-...", "userId": "a92aed66-...", "forceProvider": null }
```
`forceProvider` is optional (`"mock"` to force rule-based even if an LLM is
configured — useful for testing/demoing).

Response `200` (stable schema — the frontend depends on this shape, not on raw
LLM text):
```json
{
  "sessionId": "6fdf3634-...",
  "summary": "Prioritize a calorie surplus today — aim to eat above your maintenance level.",
  "workoutAnalysis": {
    "exerciseType": "Bicep Curl",
    "durationMinutes": 35,
    "intensity": "high",
    "caloriesBurned": 280,
    "mistakesFlagged": ["elbow_flare"]
  },
  "nutritionGoals": {
    "proteinPriority": true,
    "hydrationPriority": true,
    "recoveryPriority": true
  },
  "recommendations": [
    {
      "meal": "Paneer + lentil bowl",
      "reason": "Fast-digesting protein within the post-workout refuel window.",
      "protein": "22g protein",
      "carbohydrates": "18g",
      "fat": "10g",
      "calories": "~260 kcal"
    }
  ],
  "hydration": "2.62 L within the next few hours",
  "recoveryTips": [
    "Refuel window: 0–30 min post-session for best glycogen/protein uptake.",
    "Elbow flare was flagged — a lighter load next session will help form recover faster than nutrition alone."
  ],
  "explanation": "Built from a high-intensity Bicep Curl session (35 min, 48 reps)...",
  "provider": "mock",
  "disclaimer": "This is an automated fitness/nutrition guidance tool, not a medical or clinical recommendation. ..."
}
```
`404` if the session doesn't exist yet — generate/submit a workout first.

## GET /api/nutrition/{sessionId}
Returns the most recently generated recommendation for that session (`404` if none yet).

---

## POST /api/integration/workout-result
**This is the endpoint your ML pipeline calls.** Requires header
`X-Integration-Key: <value from .env INTEGRATION_API_KEY>`.

Request:
```json
{
  "sessionId": "optional-caller-supplied-id",
  "userId": "optional-user-id",
  "exerciseType": "Bicep Curl",
  "durationMinutes": 35,
  "repetitions": 48,
  "sets": 4,
  "intensity": "high",
  "caloriesBurned": 280,
  "trainedMuscles": ["Biceps", "Forearms"],
  "formScore": 72,
  "timestamp": "2026-08-09T12:00:00Z",

  "mistakes": ["elbow_flare", "partial_rep"]
}
```
Note `mistakes` above is **not** a formally declared field — it's accepted anyway
because the schema uses `extra="allow"`, and it's preserved in `extra_fields` and
picked up by the recommendation engine's recovery-tips logic. This is the
extensibility mechanism required by the brief: future model versions (EMG fields,
new mistake types, etc.) don't require a schema change here.

Response `200`: `WorkoutSessionOut` — same shape as `/api/workouts`. Use the
returned `id` to immediately call `/api/nutrition/recommend`.

`401` if the `X-Integration-Key` header is missing/wrong.

---

## Field validation
All numeric fields are range-checked (e.g. `durationMinutes` 0–600,
`formScore` 0–100). Invalid values return `422` with details on which field failed.
