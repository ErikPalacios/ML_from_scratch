# Dojo · Tu GPU en casa · Estación 7: Calor y throttling

Un mini-proyecto para practicar la séptima estación de «Tu GPU en casa». En la estación 6 mediste, en frío y en unos minutos, a cuántas personas atiende la laptop. Una clase dura más: aquí la pones a trabajar **20 minutos sin pausa** con la carga del aula y ves qué pasa cuando se calienta. Una GPU de laptop que se calienta (o que llega a su límite de potencia) **baja su reloj** para protegerse (*throttling*, «estrangularse»), y con el reloj bajan los tokens por segundo. Un registrador en la laptop anota cada segundo, con un solo reloj, lo que dice `nvidia-smi.exe` de Windows (temperatura, reloj, potencia, los motivos de freno) y el contador de tokens del motor. Con eso sacas la curva de tokens/s contra minutos y contra temperatura, intentas cambiar el límite de potencia (y ves por qué en una laptop no se deja), cambias lo que **sí** se puede cambiar y, con un **criterio escrito antes de medir** (`CRITERIO.md`), eliges la configuración estable que usa la estación 8.

En tu Mac escribes tres programas:

- `pipeline/curva.py`: lee los registros de la laptop, decodifica los motivos de freno y saca los tokens/s a los 10 s, en el minuto 1, el 10 y el 20 → `curva.json` y `curva.md`.
- `pipeline/grafica.py`: la curva en un SVG, sin matplotlib (solo texto) → `curva.svg`.
- `pipeline/estable.py`: lee el intento de cambiar el límite de potencia y juzga las corridas con el criterio → `estable.json` y `estable.md`.

En la laptop corren tres scripts: `laptop/registrador.sh` (el que anota cada segundo), `laptop/motor.sh` (arranca y para el motor) y `laptop/bajar.sh` (el GGUF, si no lo tienes de la estación 6). No los lanzas a mano: `mac/calor.sh` lo hace desde tu Mac. En Windows corre uno: `windows/pl.ps1` (el intento de cambiar el límite de potencia, como administrador).

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/calor/

## Dónde corre

- **En tu Mac:** Python 3.11 o más nuevo (solo la biblioteca estándar: no hay venv) y `llama.cpp` de Homebrew para el ensayo. Ahí escribes y pruebas todo: `verificar.py` prueba tu código con registros armados a mano y con las MUESTRAS, y `mac/ensayo.sh` hace en chico el camino del contador: el GGUF en la GPU de tu Mac, el registrador en modo «sin sensores» y 4 personas a la vez durante 90 s (≈ 2 min).
- **En la laptop, dentro de WSL (Ubuntu), desde tu Mac por SSH:** el motor que eligió la estación 6 (en un contenedor) y el registrador. Pide la estación 2 (el alias `laptop-dojo` en `~/.ssh/config`) y la 6 (`entrada/informe-a6.json`: su `informe.json`; las imágenes y el modelo ya bajados).
- **En Windows de la laptop, como administrador:** `windows/pl.ps1`, una vez (segundos).
- **El motor escucha solo en `127.0.0.1:8000` de la laptop.** Tu Mac llega por un túnel de SSH (su puerto 8700 → el 8000 de la laptop).
- Mientras no traigas lo tuyo, `entrada/` trae **MUESTRAS**: la decisión de la estación 6, un intento de `-pl` y 3 registros de 20 minutos con la forma exacta de los reales. No son de ninguna laptop: los escribió un modelo térmico inventado a propósito.

## Arranque (en la Mac)

