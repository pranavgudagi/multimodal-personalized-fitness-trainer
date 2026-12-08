"""
extract_labeled.py
-------------------
Process ALL labeled video folders into pose sequences.

Input folder structure:
  videos/correct/          (training-set correct videos - 16)
  videos/correct_test/     (fresh correct videos for evaluation - 4)
  videos/Elbow_flare/      (elbow flare mistake - 10)
  videos/Partial_reps/     (partial rep mistake - 10)
  videos/Asymmetric/       (asymmetric arm mistake - 10)

Output structure (same category folders):
  data/labeled_sequences/<category>/*.npy

Each .npy has shape (N_frames, 17, 3).
"""

import json
from pathlib import Path

import cv2
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent))
from pose_utils import make_pose_model, process_frame


PROJECT_ROOT = Path(__file__).parent.parent
VIDEOS_ROOT  = PROJECT_ROOT / "videos"
OUTPUT_ROOT  = PROJECT_ROOT / "data" / "labeled_sequences"

CATEGORIES = {
    "correct":       "correct",
    "correct_test":  "correct_test",
    "Elbow_flare":   "elbow_flare",
    "Partial_reps":  "partial_reps",
    "Asymmetric":    "asymmetric",
}


def process_video(video_path, output_path, pose_model):
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {"status": "error", "reason": "could not open"}

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    sequence = []
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        normalized = process_frame(pose_model, frame)
        if normalized is not None:
            sequence.append(normalized)

    cap.release()

    if not sequence:
        return {"status": "no_poses", "total_frames": total_frames}

    arr = np.stack(sequence, axis=0).astype(np.float32)
    np.save(output_path, arr)

    return {
        "status": "ok",
        "fps": float(fps),
        "total_frames": total_frames,
        "detected_frames": len(sequence),
        "detection_rate": len(sequence) / max(1, total_frames),
    }


def main():
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    all_stats = {}
    pose_model = make_pose_model(model_complexity=1)

    for src_folder_name, dst_folder_name in CATEGORIES.items():
        src_folder = VIDEOS_ROOT / src_folder_name
        dst_folder = OUTPUT_ROOT / dst_folder_name
        dst_folder.mkdir(parents=True, exist_ok=True)

        if not src_folder.exists():
            print(f"[SKIP] {src_folder} does not exist")
            all_stats[dst_folder_name] = []
            continue

        videos = sorted([p for p in src_folder.iterdir()
                         if p.suffix.lower() in (".mp4", ".mov", ".avi", ".mkv")])

        if not videos:
            print(f"[SKIP] {src_folder} has no videos")
            all_stats[dst_folder_name] = []
            continue

        print(f"\n=== {src_folder_name}  ({len(videos)} videos) ===")
        cat_stats = []

        for i, video in enumerate(videos, 1):
            out_path = dst_folder / f"{video.stem}.npy"
            stats = process_video(video, out_path, pose_model)
            stats["video"] = video.name
            cat_stats.append(stats)

            if stats["status"] == "ok":
                dr = stats["detection_rate"]
                flag = "OK" if dr > 0.95 else ("CHECK" if dr > 0.8 else "BAD")
                print(f"  [{i:2d}/{len(videos)}] {video.name:35s}  "
                      f"{stats['detected_frames']:4d}/{stats['total_frames']:4d}  "
                      f"({100*dr:.1f}%) [{flag}]")
            else:
                print(f"  [{i:2d}/{len(videos)}] {video.name:35s}  FAILED: {stats.get('reason', stats['status'])}")

        all_stats[dst_folder_name] = cat_stats

    pose_model.close()

    manifest_path = OUTPUT_ROOT / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(all_stats, f, indent=2)

    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    total_videos = 0
    total_ok = 0
    for cat, stats in all_stats.items():
        n = len(stats)
        n_ok = sum(1 for s in stats if s["status"] == "ok")
        total_videos += n
        total_ok += n_ok
        avg_dr = np.mean([s["detection_rate"] for s in stats if s["status"] == "ok"]) if n_ok > 0 else 0
        print(f"  {cat:15s}: {n_ok}/{n} processed  avg detection {100*avg_dr:.1f}%")
    print(f"\nTotal: {total_ok}/{total_videos} videos processed successfully")
    print(f"Manifest saved: {manifest_path}")


if __name__ == "__main__":
    main()