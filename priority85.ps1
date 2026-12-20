$ErrorActionPreference = 'Stop'
$taskName = "BinancePaper-$env:USERNAME-history24"
$task = Get-ScheduledTask -TaskPath '\' -TaskName $taskName
$scriptPath = Join-Path $PSScriptRoot 'history24.py'
if ($task.Description -ne "Public spot archive only. $scriptPath" -or $task.State -ne 'Running') {
    throw 'Expected existing running archive task'
}
$control = Join-Path $PSScriptRoot 'data\history24'
$dir = Join-Path $PSScriptRoot 'data\history32'
$flag = Join-Path $dir 'pause'
if (-not (Test-Path -LiteralPath (Join-Path $control 'pause')) -or
    (Get-Content -LiteralPath (Join-Path $control 'preferred_quote') -Raw).Trim() -ne 'USDC' -or
    (Test-Path -LiteralPath (Join-Path $dir 'finished'))) { throw 'USDC not active' }
$token = [guid]::NewGuid().ToString()
$owned = $false
try {
    New-Item -ItemType File -Path $flag -Value $token | Out-Null
    $owned = $true
    $until = (Get-Date).AddSeconds(100)
    while ((Get-ScheduledTask -TaskPath '\' -TaskName $taskName).State -eq 'Running') {
        if ((Get-Date) -ge $until) { throw 'Worker still busy' }
        Start-Sleep -Seconds 1
    }
    if ((Get-Content -LiteralPath $flag -Raw) -ne $token) { throw 'Pause changed' }
    Remove-Item -LiteralPath $flag
    $owned = $false
    & python -E -s -u (Join-Path $PSScriptRoot 'priority85.py') --fetch
    if ($LASTEXITCODE -ne 0) { throw 'Priority download failed' }
} finally {
    if ($owned -and (Test-Path -LiteralPath $flag) -and (Get-Content -LiteralPath $flag -Raw) -eq $token) {
        Remove-Item -LiteralPath $flag
    }
    if (-not (Test-Path -LiteralPath $flag) -and (Test-Path -LiteralPath (Join-Path $control 'pause')) -and
        (Get-Content -LiteralPath (Join-Path $control 'preferred_quote') -Raw).Trim() -eq 'USDC') {
        Start-ScheduledTask -InputObject $task
        Start-Sleep -Seconds 3
        Get-ScheduledTask -TaskPath '\' -TaskName $taskName | Select-Object TaskName,State
    }
}
