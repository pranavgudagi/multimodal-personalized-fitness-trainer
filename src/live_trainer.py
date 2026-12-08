"""
live_trainer.py
----------------
Real-time bicep curl form trainer with calibrated rule thresholds.

Uses:
  - LSTM autoencoder (ONNX) for general motion-anomaly detection
  - 3 geometric rules with thresholds learned from labeled data:
      * Elbow flare  (hip-shoulder-elbow angle)
      * Partial rep  (elbow angle range)
      * Asymmetric   (max L/R elbow angle difference)

Controls:
  Q : quit
  R : reset rep counter
  T : toggle threshold display
"""

import argparse
import json
from collections import deque
from pathlib import Path
from time import monotonic

import cv2
import numpy as np
import onnxruntime as ort
import mediapipe as mp

import sys
sys.path.insert(0, str(Path(__file__).parent))
from emg_monitor import EMGMonitor
from pose_utils import landmarks_to_array, make_pose_model, normalize_pose, remap_33_to_17


PROJECT_ROOT = Path(__file__).parent.parent
MODELS_DIR   = PROJECT_ROOT / "models"

WINDOW_SIZE = 60
N_JOINTS    = 17
N_COORDS    = 3
N_FEATURES  = N_JOINTS * N_COORDS

CONTRACTION_ANGLE = 90
EXTENSION_ANGLE   = 130


def angle_2d(a, b, c):
    a, b, c = a[:2], b[:2], c[:2]
    ba = a - b; bc = c - b
    cos = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def metric_shoulder_angle(window):
    # Peak forward-elbow moment across the window, averaged across arms.
    # Flare occurs briefly during the concentric phase; mean-across-window
    # dilutes it with top-hold + descent frames where the elbow returns
    # near the torso. Max captures the geometry when it actually happens.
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

    diag = {"ae_err": ae_err, "shoulder_ang": shoulder,
            "elbow_range": elbow_range, "asym": asym}

    if issues:
        return "FORM ISSUE", issues, diag
    if ae_err >= ae_thresh:
        return "FORM ISSUE", ["motion pattern off"], diag
    return "GOOD", [], diag


class RepCounter:
    def __init__(self):
        self.phase = "WAITING"
        self.rep_count = 0
        self.last_rep_frame = -999
        self.rep_just_completed = False

    def update(self, avg_elbow_angle, frame_idx):
        self.rep_just_completed = False
        if avg_elbow_angle > EXTENSION_ANGLE:
            if self.phase == "CONTRACTED":
                if frame_idx - self.last_rep_frame > 15:
                    self.rep_count += 1
                    self.last_rep_frame = frame_idx
                    self.rep_just_completed = True
            self.phase = "EXTENDED"
        elif avg_elbow_angle < CONTRACTION_ANGLE:
            self.phase = "CONTRACTED"


def draw_monitor(frame, emg, frame_time, video_active, pose_active):
    panel = np.full((165, frame.shape[1], 3), 30, dtype=np.uint8)
    samples = emg.aligned(frame_time)
    latest = samples[-1] if samples else None
    fresh = latest is not None and frame_time - latest.timestamp <= 0.5
    status = "NOT ACTIVE"
    if fresh:
        muscle = "flexed" if latest.activation else "relaxed"
        status = f"ACTIVE / {muscle} / sample age {(frame_time - latest.timestamp)*1000:.0f} ms"
        if latest.envelope is not None:
            status += f" / {latest.envelope:.2f} ADC"
    camera = "ACTIVE" if video_active else "NOT ACTIVE"
    pose = "ACTIVE" if pose_active else "NOT ACTIVE"
    lines = [f"Video: {camera} | Pose: {pose}", f"EMG: {status}"]
    if not fresh:
        lines.append(emg.message)
    if not video_active:
        lines.append("Check webcam connection and close apps using it.")
    elif not pose_active:
        lines.append("Step back so your shoulders, elbows and wrists are visible.")
    else:
        lines.append("Curl smoothly with elbows tucked and lower with control.")
    for i, line in enumerate(lines):
        cv2.putText(panel, line[:95], (10, 18 + i * 17), cv2.FONT_HERSHEY_SIMPLEX,
                    0.44, (235, 235, 235), 1, cv2.LINE_AA)

    width = frame.shape[1] - 20
    peak = max((abs(s.envelope) for s in samples if s.envelope is not None), default=1)
    peak = max(peak, 1)
    previous = None
    for sample in samples:
        x = 10 + round(width * (1 - (frame_time - sample.timestamp) / 5))
        level = abs(sample.envelope) / peak if sample.envelope is not None else sample.activation
        point = (x, 141 - round(54 * level))
        color = (90, 235, 130) if sample.activation else (240, 185, 95)
        if previous and sample.timestamp - previous[1] <= 0.5:
            cv2.line(panel, previous[0], point, color, 1)
        else:
            cv2.circle(panel, point, 2, color, -1)
        previous = point, sample.timestamp
    for label, x in (("EMG  -5 s", 10), ("Now", frame.shape[1] - 45)):
        cv2.putText(panel, label, (x, 158), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (210, 210, 210), 1)
    return np.vstack((frame, panel))


