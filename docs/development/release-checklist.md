# Release Checklist

Before tagging a release, run through this checklist on real machines (not just CI containers).

## Manual smoke tests (~30 min total)

For each platform below, start from a fresh user account / VM snapshot. Run the install one-liner and verify the steps in the table.

| Platform | One-liner | Verify |
|---|---|---|
| Windows 10/11 fresh user account | `./deploy/windows/install.ps1 -SkipService` (from the checkout) | Windows checks below |
| macOS Intel laptop | `curl -fsSL <url> \| bash` | (1)–(8) below |
| macOS ARM laptop | same | (1)–(8) |
| Ubuntu 22.04 fresh VM | same | (1)–(8) |
| Fedora 40 fresh VM | same | (1)–(8) |
| WSL2 Ubuntu on Windows | same | (1)–(8) |

### Native Windows verification

1. Install from a standard (non-admin) account using the PowerShell command above.
2. Confirm the installer completes and `Start Ultron.cmd` opens the desktop app.
3. Verify the tray/orb starts, the microphone can be selected, and the wake word responds only when enabled.
4. Complete one spoken request and one typed request using a configured provider.
5. Verify the local Ollama fallback after disconnecting the cloud provider (if Ollama and a model are installed).
6. Verify Pilot can open Calculator and perform a harmless calculation; confirm Escape/mouse movement stops it.
7. Uninstall using the documented Windows uninstall steps and confirm the app/service is removed.

### Verification steps

1. **Install completes ≤ 5 min** on typical broadband.
2. **`ultron` (no args)** drops into a chat session within 2 s.
3. **First chat turn returns a response** from `qwen3.5:2b` via Ollama.
4. **Banner shows background work** ("Setting up in background: …") while it's still going.
5. **Completion notification fires** between turns when the bg work finishes (Rust extension or a model).
6. **`ultron doctor`** exits 0 once all bg work completes; shows the Background tasks table.
7. **Re-run `curl … | bash`** on the same machine. It completes ≤ 30 s, says `[ok] step already done` for every step.
8. **`ultron-uninstall`** removes `~/.openjarvis/` and `~/.local/bin/ultron*`. Verify with `ls`.

## Desktop installer build and release

The desktop workflow is separate from the Python/Rust CI. It is not run by an ordinary push to `main`.

1. Open [Desktop Build & Release](https://github.com/divineiroinics/OpenUltron/actions/workflows/desktop.yml).
2. Select **Run workflow** on the intended branch. Leave the optional version override blank for an automatically derived edge version.
3. Confirm the run's `preflight` job passes before it proceeds to cleanup or platform builds.
4. Download and inspect the Windows x64 and ARM64 installer artifacts from the completed run. Do not announce a public release until the Windows installer has been installed and smoke-tested on a clean Windows machine.
5. Stable releases use a `desktop-vX.Y.Z` tag and require all Apple signing/notarization credentials as well as the Tauri updater signing credentials.

Required repository Actions secrets for edge desktop builds:
- `TAURI_SIGNING_PRIVATE_KEY`
- `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`
- `VITE_SUPABASE_ANON_KEY`

Stable `desktop-v*` releases additionally require:
- `APPLE_CERTIFICATE`
- `APPLE_CERTIFICATE_PASSWORD`
- `APPLE_SIGNING_IDENTITY`
- `APPLE_ID`
- `APPLE_PASSWORD`
- `APPLE_TEAM_ID`

The workflow checks for required secrets before deleting old rolling-edge assets. GitHub does not expose secret values through the repository API, so their presence must be confirmed in repository Settings → Secrets and variables → Actions.

**Updater status:** the Tauri updater is intentionally disabled in `frontend/src-tauri/tauri.conf.json`. A signed `latest.json` produced by the release workflow does not mean the installed app currently checks for or installs updates. Keep this disabled until the embedded public key is verified against the configured private signing key and the end-to-end update flow is tested on Windows.

## Cloud quick-path verification

On any one platform:

```bash
export ANTHROPIC_API_KEY=test-fake-key
ultron init --force
```

Verify init proposes cloud (mentions "anthropic" in the prompt), and the resulting `config.toml` has `[intelligence] provider = "anthropic"`.

## Failure-mode spot checks

Run at least one failure scenario per release; rotate which one.

- Disconnect network mid-install — verify clear error and re-run completes.
- Delete `~/.openjarvis/config.toml` — verify bare `ultron` re-runs init.
- Delete `~/.openjarvis/.venv` — verify re-running curl heals it.
- `EUID=0 bash install.sh` — verify hard-fail with "don't run as root".

## CI gates (automated, no manual action)

- All pytest tests pass: `uv run pytest tests/`
- All bats tests pass: see `.github/workflows/bash-tests.yml`
- Container integration matrix is green: see `.github/workflows/installer-integration.yml`
