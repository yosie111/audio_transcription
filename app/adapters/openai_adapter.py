"""OpenAI Whisper API adapter (whisper-1 / gpt-4o-transcribe).

    pip install openai   # set OPENAI_API_KEY (or pass api_key in config)
"""
from __future__ import annotations

from app.core.base import Segment, TranscriptionResult, Transcriber
from app.core.registry import register


@register("openai_api")
class OpenAIWhisperTranscriber(Transcriber):
    def __init__(self, **params):
        super().__init__(**params)
        self.model = params.get("model", "whisper-1")
        self.api_key = params.get("api_key") or None
        self._client = None

    def _client_(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(api_key=self.api_key) if self.api_key else OpenAI()
        return self._client

    def transcribe(self, audio_path, *, language="he", hints=None):
        client = self._client_()
        prompt = ", ".join(hints) if hints else None
        with open(audio_path, "rb") as f:
            resp = client.audio.transcriptions.create(
                model=self.model,
                file=f,
                language=language,
                response_format="verbose_json",
                prompt=prompt,
            )
        data = resp.model_dump() if hasattr(resp, "model_dump") else dict(resp)

        segments = [
            Segment(start=s.get("start", 0.0), end=s.get("end", 0.0), text=(s.get("text") or "").strip())
            for s in (data.get("segments") or [])
        ]
        full_text = (data.get("text") or " ".join(s.text for s in segments)).strip()
        if not segments and full_text:
            segments = [Segment(start=0.0, end=data.get("duration", 0.0) or 0.0, text=full_text)]

        return TranscriptionResult(
            segments=segments,
            full_text=full_text,
            language=data.get("language", language),
            provider=self.name,
            duration=data.get("duration"),
        )
