"""
vision_service/main.py
======================
Real-time bicep-curl form checker exposed over WebSocket to a browser.

Wraps the same MediaPipe + ONNX pipeline that live_trainer.py uses on the
desktop, so the model, thresholds, and rules are identical -- no
re-training, no re-calibration.

Message protocol
----------------
Client -> Server (JSON text, control):
  {"type": "start", "user_id": "...", "weight_kg": 70}
  {"type": "complete"}

Client -> Server (binary):
  Raw JPEG bytes of one webcam frame.

Server -> Client (JSON text, one per frame received):
  {"type": "frame",
   "landmarks_2d": [[x, y, visibility] * 33] | null,   # for canvas overlay
   "phase": "EXTENDED" | "CONTRACTED" | "WAITING",
   "avg_ang": 90.0 | null,
   "rep_count": 3,        # only GOOD reps
   "attempts": 4}         # every completed rep, good or bad

Server -> Client on rep completion (extra message):
  {"type": "rep", "rep_count": 4, "attempts": 5,
   "verdict": "GOOD" | "FORM ISSUE",
   "issues": [...], "diag": {...}, "counted": true|false}

Server -> Client on session complete:
  {"type": "session_complete", "workout": {...from nutrition backend...}}

Server -> Client on error:
  {"type": "error", "message": "..."}

Wrong reps are SILENT-NOT-COUNTED: verdict=FORM ISSUE => rep_count stays,
attempts increments, and the UI is expected to flash the mistake for a
couple of seconds without incrementing the visible counter.
"""

import json
import logging
import os
import sys
import time
from collections import deque
from pathlib import Path

import cv2
import httpx
import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

# ----- Paths + config -----
VISION_ROOT = Path(__file__).parent
CAPSTONE_ROOT = VISION_ROOT.parent
MODELS_DIR = CAPSTONE_ROOT / "models"
SRC_DIR = CAPSTONE_ROOT / "src"
sys.path.insert(0, str(SRC_DIR))
from pose_utils import (  # noqa: E402
    landmarks_to_array,
    make_pose_model,
    normalize_pose,
    remap_33_to_17,
)

NUTRITION_URL = os.environ.get("NUTRITION_URL", "http://localhost:8000")
INTEGRATION_KEY = os.environ.get("INTEGRATION_API_KEY", "dev-local-key")
FRAME_MAX_BYTES = 2_000_000  # sanity cap per JPEG

# ----- Pipeline constants (must match live_trainer.py) -----
WINDOW_SIZE = 60
N_JOINTS = 17
N_COORDS = 3
N_FEATURES = N_JOINTS * N_COORDS
CONTRACTION_ANGLE = 90
EXTENSION_ANGLE = 130
# Compendium of Physical Activities: bicep curl / light-moderate resistance ~ 3.5 MET.
BICEP_CURL_MET = 3.5


# ----- Metric helpers (kept in sync with live_trainer.py & calibrate_rules.py) -----
def angle_2d(a, b, c):
    a, b, c = a[:2], b[:2], c[:2]
    ba = a - b
    bc = c - b
    cos = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def metric_shoulder_angle(window):
    # PEAK across window, averaged across arms (matches Phase-1 fix).
    r_ang = [angle_2d(window[t, 1], window[t, 14], window[t, 15]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 4], window[t, 11], window[t, 12]) for t in range(len(window))]
    return float((max(r_ang) + max(l_ang)) / 2)


def metric_elbow_angle_range(window):
    r_ang = [angle_2d(window[t, 14], window[t, 15], window[t, 16]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 11], window[t, 12], window[t, 13]) for t in range(len(window))]
    return float((max(r_ang) - min(r_ang) + max(l_ang) - min(l_ang)) / 2)


def metric_max_asymmetry(window):
    r_ang = [angle_2d(window[t, 14], window[t, 15], window[t, 16]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 11], window[t, 12], window[t, 13]) for t in range(len(window))]
    return float(max(abs(r - l) for r, l in zip(r_ang, l_ang)))


def classify_window(window, ae_sess, ae_input, ae_thresh, rules):
    win_flat = window.reshape(1, WINDOW_SIZE, N_FEATURES).astype(np.float32)
    recon = ae_sess.run(None, {ae_input: win_flat})[0]
    ae_err = float(((win_flat - recon) ** 2).mean())

    shoulder = metric_shoulder_angle(window)
    elbow_range = metric_elbow_angle_range(window)
    asym = metric_max_asymmetry(window)

    issues = []
    if shoulder > rules["elbow_flare"]["threshold"]:
        issues.append("Keep elbows tucked in")
    if elbow_range < rules["partial_rep"]["threshold"]:
        issues.append("Use full range of motion")
    if asym > rules["asymmetric"]["threshold"]:
        issues.append("Move both arms together")

    diag = {
        "ae_err": round(ae_err, 4),
        "shoulder_ang": round(shoulder, 1),
        "elbow_range": round(elbow_range, 1),
        "asym": round(asym, 1),
    }

    if issues:
        return "FORM ISSUE", issues, diag
    if ae_err >= ae_thresh:
        return "FORM ISSUE", ["motion pattern off"], diag
    return "GOOD", [], diag


