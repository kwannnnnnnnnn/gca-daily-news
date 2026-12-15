# GCA news monitor - backup trigger for GitHub Actions
# GitHub cron often misses slots; this fires workflow_dispatch every 30 min
# while the PC is on (07-22 KST). Widened from 08-18 on 2026-09-08:
# the site sat stale from 9/7 20:55 to 9/8 10:00 because the PC was off
# overnight and GitHub's own cron did not fire that morning.
# Remove with:  schtasks /Delete /TN "GCA-News-Trigger" /F

$ErrorActionPreference = 'SilentlyContinue'
$repo = 'kwannnnnnnnnn/gca-daily-news'
$log  = Join-Path $PSScriptRoot '_trigger.log'

function Log($m) { "$(Get-Date -Format 'MM-dd HH:mm') $m" | Add-Content -Path $log -Encoding UTF8 }

$h = (Get-Date).Hour
if ($h -lt 7 -or $h -ge 22) { exit 0 }

$gh = (Get-Command gh -ErrorAction SilentlyContinue).Source
if (-not $gh) { Log 'SKIP no gh'; exit 0 }

# Count only the news workflow. Without -w the newest run is often the Pages deploy
# (created ~8 min after each news run), which made every other slot SKIP -> hourly cadence.
$last = & $gh run list -R $repo -w daily.yml -L 1 --json createdAt -q '.[0].createdAt' 2>$null
if ($last) {
    try {
        $t0 = ([datetime]::Parse($last)).ToUniversalTime()
        $age = (New-TimeSpan -Start $t0 -End (Get-Date).ToUniversalTime()).TotalMinutes
        if ($age -lt 25) { Log ("SKIP recent run {0:N0} min ago" -f $age); exit 0 }
    } catch { }
}

# Right after boot the network is often not ready (143 FAILs logged by 2026-12-15): retry.
$ok = $false
foreach ($try in 1..4) {
    & $gh workflow run daily.yml -R $repo 2>$null
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Start-Sleep -Seconds 45
}
if ($ok) { Log "RUN triggered (try $try)" } else { Log "FAIL exit=$LASTEXITCODE after 4 tries" }

if ((Test-Path $log) -and ((Get-Item $log).Length -gt 100KB)) {
    Get-Content $log -Tail 200 | Set-Content $log -Encoding UTF8
}
