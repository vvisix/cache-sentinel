# Cache Sentinel 1.0

[Español](README.es.md) · [Measurement and limitations](docs/measurement.md) · MIT

A local Windows-first monitor for OpenAI Codex prompt caching. It reads session JSONL incrementally, compares each thread against its own recent behavior and checks the next ordinary responses for evidence of recovery. It works independently of Codex skills. It cannot restore a server cache.

**No model calls, keep-alives, telemetry or third-party runtime packages.** Python 3.10+ with a regular user account. The automatic watcher uses zero AI tokens. Asking Codex to interpret a report is ordinary Codex usage.

## Try it from the checkout

```powershell
python -m cache_sentinel analyze
python -m cache_sentinel analyze --sessions
python -m cache_sentinel analyze --since 2026-12-01T00:00:00Z --until 2026-12-31T23:59:59Z --json
python -m cache_sentinel watch
```

Stop foreground monitoring with Ctrl+C. Use `--json --events` with analyze for individual numeric samples. Dates are inclusive ISO 8601 with a time zone. The range may use earlier history for comparison. No evidence after the cutoff is used.

Desktop, CLI and VS Code are supported when they write compatible local files to `$CODEX_HOME/sessions` or `archived_sessions` (default home `~/.codex`). For another location, put `--home PATH` **before** the command. Source labels can overlap between clients. Remote environments must expose their logs locally or run the tool there.

## Install for Windows

```powershell
python install.py --skill
$cs = "$env:LOCALAPPDATA\CacheSentinel\cache-sentinel.cmd"
& $cs start
& $cs status
& $cs test-notification
& $cs stop
```

Omit `--skill` for the standalone app. The installer copies a Python zip application and launcher. Keep Python installed. It leaves PATH, login tasks and Codex settings unchanged. Start runs in the background until stopped or signed out. Restart after login. Native Windows notifications use Windows PowerShell and may be suppressed by system settings. Check `status --json` for notification submission results and snapshot time.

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

Cache ratio is total cached input divided by input with known cache counts. Reasoning is shown separately and never added to output cost. Standard API USD estimates exclude unpriced records and cannot measure plan credits or actual billing. The idle threshold is a configurable reminder, not a server clock. See [methodology](docs/measurement.md) before drawing conclusions about savings.

## Maintenance

```powershell
& $cs stop
python install.py --uninstall
python -m unittest discover -s tests
```

For updates stop the process and rerun the installer. Managed files with local modifications are protected. Uninstall keeps aggregate snapshots and the alert ledger in `%LOCALAPPDATA%\CacheSentinel\data`. These include times, pseudonymous thread identifiers, model names and numeric data. Treat them as private. No session content is copied. Never submit logs or personal reports in issues.

On other platforms use the source CLI and console notifications. Windows is the installation target. Cache Sentinel is independent of OpenAI.
