# Architecture

## Data flow (matches the brief's required flow exactly)

```
ML Model (or Mock / Manual input)
        │
        ▼
Adapter layer  (integrations/: mock_workout_adapter.py, api_workout_adapter.py)
        │
        ▼
Nutrition Backend  (FastAPI routes in api/)
        │
        ▼
Recommendation Engine
   ├─ rules/rules_engine.py        (deterministic: BMI, goal, intensity → protein/hydration/coaching)
   └─ providers/ (mock_provider.py | llm_provider.py)  (meal generation, LLM optional w/ fallback)
        │
        ▼
services/nutrition_service.py  (assembles the stable response schema, persists it)
        │
        ▼
Frontend (React) — never talks to the model, only to this backend's REST API
```

## Backend layers and why each exists

| Layer | Responsibility | Why separated |
|---|---|---|
| `api/` | HTTP routing, request/response validation only | Keeps transport concerns out of business logic |
| `schemas/` | Pydantic request/response contracts | Single source of truth for the JSON shape; used for validation + docs |
| `models/` | SQLAlchemy ORM tables | Persistence shape, independent of API shape |
| `repositories/` | Raw DB reads/writes | Swappable persistence (SQLite → Postgres) without touching services |
| `services/` | Orchestration/business logic | Where `nutrition_service`, `personalization_service`, `workout_service` live — not in routes, not in React |
| `integrations/` | Workout data adapters (mock/API) | The "flexible model integration" layer — a `WorkoutDataAdapter` interface with three implementations |
| `providers/` | Nutrition content generation | `NutritionProvider` interface — mock (deterministic) vs. LLM (with fallback) |
| `rules/` | Deterministic personalization + tunable coefficients | Kept separate so rules can be edited without touching any of the above |

## Frontend structure

```
src/
  api/client.js          single fetch wrapper — the ONLY place that calls the backend
  state/SessionContext.jsx  shared profile/workout/recommendation state (localStorage-backed)
  components/             NavBar, Card/Stat/Loading/Empty/Error primitives, WorkoutSummaryCard, MealCard
  pages/
    Landing.jsx
    Profile.jsx           → POST /api/users/profile
    WorkoutSummary.jsx     → POST /api/workouts/mock | POST /api/workouts  (mock vs manual mode)
    Dashboard.jsx          → POST /api/nutrition/recommend  (the "nutrition report")
    History.jsx            locally cached session history
    Settings.jsx            backend health check, local data reset
```

The frontend never imports anything from the ML pipeline and never calls it —
it only ever talks to `VITE_API_BASE_URL`.

## Database schema

```
user_profiles
  id (pk), name, age, weight_kg, height_cm, goal, diet_type, allergies, dislikes, created_at

workout_sessions
  id (pk), user_id, exercise_type, duration_minutes, repetitions, sets, intensity,
  calories_burned, trained_muscles (json), form_score, source (manual|mock|api),
  extra_fields (json) ← absorbs any field a future model version adds, created_at

nutrition_recommendations
  id (pk), session_id, user_id, provider (mock|llm), payload (json, the full
  stable response object), created_at
```

`extra_fields` is the extensibility mechanism required by the brief: a future
model version can add e.g. `"mistakes": ["elbow_flare"]` or EMG-derived fields,
and they're accepted, stored, and available to the rules layer without any schema
migration or breaking change (see `WorkoutResultIn` using `extra="allow"`).

## Why SQLite
Per the brief, SQLite is used for local dev; the database layer is fully isolated
in `repositories/` and `db.py` so swapping to Postgres later is a one-line
`DATABASE_URL` change plus (if desired) a `psycopg2`/`asyncpg` driver swap — no
service or route code changes.
