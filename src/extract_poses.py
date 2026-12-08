"""
extract_poses.py
----------------
Stage 1: Process all videos in videos/correct/ into raw joint sequences.

For each video:
  1. Read frames one at a time with OpenCV
  2. Run MediaPipe pose detection
  3. Convert 33 MediaPipe landmarks -> 17 H36M joints
  4. Normalize (hip-centered, torso-scaled)
  5. Save the full sequence as .npy in data/raw_sequences/

We DO NOT window/slice here. That's Stage 2. Separating the two means
you can re-window without re-running MediaPipe (which is slow).

Output shape per video: (T, 17, 3) where T = number of valid frames.

Usage:
    python extract_poses.py
    python extract_poses.py --video videos/correct/vid01.mp4   # single video
"""

import os
import sys
import argparse
import time
import numpy as np
import cv2

# Allow importing pose_utils when run from project root or src/
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pose_utils import PoseExtractor, normalize_sequence


# -------------------------------------------------------------------
# CONFIG
# -------------------------------------------------------------------
VIDEOS_DIR     = "videos/correct"
OUTPUT_DIR     = "data/raw_sequences"
MIN_DETECTION_CONFIDENCE = 0.5
# Minimum acceptable detection rate per video. If lower, we warn the user.
MIN_DETECTION_RATE = 0.90
# Save unnormalized too? Useful for debugging.
SAVE_UNNORMALIZED = True


def process_video(video_path, output_dir):
    """
    Process one video file. Saves:
      - {basename}.npy           : normalized sequence, shape (T, 17, 3)
     
      - {basename}_meta.npz      : metadata (fps, total_frames, detection_rate)

    Returns a dict of stats.
    """
    basename = os.path.splitext(os.path.basename(video_path))[0]

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return {"error": f"Could not open video: {video_path}"}

    fps          = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width        = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height       = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    print(f"\n--- {os.path.basename(video_path)} ---")
    print(f"  Resolution : {width}x{height}, FPS: {fps:.2f}, Frames: {total_frames}")

    # Downscale very large frames for speed (MediaPipe is happy with ~640px wide)
    target_width = 640
    if width > target_width:
        scale = target_width / width
        new_w, new_h = target_width, int(height * scale)
        print(f"  Downscaling to {new_w}x{new_h} for speed")
    else:
        scale = 1.0
        new_w, new_h = width, height

    sequence = []        # list of (17, 3) arrays
    skipped_frames = 0
    frame_idx = 0
    t_start = time.time()

    with PoseExtractor(min_detection_confidence=MIN_DETECTION_CONFIDENCE) as extractor:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if scale != 1.0:
                frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)

            joints = extractor.extract(frame)

            if joints is None:
                skipped_frames += 1
                # We don't append anything for missing frames -- sequence
                # only contains valid frames. (Alternative: interpolate.
                # For now, simpler is better.)
            else:
                sequence.append(joints)

            frame_idx += 1

    cap.release()
    elapsed = time.time() - t_start

    if len(sequence) == 0:
        return {"error": "No frames with detected pose"}

    raw_seq        = np.stack(sequence, axis=0).astype(np.float32)  # (T, 17, 3)
    normalized_seq = normalize_sequence(raw_seq).astype(np.float32)

    detection_rate = len(sequence) / frame_idx
    print(f"  Frames processed   : {frame_idx}")
    print(f"  Pose detected      : {len(sequence)} ({100*detection_rate:.1f}%)")
    print(f"  Frames skipped     : {skipped_frames}")
    print(f"  Time taken         : {elapsed:.1f}s ({frame_idx/elapsed:.1f} fps)")
    print(f"  Output shape       : {normalized_seq.shape}")

    if detection_rate < MIN_DETECTION_RATE:
        print(f"  WARNING: detection rate below {MIN_DETECTION_RATE*100:.0f}% "
              f"-- check framing / lighting")

    os.makedirs(output_dir, exist_ok=True)
    np.save(os.path.join(output_dir, f"{basename}.npy"), normalized_seq)
    if SAVE_UNNORMALIZED:
        np.save(os.path.join(output_dir, f"{basename}_raw.npy"), raw_seq)

    np.savez(
        os.path.join(output_dir, f"{basename}_meta.npz"),
        fps=fps,
        total_frames=total_frames,
        detected_frames=len(sequence),
        detection_rate=detection_rate,
        width=width,
        height=height,
    )

    return {
        "basename": basename,
        "frames_total": frame_idx,
        "frames_detected": len(sequence),
        "detection_rate": detection_rate,
        "fps": fps,
        "time": elapsed,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--videos-dir", default=VIDEOS_DIR,
                        help="Directory containing input videos")
    parser.add_argument("--output-dir", default=OUTPUT_DIR,
                        help="Where to save .npy sequences")
    parser.add_argument("--video", default=None,
                        help="Process only one specific video file")
    args = parser.parse_args()

    if args.video:
        video_files = [args.video]
    else:
        if not os.path.isdir(args.videos_dir):
            print(f"ERROR: videos directory not found: {args.videos_dir}")
            sys.exit(1)
        video_files = [
            os.path.join(args.videos_dir, f)
            for f in sorted(os.listdir(args.videos_dir))
            if f.lower().endswith((".mp4", ".mov", ".avi", ".mkv"))
        ]

    if not video_files:
        print(f"ERROR: no video files found in {args.videos_dir}")
        sys.exit(1)

    print(f"Found {len(video_files)} video(s) to process")
    print(f"Output dir: {args.output_dir}")

    stats = []
    for vf in video_files:
        result = process_video(vf, args.output_dir)
        if "error" in result:
            print(f"  FAILED: {result['error']}")
        else:
            stats.append(result)

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    if not stats:
        print("No videos processed successfully.")
        return
    avg_detection = np.mean([s["detection_rate"] for s in stats])
    total_frames = sum(s["frames_detected"] for s in stats)
    total_time = sum(s["time"] for s in stats)
    print(f"Videos processed     : {len(stats)}")
    print(f"Total valid frames   : {total_frames}")
    print(f"Avg detection rate   : {100*avg_detection:.1f}%")
    print(f"Total processing time: {total_time:.1f}s")
    print(f"\nPer-video detection rates:")
    for s in stats:
        flag = "OK" if s["detection_rate"] >= MIN_DETECTION_RATE else "LOW"
        print(f"  [{flag}] {s['basename']:25s}  "
              f"{100*s['detection_rate']:.1f}% "
              f"({s['frames_detected']}/{s['frames_total']})")


if __name__ == "__main__":
    main()