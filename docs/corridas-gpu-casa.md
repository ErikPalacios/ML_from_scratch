# Corridas de «Tu GPU en casa»: la hoja completa del dueño

Escrita el 2026-12-12 por la revisión final de la rama A (fase «revisión A» de `docs/plan-dojo-gpu-casa-y-borde.md`). Es el guion para el día en que prendas la laptop HP: **todo lo que corre en ella, en orden**, desde identificarla hasta cerrar IA Privada 7 y 8. Junta las ocho «Hoja de corrida para el dueño» del plan (fases A1 a A8), con las rutas de la Mac unificadas (abajo), y la corrida de IA Privada 7 y 8 tal como están escritas sus páginas.

Ninguna salida de la laptop está medida todavía: las 8 páginas de la rama muestran «Salida pendiente» en cada comando que corre en ella. Lo que esta hoja dice que «deberías ver» sale de una cuenta, de la documentación o de una MUESTRA del kit, y así se dice en cada caso.

## Supuestos que estas corridas confirman o cambian

Son los del encargo sin el dueño (plan, «Supuestos de equipo») y los que fue dejando cada estación. Entre paréntesis, la estación que lo confirma; el detalle está en la sección de cada una.

**El equipo** (los confirma A1; si alguno no se cumple, cambia lo que dice la columna «si no»):

| Supuesto | Si no se cumple |
|---|---|
| GPU RTX 2060 Mobile de 6,144 MiB, no Max-Q, compute capability 7.5 | Otra fila de la tabla de la sección 4 del plan; cambian los batches de A3/A4, los modelos de A5 y la carga de A6. Con 4 GB, A6 va directo a llama.cpp. |
| Windows 11 22H2 o más nuevo (build ≥ 22621): hay modo `mirrored` | A2 usa NAT y `reenvio.ps1` (el paso 6 de A2), y A8 rehace el reenvío al arrancar. |
| Driver viejo (< 580) | Si ya es ≥ 580, A2 se salta el paso del driver. |
| 16 GB de RAM (WSL toma ≈ 8) y ≥ 60 GB libres en C: (las estaciones 2 a 8 bajan ≈ 60 GB; IA Privada 8 suma ≈ 35 más) | A2 ajusta `.wslconfig` o hay que liberar disco antes de A3. |
| Virtualización prendida en el firmware | Se prende en el BIOS antes de A2. |
| Sin batería y un cargador de ≈ 200 W (19.5 V × 10.3 A, de una guía de servicio copiada por terceros) | Nada se rompe: en A7 compara a mano el `power.draw` más alto del registro con los watts de tu etiqueta (ninguna estación lo hace sola). |

**Scripts que nunca han corrido fuera de la Mac** (si uno truena, se arregla el script y el zip antes de seguir): `leer-equipo.ps1` (A1); `preparar-windows.ps1`, `reenvio.ps1`, `sshd.sh`, `instalar.sh`, `revisar-entorno.sh`, `carga.sh`, `probar-ssh.sh` contra un sshd real (A2); `medir.sh` y `medir.py` con CUDA (A3); `entrenar.sh` (A4); `motor.sh`, `bench.sh`, `correr.sh` (A5); `motor.sh` v2 y `carga.sh` (A6); `registrador.sh`, `motor.sh` v3, `calor.sh`, `pl.ps1` (A7); `casa.sh`, `red.ps1`, `arranque.ps1`, `al-iniciar.ps1`, `al-arrancar.sh`, `metricas.py` (A8).

**Windows y WSL**:
- `powercfg … 0` deja «nunca» en AC (A2).
- `instanceIdleTimeout=-1` mantiene viva la distro con nadie conectado (A2); `vmIdleTimeout=-1` solo lo respalda un mantenedor de WSL en GitHub (A8).
- La regla de Hyper-V deja entrar al 2222 (A2), y `New-NetFirewallHyperVRule -Profiles Private -RemoteAddresses <subred>` acepta esos parámetros y `Get-NetFirewallHyperVRule` devuelve `Profiles`, `Protocol`, `LocalPorts` y `RemoteAddresses` (A8).
- En mirrored, lo que Docker publica en WSL se alcanza desde la red de la casa por la IP de Windows (A8).
- La cadena de arranque: Autologon, la tarea `Dojo-Casa-Arranque` al iniciar sesión, `C:\Program Files\WSL\wsl.exe`, `LockWorkStation` y el evento 6008 (A8). La opción del BIOS para prender al volver la luz: se supone que **no** existe en tu HP (nivel «con-boton»).

**La GPU y el software**:
- La imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` corre con el driver ≥ 580 en Turing y trae torchvision (A3, A4).
- Lo que ocupa Windows en la GPU (300 MiB) y el contexto de CUDA (400 MiB) (A3; también pesan en A5, A6 e IA Privada 7).
- Los batches 48 (FP32) y 96 (FP16), la aceleración de FP16 y que 5 épocas basten (A4).
- vLLM 0.35.0 en WSL reporta ≈ 10,318 tokens de KV con `UTIL=0.90`, elige `TRITON_ATTN` y AWQ por Marlin; el 4B en FP16 da OOM en vez de tomar memoria del sistema (A5, A6).
- llama.cpp `server-cuda12-v1.1.1` compila su PTX de Turing con el driver 621 y reserva el mismo KV que en Metal (A5, A6).
- `llama-bench` (Llama 2 7B Q4_0) da un tg128 entre el de la GTX 1660 Ti Mobile (46.5) y el de la RTX 2060 SUPER (60.0) (A5).
- Quién gana con carga, vLLM o llama.cpp, y si `TPOT_P95_MS=150` (un supuesto) tumba algún nivel (A6).
- `nvidia-smi.exe` acepta los 10 campos del registrador; `nvidia-smi -pl` sale «not supported»; las temperaturas de freno de tu tarjeta contra `TEMP_MAX_C=85`; qué configuración queda estable (A7).
- Lo que suma la red al TTFT (≤ 300 ms) y el tiempo de vuelta después de un corte (≤ 5 min) (A8).
- **Todos los tiempos** de esta hoja, salvo los de la Mac.

**IA Privada 7 y 8** (los cierres, al final): vLLM 0.34.0 por `pip` en Ubuntu 24.04; el KV real contra 10,318 tokens; si hay *preemptions* con su carga; que el motor de la variante de GPU quede sano en los 300 s del instalador; y la lista completa de la sección «Cierre de IA Privada».

## Cómo se usa esta hoja

**Las máquinas.** Cada paso dice dónde va:
- **PowerShell** = Windows PowerShell normal, en la laptop (Inicio → escribe «PowerShell» → Enter).
- **PowerShell admin** = clic derecho en PowerShell → «Ejecutar como administrador».
- **Ubuntu** = la terminal «Ubuntu 24.04» en la laptop (solo en A2, antes de que exista el SSH; después todo entra desde la Mac con `ssh laptop-dojo`).
- **Mac** = Terminal de tu Mac. Desde A2 en adelante, la Mac le manda los comandos a la laptop por SSH.
- **A mano** = algo que haces tú con la laptop o el router, y pegas en tus palabras.

**Las carpetas** (una sola convención para todas las estaciones; cambia lo que decían las hojas de A1 a A3, que usaban la carpeta del zip o `/ruta/a/…`):
- En la **Mac**, cada estación vive en `~/dojo-aN/` (`~/dojo-a1` … `~/dojo-a8`): el kit **más el `pipeline/` de la solución**, copiados del repositorio. El kit trae el esqueleto en `mundo/esqueleto/`; para correr la hoja se usa el pipeline ya resuelto.
- La ficha de la laptop queda en **`~/dojo-a1/equipo.json`**, y cada estación la copia a su `entrada/equipo.json`.
- En la **laptop** (dentro de WSL), cada estación vive en `~/dojo/<algo>/`: `~/dojo/wsl/` (A2), `~/dojo/vram`, `~/dojo/entrenar`, `~/dojo/cuantizar`, `~/dojo/servir`, `~/dojo/calor` y `~/dojo/casa`; en Windows, `C:\dojo-calor` y `C:\dojo-casa`.
- El alias de SSH es **`laptop-dojo`** (lo deja A2 en `~/.ssh/config`) y la distro es **`Ubuntu-24.04`**.

La preparación de cada estación copia así (los `/.` copian el contenido de la carpeta, y así no se anida si `~/dojo-aN` ya existía):
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-aN/pipeline
cp -R apps/taller-ai/kits/gpu-casa-<id>/. ~/dojo-aN/
cp -R apps/taller-ai/kits/gpu-casa-<id>-solucion/pipeline/. ~/dojo-aN/pipeline/
```

**Los puertos** (ninguno cambia de uso entre estaciones): 2222 el SSH de WSL · 8000 el motor, solo dentro de la laptop · 8300 el túnel de A2 y de IA Privada 7 · 8500 el túnel de A5 y A6 · 8700 el de A7 · 8800 el de A8 · 4000 el gateway de la casa (A8) · 9400 las métricas de la casa · 9980 el Prometheus de A8 en la Mac · 9972 el Prometheus de IA Privada 7 en la Mac · 8501 y 8601 los ensayos de la Mac.

**Qué pegarle a Claude y dónde termina.** En cada estación, pega cada salida tal cual, con su encabezado `### nombre`, en **un archivo de texto por estación** (`laptop.log`). Al final de la estación, abre una sesión nueva de Claude Code en el repo y dile «corre la estación AN de Tu GPU en casa con esto», con ese `laptop.log` y los archivos que pide el último paso. Esa sesión:
1. guarda `laptop.log` en `apps/taller-ai/kits/gpu-casa-<id>-solucion/corridas/laptop.log`;
2. corre `python3 contenido.py <carpeta de probar.sh>`: cada sección `### nombre` del log llena la `salida` del comando de la página que lleva ese nombre (en `contenido.py`, la llamada `laptop("nombre", …)`; la tabla de cada estación dice en qué línea), y la página deja de decir «Salida pendiente»;
3. cambia en la página los textos que dependían de un supuesto, y publica.

**Orden y tiempo.** Identificación → A1 → A2 → … → A8 → los cierres de IA Privada 7 y 8. Con la laptop son ≈ 9 h de reloj sin los cierres (casi todo, esperar descargas y las corridas de calor) y ≈ 3 a 4.5 h más con ellos. Repartido así, cada día cabe en una tarde:

| Día | Qué | Con la laptop |
|---|---|---|
| 1 | Identificación, A1 y A2 | ≈ 2 h 30 min (más Windows Update) |
| 2 | A3, A4 y A5 | ≈ 2 h 30 min, más las descargas (≈ 20 GB) |
| 3 | A6 y A7 | ≈ 2 h 30 min |
| 4 | A8 | ≈ 1 h 15 min |
| 5 | IA Privada 7 | ≈ 1 h 15 min, más ≈ 25 min de preparar en la Mac |
| 6 | IA Privada 8 | ≈ 1 h 30 min a 2 h 30 min, más ≈ 35 min de preparar en la Mac |

El orden del plan (sección 6) ponía los cierres de IA Privada después de A6. Aquí van al final, como pidió la revisión; si prefieres hacerlos antes de A7, te ahorras bajar la casa de A8 (la sección «Antes de empezar» del cierre).


## 0. Identificación (lo que quedó de la fase 0) · ≈ 30 a 90 min, casi todo Windows Update

La fase 0 no pudo ver la laptop. Antes de la estación 1, deja la laptop lista y al día. Nada de esto se pega en un `laptop.log`, salvo lo que dice el punto 4.

1. **A mano** · minutos. La laptop **no tiene batería**: conéctala a un contacto que no se apague, sobre una mesa dura y con las rejillas libres. Si tienes un regulador o un no-break, úsalo.
2. **A mano** · un minuto. Toma una foto de la etiqueta del cargador: la línea **OUTPUT** (por ejemplo «19.5V ⎓ 10.3A»). La pide A1, paso 8.
3. **PowerShell** · de 20 a 60 min, con reinicios. Como lleva mucho tiempo apagada, ponla al día primero: Configuración → Windows Update → Buscar actualizaciones → instala todo y reinicia hasta que diga «Estás al día». Si ofrece pasar a una versión nueva de Windows 11 (por ejemplo 24H2 o 25H2), acéptala ahora: después ya no conviene reiniciar a media estación.
4. **PowerShell** · segundos. Para tu `laptop.log` de la estación 1, bajo un encabezado `### w0 winver`:
   ```powershell
   Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object DisplayVersion, CurrentBuild, UBR
   ```
   (`winver` abre una ventana con lo mismo; este comando se puede pegar. `contenido.py` no lee esta sección: es para la sesión de correr.)
5. **A mano**, en el BIOS · solo si la estación 1 dice que la virtualización está apagada (`VirtualizationFirmwareEnabled False` y `HypervisorPresent False`): reinicia, aprieta F10 al prender (HP), busca «Virtualization Technology» y ponla en «Enabled». No cambies nada más.


## A1 · ¿Qué GPU tengo y cuánto me cabe? · ≈ 20 min con la laptop

Página: <https://dojo.trueml.app/gpu-casa/identifica/>. Kit: `apps/taller-ai/kits/gpu-casa-identifica/`; solución: `apps/taller-ai/kits/gpu-casa-identifica-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-identifica-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-identifica.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### w1 consulta` | `contenido.py:396` |
| `### w1 nvidia-smi` | `contenido.py:398` |
| `### w1 windows` | `contenido.py:399` |
| `### w1 equipo` | `contenido.py:401` |
| `### w1 disco video bateria` | `contenido.py:403` |
| `### w2 politica` | `contenido.py:425` |
| `### w7 descarga` | `contenido.py:514` |
| `### w7 script` | `contenido.py:516` |
| `### w7 cabecera` | `contenido.py:518` |
| `### m7 entrada` | `contenido.py:521` |
| `### m7 ficha` | `contenido.py:522` |


Todo en la **laptop**, en **Windows PowerShell** (Inicio → escribe «PowerShell» → Enter; **sin** «Ejecutar como administrador»). Nada se instala ni se cambia. Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`) y mándalo junto con `equipo-crudo.txt`.

1. **`### w7 descarga`** (≈ 1 min): baja y descomprime el kit.
   ```powershell
   cd $HOME\Downloads
   Invoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-identifica.zip -OutFile gpu-casa-identifica.zip -UseBasicParsing
   Expand-Archive gpu-casa-identifica.zip -DestinationPath .
   cd gpu-casa-identifica\windows
   ```
   (El zip trae su carpeta `gpu-casa-identifica` adentro: por eso se descomprime en `.`.) Pega lo que imprima (normalmente nada) y la salida de `pwd`.
2. **`### w1 consulta`** (segundos):
   ```powershell
   nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version,power.limit,power.max_limit --format=csv
   ```
   Si dice `Field "compute_cap" is not a valid field to query.`, pega eso y también la misma línea sin `compute_cap,`.
3. **`### w1 nvidia-smi`** (segundos): `nvidia-smi`
4. **`### w1 windows`** (segundos):
   ```powershell
   Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture
   Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR
   ```
5. **`### w1 equipo`** (segundos):
   ```powershell
   Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory, HypervisorPresent
   Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, VirtualizationFirmwareEnabled
   ```
6. **`### w1 disco video bateria`** (segundos):
   ```powershell
   Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'" | Select-Object Size, FreeSpace
   Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion
   Get-CimInstance Win32_Battery
   ```
