param([ValidateSet('install','pause','resume','status')][string]$Action='status')
$ErrorActionPreference='Stop'
$name="BinancePaper-$env:USERNAME-bot97EU100"
$scriptPath=Join-Path $PSScriptRoot 'eu_bot.py'
$python=Join-Path $PSScriptRoot '.venv94\Scripts\pythonw.exe'
$dir=Join-Path $PSScriptRoot 'data\bot97EU100C'
$before=Join-Path $PSScriptRoot 'data\bot97EU100'
$stop=Join-Path $dir 'stop'
$description="Virtual Kraken perpetual portfolio, public data only. $scriptPath"
$task=Get-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue
if ($task -and ($task.Description -ne $description -or $task.Actions.Execute -ne $python)) {
    throw 'Unexpected scheduled task'
}
if ($Action -eq 'install' -and -not $task) {
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Missing runtime' }
    $owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
    $logon=New-ScheduledTaskTrigger -AtLogOn -User $owner
    $watch=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $settings=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    $exec=New-ScheduledTaskAction -Execute $python -Argument ('-E -s -u "' + $scriptPath + '" --watch') -WorkingDirectory $PSScriptRoot
    $task=Register-ScheduledTask -TaskName $name -Action $exec -Trigger @($logon,$watch) -Settings $settings -Principal $principal -Description $description
}
if (-not $task) {throw 'Missing observer task'}
if ($Action -eq 'pause') {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    New-Item -ItemType File -Path $stop -Force | Out-Null
    # The version without the Coinbase signal may still be running, it watches its own folder.
    if (Test-Path -LiteralPath $before) {New-Item -ItemType File -Path (Join-Path $before 'stop') -Force | Out-Null}
    Disable-ScheduledTask -InputObject $task | Out-Null
}
if ($Action -eq 'resume') {
    if (Test-Path -LiteralPath $stop) {Remove-Item -LiteralPath $stop}
    Enable-ScheduledTask -InputObject $task | Out-Null
}
if ($Action -in @('install','resume') -and -not (Test-Path -LiteralPath $stop)) {
    Start-ScheduledTask -InputObject $task
    Start-Sleep -Seconds 4
}
Get-ScheduledTask -TaskPath '\' -TaskName $name | Select-Object TaskName,State
