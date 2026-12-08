"""
evaluate.py
------------
Run the full inference pipeline on the held-out test set and report real
accuracy numbers.

Test set = 30% of each labeled category (never used in calibration).
Model has never seen these videos, so numbers are honest.

Pipeline:
  For each 60-frame test window:
    1. Run LSTM autoencoder -> reconstruction error
    2. Compute all 3 geometric rule metrics
    3. If error < threshold AND no rule fires -> "correct"
       Otherwise take the top-firing rule as the prediction
  Compare predictions to ground truth (folder label).

Outputs:
  models/evaluation_results.json   - full numbers
  models/confusion_matrix.png      - visual confusion matrix
"""

import json
import random
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import onnxruntime as ort


PROJECT_ROOT = Path(__file__).parent.parent
SEQ_ROOT     = PROJECT_ROOT / "data" / "labeled_sequences"
MODELS_DIR   = PROJECT_ROOT / "models"

WINDOW_SIZE = 60
STRIDE = 30
N_FEATURES = 17 * 3
SEED = 42
CAL_FRACTION = 0.70

CATEGORIES_LABEL_MAP = {
    "correct":       "correct",
    "correct_test":  "correct",
    "elbow_flare":   "elbow_flare",
    "partial_reps":  "partial_rep",
    "asymmetric":    "asymmetric",
}


def slide_windows(seq, window_size=WINDOW_SIZE, stride=STRIDE):
    return [seq[s:s + window_size] for s in range(0, len(seq) - window_size + 1, stride)]


def angle_2d(a, b, c):
    a, b, c = a[:2], b[:2], c[:2]
    ba = a - b; bc = c - b
    cos = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos, -1, 1))))


def metric_shoulder_angle(window):
    r_ang = [angle_2d(window[t, 1], window[t, 14], window[t, 15]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 4], window[t, 11], window[t, 12]) for t in range(len(window))]
    return float((np.mean(r_ang) + np.mean(l_ang)) / 2)


def metric_elbow_angle_range(window):
    r_ang = [angle_2d(window[t, 14], window[t, 15], window[t, 16]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 11], window[t, 12], window[t, 13]) for t in range(len(window))]
    return float((max(r_ang) - min(r_ang) + max(l_ang) - min(l_ang)) / 2)


def metric_max_asymmetry(window):
    r_ang = [angle_2d(window[t, 14], window[t, 15], window[t, 16]) for t in range(len(window))]
    l_ang = [angle_2d(window[t, 11], window[t, 12], window[t, 13]) for t in range(len(window))]
    return float(max(abs(r - l) for r, l in zip(r_ang, l_ang)))


def load_test_split(category):
    folder = SEQ_ROOT / category
    if not folder.exists():
        return [], []
    files = sorted(folder.glob("*.npy"))
    random.seed(SEED + hash(category) % 1000)
    files = files.copy()
    random.shuffle(files)
    n_cal = max(1, int(round(len(files) * CAL_FRACTION)))
    chosen = files[n_cal:]
    windows, provenance = [], []
    for f in chosen:
        seq = np.load(f)
        for w in slide_windows(seq):
            windows.append(w)
            provenance.append(f.name)
    return windows, provenance


def classify(window, ae_session, ae_input_name, ae_threshold, rule_thresholds):
    win_flat = window.reshape(1, WINDOW_SIZE, N_FEATURES).astype(np.float32)
    recon = ae_session.run(None, {ae_input_name: win_flat})[0]
    ae_error = float(((win_flat - recon) ** 2).mean())

    shoulder_ang = metric_shoulder_angle(window)
    elbow_range = metric_elbow_angle_range(window)
    asym = metric_max_asymmetry(window)

    fires = []
    if shoulder_ang > rule_thresholds["elbow_flare"]["threshold"]:
        fires.append(("elbow_flare", shoulder_ang - rule_thresholds["elbow_flare"]["threshold"]))
    if elbow_range < rule_thresholds["partial_rep"]["threshold"]:
        fires.append(("partial_rep", rule_thresholds["partial_rep"]["threshold"] - elbow_range))
    if asym > rule_thresholds["asymmetric"]["threshold"]:
        fires.append(("asymmetric", asym - rule_thresholds["asymmetric"]["threshold"]))

    if not fires and ae_error < ae_threshold:
        prediction = "correct"
    elif fires:
        fires.sort(key=lambda x: -x[1])
        prediction = fires[0][0]
    else:
        prediction = "unknown_wrong"

    return prediction, {"ae_error": ae_error, "shoulder_ang": shoulder_ang,
                        "elbow_range": elbow_range, "asym": asym}


