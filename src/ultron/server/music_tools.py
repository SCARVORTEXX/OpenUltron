"""ACE-Step music generation bridge for Ultron's conversational brain."""

from __future__ import annotations

import re
from typing import Any

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "music_generate",
            "description": (
                "Generate original music with ACE-Step when the user explicitly asks "
                "to create music, a song, a track, or a beat."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Music style, mood and instruments.",
                    },
                    "lyrics": {
                        "type": "string",
                        "description": "Optional user-provided original lyrics.",
                    },
                    "duration": {
                        "type": "number",
                        "description": "Duration in seconds, 10-600; default 30.",
                    },
                    "bpm": {
                        "type": "integer",
                        "description": "Optional tempo, 30-300 BPM.",
                    },
                    "audio_format": {
                        "type": "string",
                        "enum": ["mp3", "wav", "flac", "opus", "aac"],
                    },
                },
                "required": ["prompt"],
            },
        },
    }
]
NAMES = {"music_generate"}


def run(name: str, args: dict[str, Any], said: str) -> str:
    if name != "music_generate":
        return "Unknown music action."
    match = re.search(
        r"\b(generate|create|make|compose|produce)\b.{0,60}"
        r"\b(music|song|track|beat|instrumental)\b|"
        r"\b(music|song|track|beat|instrumental)\b.{0,60}"
        r"\b(generate|create|make|compose|produce)\b",
        said or "",
        re.I | re.S,
    )
    if not match:
        return "Only generate music when the user explicitly asks for it."
    from ultron.tools.music_generation import MusicGenerateTool

    result = MusicGenerateTool().execute(**args)
    if not result.success:
        return result.content
    return f"Music generated and saved to: {result.content}"


__all__ = ["NAMES", "TOOLS", "run"]