class RepCounter:
    """
    State machine mirrors live_trainer.RepCounter -- but this class does NOT
    increment any counter itself. It only fires `rep_just_completed` on the
    extension transition; the caller decides whether that rep counts (silent-
    not-counted rule: only GOOD verdicts increment).
    """

    def __init__(self):
        self.phase = "WAITING"
        self.rep_just_completed = False
        self._pending_frame = -999

    def update(self, avg_elbow_angle, frame_idx):
        self.rep_just_completed = False
        if avg_elbow_angle > EXTENSION_ANGLE:
            if self.phase == "CONTRACTED":
                if frame_idx - self._pending_frame > 15:
                    self._pending_frame = frame_idx
                    self.rep_just_completed = True
            self.phase = "EXTENDED"
        elif avg_elbow_angle < CONTRACTION_ANGLE:
            self.phase = "CONTRACTED"


# Free-text on-screen messages -> canonical labels the nutrition API expects.
ISSUE_LABEL_MAP = {
    "Keep elbows tucked in": "elbow_flare",
    "Use full range of motion": "partial_rep",
    "Move both arms together": "asymmetric",
    "motion pattern off": "form_anomaly",
}


# ----- App setup -----
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("vision")

app = FastAPI(title="Bicep-curl vision service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

log.info("Loading ONNX autoencoder + rule thresholds from %s ...", MODELS_DIR)
_ae_sess = ort.InferenceSession(str(MODELS_DIR / "autoencoder.onnx"))
_ae_input = _ae_sess.get_inputs()[0].name
_ae_thresh = json.load(open(MODELS_DIR / "threshold.json"))["chosen_threshold"]
_rules = json.load(open(MODELS_DIR / "rule_thresholds.json"))
log.info(
    "Loaded. AE threshold=%.4f  rule thresholds=%s",
    _ae_thresh,
    {k: round(v["threshold"], 2) for k, v in _rules.items()},
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "ae_threshold": _ae_thresh,
        "rules": {
            k: {"metric": v["metric"], "threshold": v["threshold"]}
            for k, v in _rules.items()
        },
        "nutrition_url": NUTRITION_URL,
    }


def _build_workout_payload(session):
    """Derive the fields the nutrition backend's integration endpoint expects."""
    now = time.time()
    duration_s = max(0.0, now - (session["started_at"] or now))
    duration_min = round(duration_s / 60.0, 2)
    hours = duration_s / 3600.0
    weight = session.get("weight_kg") or 70.0
    calories = round(BICEP_CURL_MET * weight * hours, 1)

    scores = session.get("form_scores") or []
    form_score = int(round(sum(scores) / len(scores))) if scores else 100

    reps = session["rep_count"]
    if reps >= 45:
        intensity = "high"
    elif reps >= 20:
        intensity = "moderate"
    else:
        intensity = "low"

    return {
        "userId": session.get("user_id"),
        "exerciseType": "Bicep Curl",
        "durationMinutes": duration_min,
        "repetitions": reps,
        "attempts": session.get("attempts", 0),
        "sets": 1,
        "intensity": intensity,
        "caloriesBurned": calories,
        "trainedMuscles": ["Biceps", "Forearms"],
        "formScore": form_score,
        "mistakes": session.get("mistakes", []),
    }


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    pose_model = make_pose_model(model_complexity=1)
    log.info("WS connected")

    session = {
        "started": False,
        "user_id": None,
        "weight_kg": 70.0,
        "started_at": None,
        "rep_count": 0,   # only correct reps
        "attempts": 0,    # every completed rep
        "mistakes": [],   # canonical labels, deduped
        "form_scores": [],
    }
    pose_buffer = deque(maxlen=WINDOW_SIZE)
    rep_counter = RepCounter()
    frame_idx = 0

    try:
        while True:
            msg = await ws.receive()

            # ---- Text control message ----
            if msg.get("text") is not None:
                try:
                    data = json.loads(msg["text"])
                except Exception:
                    await ws.send_json({"type": "error", "message": "bad json control message"})
                    continue

                mtype = data.get("type")

                if mtype == "start":
                    session.update({
                        "started": True,
                        "user_id": data.get("user_id"),
                        "weight_kg": float(data.get("weight_kg") or 70),
                        "started_at": time.time(),
                        "rep_count": 0,
                        "attempts": 0,
                        "mistakes": [],
                        "form_scores": [],
                    })
                    pose_buffer.clear()
                    rep_counter = RepCounter()
                    frame_idx = 0
                    log.info(
                        "Session started (user_id=%s, weight_kg=%.1f)",
                        session["user_id"], session["weight_kg"],
                    )
                    await ws.send_json({"type": "started"})

                elif mtype == "complete":
                    payload = _build_workout_payload(session)
                    log.info("Session complete. Payload: %s", payload)
                    try:
                        async with httpx.AsyncClient(timeout=8.0) as client:
                            resp = await client.post(
                                f"{NUTRITION_URL}/api/integration/workout-result",
                                json=payload,
                                headers={"X-Integration-Key": INTEGRATION_KEY},
                            )
                            resp.raise_for_status()
                            workout = resp.json()
                        await ws.send_json({"type": "session_complete", "workout": workout})
                    except Exception as exc:
                        log.exception("POST to nutrition backend failed")
                        await ws.send_json({"type": "error", "message": f"nutrition backend: {exc}"})
                    break  # session is over -- close after send

                else:
                    await ws.send_json({"type": "error", "message": f"unknown control type: {mtype!r}"})

            # ---- Binary frame ----
            elif msg.get("bytes") is not None:
                if not session["started"]:
                    continue  # ignore frames received before 'start'

                jpeg_bytes = msg["bytes"]
                if not jpeg_bytes or len(jpeg_bytes) > FRAME_MAX_BYTES:
                    continue

                arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
                frame_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if frame_bgr is None:
                    continue

                # CRITICAL: match live_trainer.py exactly -- it does cv2.flip(frame, 1)
                # before MediaPipe. Training data was extracted with the same flip, so
                # anatomical left/right landmark indices only line up with the model's
                # expectations if we mirror here too. Without this, r_ang/l_ang swap
                # across frames and the asymmetric rule fires nonstop.
                frame_bgr = cv2.flip(frame_bgr, 1)

                # Run MediaPipe once, extract both raw landmarks (for UI overlay)
                # AND normalized 17-joint pose (for the pipeline).
                rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                rgb.flags.writeable = False
                results = pose_model.process(rgb)

                landmarks_2d = None
                avg_ang = None

                if results.pose_landmarks:
                    landmarks_2d = [
                        [round(float(lm.x), 4), round(float(lm.y), 4), round(float(lm.visibility), 3)]
                        for lm in results.pose_landmarks.landmark
                    ]
                    mp_arr = landmarks_to_array(results.pose_landmarks.landmark)
                    mp_xyz = mp_arr[:, :3]
                    h36m = remap_33_to_17(mp_xyz)
                    normalized = normalize_pose(h36m)
                    if normalized is not None:
                        pose_buffer.append(normalized)
                        r_ang = angle_2d(normalized[14], normalized[15], normalized[16])
                        l_ang = angle_2d(normalized[11], normalized[12], normalized[13])
                        avg_ang = (r_ang + l_ang) / 2
                        rep_counter.update(avg_ang, frame_idx)

                # Rep completion => classify + apply silent-not-counted rule.
                if rep_counter.rep_just_completed and len(pose_buffer) == WINDOW_SIZE:
                    window = np.stack(list(pose_buffer), axis=0)
                    verdict, issues, diag = classify_window(
                        window, _ae_sess, _ae_input, _ae_thresh, _rules
                    )
                    session["attempts"] += 1
                    # Form score: 100 when reconstruction is perfect, decays as ae_err rises.
                    fs = max(0.0, min(100.0, 100.0 * (1.0 - diag["ae_err"] / (_ae_thresh + 1e-8))))
                    session["form_scores"].append(fs)

                    counted = verdict == "GOOD"
                    if counted:
                        session["rep_count"] += 1
                    else:
                        for issue_msg in issues:
                            label = ISSUE_LABEL_MAP.get(issue_msg)
                            if label and label not in session["mistakes"]:
                                session["mistakes"].append(label)

                    await ws.send_json({
                        "type": "rep",
                        "rep_count": session["rep_count"],
                        "attempts": session["attempts"],
                        "verdict": verdict,
                        "issues": issues,
                        "diag": diag,
                        "counted": counted,
                    })

                await ws.send_json({
                    "type": "frame",
                    "landmarks_2d": landmarks_2d,
                    "phase": rep_counter.phase,
                    "avg_ang": None if avg_ang is None else round(avg_ang, 1),
                    "rep_count": session["rep_count"],
                    "attempts": session["attempts"],
                })
                frame_idx += 1

            elif msg.get("type") == "websocket.disconnect":
                break

    except WebSocketDisconnect:
        log.info("WS disconnected")
    except Exception:
        log.exception("Unexpected error in WS handler")
    finally:
        try:
            pose_model.close()
        except Exception:
            pass
        try:
            await ws.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
