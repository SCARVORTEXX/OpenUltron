"""Fish Speech local TTS backend using its msgpack HTTP API."""

from __future__ import annotations

import os
from typing import Any, List

import httpx

from ultron.core.registry import TTSRegistry
from ultron.speech.tts import TTSBackend, TTSResult

_DEFAULT_BASE_URL = "http://127.0.0.1:8080"
_SUPPORTED_FORMATS = {"wav", "pcm", "mp3", "opus"}


def _base_url() -> str:
    return os.environ.get("FISH_SPEECH_BASE_URL", _DEFAULT_BASE_URL).strip().rstrip("/")


@TTSRegistry.register("fish_speech")
class FishSpeechTTSBackend(TTSBackend):
    """Fish Speech S2-Pro / Drama 3 server-backed local TTS."""

    backend_id = "fish_speech"

    def __init__(self, *, base_url: str = "", api_key: str = "") -> None:
        self._base_url = (base_url or _base_url()).rstrip("/")
        self._api_key = api_key or os.environ.get("FISH_SPEECH_API_KEY", "").strip()

    def synthesize(
        self,
        text: str,
        *,
        voice_id: str = "",
        speed: float = 1.0,
        output_format: str = "wav",
    ) -> TTSResult:
        if not text.strip():
            raise ValueError("Text must not be empty.")
        if speed != 1.0:
            raise ValueError("Fish Speech does not expose a playback-speed setting.")
        audio_format = output_format.lower()
        if audio_format not in _SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported Fish Speech format: {audio_format}. "
                f"Supported: {', '.join(sorted(_SUPPORTED_FORMATS))}."
            )
        try:
            import ormsgpack
        except ImportError:
            raise RuntimeError(
                "Fish Speech needs ormsgpack. Install with: uv sync --extra fish-speech"
            ) from None

        # Fish Speech selects the model at server startup; reference_id selects
        # a saved voice. Keep optional fields out of the msgpack body when unset.
        payload: dict[str, Any] = {
            "text": text,
            "references": [],
            "format": audio_format,
        }
        if voice_id:
            payload["reference_id"] = voice_id

        headers = {"content-type": "application/msgpack"}
        if self._api_key:
            headers["authorization"] = f"Bearer {self._api_key}"
        try:
            response = httpx.post(
                f"{self._base_url}/v1/tts",
                params={"format": "msgpack"},
                content=ormsgpack.packb(payload),
                headers=headers,
                timeout=180.0,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Fish Speech request failed (HTTP {exc.response.status_code})"
            ) from None
        except Exception as exc:
            raise RuntimeError(
                f"Fish Speech request failed ({type(exc).__name__})"
            ) from None

        if not response.content:
            raise RuntimeError("Fish Speech returned an empty audio response.")
        return TTSResult(
            audio=response.content,
            format=audio_format,
            voice_id=voice_id,
            sample_rate=44100,
            metadata={"backend": "fish_speech"},
        )

    def available_voices(self) -> List[str]:
        try:
            response = httpx.get(
                f"{self._base_url}/v1/references/list",
                headers=self._headers(),
                timeout=15.0,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception:
            return []
        if isinstance(payload, dict):
            refs = payload.get("references", payload.get("data", []))
        else:
            refs = payload
        if not isinstance(refs, list):
            return []
        voices = []
        for item in refs:
            if isinstance(item, str) and item:
                voices.append(item)
            elif isinstance(item, dict):
                voice_id = item.get("id") or item.get("reference_id")
                if isinstance(voice_id, str) and voice_id:
                    voices.append(voice_id)
        return voices

    def _headers(self) -> dict[str, str]:
        if self._api_key:
            return {"authorization": f"Bearer {self._api_key}"}
        return {}

    def health(self) -> bool:
        try:
            response = httpx.get(
                f"{self._base_url}/v1/health",
                headers=self._headers(),
                timeout=5.0,
            )
            response.raise_for_status()
            payload = response.json()
            return isinstance(payload, dict) and payload.get("status") == "ok"
        except Exception:
            return False


__all__ = ["FishSpeechTTSBackend"]
