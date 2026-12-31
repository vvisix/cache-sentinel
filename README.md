<div align="center">
  <img src="./banner.png" alt="Cache Sentinel" width="650">
</div>

# Cache Sentinel 1.1.0-rc.2

[![GitHub Actions](https://github.com/vvisix/cache-sentinel/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/vvisix/cache-sentinel/actions/workflows/tests.yml?query=branch%3Amain)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![v1.1.0-rc.2](https://img.shields.io/badge/version-1.1.0--rc.2-007891)](https://github.com/vvisix/cache-sentinel/releases/tag/v1.1.0-rc.2)

[Español](README.es.md) · [Measurement and limitations](docs/measurement.md) · MIT

[Installation and rollback](docs/INSTALL.md) · [Release notes](docs/RELEASE.md) · [Changelog](CHANGELOG.md)

A local Windows-first monitor for OpenAI Codex prompt caching. It reads session JSONL incrementally, compares each thread against its own recent behavior and checks the next ordinary responses for evidence of recovery. It works independently of Codex skills. It cannot restore a server cache.

**No model calls, keep-alives, telemetry or third-party runtime packages.** The Windows wizard includes Python. Running from source requires Python 3.10+. The automatic watcher uses zero AI tokens. Asking Codex to interpret a report is ordinary Codex usage.

## Windows installer · x64

1. Sign in to GitHub with an account that has access to the [private prerelease](https://github.com/vvisix/cache-sentinel/releases/tag/v1.1.0-rc.2). Download [CacheSentinel-Setup.exe](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe) and its [SHA-256 file](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe.sha256).
2. Open the checksum file in Notepad. To calculate the hash from the download folder in Command Prompt, run `certutil -hashfile CacheSentinel-Setup.exe SHA256`. Cancel installation if the result differs from the first value in the file.
3. Open the EXE, choose English or Spanish and select your preferences for startup, alerts and the Codex skill. Setup includes Python and works offline with a regular user account.
4. Leave **Start Cache Sentinel now** selected. Use **Cache Sentinel** and **Stop Cache Sentinel** in the Start menu to control the background monitor.

If you prefer using your own Python 3.10+, download the [project ZIP](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/cache-sentinel-1.1.0-rc.2.zip) and its [SHA-256 file](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/cache-sentinel-1.1.0-rc.2.zip.sha256). Verify the ZIP checksum, extract it, open the folder containing `install.py` and follow the [Python guide](docs/INSTALL.md).

**Validation limits.** We tested setup on Windows 11 x64. Windows 10 and automatic startup after a real sign-out and sign-in remain unverified. We exercised the sign-in shortcut directly within a running session.

This unsigned candidate may trigger a Windows SmartScreen warning. Check the origin and the matching SHA-256 before installation. [Windows guide and upgrades](docs/WINDOWS.md) · [Source build](windows/BUILD.md)

## Try it from the checkout

```powershell
python -m cache_sentinel analyze
python -m cache_sentinel analyze --sessions
python -m cache_sentinel analyze --since 2026-12-01T00:00:00Z --until 2026-12-31T23:59:59Z --json
python -m cache_sentinel watch
```

Stop foreground monitoring with Ctrl+C. Use `--json --events` with analyze for individual numeric samples. Dates include both endpoints and require a time zone. The range uses earlier history for comparison and excludes later responses from recovery checks. File and error counts describe the current scan.

Verified with local Windows Desktop rollouts. CLI and VS Code compatibility depends on writing the same format to `$CODEX_HOME/sessions` or `archived_sessions` (default home `~/.codex`). For another location, put `--home PATH` **before** the command. Source labels can overlap between clients. Remote environments must expose their logs locally or run the tool there.

## Alternative Windows installation with Python

```powershell
python install.py --skill
$cs = "$env:LOCALAPPDATA\CacheSentinel\cache-sentinel.cmd"
& $cs start
& $cs status
& $cs test-notification
& $cs stop
```

Omit `--skill` for the standalone app. The installer copies a Python zip application and launcher. Keep Python installed. PATH and Codex settings stay unchanged. Start runs in the background until stopped or signed out. Native Windows notifications use Windows PowerShell and may be suppressed by system settings. Check `status --json` for notification submission results and snapshot time.

### Optional Windows startup

Off on first install. Stop the monitor before changing the setting. Run one command from the extracted folder.

- `python install.py --autostart on` installs or updates the app and creates a shortcut in the current user's [Startup folder](https://support.microsoft.com/en-us/windows/experience/startup-boot/configure-startup-applications-in-windows).
- `python install.py --autostart status` checks the shortcut without making changes.
- `python install.py --autostart off` installs or updates the app without the shortcut.

Updates preserve the choice. At sign-in the shortcut launches `pythonw.exe` in advisor mode with a 25-minute threshold, using the login environment's Codex home. Windows PowerShell creates the shortcut. Windows can disable startup independently. Check `& $cs status` after signing in. Uninstall removes the managed shortcut.

| Mode | Behavior |
| --- | --- |
| `monitor` | Records usage silently, with no incident analysis or notifications. |
| `advisor` (default) | Cache Recovery Advisor checks drops, warns about estimated expiry risk and reports follow-up evidence. |
| `assisted` | Adds an interactive, consent-gated proposal to resume an eligible thread with the same model. |

```powershell
& $cs start --mode assisted --idle-minutes 25
& $cs status
& $cs assist INCIDENT_ID
```

Stop before switching modes. Replace INCIDENT_ID with one from the running assisted monitor. If the thread is idle and closed elsewhere, review the proposed CLI command. Only typing the exact `RESUME <id>` confirmation launches interactive `codex resume` without a prompt. This may change session state. Cancel with Enter. No automatic configuration, skill or session edits. New requests remain entirely up to you.

The optional global `$cache-sentinel` skill queries the local CLI. Reopen Codex if it has not discovered the skill. Its installation directory is `~/.agents/skills/cache-sentinel`.

## Interpret results

Cache ratio is total cached input divided by input with known cache counts. Reasoning is shown separately and never added to output cost. Standard API USD estimates exclude unpriced records and cannot measure plan credits or actual billing. Model changes, compaction and input growth with preserved cached volume are reported separately from incidents. The idle reminder cannot predict server expiry. See [methodology](docs/measurement.md) for legacy accounting limits and alert thresholds.

## Maintenance

```powershell
& $cs stop
python install.py --uninstall
python -m unittest discover -s tests
```

For updates stop the process and rerun the installer. Managed files with local modifications are protected. Uninstall keeps aggregate snapshots and the alert ledger in `%LOCALAPPDATA%\CacheSentinel\data`. These include times, pseudonymous thread identifiers, model names and numeric data. Treat them as private. No session content is copied. Never submit logs or personal reports in issues.

On other platforms use the source CLI and console notifications. Windows is the installation target. Cache Sentinel is independent of OpenAI.
