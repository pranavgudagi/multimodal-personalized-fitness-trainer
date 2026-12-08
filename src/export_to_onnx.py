"""
export_to_onnx.py
------------------
One-time: convert the trained Keras autoencoder to ONNX so we can run
inference without TensorFlow. ONNX runtime has no protobuf entanglement.
"""

from pathlib import Path
import tensorflow as tf
import tf2onnx

PROJECT_ROOT = Path(__file__).parent.parent
MODELS_DIR = PROJECT_ROOT / "models"

WINDOW_SIZE = 60
N_FEATURES = 17 * 3

print("Loading Keras model...")
model = tf.keras.models.load_model(MODELS_DIR / "autoencoder.keras")

print("Converting to ONNX...")
spec = (tf.TensorSpec((None, WINDOW_SIZE, N_FEATURES), tf.float32, name="window_in"),)
onnx_path = MODELS_DIR / "autoencoder.onnx"

model_proto, _ = tf2onnx.convert.from_keras(
    model,
    input_signature=spec,
    opset=15,
    output_path=str(onnx_path),
)
print(f"Saved: {onnx_path}")

# Quick sanity test
import numpy as np
import onnxruntime as ort

print("\nVerifying ONNX model runs identically to Keras...")
sess = ort.InferenceSession(str(onnx_path))
test_input = np.random.randn(1, WINDOW_SIZE, N_FEATURES).astype(np.float32)

keras_out = model.predict(test_input, verbose=0)
onnx_out = sess.run(None, {"window_in": test_input})[0]

diff = np.abs(keras_out - onnx_out).max()
print(f"Max difference between Keras and ONNX outputs: {diff:.8f}")
if diff < 1e-4:
    print("OK - ONNX model matches Keras output")
else:
    print("WARNING - outputs differ, but might still be usable")