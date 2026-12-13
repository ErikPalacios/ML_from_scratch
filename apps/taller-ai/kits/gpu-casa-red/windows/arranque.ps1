# arranque.ps1 v1 - Dojo, Tu GPU en casa, estacion 8 (la casa). Dado: no se toca.
# Que la casa vuelva sola despues de un corte de luz (la laptop no tiene bateria). Corre en PowerShell COMO ADMINISTRADOR:
#
#   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion leer       # no cambia nada: como esta hoy
#   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion instalar   # la tarea y el .wslconfig
#   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion quitar     # quita la tarea (el .wslconfig se queda)
#
# La cadena despues de que vuelve la luz, y quien hace cada eslabon:
#   1. La laptop prende ............ el BIOS ("encender al detectar corriente", SI existe en el tuyo) o alguien con el boton.
#   2. Windows inicia sesion ....... Autologon de Sysinternals (Microsoft). Lo instalas TU y TU escribes la contrasena: este
#                                    script no la pide ni la toca. Autologon la guarda cifrada (un secreto LSA), no en texto.
#   3. Arranca Ubuntu .............. la tarea Dojo-Casa-Arranque, "al iniciar sesion" (NO "al arrancar": WSL no arranca desde
#                                    la sesion 0, la de los servicios). Corre C:\dojo-casa\al-iniciar.ps1, que bloquea la
#                                    pantalla y mantiene vivo a WSL.
#   4. Docker y la casa ............ systemd arranca Docker al arrancar Ubuntu; Docker levanta los contenedores que estaban
#                                    arriba (restart: unless-stopped). al-arrancar.sh lo revisa y anota los tiempos.
#   5. WSL no se apaga solo ........ .wslconfig: instanceIdleTimeout=-1 ([general]) y, en Windows 11, vmIdleTimeout=-1 ([wsl2]).
# Lo que este script NO hace (lo haces tu, la hoja de corrida dice como): el BIOS, Autologon y las horas activas de Windows
# Update. La tarea y al-iniciar.ps1 viven en C:\dojo-casa\ (no en \\wsl.localhost: al iniciar sesion, WSL todavia no corre).
# ASCII a proposito (Windows PowerShell 5.1).
param(
  [ValidateSet('leer', 'instalar', 'quitar')][string]$Accion = 'leer',
  [string]$Tarea = 'Dojo-Casa-Arranque',
  [string]$Carpeta = 'C:\dojo-casa'
)
$ErrorActionPreference = 'Stop'
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Write-Host 'X Abre PowerShell como administrador (clic derecho > Ejecutar como administrador).'; exit 1 }
$build = [Environment]::OSVersion.Version.Build
$wslconfig = Join-Path $env:USERPROFILE '.wslconfig'

function Poner-Ini([string[]]$lineas, [string]$seccion, [string]$clave, [string]$valor) {
  # Pone clave=valor en [seccion] del .wslconfig: cambia la linea si ya esta, la agrega si no (y la seccion, si falta).
  $out = New-Object System.Collections.Generic.List[string]
  $actual = ''; $puesta = $false; $vista = $false
  foreach ($l in $lineas) {
    if ($l -match '^\s*\[(.+)\]\s*$') {
      if ($actual -eq $seccion -and -not $puesta) { $out.Add("$clave=$valor"); $puesta = $true }
      $actual = $Matches[1].Trim(); if ($actual -eq $seccion) { $vista = $true }
      $out.Add($l); continue
    }
    if ($actual -eq $seccion -and $l -match "^\s*$clave\s*=") { $out.Add("$clave=$valor"); $puesta = $true; continue }
    $out.Add($l)
  }
  if (-not $puesta) {
    if (-not $vista) { $out.Add(''); $out.Add("[$seccion]") }
    $out.Add("$clave=$valor")
  }
  return ,$out.ToArray()
}

