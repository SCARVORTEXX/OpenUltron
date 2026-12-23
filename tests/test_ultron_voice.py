"""Tests for desktop voice backend selection."""

from __future__ import annotations

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np

from ultron import ultron_voice


def test_ultron_voice_routes_to_fish_speech_when_selected(monkeypatch):
    audio = np.asarray([0.1, 0.2, 0.3], dtype=np.float32)
    monkeypatch.setattr(
        ultron_voice, "_fish_speech_settings", lambda: (True, "saved-voice", 1.0)
    )
    monkeypatch.setattr(ultron_voice, "fx", lambda data, sr: data)
    soundfile = SimpleNamespace(read=MagicMock(return_value=(audio, 24000)))
    monkeypatch.setitem(sys.modules, "soundfile", soundfile)
    backend = MagicMock()
    backend.synthesize.return_value = SimpleNamespace(audio=b"wav-bytes")

    with patch(
        "ultron.speech.fish_speech_tts.FishSpeechTTSBackend",
        return_value=backend,
    ):
        result, sample_rate = ultron_voice.synth("Hello from Ultron")

    assert sample_rate == 24000
    assert np.array_equal(result, audio)
    backend.synthesize.assert_called_once_with(
        "Hello from Ultron",
        voice_id="saved-voice",
        speed=1.0,
        output_format="wav",
    )
    soundfile.read.assert_called_once()


def test_ultron_voice_preserves_edge_default_when_fish_not_selected(monkeypatch):
    monkeypatch.setattr(
        ultron_voice, "_fish_speech_settings", lambda: (False, "", 1.0)
    )
    edge = MagicMock()
    edge.Communicate.return_value.stream.return_value = _edge_stream()
    monkeypatch.setitem(sys.modules, "edge_tts", edge)
    soundfile = SimpleNamespace(read=MagicMock(return_value=(np.zeros(8), 24000)))
    monkeypatch.setitem(sys.modules, "soundfile", soundfile)
    monkeypatch.setattr(ultron_voice, "fx", lambda data, sr: data)

    result, sample_rate = ultron_voice.synth("Hello")

    assert sample_rate == 24000
    assert len(result) == 8


async def _edge_stream():
    yield {"type": "audio", "data": b"fake-edge-audio"}
