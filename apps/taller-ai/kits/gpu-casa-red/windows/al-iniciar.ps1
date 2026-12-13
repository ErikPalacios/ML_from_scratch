# al-iniciar.ps1 v1 - Dojo, Tu GPU en casa, estacion 8 (la casa). Dado: no se toca.
# Lo corre la tarea programada Dojo-Casa-Arranque (la instala arranque.ps1) cada vez que tu usuario inicia sesion en Windows
# (con Autologon, sola, despues de que la laptop prende). No lo corras tu: para probarlo, arranque.ps1 -Accion probar.
#
#  1. Arranca Ubuntu (WSL) con laptop/al-arrancar.sh: anota los tiempos del arranque, levanta la casa (docker compose up -d)
#     y se queda vivo para que WSL no apague Ubuntu. Usa C:\Program Files\WSL\wsl.exe (el de la Store, el que Microsoft
#     dice que hay que llamar directo), sin ventana.
#  2. Solo en red NAT (Windows 10): espera la IP de WSL (cambia en cada arranque) y rehace el reenvio de los puertos de la
#     casa (netsh interface portproxy). Por eso la tarea corre "con los privilegios mas altos".
#  3. Bloquea la pantalla (LockWorkStation, la funcion de Windows): la sesion quedo iniciada sola, pero nadie que pase por
#     ahi la puede usar sin tu contrasena.
#  4. Se queda esperando a WSL: mientras la tarea siga "En ejecucion", Ubuntu sigue vivo.
# Lo que pasa queda en C:\dojo-casa\al-iniciar.log. ASCII a proposito (Windows PowerShell 5.1).
param(
  [string]$Distro = 'Ubuntu-24.04',
  [int[]]$Puertos = @(2222, 4000, 9400),
  [switch]$SinBloquear
)
$ErrorActionPreference = 'Continue'
$log = 'C:\dojo-casa\al-iniciar.log'
function Anota([string]$t) { Add-Content -Path $log -Value "$(Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz') $t" -Encoding ASCII }
Anota "inicio usuario=$env:USERNAME"

$exe = 'C:\Program Files\WSL\wsl.exe'
if (-not (Test-Path $exe)) { $exe = 'wsl.exe'; Anota 'aviso: no esta C:\Program Files\WSL\wsl.exe; uso wsl.exe (WSL viejo, sin la Store)' }
$wsl = Start-Process -FilePath $exe -ArgumentList @('-d', $Distro, '--cd', '~', '--exec', 'bash', 'dojo/casa/laptop/al-arrancar.sh', 'tarea') `
  -WindowStyle Hidden -PassThru
Anota "wsl arrancado pid=$($wsl.Id)"

$wslconfig = Join-Path $env:USERPROFILE '.wslconfig'
$mirrored = (Test-Path $wslconfig) -and ((Get-Content $wslconfig -Raw) -match '(?im)^\s*networkingMode\s*=\s*mirrored')
if (-not $mirrored) {
  $ip = ''
  for ($i = 0; $i -lt 60 -and -not $ip; $i++) {
    Start-Sleep -Seconds 2
    $ip = ((& $exe -d $Distro -- hostname -I 2>$null) -split ' ')[0]
    if ($ip) { $ip = $ip.Trim() }
  }
  if ($ip) {
    foreach ($p in $Puertos) {
      netsh interface portproxy delete v4tov4 listenport=$p listenaddress=0.0.0.0 2>$null | Out-Null
      netsh interface portproxy add v4tov4 listenport=$p listenaddress=0.0.0.0 connectport=$p connectaddress=$ip | Out-Null
    }
    Anota "nat: reenvio $($Puertos -join ',') -> $ip"
  } else { Anota 'falla: WSL no dio su IP en 2 minutos; sin reenvio' }
}

if (-not $SinBloquear) {
  Add-Type -Namespace Dojo -Name Pantalla -MemberDefinition '[DllImport("user32.dll")] public static extern bool LockWorkStation();'
  $ok = [Dojo.Pantalla]::LockWorkStation()
  Anota "pantalla bloqueada=$ok"
}
Wait-Process -Id $wsl.Id
Anota "wsl termino (codigo $($wsl.ExitCode)): Ubuntu ya no tiene quien lo mantenga vivo"
