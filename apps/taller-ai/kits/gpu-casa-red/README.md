# Dojo · Tu GPU en casa · Estación 8: Tu GPU para toda la casa

Un mini-proyecto para practicar la octava estación de «Tu GPU en casa». Hasta la estación 7, tu Mac usaba la GPU de la laptop por un **túnel de SSH**: solo tu Mac, y solo mientras el túnel estaba abierto. Aquí la laptop pasa a ser **el servidor de la casa**. Cualquier equipo de tu red le pregunta al modelo con su **llave**, a través de un **gateway** (LiteLLM, el mismo de IA Privada 4). Tu Mac lo vigila con **Prometheus** (el de IA Privada 7). Y **todo vuelve a arrancar solo después de un corte de luz**. Nada queda expuesto a internet: las puertas se abren solo en la red **Privada** de tu casa, y el router no reenvía nada.

Lo nuevo de esta estación son cuatro cosas, y ninguna es reconstruir lo que ya existe:

- **Pasar del túnel a la red local.** En Windows 11, WSL en modo *mirrored* (la red de Ubuntu es la misma de Windows) más una regla del firewall de Hyper-V. En Windows 10, reenvío de puertos (`netsh interface portproxy`) más una regla del firewall de Windows.
- **La regla del firewall solo para la red privada.** Perfil **Private** y solo desde tu subred: en el Wi-Fi de un café, las puertas se cierran solas.
- **El token.** Una llave para el aula, otra para Prometheus y un token para las métricas de la GPU. La **maestra** del gateway nunca sale de la laptop.
- **El arranque después de un corte de luz.** La opción del BIOS «prender al volver la corriente», si existe. Si no, alguien aprieta el botón. Después, Windows inicia sesión solo (Autologon), una tarea programada arranca Ubuntu, Docker levanta lo que tenía arriba (`restart: unless-stopped`) y la pantalla se bloquea.

En tu Mac escribes cuatro programas:

- `pipeline/plan.py`: con lo que decidieron las estaciones 6 y 7, qué motor y con cuántos lugares, y en qué dirección se publica cada servicio → `plan.json`, `plan.md` y `casa/casa.env` (lo que lee `docker compose` en la laptop).
- `pipeline/puertas.py`: lee quién escucha en Ubuntu, el firewall y el perfil de red de Windows, y lo que vio tu Mac; dice qué alcanza cada puerto y si las dos vistas coinciden → `puertas.json` y `puertas.md`.
- `pipeline/arranque.py`: junta lo que vio tu Mac durante el simulacro del apagón con lo que anotó la laptop al arrancar (dos relojes, con su desfase) y saca la línea de tiempo → `arranque.json` y `arranque.md`.
- `pipeline/informe.py`: la carga por el túnel contra la carga por la red, y el veredicto con el criterio → `informe.json` y `informe.md`.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/red/

## Dónde corre

- **En tu Mac:** Python 3.11 o más nuevo (solo la biblioteca estándar: no hay venv), Docker Desktop (Prometheus, y el ensayo) y `llama.cpp` de Homebrew para el ensayo. Ahí escribes y pruebas todo: `verificar.py` prueba tu código con entradas armadas a mano y con las MUESTRAS. `mac/ensayo.sh` levanta la casa ENTERA en tu Mac (el mismo `casa/compose.yaml`, con tu Mac haciendo de laptop): gateway, Postgres, métricas, llaves, sonda, carga, Prometheus y un simulacro de caída. Tarda ≈ 6 min.
- **En la laptop, dentro de WSL (Ubuntu), desde tu Mac por SSH:** `docker compose` con el motor de la estación 7, el gateway, su Postgres y las métricas. Pide la estación 2 (el alias `laptop-dojo` en `~/.ssh/config`, el sshd en el 2222), la 6 (`entrada/informe-a6.json`) y la 7 (`entrada/estable-a7.json`), con las imágenes y el GGUF ya bajados.
- **En Windows de la laptop, PowerShell como administrador:** `windows/red.ps1` (la red y el firewall) y `windows/arranque.ps1` (la tarea programada), más Autologon de Sysinternals y las horas activas de Windows Update. Es una vez, y son minutos.
- **El motor sigue solo en `127.0.0.1:8000` de la laptop.** No pide llave, así que nadie de la red le habla directo. Tu Mac llega a él por el túnel (puerto 8800) solo para medir la vara «directo».
- Mientras no traigas lo tuyo, `entrada/` trae **MUESTRAS** con la forma exacta de las reales: las decisiones de las estaciones 6 y 7, la red de Windows y de WSL, la sonda, la carga y el simulacro. No son de ninguna laptop: las escribió `hacer_muestras.py` con números inventados a propósito.

## Arranque (en la Mac)

