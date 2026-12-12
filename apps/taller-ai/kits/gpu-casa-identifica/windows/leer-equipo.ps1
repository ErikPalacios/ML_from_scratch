<#
leer-equipo.ps1 - Dojo de TrueML - Tu GPU en casa - estacion 1
Lee la ficha de esta laptop SIN instalar ni cambiar nada, y la deja en equipo-crudo.txt (UTF-8) para llevarla a la Mac.

  powershell -ExecutionPolicy Bypass -File .\leer-equipo.ps1 -Voltios 19.5 -Amperes 10.3

  -Voltios y -Amperes: los de la etiqueta del cargador (la linea OUTPUT, por ejemplo 19.5V 10.3A).
  -SinActualizaciones: no busca actualizaciones pendientes (esa busqueda puede tardar unos minutos).
  -Salida: el archivo que escribe (equipo-crudo.txt por omision, en la carpeta donde lo corres).

Solo lee: nvidia-smi (viene con el driver de NVIDIA), CIM/WMI, el registro y el servicio de Windows Update.
"-ExecutionPolicy Bypass" vale solo para esta corrida: no cambia la politica de la maquina.
Este archivo va sin acentos a proposito: Windows PowerShell 5.1 lee un .ps1 sin BOM como ANSI, no como UTF-8.
#>
param(
  [double]$Voltios = 0,
  [double]$Amperes = 0,
  [string]$Salida = 'equipo-crudo.txt',
  [switch]$SinActualizaciones
)

$ErrorActionPreference = 'Continue'
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$lineas = New-Object System.Collections.Generic.List[string]
function Sec([string]$nombre) { $lineas.Add('### ' + $nombre) }
function L([string]$texto) { $lineas.Add($texto) }

L ('# equipo-crudo | leer-equipo.ps1 v1 | ' + (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz', $inv))

# --- La GPU: solo nvidia-smi sabe la VRAM real (AdapterRAM de Windows se queda en 4 GB) ---
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $smi) {
  foreach ($p in @("$env:SystemRoot\System32\nvidia-smi.exe", "$env:ProgramFiles\NVIDIA Corporation\NVSMI\nvidia-smi.exe")) {
    if (Test-Path $p) { $smi = Get-Command $p; break }
  }
}
Sec 'nvidia-smi-consulta'
if (-not $smi) {
  L '(no hay nvidia-smi: falta el driver de NVIDIA, o no esta en el PATH)'
} else {
  $campos = 'name,memory.total,compute_cap,driver_version,power.limit,power.max_limit'
  $out = @(& $smi.Source "--query-gpu=$campos" '--format=csv' 2>&1 | ForEach-Object { "$_" })
  $out | ForEach-Object { L $_ }
  if (($out -join "`n") -match 'not a valid field') {
    # un driver viejo no conoce compute_cap: la misma consulta sin ese campo
    Sec 'nvidia-smi-consulta-sin-cc'
    & $smi.Source '--query-gpu=name,memory.total,driver_version,power.limit,power.max_limit' '--format=csv' 2>&1 | ForEach-Object { L "$_" }
  }
  Sec 'nvidia-smi'
  & $smi.Source 2>&1 | ForEach-Object { L "$_" }
}

# --- Windows: el nombre sale del build; el ProductName del registro dice "Windows 10" aun en Windows 11 ---
Sec 'windows'
$os = Get-CimInstance Win32_OperatingSystem
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
L ('Caption: ' + $os.Caption)
L ('ProductName: ' + $cv.ProductName)
L ('DisplayVersion: ' + $cv.DisplayVersion)
L ('CurrentBuild: ' + $cv.CurrentBuild)
L ('UBR: ' + $cv.UBR)
L ('OSArchitecture: ' + $os.OSArchitecture)

Sec 'equipo'
$cs = Get-CimInstance Win32_ComputerSystem
L ('Manufacturer: ' + $cs.Manufacturer)
L ('Model: ' + $cs.Model)
L ('TotalPhysicalMemory: ' + $cs.TotalPhysicalMemory)

Sec 'cpu'
$cpu = @(Get-CimInstance Win32_Processor)[0]
L ('Name: ' + $cpu.Name.Trim())
L ('NumberOfCores: ' + $cpu.NumberOfCores)
L ('NumberOfLogicalProcessors: ' + $cpu.NumberOfLogicalProcessors)
L ('VirtualizationFirmwareEnabled: ' + $cpu.VirtualizationFirmwareEnabled)
L ('HypervisorPresent: ' + $cs.HypervisorPresent)

Sec 'disco'
$c = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
L ('DeviceID: ' + $c.DeviceID)
L ('Size: ' + $c.Size)
L ('FreeSpace: ' + $c.FreeSpace)

# --- Todas las tarjetas que ve Windows (en una laptop hibrida: la Intel y la NVIDIA) ---
Sec 'video'
Get-CimInstance Win32_VideoController | ForEach-Object {
  L ('Name: ' + $_.Name + ' | AdapterRAM: ' + $_.AdapterRAM + ' | DriverVersion: ' + $_.DriverVersion)
}

Sec 'bateria'
$bat = @(Get-CimInstance Win32_Battery)
if ($bat.Count -eq 0) { L '(sin bateria)' } else { $bat | ForEach-Object { L ('Name: ' + $_.Name + ' | EstimatedChargeRemaining: ' + $_.EstimatedChargeRemaining) } }

# --- El cargador: Windows no sabe sus watts; salen de su etiqueta ---
Sec 'cargador'
if ($Voltios -gt 0 -and $Amperes -gt 0) {
  L ('Voltios: ' + $Voltios.ToString($inv))
  L ('Amperes: ' + $Amperes.ToString($inv))
} else {
  L '(sin dato: vuelve a correr con -Voltios y -Amperes, de la etiqueta del cargador)'
}

# --- Actualizaciones pendientes, con el agente de Windows Update (sin instalar modulos) ---
Sec 'actualizaciones'
if ($SinActualizaciones) {
  L '(omitidas: -SinActualizaciones)'
} else {
  try {
    $buscador = (New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher()
    $r = $buscador.Search("IsInstalled=0 and IsHidden=0 and Type='Software'")
    L ('Pendientes: ' + $r.Updates.Count)
    foreach ($u in $r.Updates) { L ('- ' + $u.Title) }
  } catch {
    L ('(no se pudo buscar: ' + $_.Exception.Message + ')')
  }
}

Sec 'ultimas-instaladas'
Get-HotFix | Where-Object { $_.InstalledOn } | Sort-Object InstalledOn -Descending | Select-Object -First 5 | ForEach-Object {
  L ($_.HotFixID + ' | ' + $_.InstalledOn.ToString('yyyy-MM-dd', $inv))
}

# UTF-8 sin BOM, escrito por .NET: el ">" de Windows PowerShell 5.1 escribiria UTF-16
$ruta = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Salida)
[System.IO.File]::WriteAllLines($ruta, $lineas, (New-Object System.Text.UTF8Encoding($false)))
$lineas | ForEach-Object { Write-Output $_ }
Write-Output ''
Write-Output ('Listo: ' + $ruta + ' (' + $lineas.Count + ' lineas). Llevalo a la Mac, a entrada/equipo-crudo.txt del kit.')