7. **`### w2 politica`** (segundos): `Get-ExecutionPolicy -List`
8. **La etiqueta del cargador**: la línea OUTPUT (por ejemplo «19.5V ⎓ 10.3A»). Una foto sirve.
9. **`### w7 script`** (1 a 5 min; casi todo es la búsqueda de actualizaciones):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\leer-equipo.ps1 -Voltios 19.5 -Amperes 10.3
   ```
   Con los números de **tu** etiqueta. Si en 10 min no termina, Ctrl+C y repite con `-SinActualizaciones` al final (y dilo). Pega toda la salida.
10. **`### w7 cabecera`** (segundos): `Get-Content .\equipo-crudo.txt -TotalCount 12`
11. **Manda a la sesión** `laptop.log` y `equipo-crudo.txt` (está en la carpeta `windows`), por USB o correo. Copia `equipo-crudo.txt` también a la carpeta Descargas de tu Mac.
12. **`### m7 entrada`** y **`### m7 ficha`** · **Mac** · ≈ 3 min. La ficha queda en `~/dojo-a1/equipo.json`, que es de donde la toman todas las estaciones que siguen.
    ```bash
    cd ~/Documents/ML_from_scratch && git pull
    mkdir -p ~/dojo-a1/pipeline
    cp -R apps/taller-ai/kits/gpu-casa-identifica/. ~/dojo-a1/
    cp -R apps/taller-ai/kits/gpu-casa-identifica-solucion/pipeline/. ~/dojo-a1/pipeline/
    cp apps/taller-ai/kits/gpu-casa-identifica-solucion/equipo.schema.json ~/dojo-a1/
    cd ~/dojo-a1
    python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
    cp ~/Downloads/equipo-crudo.txt entrada/equipo-crudo.txt
    python verificar.py entrada                                                # ### m7 entrada
    python pipeline/ficha.py && python pipeline/predecir.py && python verificar.py   # ### m7 ficha
    ```
    - Lo que deberías ver: `entrada` en verde (la captura es de tu laptop, no una muestra) y, en `m7 ficha`, «✓ equipo.json escrito y válido contra equipo.schema.json» y 8/8. Si `entrada` falla, para aquí: el script de Windows es lo único de esta estación que nunca corrió en Windows, y la sesión lo arregla primero.

Lo que hace la sesión de correr con eso (en la Mac, ≈ 30 min): guarda los dos archivos en `kits/gpu-casa-identifica-solucion/corridas/`; copia la captura al `entrada/` de una carpeta de `probar.sh` y corre `python verificar.py entrada` (**`### m7 entrada`**) y `python pipeline/ficha.py && python pipeline/predecir.py && python verificar.py` (**`### m7 ficha`**) en la Mac, y los agrega a `laptop.log`; corre `python3 contenido.py <carpeta>`; si un supuesto no se cumplió, ajusta los textos (abajo); `check.mjs`, merge y push.

**Supuestos que la corrida confirma o cambia** (y dónde se toca si cambian):
- La tarjeta: «RTX 2060» de 6,144 MiB, no Max-Q, compute capability 7.5 → si es otra de la tabla, cambian el mapa, el precálculo de presupuesto y el repaso de la página (y las estaciones 3 a 6 de esta rama usan otra fila); si no está en la tabla, se agrega una fila a `catalogo.json` (y se actualiza `CATALOGO_SHA` en `verificar.py`).
- El driver es viejo (< 580) → si ya está al día, la estación 2 se salta su actualización.
- Windows 11 con build ≥ 22621 (mirrored) → si es Windows 10, la estación 2 usa el reenvío de puerto.
- 16 GB de RAM y ≥ 40 GB libres en C: → si no, la estación 2 libera disco o ajusta `.wslconfig`.
- Sin batería y un cargador de ≈ 200 W → la estación 7 compara con lo que pide bajo carga.
- La virtualización prendida en el firmware (o `HypervisorPresent` True) → si no, se prende en el BIOS antes de la estación 2.
- `leer-equipo.ps1` corre en Windows PowerShell 5.1 sin errores y su captura pasa `verificar.py entrada` sin tocarla → si truena, se arregla el script (y el zip) antes que nada: es lo único de esta estación que nunca corrió en Windows.


## A2 · WSL2, Docker y la GPU dentro del contenedor · ≈ 1 h 30 min con la laptop, casi todo esperando descargas

Página: <https://dojo.trueml.app/gpu-casa/entorno/>. Kit: `apps/taller-ai/kits/gpu-casa-entorno/`; solución: `apps/taller-ai/kits/gpu-casa-entorno-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-entorno-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-entorno.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### w4 driver` | `contenido.py:454` |
| `### w4 wsl` | `contenido.py:456` |
| `### w4 preparar` | `contenido.py:460` |
| `### w4 reenvio` | `contenido.py:462` |
| `### u4 sshd` | `contenido.py:464` |
| `### m4 ssh` | `contenido.py:467` |
| `### m5 copiar` | `contenido.py:484` |
| `### m5 instalar` | `contenido.py:486` |
| `### m5 gpu` | `contenido.py:488` |
| `### m6 revisar` | `contenido.py:504` |
| `### m7 probar-ssh` | `contenido.py:527` |
| `### m8 carga` | `contenido.py:546` |
| `### m9 verificar` | `contenido.py:567` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Al final, manda ese archivo y las tres capturas. Cada paso dice **dónde** va:

- **PowerShell** = Windows PowerShell normal.
- **PowerShell admin** = clic derecho → «Ejecutar como administrador».
- **Ubuntu** = la terminal de «Ubuntu 24.04» en la laptop.
- **Mac** = Terminal de tu Mac, en `~/dojo-a2` (se arma abajo).

Antes de empezar, en la **Mac** (≈ 1 min): arma `~/dojo-a2` con tu ficha y saca la receta de tu laptop.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-a2/pipeline
cp -R apps/taller-ai/kits/gpu-casa-entorno/. ~/dojo-a2/
cp -R apps/taller-ai/kits/gpu-casa-entorno-solucion/pipeline/. ~/dojo-a2/pipeline/
cd ~/dojo-a2 && cp ~/dojo-a1/equipo.json entrada/equipo.json
python3 pipeline/receta.py && open receta/RECETA.md
```
Los parámetros de abajo son los del laboratorio (red mirrored, sin `memory`); si tu Windows es 10 o la receta dice otra cosa, **manda la receta**: dice `-Red nat` y agrega el paso 6. Todos los pasos «Mac» de esta estación van en `~/dojo-a2`.

1. **`### w4 driver`** · **PowerShell** · ≈ 15 a 20 min.
   - Baja el driver: <https://www.nvidia.com/en-us/drivers/> → GeForce → RTX 20 Series (Notebooks) → RTX 2060 → Windows 11 → Game Ready (el 621.47 o más nuevo).
   - Instálalo: «Personalizada» → «Realizar una instalación limpia». Reinicia.
   - Después corre esto y pega la salida:
     ```powershell
     nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
     ```
   - Si el driver ya era ≥ 580, sáltate la instalación y pega solo esa línea.
2. **`### w4 wsl`** · **PowerShell admin** · ≈ 10 a 20 min, más un reinicio.
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
   - Si pide reiniciar, reinicia. Abre «Ubuntu 24.04» desde Inicio y crea tu usuario y contraseña de Linux. Anótalos: el usuario va en `~/.ssh/config`.
   - Luego, en PowerShell admin:
     ```powershell
     wsl --update
     wsl --version
     wsl -l -v
     cd $HOME\Downloads
     Invoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-entorno.zip -OutFile gpu-casa-entorno.zip -UseBasicParsing
     Expand-Archive gpu-casa-entorno.zip -DestinationPath .
     ```
   - Pega la salida de `wsl --version` y de `wsl -l -v`.
3. **La llave** · **Mac** · segundos.
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/laptop-dojo -C "mac a laptop-dojo"
   ```
   - Pasa `~/.ssh/laptop-dojo.pub` (solo la `.pub`) a la carpeta Descargas de la laptop, por USB o correo.
   - No se pega nada en `laptop.log`.
4. **`### w4 preparar`** · **PowerShell admin** · ≈ 1 min.
   ```powershell
   cd $HOME\Downloads\gpu-casa-entorno\windows
   powershell -ExecutionPolicy Bypass -File .\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0 -SoloMostrar
   powershell -ExecutionPolicy Bypass -File .\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0
   wsl --shutdown
   Start-Sleep 8; wsl --list --running
   Get-Content $HOME\.wslconfig
   powercfg /q SCHEME_CURRENT SUB_SLEEP STANDBYIDLE
   ```
   - Pega todo.
   - Primero corre con `-SoloMostrar`, que enseña lo que haría sin cambiar nada; después, sin él.
   - La última línea confirma que «0» quedó en AC: es el supuesto de que 0 = nunca.
5. **`### u4 sshd`** · **Ubuntu** · ≈ 1 a 2 min. Pide tu contraseña de Linux.
   ```bash
   bash /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/gpu-casa-entorno/wsl/sshd.sh /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/laptop-dojo.pub
   wslinfo --networking-mode
   ```
   - Pega todo, incluida la IP.
   - Para saber tu usuario de Windows: `ls /mnt/c/Users`.
6. **`### w4 reenvio`** · **PowerShell admin** · solo con red NAT (Windows 10).
   ```powershell
   cd $HOME\Downloads\gpu-casa-entorno\windows
   powershell -ExecutionPolicy Bypass -File .\reenvio.ps1 -Puerto 2222
   ```
7. **`### m4 ssh`** · **Mac** · segundos.
   - Agrega a `~/.ssh/config` el bloque `Host laptop-dojo` de la receta (paso «ssh-config»), con la IP del paso 5 y tu usuario de Linux. Luego:
     ```bash
     ssh laptop-dojo 'uname -r && grep PRETTY /etc/os-release'
     ```
   - La primera vez pregunta por la huella: «yes».
   - Pega la salida. Si falla, pega también `ssh -v laptop-dojo true 2>&1 | tail -20`.
8. **`### m5 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo'
   scp -r wsl laptop-dojo:~/dojo/
   ```
9. **`### m5 instalar`** · **Mac** · ≈ 3 a 8 min. Pide tu contraseña de Linux.
   ```bash
   ssh -t laptop-dojo 'bash ~/dojo/wsl/instalar.sh'
   ```
   - Pega todo, sobre todo el final: la tabla de `nvidia-smi` desde el contenedor.
10. **`### m5 gpu`** · **Mac** · ≈ 30 s.
    ```bash
    ssh laptop-dojo 'docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version --format=csv,noheader'
    ```
11. **`### m6 revisar`** · **Mac** · ≈ 30 s.
    ```bash
    mkdir -p entrada/anteriores && mv entrada/entorno-crudo.txt entrada/mac-ssh.txt entrada/calor-crudo.txt entrada/anteriores/
    ssh -t laptop-dojo 'bash ~/dojo/wsl/revisar-entorno.sh'
    scp laptop-dojo:~/dojo/entorno-crudo.txt entrada/
    ```
12. **`### m7 probar-ssh`** · **Mac** · ≈ 3 min.
    ```bash
    bash mac/probar-ssh.sh laptop-dojo
    ```
    - No abras ninguna terminal de Ubuntu durante los 2 minutos de espera.
13. **`### m8 carga`** · **Mac** · ≈ 7 min, más la primera descarga de la imagen (≈ 122 MB).
    ```bash
    ssh laptop-dojo 'bash ~/dojo/wsl/carga.sh 5 5'
    scp laptop-dojo:~/dojo/calor-crudo.txt entrada/
    ```
    - Pon la laptop conectada, sobre una mesa dura y con las rejillas libres. Anota la temperatura del cuarto.
14. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, `entrada/entorno-crudo.txt`, `entrada/mac-ssh.txt` y `entrada/calor-crudo.txt`.

**Lo que hace la sesión de correr con eso** (en la Mac, ≈ 30 min):
1. Guarda todo en `kits/gpu-casa-entorno-solucion/corridas/`.
2. Copia las capturas al `entrada/` de una carpeta de `probar.sh`.
3. Corre `python3 pipeline/receta.py && python3 pipeline/revisar.py && python3 pipeline/calor.py && python3 verificar.py` y lo agrega como **`### m9 verificar`**.
4. Corre `python3 contenido.py <carpeta>`.
5. Ajusta los textos con supuestos: el mapa, los precálculos «carga» y «caida», los tiempos de `CLAUDE.md` y el repaso.
6. `check.mjs`, merge y push.

**Supuestos que la corrida confirma o cambia** (y dónde se toca si cambian):
- `preparar-windows.ps1`, `reenvio.ps1`, `sshd.sh`, `instalar.sh`, `revisar-entorno.sh` y `carga.sh` corren sin errores en una laptop real. Nunca corrieron fuera de la Mac. Si truenan, se arregla el script y el zip antes que nada.
- `powercfg … 0` deja «nunca» en AC, y las líneas «Current AC Power Setting Index» que lee `c_energia` salen como en las muestras (en español, sin acentos) → si no, se ajusta `c_energia` y las muestras.
- La regla de Hyper-V deja entrar al 2222 con mirrored → si no, se prueba `Set-NetFirewallHyperVVMSetting -DefaultInboundAction Allow` o NAT.
- `instanceIdleTimeout=-1` mantiene viva la distro (la sección «despues» de `mac-ssh.txt` con el uptime ≈ +120 s) → si no, se revisa `wsl --version`, porque `[general]` pide un WSL reciente, y se decide entre una tarea programada y otra cosa.
- El campo `clocks_event_reasons.*` existe en el nvidia-smi del driver 621 y en el de WSL, y la tabla de WSL dice `[N/A]` en `utilization.gpu` → si cambia, se ajustan `carga.sh` y `calor.py`.
- nbody tarda ≈ 30 s por corrida y da ≈ 2,400 GFLOP/s en la RTX 2060 → si no, cambian el precálculo «carga» y quizá `CUERPOS`.
- El driver se instala con el instalador de NVIDIA («Instalación limpia»): si el sitio ahora manda a la NVIDIA App, se actualiza el texto del paso «driver» de la receta.
- La ruta de Windows 10 (NAT y `reenvio.ps1`) queda sin probar si la laptop es Windows 11.


## A3 · El presupuesto de VRAM · ≈ 15 min con la laptop, más la descarga de la imagen

Página: <https://dojo.trueml.app/gpu-casa/vram/>. Kit: `apps/taller-ai/kits/gpu-casa-vram/`; solución: `apps/taller-ai/kits/gpu-casa-vram-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-vram-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-vram.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### m4 copiar` | `contenido.py:452` |
| `### m4 medir` | `contenido.py:454` |
| `### m4 traer` | `contenido.py:456` |
| `### m5 comparar` | `contenido.py:478` |
| `### m6 oom` | `contenido.py:498` |
| `### m7 verificar` | `contenido.py:513` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Al final, manda ese archivo y la captura. Todo va en la **Mac**, en `~/dojo-a3`, con el venv activo (la laptop recibe los comandos por SSH). Pide la estación 2 hecha: `ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU.

0. **Preparar** · **Mac** · ≈ 3 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   mkdir -p ~/dojo-a3/pipeline
   cp -R apps/taller-ai/kits/gpu-casa-vram/. ~/dojo-a3/
   cp -R apps/taller-ai/kits/gpu-casa-vram-solucion/pipeline/. ~/dojo-a3/pipeline/
   cd ~/dojo-a3
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp ~/dojo-a1/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   ```
   - En Windows, cierra lo que use la GPU: juegos, videos o pestañas con video en el navegador. Deja la laptop conectada.
