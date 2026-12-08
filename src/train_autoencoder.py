"""
train_autoencoder.py
---------------------
STAGE 3b: Train the LSTM autoencoder on correct-form windows.

Architecture:
  Input:   (60, 51)   - 60 frames, 17 joints x 3 coords, flattened
  Encoder: LSTM(128) -> Dense(128) latent
  Decoder: RepeatVector(60) -> LSTM(128) -> TimeDistributed(Dense(51))
  Output:  (60, 51)   - reconstructed sequence

Loss: MSE between input and reconstructed output.
The model learns to compress and rebuild "normal" motion. At inference,
high reconstruction error = motion didn't match training distribution = bad form.
"""

import json
import argparse
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import tensorflow as tf
from tensorflow.keras import layers, models, callbacks, optimizers


PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR     = PROJECT_ROOT / "data" / "windows"
MODELS_DIR   = PROJECT_ROOT / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


WINDOW_SIZE   = 60
N_JOINTS      = 17
N_COORDS      = 3
N_FEATURES    = N_JOINTS * N_COORDS

LATENT_DIM    = 128
LSTM_UNITS    = 128
LEARNING_RATE = 1e-3
BATCH_SIZE    = 16
MAX_EPOCHS    = 200
PATIENCE      = 25


def build_autoencoder():
    inputs = layers.Input(shape=(WINDOW_SIZE, N_FEATURES), name="window_in")
    x = layers.LSTM(LSTM_UNITS, return_sequences=False, name="encoder_lstm")(inputs)
    latent = layers.Dense(LATENT_DIM, activation="relu", name="latent")(x)
    x = layers.RepeatVector(WINDOW_SIZE, name="repeat_for_decoder")(latent)
    x = layers.LSTM(LSTM_UNITS, return_sequences=True, name="decoder_lstm")(x)
    outputs = layers.TimeDistributed(
        layers.Dense(N_FEATURES, activation="linear"),
        name="frame_reconstruction"
    )(x)
    return models.Model(inputs, outputs, name="lstm_autoencoder")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=MAX_EPOCHS)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--lr", type=float, default=LEARNING_RATE)
    args = parser.parse_args()

    X_train = np.load(DATA_DIR / "X_train.npy")
    X_val   = np.load(DATA_DIR / "X_val.npy")
    print(f"Loaded X_train: {X_train.shape}")
    print(f"Loaded X_val  : {X_val.shape}")
    print()

    X_train_flat = X_train.reshape(X_train.shape[0], WINDOW_SIZE, N_FEATURES)
    X_val_flat   = X_val.reshape(X_val.shape[0],     WINDOW_SIZE, N_FEATURES)

    model = build_autoencoder()
    model.compile(
        optimizer=optimizers.Adam(learning_rate=args.lr),
        loss="mse",
        metrics=["mae"],
    )
    model.summary()
    print()

    ckpt_path = MODELS_DIR / "autoencoder.keras"

    cb_list = [
        callbacks.ModelCheckpoint(
            filepath=str(ckpt_path),
            monitor="val_loss",
            save_best_only=True,
            mode="min",
            verbose=1,
        ),
        callbacks.EarlyStopping(
            monitor="val_loss",
            patience=PATIENCE,
            restore_best_weights=True,
            verbose=1,
        ),
        callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.5,
            patience=10,
            min_lr=1e-6,
            verbose=1,
        ),
    ]

    print(f"Training: batch_size={args.batch_size}, max_epochs={args.epochs}")
    print()
    history = model.fit(
        X_train_flat, X_train_flat,
        validation_data=(X_val_flat, X_val_flat),
        batch_size=args.batch_size,
        epochs=args.epochs,
        callbacks=cb_list,
        verbose=2,
        shuffle=True,
    )

    hist = {k: [float(x) for x in v] for k, v in history.history.items()}
    hist["best_val_loss"] = float(min(hist["val_loss"]))
    hist["best_epoch"]    = int(np.argmin(hist["val_loss"]) + 1)
    hist["total_epochs"]  = int(len(hist["val_loss"]))

    with open(MODELS_DIR / "training_history.json", "w") as f:
        json.dump(hist, f, indent=2)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].plot(hist["loss"],     label="train", color="steelblue")
    axes[0].plot(hist["val_loss"], label="val",   color="darkorange")
    axes[0].set_xlabel("Epoch"); axes[0].set_ylabel("MSE loss")
    axes[0].set_title("Loss"); axes[0].legend(); axes[0].grid(alpha=0.3)
    axes[0].set_yscale("log")

    axes[1].plot(hist["mae"],     label="train MAE", color="steelblue")
    axes[1].plot(hist["val_mae"], label="val MAE",   color="darkorange")
    axes[1].set_xlabel("Epoch"); axes[1].set_ylabel("MAE")
    axes[1].set_title("Mean absolute error"); axes[1].legend(); axes[1].grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(MODELS_DIR / "training_curves.png", dpi=100)
    print()
    print(f"Saved model       : {ckpt_path}")
    print(f"Saved history     : {MODELS_DIR / 'training_history.json'}")
    print(f"Saved curves plot : {MODELS_DIR / 'training_curves.png'}")
    print()
    print(f"Best val_loss: {hist['best_val_loss']:.6f} at epoch {hist['best_epoch']}")
    print(f"Total epochs : {hist['total_epochs']}")

    best_train = min(hist["loss"][:hist["best_epoch"]])
    best_val   = hist["best_val_loss"]
    ratio = best_val / max(best_train, 1e-8)

    print()
    print("=" * 60)
    print("DATA SUFFICIENCY CHECKPOINT")
    print("=" * 60)
    print(f"Best train loss : {best_train:.6f}")
    print(f"Best val loss   : {best_val:.6f}")
    print(f"Val / Train     : {ratio:.2f}x")
    print()
    if ratio < 1.5:
        verdict = "HEALTHY - train and val converge similarly. Proceed."
    elif ratio < 3.0:
        verdict = "MILD OVERFIT - acceptable for marginal datasets. Proceed cautiously."
    else:
        verdict = "OVERFIT - val loss much higher than train. Recommend more data."
    print(f"Verdict: {verdict}")


if __name__ == "__main__":
    main()