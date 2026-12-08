"""
make_windows.py
----------------
STAGE 2: Convert raw pose sequences into fixed-length training windows.

For each .npy in data/raw_sequences/:
  1. Load (N, 17, 3) sequence
  2. Detect rep boundaries using 2D elbow angle (cleaner than 3D for peak-finding)
  3. Slice the sequence into 60-frame windows around each detected rep
  4. Quality-filter windows (skip degenerate / partial ones)
  5. Save each window as a .npy in data/windows/correct/

Why detect reps rather than just sliding a window across the whole video:
  - Beginning / end of videos contain "getting ready" frames - not real reps
  - Rep-centered windows give the autoencoder consistent semantic chunks
    (each window contains roughly one full curl cycle)
  - Mid-rep windows (random offsets) would teach the model that arbitrary
    motion is "normal", weakening anomaly detection

Window size = 60 frames (~2 seconds at 30fps) matches Phase 2 ESA design.
Each rep produces 2-3 overlapping windows for data augmentation.

Usage:
    python make_windows.py
    python make_windows.py --visualize          # also save rep-detection plot per video

Output:
    data/windows/correct/<video_stem>_rep<NN>_w<NN>.npy
        shape: (60, 17, 3) float32

    data/windows/manifest.json
        Lists every saved window with provenance (which video, which rep, etc.)
"""

import json
import argparse
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import find_peaks


# ============================================================
# Paths
# ============================================================
PROJECT_ROOT = Path(__file__).parent.parent
SEQ_DIR     = PROJECT_ROOT / "data" / "raw_sequences"
WINDOWS_DIR = PROJECT_ROOT / "data" / "windows" / "correct"
WINDOWS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# Window parameters
# ============================================================
WINDOW_SIZE = 60       # frames per window (~2 sec at 30fps)
WINDOWS_PER_REP = 3    # how many overlapping windows to extract per rep
OVERLAP_FRACTION = 0.5 # 50% overlap between consecutive windows of same rep

# Rep detection (using 2D elbow angle from x,y only - cleaner peaks)
# H36M joint indices: 11=LShoulder, 12=LElbow, 13=LWrist
#                     14=RShoulder, 15=RElbow, 16=RWrist
CONTRACTION_THRESHOLD = 90   # degrees: below this = "contracted" (rep bottom)
EXTENSION_THRESHOLD   = 130  # degrees: above this = "extended" (rep top)
MIN_FRAMES_BETWEEN_REPS = 30 # ~1 second; prevents double-counting same rep


def angle_2d(a, b, c):
    """Angle at joint b formed by a-b-c, using only x and y (ignore z)."""
    a, b, c = np.asarray(a)[..., :2], np.asarray(b)[..., :2], np.asarray(c)[..., :2]
    ba = a - b
    bc = c - b
    cos = (ba * bc).sum(-1) / (
        np.linalg.norm(ba, axis=-1) * np.linalg.norm(bc, axis=-1) + 1e-8
    )
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def smooth(x, w=5):
    """Simple rolling mean smoothing to reduce MediaPipe jitter."""
    if len(x) < w:
        return x
    return np.convolve(x, np.ones(w) / w, mode="same")


def detect_reps(sequence):
    """
    Detect rep boundaries from a pose sequence.

    Strategy:
      - Compute 2D elbow angle for both arms, take the average
      - Smooth
      - Find contiguous regions where angle is below CONTRACTION_THRESHOLD
        (these are the contraction phases of each rep)
      - Rep center = midpoint of each contraction region
      - Catches edge reps (at start/end of video) that find_peaks misses

    Returns:
        rep_centers: list[int] - frame indices marking each rep's contraction
        avg_angle:   np.array  - smoothed average elbow angle (for plotting)
    """
    r_elbow = angle_2d(sequence[:, 14], sequence[:, 15], sequence[:, 16])
    l_elbow = angle_2d(sequence[:, 11], sequence[:, 12], sequence[:, 13])
    avg_angle = smooth((r_elbow + l_elbow) / 2.0, w=5)

    # Build boolean mask of "in contraction"
    in_contraction = avg_angle < CONTRACTION_THRESHOLD

    # Find contiguous runs of True
    rep_centers = []
    i = 0
    N = len(in_contraction)
    while i < N:
        if in_contraction[i]:
            # Start of a contraction region
            start = i
            while i < N and in_contraction[i]:
                i += 1
            end = i  # exclusive
            duration = end - start

            # Require minimum duration so brief dips don't count as reps
            MIN_CONTRACTION_FRAMES = 5
            if duration >= MIN_CONTRACTION_FRAMES:
                center = (start + end) // 2
                # Enforce minimum gap from previous rep
                if not rep_centers or (center - rep_centers[-1]) >= MIN_FRAMES_BETWEEN_REPS:
                    rep_centers.append(center)
        else:
            i += 1

    return rep_centers, avg_angle

