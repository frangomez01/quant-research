# Registra la captura diaria de cadenas de SPY en el Programador de tareas de Windows (usuario actual).
# Quitar:  Unregister-ScheduledTask -TaskName quant-research-captura-SPY -Confirm:$false
# Lanza a las 16, 17 y 18 h (hora de España) y el propio script decide si son las 11:00-11:30 en Nueva York.
$root = Split-Path -Parent $PSScriptRoot
$action = New-ScheduledTaskAction -Execute "$root\.venv\Scripts\pythonw.exe" -Argument "scripts\capture_chain.py" -WorkingDirectory $root
$days = 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
$triggers = foreach ($h in 16, 17, 18) { foreach ($m in '03', '17') {
    New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At "${h}:$m" } }
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 12) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'quant-research-captura-SPY' -Action $action -Trigger $triggers -Settings $settings `
    -Description 'Solo lectura: guarda bid/ask de opciones de SPY desde IB Gateway paper' -Force | Out-Null
Get-ScheduledTaskInfo -TaskName 'quant-research-captura-SPY' | Select-Object TaskName, NextRunTime
