# Registra el paper SMA200 con XS2D en el Programador de tareas (usuario actual). Solo cuenta paper.
# Quitar:  Unregister-ScheduledTask -TaskName quant-research-paper-SMA200 -Confirm:$false
# 17:19 y 17:24 (hora de España): decide y opera, dentro de la ventana 16:15-16:28 de Londres.
# 17:50 y 18:20: solo registra las ejecuciones del dia, si hubo orden.
$root = Split-Path -Parent $PSScriptRoot
$action = New-ScheduledTaskAction -Execute "$root\.venv\Scripts\pythonw.exe" -Argument "scripts\paper_sma200.py" -WorkingDirectory $root
$days = 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
$triggers = foreach ($t in '17:19', '17:24', '17:50', '18:20') { New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $t }
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'quant-research-paper-SMA200' -Action $action -Trigger $triggers -Settings $settings `
    -Description 'PAPER: XS2D si SPY > SMA200, orden limite desde IB Gateway paper' -Force | Out-Null
Get-ScheduledTaskInfo -TaskName 'quant-research-paper-SMA200' | Select-Object TaskName, NextRunTime