def main():
    print("=" * 60)
    print("EVALUATION ON HELD-OUT TEST SET")
    print("=" * 60)

    ae_sess = ort.InferenceSession(str(MODELS_DIR / "autoencoder.onnx"))
    ae_input_name = ae_sess.get_inputs()[0].name
    ae_threshold = json.load(open(MODELS_DIR / "threshold.json"))["chosen_threshold"]
    rule_thresholds = json.load(open(MODELS_DIR / "rule_thresholds.json"))

    print(f"\nAE threshold: {ae_threshold:.4f}")
    print(f"Rule thresholds:")
    for k, v in rule_thresholds.items():
        print(f"  {k:15s}: {v['threshold']:.3f}")

    print("\nLoading test-split windows...")
    test_sets = {}
    for folder, label in CATEGORIES_LABEL_MAP.items():
        if folder == "correct":
            continue
        windows, prov = load_test_split(folder)
        test_sets[folder] = {"label": label, "windows": windows, "provenance": prov}
        print(f"  {folder:20s} -> label='{label}'  n={len(windows)}")

    all_predictions, all_ground_truth = [], []
    for folder, data in test_sets.items():
        gt_label = data["label"]
        for w, prov in zip(data["windows"], data["provenance"]):
            pred, details = classify(w, ae_sess, ae_input_name, ae_threshold, rule_thresholds)
            all_predictions.append(pred)
            all_ground_truth.append(gt_label)

    classes = ["correct", "elbow_flare", "partial_rep", "asymmetric", "unknown_wrong"]
    cm = np.zeros((len(classes), len(classes)), dtype=int)
    for gt, pred in zip(all_ground_truth, all_predictions):
        i = classes.index(gt) if gt in classes else -1
        j = classes.index(pred) if pred in classes else classes.index("unknown_wrong")
        if i >= 0:
            cm[i, j] += 1

    per_class = {}
    for i, c in enumerate(classes):
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        precision = tp / max(tp + fp, 1)
        recall = tp / max(tp + fn, 1)
        f1 = 2 * precision * recall / max(precision + recall, 1e-8)
        support = int(cm[i, :].sum())
        per_class[c] = {"precision": float(precision), "recall": float(recall),
                        "f1": float(f1), "support": support, "tp": tp, "fp": fp, "fn": fn}

    accuracy = sum(1 for gt, pred in zip(all_ground_truth, all_predictions) if gt == pred) / max(len(all_ground_truth), 1)

    binary_correct_gt = [gt == "correct" for gt in all_ground_truth]
    binary_correct_pred = [pred == "correct" for pred in all_predictions]
    tp_b = sum(1 for g, p in zip(binary_correct_gt, binary_correct_pred) if g and p)
    fp_b = sum(1 for g, p in zip(binary_correct_gt, binary_correct_pred) if not g and p)
    fn_b = sum(1 for g, p in zip(binary_correct_gt, binary_correct_pred) if g and not p)
    tn_b = sum(1 for g, p in zip(binary_correct_gt, binary_correct_pred) if not g and not p)
    binary_precision = tp_b / max(tp_b + fp_b, 1)
    binary_recall = tp_b / max(tp_b + fn_b, 1)
    binary_f1 = 2 * binary_precision * binary_recall / max(binary_precision + binary_recall, 1e-8)

    print()
    print("=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"\nTotal test windows: {len(all_ground_truth)}")
    print(f"\nOverall accuracy (5-class):     {accuracy*100:.1f}%")
    print(f"Binary accuracy (correct/wrong): {(tp_b + tn_b) / max(len(all_ground_truth), 1) * 100:.1f}%")
    print(f"Binary precision (correct):     {binary_precision*100:.1f}%")
    print(f"Binary recall (correct):        {binary_recall*100:.1f}%")
    print(f"Binary F1 (correct):            {binary_f1*100:.1f}%")

    print("\n--- Per-class results ---")
    print(f"{'Class':18s} {'Support':>8s} {'Precision':>10s} {'Recall':>10s} {'F1':>8s}")
    for c in classes:
        r = per_class[c]
        if r["support"] == 0 and c == "unknown_wrong":
            continue
        print(f"{c:18s} {r['support']:>8d} {r['precision']*100:>9.1f}% {r['recall']*100:>9.1f}% {r['f1']*100:>7.1f}%")

    print("\n--- Confusion matrix ---")
    header = "True \\ Pred"
    print(f"{header:18s}", end="")
    for c in classes:
        print(f"{c:>15s}", end="")
    print()
    for i, c_true in enumerate(classes):
        if cm[i].sum() == 0 and c_true == "unknown_wrong":
            continue
        print(f"{c_true:18s}", end="")
        for j in range(len(classes)):
            print(f"{cm[i, j]:>15d}", end="")
        print()

    results = {
        "overall_accuracy": float(accuracy),
        "binary_accuracy": float((tp_b + tn_b) / max(len(all_ground_truth), 1)),
        "binary_precision": float(binary_precision),
        "binary_recall": float(binary_recall),
        "binary_f1": float(binary_f1),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        "class_names": classes,
        "total_windows": len(all_ground_truth),
    }
    with open(MODELS_DIR / "evaluation_results.json", "w") as f:
        json.dump(results, f, indent=2)

    fig, ax = plt.subplots(figsize=(9, 7))
    displayed_classes = [c for c in classes if cm[classes.index(c)].sum() > 0 or c != "unknown_wrong"]
    idx_map = [classes.index(c) for c in displayed_classes]
    cm_display = cm[np.ix_(idx_map, idx_map)]
    im = ax.imshow(cm_display, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(displayed_classes)))
    ax.set_yticks(range(len(displayed_classes)))
    ax.set_xticklabels(displayed_classes, rotation=45, ha="right")
    ax.set_yticklabels(displayed_classes)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Ground Truth")
    ax.set_title(f"Confusion Matrix  (accuracy = {accuracy*100:.1f}%)")
    for i in range(len(displayed_classes)):
        for j in range(len(displayed_classes)):
            v = cm_display[i, j]
            color = "white" if v > cm_display.max() / 2 else "black"
            ax.text(j, i, str(v), ha="center", va="center", color=color, fontsize=12)
    plt.colorbar(im)
    plt.tight_layout()
    plt.savefig(MODELS_DIR / "confusion_matrix.png", dpi=100)
    plt.close()

    print(f"\nSaved: {MODELS_DIR / 'evaluation_results.json'}")
    print(f"Saved: {MODELS_DIR / 'confusion_matrix.png'}")


if __name__ == "__main__":
    main()