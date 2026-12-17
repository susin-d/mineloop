# Starts the local hub (no serial port) and the read-only CRM status sync, hidden.
# Registered at logon by:  powershell -File code\hub\autostart.ps1 -Install
# Secrets such as GEMINI_API_KEY live in code\hub\.env (gitignored), never here.
param([switch]$Install, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$task = 'MineLoop Hub Autostart'
$root = Resolve-Path "$PSScriptRoot\..\.."

if ($Uninstall) { Unregister-ScheduledTask -TaskName $task -Confirm:$false; return }
if ($Install) {
  $action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSCommandPath`""
  $trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
  $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero)
  Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
  "Registered '$task'."; return
}

$logDir = Join-Path $root 'code\hub\data'
New-Item -ItemType Directory -Force $logDir | Out-Null
$envFile = Join-Path $root 'code\hub\.env'
if (Test-Path $envFile) {
  Get-Content $envFile | Where-Object { $_ -match '^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)$' } |
    ForEach-Object { [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim('"')) }
}

$listening = { [bool](Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) }
if (-not (& $listening)) {
  $exe = @('release', 'debug') | ForEach-Object { Join-Path $root "code\target\$_\mineloop-hub.exe" } |
    Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $exe) { throw 'Build the hub first: cargo build --release -p mineloop-hub' }
  Start-Process $exe -ArgumentList '--port', 'none', '--ignore-usb', 'COM14' -WorkingDirectory (Join-Path $root 'code') `
    -WindowStyle Hidden -RedirectStandardOutput "$logDir\autostart-hub.log" -RedirectStandardError "$logDir\autostart-hub.err"
  for ($i = 0; $i -lt 60 -and -not (& $listening); $i++) { Start-Sleep 1 }
}

$syncRunning = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" |
  Where-Object { $_.CommandLine -match 'status_sync|hub_agent\.agent' }
if (-not $syncRunning) {
  Start-Process python -ArgumentList 'status_sync.py' -WorkingDirectory (Join-Path $root 'crm\iot') `
    -WindowStyle Hidden -RedirectStandardOutput "$logDir\autostart-sync.log" -RedirectStandardError "$logDir\autostart-sync.err"
}