1. **`### m4 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/vram'
   scp -r laptop caso.env laptop-dojo:~/dojo/vram/
   ```
2. **`### m4 medir`** · **Mac** · la primera vez baja ≈ 3.3 GB (de 5 a 30 min); después ≈ 2 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/vram/laptop/medir.sh'
   ```
   - Pega todo lo que imprime (la captura completa, de `# medicion-cruda` a `### fin`).
   - Si truena antes de medir, pega también `ssh laptop-dojo 'docker run --rm --gpus all pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_capability())"'`.
3. **`### m4 traer`** · **Mac** · segundos.
   ```bash
   mkdir -p entrada/anteriores && mv entrada/medicion-cruda.txt entrada/anteriores/medicion-cruda-muestra.txt
   scp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/
   grep -n "^### " entrada/medicion-cruda.txt
   ```
4. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json` y `entrada/medicion-cruda.txt`.

**Lo que hace la sesión de correr con eso** (en la Mac, ≈ 30 min):
1. Guarda todo en `kits/gpu-casa-vram-solucion/corridas/`.
2. Corre `VENV=… bash probar.sh <carpeta>`, copia la ficha y la captura a `<carpeta>/entrada/` y corre ahí `python pipeline/presupuesto.py && python pipeline/comparar.py` (**`### m5 comparar`**), `python pipeline/oom.py` (**`### m6 oom`**) y `python verificar.py` (**`### m7 verificar`**), y los agrega a `laptop.log`.
3. `python3 contenido.py <carpeta>`.
4. Ajusta los textos con supuestos (ver `corridas/LEEME.md`): la nota de «m4 medir», el precálculo «contexto», el «ojo» del paso 5, los tiempos de `CLAUDE.md` y el repaso.
5. `check.mjs`, merge y push.

**Supuestos que la corrida confirma o cambia** (y dónde se toca si cambian):
- La imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` corre con el driver de Windows de la estación 2 (rama ≥ 580) en una RTX 2060 (Turing, cc 7.5): `versiones` dice `cuda=13.2` y `cc=7.5` → si PyTorch dice que la GPU no está soportada o el driver es viejo, se cambia `IMAGEN` en `medir.sh` (otra variante de CUDA) y la prueba de `scripts`.
- `nvidia-smi.exe` responde desde WSL (`### windows` con una línea de la GPU) → si no, se ajusta `SMI_WIN` en `medir.sh`.
- Lo que usa Windows (supuesto 300 MiB) y el contexto de CUDA (400 MiB) → no se cambian en `caso.env`: salen en `comparacion.md`. Si el contexto pasa de ≈ 600 MiB, se revisa el texto del precálculo «contexto».
- La cuenta cae dentro de 20 % del pico medido en todas las filas → si no, se busca el bloque que falta (por ejemplo, el espacio de trabajo de cuDNN) antes de tocar el margen.
- El OOM llega en la escalera, cerca de 53 → si llega mucho antes (40 o menos), lo de fuera de PyTorch es más grande de lo supuesto: se mira `fuera de PyTorch` en `comparacion.md`.
- El mensaje del OOM en WSL trae o no la línea de NVML («this process has … in use») → `oom.py` funciona sin ella; si viene, se dice en el paso 6.
- La medición de «usado» con `torch.cuda.mem_get_info` coincide con `nvidia-smi` de WSL → si no, se anota y se explica en el paso 5.
- `medir.sh` tarda ≈ 2 min → si no, se cambian los tiempos de `CLAUDE.md`, el README y la nota del paso 4.


## A4 · Entrenar en tu GPU · ≈ 35 min con la laptop, más las descargas

Página: <https://dojo.trueml.app/gpu-casa/entrenar/>. Kit: `apps/taller-ai/kits/gpu-casa-entrenar/`; solución: `apps/taller-ai/kits/gpu-casa-entrenar-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-entrenar-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-entrenar.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### m9 copiar` | `contenido.py:559` |
| `### m9 bajar` | `contenido.py:561` |
| `### m9 escalera` | `contenido.py:563` |
| `### m9 fp32` | `contenido.py:565` |
| `### m9 fp16` | `contenido.py:567` |
| `### m9 acum` | `contenido.py:569` |
| `### m10 traer` | `contenido.py:585` |
| `### m10 comparar` | `contenido.py:587` |
| `### m10 exportar` | `contenido.py:588` |
| `### m10 verificar` | `contenido.py:589` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Todo va en la **Mac**; la laptop recibe los comandos por SSH. Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y, si se puede, la 3 (la imagen de PyTorch ya bajada). Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 3 min (más ≈ 124 MB de fotos). No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   mkdir -p ~/dojo-a4/pipeline
   cp -R apps/taller-ai/kits/gpu-casa-entrenar/. ~/dojo-a4/
   cp -R apps/taller-ai/kits/gpu-casa-entrenar-solucion/pipeline/. ~/dojo-a4/pipeline/
   cd ~/dojo-a4
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   cp ~/dojo-a1/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   bash datos/bajar.sh
   python pipeline/datos.py
   python pipeline/entrenar.py escalera --dispositivo mps --batches 8,16,32 --salida corridas/mac/escalera.txt
   python pipeline/entrenar.py entrenar --dispositivo mps --precision fp32 --batch 16 --subconjunto 16 --epocas 2 --salida corridas/mac
   python verificar.py mundo scripts datos mac
   ```
   - Lo que deberías ver al final: 4/4 en verde. Si `entrada` falla después, es que tu ficha es de otra tarjeta que las muestras: es lo esperado hasta traer tus capturas (paso 9).
   - En Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop conectada: no tiene batería.
1. **`### m9 imagen`** · **Mac** · segundos (o la descarga de ≈ 3.3 GB si no hiciste la estación 3).
   ```bash
   ssh laptop-dojo 'docker run --rm --gpus all pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime python -c "import torch, torchvision, PIL; print(torch.__version__, torchvision.__version__, PIL.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0), torch.cuda.is_bf16_supported(), torch.cuda.is_bf16_supported(including_emulation=False))"'
   ```
   - Lo que deberías ver (no medido): `2.15.0 0.29.2 … True NVIDIA GeForce RTX 2060 (7, 5) True False` (probablemente con sufijo, `2.15.0+cu132 0.29.2+cu132`: no se comprobó). Si no hay torchvision, para aquí y manda esto: `entrenar.sh` lo necesita.
2. **`### m9 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/entrenar'
   tar -czf - caso.env mundo pipeline laptop datos/bajar.sh | ssh laptop-dojo 'tar -xzf - -C ~/dojo/entrenar'
   ssh laptop-dojo 'ls ~/dojo/entrenar ~/dojo/entrenar/pipeline'
   ```
3. **`### m9 bajar`** · **Mac** · ≈ 1 min (≈ 124 MB en la laptop). Pide `curl` y `python3` en Ubuntu (vienen en la imagen de WSL).
   ```bash
   ssh laptop-dojo 'bash ~/dojo/entrenar/datos/bajar.sh'
   ```
4. **`### m9 escalera`** · **Mac** · ≈ 3 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh escalera'
   ```
   - Pega todo (la captura completa, de `# escalera` a `### fin`).
   - Lo que deberías ver (la cuenta de A3, no medido): FP32 hasta ≈ 48–53 y FP16 hasta ≈ 96–103, cada una con su `-oom`. **Si FP32 no llega a 48 o FP16 a 96**: cambia `BATCH_FP32`, `BATCH_FP16` (y si hace falta `BATCH_ACUM`) en `~/dojo-a4/caso.env` al último batch de su sección que dejó ≥ 512 MiB libres, y vuelve a copiar con `scp caso.env laptop-dojo:~/dojo/entrenar/`. Anótalo en `laptop.log`.
5. **`### m9 fp32`** · **Mac** · ≈ 5 min (la primera corrida baja 97.8 MB de pesos de ImageNet a `~/dojo/entrenar/cache/`).
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp32'
   ```
6. **`### m9 fp16`** · **Mac** · ≈ 4 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp16'
   ```
   - Lo que deberías ver: en la época 1, algunos pasos `saltados` y la `escala` bajando desde 65,536. Muchos saltados en todas las épocas, o `no_finitas` > 0, es un problema: pégalo igual.
7. **`### m9 acum`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh acum'
   ```
   - Si alguna de las 4 truena con «bus error» o habla de shared memory, pega también `ssh laptop-dojo 'cat ~/dojo/entrenar/corridas/laptop-fp16/errores.log | tail -30'` (con el modo que tronó).
8. **`### m10 traer`** · **Mac** · ≈ 1 min.
   ```bash
   mkdir -p entrada/anteriores && mv entrada/escalera-cruda.txt entrada/entrenamiento-*.txt entrada/anteriores/
   scp 'laptop-dojo:~/dojo/entrenar/*.txt' entrada/
   mkdir -p corridas && scp -r laptop-dojo:~/dojo/entrenar/corridas/laptop-fp16 laptop-dojo:~/dojo/entrenar/corridas/laptop-fp32 corridas/
   grep -c "^### fin" entrada/*.txt
   ```
9. **`### m10 comparar`**, **`### m10 exportar`** y **`### m10 verificar`** · **Mac** · ≈ 15 s.
   ```bash
   python pipeline/comparar.py
   python pipeline/exportar.py          # si comparacion.md recomienda FP32: --pesos corridas/laptop-fp32/pesos.pt
   python verificar.py
   ```
   - Lo que deberías ver: 11/11, y `listo` diciendo «tu laptop» y que `modelo/` salió de la corrida de la laptop.
10. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, las 4 capturas de `entrada/`, `comparacion.md` y `modelo/export.json`. Los pesos y `modelo/model.onnx` se quedan en `~/dojo-a4/` (son para la Jetson; no van a git).

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-entrenar-solucion/corridas/`, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`), y revisar que sigan siendo ciertos los supuestos de arriba: los batches, la aceleración de FP16, los pasos saltados, la exactitud, los tiempos de la laptop en `CLAUDE.md`, el README y la página, y que la imagen trae torchvision.


## A5 · El LLM que sí cabe · ≈ 1 h con la laptop la primera vez, casi todo descargas

Página: <https://dojo.trueml.app/gpu-casa/cuantizar/>. Kit: `apps/taller-ai/kits/gpu-casa-cuantizar/`; solución: `apps/taller-ai/kits/gpu-casa-cuantizar-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-cuantizar-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-cuantizar.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### m6 copiar` | `contenido.py:475` |
| `### m6 bajar` | `contenido.py:477` |
| `### m6 awq-vllm` | `contenido.py:479` |
| `### m6 q4-llama` | `contenido.py:481` |
| `### m6 fp16-17b-vllm` | `contenido.py:483` |
| `### m6 fp16-4b-vllm` | `contenido.py:485` |
| `### m6 bench` | `contenido.py:487` |
| `### m7 traer` | `contenido.py:504` |
| `### m7 tabla` | `contenido.py:506` |
| `### m7 verificar` | `contenido.py:507` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Todo va en la **Mac**; la laptop recibe los comandos por SSH. Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y ≈ 30 GB libres en WSL. Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 5 min (más ≈ 2.5 GB del GGUF). No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   mkdir -p ~/dojo-a5/pipeline
   cp -R apps/taller-ai/kits/gpu-casa-cuantizar/. ~/dojo-a5/
   cp -R apps/taller-ai/kits/gpu-casa-cuantizar-solucion/pipeline/. ~/dojo-a5/pipeline/
   cd ~/dojo-a5
   brew install llama.cpp
   cp ~/dojo-a1/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   bash laptop/bajar.sh q4
   python3 pipeline/cabe.py
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts cabe cliente examen mac
   ```
   - Lo que deberías ver al final: 6/6 en verde. `entrada` falla con tu ficha real («es de otra laptop»): es lo esperado, las capturas de `entrada/` son MUESTRAS de otra tarjeta hasta el paso 3.
   - En Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop conectada: no tiene batería.
1. **`### m6 copiar`** · **Mac** · segundos.
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/cuantizar'
   tar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/cuantizar'
   ssh laptop-dojo 'ls ~/dojo/cuantizar ~/dojo/cuantizar/laptop'
   ```
2. **`### m6 bajar`** · **Mac** · ≈ 3 min (≈ 2.5 GB en la laptop). Pide `curl` y `python3` en Ubuntu.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh q4'
   ```
3. **`### m6 awq-vllm`** · **Mac** · ≈ 25 min la primera vez (la imagen de vLLM, ≈ 10 GB, y el modelo, 2.7 GB); ≈ 6 después.
   ```bash
   caffeinate -i bash mac/correr.sh awq-vllm
   ```
   - Pega todo lo que imprime (incluye la captura del motor y las líneas del cliente).
   - Lo que deberías ver (la cuenta, no medido): `estado=listo`; «Available KV cache memory» ≈ 1.4 GiB y «GPU KV cache size» ≈ 10,318 tokens; `TRITON_ATTN` y `Marlin`. **Si no arranca**, pega también `cat entrada/awq-vllm/captura.txt` y `python3 pipeline/captura.py`, y sigue con los demás.
4. **`### m6 q4-llama`** · **Mac** · ≈ 8 min la primera vez (la imagen, ≈ 2.5 GB, y la compilación del PTX); ≈ 3 después.
   ```bash
   caffeinate -i bash mac/correr.sh q4-llama
   ```
   - Lo que deberías ver: «CUDA0 model buffer size» ≈ 2,376 MiB, «KV buffer size = 576.00 MiB», `offloaded 37/37 layers`, `flash_attn = enabled`.
5. **`### m6 fp16-17b-vllm`** · **Mac** · ≈ 8 min (el modelo, 4.1 GB).
   ```bash
   caffeinate -i bash mac/correr.sh fp16-17b-vllm
   ```
   - Lo que deberías ver: «GPU KV cache size» ≈ 1,081 tokens y, en la velocidad, el prompt largo rechazado con «maximum context length is 1024 tokens». Si no arranca por KV, pega la captura: el contexto que sí cabe sale en el error.
6. **`### m6 fp16-4b-vllm`** · **Mac** · ≈ 3 min. No baja los 8 GB del modelo (pesos al azar).
   ```bash
   caffeinate -i bash mac/correr.sh fp16-4b-vllm
   ```
   - Lo que deberías ver: `estado=no-arranco` y un «CUDA out of memory» en la sección `error`. **Si en lugar de eso arranca** (WSL a veces presta memoria del sistema a la GPU), pégalo igual: es un hallazgo.
7. **`### m6 bench`** · **Mac** · ≈ 10 min la primera vez (3.8 GB de Llama 2 y la imagen «full», ≈ 3.5 GB); el bench, ≈ 5 min.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh llama2 && bash ~/dojo/cuantizar/laptop/bench.sh'
   ```
   - Lo que deberías ver: `Device 0: NVIDIA GeForce RTX 2060, compute capability 7.5` y 4 filas. Si la cuenta del ancho de banda manda, tg128 entre la GTX 1660 Ti Mobile (46.5) y la RTX 2060 SUPER (60.0).
8. **`### m7 traer`** · **Mac** · segundos.
   ```bash
   mkdir -p entrada/anteriores && mv entrada/bench.txt entrada/anteriores/bench-muestra.txt
   scp laptop-dojo:~/dojo/cuantizar/capturas/bench.txt entrada/bench.txt
   python3 pipeline/captura.py | tail -5
   ```
