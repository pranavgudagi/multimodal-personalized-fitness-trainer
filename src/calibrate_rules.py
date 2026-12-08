"""
calibrate_rules.py
-------------------
Learn optimal thresholds for each geometric form-check rule from labeled data.

Rules calibrated:
  - Shoulder angle (hip-shoulder-elbow) -> for elbow flare  [NEW METRIC]
  - Elbow angle range                    -> for partial reps
  - Arm asymmetry (max L/R diff)         -> for asymmetric reps

Split: 70% of each category for calibration, 30% held out for evaluate.py.
"""

import json
import random
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).parent.parent
SEQ_ROOT     = PROJECT_ROOT / "data" / "labeled_sequences"
MODELS_DIR   = PROJECT_ROOT / "models"

WINDOW_SIZE = 60
STRIDE = 30
SEED = 42
CAL_FRACTION = 0.70


def slide_windows(seq, window_size=WINDOW_SIZE, stride=STRIDE):
    return [seq[s:s + window_size] for s in range(0, len(seq) - window_size + 1, stride)]


def angle_2d(a, b, c):
    a, b, c = a[:2], b[:2], c[:2]
    ba = a - b; bc = c - b
    cos = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def metric_shoulder_angle(window):
    """Angle at shoulder joint: hip -> shoulder -> elbow, PEAK across window,
    averaged across arms.
    Correct = elbow hangs down (small angle). Flare = elbow forward (large angle).
    Uses max (not mean) so brief-but-real flare during the concentric phase
    isn't diluted by extended/rest frames -- and so calibration matches how
    live_trainer.py samples its single trailing window per rep."""
    r_ang = [angle_2d(window[t, 1], window[t, 14], window[t, 15]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 4], window[t, 11], window[t, 12]) for t in range(len(window))]
    return float((max(r_ang) + max(l_ang)) / 2)


def metric_elbow_angle_range(window):
    r_ang = [angle_2d(window[t, 14], window[t, 15], window[t, 16]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 11], window[t, 12], window[t, 13]) for t in range(len(window))]
    r_range = max(r_ang) - min(r_ang)
    l_range = max(l_ang) - min(l_ang)
    return float((r_range + l_range) / 2)


def metric_max_asymmetry(window):
    r_ang = [angle_2d(window[t, 14], window[t, 15], window[t, 16]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 11], window[t, 12], window[t, 13]) for t in range(len(window))]
    return float(max(abs(r - l) for r, l in zip(r_ang, l_ang)))


def load_category(category, split="cal"):
    folder = SEQ_ROOT / category
    if not folder.exists():
        return [], []
    npy_files = sorted(folder.glob("*.npy"))
    random.seed(SEED + hash(category) % 1000)
    files = npy_files.copy()
    random.shuffle(files)
    n_cal = max(1, int(round(len(files) * CAL_FRACTION)))
    chosen = files[:n_cal] if split == "cal" else files[n_cal:]
    windows = []
    for f in chosen:
        seq = np.load(f)
        for w in slide_windows(seq):
            windows.append(w)
    return windows, [f.name for f in chosen]


