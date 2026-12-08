"""
diagnose_flare.py
------------------
The elbow-hip distance metric fails (F1=0.60) because that distance is
dominated by curl motion itself. This script tries 5 alternative metrics
to find one that actually separates correct from flare on your data.

Metrics tested:
  m1: Forward offset of elbow relative to shoulder (z-axis)
  m2: Outward offset of elbow relative to shoulder (x-axis)
  m3: Combined 2D offset (forward + outward) from shoulder
  m4: Elbow position variance during the rep
  m5: Angle at shoulder (hip-shoulder-elbow)
"""

import random
from pathlib import Path
import numpy as np


PROJECT_ROOT = Path(__file__).parent.parent
SEQ_ROOT     = PROJECT_ROOT / "data" / "labeled_sequences"

WINDOW_SIZE = 60
STRIDE = 30
SEED = 42
CAL_FRACTION = 0.70


def slide_windows(seq):
    return [seq[s:s+WINDOW_SIZE] for s in range(0, len(seq)-WINDOW_SIZE+1, STRIDE)]


def load_split(category, split="cal"):
    folder = SEQ_ROOT / category
    files = sorted(folder.glob("*.npy"))
    random.seed(SEED + hash(category) % 1000)
    files = files.copy()
    random.shuffle(files)
    n_cal = max(1, int(round(len(files) * CAL_FRACTION)))
    chosen = files[:n_cal] if split == "cal" else files[n_cal:]
    return [w for f in chosen for w in slide_windows(np.load(f))]


def m1_forward_offset(w):
    """Elbow behind or in front of shoulder (z-axis).
    Higher = elbow forward = flared."""
    r = (w[:, 15, 2] - w[:, 14, 2]).mean()
    l = (w[:, 12, 2] - w[:, 11, 2]).mean()
    return float(-(r + l) / 2)

def m2_outward_offset(w):
    """Elbow drift outward from shoulder (x-axis)."""
    r_out = (w[:, 15, 0] - w[:, 14, 0]).mean()
    l_out = (w[:, 11, 0] - w[:, 12, 0]).mean()
    return float((r_out + l_out) / 2)

def m3_combined_offset(w):
    """2D distance of elbow from directly-below-shoulder position."""
    r = np.sqrt((w[:, 15, 0] - w[:, 14, 0])**2 + (w[:, 15, 2] - w[:, 14, 2])**2).mean()
    l = np.sqrt((w[:, 12, 0] - w[:, 11, 0])**2 + (w[:, 12, 2] - w[:, 11, 2])**2).mean()
    return float((r + l) / 2)

def m4_elbow_wander(w):
    """Variance of elbow position over the window."""
    r_std = w[:, 15, :].std(axis=0).mean()
    l_std = w[:, 12, :].std(axis=0).mean()
    return float((r_std + l_std) / 2)

def m5_shoulder_angle(w):
    """Angle at shoulder: hip-shoulder-elbow."""
    def ang(a, b, c):
        ba = a[:2] - b[:2]; bc = c[:2] - b[:2]
        cos = np.dot(ba, bc) / (np.linalg.norm(ba)*np.linalg.norm(bc) + 1e-8)
        return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))
    r_ang = [ang(w[t, 1], w[t, 14], w[t, 15]) for t in range(len(w))]
    l_ang = [ang(w[t, 4], w[t, 11], w[t, 12]) for t in range(len(w))]
    return float((np.mean(r_ang) + np.mean(l_ang)) / 2)


def pick_threshold(correct_vals, mistake_vals, direction, n=100):
    all_vals = np.concatenate([correct_vals, mistake_vals])
    candidates = np.linspace(all_vals.min(), all_vals.max(), n)
    best = None
    for t in candidates:
        if direction == "high":
            tp = int((mistake_vals > t).sum()); fn = int((mistake_vals <= t).sum())
            fp = int((correct_vals > t).sum()); tn = int((correct_vals <= t).sum())
        else:
            tp = int((mistake_vals < t).sum()); fn = int((mistake_vals >= t).sum())
            fp = int((correct_vals < t).sum()); tn = int((correct_vals >= t).sum())
        p = tp / max(tp+fp, 1); r = tp / max(tp+fn, 1)
        f1 = 2*p*r / max(p+r, 1e-8)
        if best is None or f1 > best["f1"]:
            best = {"t": float(t), "f1": f1, "p": p, "r": r, "tp": tp, "fp": fp, "tn": tn, "fn": fn}
    return best


def main():
    correct = load_split("correct", "cal")
    flare = load_split("elbow_flare", "cal")
    print(f"Loaded: correct={len(correct)}  flare={len(flare)} windows\n")

    metrics = {
        "m1_forward_offset (elbow drift forward)": m1_forward_offset,
        "m2_outward_offset (elbow drift outward)": m2_outward_offset,
        "m3_combined_offset (2D distance from shoulder)": m3_combined_offset,
        "m4_elbow_wander (position variance)": m4_elbow_wander,
        "m5_shoulder_angle (hip-shoulder-elbow angle)": m5_shoulder_angle,
    }

    results = []
    for name, fn in metrics.items():
        c_vals = np.array([fn(w) for w in correct])
        f_vals = np.array([fn(w) for w in flare])
        best_high = pick_threshold(c_vals, f_vals, "high")
        best_low = pick_threshold(c_vals, f_vals, "low")
        best = best_high if best_high["f1"] > best_low["f1"] else best_low
        best_dir = "high" if best_high["f1"] > best_low["f1"] else "low"
        results.append({"name": name, "best": best, "direction": best_dir})
        print(f"{name}")
        print(f"  correct: {c_vals.mean():.4f} +/- {c_vals.std():.4f}   "
              f"flare: {f_vals.mean():.4f} +/- {f_vals.std():.4f}")
        print(f"  best F1: {best['f1']:.3f}  (P={best['p']:.3f}  R={best['r']:.3f})  "
              f"thresh={best['t']:.4f}  direction={best_dir}")
        print()

    winner = max(results, key=lambda r: r["best"]["f1"])
    print("=" * 60)
    print(f"WINNING METRIC: {winner['name']}")
    print(f"F1: {winner['best']['f1']:.3f}")
    print(f"Precision: {winner['best']['p']:.3f}   Recall: {winner['best']['r']:.3f}")
    print(f"Threshold: {winner['best']['t']:.4f}   Direction: {winner['direction']}")


if __name__ == "__main__":
    main()