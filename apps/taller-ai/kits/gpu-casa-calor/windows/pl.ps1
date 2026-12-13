# Estacion 7 de "Tu GPU en casa": el limite de potencia de la GPU, y el intento de cambiarlo con nvidia-smi -pl.
# Corre en Windows PowerShell COMO ADMINISTRADOR (clic derecho > Ejecutar como administrador), en la laptop:
#   powershell -ExecutionPolicy Bypass -File \\wsl.localhost\Ubuntu-24.04\home\<tu-usuario>\dojo\calor\windows\pl.ps1
# Deja C:\dojo-calor\pl.txt (UTF-8 sin BOM). Desde tu Mac: scp laptop-dojo:/mnt/c/dojo-calor/pl.txt entrada/pl.txt
#
# Que hace, en orden (tarda segundos y no deja nada cambiado):
#  1. Lee la potencia (nvidia-smi -q -d POWER) y las temperaturas de freno (nvidia-smi -q -d TEMPERATURE).
#  2. Intenta bajar el limite 5 W (nvidia-smi -pl <el de ahora - 5>). Guarda TODO lo que diga, con su error (2>&1): en una
#     laptop lo esperado es que no se deje.
#  3. Vuelve a leer power.limit: "All done." no quiere decir que cambio. La prueba es el numero. Si SI cambio, lo regresa
#     en ese momento al de antes (nvidia-smi -pl <el de antes>): el script no deja nada cambiado.
#  4. Lo mismo desde WSL (como root): NVIDIA no deja cambiar estados de la GPU desde WSL.
#  5. El plan de energia de Windows (powercfg /getactivescheme). El "modo de energia" de Configuracion no tiene comando
#     documentado para leerse: anotalo tu en la hoja de corrida.
# Escrito en ASCII a proposito: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM.
param([string]$Distro = "Ubuntu-24.04", [string]$Salida = "C:\dojo-calor\pl.txt")

$ErrorActionPreference = "Continue"
$smi = "nvidia-smi.exe"
$lineas = New-Object System.Collections.Generic.List[string]
function Agrega([string]$t) { $lineas.Add($t) | Out-Null }
function Corre([string]$nombre, [scriptblock]$b) {
    Agrega "### $nombre"
    try { $out = & $b 2>&1 | ForEach-Object { "$_" } } catch { $out = @("[error] $($_.Exception.Message)") }
    foreach ($l in $out) { if ($l.Trim() -ne "") { Agrega $l.TrimEnd() } }
}

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
$fecha = Get-Date -Format "yyyy-MM-ddTHH:mm:sszzz"
Agrega "# pl | pl.ps1 v1 | $fecha | $env:COMPUTERNAME"
Agrega ""
Agrega "### quien"
Agrega "admin=$admin"

Corre "power" { & $smi -q -d POWER }
Corre "temperatura" { & $smi -q -d TEMPERATURE }
Corre "limites-antes" { & $smi --query-gpu=name,power.limit,enforced.power.limit,power.default_limit,power.min_limit,power.max_limit --format=csv }

# El limite de ahora, en watts enteros; se pide 5 W menos (si se dejara, se regresa al final).
$ahora = (& $smi --query-gpu=power.limit --format=csv,noheader,nounits) | Select-Object -First 1
$w = 0
$num = 0.0
if ([double]::TryParse(("$ahora").Trim(), [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$num)) { $w = [math]::Round($num) }
$pide = $w - 5
Agrega "### pl-pedido"
Agrega "antes=$w pedido=$pide"
if ($w -gt 5) {
    Corre "pl-windows" { & $smi -pl $pide }
    Corre "pl-wsl" { & wsl.exe -d $Distro -u root -- /usr/lib/wsl/lib/nvidia-smi -pl $pide }
} else {
    Agrega "### pl-windows"
    Agrega "[no se intento: power.limit no es un numero ($ahora)]"
    Agrega "### pl-wsl"
    Agrega "[no se intento]"
}
Corre "limites-despues" { & $smi --query-gpu=name,power.limit,enforced.power.limit,power.default_limit,power.min_limit,power.max_limit --format=csv }
$despues = (& $smi --query-gpu=power.limit --format=csv,noheader,nounits) | Select-Object -First 1
$num2 = 0.0
if ($w -gt 5 -and [double]::TryParse(("$despues").Trim(), [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$num2) -and [math]::Round($num2) -ne $w) {
    Corre "restaurar" { & $smi -pl $w }
}
Corre "energia" { & powercfg.exe /getactivescheme }
Agrega "### fin"

New-Item -ItemType Directory -Force -Path (Split-Path $Salida) | Out-Null
[System.IO.File]::WriteAllLines($Salida, $lineas, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Listo: $Salida ($($lineas.Count) lineas). Admin: $admin"
if (-not $admin) { Write-Host "OJO: no corriste como administrador; -pl siempre dira que no. Vuelve a correrlo como administrador." }
