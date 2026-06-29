"""Audio preprocessing via ffmpeg.

Implements the three audio profiles from the plan: attached file, voicemail,
and call-center (telephony), all feeding one shared pipeline.

Reference recipe:
    ffmpeg -y -i in -vn -acodec pcm_s16le -ar 16000 -ac 1 \
           -af loudnorm=I=-16:TP=-1.5:LRA=11 out.wav

Telephony keeps its native 8 kHz instead of upsampling (upsampling 8 kHz
telephony can hurt accuracy).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


class PreprocessError(RuntimeError):
    pass


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise PreprocessError(
            "ffmpeg/ffprobe not found on PATH. Install ffmpeg to enable preprocessing."
        )


@dataclass
class AudioInfo:
    codec: str | None
    duration: float | None
    sample_rate: int | None
    channels: int | None
    has_audio: bool


def probe(path: str) -> AudioInfo:
    """Inspect real codec/duration/sample_rate/channels. Never trust the extension."""
    _require_ffmpeg()
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0:
        raise PreprocessError(f"ffprobe failed: {out.stderr.strip()}")
    data = json.loads(out.stdout or "{}")
    astream = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None
    )
    fmt = data.get("format", {})
    duration = None
    if astream and astream.get("duration"):
        duration = float(astream["duration"])
    elif fmt.get("duration"):
        duration = float(fmt["duration"])
    return AudioInfo(
        codec=astream.get("codec_name") if astream else None,
        duration=duration,
        sample_rate=int(astream["sample_rate"]) if astream and astream.get("sample_rate") else None,
        channels=int(astream["channels"]) if astream and astream.get("channels") else None,
        has_audio=astream is not None,
    )


# Audio-type profiles -> preprocessing knobs.
PROFILES: dict[str, dict] = {
    "file":        dict(target_sr=16000, channels=1, loudnorm=True,  denoise=False, telephony=False),
    "voicemail":   dict(target_sr=16000, channels=1, loudnorm=True,  denoise=True,  telephony=False),
    "call_center": dict(target_sr=None,  channels=1, loudnorm=True,  denoise=False, telephony=True),
}


def preprocess(
    input_path: str,
    *,
    audio_type: str = "file",
    target_sr: int | None = 16000,
    channels: int = 1,
    loudnorm: bool = True,
    denoise: bool = False,
    out_dir: str | None = None,
) -> tuple[str, AudioInfo]:
    """Normalize audio for ASR and return ``(wav_path, original_info)``.

    The chosen profile sets defaults; explicit kwargs from config win.
    """
    _require_ffmpeg()
    info = probe(input_path)
    if not info.has_audio:
        raise PreprocessError("No audio stream found in the uploaded file.")

    profile = PROFILES.get(audio_type, PROFILES["file"]).copy()
    telephony = profile["telephony"]

    sr = target_sr if target_sr is not None else profile["target_sr"]
    if telephony:
        # Never upsample telephony; keep the native rate (usually 8 kHz).
        sr = info.sample_rate or 8000

    use_loudnorm = loudnorm if loudnorm is not None else profile["loudnorm"]
    use_denoise = denoise or profile["denoise"]

    out_base = Path(out_dir) if out_dir else Path(tempfile.mkdtemp())
    out_base.mkdir(parents=True, exist_ok=True)
    out_path = str(out_base / "preprocessed.wav")

    filters: list[str] = []
    if use_denoise:
        filters.append("afftdn")                       # gentle spectral denoise
    if use_loudnorm:
        filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")  # EBU R128

    cmd = ["ffmpeg", "-y", "-i", input_path, "-vn", "-acodec", "pcm_s16le", "-ac", str(channels)]
    if sr:
        cmd += ["-ar", str(sr)]
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += [out_path]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise PreprocessError(f"ffmpeg failed: {res.stderr.strip()[-500:]}")
    return out_path, info
