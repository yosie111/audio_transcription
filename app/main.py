"""FastAPI server: upload audio -> preprocess -> transcribe -> JSON/SRT.

Serves the upload UI at ``/``. The active model is chosen by config; the UI
can also request a specific configured provider per call.
"""
from __future__ import annotations

import logging
import os
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from app.config import load_config
from app.core.factory import build_transcriber
from app.core.preprocess import PreprocessError, preprocess
from app.core.registry import available_providers
from app.srt import to_srt

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("asr")

CFG = load_config()
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Hebrew ASR Server", version="1.0")

# Build transcribers once and cache them (model loading is expensive).
_cache: dict[str, object] = {}


def get_transcriber(provider: str | None = None):
    name = provider or CFG["transcription"]["provider"]
    if name not in _cache:
        _cache[name] = build_transcriber(CFG, provider=name)
    return _cache[name]


# Warm the default provider at import (mock loads instantly).
get_transcriber()


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    t = get_transcriber()
    return {"status": "ok", "active_provider": t.name, **t.health()}


@app.get("/api/providers")
def providers():
    configured = list((CFG["transcription"].get("providers") or {}).keys())
    return {
        "active": CFG["transcription"]["provider"],
        "fallback": CFG["transcription"].get("fallback"),
        "configured": configured,
        "registered": available_providers(),
    }


@app.post("/api/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    language: str = Form("he"),
    audio_type: str = Form("file"),
    provider: str | None = Form(None),
    hints: str | None = Form(None),
):
    workdir = tempfile.mkdtemp(prefix="asr_")
    try:
        # 1) persist the upload
        raw_path = os.path.join(workdir, file.filename or "upload.bin")
        with open(raw_path, "wb") as out:
            shutil.copyfileobj(file.file, out)

        # 2) preprocess (if ffmpeg is missing, fall back to the raw file)
        pp = CFG.get("preprocess", {})
        audio_path = raw_path
        info = None
        try:
            audio_path, info = preprocess(
                raw_path,
                audio_type=audio_type,
                target_sr=pp.get("target_sr", 16000),
                channels=pp.get("channels", 1),
                loudnorm=pp.get("loudnorm", True),
                out_dir=workdir,
            )
        except PreprocessError as exc:
            log.warning("Preprocess skipped: %s", exc)

        # 3) transcribe, with automatic fallback on failure
        hint_list = [h.strip() for h in hints.split(",")] if hints else None
        chosen = provider or CFG["transcription"]["provider"]
        try:
            result = get_transcriber(chosen).transcribe(
                audio_path, language=language, hints=hint_list
            )
        except Exception as primary_err:
            fallback = CFG["transcription"].get("fallback")
            if not fallback or fallback == chosen:
                raise HTTPException(status_code=500, detail=f"Transcription failed: {primary_err}")
            log.warning("Provider '%s' failed (%s); falling back to '%s'", chosen, primary_err, fallback)
            result = get_transcriber(fallback).transcribe(
                audio_path, language=language, hints=hint_list
            )

        payload = result.to_dict()
        payload["srt"] = to_srt(result)
        if info is not None:
            payload["source"] = {
                "codec": info.codec,
                "sample_rate": info.sample_rate,
                "channels": info.channels,
                "duration": info.duration,
            }
        return JSONResponse(payload)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
