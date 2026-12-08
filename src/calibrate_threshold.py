"""
calibrate_threshold.py
-----------------------
STAGE 4a: Determine the reconstruction-error threshold for the trained autoencoder.

Strategy:
  1. Load the trained autoencoder and validation set (held-out correct reps)
  2. Compute reconstruction error for every validation window
  3. The threshold separates "correct" from "wrong":
        - mean + N*std method  (parametric, assumes Gaussian errors)
        - percentile method    (non-parametric, more robust)
  4. Save threshold + summary statistics for use by live_trainer.py
"""

import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import tensorflow as tf


PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR     = PROJECT_ROOT / "data" / "windows"
MODELS_DIR   = PROJECT_ROOT / "models"


WINDOW_SIZE = 60
N_FEATURES  = 17 * 3


def compute_per_window_errors(model, X):
    X_flat = X.reshape(X.shape[0], WINDOW_SIZE, N_FEATURES)
    X_recon = model.predict(X_flat, batch_size=32, verbose=0)
    sq_err = (X_flat - X_recon) ** 2
    return sq_err.mean(axis=(1, 2))


def main():
    print("Loading model and data...")
    model = tf.keras.models.load_model(MODELS_DIR / "autoencoder.keras")
    X_train = np.load(DATA_DIR / "X_train.npy")
    X_val   = np.load(DATA_DIR / "X_val.npy")

    print(f"  Train windows: {X_train.shape[0]}")
    print(f"  Val windows  : {X_val.shape[0]}")
    print()

    print("Computing reconstruction errors...")
    train_errors = compute_per_window_errors(model, X_train)
    val_errors   = compute_per_window_errors(model, X_val)

    print(f"  Train errors - mean: {train_errors.mean():.6f}  "
          f"std: {train_errors.std():.6f}  max: {train_errors.max():.6f}")
    print(f"  Val errors   - mean: {val_errors.mean():.6f}  "
          f"std: {val_errors.std():.6f}  max: {val_errors.max():.6f}")
    print()

    mean_v, std_v = val_errors.mean(), val_errors.std()
    threshold_2std = mean_v + 2 * std_v
    threshold_3std = mean_v + 3 * std_v
    threshold_p95  = float(np.percentile(val_errors, 95))
    threshold_max  = val_errors.max() * 1.1

    chosen = threshold_2std

    summary = {
        "train_error_stats": {
            "mean": float(train_errors.mean()),
            "std":  float(train_errors.std()),
            "min":  float(train_errors.min()),
            "max":  float(train_errors.max()),
        },
        "val_error_stats": {
            "mean": float(val_errors.mean()),
            "std":  float(val_errors.std()),
            "min":  float(val_errors.min()),
            "max":  float(val_errors.max()),
        },
        "candidate_thresholds": {
            "mean+2std": float(threshold_2std),
            "mean+3std": float(threshold_3std),
            "p95":       float(threshold_p95),
            "max*1.1":   float(threshold_max),
        },
        "chosen_threshold": float(chosen),
        "chosen_strategy":  "mean + 2*std on val set",
    }

    print("Candidate thresholds:")
    for k, v in summary["candidate_thresholds"].items():
        print(f"  {k:12s}: {v:.6f}")
    print()
    print(f"CHOSEN THRESHOLD: {chosen:.6f}  ({summary['chosen_strategy']})")
    print()

    with open(MODELS_DIR / "threshold.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved: {MODELS_DIR / 'threshold.json'}")

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(train_errors, bins=20, alpha=0.5, color="steelblue",
            label=f"Train (n={len(train_errors)})", edgecolor="white")
    ax.hist(val_errors,   bins=15, alpha=0.5, color="darkorange",
            label=f"Val (n={len(val_errors)})", edgecolor="white")
    ax.axvline(chosen, color="red", linestyle="--", linewidth=2,
               label=f"Threshold = {chosen:.4f}")
    ax.axvline(threshold_p95, color="green", linestyle=":", linewidth=1.5,
               label=f"95th percentile = {threshold_p95:.4f}")
    ax.set_xlabel("Per-window reconstruction error (MSE)")
    ax.set_ylabel("Count")
    ax.set_title("Reconstruction error distribution on CORRECT reps")
    ax.legend()
    ax.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(MODELS_DIR / "threshold_distribution.png", dpi=100)
    print(f"Saved: {MODELS_DIR / 'threshold_distribution.png'}")
    print()
    print("=" * 60)
    print("INTERPRETATION")
    print("=" * 60)
    print(f"At inference, a 60-frame window with reconstruction error")
    print(f"  ABOVE {chosen:.4f}  -> flag as FORM ISSUE")
    print(f"  BELOW {chosen:.4f}  -> flag as CORRECT")


if __name__ == "__main__":
    main()