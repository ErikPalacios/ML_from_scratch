# Dojo · Tu GPU en casa · Estación 2: WSL2, Docker y la GPU dentro del contenedor

Un mini-proyecto para practicar la segunda estación de «Tu GPU en casa»: dejar una laptop con GPU NVIDIA y Windows **exactamente** como la piden IA Privada 7 y 8. Eso es: el driver de NVIDIA en Windows (rama 580 o más nueva) y ninguno dentro de Linux; WSL2 con Ubuntu 24.04; Docker Engine con el NVIDIA Container Toolkit; `nvidia-smi` respondiendo dentro de un contenedor; tu Mac entrando por SSH con una llave, al puerto 2222; WSL que no se apaga y la laptop que no se duerme; y 5 minutos de carga con la temperatura anotada.

En la Mac escribes la receta de **tu** laptop a partir de la ficha de la estación 1 (`pipeline/receta.py`): qué se hace, en qué máquina, con qué comando exacto, y el `.wslconfig`. También escribes la auditoría (`pipeline/revisar.py`), que lee lo que dejaron los scripts de la laptop y te dice criterio por criterio qué está y qué falta, y la primera lectura de calor (`pipeline/calor.py`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/entorno/

## Dónde corre

- **En la laptop, con Windows (PowerShell):** el driver de NVIDIA, `wsl --install` y `windows/preparar-windows.ps1` (como administrador). Este último escribe el `.wslconfig`, abre el puerto del SSH en el firewall y quita la suspensión conectada a la corriente.
- **En la laptop, dentro de WSL (Ubuntu):** `wsl/sshd.sh` (una vez, desde la terminal de Ubuntu). Lo demás (`wsl/instalar.sh`, `wsl/revisar-entorno.sh`, `wsl/carga.sh`) lo lanzas desde la Mac por SSH.
- **En tu Mac:** Python 3.10 o más nuevo, sin paquetes, y `mac/probar-ssh.sh`. Mientras no traigas lo tuyo, `entrada/` tiene **MUESTRAS** del laboratorio. No son de ninguna laptop: tienen la forma exacta de una captura real.

## Arranque (en la Mac)

```bash
cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # la ficha de la estación 1 (si no la tienes, se queda la MUESTRA)
python3 verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop

No lo copies de aquí: tu receta (`python3 pipeline/receta.py` → `receta/RECETA.md`) trae los comandos de **tu** laptop, en orden, con tu red (mirrored o NAT), tu driver y tu `.wslconfig`. En resumen:

1. El driver de NVIDIA, en Windows, a la rama 580 o más nueva (si tu ficha dice que falta).
2. `wsl --install -d Ubuntu-24.04` en PowerShell como administrador, y el kit descargado en Descargas.
3. Tu llave en la Mac: `ssh-keygen -t ed25519 -f ~/.ssh/laptop-dojo`. La `.pub` viaja a la carpeta Descargas de la laptop.
4. `windows\preparar-windows.ps1` como administrador, y `wsl --shutdown`.
5. `wsl/sshd.sh` en Ubuntu: el sshd en el puerto 2222, solo con llave.
6. (Solo Windows 10, red NAT) `windows\reenvio.ps1`, cada vez que arranca WSL.
7. Desde la Mac, por SSH: `instalar.sh`, `revisar-entorno.sh`, `probar-ssh.sh` y `carga.sh`, y traes las tres capturas a `entrada/`.

```bash
python3 pipeline/revisar.py && python3 pipeline/calor.py
python3 verificar.py
```

**Si la laptop se reinicia** (un apagón, Windows Update), WSL no arranca solo: alguien tiene que iniciar sesión en Windows y abrir Ubuntu una vez, o correr `wsl -d Ubuntu-24.04 --exec true` en PowerShell. Después sigue prendido, porque así lo deja `instanceIdleTimeout=-1`.

## Qué hay aquí

| | |
|---|---|
| `windows/preparar-windows.ps1`, `windows/reenvio.ps1` | Los scripts de Windows. En ASCII a propósito (Windows PowerShell 5.1). |
| `wsl/sshd.sh`, `wsl/sshd-dojo.conf`, `wsl/instalar.sh`, `wsl/revisar-entorno.sh`, `wsl/carga.sh` | Los scripts de Ubuntu. Con saltos de línea de Linux (LF). |
| `mac/probar-ssh.sh` | La prueba desde tu Mac: SSH, la GPU, el túnel y 2 minutos sin nadie. |
| `entrada/` | La ficha de la estación 1 y las tres capturas: MUESTRAS del laboratorio hasta que pongas las tuyas. `entrada/anteriores/`: capturas viejas. |
| `mundo/` | `comun.py`, las 19 muestras (6 fichas, 7 capturas del entorno, 3 de la Mac, 3 de calor), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente. |
| `pipeline/receta.py`, `pipeline/revisar.py`, `pipeline/calor.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

Docker Engine 29.10.2 (`5:29.10.2-1~ubuntu.24.04~noble`), NVIDIA Container Toolkit 1.20.2, Ubuntu 24.04, la imagen de carga `nvcr.io/nvidia/k8s/cuda-sample:nbody` (CUDA 11.7.1) y el driver Game Ready 621.47 para RTX 2060 de laptop. `instalar.sh` fija las dos primeras; si ya hay una más nueva, cambia `DOCKER_VERSION` y `NVIDIA_CONTAINER_TOOLKIT_VERSION` arriba del script.

## Créditos

El laboratorio y sus laptops son ficticios; las capturas de `mundo/muestras/` las escribió el kit. La carga es `nbody`, de los ejemplos de CUDA de NVIDIA (imagen pública en nvcr.io).
