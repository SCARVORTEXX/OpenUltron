# ULTRON local AI stack

This page documents the optional integrations wired into the assistant. ULTRON does
not bundle the model weights or the external server binaries; start the relevant
server first, then configure its local endpoint.

## Qwen brain

- The desktop brain uses the configured Ollama model as its local fallback.
- Native Ollama tool calling is enabled when the local model supports it.
- `ULTRON_NUM_CTX` controls the local context window; invalid or non-positive values
  fall back to the safe default.
- `ULTRON_LOCAL_MAX_TOKENS` controls the local response token cap.

## OpenCode coding agent

- OpenCode is the default self-development backend (`ULTRON_DEV_BACKEND=opencode`).
- Install the `opencode` executable separately and make sure it is on `PATH`.
- `ULTRON_DEV_GATEWAY` selects the OpenAI-compatible model gateway.
- `ULTRON_DEV_PLANNER` and `ULTRON_DEV_CODER` select planner and coding models.
- To use the existing Claude Code adapter instead, set
  `ULTRON_DEV_BACKEND=claude_code`.
- Self-development remains gated: ULTRON presents a plan, waits for the user to
  say go, works in an isolated Git worktree, runs its own checks and review, and
  does not push changes automatically.

## Fish Speech voice

- Start a Fish Speech server with its `/v1/tts` msgpack API enabled.
- Default endpoint: `http://127.0.0.1:8080`; override with
  `FISH_SPEECH_BASE_URL`.
- Set `FISH_SPEECH_API_KEY` only if the server requires authentication.
- Install the lightweight client dependency with `uv sync --extra fish-speech`.
- Select it with `speech.tts_backend=fish_speech` in ULTRON settings or
  `ULTRON_VOICE_BACKEND=fish_speech` for the desktop voice path.
- Set `speech.voice_id` to a saved Fish Speech reference ID when using a custom
  reference voice. The server default is used when no ID is configured.
- Fish Speech currently supports WAV, PCM, MP3 and Opus output. Playback speed
  adjustment is not exposed by the Fish Speech API client.

## ACE-Step music generation

- Start an ACE-Step API server before asking ULTRON to generate music.
- Default endpoint: `http://127.0.0.1:8001`; override with
  `ACE_STEP_BASE_URL`.
- Set `ACE_STEP_API_KEY` only if the server requires authentication.
- Ask ULTRON explicitly to generate music, a song, a track or a beat. The Qwen
  brain will then expose the `music_generate` tool.
- Duration is limited to 10-600 seconds (default 30); optional BPM is limited
  to 30-300.
- Generated audio is saved under `~/Music/ULTRON` by default. The tool also
  accepts an explicit output folder.

## Local transcription

- Install the optional speech dependencies with `uv sync --extra speech`.
- `ULTRON_WHISPER_MODEL` selects the Faster-Whisper model (default `base`).
- `ULTRON_WHISPER_DEVICE` and `ULTRON_WHISPER_COMPUTE_TYPE` control the runtime
  device and compute type.

## Validation

The focused tests added for these integrations are:

```powershell
uv run pytest tests/server/test_ultron_brain_local.py tests/server/test_music_tools.py tests/tools/test_music_generation.py -q
uv run pytest tests/speech/test_fish_speech_tts.py tests/test_ultron_voice.py tests/server/test_self_dev_backend.py tests/agents/test_opencode_agent.py -q
```

The focused integration tests are included in the repository CI suite. The full CI
run for commit `35c2c57b8423f537e2942dc99fba997b696507f7` passed, including Python,
Windows Python 3.12/3.13, Rust, lint and security jobs. The run is available at
https://github.com/divineiroinics/OpenUltron/actions/runs/51381695402. This verifies the mocked
integration behavior, not live service compatibility: Qwen/Ollama, OpenCode,
Fish Speech and ACE-Step still require separate installations and a real local
endpoint smoke test before claiming end-to-end validation.