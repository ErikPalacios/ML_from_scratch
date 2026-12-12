# preparar-windows.ps1 v1 - Dojo, Tu GPU en casa, estacion 2 (entorno).
# Deja Windows como lo pide la rama: el .wslconfig de tu receta, la puerta del firewall para el sshd de WSL y la laptop sin
# suspenderse ni hibernar conectada a la corriente (ni al cerrar la tapa). Corre en PowerShell COMO ADMINISTRADOR:
#
#   powershell -ExecutionPolicy Bypass -File .\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0
#
# -Red mirrored : WSL usa la red de Windows; se abre el puerto en el firewall de Hyper-V (el que filtra a WSL).
# -Red nat      : Windows 10 (sin mirrored). Se abre el puerto en el firewall de Windows y despues va reenvio.ps1.
# -InactivoMs   : instanceIdleTimeout del .wslconfig. -1 = WSL no apaga tu Ubuntu por estar ocioso.
# -MemoriaGB    : 0 = la RAM que WSL toma por omision (la mitad). Otro numero = memory=<n>GB.
# -SoloMostrar  : dice lo que haria, sin cambiar nada (no pide administrador).
#
# El .wslconfig anterior queda como .wslconfig.antes-dojo. No instala nada. Va en ASCII a proposito: Windows PowerShell 5.1
# lee un .ps1 sin BOM en la codificacion vieja de Windows y romperia los acentos.
param(
  [ValidateSet('mirrored', 'nat')][string]$Red = 'mirrored',
  [int]$Puerto = 2222,
  [int]$InactivoMs = -1,
  [int]$MemoriaGB = 0,
  [switch]$SoloMostrar
)
$ErrorActionPreference = 'Stop'
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$admin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin -and -not $SoloMostrar) {
  Write-Host 'X Abre PowerShell como administrador (Inicio > PowerShell > clic derecho > Ejecutar como administrador).'
  exit 1
}
function Hacer([string]$que, [scriptblock]$bloque) {
  if ($SoloMostrar) { Write-Host "  (haria) $que" } else { & $bloque; Write-Host "  ok  $que" }
}

Write-Host '== 1/4 El driver de NVIDIA (solo se lee)'
$smi = & nvidia-smi --query-gpu=name,driver_version --format=csv,noheader 2>$null
if (-not $smi) { Write-Host 'X No hay nvidia-smi: instala el driver de NVIDIA para Windows primero (paso driver de tu receta).'; exit 1 }
$version = (($smi | Select-Object -First 1) -split ',')[1].Trim()
$rama = [int]($version.Split('.')[0])
if ($rama -lt 580) { Write-Host "X Driver $version (rama $rama): la rama pide 580 o mas nueva. Actualizalo y vuelve a correr esto."; exit 1 }
Write-Host "  ok  $($smi | Select-Object -First 1)"

Write-Host '== 2/4 El .wslconfig'
$lineas = @('[general]', "instanceIdleTimeout=$InactivoMs")
$wsl2 = @()
if ($Red -eq 'mirrored') { $wsl2 += 'networkingMode=mirrored' }
if ($MemoriaGB -gt 0) { $wsl2 += "memory=$($MemoriaGB)GB" }
if ($wsl2.Count -gt 0) { $lineas += ''; $lineas += '[wsl2]'; $lineas += $wsl2 }
$texto = ($lineas -join "`n") + "`n"
$archivo = Join-Path $env:USERPROFILE '.wslconfig'
Write-Host $texto
Hacer "escribir $archivo (el anterior, si habia, queda como .wslconfig.antes-dojo)" {
  if (Test-Path $archivo) { Copy-Item $archivo "$archivo.antes-dojo" -Force }
  [System.IO.File]::WriteAllText($archivo, $texto, (New-Object System.Text.UTF8Encoding($false)))
}

Write-Host "== 3/4 El firewall: dejar entrar al puerto $Puerto"
if ($Red -eq 'mirrored') {
  $regla = Get-NetFirewallHyperVRule -Name WSL-SSH -ErrorAction SilentlyContinue
  if ($regla) { Write-Host "  ok  ya existe la regla WSL-SSH de Hyper-V (puertos: $($regla.LocalPorts))" }
  else {
    Hacer "regla de Hyper-V WSL-SSH: entrada, TCP $Puerto, hacia WSL" {
      New-NetFirewallHyperVRule -Name WSL-SSH -DisplayName 'WSL SSH' -Direction Inbound `
        -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalPorts $Puerto | Out-Null
    }
  }
} else {
  $regla = Get-NetFirewallRule -Name WSL-SSH-reenvio -ErrorAction SilentlyContinue
  if ($regla) { Write-Host '  ok  ya existe la regla WSL-SSH-reenvio del firewall de Windows' }
  else {
    Hacer "regla del firewall de Windows WSL-SSH-reenvio: entrada, TCP $Puerto, red privada" {
      New-NetFirewallRule -Name WSL-SSH-reenvio -DisplayName 'WSL SSH (reenvio)' -Direction Inbound -Protocol TCP `
        -LocalPort $Puerto -Action Allow -Profile Private | Out-Null
    }
  }
  Write-Host '  Despues de arrancar WSL: reenvio.ps1 (como administrador), cada vez que WSL arranque.'
}

Write-Host '== 4/4 La energia, conectada a la corriente (AC)'
Hacer 'no suspender (standby-timeout-ac 0)' { powercfg /change standby-timeout-ac 0 }
Hacer 'no hibernar (hibernate-timeout-ac 0)' { powercfg /change hibernate-timeout-ac 0 }
Hacer 'al cerrar la tapa: no hacer nada (LIDACTION 0)' {
  powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0
  powercfg /setactive SCHEME_CURRENT
}

Write-Host ''
Write-Host 'Listo. Ahora: wsl --shutdown, espera 8 segundos (wsl --list --running: nada corriendo) y vuelve a abrir Ubuntu.'
