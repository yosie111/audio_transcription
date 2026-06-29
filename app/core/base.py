"""Core domain types and the Transcriber interface.

Every transcription backend implements `Transcriber`. The rest of the
application depends only on this abstraction, never on a concrete provider.
That is what makes swapping models a config change rather than a code change.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class Segment:
    start: float                       # seconds
    end: float                         # seconds
    text: str
    speaker: str | None = None
    confidence: float | None = None    # 0..1 when the backend exposes it

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TranscriptionResult:
    segments: list[Segment]
    full_text: str
    language: str
    provider: str
    duration: float | None = None      # audio length in seconds
    raw: dict[str, Any] | None = None  # provider-specific payload, optional

    def to_dict(self, include_raw: bool = False) -> dict[str, Any]:
        data: dict[str, Any] = {
            "provider": self.provider,
            "language": self.language,
            "duration": self.duration,
            "full_text": self.full_text,
            "segments": [s.to_dict() for s in self.segments],
        }
        if include_raw:
            data["raw"] = self.raw
        return data


class Transcriber(ABC):
    """Provider-agnostic transcription interface.

    Concrete adapters register themselves with ``@register("name")`` and are
    instantiated by the factory from the active config block. Heavy imports
    (torch, faster_whisper, boto3, ...) MUST happen lazily inside the adapter
    so that importing the module never requires the dependency to be present.
    """

    name: str = "base"

    def __init__(self, **params: Any) -> None:
        self.params = params

    @abstractmethod
    def transcribe(
        self,
        audio_path: str,
        *,
        language: str = "he",
        hints: list[str] | None = None,
    ) -> TranscriptionResult:
        """Transcribe a preprocessed audio file and return a unified result."""
        raise NotImplementedError

    def health(self) -> dict[str, Any]:
        """Lightweight readiness probe. Override to verify creds/model load."""
        return {"provider": self.name, "ready": True}