def main():
    parser = argparse.ArgumentParser(description="Live bicep curl trainer with Arduino EMG")
    parser.add_argument("--emg-port", help="Arduino serial port, e.g. COM3 (auto-detect by default)")
    parser.add_argument("--emg-baud", type=int, default=9600, help="Arduino baud rate (default: 9600)")
    args = parser.parse_args()
    print("Loading model + thresholds...")
    ae_sess = ort.InferenceSession(str(MODELS_DIR / "autoencoder.onnx"))
    ae_input = ae_sess.get_inputs()[0].name
    ae_thresh = json.load(open(MODELS_DIR / "threshold.json"))["chosen_threshold"]
    rules = json.load(open(MODELS_DIR / "rule_thresholds.json"))

    print(f"  AE threshold: {ae_thresh:.4f}")
    for k, v in rules.items():
        print(f"  {k:15s}: {v['threshold']:.3f}  ({v['metric']})")
    print()
    print("Opening webcam. Q=quit, R=reset counter, T=toggle thresholds display")

    cap = cv2.VideoCapture(0)
    next_camera_retry = monotonic() + 2

    pose_model = make_pose_model(model_complexity=1)
    rep_counter = RepCounter()
    pose_buffer = deque(maxlen=WINDOW_SIZE)

    last_feedback = {"text": "Start exercising", "color": (255, 255, 255), "frames_remaining": 0}
    show_thresholds = True
    frame_idx = 0

    mp_drawing = mp.solutions.drawing_utils
    mp_pose = mp.solutions.pose
    emg = EMGMonitor(args.emg_port, args.emg_baud)

    while True:
        if not cap.isOpened() and monotonic() >= next_camera_retry:
            cap.open(0)
            next_camera_retry = monotonic() + 2
        ret, frame = cap.read() if cap.isOpened() else (False, None)
        frame_time = monotonic()
        if not ret:
            cap.release()
            frame = np.full((480, 640, 3), 25, dtype=np.uint8)
        else:
            frame = cv2.flip(frame, 1)
        results = pose_model.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)) if ret else None
        normalized = None

        if results is not None and results.pose_landmarks:
            landmarks = landmarks_to_array(results.pose_landmarks.landmark)
            normalized = normalize_pose(remap_33_to_17(landmarks[:, :3]))
            if normalized is not None:
                pose_buffer.append(normalized)
                r_ang = angle_2d(normalized[14], normalized[15], normalized[16])
                l_ang = angle_2d(normalized[11], normalized[12], normalized[13])
                avg_ang = (r_ang + l_ang) / 2
                rep_counter.update(avg_ang, frame_idx)

                if rep_counter.rep_just_completed and len(pose_buffer) == WINDOW_SIZE:
                    window = np.stack(list(pose_buffer), axis=0)
                    verdict, issues, diag = classify_window(
                        window, ae_sess, ae_input, ae_thresh, rules
                    )

                    if verdict == "GOOD":
                        last_feedback = {"text": f"Rep {rep_counter.rep_count}: GOOD",
                                         "color": (0, 255, 0), "frames_remaining": 60}
                    else:
                        msg = f"Rep {rep_counter.rep_count}: {'; '.join(issues)}"
                        last_feedback = {"text": msg, "color": (0, 0, 255), "frames_remaining": 90}

                    print(f"[Rep {rep_counter.rep_count}] {verdict}  issues={issues}")
                    print(f"   DIAG  ae_err={diag['ae_err']:.4f} (thresh {ae_thresh:.4f})")
                    print(f"   DIAG  shoulder_ang={diag['shoulder_ang']:.1f} (thresh {rules['elbow_flare']['threshold']:.1f})")
                    print(f"   DIAG  elbow_range={diag['elbow_range']:.1f} (thresh {rules['partial_rep']['threshold']:.1f})")
                    print(f"   DIAG  asym={diag['asym']:.1f} (thresh {rules['asymmetric']['threshold']:.1f})")

                mp_drawing.draw_landmarks(
                    frame, results.pose_landmarks, mp_pose.POSE_CONNECTIONS,
                    landmark_drawing_spec=mp_drawing.DrawingSpec(color=(0, 255, 255), thickness=2, circle_radius=3),
                    connection_drawing_spec=mp_drawing.DrawingSpec(color=(255, 255, 0), thickness=2),
                )
                cv2.putText(frame, f"Angle: {avg_ang:.0f}",
                            (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                cv2.putText(frame, f"Phase: {rep_counter.phase}",
                            (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)

        if normalized is None:
            pose_buffer.clear()
            rep_counter.phase = "WAITING"
            last_feedback["frames_remaining"] = 0

        cv2.putText(frame, f"Reps: {rep_counter.rep_count}",
                    (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 3)

        if last_feedback["frames_remaining"] > 0:
            h, w = frame.shape[:2]
            cv2.rectangle(frame, (0, h - 60), (w, h), (40, 40, 40), -1)
            cv2.putText(frame, last_feedback["text"],
                        (10, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                        last_feedback["color"], 2)
            last_feedback["frames_remaining"] -= 1

        if show_thresholds:
            h = frame.shape[0]
            cv2.putText(frame, f"AE t: {ae_thresh:.3f}", (10, h - 100),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (180, 180, 180), 1)
            cv2.putText(frame, f"flare t: {rules['elbow_flare']['threshold']:.0f}", (10, h - 85),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (180, 180, 180), 1)
            cv2.putText(frame, f"range t: {rules['partial_rep']['threshold']:.0f}", (10, h - 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (180, 180, 180), 1)

        cv2.imshow("Bicep Curl Trainer", draw_monitor(frame, emg, frame_time, ret, normalized is not None))
        key = cv2.waitKey(1 if ret else 30) & 0xFF
        if key == ord("q") or cv2.getWindowProperty("Bicep Curl Trainer", cv2.WND_PROP_VISIBLE) < 1:
            break
        elif key == ord("r"):
            rep_counter.rep_count = 0
            print("Rep counter reset")
        elif key == ord("t"):
            show_thresholds = not show_thresholds

        frame_idx += 1

    emg.close()
    cap.release()
    pose_model.close()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
