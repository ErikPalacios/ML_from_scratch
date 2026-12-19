# Corridas de Entreno en Windows (WSL2) · versión mínima

Hoja de corrida para el dueño, en su laptop con Windows. La fase 1 de `docs/plan-entreno.md` se construyó y se probó
solo en la Mac (macOS 26, Apple Silicon, ffmpeg 9.1 de Homebrew, uv 0.13). Todo lo de abajo está **[por medir]** en
WSL2: córrelo una vez, anota lo que salga en la columna «Salió» y, si algo truena, se arregla en la fase 2 antes de
seguir. La versión completa de esta hoja (con Docker Desktop y lo de los módulos siguientes) es de la fase 2.

## 0. Arranque

| # | Qué | Comando (en Ubuntu, WSL2) | Se espera | Salió |
|---|---|---|---|---|
| 0.1 | WSL2 con Ubuntu 24.04 | `wsl --install -d Ubuntu-24.04` (PowerShell como administrador) | Ubuntu abre y pide usuario | |
| 0.2 | Versión de WSL | `wsl --version` (PowerShell) | WSL 2.x | |
| 0.3 | Traer el kit a `~/` | el `git clone --sparse` de `docs/plan-entreno.md` («Entreno fase 1: lo que quedó») y `cp -r apps/taller-ai/kits/entreno ~/entreno` | la carpeta en `/home/…` | |
| 0.4 | El script | `bash instalar-wsl.sh` | instala ffmpeg, jq y uv; imprime sus versiones | |
| 0.5 | El script se niega en `/mnt/c` | `bash /mnt/c/…/entreno/instalar-wsl.sh` | dice que copies el kit a `~/` y sale con 1 | |
| 0.6 | ffmpeg de Ubuntu | `ffmpeg -version \| head -n 1` | 6.1.x en Ubuntu 24.04 | |
| 0.7 | ¿Trae `-display_rotation`? | lo imprime el script | «sabe escribir la rotación» | |
| 0.8 | Primer `hoy` | `source ~/.bashrc && uv run entreno hoy` | baja Python 3.12 y los paquetes, genera `mundo/` y enseña la tabla de la semana 0 | |
| 0.9 | Cuánto tardó 0.8 | `time uv run entreno hoy` (la primera vez) | ≈ 1 min en la Mac con internet | |

## 1. El mundo y los videos

| # | Qué | Comando | Se espera | Salió |
|---|---|---|---|---|
| 1.1 | Videos generados | `find mundo/subidas -name '*.mp4' \| wc -l` | ≈ 15 | |
| 1.2 | Rotación en los metadatos | `for f in mundo/subidas/*/*/*.mp4; do ffprobe -v error -show_streams -of json "$f" \| jq -c '.streams[0].side_data_list[0].rotation'; done` | algunos `90` o `-90`, los demás `null` | |
| 1.3 | drawtext | (no se ve en la Mac: su ffmpeg no lo trae) abre un video con `explorer.exe .` desde `mundo/subidas/…` | el cuadro que se mueve y, si Ubuntu trae drawtext, el id de la publicación arriba | |

## 2. La verificación completa

Desde la carpeta `apps/taller-ai` del repo (necesita `kits/entreno-solucion/`, que no va en el kit del alumno):

| # | Qué | Comando | Se espera | Salió |
|---|---|---|---|---|
| 2.1 | Todo de punta a punta | `python3 kits/entreno-solucion/probar.py` | `TODO BIEN` (vacía falla, con_bug falla, referencia pasa con 3 semillas, inspeccionar y predecir) | |
| 2.2 | Si algo falla | copia aquí las últimas 30 líneas | — | |

Puntos donde Linux puede dar distinto que la Mac (por eso la 2.1):

Desde el 2026-12-19 `probar.py` también corre en Ubuntu 24.04 dentro de Docker (bash, GNU findutils 4.9, ffmpeg 6.1) y
termina en `TODO BIEN`; eso cubre las herramientas de GNU, pero no WSL2 de verdad (el disco, `explorer.exe`, los
tiempos).

- **`find -size`**: la de GNU redondea el tamaño hacia arriba a la unidad y la de BSD (Mac) compara los bytes. Los
  ejercicios 06, 10 y el reto dejan los tamaños lejos de la orilla de 500 KB; la hoja lo enseña en la trampa 9.
- **`du`**: el ejercicio 08 y el reto piden KB con `du -sk`; lo esperado se calcula corriendo `du` en tu máquina, así
  que debe cuadrar en ext4.
- **`cp -R`**, **`find -empty -delete`**, **`ls -t`**: los usan el 09, el reto y el 01; iguales en GNU y BSD tal como
  están escritos (sin diagonal al final del origen de `cp`).
- **`sort` y `uniq -c`** (semana 1): las pruebas corren con `LC_ALL=C` y comparan sin espacios de sobra.
- **ffprobe 6.1 contra 9.1** (semana 5): el reto `ver` compara contra lo que diga el ffprobe de la máquina.

## 3. La semana 0 (Terminal I) a mano

| # | Qué | Se espera | Salió |
|---|---|---|---|
| 3.1 | `uv run entreno inspeccionar 01` y contestar | preguntas legibles, 2 intentos, «Todas bien» | |
| 3.2 | `uv run entreno predecir 02` | la salida tapada hasta escribir la tuya; racha al final | |
| 3.2b | Los mensajes de error del ejercicio 09 (`bash …/roto.sh`) | los de GNU, como los cita el enunciado («cp: -r not specified; omitting directory…») | |
| 3.3 | `uv run entreno bitacora "…"` | una entrada nueva en `BITACORA.md` | |
| 3.4 | Los 25–30 min del día | anota cuánto tardaste cada día y qué ejercicio se sintió largo o corto | |
| 3.5 | Claude Code en WSL2 | abrirlo en `~/entreno` y pedir una pista | da pista, no solución | |

## 4. La página local (`entreno ui`)

| # | Qué | Se espera | Salió |
|---|---|---|---|
| 4.1 | `uv run entreno ui` en `~/entreno` | se abre el navegador de Windows (con `wslview`, o `explorer.exe` si no está) en `http://127.0.0.1:8765/` | [por medir] |
| 4.2 | Si no se abrió: copiar la dirección al navegador de Windows | la página carga (WSL2 reenvía `127.0.0.1` a Windows) | [por medir] |
| 4.3 | Revisar, Inspeccionar y Predecir desde la página | lo mismo que en la terminal, y `uv run entreno hoy` lo refleja | [por medir] |
| 4.4 | «Abrir en VS Code» | abre el kit en VS Code con la extensión WSL (`code` dentro de Ubuntu) | [por medir] |