9. **`### m7 tabla`** y **`### m7 verificar`** · **Mac** · ≈ 5 s.
   ```bash
   python3 pipeline/cabe.py && python3 pipeline/tabla.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 10/10, y `listo` diciendo «tu laptop» con la configuración que se queda.
10. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, las 4 carpetas de `entrada/` (`captura.txt`, `velocidad.json`, `examen.json`), `entrada/bench.txt`, `prediccion.md` y `tabla.md`. Los modelos se quedan en la laptop y en `~/dojo-a5/modelos/`.

**Supuestos que confirma la corrida**:
- vLLM 0.35 en WSL2 arranca con la KV cache extensible (memoria virtual de CUDA); si no, con `UTIL=0.90` puede no alcanzar la memoria libre (el error «Free memory on device…»).
- La memoria usada de `nvidia-smi.exe` incluye lo de los contenedores de WSL (así se calcula lo que tomó cada motor).
- `--load-format dummy` no baja los pesos (solo `config.json`), y el 4B en FP16 da OOM en vez de caer a la memoria del sistema.
- El driver 621.47 compila el PTX de Turing de llama.cpp (la primera vez tarda unos minutos).
- Las líneas `TRITON_ATTN` y `MarlinLinearKernel` aparecen con `VLLM_LOGGING_LEVEL=DEBUG`.
- Los tiempos de la laptop de `CLAUDE.md`, el README y la página, y los 10,318 / 1,081 tokens de KV.

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-cuantizar-solucion/corridas/`, copiar las capturas reales a `corridas/` como referencia, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`) y revisar los supuestos de arriba y los de `caso.env`.


## A6 · Servirlo bajo carga · ≈ 45 min con la laptop si la estación 5 ya dejó las imágenes y los modelos

Página: <https://dojo.trueml.app/gpu-casa/servir/>. Kit: `apps/taller-ai/kits/gpu-casa-servir/`; solución: `apps/taller-ai/kits/gpu-casa-servir-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-servir-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-servir.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### m5 copiar` | `contenido.py:461` |
| `### m5 vllm-omision` | `contenido.py:463` |
| `### m5 vllm-2` | `contenido.py:465` |
| `### m5 vllm-8` | `contenido.py:467` |
| `### m5 llama-2` | `contenido.py:469` |
| `### m5 llama-8` | `contenido.py:471` |
| `### m6 informe` | `contenido.py:490` |
| `### m6 verificar` | `contenido.py:491` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Todo va en la **Mac**; la laptop recibe los comandos por SSH. Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y, de preferencia, la 5: su imagen de vLLM (≈ 10 GB) y su GGUF se reusan. El modelo AWQ sí se vuelve a bajar (≈ 2.7 GB), porque cada estación tiene su propia cache de Hugging Face (`~/dojo/servir/cache/hf`). Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 5 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   mkdir -p ~/dojo-a6/pipeline
   cp -R apps/taller-ai/kits/gpu-casa-servir/. ~/dojo-a6/
   cp -R apps/taller-ai/kits/gpu-casa-servir-solucion/pipeline/. ~/dojo-a6/pipeline/
   cd ~/dojo-a6
   cp ~/dojo-a1/equipo.json entrada/equipo.json   # la ficha real de la estación 1
   mkdir -p modelos && cp ~/dojo-a5/modelos/Qwen3-4B-Q4_K_M.gguf modelos/ 2>/dev/null || bash laptop/bajar.sh q4
   python3 pipeline/cupo.py
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts cupo carga informe criterio mac
   ```
   - Lo que deberías ver al final: 7/7 en verde. Si `entrada` falla con tu ficha real es lo esperado: las capturas de `entrada/` son MUESTRAS hasta el paso 6.
   - Antes del paso 1: en Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop conectada: no tiene batería.
1. **`### m5 copiar`** · **Mac** · segundos (o ≈ 3 min si tiene que bajar el GGUF en la laptop).
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/servir/modelos'
   tar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/servir'
   ssh laptop-dojo 'cp ~/dojo/cuantizar/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/servir/modelos/ 2>/dev/null || bash ~/dojo/servir/laptop/bajar.sh q4'
   ssh laptop-dojo 'ls ~/dojo/servir ~/dojo/servir/laptop ~/dojo/servir/modelos'
   ```
2. **`### m5 vllm-omision`** · **Mac** · ≈ 3 min (más ≈ 3 min de bajar el AWQ la primera vez).
   ```bash
   caffeinate -i bash mac/carga.sh vllm-omision
   ```
   - Lo que deberías ver (la cuenta de `cupo.py`, no medido): `estado=no-arranco` y, en `error`, «To serve at least one request with the model's max seq len (40960), (5.62 GiB KV cache is needed, which is larger than the available KV cache memory (≈ 2 GiB) … the estimated maximum model length is ≈ 14,687». Pega todo lo que imprime.
3. **`### m5 vllm-2`** · **Mac** · ≈ 8 min.
   ```bash
   caffeinate -i bash mac/carga.sh vllm-2
   ```
   - Lo que deberías ver: «GPU KV cache size: ≈ 10,318 tokens, Maximum concurrency for 4,096 tokens per request: ≈ 2.52x» y las 4 líneas de la escalera (1, 2, 4, 8 a la vez) sin errores; con 4 y 8, TTFT de varios segundos (la fila). **Si no arranca**, pega también `cat entrada/vllm-2/captura.txt` y `python3 mundo/captura.py`, y sigue con los demás.
4. **`### m5 vllm-8`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i bash mac/carga.sh vllm-8
   ```
   - Lo que deberías ver: el mismo KV que vllm-2 y la escalera sin errores. Después, `python3 -c "import json; [print(n['personas'], n['metricas']) for n in json.load(open('entrada/vllm-8/carga.json'))['niveles']]"`: `preemptions` debería quedar en 0 (la cuenta: 8 preguntas piden ≈ 27 % del KV). Pégalo debajo.
5. **`### m5 llama-2`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i bash mac/carga.sh llama-2
   ```
   - Lo que deberías ver: «n_slots = 2, n_ctx_slot = 4096, kv_unified = 'false'», «KV buffer size = 1152.00 MiB», `offloaded 37/37 layers` y la escalera sin errores.
6. **`### m5 llama-8`** · **Mac** · ≈ 6 min.
   ```bash
   caffeinate -i bash mac/carga.sh llama-8
   ```
   - Lo que deberías ver: «n_slots = 8, n_ctx_slot = 2048», «KV buffer size = 2304.00 MiB» y la escalera sin errores ni fila hasta 8.
7. **`### m6 informe`** y **`### m6 verificar`** · **Mac** · ≈ 5 s.
   ```bash
   python3 pipeline/cupo.py && python3 pipeline/informe.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 9/9, `informe.md` sin «MUESTRA» en la primera línea, y `listo` diciendo «tu laptop» con el motor de la estación 8. **El criterio no se mueve** al ver los números.
8. **Manda a la sesión**: `laptop.log`, `entrada/equipo.json`, las 5 carpetas de `entrada/` (`captura.txt` y `carga.json`), `cupo.md` e `informe.md`. Los modelos se quedan en la laptop.

**Supuestos que confirma la corrida**:
- vLLM reporta ≈ 10,318 tokens de KV con `UTIL=0.90` en la laptop (la cuenta, con 1.5 GiB de programa y 300 MiB de Windows), y vllm-omision no arranca por KV.
- llama.cpp v1.1.1 en CUDA reserva lo mismo que en Metal (1,152 y 2,304 MiB de KV) y cabe con 8 slots.
- vllm-8 no tiene preemptions con estas preguntas.
- vllm-2 y llama-2 no pasan el criterio con 4 (la fila); vllm-8 y llama-8 sí con 8. Quién gana y por cuánto (las muestras dicen llama-8).
- Si `TPOT_P95_MS=150` (el supuesto) resulta ser lo que tumba algún nivel, el informe lo dice (`cumple()` da la razón) y el dueño decide si el supuesto se queda, **antes** de volver a medir.
- Los tiempos de la laptop de `CLAUDE.md`, el README y la página.

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-servir-solucion/corridas/`, copiar las capturas y cargas reales a `corridas/` como referencia, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`, llenar las 4 cifras pendientes del recuadro de IA Privada 3) y revisar los supuestos de arriba y los de `caso.env`.


## A7 · Calor y throttling · ≈ 1 h 45 min con la laptop: 3 corridas de ≈ 27 min más preparar y enfriar

Página: <https://dojo.trueml.app/gpu-casa/calor/>. Kit: `apps/taller-ai/kits/gpu-casa-calor/`; solución: `apps/taller-ai/kits/gpu-casa-calor-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-calor-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-calor.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### m7 copiar` | `contenido.py:494` |
| `### w7 pl` | `contenido.py:496` |
| `### m7 pl` | `contenido.py:498` |
| `### m7 base` | `contenido.py:500` |
| `### m7 ventilada` | `contenido.py:502` |
| `### m7 ajustada` | `contenido.py:504` |
| `### m7 estable` | `contenido.py:523` |
| `### m7 verificar` | `contenido.py:524` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). Casi todo va en la **Mac**; la laptop recibe los comandos por SSH. Un solo paso va en **Windows** (PowerShell como administrador). Pide la estación 2 hecha (`ssh laptop-dojo` entra y `docker run --gpus all` ve la GPU) y la 6 (su `informe.json`, la imagen del motor que eligió y el GGUF). Se usa el pipeline de la **solución**: el del kit es el esqueleto.

0. **Preparar** · **Mac** · ≈ 5 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   mkdir -p ~/dojo-a7/pipeline
   cp -R apps/taller-ai/kits/gpu-casa-calor/. ~/dojo-a7/
   cp -R apps/taller-ai/kits/gpu-casa-calor-solucion/pipeline/. ~/dojo-a7/pipeline/
   cd ~/dojo-a7
   cp ~/dojo-a6/informe.json entrada/informe-a6.json     # la decisión real de la estación 6
   mkdir -p modelos && cp ~/dojo-a6/modelos/Qwen3-4B-Q4_K_M.gguf modelos/ 2>/dev/null || bash laptop/bajar.sh q4
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts curva grafica estable criterio mac
   ```
   - Lo que deberías ver al final: 7/7 en verde. `entrada` puede fallar con tu `informe-a6.json` real si la estación 6 eligió otro motor que `llama-8`: los registros de `entrada/` son MUESTRAS hasta el paso 4.
   - Antes del paso 1: en Windows, cierra lo que use la GPU (juegos, videos, pestañas con video). Deja la laptop **conectada** (no tiene batería) y **en la mesa**, como la usas siempre. Anota la temperatura del cuarto si tienes un termómetro (si no, «sin termómetro»). Anota también el modo de energía de Windows (Configuración → Sistema → Energía): no lo cambies en estas corridas.
1. **`### m7 copiar`** · **Mac** · segundos (o ≈ 3 min si tiene que bajar el GGUF en la laptop).
   ```bash
   ssh laptop-dojo 'mkdir -p ~/dojo/calor/modelos'
   tar -czf - caso.env laptop windows | ssh laptop-dojo 'tar -xzf - -C ~/dojo/calor'
   ssh laptop-dojo 'cp ~/dojo/servir/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/calor/modelos/ 2>/dev/null || bash ~/dojo/calor/laptop/bajar.sh q4'
   ssh laptop-dojo 'ls ~/dojo/calor ~/dojo/calor/laptop ~/dojo/calor/modelos'
   ```
   - Lo que deberías ver: `caso.env`, `laptop` (`bajar.sh`, `motor.sh`, `registrador.sh`), `windows` y `modelos/Qwen3-4B-Q4_K_M.gguf`.
2. **`### w7 pl`** · **Windows de la laptop, PowerShell como administrador** (clic derecho → Ejecutar como administrador) · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File \\wsl.localhost\Ubuntu-24.04\home\<tu-usuario>\dojo\calor\windows\pl.ps1
   ```
   - Cambia `<tu-usuario>` por tu usuario de Ubuntu (`ssh laptop-dojo whoami`). Lo que deberías ver: «Listo: C:\dojo-calor\pl.txt (N lineas). Admin: True». Si dice `Admin: False`, ciérralo y ábrelo como administrador.
3. **`### m7 pl`** · **Mac** · segundos.
   ```bash
   scp laptop-dojo:/mnt/c/dojo-calor/pl.txt entrada/pl.txt
   awk '/^### /{s=($2 ~ /^(quien|pl-pedido|pl-windows|pl-wsl|limites-despues|temperatura)$/)} s' entrada/pl.txt
   ```
   - Lo que deberías ver (reportado en el foro de NVIDIA para laptops, no documentado por NVIDIA): en `pl-windows`, «Changing power management limit is not supported for GPU: …», «Treating as warning and moving on.», «All done.»; en `pl-wsl`, un error (inferencia de la guía de CUDA en WSL: los estados modificables no se soportan); en `limites-despues`, el **mismo** `power.limit` que en `pl-pedido` (`antes=`). Si `power.limit` SÍ cambió, debe aparecer `### restaurar` (el script lo regresó): avísalo. Y tus temperaturas: GPU Shutdown / Slowdown / Max Operating Temp.
4. **`### m7 base`** · **Mac** · ≈ 27 min (30 s de reposo, el motor arrancando, 20 min de carga, 5 de enfriar).
   ```bash
   caffeinate -i bash mac/calor.sh base "en la mesa, <temperatura del cuarto> °C, modo <el que tengas>"
   ```
   - Lo que deberías ver (lo imprime el script): `== 1)` a `== 7)`, una línea por minuto con «0 con error», «→ …/carga.json: N/N bien …» y «✓ entrada/base/: captura.txt carga.json registro.txt». La temperatura y el reloj son lo que se mide: no hay cifra esperada.
   - Si se va la luz: al volver, `ssh laptop-dojo 'bash ~/dojo/calor/laptop/registrador.sh parar'`, pega lo que diga en `### m7 base` y repite la corrida.
5. **`### m7 ventilada`** · **Mac** · ≈ 27 min. Antes: levanta la parte de atrás de la laptop 2 a 3 cm (dos libros) o ponla en una base con ventilador, y espera a que la GPU baje a la temperatura con la que empezó base (≈ 5 a 10 min; `ssh laptop-dojo 'cd /mnt/c && nvidia-smi.exe --query-gpu=temperature.gpu --format=csv,noheader'`).
   ```bash
   caffeinate -i bash mac/calor.sh ventilada "levantada 3 cm, <temperatura del cuarto> °C, modo <el mismo>"
   ```
6. **`### m7 ajustada`** · **Mac** · ≈ 27 min. Igual de levantada; espera a que se enfríe otra vez.
   ```bash
   caffeinate -i bash mac/calor.sh ajustada "levantada, 4 a la vez, <temperatura del cuarto> °C, modo <el mismo>"
   ```
   - Lo que deberías ver: «== 1) el motor en la laptop: llama-4 (4 a la vez)» (si la estación 6 eligió llama-8) y «✓ entrada/ajustada/…».
