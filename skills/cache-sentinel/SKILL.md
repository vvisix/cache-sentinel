---
name: cache-sentinel
description: Consult local Cache Sentinel statistics for Codex prompt cache hits, drops and observed recovery when requested. Excludes browser, build and application caches.
---

Run this in PowerShell. The fallback handles a virtualized LOCALAPPDATA.

```powershell
$sentinel = "$env:LOCALAPPDATA\CacheSentinel\cache-sentinel.cmd"
if (!(Test-Path -LiteralPath $sentinel)) { $sentinel = "$HOME\AppData\Local\CacheSentinel\cache-sentinel.cmd" }
& $sentinel status
```

If stopped or stale, run `& $sentinel analyze`. Use `analyze --sessions` for a session breakdown. For other platforms use `python -m cache_sentinel` from the project.

Return measured totals, period, coverage and any observed recovery. Distinguish estimated expiry from measured drops and API estimates from plan quota. Suggest only relevant actions. Never open rollouts, start Codex, change settings or send a warm-up request.
