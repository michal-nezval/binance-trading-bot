param([ValidateSet('install','pause','resume','status')][string]$Action='status')
$ErrorActionPreference='Stop'
$name="BinancePaper-$env:USERNAME-history24"
$scriptPath=Join-Path $PSScriptRoot 'history24.py'
$dir=Join-Path $PSScriptRoot 'data\history24'
$pause=Join-Path $dir 'pause'
$finish=Join-Path $dir 'finished'
$description="Public spot archive only. $scriptPath"
$task=Get-ScheduledTask -TaskPath '\' -TaskName $name -ErrorAction SilentlyContinue
if ($task -and $task.Description -ne $description) {throw 'Unexpected scheduled task'}
if ($Action -eq 'install' -and -not $task) {
    $pythonw=(Get-Command pythonw.exe -CommandType Application | Select-Object -First 1).Source
    $owner=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal=New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
    $logon=New-ScheduledTaskTrigger -AtLogOn -User $owner
    $watch=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(15) -RepetitionInterval (New-TimeSpan -Minutes 15) -RepetitionDuration (New-TimeSpan -Days 30)
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    $exec=New-ScheduledTaskAction -Execute $pythonw -Argument ('-E -s -u "' + $scriptPath + '"') -WorkingDirectory $PSScriptRoot
    $task=Register-ScheduledTask -TaskName $name -Action $exec -Trigger @($logon,$watch) -Settings $settings -Principal $principal -Description $description
}
if (-not $task) {throw 'Missing archive task'}
if ($Action -eq 'pause') {
    New-Item -ItemType File -Path $pause -Force | Out-Null
    Disable-ScheduledTask -InputObject $task | Out-Null
}
if ($Action -eq 'resume') {
    if (Test-Path -LiteralPath $finish) {throw 'Check the completed run and its limits first'}
    if (Test-Path -LiteralPath $pause) {Remove-Item -LiteralPath $pause}
    Enable-ScheduledTask -InputObject $task | Out-Null
}
if ($Action -in @('install','resume') -and -not (Test-Path -LiteralPath $pause) -and -not (Test-Path -LiteralPath $finish)) {
    Start-ScheduledTask -InputObject $task
    Start-Sleep -Seconds 3
}
Get-ScheduledTask -TaskPath '\' -TaskName $name | Select-Object TaskName,State
$log=Join-Path $dir 'history.log'
if (Test-Path -LiteralPath $log) {Get-Content -LiteralPath $log -Tail 6 -Encoding utf8}
