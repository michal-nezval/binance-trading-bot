param([ValidateSet('install','status','stop','start','remove')][string]$Action = 'status')
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot 'data\paper-runtime'
$paused = Join-Path $runtime 'paused'
$runner = Join-Path $PSScriptRoot 'paper_runner.py'
$workers = @('bot', 'basket', 'ws_paper', 'paper24', 'paper25', 'contest24_live')
$owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$prefix = "BinancePaper-$env:USERNAME-"
$description = "Local paper simulations only. $runner"

function Get-PaperTask([string]$Worker) {
    $item = Get-ScheduledTask -TaskPath '\' -TaskName ($prefix + $Worker) -ErrorAction SilentlyContinue
    if ($item -and $item.Description -ne $description) {
        throw "Task name already used by another application: $prefix$Worker"
    }
    return $item
}

if ($Action -eq 'install') {
    $pythonw = (Get-Command pythonw.exe -CommandType Application | Select-Object -First 1).Source
    $principal = New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
    $logon = New-ScheduledTaskTrigger -AtLogOn -User $owner
    $watch = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    foreach ($worker in $workers) {
        if (Get-PaperTask $worker) { continue }
        $exec = New-ScheduledTaskAction -Execute $pythonw -Argument ('-E -s -u "' + $runner + '" ' + $worker) -WorkingDirectory $PSScriptRoot
        Register-ScheduledTask -TaskName ($prefix + $worker) -Action $exec -Trigger @($logon,$watch) -Settings $settings -Principal $principal -Description $description | Out-Null
    }
}
if ($Action -in @('start','install')) {
    foreach ($worker in $workers) {
        if (-not (Get-PaperTask $worker)) { throw "Missing $prefix$worker" }
    }
    if (Test-Path -LiteralPath $paused) { Remove-Item -LiteralPath $paused }
    $streamStop = Join-Path $runtime 'ws_paper.stop'
    if (Test-Path -LiteralPath $streamStop) { Remove-Item -LiteralPath $streamStop }
    $learnerStop = Join-Path $runtime 'paper24.stop'
    if (Test-Path -LiteralPath $learnerStop) { Remove-Item -LiteralPath $learnerStop }
    $flowStop = Join-Path $runtime 'paper25.stop'
    if (Test-Path -LiteralPath $flowStop) { Remove-Item -LiteralPath $flowStop }
    $observerStop = Join-Path $runtime 'contest24_live.stop'
    if (Test-Path -LiteralPath $observerStop) { Remove-Item -LiteralPath $observerStop }
    foreach ($worker in $workers) {
        $task = Get-PaperTask $worker
        if ($task.State -eq 'Disabled') { Enable-ScheduledTask -InputObject $task | Out-Null }
        if ($task.State -ne 'Running') { Start-ScheduledTask -InputObject $task }
    }
}
if ($Action -in @('stop','remove')) {
    New-Item -ItemType Directory -Force -Path $runtime | Out-Null
    Set-Content -LiteralPath $paused -Value 'paused'
    foreach ($worker in $workers) {
        $task = Get-PaperTask $worker
        if (-not $task) { continue }
        Disable-ScheduledTask -InputObject $task | Out-Null
        Push-Location $PSScriptRoot
        try {
            $python = Join-Path (Split-Path $task.Actions[0].Execute) 'python.exe'
            & $python -E -s ($worker + '.py') stop
            if ($LASTEXITCODE -ne 0) { throw "Could not stop $worker" }
        } finally { Pop-Location }
        if ($Action -eq 'remove') {
            Unregister-ScheduledTask -TaskName ($prefix + $worker) -TaskPath '\' -Confirm:$false
        }
    }
}
foreach ($worker in $workers) {
    $task = Get-PaperTask $worker
    if ($task) {
        $info = Get-ScheduledTaskInfo -InputObject $task
        [pscustomobject]@{Task=$task.TaskName; State=$task.State; LastRun=$info.LastRunTime; NextCheck=$info.NextRunTime}
    }
    $log = Join-Path $runtime ($worker + '.log')
    if (Test-Path -LiteralPath $log) { Get-Content -LiteralPath $log -Tail 2 -Encoding UTF8 }
}
