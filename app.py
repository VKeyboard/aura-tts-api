"""Aura TTS API — offline Phonon Arabic TTS over HTTP."""
import io, json, os, threading, time, wave
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

BASE = Path(__file__).parent
MODEL_DIR = Path(os.environ.get("PHONON_MODEL", BASE / "models" / "phonon-40m-ar"))
VOICES_DIR = Path(os.environ.get("VOICES_DIR", BASE / "voices"))
VOICES_JSON = Path(os.environ.get("VOICES_JSON", BASE / "voices.json"))
MAX_CHARS = int(os.environ.get("MAX_CHARS", "400"))
LANG = os.environ.get("PHONON_LANG", "ar")

app = FastAPI(title="Aura TTS API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

_lock = threading.Lock()
_tts = None
_voices = {}


def voices_meta():
    if VOICES_JSON.exists():
        return json.loads(VOICES_JSON.read_text(encoding="utf-8"))
    return []


def get_tts():
    """Load the model once, then reuse it."""
    global _tts
    if _tts is not None:
        return _tts
    with _lock:
        if _tts is not None:
            return _tts
        if not MODEL_DIR.exists():
            raise HTTPException(503, "model directory not found: %s" % MODEL_DIR)
        import ptts

        tts = ptts.TTS(model=str(MODEL_DIR), lang=LANG)
        for f in sorted(VOICES_DIR.glob("*.safetensors")):
            name = f.stem
            try:
                tts.add_voice(name, str(f))
                _voices[name] = True
            except Exception as exc:  # a broken file must not kill the app
                print("voice load failed:", name, exc, flush=True)
        _tts = tts
        return _tts


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_CHARS)
    voice: str | None = None
    speed: float | None = Field(None, ge=-0.5, le=0.6)


def wav_bytes(pcm: np.ndarray, sample_rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes((np.clip(pcm, -1.0, 1.0) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": MODEL_DIR.name,
        "lang": LANG,
        "model_loaded": _tts is not None,
        "voices": len(list(VOICES_DIR.glob("*.safetensors"))),
        "max_chars": MAX_CHARS,
    }


@app.get("/voices")
def voices():
    meta = {v["id"]: v for v in voices_meta()}
    out = []
    for f in sorted(VOICES_DIR.glob("*.safetensors")):
        vid = f.stem
        item = {"id": vid, "name": meta.get(vid, {}).get("name", vid)}
        item.update({k: v for k, v in meta.get(vid, {}).items() if k not in ("id", "name")})
        out.append(item)
    return {"voices": out}


@app.post("/tts")
def tts(req: TTSRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(400, "النص فاضي")
    if len(text) > MAX_CHARS:
        raise HTTPException(413, "النص أطول من الحد المسموح (%d حرف) على الخطة المجانية" % MAX_CHARS)
    engine = get_tts()
    voice = req.voice or None
    if voice and voice not in _voices:
        raise HTTPException(404, "صوت غير معروف: %s" % voice)
    conditions = {}
    if req.speed is not None:
        conditions["duration_delta"] = float(req.speed)
    t0 = time.time()
    try:
        pcm = engine.synth(text, voice=voice, conditions=conditions) if conditions else engine.synth(text, voice=voice)
    except TypeError:
        pcm = engine.synth(text, voice=voice)
    except Exception as exc:
        raise HTTPException(500, "synthesis failed: %s" % exc)
    data = wav_bytes(np.asarray(pcm, dtype=np.float32), engine.sample_rate)
    return Response(
        content=data,
        media_type="audio/wav",
        headers={
            "Content-Disposition": 'inline; filename="aura-tts.wav"',
            "X-Gen-Seconds": "%.2f" % (time.time() - t0),
            "X-Audio-Seconds": "%.2f" % (len(pcm) / engine.sample_rate),
            "Cache-Control": "no-store",
        },
    )


@app.on_event("startup")
def warm():
    if os.environ.get("WARM_ON_START", "0") == "1":
        try:
            get_tts()
        except Exception as exc:
            print("warmup failed:", exc, flush=True)
