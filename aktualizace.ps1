# Downloads the newest version from GitHub and restarts all installed paper bots. Accounts, positions and history stay untouched.
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$before=(git rev-parse HEAD)
git pull --ff-only origin main
if ($LASTEXITCODE -ne 0) { throw 'git pull failed, bots keep running the old version' }
$after=(git rev-parse HEAD)
if ($before -eq $after) { Write-Host 'Already up to date, restarting bots anyway.' }
foreach ($bot in 'bot94','eu_bot','eu2_bot') {
    $task=Join-Path $PSScriptRoot ($bot+'_task.ps1')
    try { & $task pause | Out-Null } catch { Write-Host "$bot is not installed: $($_.Exception.Message)"; continue }
    # A running pass finishes first, so that nothing is lost.
    for ($i=0; $i -lt 90; $i++) {
        $running=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like "*$bot.py*--watch*" })
        if ($running.Count -eq 0) { break }
        Start-Sleep -Seconds 2
    }
    if ($running.Count -ne 0) { Write-Host "$bot is still finishing its pass, it restarts within five minutes." }
    & $task resume
}
