# Registra el paper SMA200 2x en el Programador de tareas (usuario actual). Solo cuenta paper.
# Quitar:  Unregister-ScheduledTask -TaskName quant-research-paper-SMA200 -Confirm:$false
# Lanza a las 21:33 y 21:41 y a las 22:33 y 22:41 (hora de España). El script solo actúa entre 30 y 15 minutos antes del cierre.
# Las 18:33 y 18:41 son para los días en que NYSE cierra a las 13:00 (19:00 en España); el resto de días no hacen nada.
$root = Split-Path -Parent $PSScriptRoot
$action = New-ScheduledTaskAction -Execute "$root\.venv\Scripts\pythonw.exe" -Argument "scripts\paper_sma200.py" -WorkingDirectory $root
$days = 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
$triggers = foreach ($t in '18:33', '18:41', '21:33', '21:41', '22:33', '22:41') { New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $t }
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'quant-research-paper-SMA200' -Action $action -Trigger $triggers -Settings $settings `
    -Description 'PAPER: SPY 2x si cierre > SMA200, MOC desde IB Gateway paper' -Force | Out-Null
Get-ScheduledTaskInfo -TaskName 'quant-research-paper-SMA200' | Select-Object TaskName, NextRunTime
