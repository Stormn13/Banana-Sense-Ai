from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.config import ALLOWED_SUFFIXES, MAX_UPLOAD_BYTES
from backend.schemas import AnalysisResponse
from backend.services.predictor import PredictionError, predict, predict_image_bytes
from backend.services.shelf_life import estimate
from backend.services.storage import (
    ImageNotFoundError,
    InvalidImageError,
    resolve_image,
)

router = APIRouter(tags=["analysis"])


def _build_response(image_id: str | None, prediction: dict) -> AnalysisResponse:
    shelf_life = estimate(prediction["predicted_class"])

    return AnalysisResponse(
        image_id=image_id,
        predicted_class=prediction["predicted_class"],
        confidence=prediction["confidence"],
        shelf_life_days=shelf_life["shelf_life_days"],
        advice=shelf_life["advice"],
    )


@router.post("/predict", response_model=AnalysisResponse)
def predict_upload(image: UploadFile = File(...)):
    """Classify an uploaded image in one request. Nothing is written to disk."""
    suffix = Path(image.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=415, detail=f"Unsupported image type: {suffix or 'unknown'}"
        )

    data = image.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image is larger than 4 MB")

    try:
        prediction = predict_image_bytes(data)
    except PredictionError as error:
        raise HTTPException(status_code=422, detail="Could not process image") from error

    return _build_response(None, prediction)


@router.post("/analyze/{image_id}", response_model=AnalysisResponse)
def analyze_image(image_id: str):
    try:
        path = resolve_image(image_id)
    except InvalidImageError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except ImageNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    try:
        prediction = predict(path)
    except PredictionError as error:
        raise HTTPException(status_code=422, detail="Could not process image") from error

    return _build_response(image_id, prediction)