def pick_threshold(correct_metrics, mistake_metrics, direction, n_candidates=100):
    correct = np.array(correct_metrics)
    mistake = np.array(mistake_metrics)
    all_values = np.concatenate([correct, mistake])
    candidates = np.linspace(all_values.min(), all_values.max(), n_candidates)

    best = None
    for t in candidates:
        if direction == "high":
            tp = int((mistake > t).sum()); fn = int((mistake <= t).sum())
            fp = int((correct > t).sum()); tn = int((correct <= t).sum())
        else:
            tp = int((mistake < t).sum()); fn = int((mistake >= t).sum())
            fp = int((correct < t).sum()); tn = int((correct >= t).sum())

        precision = tp / max(tp + fp, 1)
        recall = tp / max(tp + fn, 1)
        f1 = 2 * precision * recall / max(precision + recall, 1e-8)

        if best is None or f1 > best["f1"]:
            best = {
                "threshold": float(t), "f1": float(f1),
                "precision": float(precision), "recall": float(recall),
                "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            }
    return best


def plot_distributions(correct, mistake, threshold, title, out_path):
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(correct, bins=20, alpha=0.6, label=f"correct (n={len(correct)})",
            color="steelblue", edgecolor="white")
    ax.hist(mistake, bins=20, alpha=0.6, label=f"mistake (n={len(mistake)})",
            color="darkorange", edgecolor="white")
    ax.axvline(threshold, color="red", linestyle="--", linewidth=2,
               label=f"threshold={threshold:.3f}")
    ax.set_title(title); ax.set_xlabel("Metric value"); ax.set_ylabel("Count")
    ax.legend(); ax.grid(alpha=0.3)
    plt.tight_layout(); plt.savefig(out_path, dpi=100); plt.close()


def main():
    print("=" * 60)
    print("RULE CALIBRATION (v2 - improved elbow flare metric)")
    print("=" * 60)

    correct_windows, _ = load_category("correct", split="cal")
    flare_windows, _   = load_category("elbow_flare", split="cal")
    partial_windows, _ = load_category("partial_reps", split="cal")
    asym_windows, _    = load_category("asymmetric", split="cal")

    print(f"\nLoaded windows:")
    print(f"  correct     : {len(correct_windows)}")
    print(f"  elbow_flare : {len(flare_windows)}")
    print(f"  partial_reps: {len(partial_windows)}")
    print(f"  asymmetric  : {len(asym_windows)}")

    results = {}

    print("\n" + "=" * 60)
    print("RULE: Elbow flare  (metric: mean hip-shoulder-elbow angle)")
    print("=" * 60)
    c_m = [metric_shoulder_angle(w) for w in correct_windows]
    f_m = [metric_shoulder_angle(w) for w in flare_windows]
    print(f"  correct: mean={np.mean(c_m):.1f}  std={np.std(c_m):.1f}  range=[{min(c_m):.1f}, {max(c_m):.1f}]")
    print(f"  flare  : mean={np.mean(f_m):.1f}  std={np.std(f_m):.1f}  range=[{min(f_m):.1f}, {max(f_m):.1f}]")
    best = pick_threshold(c_m, f_m, direction="high")
    print(f"  Best threshold: {best['threshold']:.1f}")
    print(f"  F1: {best['f1']:.3f}  P: {best['precision']:.3f}  R: {best['recall']:.3f}")
    print(f"  Confusion: TP={best['tp']}  FN={best['fn']}  FP={best['fp']}  TN={best['tn']}")
    results["elbow_flare"] = {"metric": "hip_shoulder_elbow_angle", "direction": "high", **best}
    plot_distributions(c_m, f_m, best["threshold"],
                       f"Elbow flare rule (F1={best['f1']:.2f})",
                       MODELS_DIR / "rule_elbow_flare.png")

    print("\n" + "=" * 60)
    print("RULE: Partial rep  (metric: mean elbow angle range)")
    print("=" * 60)
    c_m = [metric_elbow_angle_range(w) for w in correct_windows]
    p_m = [metric_elbow_angle_range(w) for w in partial_windows]
    print(f"  correct: mean={np.mean(c_m):.1f}  std={np.std(c_m):.1f}  range=[{min(c_m):.1f}, {max(c_m):.1f}]")
    print(f"  partial: mean={np.mean(p_m):.1f}  std={np.std(p_m):.1f}  range=[{min(p_m):.1f}, {max(p_m):.1f}]")
    best = pick_threshold(c_m, p_m, direction="low")
    print(f"  Best threshold: {best['threshold']:.1f}")
    print(f"  F1: {best['f1']:.3f}  P: {best['precision']:.3f}  R: {best['recall']:.3f}")
    print(f"  Confusion: TP={best['tp']}  FN={best['fn']}  FP={best['fp']}  TN={best['tn']}")
    results["partial_rep"] = {"metric": "elbow_angle_range", "direction": "low", **best}
    plot_distributions(c_m, p_m, best["threshold"],
                       f"Partial rep rule (F1={best['f1']:.2f})",
                       MODELS_DIR / "rule_partial_rep.png")

    print("\n" + "=" * 60)
    print("RULE: Asymmetric arms  (metric: max L/R elbow angle diff)")
    print("=" * 60)
    c_m = [metric_max_asymmetry(w) for w in correct_windows]
    a_m = [metric_max_asymmetry(w) for w in asym_windows]
    print(f"  correct   : mean={np.mean(c_m):.1f}  std={np.std(c_m):.1f}  range=[{min(c_m):.1f}, {max(c_m):.1f}]")
    print(f"  asymmetric: mean={np.mean(a_m):.1f}  std={np.std(a_m):.1f}  range=[{min(a_m):.1f}, {max(a_m):.1f}]")
    best = pick_threshold(c_m, a_m, direction="high")
    print(f"  Best threshold: {best['threshold']:.1f}")
    print(f"  F1: {best['f1']:.3f}  P: {best['precision']:.3f}  R: {best['recall']:.3f}")
    print(f"  Confusion: TP={best['tp']}  FN={best['fn']}  FP={best['fp']}  TN={best['tn']}")
    results["asymmetric"] = {"metric": "max_lr_elbow_angle_diff", "direction": "high", **best}
    plot_distributions(c_m, a_m, best["threshold"],
                       f"Asymmetric rule (F1={best['f1']:.2f})",
                       MODELS_DIR / "rule_asymmetric.png")

    out_path = MODELS_DIR / "rule_thresholds.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved thresholds: {out_path}")

    print()
    print("=" * 60)
    print("SUMMARY: calibrated rule thresholds")
    print("=" * 60)
    print(f"{'Rule':20s} {'Threshold':>12s} {'F1':>8s} {'Prec':>8s} {'Recall':>8s}")
    print("-" * 60)
    for rule, r in results.items():
        print(f"{rule:20s} {r['threshold']:>12.3f} {r['f1']:>8.3f} "
              f"{r['precision']:>8.3f} {r['recall']:>8.3f}")


if __name__ == "__main__":
    main()