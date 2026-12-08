import os
import sys
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_nutrition.db")

from app.main import app  # noqa: E402

client = TestClient(app)
client.__enter__()  # triggers startup event (init_db) — TestClient only runs it as a context manager


@pytest.fixture(autouse=True, scope="module")
def cleanup():
    yield
    try:
        os.remove("test_nutrition.db")
    except FileNotFoundError:
        pass


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_profile():
    r = client.post("/api/users/profile", json={
        "name": "Test User", "age": 25, "weight_kg": 68, "height_cm": 172,
        "goal": "fat_loss", "diet_type": "vegan"
    })
    assert r.status_code == 200
    body = r.json()
    assert body["bmi"] is not None
    return body["id"]


def test_mock_workout_and_recommendation():
    profile_id = test_create_profile()
    w = client.post("/api/workouts/mock", params={"weight_kg": 68, "exercise": "Squat"})
    assert w.status_code == 200
    session_id = w.json()["id"]

    rec = client.post("/api/nutrition/recommend", json={"sessionId": session_id, "userId": profile_id})
    assert rec.status_code == 200
    body = rec.json()
    assert len(body["recommendations"]) == 3
    assert "disclaimer" in body
    assert body["workoutAnalysis"]["exerciseType"] == "Squat"


def test_recommend_missing_session_returns_404():
    r = client.post("/api/nutrition/recommend", json={"sessionId": "does-not-exist"})
    assert r.status_code == 404


def test_integration_endpoint_requires_key():
    r = client.post("/api/integration/workout-result", json={
        "exerciseType": "Bicep Curl", "durationMinutes": 30, "intensity": "high"
    })
    assert r.status_code == 401


def test_integration_endpoint_accepts_extra_fields():
    r = client.post(
        "/api/integration/workout-result",
        headers={"X-Integration-Key": "dev-local-key"},
        json={
            "exerciseType": "Bicep Curl", "durationMinutes": 30, "intensity": "high",
            "mistakes": ["elbow_flare"], "someFutureField": 42,
        },
    )
    assert r.status_code == 200
    assert r.json()["extra_fields"]["mistakes"] == ["elbow_flare"]
    assert r.json()["extra_fields"]["someFutureField"] == 42


def test_invalid_workout_values_rejected():
    r = client.post("/api/workouts", json={
        "exerciseType": "Bicep Curl", "durationMinutes": -5, "intensity": "high"
    })
    assert r.status_code == 422
