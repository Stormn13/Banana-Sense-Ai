import os
import sys
import tempfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

# Serverless hosts (Vercel) only allow writes to the temp directory, and it is
# not shared between instances, so use /api/predict there instead of the
# upload + analyze pair.
if os.environ.get("VERCEL"):
    UPLOAD_DIR = Path(tempfile.gettempdir()) / "bananasense-uploads"
else:
    UPLOAD_DIR = PROJECT_DIR / "backend" / "storage" / "uploads"

ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# Vercel rejects request bodies over 4.5 MB before they reach the function.
MAX_UPLOAD_BYTES = 4 * 1024 * 1024

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("ALLOWED_ORIGINS", "*").split(",")
    if origin.strip()
]