def extract_windows_for_rep(sequence, rep_center, n_windows=3):
    """
    Extract overlapping windows centered around a rep's contraction frame.

    Strategy:
      - Window 1: centered on rep_center
      - Window 2: shifted earlier by WINDOW_SIZE * (1-overlap)
      - Window 3: shifted later  by WINDOW_SIZE * (1-overlap)
      - Each window is exactly WINDOW_SIZE frames

    Returns list of (window_arr, start_idx) tuples, only valid (in-bounds) windows.
    """
    N = len(sequence)
    shift = int(WINDOW_SIZE * (1 - OVERLAP_FRACTION))  # 30 frames

    # Center first, then symmetric shifts
    offsets = [0]
    for i in range(1, (n_windows + 1) // 2 + 1):
        offsets.append(-shift * i)
        offsets.append(+shift * i)
    offsets = sorted(offsets)[:n_windows]

    windows = []
    for offset in offsets:
        # Window centered on (rep_center + offset)
        start = rep_center + offset - WINDOW_SIZE // 2
        end = start + WINDOW_SIZE
        if start < 0 or end > N:
            continue  # window falls outside sequence
        windows.append((sequence[start:end].copy(), start))
    return windows


def process_sequence(npy_path, save_plot=False):
    """Process one raw sequence -> save windows."""
    sequence = np.load(npy_path)  # (N, 17, 3)
    stem = npy_path.stem

    rep_centers, avg_angle = detect_reps(sequence)

    saved_windows = []  # list of dicts with provenance

    for rep_idx, rc in enumerate(rep_centers):
        windows = extract_windows_for_rep(sequence, rc, n_windows=WINDOWS_PER_REP)
        for w_idx, (win, start) in enumerate(windows):
            out_name = f"{stem}_rep{rep_idx:02d}_w{w_idx:02d}.npy"
            out_path = WINDOWS_DIR / out_name
            np.save(out_path, win.astype(np.float32))
            saved_windows.append({
                "file": out_name,
                "source_video": stem,
                "rep_index": rep_idx,
                "window_index_within_rep": w_idx,
                "start_frame": int(start),
                "rep_center_frame": int(rc),
            })

    # Visualization
    if save_plot:
        fig, ax = plt.subplots(figsize=(12, 4))
        ax.plot(avg_angle, color="black", alpha=0.8, label="avg elbow angle (smoothed)")
        ax.axhline(CONTRACTION_THRESHOLD, color="red", linestyle="--",
                   alpha=0.5, label=f"contraction ({CONTRACTION_THRESHOLD}°)")
        ax.axhline(EXTENSION_THRESHOLD, color="green", linestyle="--",
                   alpha=0.5, label=f"extension ({EXTENSION_THRESHOLD}°)")
        if rep_centers:
            ax.scatter(rep_centers, avg_angle[rep_centers],
                       color="blue", s=80, zorder=5,
                       label=f"detected reps ({len(rep_centers)})")
        # Mark window boundaries lightly
        for w in saved_windows:
            ax.axvspan(w["start_frame"], w["start_frame"] + WINDOW_SIZE,
                       color="lightblue", alpha=0.08)
        ax.set_xlabel("Frame")
        ax.set_ylabel("Avg elbow angle (deg)")
        ax.set_title(f"{stem}: {len(rep_centers)} reps detected, "
                     f"{len(saved_windows)} windows extracted")
        ax.legend(loc="lower right", fontsize=8)
        ax.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(WINDOWS_DIR.parent / f"{stem}_reps.png", dpi=90)
        plt.close()

    return {
        "video": stem,
        "frames": int(len(sequence)),
        "reps_detected": len(rep_centers),
        "windows_saved": len(saved_windows),
        "windows": saved_windows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--visualize", action="store_true",
                        help="Save rep-detection plot for each video")
    args = parser.parse_args()

    seq_files = sorted(SEQ_DIR.glob("*.npy"))
    if not seq_files:
        print(f"No sequence files in {SEQ_DIR}. Run extract_poses.py first.")
        return

    print(f"Processing {len(seq_files)} sequence(s)...")
    print()

    all_stats = []
    manifest_entries = []
    for npy in seq_files:
        stats = process_sequence(npy, save_plot=args.visualize)
        all_stats.append(stats)
        manifest_entries.extend(stats["windows"])
        flag = "OK" if stats["reps_detected"] >= 3 else "LOW"
        print(f"  {stats['video']:30s}  frames={stats['frames']:4d}  "
              f"reps={stats['reps_detected']:2d}  windows={stats['windows_saved']:3d}  [{flag}]")

    # Save manifest
    manifest = {
        "window_size": WINDOW_SIZE,
        "windows_per_rep": WINDOWS_PER_REP,
        "overlap_fraction": OVERLAP_FRACTION,
        "contraction_threshold_deg": CONTRACTION_THRESHOLD,
        "extension_threshold_deg": EXTENSION_THRESHOLD,
        "total_windows": len(manifest_entries),
        "videos": all_stats,
    }
    manifest_path = WINDOWS_DIR.parent / "manifest.json"
    with open(manifest_path, "w") as f:
        # Don't dump the full windows list, just summary
        summary = {**manifest}
        summary["videos"] = [
            {k: v for k, v in s.items() if k != "windows"} for s in all_stats
        ]
        json.dump(summary, f, indent=2)

    # Also save full manifest with per-window provenance
    full_manifest_path = WINDOWS_DIR.parent / "manifest_full.json"
    with open(full_manifest_path, "w") as f:
        json.dump({
            "window_size": WINDOW_SIZE,
            "entries": manifest_entries,
        }, f, indent=2)

    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Sequences processed : {len(all_stats)}")
    print(f"Total reps detected : {sum(s['reps_detected'] for s in all_stats)}")
    print(f"Total windows saved : {len(manifest_entries)}")
    print(f"Output folder       : {WINDOWS_DIR}")
    print(f"Manifest            : {manifest_path}")

    # Sufficiency check
    total = len(manifest_entries)
    if total < 60:
        verdict = "INSUFFICIENT - need more data before training"
    elif total < 100:
        verdict = "MARGINAL - training may overfit"
    elif total < 200:
        verdict = "OK - should be enough for autoencoder"
    else:
        verdict = "GOOD - healthy dataset size"
    print(f"Data sufficiency    : {total} windows -> {verdict}")


if __name__ == "__main__":
    main()