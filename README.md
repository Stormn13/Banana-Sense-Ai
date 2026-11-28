# BananaSense AI

Banana ripeness grading: a CNN classifies a photo as Green, Semi-ripe, Ripe or
Overripe, and the API adds a shelf-life estimate. React frontend in
[`frontend/`](frontend/), FastAPI backend in [`backend/`](backend/).

## Layout

| Path | What |
| --- | --- |
| `frontend/` | React + Vite + Tailwind UI |
| `backend/` | FastAPI app, routes under `/api` |
| `src/numpy_model.py` | TensorFlow-free inference used in production |
| `models/banana_sense_ai_final.keras` | trained model (source of truth) |
| `models/banana_sense_ai_final.npz` | NumPy export of that model, used at runtime |
| `scripts/export_weights.py` | regenerates the `.npz` from the `.keras` file |

## API

- `POST /api/predict` — multipart field `image` (jpg, png, webp, bmp; max 4 MB).
  Returns `predicted_class`, `confidence` (%), `shelf_life_days`, `advice`.
  Stateless: the image is never written to disk.
- `GET /api/health`
- `POST /api/upload-image` + `POST /api/analyze/{image_id}` — older two-step flow
  that stores uploads on disk. Works locally; not reliable on serverless hosts.
- Interactive docs at `/api/docs`.

## Run locally

```sh
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000

cd frontend
npm install --include=dev
npm run dev                      # http://localhost:5173, proxies /api to :8000
```

## Deploy to Vercel

The repo deploys as one Vercel project with two
[services](https://vercel.com/docs/services) on the same domain (see
[`vercel.json`](vercel.json)):

| Service | Root | Framework | Public path |
| --- | --- | --- | --- |
| `api` | `.` | FastAPI, entrypoint `backend.main:app` | `/api/*` |
| `web` | `frontend` | Vite | everything else |

The browser calls `/api/*` on the same origin, so no service bindings are
needed. Run both together locally with `vercel dev`.

1. Import the GitHub repo in Vercel (**Add New → Project**).
2. Leave **Root Directory** as the repo root. Build settings come from each
   service in `vercel.json`.
3. Deploy.

Or from the CLI: `npm i -g vercel`, then `vercel` (preview) / `vercel --prod`.

Optional environment variables:

| Variable | Where | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | frontend build | Use an API on another domain. Leave unset on Vercel. |
| `ALLOWED_ORIGINS` | API | Comma-separated CORS origins (default `*`). |

### Why no TensorFlow in production

TensorFlow is larger than Vercel's Python function size limit, so the deployed
API runs the same CNN in NumPy. `scripts/export_weights.py` exports the weights
and checks the NumPy forward pass against TensorFlow. Images are decoded with
Pillow instead of `tf.io`. JPEG pixels can differ from TensorFlow's decoder by
a few levels, which only changes the result for images that are already a
near tie between two classes.

## Training and notebooks

```sh
pip install -r requirements-dev.txt   # adds TensorFlow, pandas, scikit-learn, ...
```

If you retrain or replace `models/banana_sense_ai_final.keras`, run
`python scripts/export_weights.py` and commit the updated `.npz`.