7. **`### m7 estable`** y **`### m7 verificar`** · **Mac** · ≈ 5 s.
   ```bash
   python3 pipeline/curva.py && python3 pipeline/grafica.py && python3 pipeline/estable.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 9/9, `curva.md` y `estable.md` sin «MUESTRA» en la primera línea, y `listo` diciendo «tu laptop» con la configuración estable (o «NINGUNA», si ninguna pasa: también es un resultado). **El criterio no se mueve** al ver la curva.
8. **Manda a la sesión**: `laptop.log`, `entrada/pl.txt`, las 3 carpetas de `entrada/` (`registro.txt`, `captura.txt`, `carga.json`), `curva.md`, `curva.svg` y `estable.md`.

**Supuestos que confirma la corrida**:
- `nvidia-smi.exe` (Windows, driver ≥ 580) acepta los 10 campos del registrador con `clocks_event_reasons.active`; `fan.speed` sale `[N/A]`; `utilization.gpu` y `power.draw` salen con número.
- `nvidia-smi -pl` en la laptop: «not supported» (o «Insufficient Permissions» si no fue admin) y `power.limit` igual, desde Windows y desde WSL.
- Las temperaturas de freno de la tarjeta (Slowdown, Max Operating) y si `TEMP_MAX_C=85` (el supuesto) queda abajo de la Max Operating Temp.
- En CUDA (imagen `server-cuda12-v1.1.1`), `llamacpp:tokens_predicted_total` también salta al terminar cada respuesta y `llamacpp:n_decode_total` existe y sube en cada paso.
- Si la laptop se frena y por qué: solo `sw_power_cap` (0x4), también `sw_thermal_slowdown` (0x20), o un freno de hardware (0x8/0x80) con la GPU fría (sospecha de la alimentación sin batería). Un bit «otro 0x…» se investiga antes de nombrarlo.
- Que levantar la laptop baja la temperatura y sube la retención; y cuál queda estable (las muestras dicen `ventilada`).
- El desfase entre el reloj de Windows y el de WSL en 25 min (`deriva_s` en `curva.json`).
- Los tiempos (≈ 27 min por corrida) de `CLAUDE.md`, el README y la página.

**Después de la corrida** (la sesión que la reciba): pegar `laptop.log` en `kits/gpu-casa-calor-solucion/corridas/`, copiar `pl.txt` y las 3 carpetas de `entrada/` a `corridas/` como referencia, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`: las 8 cajas pendientes y las cifras de la curva) y revisar los supuestos de arriba y los de `caso.env` (`TEMP_MAX_C`, `AJUSTADA_A_LA_VEZ`, `MINUTOS`).


## A8 · Tu GPU para toda la casa · ≈ 1 h 15 min con la laptop: subir la casa, la red, la carga y un corte de luz

Página: <https://dojo.trueml.app/gpu-casa/red/>. Kit: `apps/taller-ai/kits/gpu-casa-red/`; solución: `apps/taller-ai/kits/gpu-casa-red-solucion/`.

**Dónde termina cada salida**: tu `laptop.log` va a `apps/taller-ai/kits/gpu-casa-red-solucion/corridas/laptop.log`, y `contenido.py` pone cada sección en la `salida` del comando de `content/estaciones/gpu-casa-red.json` que nace en esta línea (las secciones que no están aquí, como `### w0 winver`, son para la sesión):

| Sección de `laptop.log` | Comando de la página |
|---|---|
| `### m8 kit` | `contenido.py:474` |
| `### m8 subir` | `contenido.py:476` |
| `### w8 leer` | `contenido.py:478` |
| `### w8 abrir` | `contenido.py:480` |
| `### m8 red` | `contenido.py:482` |
| `### m8 sonda` | `contenido.py:505` |
| `### m8 internet` | `contenido.py:507` |
| `### m8 carga` | `contenido.py:534` |
| `### w8 arranque` | `contenido.py:565` |
| `### w8 a-mano` | `contenido.py:568` |
| `### m8 apagon` | `contenido.py:570` |
| `### m8 apagon-traer` | `contenido.py:572` |
| `### m8 vigilar` | `contenido.py:593` |
| `### m8 verificar` | `contenido.py:595` |


Pega cada salida tal cual, con su encabezado `### nombre`, en un archivo de texto (`laptop.log`). La mayor parte va en la **Mac**, que le manda los comandos a la laptop por SSH. Tres pasos van en **Windows**, en PowerShell como administrador (clic derecho → Ejecutar como administrador). Dos van **a mano**: Autologon y el BIOS. Esta estación pide:
- la estación 2 hecha: `ssh laptop-dojo` entra, y su `preparar-windows.ps1` dejó el `.wslconfig` en mirrored o NAT;
- la 6 y la 7, con su `informe.json` y su `estable.json` (si no están, quedan las MUESTRAS y `plan.py` lo dice).

Se usa el pipeline de la **solución**: el del kit es el esqueleto. Nada de esto abre la laptop a internet. El router no se toca: solo se mira.

0. **Preparar** · **Mac** · ≈ 10 min. No se pega nada.
   ```bash
   cd ~/Documents/ML_from_scratch && git pull
   mkdir -p ~/dojo-a8/pipeline
   cp -R apps/taller-ai/kits/gpu-casa-red/. ~/dojo-a8/
   cp -R apps/taller-ai/kits/gpu-casa-red-solucion/pipeline/. ~/dojo-a8/pipeline/
   cd ~/dojo-a8
   cp ~/dojo-a6/informe.json entrada/informe-a6.json     # la decisión real de la estación 6
   cp ~/dojo-a7/estable.json entrada/estable-a7.json     # y la de la 7
   mkdir -p modelos && cp ~/dojo-a7/modelos/Qwen3-4B-Q4_K_M.gguf modelos/ 2>/dev/null || bash laptop/bajar.sh q4
   open -a Docker
   bash mac/ensayo.sh
   python3 verificar.py mundo scripts plan criterio mac
   ```
   - Lo que deberías ver al final: 5/5 en verde.
   - El ensayo de tu Mac tarda ≈ 6 min. La primera vez baja LiteLLM, Postgres y Prometheus (≈ 1.5 GB) y tarda más.
   - Si el 4000 o el 9980 están ocupados (¿el gateway de IA Privada 4, 7 u 8 en la Mac? El Prometheus de IA Privada 7 usa el 9972 y no choca), bájalos con `docker ps` y `docker stop <nombre>`.
1. **`### m8 kit`** · **Mac** · segundos.
   ```bash
   python3 pipeline/plan.py
   bash mac/traer.sh kit
   ```
   - Lo que deberías ver: «✓ llama-8 (8 a la vez) · gateway 0.0.0.0:4000 · métricas 0.0.0.0:9400 · motor 127.0.0.1:8000 · postgres sin publicar». Con tus decisiones, el motor que eligieron la 6 y la 7.
   - Y también: «✓ el kit en la laptop: ~/dojo/casa (casa.env de tu plan) y los .ps1 en C:\dojo-casa».
2. **`### m8 subir`** · **Mac → laptop** · ≈ 3 min la primera vez. Baja LiteLLM y Postgres, y el gateway corre sus migraciones.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh secretos && bash ~/dojo/casa/laptop/casa.sh subir && bash ~/dojo/casa/laptop/casa.sh llaves && bash ~/dojo/casa/laptop/casa.sh estado'
   ```
   - Lo que deberías ver:
     - «✓ secretos/: maestra, gateway.env, postgres.env, metricas.token (permisos 600…)»;
     - el motor, el gateway y las métricas listos (con sus segundos);
     - las tres llaves `aula`, `profe` y `prometheus`, sin el secreto;
     - «→ ~/dojo/casa/estado/red-wsl.txt».
   - Si el gateway no contesta en 180 s: `ssh laptop-dojo 'cd ~/dojo/casa && docker compose -p dojo-casa --env-file casa/casa.env -f casa/compose.yaml logs --tail 40 gateway'` y pega eso también.
3. **`### w8 leer`** · **Windows, PowerShell como administrador** · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion leer
   ```
   - Lo que deberías ver: «ok C:\dojo-casa\red.txt» y una línea con la red, su perfil, el modo (mirrored o nat), la IP de Windows y la subred.
   - **Si el perfil dice Public** y es la red de tu casa: corre el `Set-NetConnectionProfile …` que imprime el script, y repite. Nunca abras la regla a Any.
4. **`### w8 abrir`** · **Windows, como administrador** · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion abrir
   ```
   - Lo que deberías ver, en mirrored: «ok regla de Hyper-V Dojo-Casa : entrada TCP 4000,9400 hacia WSL, solo perfil Private, solo desde 192.168.x.0/24».
   - En NAT: «ok reenvio 0.0.0.0:4000,9400 -> 172.x… y regla Dojo-Casa…».
   - **Si sale un error de `New-NetFirewallHyperVRule`** (un parámetro que no existe en tu versión de Windows), pégalo completo: es el supuesto más flojo de la estación.
5. **`### m8 red`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh red && bash mac/traer.sh estado && bash mac/traer.sh llaves
   ls secretos/
   ```
   - Lo que deberías ver: la primera línea de `red-windows.txt`, lo que escucha en Ubuntu, y en `secretos/` **solo** `aula.llave`, `metricas.token` y `prometheus.llave`. La maestra no aparece.
6. **`### m8 sonda`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh sonda
   python3 pipeline/puertas.py
   cat puertas.md
   ```
   - Lo que deberías ver: 2222, 4000 y 9400 abiertos; 8000 y 5432 cerrados; «9/9 pruebas con llave bien»; las cinco filas con ✓.
   - Si sale el aviso de la regla `WSL-SSH` en Any, corre el arreglo que trae `puertas.md` (como administrador) y repite este paso.
   - **Si una fila sale ✗**, ese es el hallazgo: pega `puertas.md` completo.
7. **`### m8 internet`** · **a mano** · ≈ 5 min. Se pega en tus palabras.
   - En la página de tu router (la dirección viene en su etiqueta, casi siempre `http://192.168.1.1` o `192.168.0.1`):
     - el reenvío de puertos (port forwarding / virtual server), ¿está vacío?;
     - UPnP, ¿está apagado o sin reglas?;
     - la IP pública de tu casa (WAN).
   - En el celular, con el Wi-Fi **apagado** (datos móviles), abre `http://<la IP pública>:4000/health/liveliness`. Lo esperado: no carga.
   - Pega qué viste. No pegues la IP pública.
8. **`### m8 carga`** · **Mac** · ≈ 6 min.
   - Antes, en Windows, cierra lo que use la GPU. La laptop va conectada y ventilada, como la dejó la estación 7.
   ```bash
   caffeinate -i bash mac/carga.sh
   python3 pipeline/informe.py
   ```
   - Lo que deberías ver:
     - dos «calentamiento (no se anota)»;
     - las tres tandas con «N/N bien (status [200])»;
     - en `informe.py`, la tabla y si cumple.
   - Los TTFT son lo que se mide: no hay cifra esperada.
   - **Si la fila trae 429**, pégalo: el tope por minuto está mal puesto para tu laptop.
   - **Si lo que suma la red sale chico o negativo** (o muy grande), corre `carga.sh` e `informe.py` otra vez y pega las dos corridas, la segunda como `### m8 carga-2`. En el ensayo de la Mac, la primera ola (todos llegan juntos) cambió de una tanda a otra: ≈ 110 y ≈ 320 ms por el túnel, ≈ 375 y ≈ 125 por el gateway.
9. **`### w8 arranque`** · **Windows, como administrador** · segundos.
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion instalar
   powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion leer
   ```
   - Lo que deberías ver:
     - «ok tarea Dojo-Casa-Arranque : al iniciar sesion …»;
     - el `.wslconfig` con `instanceIdleTimeout=-1` (y `vmIdleTimeout=-1` en Windows 11);
     - en `leer`: el estado de la tarea, `AutoAdminLogon`, las horas activas y la nota del BIOS.
10. **`### w8 a-mano`** · **a mano, en la laptop** · ≈ 10 min. Se pega en tus palabras.
    - **Autologon**: bájalo de <https://learn.microsoft.com/sysinternals/downloads/autologon>, ábrelo, escribe tu usuario, tu dominio (el nombre de la laptop) y tu contraseña, y dale Enable. **La contraseña la escribes tú ahí; no la pegues en ningún lado.**
    - **Horas activas**: Configuración → Windows Update → Opciones avanzadas → Horas activas. Pon el horario de clase (hasta 18 h).
    - **El BIOS**: reinicia y aprieta F10 al prender (HP). Busca «After Power Loss», «AC Power Recovery», «Power On after AC loss» o parecido.
      - Si existe, ponlo en «Power On» (u «On») y anota el nombre exacto.
      - Si no existe, anota «no está». El nivel será `con-boton`, que es lo que pide el criterio.
      - No cambies nada más.
    - Al volver a Windows: `wsl --shutdown` en PowerShell. Después cierra sesión y vuelve a entrar.
    - Pega: qué dijo Autologon, tus horas activas, lo que viste en el BIOS, y si la pantalla se bloqueó sola al entrar.
11. **`### m8 vigilar`** · **Mac** · ≈ 1 min.
    ```bash
    bash mac/traer.sh vigilar
    sleep 30
    curl -s http://127.0.0.1:9980/api/v1/targets | python3 -c "import json,sys; [print(t['labels']['job'], t['health'], t.get('lastError','')) for t in json.load(sys.stdin)['data']['activeTargets']]"
    ```
    - Lo que deberías ver: `gateway up`, `laptop up` y `prometheus up`. Si `laptop` sale `down`, pega el `lastError`.
12. **`### m8 apagon`** · **Mac, con la laptop a la vista** · ≈ 10 a 20 min. **Es un corte de verdad**: el cable fuera (la laptop no tiene batería: se apaga en seco). Guarda lo que tengas abierto en Windows.
    ```bash
    caffeinate -i bash mac/apagon.sh
    ```
    - El script te va diciendo: desconecta, espera, conecta. Te pregunta si prendió sola o con el botón, y si alguien tocó la laptop. **No inicies sesión ni abras Ubuntu: que vuelva sola.**
    - Lo que deberías ver: «cae», «vuelve-luz», «prende», «ssh-abierto», «gateway-abierto» y «primera-respuesta», con sus horas, y si Prometheus vio la caída.
13. **`### m8 apagon-traer`** · **Mac** · segundos.
    ```bash
    bash mac/apagon.sh traer
    python3 pipeline/arranque.py
    cat arranque.md
    ```
    - Si `apagon.sh` ya lo trajo al final del paso 12, igual pégalo: es el mismo archivo.
    - Lo que deberías ver: la línea de tiempo, de windows-arranco a primera-respuesta, con los segundos de cada tramo. El tramo más largo dice qué se come el tiempo.
