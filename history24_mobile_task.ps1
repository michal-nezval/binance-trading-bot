param([ValidateSet('install','pause','resume','status')][string]$Action='status')
$ErrorActionPreference='Stop'
$name="BinancePaper-$env:USERNAME-history24-mobile"
$scriptPath=Join-Path $PSScriptRoot 'history24_mobile.py'
$dir=Join-Path $PSScriptRoot 'data\history24'
$pause=Join-Path $dir 'mobile.pause'
$description="Owner-private archive counters. $scriptPath"
$task=Get-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue
if ($task -and $task.Description -ne $description) {throw 'Unexpected scheduled task'}
if ($Action -eq 'install' -and -not $task) {
    $pythonw=(Get-Command pythonw.exe -CommandType Application | Select-Object -First 1).Source
    $owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
    $settings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $exec=New-ScheduledTaskAction -Execute $pythonw -Argument ('-E -s -u "' + $scriptPath + '" run') -WorkingDirectory $PSScriptRoot
    $task=Register-ScheduledTask -TaskName $name -Action $exec -Settings $settings -Principal $principal -Description $description
}
if (-not $task) {throw 'Missing mobile task'}
if ($Action -eq 'pause') {
    New-Item -ItemType File -Path $pause -Force | Out-Null
    Disable-ScheduledTask -InputObject $task | Out-Null
}
if ($Action -eq 'resume') {
    if (Test-Path -LiteralPath $pause) {Remove-Item -LiteralPath $pause}
    Enable-ScheduledTask -InputObject $task | Out-Null
}
if ($Action -in @('install','resume') -and -not (Test-Path -LiteralPath $pause)) {
    Start-ScheduledTask -InputObject $task
    Start-Sleep -Seconds 5
}
Get-ScheduledTask -TaskPath '\' -TaskName $name | Select-Object TaskName,State
$log=Join-Path $dir 'mobile.json'
if (Test-Path -LiteralPath $log) {Get-Content -LiteralPath $log -Encoding utf8}
