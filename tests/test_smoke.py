"""Smoke tests: no GPU, no network, no API keys required."""
import os
import struct
import wave

from app.config import load_config
from app.core.factory import build_transcriber
from app.core.preprocess import PROFILES, preprocess
from app.core.registry import available_providers
from app.srt import to_srt, to_txt


def _make_wav(path, seconds=1, sr=16000):
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(struct.pack("<" + "h" * sr * seconds, *([0] * sr * seconds)))


def test_registry_has_all_adapters():
    for name in ("mock", "faster_whisper", "openai_api", "groq", "aws"):
        assert name in available_providers(), f"{name} not registered"


def test_mock_transcribe_and_srt():
    cfg = {"transcription": {"provider": "mock", "providers": {"mock": {"params": {}}}}}
    t = build_transcriber(cfg)
    result = t.transcribe("ignored.wav", language="he")
    assert result.provider == "mock"
    assert result.full_text
    assert len(result.segments) == 3

    srt = to_srt(result)
    assert "1\n00:00:00,000 --> 00:00:02,400" in srt
    assert to_txt(result).strip() == result.full_text.strip()


def test_config_loads_and_env_expands(tmp_path):
    os.environ["GROQ_API_KEY"] = "test-key-123"
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        "transcription:\n  provider: groq\n  providers:\n"
        "    groq:\n      params:\n        api_key: ${GROQ_API_KEY}\n",
        encoding="utf-8",
    )
    cfg = load_config(str(cfg_file))
    assert cfg["transcription"]["providers"]["groq"]["params"]["api_key"] == "test-key-123"


def test_preprocess_profiles(tmp_path):
    src = tmp_path / "in.wav"
    _make_wav(str(src), seconds=1, sr=44100)
    for audio_type in PROFILES:
        out, info = preprocess(str(src), audio_type=audio_type, out_dir=str(tmp_path / audio_type))
        assert os.path.exists(out)
        assert info.has_audio


if __name__ == "__main__":
    import sys
    import tempfile

    test_registry_has_all_adapters()
    test_mock_transcribe_and_srt()
    with tempfile.TemporaryDirectory() as d:
        from pathlib import Path
        test_config_loads_and_env_expands(Path(d))
    with tempfile.TemporaryDirectory() as d:
        from pathlib import Path
        test_preprocess_profiles(Path(d))
    print("All smoke tests passed.")
    sys.exit(0)
