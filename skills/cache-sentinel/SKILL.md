---
name: cache-sentinel
description: Consult local Cache Sentinel statistics for Codex prompt cache hits, drops and observed recovery when requested. Excludes browser, build and application caches.
---

Use the installed command. The fallback handles a virtualized LOCALAPPDATA and the source installer.

```powershell
$desktop = "$HOME\AppData\Local\Programs\Cache Sentinel"
if (Test-Path -LiteralPath "$desktop\cache-sentinel.exe") {
    $sentinel = "$desktop\cache-sentinel.exe"
    $options = @("-I", "$desktop\launch.py")
} else {
    $sentinel = "$env:LOCALAPPDATA\CacheSentinel\cache-sentinel.cmd"
    if (!(Test-Path -LiteralPath $sentinel)) { $sentinel = "$HOME\AppData\Local\CacheSentinel\cache-sentinel.cmd" }
    $options = @()
}
& $sentinel @options status
```

If stopped or stale, run `& $sentinel @options analyze`. Use `analyze --sessions` for a session breakdown. For other platforms use `python -m cache_sentinel` from the project.

Return measured totals, period, coverage and any observed recovery. Distinguish estimated expiry from measured drops and API estimates from plan quota. Suggest only relevant actions. Never open rollouts, start Codex, change settings or send a warm-up request.