if ($Accion -eq 'instalar') {
  New-Item -ItemType Directory -Force -Path $Carpeta | Out-Null
  Copy-Item (Join-Path $PSScriptRoot 'al-iniciar.ps1') (Join-Path $Carpeta 'al-iniciar.ps1') -Force
  Write-Host "ok  $Carpeta\al-iniciar.ps1"

  $usuario = "$env:USERDOMAIN\$env:USERNAME"
  $accionT = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Carpeta\al-iniciar.ps1`""
  $disparo = New-ScheduledTaskTrigger -AtLogOn -User $usuario
  $quien = New-ScheduledTaskPrincipal -UserId $usuario -LogonType Interactive -RunLevel Highest
  # Sin limite de tiempo (la tarea vive mientras viva WSL), aunque no haya bateria, y si se perdio el momento, en cuanto se pueda.
  $ajustes = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -MultipleInstances IgnoreNew
  Unregister-ScheduledTask -TaskName $Tarea -Confirm:$false -ErrorAction SilentlyContinue
  Register-ScheduledTask -TaskName $Tarea -Action $accionT -Trigger $disparo -Principal $quien -Settings $ajustes `
    -Description 'Dojo, Tu GPU en casa, estacion 8: arranca Ubuntu (WSL) y la casa al iniciar sesion' | Out-Null
  Write-Host "ok  tarea $Tarea : al iniciar sesion $usuario, con privilegios altos, sin limite de tiempo"

  $lineas = if (Test-Path $wslconfig) { @(Get-Content $wslconfig) } else { @() }
  if (Test-Path $wslconfig) { Copy-Item $wslconfig "$wslconfig.antes-casa" -Force }
  $lineas = Poner-Ini $lineas 'general' 'instanceIdleTimeout' '-1'
  if ($build -ge 22000) { $lineas = Poner-Ini $lineas 'wsl2' 'vmIdleTimeout' '-1' }   # documentado solo para Windows 11
  [System.IO.File]::WriteAllText($wslconfig, (($lineas -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
  Write-Host "ok  $wslconfig (el anterior quedo como .wslconfig.antes-casa). Toma efecto con: wsl --shutdown"
}
if ($Accion -eq 'quitar') {
  Unregister-ScheduledTask -TaskName $Tarea -Confirm:$false -ErrorAction SilentlyContinue
  Write-Host "ok  sin la tarea $Tarea (el .wslconfig y Autologon se quedan como estan)"
}

# ---------------------------------------------------------------- leer (siempre, al final): lo que hay hoy, sin secretos
Write-Host ''
Write-Host "== La tarea $Tarea"
$t = Get-ScheduledTask -TaskName $Tarea -ErrorAction SilentlyContinue
if ($t) {
  $i = $t | Get-ScheduledTaskInfo
  Write-Host "  estado=$($t.State) disparo=$($t.Triggers[0].CimClass.CimClassName) nivel=$($t.Principal.RunLevel) ultima=$($i.LastRunTime) resultado=$($i.LastTaskResult)"
} else { Write-Host '  NO existe: -Accion instalar' }
Write-Host '== Autologon (solo si esta prendido; la contrasena no se lee)'
$wl = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
Write-Host "  AutoAdminLogon=$($wl.AutoAdminLogon) DefaultUserName=$($wl.DefaultUserName)  (1 = prendido; si no: Autologon de Sysinternals, la hoja de corrida)"
Write-Host '== Horas activas de Windows Update (en esas horas no reinicia solo)'
$ux = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings' -ErrorAction SilentlyContinue
Write-Host "  de $($ux.ActiveHoursStart):00 a $($ux.ActiveHoursEnd):00  (Configuracion > Windows Update > Opciones avanzadas > Horas activas)"
Write-Host '== .wslconfig'
if (Test-Path $wslconfig) { Get-Content $wslconfig | ForEach-Object { Write-Host "  $_" } } else { Write-Host '  (no existe)' }
Write-Host '== Energia conectada a la corriente (estacion 2: no suspender)'
powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE | Select-String 'AC Power Setting|Configuraci' | ForEach-Object { Write-Host "  $_" }
Write-Host '== El BIOS: este script no lo puede leer. Revisalo tu (F10 al prender una HP) y anota si existe la opcion de prender al volver la corriente.'
