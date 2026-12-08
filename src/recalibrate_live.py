"""
recalibrate_live.py
--------------------
Recalibrate the autoencoder's reconstruction threshold using LIVE webcam data.

Why: the model was trained on phone-recorded videos, but inference happens on
the laptop webcam. Different camera = different joint statistics = different
reconstruction errors. The training-set threshold doesn't apply.

Process:
  1. Open webcam
  2. You do N correct simultaneous bicep curls
  3. Script records reconstruction error for each completed rep
  4. New threshold = mean + 2*std of those live errors
  5. Saves updated threshold.json

Run this ONCE per setup (per webcam, per room). After recalibration, run
live_trainer.py normally and false alarms should drop.
"""

import json
from collections import deque
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
import mediapipe as mp

import sys
sys.path.insert(0, str(Path(__file__).parent))
from pose_utils import make_pose_model, process_frame


PROJECT_ROOT = Path(__file__).parent.parent
MODELS_DIR   = PROJECT_ROOT / "models"

WINDOW_SIZE = 60
N_FEATURES  = 17 * 3
CONTRACTION_ANGLE = 90
EXTENSION_ANGLE   = 130

NUM_CALIBRATION_REPS = 10   # how many correct reps to collect


def angle_2d(a, b, c):
    a, b, c = a[:2], b[:2], c[:2]
    ba = a - b; bc = c - b
    cos = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def main():
    print("=" * 60)
    print("LIVE THRESHOLD RECALIBRATION")
    print("=" * 60)
    print(f"You will do {NUM_CALIBRATION_REPS} CORRECT simultaneous bicep curls.")
    print("The script will measure their reconstruction errors and set a new")
    print("threshold appropriate for your webcam setup.")
    print()
    print("Tips:")
    print("  - Both arms moving together")
    print("  - Full range of motion")
    print("  - Controlled tempo")
    print("  - Stay in frame (head to thighs visible)")
    print()
    print("Loading model + opening webcam...")

    sess = ort.InferenceSession(str(MODELS_DIR / "autoencoder.onnx"))
    input_name = sess.get_inputs()[0].name

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: Could not open webcam.")
        return

    pose_model = make_pose_model(model_complexity=1)
    pose_buffer = deque(maxlen=WINDOW_SIZE)

    mp_drawing = mp.solutions.drawing_utils
    mp_pose    = mp.solutions.pose

    # Rep tracking state
    phase = "WAITING"
    rep_count = 0
    last_rep_frame = -999
    frame_idx = 0
    recorded_errors = []

    print("Press SPACE when ready to start, Q to quit early.")
    started = False

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = pose_model.process(rgb)

        avg_ang = None
        if results.pose_landmarks and started:
            normalized = process_frame(pose_model, frame)
            if normalized is not None:
                pose_buffer.append(normalized)
                r_ang = angle_2d(normalized[14], normalized[15], normalized[16])
                l_ang = angle_2d(normalized[11], normalized[12], normalized[13])
                avg_ang = (r_ang + l_ang) / 2

                # Phase machine
                if avg_ang > EXTENSION_ANGLE:
                    if phase == "CONTRACTED" and frame_idx - last_rep_frame > 15:
                        # Completed a rep
                        if len(pose_buffer) == WINDOW_SIZE:
                            window = np.stack(list(pose_buffer), axis=0)
                            window_flat = window.reshape(1, WINDOW_SIZE, N_FEATURES).astype(np.float32)
                            recon = sess.run(None, {input_name: window_flat})[0]
                            err = float(((window_flat - recon) ** 2).mean())
                            recorded_errors.append(err)
                            rep_count += 1
                            last_rep_frame = frame_idx
                            print(f"  Rep {rep_count}/{NUM_CALIBRATION_REPS}: err = {err:.4f}")
                    phase = "EXTENDED"
                elif avg_ang < CONTRACTION_ANGLE:
                    phase = "CONTRACTED"

        if results.pose_landmarks:
            mp_drawing.draw_landmarks(
                frame, results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=mp_drawing.DrawingSpec(color=(0, 255, 255), thickness=2, circle_radius=3),
                connection_drawing_spec=mp_drawing.DrawingSpec(color=(255, 255, 0), thickness=2),
            )

        # HUD
        status = "RECORDING" if started else "PRESS SPACE TO START"
        cv2.putText(frame, status, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.putText(frame, f"Reps: {rep_count}/{NUM_CALIBRATION_REPS}", (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        if avg_ang is not None:
            cv2.putText(frame, f"Angle: {avg_ang:.0f}  Phase: {phase}", (10, 110),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 2)

        cv2.imshow("Live Recalibration", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            print("Quit by user.")
            break
        elif key == ord(" "):
            started = True
            print("Recording started. Do your reps!")

        frame_idx += 1

        if rep_count >= NUM_CALIBRATION_REPS:
            print()
            print("All reps recorded. Closing webcam...")
            break

    cap.release()
    pose_model.close()
    cv2.destroyAllWindows()

    if len(recorded_errors) < 5:
        print(f"\nOnly {len(recorded_errors)} reps recorded. Need at least 5. Aborting.")
        return

    errors = np.array(recorded_errors)
    print()
    print("=" * 60)
    print("CALIBRATION RESULTS")
    print("=" * 60)
    print(f"Reps recorded     : {len(errors)}")
    print(f"Error mean        : {errors.mean():.4f}")
    print(f"Error std         : {errors.std():.4f}")
    print(f"Error min - max   : {errors.min():.4f} - {errors.max():.4f}")
    print()

    new_threshold = float(errors.mean() + 2 * errors.std())
    print(f"NEW THRESHOLD: {new_threshold:.4f}  (mean + 2*std on live data)")

    # Update threshold.json
    old = json.load(open(MODELS_DIR / "threshold.json"))
    old["live_calibration"] = {
        "n_reps_recorded": len(errors),
        "error_mean": float(errors.mean()),
        "error_std":  float(errors.std()),
        "error_min":  float(errors.min()),
        "error_max":  float(errors.max()),
        "errors":     [float(e) for e in errors],
    }
    old["previous_threshold"] = old["chosen_threshold"]
    old["chosen_threshold"] = new_threshold
    old["chosen_strategy"] = "mean + 2*std on LIVE webcam data"

    with open(MODELS_DIR / "threshold.json", "w") as f:
        json.dump(old, f, indent=2)

    print(f"\nSaved updated threshold to {MODELS_DIR / 'threshold.json'}")
    print(f"Previous threshold: {old['previous_threshold']:.4f}")
    print(f"New threshold     : {new_threshold:.4f}")


if __name__ == "__main__":
    main()