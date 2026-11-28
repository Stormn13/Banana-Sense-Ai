from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import ALLOWED_ORIGINS
from backend.routes import analysis, images

app = FastAPI(
    title="BananaSense AI",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

# On Vercel the frontend and API share an origin, so CORS only matters when the
# frontend is hosted elsewhere. Set ALLOWED_ORIGINS to a comma-separated list.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials="*" not in ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(images.router, prefix="/api")
app.include_router(analysis.router, prefix="/api")


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