14. **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    python3 pipeline/informe.py && python3 verificar.py
    ```
    - Lo que deberías ver: 10/10, con `listo` diciendo «tu laptop», el motor, cuánto suma la red y cómo vuelve después de un corte.

Al terminar, guarda en el repositorio, sin `secretos/` (`kits/gpu-casa-red-solucion/corridas/LEEME.md` dice cómo):
- `laptop.log`;
- de `entrada/`: `red-windows.txt` (cámbiale el nombre de la red Wi-Fi si no quieres que se vea), `red-wsl.txt`, `sonda.json`, `carga.json` y `apagon/{mac,laptop}.txt`;
- `puertas.md`, `informe.md` y `arranque.md`.

Después: `python3 contenido.py <carpeta de probar.sh>` y revisar los supuestos de abajo.

**Lo que la corrida tiene que confirmar** (supuestos, ninguno medido en la laptop):
1. **El firewall de Hyper-V.**
   - Que `New-NetFirewallHyperVRule` acepte `-Profiles Private` y `-RemoteAddresses <subred>` como dice su página.
   - Que `Get-NetFirewallHyperVRule` devuelva las propiedades `Profiles`, `Protocol`, `LocalPorts` y `RemoteAddresses` con esos nombres (`reglas()` en `pipeline/puertas.py` lee esas columnas).
   - Si salen otros nombres, se ajustan `red.ps1`, `reglas()` y la muestra.
2. **Mirrored con Docker.** Que lo que Docker publica en `0.0.0.0` dentro de WSL se alcance desde la red por la IP de Windows. Las notas de mirrored lo prometen para lo que escucha en WSL; con docker-proxy no está probado.
3. **El nombre del modelo en vLLM.** Si la 6 o la 7 eligieron vLLM: que `--served-model-name <config> motor` sirva los dos nombres (en llama-server el nombre no importa; eso sí se probó en la Mac).
4. **`nvidia-smi` en las métricas.** Que los campos de `dojo_gpu_*` salgan con números. Un `[N/A]` se salta (en laptop, `fan.speed` suele salir así).
5. **La cadena de arranque.**
   - Autologon, la tarea al iniciar sesión y `C:\Program Files\WSL\wsl.exe`.
   - `LockWorkStation` (por P/Invoke a user32) que bloquea la pantalla.
   - El evento 6008 («apagado inesperado») que `al-arrancar.sh` lee con `Get-WinEvent` desde `powershell.exe`.
   - Cuánto tarda cada tramo. Los 141 s de la muestra son inventados.
6. **El BIOS.** Si la HP trae la opción de prender al volver la corriente: la muestra supone que no (`con-boton`).
7. **Que nada se vea desde internet**, por el router y el celular (el paso 7).


## Cierre de IA Privada 7 y 8 (tal como están escritas) · ≈ 3 a 4 h 30 min, mejor en dos días

Las estaciones 7 «Observabilidad» y 8 «Entrega sin internet» de IA Privada traen escrita la ruta «tu propia GPU en Windows con WSL2», pensada para una RTX 2060 de 6 GB, con sus comandos pendientes. Aquí van **tal como están en sus páginas**; lo que se agrega para que corran en esta laptop (liberar la GPU, la preparación en la Mac, devolver la laptop a la casa) va marcado **[no está en la página]**, y los riesgos que se ven en los comandos escritos van como **⚠**: no se corrigieron, la corrida los confirma o los tumba. Las páginas: <https://dojo.trueml.app/ia-privada/observabilidad/> y <https://dojo.trueml.app/ia-privada/entrega/>. Al terminar cada una, abre una sesión nueva de Claude Code: «cierra IA Privada 7 (u 8) con esto», con el `gpu.log`.

### 0. Cómo leer este documento

**Máquinas**:

- **PowerShell admin**: Windows PowerShell, clic derecho → «Ejecutar como administrador».
- **Ubuntu**: Ubuntu 24.04 en WSL. Puede ser la terminal «Ubuntu 24.04» de la laptop o `ssh laptop-dojo` desde la Mac (el alias de A2).
- **Mac**: Terminal de la Mac.

**Dónde termina cada salida**: el JSON de cada estación **no se edita a mano**: lo genera `contenido.py` de la solución.

- Cada comando pendiente es una llamada `gpu("…", "…")`, que da `{"donde": "gpu", "salida": None}`, en:
  - `kits/ia-privada-observabilidad-solucion/contenido.py`, líneas 511, 513, 515, 517, 519, 521, 523 y 525 → `guiado[7].comandos[7]` … `comandos[14]`.
  - `kits/ia-privada-entrega-solucion/contenido.py`, líneas 622, 624, 629, 634, 640 y 642 → `guiado[6].comandos[4]` … `comandos[9]`.
- La sesión que reciba las salidas hace esto:
  1. Las guarda en `kits/<estación>-solucion/corridas/gpu.log`, con encabezados `### …` (la carpeta `corridas/` todavía no existe en ninguna de las dos).
  2. Cambia cada `gpu(...)` por un `cmd(code, salida, nota, donde="gpu")` que lea su sección.
  3. Vuelve a generar con `python3 contenido.py <carpeta de probar.sh>`, porque necesita los `.log` de la corrida en la Mac.
  4. Quita de las notas «Pendiente: no se corrió en una GPU para esta página».
- Ojo: aquí el valor de `donde` es `"gpu"`, no `"propia"` como en gpu-casa.

Abajo, cada paso dice su **encabezado de log** (va en `kits/<estación>-solucion/corridas/gpu.log`), su **JSON path** y su **línea de contenido.py**.

---

### 1. Lo que ya dejó gpu-casa y cómo encaja

| Qué pide IA Privada 7/8 | Lo que dejó gpu-casa (A2 … A8) | Diferencia / qué hacer |
|---|---|---|
| WSL2 con Ubuntu-24.04 (`wsl --install -d Ubuntu-24.04`) | **Hecho** en A2, paso 2 | Volver a correrlo solo confirma que ya está (pega lo que diga). |
| `.wslconfig` con `[wsl2] networkingMode=mirrored` | **Hecho** en A2 con `preparar-windows.ps1`: `[general] instanceIdleTimeout=-1` + `[wsl2] networkingMode=mirrored` (A8 suma `vmIdleTimeout=-1`) | ⚠ **No reescribas el archivo** con solo las 2 líneas de la página: borrarías lo de A2 y A8. Confirma con `Get-Content $HOME\.wslconfig`. |
| Driver de Windows rama ≥ 580 (IA 8: CUDA 13.0.3 de la imagen vLLM 0.34.0) | **Hecho** en A2, paso 1 (621.47 o más nuevo) | Nada. |
| sshd en WSL en el **2222** | **Hecho** en A2 con `wsl/sshd.sh`: drop-in `/etc/ssh/sshd_config.d/10-dojo.conf`, `Port 2222`, **solo llave**, `ssh.socket` (activación por socket) | ⚠ IA 7 lo hace con `sed` sobre `/etc/ssh/sshd_config` + `sudo service ssh start`. Ver el paso 7.4. |
| Regla de firewall Hyper-V `WSL-SSH` (TCP 2222) | **Hecho** en A2: la **misma regla, con el mismo `-Name WSL-SSH`** | ⚠ El `New-NetFirewallHyperVRule -Name WSL-SSH …` de IA 7 va a fallar con «ya existe». Pega el error tal cual: es la salida. |
| Usuario SSH: `<usuario>@<IP de la laptop>` con `-p 2222` | Alias **`laptop-dojo`** en `~/.ssh/config` de la Mac: `HostName <IP>`, `Port 2222`, `User <usuario Linux>`, `IdentityFile ~/.ssh/laptop-dojo`, `IdentitiesOnly yes` | ⚠ El sshd de A2 **no acepta contraseña**. `ssh … -p 2222 <usuario>@<IP>` sin `-i ~/.ssh/laptop-dojo` falla con «Permission denied (publickey)», salvo que tu llave por omisión esté autorizada. Equivalente: `ssh -N -L 8300:127.0.0.1:8000 laptop-dojo`. |
| Docker Engine + NVIDIA Container Toolkit **dentro de WSL** (IA 8) | **Hecho** en A2 (`wsl/instalar.sh`): Docker 29.10.2 (`docker-ce`, `docker-compose-plugin`, `docker-buildx-plugin`), Toolkit 1.20.2, `nvidia-ctk runtime configure`, tu usuario en el grupo `docker` | IA 8 vuelve a correr `nvidia-ctk runtime configure` + `service docker restart`: no cambia nada. |
| **IA 7: vLLM 0.34.0 por pip** en un venv (`~/vllm`), **fuera de Docker** | gpu-casa sirve con **contenedores**: `vllm/vllm-openai:v0.35.0` y `ghcr.io/ggml-org/llama.cpp:server-cuda12-v1.1.1` | Son 2 vLLM distintos (0.34.0 pip vs 0.35.0 imagen). ⚠ `python3 -m venv` en Ubuntu 24.04 suele pedir `python3.12-venv` (A2 no lo instala: solo `ca-certificates curl gnupg2` + Docker + Toolkit). |
| **IA 8: imagen vLLM 0.34.0 amd64** (≈ 10 GB comprimida) dentro del paquete | En el disco de WSL ya están las imágenes de gpu-casa (vLLM 0.35.0, llama.cpp, LiteLLM, Postgres…) | Sumas ≈ 13.7 GB del paquete copiado, más la imagen cargada descomprimida (≈ 20+ GB, **estimado**). Revisa `df -h ~` en WSL. El supuesto de A es ≥ 100 GB libres. |
| Puerto del motor en la laptop: IA 7 = `127.0.0.1:8000` (vLLM pip, con `--host 127.0.0.1` a mano) | `dojo-motor` (servir/cuantizar/calor) y el motor de la casa A8 publican **`127.0.0.1:8000`** | **Choque**: hay que bajar los dos antes (sección 2). |
| Túnel Mac 8300 → laptop 8000 (IA 7) | El túnel de A2 (`mac/probar-ssh.sh`) usa **el mismo 8300** (temporal). A6 usa 8500, A7 8700 y A8 8800 | Revisa que nada escuche en el 8300 de la Mac. |
| Prometheus de IA 7 en la Mac: **`127.0.0.1:9972`** (compose `dojo-observabilidad`); LiteLLM de IA 7 en la Mac: **4000** | Prometheus de A8 en la Mac: **9980** (compose `dojo-vigilancia`), elegido «para no chocar con el de IA Privada 7». El ensayo de A8 (`mac/ensayo.sh`) y el gateway de IA Privada 4 también usan el **4000 de la Mac** | 9972 y 9980 **no chocan**. El 4000 de la Mac **sí**: baja IA 4 y el ensayo de A8. El Prometheus de A8 va a disparar «laptop/motor caído» mientras la casa esté abajo: bájalo o ignóralo. |
| IA 8 en la laptop: pila `despacho` con **4000, 9932, 9090, 9093** publicados en **0.0.0.0** (`EN_EL_SERVIDOR`: en Linux, el instalador usa el Docker local y esos puertos tal cual) | La casa A8 publica el gateway en **0.0.0.0:4000** y las métricas en **0.0.0.0:9400**. `red.ps1 abrir` dejó la regla **Dojo-Casa** (4000 y 9400, perfil Private) | **Choque en el 4000**: la casa tiene que estar abajo. ⚠ Con mirrored y la regla Dojo-Casa, el LiteLLM del despacho también queda visible en la red de tu casa por el 4000. |
| Paquete de IA 8 (≈ 13.7 GB) hecho en la Mac (la fábrica) y llevado en un disco | — | La página escribe `/media/<usuario>/<disco>` (Linux nativo). ⚠ En WSL, un disco exFAT o NTFS se ve como **`/mnt/<letra>/`** (por ejemplo `/mnt/e/`). Un ext4 pide `wsl --mount` desde Windows: usa exFAT. |
| Kit en la laptop: IA 7 «con el kit copiado»; IA 8 «el kit va sin fabrica/» | Los kits de gpu-casa viven en `~/dojo/<id>/` dentro de WSL (`~/dojo/casa`, `~/dojo/servir`, …) | Sugerencia: `~/dojo/ip7` y `~/dojo/ip8`. ⚠ En Ubuntu no hay `python`, solo `python3`, salvo dentro de un venv activado. Los comandos de la página dicen `python`. |
| Arranque automático | A8: la tarea programada **`Dojo-Casa-Arranque`** corre `al-arrancar.sh` en cada inicio de sesión de Windows: hace `docker compose up -d` de la casa | ⚠ Si la laptop se reinicia a media corrida, **la casa vuelve sola y toma la GPU y el 4000/8000**. Desactívala durante la corrida (sección 2). |

---

### 2. Antes de empezar: liberar la GPU y los puertos [no está en la página]

Con 6 GB solo cabe un motor a la vez. La casa A8 y `dojo-motor` reservan ≈ 90 % de la VRAM.

1. **Mac**: qué está vivo en la laptop.
   ```bash
   ssh laptop-dojo 'docker ps --format "{{.Names}}  {{.Ports}}"'
   ```
2. **Mac**: baja la casa de A8, con los flags reales de `kits/gpu-casa-red/laptop/casa.sh bajar`: `docker compose --env-file casa/casa.env -f casa/compose.yaml down` desde `~/dojo/casa`, proyecto `dojo-casa`. Deja la base (volumen pg-datos) y las llaves.
   ```bash
   ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh bajar'
   # equivalente sin el script:
   # ssh laptop-dojo 'cd ~/dojo/casa && docker compose --env-file casa/casa.env -f casa/compose.yaml down'
   ```
3. **Mac**: quita el motor de servir/cuantizar/calor, si quedó uno. Es lo que hace `motor.sh parar` por dentro.
   ```bash
   ssh laptop-dojo 'docker rm -f dojo-motor 2>/dev/null; docker ps; nvidia-smi --query-gpu=memory.used,memory.total --format=csv'
   ```
4. **PowerShell admin**: que la casa no vuelva sola si Windows se reinicia. Al final se vuelve a prender (sección 5).
   ```powershell
   Disable-ScheduledTask -TaskName Dojo-Casa-Arranque
   ```
   (O con el script de A8, que la quita: `powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion quitar`; al final, `-Accion instalar`.)
5. **Mac**: el Prometheus de A8 (9980) y lo que ocupe el 4000 o el 8300 de la Mac.
   ```bash
   docker compose -p dojo-vigilancia stop          # el Prometheus de A8 (si no, avisa «laptop caída» todo el rato)
   lsof -nP -iTCP:4000 -sTCP:LISTEN; lsof -nP -iTCP:8300 -sTCP:LISTEN; lsof -nP -iTCP:9972 -sTCP:LISTEN
   docker ps --format '{{.Names}}  {{.Ports}}'      # ¿el gateway de IA Privada 4 o el ensayo de A8 en el 4000? → docker stop <nombre>
   ```
6. **PowerShell**: VRAM en reposo, para saber cuánta se queda Windows.
   ```powershell
   nvidia-smi --query-gpu=memory.used,memory.total --format=csv
   ```
   Si Windows usa más de ≈ 600 MiB, `--gpu-memory-utilization 0.9` puede no arrancar (el «ojo» de la página).

---

### 3. IA Privada 7 «Observabilidad», paso 7 «Tu GPU», ruta propia

#### 3.1 Prerrequisitos

- **En la Mac, la estación 7 armada y corriendo**, porque `verificar.py gpu` y el túnel la usan:
  - Prometheus en `127.0.0.1:9972`, con `prometheus.yml` de la solución;
  - `motores.env` con `VLLM_CLAVE=dojo-motor-obs-2d71`;
  - `mundo/dataset.py`;
  - `gpu.env`.

  Lo más corto **[no está en la página]**, desde el repo: corre el script de la solución en una carpeta nueva (≈ 25 min, según su cabecera). Deja el kit con la solución y el despacho arriba (`final estado`). Pide Docker Desktop abierto, llama-server 1.1.0+ y libres 4000, 5436, 8104, 8201–8203 y 9972–9976.
  ```bash
  cd ~/Documents/ML_from_scratch/apps/taller-ai
  bash kits/ia-privada-observabilidad-solucion/probar.sh ~/dojo-ip7
  cd ~/dojo-ip7 && source .venv/bin/activate && python mundo/despacho.py estado
  ```
