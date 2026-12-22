param([ValidateSet('install','pause','resume','status')][string]$Action='status')
$ErrorActionPreference='Stop'
$name="BinancePaper-$env:USERNAME-forward160"
$scriptPath=Join-Path $PSScriptRoot 'forward160.py'
$python=Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$dir=Join-Path $PSScriptRoot 'data\forward160'
$stop=Join-Path $dir 'stop'
$description="Public USDT and USDC paper screening only. $scriptPath"
$arguments='-E -s -u "' + $scriptPath + '" --watch'
$task=Get-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue
if ($task -and ($task.Description -ne $description -or $task.Actions.Count -ne 1 -or $task.Actions.Execute -ne $python -or $task.Actions.Arguments -ne $arguments -or $task.Actions.WorkingDirectory -ne $PSScriptRoot)) {
    throw 'Unexpected scheduled task'
}
if ($Action -eq 'install' -and -not $task) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'reports\forward160\frozen.json'))) { throw 'Missing fixed plan' }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Missing runtime' }
    $owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
    $logon=New-ScheduledTaskTrigger -AtLogOn -User $owner
    $watch=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    $exec=New-ScheduledTaskAction -Execute $python -Argument $arguments -WorkingDirectory $PSScriptRoot
    $task=Register-ScheduledTask -TaskName $name -Action $exec -Trigger @($logon,$watch) -Settings $settings -Principal $principal -Description $description
}
if (-not $task) {throw 'Missing observer task'}
if ($Action -eq 'pause') {
    New-Item -ItemType File -Path $stop -Force | Out-Null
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
