# reenvio.ps1 v1 - Dojo, Tu GPU en casa, estacion 2 (entorno). SOLO sin mirrored (Windows 10, red NAT).
# En NAT, WSL tiene su propia IP detras de Windows, y cambia cada vez que WSL arranca. Este script le pide a WSL su IP y
# hace que Windows reenvie su puerto al de WSL (netsh interface portproxy). Corre en PowerShell COMO ADMINISTRADOR, cada
# vez que WSL arranque:
#
#   powershell -ExecutionPolicy Bypass -File .\reenvio.ps1 -Puerto 2222
#
# ASCII a proposito (Windows PowerShell 5.1).
param(
  [int]$Puerto = 2222,
  [string]$Distro = 'Ubuntu-24.04'
)
$ErrorActionPreference = 'Stop'
$ip = ((wsl -d $Distro -- hostname -I) -split ' ')[0].Trim()
if (-not $ip) { Write-Host "X WSL ($Distro) no dio su IP: abre Ubuntu una vez y vuelve a correr esto."; exit 1 }
netsh interface portproxy delete v4tov4 listenport=$Puerto listenaddress=0.0.0.0 2>$null | Out-Null
netsh interface portproxy add v4tov4 listenport=$Puerto listenaddress=0.0.0.0 connectport=$Puerto connectaddress=$ip
Write-Host "ok  0.0.0.0:$Puerto de Windows -> $($ip):$Puerto de WSL"
netsh interface portproxy show v4tov4