```bash
brew install llama.cpp                                                  # el ensayo en tu Mac (llama-server)
open -a Docker                                                          # Docker Desktop arriba (Prometheus y el ensayo)
cp /ruta/a/gpu-casa-servir/informe.json entrada/informe-a6.json         # la decisión de la estación 6 (si no, se queda la MUESTRA)
cp /ruta/a/gpu-casa-calor/estable.json entrada/estable-a7.json          # la de la estación 7 (ídem)
mkdir -p modelos && cp /ruta/a/gpu-casa-calor/modelos/Qwen3-4B-Q4_K_M.gguf modelos/   # o: bash laptop/bajar.sh q4 (≈ 2.5 GB)
python3 verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con la laptop (cuando `verificar.py` llegue a `mac` en verde)

El orden importa: primero lo de adentro (Ubuntu), después las puertas (Windows), después lo que mira tu Mac, y al final el apagón. Cada paso dice en qué máquina va.

```bash
# Mac: el plan y el kit a la laptop (~/dojo/casa; los .ps1 también a C:\dojo-casa)
python3 pipeline/plan.py
bash mac/traer.sh kit
# Mac → laptop: secretos, arriba, llaves y estado (la primera vez, ≈ 3 min: Postgres y las migraciones del gateway)
ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh secretos && bash ~/dojo/casa/laptop/casa.sh subir && bash ~/dojo/casa/laptop/casa.sh llaves && bash ~/dojo/casa/laptop/casa.sh estado'
```

En Windows de la laptop, PowerShell **como administrador** (clic derecho → Ejecutar como administrador):

```powershell
powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion leer       # qué modo, qué red, qué perfil, qué reglas
powershell -ExecutionPolicy Bypass -File C:\dojo-casa\red.ps1 -Accion abrir      # la regla Dojo-Casa: 4000 y 9400, solo Private, solo tu subred
powershell -ExecutionPolicy Bypass -File C:\dojo-casa\arranque.ps1 -Accion instalar   # la tarea Dojo-Casa-Arranque y .wslconfig
```

Y de vuelta en la Mac:

```bash
bash mac/traer.sh red && bash mac/traer.sh estado && bash mac/traer.sh llaves   # red-windows.txt, red-wsl.txt y las 3 llaves de la Mac
bash mac/traer.sh sonda                                                         # tu Mac toca cada puerto → entrada/sonda.json
bash mac/traer.sh vigilar                                                       # Prometheus en tu Mac: http://127.0.0.1:9980
python3 pipeline/puertas.py
bash mac/carga.sh && python3 pipeline/informe.py                                # calentar y directo, calentar y red, fila (≈ 6 min)
bash mac/apagon.sh                                                              # el simulacro: jalas el cable (≈ 10 min)
bash mac/apagon.sh traer && python3 pipeline/arranque.py && python3 pipeline/informe.py && python3 verificar.py
```

`mac/apagon.sh` te va diciendo qué hacer (desconectar el cable, esperar, conectar, apretar el botón si hace falta) y anota lo que ve tu Mac cada 5 s. Al arrancar, la laptop anota su lado en `~/dojo/casa/arranques/`. Los tiempos son estimaciones del kit: la primera corrida real los confirma.

**El criterio no se toca después de medir.** `CRITERIO.md` y las cifras de `caso.env` (`PUERTAS`, `TTFT_P95_MS`, `SOBRECOSTO_MS`, `ERRORES_MAX`, `ARRANQUE_MAX_MIN`, `ARRANQUE_MINIMO`) se fijaron antes de medir, y `carga.json` y el simulacro guardan su huella (sha256). Si cambias el criterio, vuelves a medir todo.

**Internet, nada.** Ningún puerto se reenvía en el router. La sonda vive en tu casa, así que no puede probar eso: lo revisas en la página del router (ningún *port forwarding*, UPnP apagado) y con el celular **en datos móviles** (`http://<la IP pública de tu casa>:4000` no contesta). Lo anotas en la bitácora.

## Qué hay aquí

