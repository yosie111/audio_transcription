"""Mock transcriber.

Requires no dependencies, models, or network. Lets you exercise the full
upload -> preprocess -> result -> UI flow offline. Swap to a real provider in
config.yaml for production.
"""
from __future__ import annotations

from app.core.base import Segment, TranscriptionResult, Transcriber
from app.core.registry import register


@register("mock")
class MockTranscriber(Transcriber):
    def transcribe(self, audio_path, *, language="he", hints=None):
        demo = [
            (0.0, 2.4, "שלום, הגעתם למוקד השירות."),
            (2.4, 5.1, "אני כאן רק כדי להדגים את זרימת התמלול."),
            (5.1, 8.0, "החליפו את הספק בקובץ התצורה כדי לקבל תמלול אמיתי."),
        ]
        segments = [Segment(start=s, end=e, text=t, confidence=0.99) for s, e, t in demo]
        full_text = " ".join(t for _, _, t in demo)
        return TranscriptionResult(
            segments=segments,
            full_text=full_text,
            language=language,
            provider=self.name,
            duration=demo[-1][1],
            raw={"note": "mock output - not a real transcription"},
        )
