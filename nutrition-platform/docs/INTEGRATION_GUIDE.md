# Integration Guide — Connecting the Real ML Pipeline

This is the only document the vision/EMG team needs to read to plug in.

## The one thing to change
Nothing in this app. Your pipeline just needs to `POST` its result to one endpoint.

## Step-by-step

1. **Start the nutrition backend** (see root `README.md`), or point at wherever
   it's deployed.

2. **Set a shared secret.** In `backend/.env`, set `INTEGRATION_API_KEY` to
   something both sides know. Your pipeline sends it as a header.

3. **After each inference run**, POST the result:

```python
import requests

payload = {
    "sessionId": session_id,           # optional — server generates one if omitted
    "userId": user_id,                 # optional
    "exerciseType": predicted_class,    # from inference.py's `predicted`
    "durationMinutes": session_duration_min,
    "repetitions": rep_count,
    "sets": set_count,
    "intensity": intensity_label,       # "low" | "moderate" | "high"
    "caloriesBurned": estimated_calories,
    "trainedMuscles": muscle_list,
    "formScore": form_score,            # from confidence / reconstruction-error mapping
    "timestamp": timestamp_iso,

    # Anything else your pipeline produces — mistake flags, reconstruction
    # error, per-mistake F1 context, etc. — can be added here freely.
    # It's preserved and available to the nutrition rules layer without
    # needing to touch this app's schemas.
    "mistakes": mistake_list,           # e.g. ["elbow_flare", "partial_rep"]
    "formError": reconstruction_mse,
}

resp = requests.post(
    "http://nutrition-service-host:8000/api/integration/workout-result",
    json=payload,
    headers={"X-Integration-Key": "your-shared-secret"},
    timeout=5,
)
resp.raise_for_status()
session_id = resp.json()["id"]
```

4. **Trigger a recommendation** (either the pipeline does this too, or the
   frontend does it automatically when the user lands on `/dashboard`):

```python
requests.post(
    "http://nutrition-service-host:8000/api/nutrition/recommend",
    json={"sessionId": session_id, "userId": user_id},
)
```

That's the entire integration surface. No changes needed to:
- The React frontend (it already calls `/api/nutrition/recommend` — it doesn't
  care whether the underlying workout came from mock, manual, or the real model).
- The rules engine (it reads whatever's in `WorkoutSession`, including anything
  in `extra_fields`).
- The database schema (JSON columns absorb new fields automatically).

## What if the pipeline adds a new field later?
It just works. `WorkoutResultIn` uses Pydantic's `extra="allow"`, so any new key
in the JSON body is accepted, persisted into `extra_fields`, and available to
`nutrition_service.py` if you choose to read it (see how `mistakes` is already
read there as an example). No schema migration, no route change.

## What if the pipeline needs a *new formally-typed* field
(e.g. something the rules engine should always expect)? Add it to
`app/schemas/workout.py::WorkoutResultIn` and, if it should persist as its own
column rather than living in `extra_fields`, add it to
`app/models/workout.py::WorkoutSession` + a small repository update. Everything
else (API routes, frontend, tests) is unaffected.

## Auth note
The current auth is a single shared header key
(`X-Integration-Key`), suitable for an internal pipeline call. If the pipeline
runs on a different trust boundary (e.g. public internet), swap this for proper
service-to-service auth (mTLS, signed JWT, etc.) — the check lives in one place:
`app/api/integration.py::_check_key`.
