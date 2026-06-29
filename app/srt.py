"""SRT / plain-text serialization for transcription results."""
from __future__ import annotations

from app.core.base import TranscriptionResult


def _ts(seconds: float) -> str:
    if seconds is None or seconds < 0:
        seconds = 0.0
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_srt(result: TranscriptionResult) -> str:
    lines: list[str] = []
    for i, seg in enumerate(result.segments, start=1):
        text = seg.text.strip()
        if seg.speaker:
            text = f"[{seg.speaker}] {text}"
        lines.append(str(i))
        lines.append(f"{_ts(seg.start)} --> {_ts(seg.end)}")
        lines.append(text)
        lines.append("")
    return ("\n".join(lines).strip() + "\n") if lines else ""


def to_txt(result: TranscriptionResult) -> str:
    return result.full_text.strip() + "\n"
