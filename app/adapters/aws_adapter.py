"""AWS Transcribe (batch) adapter: the strongest generic cloud Hebrew engine,
used here as the fallback provider.

Asynchronous flow: upload to S3 -> start job -> poll -> fetch result JSON.

    pip install boto3   # needs AWS creds + an S3 bucket for staging
"""
from __future__ import annotations

import json
import time
import urllib.request
import uuid

from app.core.base import Segment, TranscriptionResult, Transcriber
from app.core.registry import register


@register("aws")
class AWSTranscribeTranscriber(Transcriber):
    def __init__(self, **params):
        super().__init__(**params)
        self.region = params.get("region")
        self.bucket = params.get("bucket")
        self.poll_seconds = int(params.get("poll_seconds", 5))
        self.timeout_seconds = int(params.get("timeout_seconds", 900))
        self.words_per_segment = int(params.get("words_per_segment", 15))

    def transcribe(self, audio_path, *, language="he", hints=None):
        if not self.bucket:
            raise RuntimeError("AWS adapter requires an S3 'bucket' in config.")
        import boto3

        s3 = boto3.client("s3", region_name=self.region)
        transcribe = boto3.client("transcribe", region_name=self.region)

        key = f"asr-uploads/{uuid.uuid4().hex}.wav"
        s3.upload_file(audio_path, self.bucket, key)

        job = f"asr-{uuid.uuid4().hex}"
        transcribe.start_transcription_job(
            TranscriptionJobName=job,
            LanguageCode="he-IL" if language == "he" else language,
            MediaFormat="wav",
            Media={"MediaFileUri": f"s3://{self.bucket}/{key}"},
        )

        deadline = time.time() + self.timeout_seconds
        state = "IN_PROGRESS"
        status = {}
        while time.time() < deadline:
            status = transcribe.get_transcription_job(TranscriptionJobName=job)
            state = status["TranscriptionJob"]["TranscriptionJobStatus"]
            if state in ("COMPLETED", "FAILED"):
                break
            time.sleep(self.poll_seconds)
        if state != "COMPLETED":
            raise RuntimeError(f"AWS Transcribe did not complete (state={state}).")

        uri = status["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
        with urllib.request.urlopen(uri) as r:
            payload = json.loads(r.read().decode("utf-8"))

        return self._parse(payload, language)

    def _parse(self, payload: dict, language: str) -> TranscriptionResult:
        results = payload.get("results", {})
        full_text = results.get("transcripts", [{}])[0].get("transcript", "")

        segments: list[Segment] = []
        words: list[str] = []
        start_t = end_t = None
        for item in results.get("items", []):
            if item["type"] == "pronunciation":
                t0, t1 = float(item["start_time"]), float(item["end_time"])
                if start_t is None:
                    start_t = t0
                end_t = t1
                words.append(item["alternatives"][0]["content"])
                if len(words) >= self.words_per_segment:
                    segments.append(Segment(start=start_t, end=end_t, text=" ".join(words)))
                    words, start_t = [], None
            elif item["type"] == "punctuation" and words:
                words[-1] += item["alternatives"][0]["content"]
        if words:
            segments.append(Segment(start=start_t or 0.0, end=end_t or 0.0, text=" ".join(words)))
        if not segments and full_text:
            segments = [Segment(start=0.0, end=end_t or 0.0, text=full_text)]

        return TranscriptionResult(
            segments=segments,
            full_text=full_text.strip(),
            language=language,
            provider=self.name,
        )
