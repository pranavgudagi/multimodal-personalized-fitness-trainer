"""
inspect_sequence.py
-------------------
Sanity check tool: load a raw_sequences/*.npy and verify the data is healthy.

Run this AFTER extract_poses.py to confirm output looks right before
moving to Stage 2 (windowing).

Usage:
    python src/inspect_sequence.py                                    # all videos
    python src/inspect_sequence.py data/raw_sequences/vid01.npy       # one only
"""

import sys
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).parent.parent
SEQ_DIR = PROJECT_ROOT / "data" / "raw_sequences"


def inspect(npy_path: Path):
    seq = np.load(npy_path)  # (N, 17, 3)
    meta_path = npy_path.with_name(npy_path.stem + "_meta.json")
    meta = json.load(open(meta_path)) if meta_path.exists() else {}

    print(f"\n=== {npy_path.name} ===")
    print(f"Shape         : {seq.shape}")
    print(f"Dtype         : {seq.dtype}")
    print(f"Value range   : [{seq.min():.3f}, {seq.max():.3f}]")
    print(f"Any NaN       : {np.isnan(seq).any()}")
    print(f"Any Inf       : {np.isinf(seq).any()}")
    if meta:
        print(f"FPS           : {meta.get('fps')}")
        print(f"Detection rate: {100*meta.get('detection_rate', 0):.1f}%")

    # Check 1: Hip should always be at origin after normalization
    hip_positions = seq[:, 0, :]   # joint 0 = Hip
    hip_max_dev = np.abs(hip_positions).max()
    print(f"\nCheck 1 - Hip centered (should be ~0):")
    print(f"  max |hip| = {hip_max_dev:.6f}   {'OK' if hip_max_dev < 1e-3 else 'BAD'}")

    # Check 2: Thorax (joint 8) should be at distance ~1 from hip
    thorax = seq[:, 8, :]
    thorax_dist = np.linalg.norm(thorax, axis=1)
    print(f"\nCheck 2 - Thorax distance from hip (should be ~1):")
    print(f"  mean={thorax_dist.mean():.3f}  std={thorax_dist.std():.3f}   "
          f"{'OK' if abs(thorax_dist.mean()-1.0) < 0.05 else 'BAD'}")

    # Check 3: Elbow angle range (R and L)
    # H36M indices: RShoulder=14, RElbow=15, RWrist=16, LShoulder=11, LElbow=12, LWrist=13
    def angle(a, b, c):
        ba = a - b; bc = c - b
        cos = (ba*bc).sum(-1) / (np.linalg.norm(ba,axis=-1)*np.linalg.norm(bc,axis=-1)+1e-8)
        return np.degrees(np.arccos(np.clip(cos, -1, 1)))

    r_elbow = angle(seq[:,14], seq[:,15], seq[:,16])
    l_elbow = angle(seq[:,11], seq[:,12], seq[:,13])
    print(f"\nCheck 3 - Elbow angle range (curl should sweep ~30 -> ~170 deg):")
    print(f"  Right: min={r_elbow.min():.0f}  max={r_elbow.max():.0f}  range={r_elbow.max()-r_elbow.min():.0f}")
    print(f"  Left : min={l_elbow.min():.0f}  max={l_elbow.max():.0f}  range={l_elbow.max()-l_elbow.min():.0f}")

    # Check 4: Frame-to-frame jitter (should be small, big jumps = MediaPipe glitch)
    diffs = np.linalg.norm(seq[1:] - seq[:-1], axis=-1).mean(axis=-1)
    print(f"\nCheck 4 - Frame-to-frame motion (avg joint movement):")
    print(f"  mean={diffs.mean():.4f}  max={diffs.max():.4f}  p99={np.percentile(diffs,99):.4f}")
    print(f"  {'OK' if diffs.max() < 0.5 else 'CHECK - large jump detected'}")

    # Plot elbow angles for visual rep check
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(r_elbow, label="Right elbow", color="darkred", alpha=0.8)
    ax.plot(l_elbow, label="Left elbow", color="darkblue", alpha=0.8)
    ax.axhline(60, color="gray", linestyle="--", alpha=0.4, label="contraction (60)")
    ax.axhline(140, color="gray", linestyle=":", alpha=0.4, label="extension (140)")
    ax.set_xlabel("Frame")
    ax.set_ylabel("Elbow angle (deg)")
    ax.set_title(f"{npy_path.stem}: elbow angles (verify reps look clean)")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.3)
    out_png = npy_path.with_suffix(".png")
    plt.tight_layout()
    plt.savefig(out_png, dpi=90)
    plt.close()
    print(f"\nSaved plot: {out_png.name}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        files = [Path(sys.argv[1])]
    else:
        files = sorted(SEQ_DIR.glob("*.npy"))
    if not files:
        print(f"No .npy files found in {SEQ_DIR}")
        sys.exit(1)
    for f in files:
        inspect(f)