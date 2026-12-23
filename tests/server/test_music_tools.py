"""Tests for Qwen's explicit ACE-Step music tool bridge."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from ultron.server import music_tools


def test_music_tool_is_available_to_brain():
    assert "music_generate" in music_tools.NAMES
    assert music_tools.TOOLS[0]["function"]["name"] == "music_generate"


def test_music_generation_requires_explicit_user_intent():
    with patch("ultron.tools.music_generation.MusicGenerateTool") as backend:
        result = music_tools.run(
            "music_generate",
            {"prompt": "ambient piano"},
            "What is ACE-Step?",
        )

    assert "explicitly asks" in result
    backend.assert_not_called()


def test_music_generation_delegates_after_explicit_request():
    backend = MagicMock()
    backend.return_value.execute.return_value = SimpleNamespace(
        success=True,
        content="/home/user/Music/ULTRON/track.mp3",
    )
    with patch("ultron.tools.music_generation.MusicGenerateTool", backend):
        result = music_tools.run(
            "music_generate",
            {"prompt": "ambient piano"},
            "Generate an ambient piano track.",
        )

    assert result.endswith("track.mp3")
    backend.return_value.execute.assert_called_once_with(prompt="ambient piano")
