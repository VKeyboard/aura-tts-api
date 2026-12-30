# Aura TTS API — deployment package

FastAPI service that runs **Phonon 40m Arabic** offline (no internet at runtime) and serves the built voices.

## Endpoints
- `GET /health` → `{status, model, lang, model_loaded, voices, max_chars}`
- `GET /voices` → `{voices:[{id,name,gender,age,character,f0_hz}]}`
- `POST /tts` `{"text": "...", "voice": "hasan", "speed": 0.0}` → `audio/wav`
  - headers `X-Gen-Seconds`, `X-Audio-Seconds`
  - 413/422 when text is longer than `MAX_CHARS`
- CORS is open (`*`) so the static site on Cloudflare Pages can call it.

## Required settings on the host
| Setting | Value |
|---|---|
| Service type | Web Service, **Docker** |
| Plan | **Free** |
| Health check path | `/health` |
| `MAX_CHARS` | `400` |
| `WARM_ON_START` | `1` |
| `PHONON_LANG` | `ar` (default) |
| `PORT` | provided by the host (Dockerfile reads `${PORT:-8000}`) |

No secrets are needed: the model and voices ship inside the image. Nothing in this repo is a credential.

## Layout
```
app.py              FastAPI app (loads model once, keeps it warm)
requirements.txt    fastapi, uvicorn, numpy, ptts==0.10.2
Dockerfile          python:3.11-slim + deps + model + voices
voices/*.safetensors  10 voice embeddings, [1,512,125] float32
voices.json         voice metadata used by /voices
models/phonon-40m-ar/  model.q8.gguf (74.5 MB) + config/tokenizer files
keepalive.py        ping /health (set AURA_HEALTH_URL), run every 10 min
.github/workflows/keepalive.yml  same ping as a scheduled GitHub Action
deploy_render.sh    create the Render service via API (needs RENDER_API_KEY + REPO_URL)
```

## Measured footprint (local, 1 CPU core)
- RSS with model loaded: ~320 MB  → fits Render free (512 MB) with limited headroom
- Speed: 2.2 s of audio generated in 0.62 s (RTF ≈ 0.28); on 0.1 CPU expect ~10x slower
- Cold start: model load ~0.3 s + voice registration; container start dominated by image pull

## Model files note
`models/phonon-40m-ar/model.q8.gguf` is 74.5 MB and is delivered as 4 split parts
(`model.q8.gguf.part1..4`). Reassemble before building the image:
```
cd models/phonon-40m-ar && cat model.q8.gguf.part* > model.q8.gguf && rm model.q8.gguf.part*
```