- **La GPU libre** (sección 2).
- **Internet en la laptop** para pip (vLLM + PyTorch: varios GB, **estimado**) y para bajar `Qwen/Qwen3-4B-AWQ` (2.67 GB) y, en el OOM, `Qwen/Qwen3-8B-AWQ` (≈ 5.7 GB).
- **El kit en la laptop**: la página dice «con el kit copiado». **[no está en la página]**: desde la Mac, sin `.venv` ni el modelo chico.
  ```bash
  tar -C ~/dojo-ip7 --exclude .venv --exclude modelo --exclude .taller -cf - . | ssh laptop-dojo 'mkdir -p ~/dojo/ip7 && tar -C ~/dojo/ip7 -xf -'
  ```
  `elegir.py` solo usa la biblioteca estándar y `mundo/catalogo_gpu.json`. Escribe `resultados/gpu.json`.

#### 3.2 Pasos, en orden

**7.1 · PowerShell admin · ≈ 1–2 min (estimado; WSL ya está)** · log `### g7 wsl` · `guiado[7].comandos[7].salida` · contenido.py l. 511
```
# En Windows (PowerShell como administrador): WSL2 con Ubuntu, y el driver de NVIDIA para Windows (no uno de Linux)
wsl --install -d Ubuntu-24.04
# %UserProfile%\.wslconfig →  [wsl2]
#                                networkingMode=mirrored
wsl --shutdown
```
- **Qué pegar**: lo que diga `wsl --install` (debería decir que ya está instalada) y `Get-Content $HOME\.wslconfig`, que confirma que `networkingMode=mirrored` ya está desde A2. **No reescribas el archivo.**
- ⚠ `wsl --shutdown` apaga Ubuntu: se caen sshd y Docker. Después:
  ```powershell
  wsl -d Ubuntu-24.04 --exec true
  ```
  Ese comando es la regla de A2 cuando WSL no arranca sola.

**7.2 · Ubuntu · nvidia-smi segundos; venv + pip ≈ 10–20 min (estimado)** · log `### g7 nvidia-smi y pip` · `guiado[7].comandos[8].salida` · l. 513
```
# Dentro de WSL (o en tu Linux): ¿se ve la GPU?
nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader,nounits
python3 -m venv ~/vllm && ~/vllm/bin/pip install vllm==0.34.0
```
- **Qué pegar**:
  - la línea de nvidia-smi completa. Se espera `NVIDIA GeForce RTX 2060, 6144, 7.5`; en una laptop el nombre puede traer «Laptop GPU»;
  - las últimas ≈ 15 líneas de pip («Successfully installed … vllm-0.34.0 torch-…»).
- ⚠ **Probable**: «ensurepip is not available» en Ubuntu 24.04 limpio. Si sale, pégalo, corre lo de abajo y vuelve a correr la línea del venv. Pega las dos cosas.
  ```bash
  sudo apt install -y python3.12-venv
  ```

**7.3 · Ubuntu · elegir.py segundos; primer `vllm serve` ≈ 5–12 min (estimado: bajar 2.67 GB + cargar + perfilar + CUDA graphs; la receta de RunPod estima 4 min de arranque en una L40S)** · log `### g7 elegir y serve` · `guiado[7].comandos[9].salida` · l. 515
```
# En la máquina de la GPU, con el kit copiado: el modelo que cabe y su comando
python pipeline/elegir.py
VLLM_API_KEY=<la de motores.env> vllm serve Qwen/Qwen3-4B-AWQ --revision 74d4bd2… --host 127.0.0.1 --port 8000 \
  --served-model-name qwen3-gpu --max-model-len 4096 --max-num-seqs 2 --gpu-memory-utilization 0.9 --dtype half …
```
- **Cómo correrlo**: `python` y `vllm` solo existen con el venv activado; el `…` de la página es el resto del comando que imprime `elegir.py`. Va en la terminal que se queda abierta; si cierras el ssh, vLLM muere.
  ```bash
  cd ~/dojo/ip7 && source ~/vllm/bin/activate
  python pipeline/elegir.py
  VLLM_API_KEY=dojo-motor-obs-2d71 vllm serve Qwen/Qwen3-4B-AWQ --revision 74d4bd2bd4bff9cafc9345221320bffb08b406a3 --host 127.0.0.1 --port 8000 --served-model-name qwen3-gpu --max-model-len 4096 --max-num-seqs 2 --gpu-memory-utilization 0.9 --dtype half --reasoning-parser qwen3 --default-chat-template-kwargs '{"enable_thinking": false}'
  ```
  Es la salida de `elegir.py --muestra rtx-2060` (en la página, `comandos[0]`) con `--host 127.0.0.1`, como dice la nota.
- **Qué pegar**:
  - la salida completa de `elegir.py`. Si es igual a la muestra: 4B AWQ, 2.48 GiB de pesos, KV 1.42 GiB = **10,318 tokens**, 2 conversaciones;
  - del log de vLLM, las líneas con:
    - el backend de atención elegido;
    - `Available KV cache memory`;
    - `GPU KV cache size`;
    - `Maximum concurrency`;
    - la del dtype;
    - cualquier aviso de BF16 o FlashAttention;
  - cuánto tardó hasta «Application startup complete».
- **También**: `scp laptop-dojo:~/dojo/ip7/resultados/gpu.json ~/dojo-ip7/resultados/gpu.json`. Es un archivo del kit; sirve de evidencia.

**7.4 · Ubuntu + PowerShell admin + Mac · segundos; el túnel se queda abierto** · log `### g7 sshd firewall tunel` · `guiado[7].comandos[10].salida` · l. 517
```
# En WSL: sshd en el 2222 (el 22 es de Windows). En Windows: abrir ese puerto a WSL
sudo apt install -y openssh-server && sudo sed -i 's/^#\?Port .*/Port 2222/' /etc/ssh/sshd_config && sudo service ssh start
# PowerShell como administrador:
New-NetFirewallHyperVRule -Name WSL-SSH -DisplayName "WSL SSH" -Direction Inbound -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalPorts 2222
# En tu Mac:
ssh -N -L 8300:127.0.0.1:8000 -p 2222 <usuario>@<IP de la laptop>
```
- ⚠ Choques con A2, que ya hizo todo esto de otra forma:
  - **el `sed`** cambia `#Port 22` → `Port 2222` en el archivo principal. Es inofensivo: el drop-in de A2 ya dice 2222 y manda.
  - **`sudo service ssh start`** arranca `ssh.service` mientras `ssh.socket` ya tiene el 2222. Puede fallar con «Address already in use» (**posible**, no comprobado). Pega lo que salga y después `systemctl status ssh.socket ssh.service --no-pager | head -20`.
  - **`New-NetFirewallHyperVRule`**: la regla `WSL-SSH` ya existe (A2) → error de nombre duplicado. Pégalo.
  - **El túnel**: con `<usuario>@<IP>` y sin `-i` falla, porque el sshd es solo con llave. Si falla, pega el error y abre el túnel con el alias:
    ```bash
    ssh -N -L 8300:127.0.0.1:8000 laptop-dojo
    ```
    Pega ese comando y que quedó abierto: `curl -s http://127.0.0.1:8300/v1/models -H "Authorization: Bearer dojo-motor-obs-2d71"` en otra terminal de la Mac.
- La sesión decide si cambia el texto de la página: «si ya hiciste A2, sáltate esto y usa `laptop-dojo`».

**7.5 · Mac · ≈ 2 min** · log `### g7 prometheus y verificar` · `guiado[7].comandos[11].salida` · l. 519
```
# prometheus.yml: un job más, y gpu.env: RUTA=propia, GPU_URL=http://host.docker.internal:8300
#  - job_name: vllm-gpu
#    static_configs: [{targets: ["host.docker.internal:8300"]}]
python mundo/recargar.py prometheus
python verificar.py gpu
```
- **Dónde**: en `~/dojo-ip7`, con `.venv` activado:
  - agrega el job al final de `scrape_configs` en `observabilidad/prometheus.yml`;
  - en `gpu.env` pon `RUTA=propia` y `GPU_URL=http://host.docker.internal:8300`.
- **Qué pegar**: las dos salidas. Se espera `✓ gpu  RUTA=propia: vllm-gpu up en host.docker.internal:8300 · KV cache de N tokens (vLLM de verdad)`. Ese **N** es el número que se compara con 10,318.

**7.6 · Mac (aunque la página dice «gpu»: el 8300 es el lado Mac del túnel) · ≈ 2–5 min (estimado; el plan de RunPod da 5 min)** · log `### g7 kv lleno` · `guiado[7].comandos[12].salida` · l. 521
```
# El KV cache lleno: más conversaciones largas de las que caben, directo a tu GPU por el túnel
python - <<'EOF'
import sys, threading, urllib.request, json; sys.path.insert(0, '.')
from mundo.dataset import preguntas
from mundo.comun import leer_env
k = leer_env('motores.env')['VLLM_CLAVE']
def una(q):
    b = json.dumps({'model': 'qwen3-gpu', 'messages': q['messages'], 'max_tokens': 400}).encode()
    urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8300/v1/chat/completions', b, {'Content-Type': 'application/json', 'Authorization': f'Bearer {k}'}), timeout=600).read()
hs = [threading.Thread(target=una, args=(q,)) for q in preguntas(6, 11, largo=3500)]
[h.start() for h in hs]; [h.join() for h in hs]
EOF
curl -s http://127.0.0.1:8300/metrics | grep -E "^vllm:(num_preemptions_total|kv_cache_usage_perc)"
```
- **Dónde**: `~/dojo-ip7` en la Mac, con `.venv` activado. Necesita `mundo/` y `motores.env` del kit.
- **Qué pegar**: todo, incluidos los tracebacks de los hilos si salen. Agrega también:
  - las líneas del log de vLLM en la laptop con `Running: … Waiting: … GPU KV cache usage`;
  - si hubo, `preempted` o `Sequence group … is preempted`.
- ⚠ Dos cosas que pueden contradecir la nota de la página:
  - **Puede que no haya preemptions.** `max-num-seqs 2` × (≈ 3,500 + 400) ≈ 7,800 tokens, que es menos que los ≈ 10,318 del KV. Si `num_preemptions_total` sale 0, es un hallazgo.
  - **Algunas preguntas pueden pasar de 4,096 tokens.** `preguntas(..., largo=3500)` usa `variacion=0.3` por omisión (`mundo/dataset.py`, l. 63), así que algunas llegan a ≈ 4,550 tokens. vLLM las rechazaría con **400**: el hilo imprime `HTTPError 400`.
  - Además, la alerta **MemoriaDelMotor** de la solución filtra `job="vllm-chat"` y lleva `for: 5m` (`observabilidad/reglas.yml`, l. 31). Con el job `vllm-gpu` no se dispara, aunque la nota dice «En Prometheus, la alerta MemoriaDelMotor». Revisa `http://127.0.0.1:9972/alerts` y anota lo que veas.

**7.7 · Ubuntu · ≈ 10–20 min (estimado: el 8B baja ≈ 5.7 GB antes de tronar)** · log `### g7 oom` · `guiado[7].comandos[13].salida` · l. 523
```
# El OOM: arrancar con un contexto que no cabe, y con un modelo que no cabe
vllm serve Qwen/Qwen3-4B-AWQ --dtype half --max-model-len 32768 --gpu-memory-utilization 0.9   # «To serve at least one request…»
vllm serve Qwen/Qwen3-8B-AWQ --dtype half --max-model-len 4096                              # los pesos no caben en 6 GB
```
- **Antes**:
  - para el vLLM del paso 7.3 con **Ctrl-C** (la VRAM es una);
  - deja el túnel abierto, para ver el target **down** en Prometheus.
- **Con el venv activado.** Sin `--host`, estos escuchan en 0.0.0.0:8000 unos minutos. Sin `--revision`, bajan la revisión más nueva.
- **Qué pegar**:
  - de cada uno, las últimas ≈ 20 líneas del error. Se espera, en el primero, el texto «To serve at least one request with the models's max seq len (32768)…»; en el segundo, `torch.OutOfMemoryError: CUDA out of memory` o similar;
  - lo que diga `http://127.0.0.1:9972/targets` del job `vllm-gpu` (down).

**7.8 · Mac · ≈ 2 min** · log `### g7 apagar` · `guiado[7].comandos[14].salida` · l. 525
```
python mundo/gpu.py apagar      # ruta rentada: termina el pod (o, en la ruta propia, cierra el túnel con Ctrl-C)
```
- En la ruta propia, `gpu.py apagar` busca un pod de RunPod. **Probable**: sale `✗` pidiendo `POD_ID` o `RUNPOD_API_KEY`. Pega lo que diga.
- Luego, lo de la nota:
  - Ctrl-C al túnel;
  - quita el job `vllm-gpu` de `prometheus.yml`;
  - deja `RUTA=mac` en `gpu.env`;
  - `python mundo/recargar.py prometheus`;
  - `python verificar.py gpu`. Debería volver a «RUTA=mac …».

---

### 4. IA Privada 8 «Entrega sin internet», paso 6 «La variante para una GPU NVIDIA», ruta propia

#### 4.1 Prerrequisitos

- **En la Mac, la estación 8 armada**: `pila-gpu/` hecha por `variante_gpu.py --muestra rtx-2060`, la llave del integrador en `fabrica/llaves/`, y `servidor/confianza/integrador.pub`.

  Lo más corto **[no está en la página]**: el script deja todo eso (≈ 35 min según su cabecera). Pide Docker Desktop, OpenSSL 3+ (`brew install openssl@3`), ≈ 12 GB libres y libres 23750, 24000, 29090, 29093 y 29932. Después, el servidor del dojo de la Mac (dind) ya no hace falta.
  ```bash
  cd ~/Documents/ML_from_scratch/apps/taller-ai
  bash kits/ia-privada-entrega-solucion/probar.sh ~/dojo-ip8
  cd ~/dojo-ip8 && source .venv/bin/activate && python verificar.py gpu
  python mundo/servidor.py parar
  ```
- **Disco en la Mac**: la fábrica baja ≈ 10 GB de vLLM amd64 y 2.68 GB de modelo, y construye el RAG amd64. Cuenta **≈ 15–30 GB libres (estimado**: cache + paquete).
- **Disco externo exFAT** de ≥ 32 GB. El tar de vLLM pasa de 4 GB, así que FAT32 no sirve.
- **En la laptop**:
  - la GPU libre (sección 2);
  - el **4000 libre** (la casa abajo);
  - espacio en WSL: ≈ 13.7 GB del paquete + la imagen cargada (estimado ≥ 35 GB). Revisa con `ssh laptop-dojo 'df -h ~'`.
- **El kit en la laptop, sin `fabrica/`** **[no está en la página]**:
  ```bash
  tar -C ~/dojo-ip8 --exclude fabrica --exclude servidor --exclude .venv --exclude modelo --exclude .taller --exclude .docker --exclude pila-rota -cf - . \
    | ssh laptop-dojo 'mkdir -p ~/dojo/ip8/servidor/usb ~/dojo/ip8/servidor/confianza && tar -C ~/dojo/ip8 -xf -'
  ssh -t laptop-dojo 'cd ~/dojo/ip8 && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && openssl version && docker compose version'
  ```
  `requirements.txt` = `pyyaml==6.0.4`. Ubuntu 24.04 trae OpenSSL 3.0.x. ⚠ Si `venv` falla: `sudo apt install -y python3.12-venv`.
