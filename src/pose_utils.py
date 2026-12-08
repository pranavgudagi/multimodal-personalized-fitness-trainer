"""
pose_utils.py
--------------
Shared utilities for pose extraction.

Used by:
  - extract_poses.py  (Stage 1: video -> raw .npy)
  - make_windows.py   (Stage 2: raw .npy -> windows)
  - live_trainer.py   (Stage 4: webcam -> realtime)

Everything that touches MediaPipe output goes through here, so training
and inference use IDENTICAL preprocessing. This is critical.
"""

import numpy as np
import mediapipe as mp
import cv2


# ============================================================
# 33 (MediaPipe) -> 17 (H36M) joint remap
# ============================================================
# H36M joint order (standard 17-joint skeleton):
#   0: Hip (root)        9:  Nose
#   1: RHip              10: Head
#   2: RKnee             11: LShoulder
#   3: RAnkle            12: LElbow
#   4: LHip              13: LWrist
#   5: LKnee             14: RShoulder
#   6: LAnkle            15: RElbow
#   7: Spine (mid)       16: RWrist
#   8: Thorax (neck base)

MEDIAPIPE_TO_H36M_DIRECT = {
    1:  24,  # RHip
    2:  26,  # RKnee
    3:  28,  # RAnkle
    4:  23,  # LHip
    5:  25,  # LKnee
    6:  27,  # LAnkle
    9:  0,   # Nose
    11: 11,  # LShoulder
    12: 13,  # LElbow
    13: 15,  # LWrist
    14: 12,  # RShoulder
    15: 14,  # RElbow
    16: 16,  # RWrist
}

NUM_H36M_JOINTS = 17


def landmarks_to_array(landmarks):
    """
    Convert MediaPipe landmark list to (33, 4) numpy array.
    Columns: x, y, z, visibility.
    """
    return np.array(
        [[lm.x, lm.y, lm.z, lm.visibility] for lm in landmarks],
        dtype=np.float32,
    )


def remap_33_to_17(mp_xyz):
    """
    Convert (33, 3) MediaPipe joints to (17, 3) H36M joints.
    """
    h36m = np.zeros((NUM_H36M_JOINTS, 3), dtype=np.float32)

    for h36m_idx, mp_idx in MEDIAPIPE_TO_H36M_DIRECT.items():
        h36m[h36m_idx] = mp_xyz[mp_idx]

    l_hip = mp_xyz[23]
    r_hip = mp_xyz[24]
    l_shoulder = mp_xyz[11]
    r_shoulder = mp_xyz[12]
    nose = mp_xyz[0]

    hip_mid = (l_hip + r_hip) / 2.0
    shoulder_mid = (l_shoulder + r_shoulder) / 2.0

    h36m[0] = hip_mid                            # Hip (root)
    h36m[7] = (hip_mid + shoulder_mid) / 2.0     # Spine (mid)
    h36m[8] = shoulder_mid                       # Thorax (neck base)
    h36m[10] = nose + (nose - shoulder_mid) * 0.3  # Head (approx)

    return h36m


def normalize_pose(h36m_xyz):
    """
    Normalize a (17, 3) H36M pose: hip-centered, torso-scaled.

    CRITICAL: this exact function is called during training AND inference.
    If they differ, the model breaks silently.
    """
    hip = h36m_xyz[0]
    thorax = h36m_xyz[8]

    torso_length = np.linalg.norm(thorax - hip)
    if torso_length < 1e-4:
        return None

    centered = h36m_xyz - hip
    normalized = centered / torso_length
    return normalized


def process_frame(pose_model, frame_bgr):
    """
    Run MediaPipe on a single BGR frame, return normalized (17, 3) pose.

    Returns:
        normalized (17, 3) np.float32  OR  None if no pose / degenerate.
    """
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    rgb.flags.writeable = False
    results = pose_model.process(rgb)

    if not results.pose_landmarks:
        return None

    mp_arr = landmarks_to_array(results.pose_landmarks.landmark)
    mp_xyz = mp_arr[:, :3]
    h36m = remap_33_to_17(mp_xyz)
    normalized = normalize_pose(h36m)
    return normalized


def make_pose_model(model_complexity=1, min_detection_confidence=0.5):
    """Factory for MediaPipe Pose model with consistent settings."""
    mp_pose = mp.solutions.pose
    return mp_pose.Pose(
        static_image_mode=False,
        model_complexity=model_complexity,
        min_detection_confidence=min_detection_confidence,
        min_tracking_confidence=0.5,
    )