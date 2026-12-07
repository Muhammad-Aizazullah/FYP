# Local Semantic Video Search

EyeSecure indexes completed recordings into frame-level CLIP embeddings. Search supports both natural-language descriptions and reference images.

## Data flow

1. A recording is marked completed.
2. When `AI_INDEXING_ENABLED=true`, the background recording index worker picks up completed recordings.
3. FFmpeg extracts JPEG frames at the configured interval. The interval is increased automatically when needed to respect the maximum frame count per recording.
4. The local CLIP model creates normalized image embeddings.
5. Embeddings and frame metadata are stored in PostgreSQL. Frame preview images are stored under `STORAGE_PATH/search-index`.
6. Text or image queries are embedded by the same local CLIP model.
7. NumPy cosine similarity ranks matching frames. Search results are filtered by the user's camera permissions.

Video and image inference runs locally. The default model is `openai/clip-vit-base-patch32`. The model weights may be downloaded from Hugging Face the first time the model is loaded; the video frames and search queries are not sent to a hosted inference API.

## Optional installation and configuration

Install the backend AI extra:

```powershell
cd backend
pip install -e ".[ai]"
```

Configure the environment:

- `AI_INDEXING_ENABLED=true`
- `CLIP_MODEL_ID=openai/clip-vit-base-patch32`
- `AI_MODEL_LOCAL_ONLY=false` for the first model download
- `AI_FRAME_INTERVAL_SECONDS=10`
- `AI_MAX_FRAMES_PER_RECORDING=500`
- `AI_MAX_UPLOAD_MB=10`

After the model has been cached locally, deployments without model-download access can set `AI_MODEL_LOCAL_ONLY=true`.

## API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/search/status` | Index progress visible to the current user |
| POST | `/api/search/text` | Search by natural-language description |
| POST | `/api/search/image` | Search by uploaded reference image |
| GET | `/api/search/frames/{frame_id}/preview` | Permission-checked frame preview |
| POST | `/api/search/reindex/{recording_id}` | Manager-only retry of a completed recording |

Search POST requests require CSRF validation. Image uploads accept JPEG, PNG, or WebP and are limited by `AI_MAX_UPLOAD_MB`.

## Index lifecycle

Recordings have `pending`, `processing`, `completed`, or `failed` index states. The worker makes up to three attempts. Managers can request a reindex for a completed recording. Retention and recording deletion also remove the corresponding frame images and database embeddings.

## Current vector search implementation

The first implementation stores normalized vectors in PostgreSQL and ranks the accessible frame set using NumPy cosine similarity. This is suitable for the current FYP-scale dataset. A dedicated FAISS or Qdrant index can replace the in-process ranking layer when the dataset size or latency requirements justify it.

## Operational notes

- The AI extra includes PyTorch, Transformers, and Pillow; it is intentionally optional so the core backend and CI do not download large model runtimes.
- CPU inference is supported. CUDA is selected automatically when available.
- The first model load can take time and requires the model weights to be available locally.
- Keep the application storage volume persistent because frame previews live under `STORAGE_PATH/search-index`.
- The recording index worker runs in the API process. Use one API worker unless the worker and vector index are moved to a shared job system.
