# Avisa en pantalla si IB Gateway paper no responde en 127.0.0.1:4002. No abre Gateway, no inicia sesion, no opera.
# Registrar:  powershell -ExecutionPolicy Bypass -File scripts\notify_gateway.ps1 -Register
# Quitar:     Unregister-ScheduledTask -TaskName quant-research-aviso-Gateway -Confirm:$false
# Probar:     powershell -ExecutionPolicy Bypass -File scripts\notify_gateway.ps1 -Test
# Sin tildes a proposito: PowerShell 5 lee mal los .ps1 en UTF-8 sin BOM.
param([switch]$Register, [switch]$Test)

if ($Register) {
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' `
        -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    $days = 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'
    $triggers = foreach ($t in '16:45', '17:10') { New-ScheduledTaskTrigger -Weekly -DaysOfWeek $days -At $t }
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName 'quant-research-aviso-Gateway' -Action $action -Trigger $triggers `
        -Settings $settings -Description 'Avisa si IB Gateway paper no esta abierto antes de las 17:00' -Force | Out-Null
    Get-ScheduledTaskInfo -TaskName 'quant-research-aviso-Gateway' | Select-Object TaskName, NextRunTime
    exit 0
}

$open = $false
$client = New-Object System.Net.Sockets.TcpClient
try { $open = $client.ConnectAsync('127.0.0.1', 4002).Wait(3000) } catch { $open = $false } finally { $client.Close() }

if ($Test -or -not $open) {
    $text = "IB Gateway paper no responde.`n`nAbrelo en modo paper e inicia sesion antes de las 17:00 " +
            "y dejalo abierto hasta las 18:25.`n`n17:03  captura de opciones de SPY`n17:19  paper del SMA200 (XS2D)"
    $seconds = if ($Test) { 15 } else { 1200 }
    # 48 = icono de aviso, 4096 = siempre encima; se cierra solo
    (New-Object -ComObject WScript.Shell).Popup($text, $seconds, 'quant-research', 48 + 4096) | Out-Null
}
