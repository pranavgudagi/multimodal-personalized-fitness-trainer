"""
prepare_dataset.py
-------------------
STAGE 3a: Load all training windows, perform train/val split, save as tensors.

Why a separate prep step rather than loading in the training script:
  - Faster iteration: train script reloads tensors in seconds, not minutes
  - Reproducible splits: split is fixed once, saved to disk
  - No risk of train/val contamination: we explicitly group windows by SOURCE
    VIDEO so the same video never appears in both splits

Output:
    data/windows/X_train.npy   (n_train, 60, 17, 3)
    data/windows/X_val.npy     (n_val, 60, 17, 3)
    data/windows/split_info.json  - which videos went into which split
"""

import json
import random
from pathlib import Path
import numpy as np


PROJECT_ROOT  = Path(__file__).parent.parent
WINDOWS_DIR   = PROJECT_ROOT / "data" / "windows" / "correct"
MANIFEST_PATH = PROJECT_ROOT / "data" / "windows" / "manifest_full.json"
OUTPUT_DIR    = PROJECT_ROOT / "data" / "windows"

SEED = 42
VAL_FRACTION = 0.2


def main():
    if not MANIFEST_PATH.exists():
        print(f"ERROR: {MANIFEST_PATH} not found. Run make_windows.py first.")
        return

    manifest = json.load(open(MANIFEST_PATH))
    entries = manifest["entries"]

    videos_to_windows = {}
    for entry in entries:
        videos_to_windows.setdefault(entry["source_video"], []).append(entry["file"])

    all_videos = sorted(videos_to_windows.keys())
    print(f"Found {len(all_videos)} source videos contributing "
          f"{len(entries)} windows.")
    print()

    random.seed(SEED)
    shuffled = all_videos.copy()
    random.shuffle(shuffled)

    n_val_videos = max(1, int(round(len(shuffled) * VAL_FRACTION)))
    val_videos   = sorted(shuffled[:n_val_videos])
    train_videos = sorted(shuffled[n_val_videos:])

    print(f"Train videos ({len(train_videos)}):")
    for v in train_videos:
        print(f"  {v}   ({len(videos_to_windows[v])} windows)")
    print()
    print(f"Val videos ({len(val_videos)}):")
    for v in val_videos:
        print(f"  {v}   ({len(videos_to_windows[v])} windows)")
    print()

    def load_split(video_list):
        windows = []
        sources = []
        for vid in video_list:
            for fname in videos_to_windows[vid]:
                arr = np.load(WINDOWS_DIR / fname)
                windows.append(arr)
                sources.append({"file": fname, "source_video": vid})
        return np.stack(windows, axis=0), sources

    X_train, train_sources = load_split(train_videos)
    X_val,   val_sources   = load_split(val_videos)

    print(f"X_train shape: {X_train.shape}")
    print(f"X_val   shape: {X_val.shape}")
    print()

    assert not np.isnan(X_train).any(), "NaN in train data!"
    assert not np.isnan(X_val).any(),   "NaN in val data!"

    np.save(OUTPUT_DIR / "X_train.npy", X_train)
    np.save(OUTPUT_DIR / "X_val.npy",   X_val)

    split_info = {
        "seed": SEED,
        "val_fraction": VAL_FRACTION,
        "train_videos": train_videos,
        "val_videos":   val_videos,
        "n_train":      int(X_train.shape[0]),
        "n_val":        int(X_val.shape[0]),
        "window_shape": list(X_train.shape[1:]),
    }
    with open(OUTPUT_DIR / "split_info.json", "w") as f:
        json.dump(split_info, f, indent=2)

    print("Saved:")
    print(f"  {OUTPUT_DIR / 'X_train.npy'}")
    print(f"  {OUTPUT_DIR / 'X_val.npy'}")
    print(f"  {OUTPUT_DIR / 'split_info.json'}")


if __name__ == "__main__":
    main()