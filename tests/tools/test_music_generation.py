"""Tests for the ACE-Step music generation tool."""

from __future__ import annotations

import json
from pathlib import Path

from ultron.tools.music_generation import MusicGenerateTool, _same_origin


class _Response:
    def __init__(self, payload=None, content=b""):
        self._payload = payload
        self.content = content

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class _Client:
    def __init__(self, *args, **kwargs):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def post(self, url, *, json):
        self.calls.append((url, json))
        if url.endswith("/release_task"):
            return _Response({"data": {"task_id": "task-123"}, "code": 200})
        return _Response(
            {
                "data": [
                    {
                        "task_id": "task-123",
                        "status": 1,
                        "result": jsonlib.dumps(
                            [{"file": "/v1/audio?path=generated/song.mp3"}]
                        ),
                    }
                ],
                "code": 200,
            }
        )

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return _Response(content=b"fake-audio")


jsonlib = json


def test_music_generation_saves_audio_and_uses_ace_step_api(
    tmp_path, monkeypatch
):
    client = _Client()
    monkeypatch.setattr(
        "ultron.tools.music_generation.httpx.Client", lambda **kwargs: client
    )
    monkeypatch.setattr("ultron.tools.music_generation.time.sleep", lambda _: None)
    monkeypatch.setenv("ACE_STEP_BASE_URL", "http://127.0.0.1:8001")
    monkeypatch.setenv("ACE_STEP_API_KEY", "test-token")

    result = MusicGenerateTool().execute(
        prompt="Warm instrumental lo-fi with piano",
        duration=20,
        bpm=90,
        output_dir=str(tmp_path),
    )

    assert result.success is True
    output = Path(result.content)
    assert output.parent == tmp_path
    assert output.suffix == ".mp3"
    assert output.read_bytes() == b"fake-audio"
    assert result.metadata["provider"] == "ace-step"
    assert client.calls[0][0].endswith("/release_task")
    assert client.calls[0][1]["prompt"] == "Warm instrumental lo-fi with piano"
    assert client.calls[0][1]["audio_duration"] == 20
    assert client.calls[0][1]["bpm"] == 90
    assert client.calls[1][0].endswith("/query_result")
    assert client.calls[2][1] == {"follow_redirects": False}


def test_music_generation_rejects_invalid_duration():
    result = MusicGenerateTool().execute(prompt="Ambient", duration=5)
    assert result.success is False
    assert "10 and 600" in result.content


def test_music_generation_rejects_cross_origin_audio_url():
    try:
        _same_origin("http://127.0.0.1:8001", "https://example.com/audio.mp3")
    except RuntimeError as exc:
        assert "different host" in str(exc)
    else:
        raise AssertionError("cross-origin audio URL was accepted")


def test_music_generation_requires_prompt():
    result = MusicGenerateTool().execute(prompt=" ")
    assert result.success is False
    assert "prompt is required" in result.content


def test_music_generation_handles_failed_job(tmp_path, monkeypatch):
    class FailedClient(_Client):
        def post(self, url, *, json):
            if url.endswith("/release_task"):
                return _Response({"data": {"task_id": "task-123"}, "code": 200})
            return _Response(
                {"data": [{"task_id": "task-123", "status": 2}], "code": 200}
            )

    monkeypatch.setattr(
        "ultron.tools.music_generation.httpx.Client",
        lambda **kwargs: FailedClient(),
    )
    result = MusicGenerateTool().execute(prompt="Ambient", output_dir=str(tmp_path))
    assert result.success is False
    assert "generation failed" in result.content
    assert list(tmp_path.iterdir()) == []


def test_music_generation_requires_http_server_url(monkeypatch):
    monkeypatch.setenv("ACE_STEP_BASE_URL", "file:///tmp")
    result = MusicGenerateTool().execute(prompt="Ambient")
    assert result.success is False
    assert "valid HTTP(S) URL" in result.content