| | |
|---|---|
| `casa/compose.yaml` | Lo que corre en la laptop: el motor (perfil `llama` o `vllm`, el de la estación 7), el gateway, su Postgres y las métricas. Todos con `restart: unless-stopped`. Cada puerto se publica en la dirección que decidió `plan.py` (`casa/casa.env`). |
| `casa/gateway.yaml` | El gateway: un modelo, `aula`, que va al motor. La maestra y la base de datos se leen de variables (`os.environ/`), y `/metrics` pide llave. |
| `laptop/casa.sh` | En la laptop: `secretos` (la maestra, Postgres y el token de métricas, solo una vez), `subir`, `llaves`, `estado` y `bajar`. |
| `laptop/llaves.py` | Crea las llaves `aula` (solo el modelo `aula`, con tope por minuto), `profe` y `prometheus` (solo lee las métricas) con la maestra, en la laptop. |
| `laptop/metricas.py` | El exportador de la GPU (lo que dice `nvidia-smi`) y del motor, en el 9400, con token. |
| `laptop/al-arrancar.sh` | Lo que corre la tarea programada al iniciar sesión: anota la hora en que arrancó Windows (y si se apagó de golpe), espera a Docker, al motor y al gateway → `~/dojo/casa/arranques/`. Se queda vivo para que WSL no apague Ubuntu. |
| `laptop/bajar.sh` | Baja el GGUF fijado en `caso.env` y revisa tamaño y sha256. |
| `windows/red.ps1` | `leer`, `abrir` o `cerrar`: el modo de red de WSL, el perfil de la red de Windows, la regla `Dojo-Casa` (Hyper-V en *mirrored*, Windows con *portproxy* en NAT) → `C:\dojo-casa\red.txt`. ASCII a propósito (PowerShell 5.1). |
| `windows/arranque.ps1`, `windows/al-iniciar.ps1` | `leer`, `instalar` o `quitar` la tarea `Dojo-Casa-Arranque` (al iniciar sesión), `.wslconfig` para que WSL no se duerma, y la lectura de Autologon, las horas activas y la energía. `al-iniciar.ps1` es lo que corre la tarea: arranca Ubuntu, rehace el reenvío en NAT y bloquea la pantalla. |
| `mac/traer.sh` | `kit`, `red`, `estado`, `llaves`, `sonda` y `vigilar`. Lo de la laptop llega a `entrada/` (lo viejo, a `entrada/anteriores/`). |
| `mac/carga.sh`, `mac/apagon.sh` | La carga del aula (calentar y directo, calentar y red, y la fila) → `entrada/carga.json` · el simulacro del corte de luz → `entrada/apagon/`. |
| `mac/prometheus/` | Prometheus en tu Mac, solo en `127.0.0.1:9980`: lee el gateway y la laptop con sus llaves, y avisa si la laptop se apaga, el motor se cae, la GPU se calienta o la fila crece. |
| `mac/ensayo.sh` | La casa entera en tu Mac (≈ 6 min) → `corridas/mac-ensayo/`. |
| `entrada/` | `informe-a6.json`, `estable-a7.json`, `red-windows.txt`, `red-wsl.txt`, `sonda.json`, `carga.json` y `apagon/` (`mac.txt` y `laptop.txt`). Vienen MUESTRAS. `entrada/anteriores/` guarda las viejas. |
| `mundo/` | `comun.py`, `aula.py` (la carga), `sonda.py` (tu Mac toca cada puerta), `simulacro.py` (el apagón), `preguntas.json` (las 48 de la estación 6), las muestras (con cuatro que salen mal), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Las imágenes, las puertas, las llaves, la carga y el criterio. Cada número dice su fuente, y los marcados `[supuesto]` los confirma tu corrida. |
| `CRITERIO.md` | Qué es «lista para la casa», escrito antes de medir, y lo que el criterio no mide. |
| `pipeline/` | Lo que escribes: `plan.py`, `puertas.py`, `arranque.py` e `informe.py`. |
| `secretos/`, `modelos/`, `corridas/`, `plan.*`, `puertas.*`, `arranque.*`, `informe.*`, `casa/casa.env` | Lo que escriben los scripts. Nunca va al repositorio. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

LiteLLM proxy 1.111.0 (imagen única `ghcr.io/berriai/litellm:v1.111.0`, corre sin root), Postgres 17 (`postgres:17-alpine`), Prometheus 3.16.0 (`prom/prometheus:v3.16.0`), Python 3.12 en la imagen de las métricas. Los motores de la estación 6 son vLLM 0.35.0 y llama.cpp v1.1.1 (`server-cuda12`). En Windows: WSL 2.x de la Microsoft Store. El modo *mirrored* pide Windows 11 22H2 o más nuevo; en Windows 10 va el modo NAT con `portproxy`. Las reglas `New-NetFirewallHyperVRule` son del módulo NetSecurity de Windows 11. Autologon es el de Sysinternals (su página, del 2026-12-09). En la Mac: Python 3.14, Docker 29.2 con Compose 5.0 y llama.cpp 1.1.0 de Homebrew (build 12774).

## Créditos

Qwen3 es de Alibaba Cloud (licencia Apache 2.0). LiteLLM es de BerriAI (licencia MIT). Prometheus es de la CNCF (Apache 2.0). El laboratorio, sus preguntas y sus laptops son ficticios. Las muestras de `mundo/muestras/` las escribió `hacer_muestras.py`.
