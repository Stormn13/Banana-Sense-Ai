import json
from pathlib import Path

import numpy as np

from src.numpy_model import NumpyCNN, load_image

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent.parent

# NumPy export of models/banana_sense_ai_final.keras (see scripts/export_weights.py)
MODEL_PATH = PROJECT_DIR / "models" / "banana_sense_ai_final.npz"
CLASS_PATH = PROJECT_DIR / "models" / "class_names.json"

# Load class names
with open(CLASS_PATH, "r") as file:
    CLASS_NAMES = json.load(file)["class_names"]

# Load trained model
model = NumpyCNN(MODEL_PATH)


def predict_bytes(data: bytes) -> dict:
    """Classify an encoded image (JPEG/PNG/WebP/BMP bytes)."""
    probabilities = model.forward(load_image(data))
    predicted_index = int(np.argmax(probabilities))

    return {
        "predicted_class": CLASS_NAMES[predicted_index],
        "confidence": round(float(probabilities[predicted_index] * 100), 2),
    }


def predict_ripeness(image_path):
    image_path = Path(image_path)

    if not image_path.is_file():
        raise FileNotFoundError(f"Image not found: {image_path}")

    return predict_bytes(image_path.read_bytes())
