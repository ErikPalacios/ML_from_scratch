# red.ps1 v1 - Dojo, Tu GPU en casa, estacion 8 (la casa). Dado: no se toca.
# La puerta de Windows para que la red de tu casa (y SOLO la red privada de tu casa) llegue al gateway y a las metricas que
# corren en WSL. Corre en PowerShell COMO ADMINISTRADOR (Inicio > PowerShell > clic derecho > Ejecutar como administrador):
#
#   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion leer     # no cambia nada: deja C:\dojo-casa\red.txt
#   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion abrir    # crea la regla Dojo-Casa (y en NAT, el reenvio)
#   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion cerrar   # la quita (y el reenvio): la casa queda sin red
#
# Que hace "abrir", segun el modo de red de WSL (el de tu .wslconfig, estacion 2):
#  - mirrored (Windows 11): WSL comparte la IP de Windows y el filtro es el firewall de Hyper-V (por omision: Block). Una regla
#    de Hyper-V para WSL: entrada, TCP, solo los puertos de la red (4000 y 9400), SOLO perfil Private y SOLO desde la subred
#    de tu casa (la de la tarjeta conectada, p. ej. 192.168.1.0/24; la regla de Hyper-V no acepta la palabra LocalSubnet).
#  - nat (Windows 10): WSL tiene otra IP detras de Windows. Windows reenvia 4000 y 9400 a la IP de WSL (netsh interface
#    portproxy, como reenvio.ps1 de la estacion 2) y una regla del firewall de Windows: entrada, TCP, perfil Private y
#    -RemoteAddress LocalSubnet. La IP de WSL cambia cada vez que WSL arranca: al-iniciar.ps1 rehace el reenvio en cada inicio.
# Nunca: el perfil Any (abriria tambien en la red de un cafe), todos los puertos, el 8000 del motor o el 5432 de Postgres.
# Nada de esto toca el router: desde internet no se llega (eso se revisa en el paso 4, en la pagina del router).
# ASCII a proposito: Windows PowerShell 5.1 lee mal los acentos de un .ps1 sin BOM.
param(
  [ValidateSet('leer', 'abrir', 'cerrar')][string]$Accion = 'leer',
  [string]$Distro = 'Ubuntu-24.04',
  [int[]]$Puertos = @(4000, 9400),
  [string]$Regla = 'Dojo-Casa',
  [string]$Subred = '',
  [string]$Salida = 'C:\dojo-casa\red.txt'
)
$ErrorActionPreference = 'Stop'
$WSL = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'          # el VMCreatorId de WSL en el firewall de Hyper-V (documentado)
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Write-Host 'X Abre PowerShell como administrador (clic derecho > Ejecutar como administrador).'; exit 1 }

# El modo de red de WSL: lo dice el .wslconfig (networkingMode=mirrored); sin esa linea, WSL usa NAT.
$wslconfig = Join-Path $env:USERPROFILE '.wslconfig'
$textoWsl = if (Test-Path $wslconfig) { Get-Content $wslconfig -Raw } else { '' }
$modo = if ($textoWsl -match '(?im)^\s*networkingMode\s*=\s*mirrored') { 'mirrored' } else { 'nat' }
$build = [Environment]::OSVersion.Version.Build
if ($modo -eq 'mirrored' -and $build -lt 22621) { Write-Host "X El .wslconfig dice mirrored pero Windows es build $build: mirrored pide Windows 11 22H2 (build 22621) o mas nuevo."; exit 1 }

