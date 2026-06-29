"""Default production engine: faster-whisper running a CTranslate2 model.

Recommended model: ``ivrit-ai/whisper-large-v3-ct2`` (best on conversational
Hebrew per the ivrit.ai live leaderboard). Runs locally; data never leaves the
machine.

    pip install faster-whisper
"""
from __future__ import annotations

import math

from app.core.base import Segment, TranscriptionResult, Transcriber
from app.core.registry import register


@register("faster_whisper")
class FasterWhisperTranscriber(Transcriber):
    def __init__(self, **params):
        super().__init__(**params)
        self.model_name = params.get("model", "ivrit-ai/whisper-large-v3-ct2")
        self.device = params.get("device", "auto")
        self.compute_type = params.get("compute_type", "int8")
        self.beam_size = int(params.get("beam_size", 5))
        self.vad_filter = bool(params.get("vad_filter", True))
        self.min_silence_ms = int(params.get("min_silence_duration_ms", 500))
        self._model = None  # lazy-loaded; Whisper is slow to load, so do it once

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel  # lazy import
            self._model = WhisperModel(
                self.model_name, device=self.device, compute_type=self.compute_type
            )
        return self._model

    def transcribe(self, audio_path, *, language="he", hints=None):
        model = self._load()
        initial_prompt = ", ".join(hints) if hints else None
        seg_iter, info = model.transcribe(
            audio_path,
            language=language,
            beam_size=self.beam_size,
            word_timestamps=True,
            vad_filter=self.vad_filter,
            vad_parameters={"min_silence_duration_ms": self.min_silence_ms},
            initial_prompt=initial_prompt,
        )

        segments: list[Segment] = []
        texts: list[str] = []
        for s in seg_iter:  # generator -> actual decoding happens here
            confidence = None
            avg_logprob = getattr(s, "avg_logprob", None)
            if avg_logprob is not None:
                confidence = max(0.0, min(1.0, math.exp(avg_logprob)))
            text = s.text.strip()
            segments.append(Segment(start=s.start, end=s.end, text=text, confidence=confidence))
            texts.append(text)

        return TranscriptionResult(
            segments=segments,
            full_text=" ".join(texts).strip(),
            language=getattr(info, "language", language),
            provider=self.name,
            duration=getattr(info, "duration", None),
        )

    def health(self):
        return {"provider": self.name, "model": self.model_name, "loaded": self._model is not None}
