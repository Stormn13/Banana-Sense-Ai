from pathlib import Path

import backend.config  # noqa: F401  (puts the project root on sys.path)
from src.predict import predict_bytes


class PredictionError(RuntimeError):
    pass


def predict_image_bytes(data: bytes) -> dict:
    try:
        return predict_bytes(data)
    except Exception as error:
        raise PredictionError(str(error)) from error


def predict(image_path: Path) -> dict:
    return predict_image_bytes(Path(image_path).read_bytes())