# La tarjeta conectada: la de la ruta por omision (0.0.0.0/0) con la metrica mas baja. Su IP, su subred y su perfil.
$ruta = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | Sort-Object { $_.RouteMetric + $_.InterfaceMetric } | Select-Object -First 1
if (-not $ruta) { Write-Host 'X Windows no tiene salida a la red (ninguna ruta 0.0.0.0/0): conecta la laptop al Wi-Fi o al cable de tu casa.'; exit 1 }
$ipObj = Get-NetIPAddress -InterfaceIndex $ruta.InterfaceIndex -AddressFamily IPv4 | Where-Object { $_.PrefixOrigin -ne 'WellKnown' } | Select-Object -First 1
$perfil = Get-NetConnectionProfile -InterfaceIndex $ruta.InterfaceIndex
if (-not $Subred) {
  $b = $ipObj.IPAddress.Split('.') | ForEach-Object { [int]$_ }
  $n = ([uint64]$b[0] -shl 24) -bor ([uint64]$b[1] -shl 16) -bor ([uint64]$b[2] -shl 8) -bor [uint64]$b[3]
  $mascara = if ($ipObj.PrefixLength -eq 0) { [uint64]0 } else { ([uint64]4294967295 -shl (32 - $ipObj.PrefixLength)) -band [uint64]4294967295 }
  $r = $n -band $mascara
  $Subred = '{0}.{1}.{2}.{3}/{4}' -f (($r -shr 24) -band 255), (($r -shr 16) -band 255), (($r -shr 8) -band 255), ($r -band 255), $ipObj.PrefixLength
}

function Ip-De-Wsl {
  $ip = ((& wsl.exe -d $Distro -- hostname -I) -split ' ')[0].Trim()
  if (-not $ip) { throw "WSL ($Distro) no dio su IP: abre Ubuntu una vez y vuelve a correr esto." }
  return $ip
}

if ($Accion -eq 'abrir') {
  if ($perfil.NetworkCategory -ne 'Private') {
    Write-Host "X La red '$($perfil.InterfaceAlias)' esta en '$($perfil.NetworkCategory)', no en 'Private'. La regla solo abre en Private (a proposito)."
    Write-Host "  Si ES la red de tu casa: Set-NetConnectionProfile -InterfaceAlias '$($perfil.InterfaceAlias)' -NetworkCategory Private"
    Write-Host '  (o Configuracion > Red e Internet > tu red > Perfil de red: Privada). Despues vuelve a correr esto.'
    exit 1
  }
  if ($modo -eq 'mirrored') {
    Remove-NetFirewallHyperVRule -Name $Regla -ErrorAction SilentlyContinue
    New-NetFirewallHyperVRule -Name $Regla -DisplayName 'Dojo Casa (gateway y metricas)' -Direction Inbound -VMCreatorId $WSL `
      -Protocol TCP -LocalPorts $Puertos -Action Allow -Profiles Private -RemoteAddresses $Subred | Out-Null
    Write-Host "ok  regla de Hyper-V $Regla : entrada TCP $($Puertos -join ',') hacia WSL, solo perfil Private, solo desde $Subred"
  } else {
    $ipWsl = Ip-De-Wsl
    foreach ($p in $Puertos) {
      netsh interface portproxy delete v4tov4 listenport=$p listenaddress=0.0.0.0 2>$null | Out-Null
      netsh interface portproxy add v4tov4 listenport=$p listenaddress=0.0.0.0 connectport=$p connectaddress=$ipWsl | Out-Null
    }
    Remove-NetFirewallRule -Name $Regla -ErrorAction SilentlyContinue
    New-NetFirewallRule -Name $Regla -DisplayName 'Dojo Casa (gateway y metricas)' -Direction Inbound -Protocol TCP `
      -LocalPort $Puertos -Action Allow -Profile Private -RemoteAddress LocalSubnet | Out-Null
    Write-Host "ok  reenvio 0.0.0.0:$($Puertos -join ',') -> $ipWsl (WSL) y regla $Regla : entrada TCP, perfil Private, solo LocalSubnet"
  }
}
if ($Accion -eq 'cerrar') {
  Remove-NetFirewallHyperVRule -Name $Regla -ErrorAction SilentlyContinue
  Remove-NetFirewallRule -Name $Regla -ErrorAction SilentlyContinue
  foreach ($p in $Puertos) { netsh interface portproxy delete v4tov4 listenport=$p listenaddress=0.0.0.0 2>$null | Out-Null }
  Write-Host "ok  sin regla $Regla ni reenvios: la casa ya no se alcanza desde la red"
}

