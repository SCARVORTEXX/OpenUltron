"""ACE-Step music-generation tool for a local or configured API server."""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from ultron.core.registry import ToolRegistry
from ultron.core.types import ToolResult
from ultron.tools._stubs import BaseTool, ToolSpec


def _api_data(response: httpx.Response) -> Any:
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("ACE-Step returned an invalid response.")
    if payload.get("error"):
        raise RuntimeError(str(payload["error"]))
    if payload.get("code", 200) != 200:
        raise RuntimeError(f"ACE-Step returned code {payload.get('code')}.")
    return payload.get("data")


def _same_origin(base_url: str, file_url: str) -> str:
    """Resolve an audio URL while preventing the server from redirecting downloads."""
    target = urljoin(base_url.rstrip("/") + "/", file_url)
    base, parsed = urlsplit(base_url), urlsplit(target)
    if (base.scheme, base.hostname, base.port) != (
        parsed.scheme,
        parsed.hostname,
        parsed.port,
    ):
        raise RuntimeError("ACE-Step returned an audio URL on a different host.")
    if parsed.scheme not in {"http", "https"}:
        raise RuntimeError("ACE-Step returned an unsupported audio URL.")
    return target


def _result_file(value: Any) -> str:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                "ACE-Step returned an invalid generation result."
            ) from exc
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list) or not value or not isinstance(value[0], dict):
        raise RuntimeError("ACE-Step did not return an audio file.")
    file_url = value[0].get("file")
    if not isinstance(file_url, str) or not file_url.strip():
        raise RuntimeError("ACE-Step did not return an audio file.")
    return file_url


@ToolRegistry.register("music_generate")
class MusicGenerateTool(BaseTool):
    """Generate music with an already-running ACE-Step API server."""

    tool_id = "music_generate"
    is_local = False

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="music_generate",
            description=(
                "Generate original music from a description using ACE-Step. "
                "ACE-Step must already be running; the default local server is "
                "http://127.0.0.1:8001. Returns the saved audio file path."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": (
                            "Music style, mood, instruments and arrangement."
                        ),
                    },
                    "lyrics": {
                        "type": "string",
                        "description": "Optional original lyrics written by the user.",
                    },
                    "duration": {
                        "type": "number",
                        "description": (
                            "Audio duration in seconds (10-600; default 30)."
                        ),
                    },
                    "bpm": {
                        "type": "integer",
                        "description": "Optional tempo in beats per minute (30-300).",
                    },
                    "audio_format": {
                        "type": "string",
                        "enum": ["mp3", "wav", "flac", "opus", "aac"],
                    },
                    "output_dir": {
                        "type": "string",
                        "description": (
                            "Folder for the generated audio; defaults to "
                            "~/Music/ULTRON."
                        ),
                    },
                },
                "required": ["prompt"],
            },
            category="audio",
            timeout_seconds=1200.0,
            required_capabilities=["file:write", "network:fetch"],
        )

    def execute(self, **params: Any) -> ToolResult:
        prompt = str(params.get("prompt", "")).strip()
        lyrics = str(params.get("lyrics", "")).strip()
        if not prompt:
            return ToolResult(
                tool_name="music_generate",
                content="A music prompt is required.",
                success=False,
            )
        if len(prompt) > 4000 or len(lyrics) > 12000:
            return ToolResult(
                tool_name="music_generate",
                content="The prompt or lyrics are too long.",
                success=False,
            )

        try:
            duration = float(params.get("duration", 30))
            if not 10 <= duration <= 600:
                raise ValueError("duration must be between 10 and 600 seconds")
            bpm = params.get("bpm")
            if bpm not in (None, ""):
                bpm = int(bpm)
                if not 30 <= bpm <= 300:
                    raise ValueError("bpm must be between 30 and 300")

            audio_format = str(params.get("audio_format", "mp3")).lower()
            if audio_format not in {"mp3", "wav", "flac", "opus", "aac"}:
                raise ValueError("unsupported audio format")

            base_url = (
                os.environ.get("ACE_STEP_BASE_URL", "http://127.0.0.1:8001")
                .strip()
                .rstrip("/")
            )
            parsed_base = urlsplit(base_url)
            if (
                parsed_base.scheme not in {"http", "https"}
                or not parsed_base.hostname
                or parsed_base.username
                or parsed_base.password
            ):
                raise ValueError("ACE_STEP_BASE_URL must be a valid HTTP(S) URL")
            api_key = os.environ.get("ACE_STEP_API_KEY", "").strip()
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

            timeout_seconds = min(
                1800, max(30, int(os.environ.get("ULTRON_MUSIC_TIMEOUT", "900")))
            )
            deadline = time.monotonic() + timeout_seconds
            request: dict[str, Any] = {
                "prompt": prompt,
                "lyrics": lyrics,
                "audio_duration": duration,
                "audio_format": audio_format,
                "thinking": True,
                "use_format": True,
                "batch_size": 1,
            }
            if bpm is not None:
                request["bpm"] = bpm

            with httpx.Client(timeout=30.0, headers=headers) as client:
                task = _api_data(client.post(f"{base_url}/release_task", json=request))
                task_id = task.get("task_id") if isinstance(task, dict) else None
                if not isinstance(task_id, str) or not task_id:
                    raise RuntimeError("ACE-Step did not return a task ID.")

                result_items: list[dict[str, Any]] = []
                while time.monotonic() < deadline:
                    data = _api_data(
                        client.post(
                            f"{base_url}/query_result",
                            json={"task_id_list": [task_id]},
                        )
                    )
                    if (
                        not isinstance(data, list)
                        or not data
                        or not isinstance(data[0], dict)
                    ):
                        time.sleep(2)
                        continue
                    item = data[0]
                    status = item.get("status")
                    if status == 2:
                        raise RuntimeError(
                            "ACE-Step reported that music generation failed."
                        )
                    if status == 1:
                        result_items = [item]
                        break
                    time.sleep(2)
                else:
                    raise TimeoutError(
                        f"ACE-Step did not finish within {timeout_seconds} seconds."
                    )

                file_url = _result_file(result_items[0].get("result"))
                download_url = _same_origin(base_url, file_url)
                audio_response = client.get(download_url, follow_redirects=False)
                audio_response.raise_for_status()
                audio = audio_response.content

            if not audio:
                raise RuntimeError("ACE-Step returned an empty audio file.")

            output_dir = Path(
                params.get("output_dir") or (Path.home() / "Music" / "ULTRON")
            ).expanduser()
            output_dir.mkdir(parents=True, exist_ok=True)
            filename = f"ultron-music-{uuid.uuid4().hex[:10]}.{audio_format}"
            output_path = output_dir / filename
            output_path.write_bytes(audio)

            return ToolResult(
                tool_name="music_generate",
                content=str(output_path),
                success=True,
                metadata={
                    "audio_path": str(output_path),
                    "format": audio_format,
                    "duration_seconds": duration,
                    "provider": "ace-step",
                    "task_id": task_id,
                },
            )
        except (
            ValueError,
            TypeError,
            OSError,
            httpx.HTTPError,
            RuntimeError,
            TimeoutError,
        ) as exc:
            return ToolResult(
                tool_name="music_generate",
                content=f"Music generation failed: {type(exc).__name__}: {exc}",
                success=False,
            )


__all__ = ["MusicGenerateTool"]
