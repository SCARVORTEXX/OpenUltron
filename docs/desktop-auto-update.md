# Desktop update status

## Current behavior

The desktop application does **not** currently check for or install updates
automatically. The updater plugin is disabled in
`frontend/src-tauri/tauri.conf.json`, and
`frontend/src/components/Desktop/UpdateChecker.tsx` intentionally leaves
`checkForUpdate` as a no-op so the app does not contact an update server.

Do not describe the app as having a working automatic-update flow until all of
the following have been verified:

1. The updater signing private key in GitHub Actions is confirmed to match the
   public key embedded in the app.
2. The updater plugin is explicitly enabled and points to this repository's
   stable channel.
3. A real Windows installer is built and its signed updater manifest is
   verified from a published test release.
4. An installed copy successfully discovers, downloads, verifies and installs
   a later build.

## Release build artifacts

The `Desktop Build & Release` workflow is configured to create desktop
installers and signed updater metadata for Windows x64, Windows ARM64, Linux,
and macOS. It sends development builds to the `desktop-edge` prerelease
channel and keeps stable releases separate under `desktop-vX.Y.Z`.

A successful general CI run does not prove the desktop installer build passed.
The desktop workflow must be run separately, and its artifacts must be checked
before a downloadable installer can be advertised.

The stable channel is intended to use
`https://github.com/divineiroinics/OpenUltron/releases/download/desktop-latest/latest.json`
after a verified stable release has been published. The application does not
poll this endpoint in its current configuration.

## Signing-key safety

The updater public key is stored at
`frontend/src-tauri/tauri.conf.json:plugins.updater.pubkey`. The matching
private key and passphrase, if configured, are stored as GitHub Actions
secrets:

- `TAURI_SIGNING_PRIVATE_KEY`
- `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`

Never replace the public key or enable the updater until the private/public
key pair has been verified. A mismatch makes signed updates fail verification
and can leave users needing a manual reinstall.

## Manual verification still required

Before enabling automatic updates, test on a clean Windows 10/11 account:

1. Install the first signed test build.
2. Publish a second signed build to a test channel.
3. Confirm the installed app detects the update.
4. Confirm the downloaded signature is accepted.
5. Install and relaunch the new version.
6. Confirm a failed or invalid signature is rejected safely.
