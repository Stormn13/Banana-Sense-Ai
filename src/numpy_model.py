"""TensorFlow-free inference for the BananaSense CNN.

Mirrors models/banana_sense_ai_final.keras layer for layer, using weights
exported by scripts/export_weights.py. It needs only NumPy and Pillow, so it
fits in a Vercel serverless function.
"""

import io
from pathlib import Path

import numpy as np
from PIL import Image

INPUT_SIZE = 128


class NumpyCNN:
    def __init__(self, weights_path: Path):
        with np.load(weights_path) as data:
            self.convs = [
                (data[f"conv{i}_kernel"], data[f"conv{i}_scale"], data[f"conv{i}_shift"])
                for i in range(3)
            ]
            self.denses = [
                (data[f"dense{i}_weights"], data[f"dense{i}_bias"]) for i in range(2)
            ]

    def forward(self, image: np.ndarray) -> np.ndarray:
        """image: float32 array (128, 128, 3) in [0, 1]. Returns class probabilities."""
        x = image.astype(np.float32, copy=False)
        for kernel, scale, shift in self.convs:
            x = _conv3x3_same(x, kernel)
            x = np.maximum(x * scale + shift, 0.0)  # batch norm + ReLU
            x = _max_pool_2x2(x)
        x = x.mean(axis=(0, 1))  # global average pooling

        (w1, b1), (w2, b2) = self.denses
        x = np.maximum(x @ w1 + b1, 0.0)  # dropout is a no-op at inference
        logits = x @ w2 + b2
        exp = np.exp(logits - logits.max())
        return exp / exp.sum()


def _conv3x3_same(x: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    h, w, c = x.shape
    padded = np.pad(x, ((1, 1), (1, 1), (0, 0)))
    # Patches shaped (h, w, 3, 3, c) to match the (3, 3, c, out) kernel layout.
    patches = np.lib.stride_tricks.sliding_window_view(padded, (3, 3), axis=(0, 1))
    patches = patches.transpose(0, 1, 3, 4, 2).reshape(h * w, 9 * c)
    return (patches @ kernel.reshape(9 * c, -1)).reshape(h, w, -1)


def _max_pool_2x2(x: np.ndarray) -> np.ndarray:
    h, w, c = x.shape
    x = x[: h - h % 2, : w - w % 2]
    return x.reshape(h // 2, 2, w // 2, 2, c).max(axis=(1, 3))


def load_image(data: bytes) -> np.ndarray:
    """Decode image bytes to a (128, 128, 3) float32 array in [0, 1].

    Matches the training pipeline: tf.io.decode_image(channels=3) followed by
    tf.image.resize (bilinear, half-pixel centers, no antialiasing) and /255.
    """
    with Image.open(io.BytesIO(data)) as img:
        img.seek(0)  # first frame of animated images, like expand_animations=False
        rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    return _resize_bilinear(rgb, INPUT_SIZE, INPUT_SIZE) / 255.0


def _resize_bilinear(image: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    in_h, in_w = image.shape[:2]

    def axis(in_size: int, out_size: int):
        coords = (np.arange(out_size) + 0.5) * (in_size / out_size) - 0.5
        coords = np.clip(coords, 0, in_size - 1)
        low = np.floor(coords).astype(np.int64)
        high = np.minimum(low + 1, in_size - 1)
        return low, high, (coords - low).astype(np.float32)

    y0, y1, wy = axis(in_h, out_h)
    x0, x1, wx = axis(in_w, out_w)
    wy = wy[:, None, None]
    wx = wx[None, :, None]

    top = image[y0][:, x0] * (1 - wx) + image[y0][:, x1] * wx
    bottom = image[y1][:, x0] * (1 - wx) + image[y1][:, x1] * wx
    return top * (1 - wy) + bottom * wy