```bash
brew install llama.cpp                                                        # el ensayo en tu Mac (llama-server)
cp /ruta/a/gpu-casa-servir/informe.json entrada/informe-a6.json               # la decisión de tu estación 6 (si no, se queda la MUESTRA)
mkdir -p modelos && cp /ruta/a/gpu-casa-servir/modelos/Qwen3-4B-Q4_K_M.gguf modelos/   # si lo tienes de la estación 6
bash laptop/bajar.sh q4                                                       # si no: ≈ 2.5 GB, una vez (revisa tamaño y sha256)
python3 verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop (cuando `verificar.py` llegue a `mac` en verde)

```bash
ssh laptop-dojo 'mkdir -p ~/dojo/calor/modelos'
tar -czf - caso.env laptop windows | ssh laptop-dojo 'tar -xzf - -C ~/dojo/calor'
ssh laptop-dojo 'cp ~/dojo/servir/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/calor/modelos/ 2>/dev/null || bash ~/dojo/calor/laptop/bajar.sh q4'
```

En Windows de la laptop, PowerShell **como administrador** (clic derecho → Ejecutar como administrador), una vez:

```powershell
powershell -ExecutionPolicy Bypass -File \\wsl.localhost\Ubuntu-24.04\home\<tu-usuario>\dojo\calor\windows\pl.ps1
```

Y de vuelta en la Mac, las tres corridas (≈ 27 min cada una; entre una y otra, cambia la laptop como dice cada nota):

```bash
scp laptop-dojo:/mnt/c/dojo-calor/pl.txt entrada/pl.txt
caffeinate -i bash mac/calor.sh base "en la mesa, 25 °C"                  # como la dejó la estación 6
caffeinate -i bash mac/calor.sh ventilada "levantada 3 cm, 25 °C"         # la laptop levantada (o en una base con ventilador)
caffeinate -i bash mac/calor.sh ajustada "levantada, 4 a la vez, 25 °C"   # levantada y con menos personas a la vez
python3 pipeline/curva.py && python3 pipeline/grafica.py && python3 pipeline/estable.py && python3 verificar.py
```

`mac/calor.sh` arranca el motor y el registrador en la laptop, deja 30 s de reposo, abre el túnel, marca «carga» **en la laptop** (el mismo reloj que las lecturas), corre la carga del aula 20 minutos, marca «fin-carga», para el motor, registra 5 minutos más de enfriado y trae todo a `entrada/<corrida>/` (lo viejo se mueve a `entrada/anteriores/`). Los tiempos son estimaciones del kit; la primera corrida real los confirma. Cierra antes lo que use la GPU en Windows y deja la laptop conectada: sin batería, un jalón del cable apaga todo (si pasa, el registro guarda hasta ese segundo y la curva dice que se cortó). Anota en cada nota la temperatura del cuarto.

**El criterio no se toca después de medir.** `CRITERIO.md` y las cifras de `caso.env` (`RETENCION_MIN_PCT`, `TEMP_MAX_C`, `ERRORES_MAX`, `EMPATE_PCT`) se fijaron antes de la primera corrida; cada `carga.json` guarda su huella (sha256). Si cambias el criterio, vuelves a medir todo.

## Qué hay aquí

| | |
|---|---|
| `laptop/registrador.sh` | En la laptop: `empezar <corrida> <config> <a_la_vez> "nota"`, `marcar <fase>`, `parar` y `estado`. Cada segundo, una línea: el reloj de WSL, el contador de tokens, el de pasos y lo que dice `nvidia-smi.exe`. |
| `laptop/motor.sh` | En la laptop: `arrancar <motor>-<lugares> [corrida]` (`llama-8`, `llama-4`, `vllm-2`…), `parar` y `estado`. Un motor a la vez, en `127.0.0.1:8000`, con `/metrics`. |
| `laptop/bajar.sh` | Baja el GGUF fijado en `caso.env` y revisa su tamaño y sha256 (en la laptop y en la Mac). |
| `windows/pl.ps1` | En Windows, como administrador: el límite de potencia, las temperaturas de freno de la tarjeta y el intento de bajarlo 5 W con `nvidia-smi -pl` (desde Windows y desde WSL). Si se dejara, lo regresa. → `C:\dojo-calor\pl.txt`. |
| `mac/calor.sh`, `mac/ensayo.sh` | Una corrida larga de punta a punta desde tu Mac · el ensayo en tu Mac (`-np 4`, puerto 8601, 90 s) → `corridas/mac-ensayo/`. |
| `entrada/` | `informe-a6.json` (la decisión de la estación 6), `pl.txt` y una carpeta por corrida (`registro.txt`, `captura.txt`, `carga.json`): MUESTRAS hasta que pongas las tuyas. `entrada/anteriores/`: las viejas. |
| `mundo/` | `comun.py`, `sostenida.py` (la carga del aula sin pausa: te la damos hecha), `preguntas.json` (las 48 de la estación 6), las muestras (con dos registros que salen mal: un motor que se reinició y un apagón), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Las corridas, la duración, el muestreo, los contadores de cada motor y el criterio; cada número con su fuente; los `[supuesto]` los confirma tu corrida. |
| `CRITERIO.md` | El criterio de «estable» y de cuál configuración se queda, escrito antes de medir. |
| `pipeline/` | Lo que escribes: `curva.py`, `grafica.py` y `estable.py`. |
| `modelos/`, `registros/`, `corridas/`, `curva.*`, `estable.*` | Lo que bajan y escriben las corridas. |
| `verificar.py` / `romper.py` | Los 9 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

Los motores de la estación 6: vLLM 0.35.0 y llama.cpp v1.1.1 (imagen `server-cuda12` de GHCR), driver de NVIDIA de la rama 580 o más nueva; los nombres de los campos de `nvidia-smi` son los de su `--help-query-gpu` (el registrador pregunta si el driver conoce `clocks_event_reasons` o el nombre viejo, `clocks_throttle_reasons`). En la Mac: Python 3.14 y llama.cpp 1.1.0 de Homebrew (build 12774). Modelo: `Qwen/Qwen3-4B-GGUF` (Q4_K_M) en un commit fijo (`caso.env`).

## Créditos

Qwen3 es de Alibaba Cloud (licencia Apache 2.0). El laboratorio, sus preguntas y sus laptops son ficticios; los registros de `mundo/muestras/` los escribió un modelo térmico del kit.
