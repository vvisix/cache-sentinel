# Read-only sampling of an existing Windows watcher. No session text or identifiers in output.
param(
    [ValidateRange(1,1440)][int]$Minutes = 30,
    [ValidateRange(1,60)][int]$Interval = 5,
    [string]$Output = ".local\stability-$([DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')).csv"
)
$ErrorActionPreference = 'Stop'
$app = Join-Path $env:LOCALAPPDATA "CacheSentinel"
$program = Join-Path $app "sentinel.pyz"
$snapshot = Join-Path $app "data\status.json"
$watchers = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.Contains($program) -and $_.CommandLine -match '\bwatch\b' })
if ($watchers.Count -ne 1) { throw "Expected one installed monitor" }
$proc = Get-Process -Id $watchers[0].ProcessId
if (Test-Path -LiteralPath $Output) { throw "Output already exists" }
$null = New-Item -ItemType Directory -Path (Split-Path -Parent ([IO.Path]::GetFullPath($Output))) -Force
$timer = [Diagnostics.Stopwatch]::StartNew()
$initialCpu = $proc.TotalProcessorTime.TotalSeconds
$initial = $null
$failures = 0
$csvOptions = @{}
if ($PSVersionTable.PSVersion.Major -lt 6) { $csvOptions.NoTypeInformation = $true }
do {
    $proc.Refresh()
    if ($proc.HasExited) { throw "Watcher exited during sampling" }
    $t = $timer.Elapsed.TotalSeconds
    $state = Get-Content -LiteralPath $snapshot -Raw | ConvertFrom-Json
    if ($null -eq $initial) { $initial = $state.started }
    $age = ([datetime]::UtcNow - (Get-Item -LiteralPath $snapshot).LastWriteTimeUtc).TotalSeconds
    $healthy = $age -lt 120 -and $state.started -eq $initial -and !$state.write_errors -and !$state.read_errors
    if (!$healthy) { $failures++ }
    [pscustomobject]@{
        seconds = [math]::Round($t,3)
        cpu_seconds = [math]::Round($proc.TotalProcessorTime.TotalSeconds - $initialCpu,4)
        resident_mib = [math]::Round($proc.WorkingSet64 / 1MB,3)
        private_mib = [math]::Round($proc.PrivateMemorySize64 / 1MB,3)
        handles = $proc.HandleCount
        requests = $state.totals.requests
        snapshot_age = [math]::Round($age,1)
        healthy = $healthy
    } | Export-Csv -LiteralPath $Output -Append -Encoding UTF8 @csvOptions
    if ($t -ge 60*$Minutes) { break }
    Start-Sleep -Seconds $Interval
} while ($true)
if ($failures) { throw "$failures unhealthy samples" }
Write-Output "Sampling complete. Results in $Output"
