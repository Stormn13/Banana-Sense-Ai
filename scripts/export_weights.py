"""Export the trained Keras CNN to a plain NumPy weights file.

The deployed backend (Vercel) runs inference with NumPy only, because
TensorFlow is far larger than Vercel's serverless function size limit.
Re-run this script whenever models/banana_sense_ai_final.keras changes:

    pip install -r requirements-dev.txt
    python scripts/export_weights.py

It writes models/banana_sense_ai_final.npz and checks the NumPy model's
output against TensorFlow on a few random inputs.
"""

import sys
from pathlib import Path

import numpy as np
import tensorflow as tf

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

KERAS_PATH = PROJECT_DIR / "models" / "banana_sense_ai_final.keras"
NPZ_PATH = PROJECT_DIR / "models" / "banana_sense_ai_final.npz"

EXPECTED_LAYERS = [
    "Sequential",  # data augmentation: inactive at inference
    "Conv2D", "BatchNormalization", "Activation", "MaxPooling2D",
    "Conv2D", "BatchNormalization", "Activation", "MaxPooling2D",
    "Conv2D", "BatchNormalization", "Activation", "MaxPooling2D",
    "GlobalAveragePooling2D", "Dense", "Dropout", "Dense",
]


def main() -> None:
    model = tf.keras.models.load_model(KERAS_PATH)
    layer_types = [layer.__class__.__name__ for layer in model.layers]
    if layer_types != EXPECTED_LAYERS:
        raise SystemExit(
            "Model architecture changed; update src/numpy_model.py and "
            f"EXPECTED_LAYERS.\nGot: {layer_types}"
        )

    convs = [l for l in model.layers if l.__class__.__name__ == "Conv2D"]
    norms = [l for l in model.layers if l.__class__.__name__ == "BatchNormalization"]
    denses = [l for l in model.layers if l.__class__.__name__ == "Dense"]

    arrays = {}
    for i, (conv, norm) in enumerate(zip(convs, norms)):
        cfg = conv.get_config()
        assert cfg["padding"] == "same" and tuple(cfg["strides"]) == (1, 1)
        assert not cfg["use_bias"]
        (kernel,) = conv.get_weights()
        gamma, beta, mean, var = norm.get_weights()
        # Fold batch norm into a per-channel scale and shift.
        scale = gamma / np.sqrt(var + norm.epsilon)
        arrays[f"conv{i}_kernel"] = kernel.astype(np.float32)
        arrays[f"conv{i}_scale"] = scale.astype(np.float32)
        arrays[f"conv{i}_shift"] = (beta - mean * scale).astype(np.float32)

    for i, dense in enumerate(denses):
        weights, bias = dense.get_weights()
        arrays[f"dense{i}_weights"] = weights.astype(np.float32)
        arrays[f"dense{i}_bias"] = bias.astype(np.float32)

    np.savez_compressed(NPZ_PATH, **arrays)
    print(f"Wrote {NPZ_PATH.relative_to(PROJECT_DIR)}")

    from src.numpy_model import NumpyCNN

    numpy_model = NumpyCNN(NPZ_PATH)
    rng = np.random.default_rng(0)
    batch = rng.random((4, 128, 128, 3), dtype=np.float32)
    expected = model.predict(batch, verbose=0)
    actual = np.stack([numpy_model.forward(x) for x in batch])
    diff = float(np.abs(expected - actual).max())
    print(f"Max |TF - NumPy| probability difference: {diff:.2e}")
    if diff > 1e-4:
        raise SystemExit("NumPy model does not match TensorFlow")


if __name__ == "__main__":
    main()