# ---------------------------------------------------------------- leer (siempre, al final): C:\dojo-casa\red.txt
$l = New-Object System.Collections.Generic.List[string]
$l.Add("# red | red.ps1 v1 | $(Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz') | $env:COMPUTERNAME") | Out-Null
$l.Add('') | Out-Null
$l.Add('### quien') | Out-Null
$l.Add("admin=$admin version=$([Environment]::OSVersion.Version) modo=$modo ip=$($ipObj.IPAddress) subred=$Subred accion=$Accion") | Out-Null
$l.Add('### perfil') | Out-Null
$perfil | Select-Object InterfaceAlias, @{n='NetworkCategory'; e={"$($_.NetworkCategory)"}} | ConvertTo-Csv -NoTypeInformation | ForEach-Object { $l.Add($_) | Out-Null }
$l.Add('### hyperv-ajuste') | Out-Null
try {
  Get-NetFirewallHyperVVMSetting -PolicyStore ActiveStore -Name $WSL |
    Select-Object @{n='DefaultInboundAction'; e={"$($_.DefaultInboundAction)"}}, @{n='AllowHostPolicyMerge'; e={"$($_.AllowHostPolicyMerge)"}} |
    ConvertTo-Csv -NoTypeInformation | ForEach-Object { $l.Add($_) | Out-Null }
} catch { $l.Add('"DefaultInboundAction","AllowHostPolicyMerge"') | Out-Null; $l.Add('"(sin firewall de Hyper-V: Windows 10)",""') | Out-Null }
$l.Add('### reglas') | Out-Null
$filas = @()
function Texto($v) { if ($null -eq $v -or "$v" -eq '') { 'Any' } else { (@($v) | ForEach-Object { "$_" }) -join ';' } }
try {
  foreach ($r in (Get-NetFirewallHyperVRule -VMCreatorId $WSL -ErrorAction SilentlyContinue)) {
    $filas += [pscustomobject]@{fuente='hyperv'; nombre=$r.Name; activa="$($r.Enabled)"; direccion="$($r.Direction)"; accion="$($r.Action)";
      protocolo="$($r.Protocol)"; puertos=(Texto $r.LocalPorts); perfiles=((Texto $r.Profiles) -replace ',\s*', ';'); remoto=(Texto $r.RemoteAddresses)}
  }
} catch { }
# Del firewall de Windows: la de esta estacion y las de SSH de la estacion 2 (las que tocan los puertos de la casa).
foreach ($r in (Get-NetFirewallRule -ErrorAction SilentlyContinue | Where-Object { $_.Name -like "$Regla*" -or $_.Name -like 'WSL-SSH*' })) {
  $pf = $r | Get-NetFirewallPortFilter
  $af = $r | Get-NetFirewallAddressFilter
  $filas += [pscustomobject]@{fuente='windows'; nombre=$r.Name; activa="$($r.Enabled)"; direccion="$($r.Direction)"; accion="$($r.Action)";
    protocolo="$($pf.Protocol)"; puertos=(Texto $pf.LocalPort); perfiles=((Texto $r.Profile) -replace ',\s*', ';'); remoto=(Texto $af.RemoteAddress)}
}
$l.Add('"fuente","nombre","activa","direccion","accion","protocolo","puertos","perfiles","remoto"') | Out-Null
foreach ($f in $filas) { ($f | ConvertTo-Csv -NoTypeInformation | Select-Object -Skip 1) | ForEach-Object { $l.Add($_) | Out-Null } }
$l.Add('### reenvios') | Out-Null
(netsh interface portproxy show v4tov4) | Where-Object { $_.Trim() -ne '' } | ForEach-Object { $l.Add($_.TrimEnd()) | Out-Null }
$l.Add('### wslconfig') | Out-Null
($textoWsl -split "`r?`n") | Where-Object { $_.Trim() -ne '' } | ForEach-Object { $l.Add($_) | Out-Null }
$l.Add('### fin') | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $Salida) | Out-Null
[System.IO.File]::WriteAllText($Salida, (($l -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
Write-Host "ok  $Salida (en tu Mac: bash mac/traer.sh red)"
Write-Host "    red '$($perfil.InterfaceAlias)' = $($perfil.NetworkCategory) | modo $modo | IP de Windows $($ipObj.IPAddress) | subred $Subred"
