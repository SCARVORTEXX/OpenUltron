"""Tests for the Fish Speech msgpack TTS backend."""

from __future__ import annotations

import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from ultron.core.registry import TTSRegistry
from ultron.speech.fish_speech_tts import FishSpeechTTSBackend


class _Response:
    def __init__(self, content=b"", payload=None):
        self.content = content
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_fish_speech_backend_registered():
    # The shared test fixture clears registries between tests. Re-run this
    # module's registration hook after that reset, as application startup does.
    import ultron.speech.fish_speech_tts as fish_speech_tts

    importlib.reload(fish_speech_tts)
    assert TTSRegistry.contains("fish_speech")


def test_fish_speech_sends_msgpack_and_returns_audio(monkeypatch):
    captured = {}
    monkeypatch.setitem(
        sys.modules,
        "ormsgpack",
        SimpleNamespace(packb=lambda payload: json.dumps(payload).encode()),
    )

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return _Response(content=b"fake-wav-audio")

    monkeypatch.setenv("FISH_SPEECH_API_KEY", "test-token")
    with patch("ultron.speech.fish_speech_tts.httpx.post", side_effect=fake_post):
        result = FishSpeechTTSBackend().synthesize(
            "Hello from ULTRON",
            voice_id="my-saved-voice",
            output_format="wav",
        )

    assert result.audio == b"fake-wav-audio"
    assert result.format == "wav"
    assert result.voice_id == "my-saved-voice"
    assert captured["url"] == "http://127.0.0.1:8080/v1/tts"
    assert captured["params"] == {"format": "msgpack"}
    assert captured["headers"]["authorization"] == "Bearer test-token"
    assert captured["headers"]["content-type"] == "application/msgpack"
    assert json.loads(captured["content"]) == {
        "text": "Hello from ULTRON",
        "references": [],
        "format": "wav",
        "reference_id": "my-saved-voice",
    }


def test_fish_speech_rejects_empty_text_and_unsupported_format():
    backend = FishSpeechTTSBackend()
    with pytest.raises(ValueError, match="must not be empty"):
        backend.synthesize(" ")
    with pytest.raises(ValueError, match="Unsupported Fish Speech format"):
        backend.synthesize("Hello", output_format="ogg")


def test_fish_speech_does_not_silently_ignore_speed():
    with pytest.raises(ValueError, match="playback-speed"):
        FishSpeechTTSBackend().synthesize("Hello", speed=1.2)


def test_fish_speech_health_and_reference_voice_list():
    with patch(
        "ultron.speech.fish_speech_tts.httpx.get",
        side_effect=[
            _Response(payload={"status": "ok"}),
            _Response(
                payload={
                    "references": [
                        {"reference_id": "voice-a"},
                        {"id": "voice-b"},
                    ]
                }
            ),
        ],
    ):
        backend = FishSpeechTTSBackend(api_key="key")
        assert backend.health() is True
        assert backend.available_voices() == ["voice-a", "voice-b"]


def test_fish_speech_missing_msgpack_has_install_hint(monkeypatch):
    monkeypatch.delitem(sys.modules, "ormsgpack", raising=False)
    original_import = __import__

    def no_ormsgpack(name, *args, **kwargs):
        if name == "ormsgpack":
            raise ImportError("not installed")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", no_ormsgpack)
    with pytest.raises(RuntimeError, match="uv sync --extra fish-speech"):
        FishSpeechTTSBackend().synthesize("Hello")