- **La llave PÚBLICA «en persona»**: la página dice que va una sola vez y en persona. Para respetarlo, va en el mismo disco, no por SSH. Ver el paso 8.4.

#### 4.2 Pasos, en orden

**8.1 · PowerShell admin · segundos (WSL ya está)** · log `### g8 wsl` · `guiado[6].comandos[4].salida` · contenido.py l. 622
```
# En Windows (PowerShell como administrador): WSL2 con Ubuntu. El driver de NVIDIA es el de Windows, no uno de Linux
wsl --install -d Ubuntu-24.04
```
- **Qué pegar**: lo que diga (que ya está) y `nvidia-smi --query-gpu=name,driver_version --format=csv,noheader` (rama ≥ 580, como pide la nota).

**8.2 · Ubuntu · ≈ 1 min** · log `### g8 toolkit` · `guiado[6].comandos[5].salida` · l. 624
```
# Dentro de WSL (o en tu Linux), con internet solo para instalar: Docker Engine y el NVIDIA Container Toolkit,
#   con los pasos de su documentación (docs.docker.com/engine/install/ubuntu y la guía de instalación del Toolkit). Luego:
sudo nvidia-ctk runtime configure --runtime=docker && sudo service docker restart
docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader,nounits
```
- Docker 29.10.2 y el Toolkit 1.20.2 ya están, por A2. Solo corre las dos líneas.
- **Qué pegar**: las dos salidas. La última línea es la que lee `variante_gpu.py`. Si no es `…RTX 2060…, 6144, 7.5`, en la Mac hay que volver a correr la variante con esa línea: la nota lo dice.

**8.3 · Mac (aunque la página dice «gpu»: «En tu Mac (la fábrica)») · ≈ 45–90 min (estimado: ≈ 10 GB de skopeo + 2.68 GB de Hugging Face, según tu internet, más el RAG amd64 con emulación QEMU)** · log `### g8 empacar` · `guiado[6].comandos[6].salida` · l. 629
```
# En tu Mac (la fábrica): el paquete de la variante. Baja ≈ 10 GB de vLLM para linux/amd64 y construye tu RAG para amd64
python pipeline/empacar.py v1-gpu --pila pila-gpu
python -c "import json; m = json.load(open('fabrica/paquetes/despacho-v1-gpu/MANIFIESTO.json')); print(m['plataforma'], [r for r in m['archivos'] if r.startswith('modelos/gpu/')])"
```
- **Dónde**: `~/dojo-ip8`, con `.venv` activado.
- **Qué pegar**:
  - todo, sobre todo la última línea de `empacar.py` («N imágenes (linux/amd64), firmado (MANIFIESTO.sig)»);
  - la del manifiesto: `linux/amd64` y los archivos de `modelos/gpu/`;
  - **[no está en la página]** el tamaño real: `du -sh fabrica/paquetes/despacho-v1-gpu`. La página dice ≈ 13.7 GB más tu RAG.
- ⚠ El «ojo» de la página: el reranker del dojo viene en `model_qint8_arm64.onnx`. En amd64 el RAG puede construirse bien y fallar o ir lento en la prueba de humo. Anota si el build avisa algo.

**8.4 · Mac + Windows + Ubuntu · copiar ≈ 5–15 min al disco + ≈ 10–25 min de `/mnt/<letra>` a WSL; revisar ≈ 1 min; instalar ≈ 10–20 min (todo estimado: `docker load` de ≈ 10 GB + primer arranque de vLLM)** · log `### g8 instalar` · `guiado[6].comandos[7].salida` · l. 634
```
# A la máquina de la GPU: el paquete en un disco (exFAT o ext4: el tar de vLLM pasa de 4 GB) y, una sola vez y en persona, tu llave PÚBLICA.
# El kit va sin fabrica/: la llave privada nunca sale de tu Mac.
cp -r /media/<usuario>/<disco>/despacho-v1-gpu servidor/usb/
python pipeline/instalar.py revisar servidor/usb/despacho-v1-gpu
python pipeline/instalar.py instalar servidor/usb/despacho-v1-gpu
```
- **[no está en la página] Mac, al disco**:
  ```bash
  cp -RX ~/dojo-ip8/fabrica/paquetes/despacho-v1-gpu /Volumes/<disco>/
  cp -X ~/dojo-ip8/servidor/confianza/integrador.pub /Volumes/<disco>/
  ```
  ⚠ **Usa `-X`** y **no abras la carpeta en Finder**. macOS deja archivos `._*` y `.DS_Store` en discos exFAT, y `instalar.py revisar` rechaza cualquier archivo que el manifiesto no diga («el paquete trae archivos que el manifiesto no dice»).
- **Ubuntu**, en `~/dojo/ip8` con el venv activado. El disco se ve como `/mnt/<letra>`, no `/media/...`.
  ```bash
  cd ~/dojo/ip8 && source .venv/bin/activate
  cp /mnt/<letra>/integrador.pub servidor/confianza/
  ```
  Luego, el comando de la página con la ruta de WSL:
  ```bash
  cp -r /mnt/<letra>/despacho-v1-gpu servidor/usb/
  ```
  Y después las dos líneas de `instalar.py` tal cual.
- **Qué pegar**:
  - la salida completa de `revisar`: firma, archivos, secretos, imágenes, `plataforma linux/amd64`, compose;
  - la de `instalar`: el `docker load`, el arranque y la prueba de humo (respuesta del RAG con citas, `up{job="motor"}` = 1);
  - si algo se encuentra, las rutas `._*` que nombre el rechazo.
- ⚠ **Riesgo de tiempo**: `instalar.py` → `pila.esperar([...], 300)` le da al motor **300 s** para quedar sano, pero vLLM en la 2060 puede tardar más la primera vez. El healthcheck de la pila tiene `start_period: 600s`, y gpu-casa usa `ESPERA_S=600` por eso. Si sale «motor no quedó sano (starting)», es un hallazgo: pega el log y `docker compose -p despacho logs motor | tail -40`.

**8.5 · Ubuntu · ≈ 1–2 min** · log `### g8 kv y sin salida` · `guiado[6].comandos[8].salida` · l. 640
```
docker compose -p despacho logs motor | grep -E "GPU KV cache size|Maximum concurrency|offline"
python pipeline/sin_salida.py
```
- **Qué pegar**: las dos salidas. Se compara con los 10,318 tokens de `elegir.py`. Agrega `cat resultados/sin_salida.json` (un archivo del kit en la laptop; tráelo a la Mac con `scp` si la sesión lo pide).
- ⚠ `sin_salida.py` también inspecciona la red `dojo-entrega-lan`, que solo existe en el Docker de la Mac. En WSL debería omitirla; confirma que no truene por eso.

**8.6 · GPU rentada (RunPod / Modal)** · `guiado[6].comandos[9].salida` · l. 642
```
# Si ya usas una GPU rentada (RunPod, Modal): no hay un Docker tuyo, así que se prueba el motor de la variante. En un pod con la imagen
#   vllm/vllm-openai:v0.34.0, desde su terminal: el modelo a una ruta local y vLLM arrancando sin Hugging Face
hf download Qwen/Qwen3-4B-AWQ --revision <la de pila-gpu/modelos.json> --local-dir /modelos/gpu
HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1 vllm serve /modelos/gpu --served-model-name chat-grande --port 8080 \
  --max-model-len 4096 --max-num-seqs 2 --dtype half --reasoning-parser qwen3 --default-chat-template-kwargs '{"enable_thinking": false}'
```
- **No aplica a la laptop.** El dueño no tiene cuenta de renta, y la página pide no abrir una para esto.
- La sesión decide qué hacer:
  - dejarla pendiente, o
  - correr esas mismas 2 líneas **en WSL** dentro de un contenedor `vllm/vllm-openai:v0.34.0`, que ya está cargado tras el paso 8.4, y cambiar la nota a «probado en la GPU propia, no en un pod».

  Eso ya no sería «tal como está escrita».

---

### 5. Al terminar: devolver la laptop a la casa [no está en la página]

**Ubuntu**:
```bash
cd ~/dojo/ip8 && docker compose -p despacho down     # libera la GPU y el 4000 (los volúmenes despacho_* se quedan)
pkill -f "vllm serve" || true                        # si quedó algún vLLM de IA 7
```
**Mac**:
```bash
ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh subir'
docker compose -p dojo-vigilancia start
```
**PowerShell admin**:
```powershell
Enable-ScheduledTask -TaskName Dojo-Casa-Arranque
```
Opcional, para recuperar disco: `docker image rm vllm/vllm-openai:v0.34.0` en WSL, `rm -rf ~/dojo/ip8/servidor/usb/despacho-v1-gpu`, y en la Mac borrar `fabrica/cache` y `fabrica/paquetes/despacho-v1-gpu`.

---

### 6. Supuestos que estas corridas confirman o cambian

**IA Privada 7**:
- `PROGRAMA_GIB = 1.5` y `UTIL = 0.90` (`pipeline/elegir.py`) → `Available KV cache memory` y `GPU KV cache size` del log real contra **1.42 GiB / 10,318 tokens**. Si cambia, se tocan:
  - el precálculo `tu-gpu`;
  - la nota de `comandos[0]`;
  - el plan de gpu-casa: sección 4 (líneas ≈ 100 y 970) y `UTIL` de A6;
  - la de IA Privada 8 (10,318 en la nota de `comandos[8]`).
- La RTX 2060 de laptop reporta `6144` MiB y `7.5` en nvidia-smi dentro de WSL, y `elegir.py` sin `--muestra` llega al mismo 4B AWQ con `--dtype half`.
- vLLM **0.34.0 por pip** se instala en Ubuntu 24.04 de WSL con el driver ≥ 580. En Turing con `--dtype half`, arranca y elige solo un backend de atención que no es FlashAttention 2. Escribe cuál fue.
- `python3 -m venv` funciona sin `python3.12-venv`. **Probable que no**: entonces hay que sumarlo a la página.
- `--reasoning-parser qwen3` y `--default-chat-template-kwargs '{"enable_thinking": false}'` se aceptan en 0.34.0.
- Con mirrored, la Mac llega al sshd de WSL por la IP de la laptop, y el túnel 8300 llega al vLLM en `127.0.0.1:8000`. El Prometheus en Docker Desktop lo lee por `host.docker.internal:8300`.
- `/metrics` de vLLM no pide llave y publica `vllm:cache_config_info` con `num_gpu_blocks` (lo exige `verificar.py gpu`, l. 370).
- **Preemptions reales** con 6 × ≈ 3,500 tokens y `max-num-seqs 2`. Puede que salgan 0 (ver 7.6). Que la alerta MemoriaDelMotor reaccione: **no**, con `job="vllm-chat"`.
- Los textos de los 2 OOM: «To serve at least one request…» con `--max-model-len 32768`, y CUDA OOM al cargar los 5.68 GiB del 8B AWQ.
- Lo de A2 se puede volver a correr encima: el `sed` + `service ssh start` contra `ssh.socket`, y `New-NetFirewallHyperVRule` con el nombre ya usado.
- `<usuario>@<IP>` sin `-i` contra un sshd solo con llave.
- La pantalla en la NVIDIA no se come tanta VRAM como para que 0.9 falle (el «ojo» de la página).

**IA Privada 8**:
- La imagen `vllm/vllm-openai:v0.34.0` (CUDA 13.0.3) corre con el driver de Windows ≥ 580 dentro de Docker en WSL, con `gpus: all` + `ipc: host` en compose.
- `docker run --rm --gpus all ubuntu:24.04 nvidia-smi …` da la misma línea que lee `variante_gpu.py`.
- `empacar.py v1-gpu --pila pila-gpu` da un MANIFIESTO `linux/amd64` con cada archivo de `modelos/gpu/` y su sha256. Mide **≈ 13.7 GB + RAG**; vLLM pesa 10,037 MB.
- El RAG se construye para amd64 con emulación en la Mac (cuánto tarda) y su reranker sirve en amd64 (el «ojo» de `model_qint8_arm64.onnx`).
- Un disco exFAT copiado desde macOS no mete `._*` ni `.DS_Store`, porque `revisar` los rechaza. Y el disco se ve en WSL como `/mnt/<letra>` (la página dice `/media/...`).
- En Linux (`EN_EL_SERVIDOR`), `instalar.py` habla con el Docker local y la pila publica 4000, 9932, 9090 y 9093. La firma Ed25519 se verifica con el OpenSSL 3.0 de Ubuntu.
- `docker load` de ≈ 10 GB en WSL: cuánto tarda y cuánto disco ocupa.
- vLLM arranca desde `/modelos/gpu` con `HF_HUB_OFFLINE=1` en la red interna `pila`, sin ir a Hugging Face, y no hay líneas de «usage stats».
- El motor queda sano dentro de los **300 s** de `pila.esperar` (riesgo: la primera vez puede tardar más).
- `GPU KV cache size` real contra 10,318.
- `sin_salida.py` da `ok` en WSL, aunque la laptop sí tenga internet (las redes de la pila son internas).
- La revisión del sha256 en WSL: la Mac midió 1.10 GB/s; anota la de la laptop.

---

### 7. Cuántos pasos y cuánto tiempo

| | Pasos pendientes (`salida: null`) | Con la laptop | Preparación en la Mac |
|---|---|---|---|
| IA Privada 7 | 8 (`comandos[7]`–`[14]`), de 7.1 a 7.8 | ≈ 45–75 min (estimado) | `probar.sh` ≈ 25 min |
| IA Privada 8 | 6 (`comandos[4]`–`[9]`); 5 corren en la laptop/Mac, el `[9]` (rentada) no aplica | ≈ 1 h 30 – 2 h 30 (estimado; lo largo es bajar ≈ 13 GB, el RAG amd64 con emulación y mover 13.7 GB por disco) | `probar.sh` ≈ 35 min |
| Liberar y devolver la laptop (secciones 2 y 5) | — | ≈ 10 min | — |

**Total**: ≈ 3 a 4 h 30 min de reloj (estimado), casi todo esperando descargas y copias. Cabe en una ventana si se hace en dos tandas: IA 7 un día, IA 8 otro. Así lo pide la regla de tamaño del plan (sección 6: «el cierre de IA Privada 8 … de las más pesadas»).

## Al terminar todo

- Cada estación deja su `laptop.log` (y lo que pide su último paso) en una sesión de Claude Code que la corre y la publica; las páginas dejan de decir «Salida pendiente».
- Lo que queda para la rama B: el modelo de A4 en `~/dojo-a4/modelo/` (`model.onnx` con opset 13, `labels.json`, `preprocesado.json`, `paridad.json`, `export.json`), que la estación B2 lleva a la Jetson. No va a git.
- Lo que queda para Arma tu servidor: el `bench.txt` de A5 (la primera medición de una RTX 2060 de laptop en `llama-bench`), que entra al simulador 02 como un dato aparte, con su etiqueta (plan, sección 6, «Cifras a Arma tu servidor»).
- Si la laptop se queda como servidor de la casa (A8), regresa la tarea `Dojo-Casa-Arranque` y la casa después de los cierres de IA Privada (su sección 5).
