# Dojo · IA en el borde · Estación 1: Conoce la caja

Un mini-proyecto para practicar la primera estación de «IA en el borde»: conocer la Jetson Nano de 4 GB de un JetBot y dejarla **exactamente** como la piden las estaciones 2 a 8. Eso es: JetPack 4.6.x (L4T R32.7.x, con TensorRT 8.2); tu propio usuario con tu llave de la Mac y nadie entrando con «jetbot/jetbot»; el SSH solo con llave; sin escritorio gráfico (la memoria es de 4 GB y la comparten CPU y GPU); el modo de energía MAXN; y 5 minutos de carga que muestren si la fuente aguanta.

En la Mac escribes la ficha de **tu** Jetson a partir de lo que leen sus scripts (`pipeline/ficha.py`), la lectura de `tegrastats` de la prueba de carga (`pipeline/tegra.py`) y la revisión criterio por criterio (`pipeline/revisar.py`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/conoce/

## Dónde corre

- **En la Jetson (Ubuntu 18.04, Python 3.6):** `jetson/leer-jetson.py` y `jetson/carga.py` (solo leen y miden; con `sudo`), y `jetson/usuario.sh` (una vez: tu usuario, tu llave y el SSH solo con llave). Llegan a `~/dojo/jetson/` con `scp`.
- **En tu Mac:** Python 3.10 o más nuevo, sin paquetes; `mac/grabar-sd.sh` (graba la microSD), `mac/consola-serie.sh` (la primera vez, sin monitor) y `mac/probar-ssh.sh` (la prueba desde la Mac). Docker, solo para probar los scripts de la Jetson con Python 3.6 (`python:3.6-slim`).
- Mientras no traigas lo tuyo, `entrada/` tiene **MUESTRAS** del laboratorio. No son de ninguna Jetson: tienen la forma exacta de una captura real, y lo dicen en su primera línea.

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Jetson, en orden

1. **Mírala** y llena `entrada/a-mano.json`: el kit, la etiqueta de la tarjeta (945-13450-0000-**100** es B01, con dos conectores de cámara; -**000** es A02, con uno), la cámara, la fuente, el jumper J48 y la microSD. `CLAUDE.md`, «La identificación», dice dónde se ve cada cosa.
2. **¿Qué trae?** Si arranca, entra y corre `head -1 /etc/nv_tegra_release`. Si dice `R32 (release), REVISION: 7.x`, ya es JetPack 4.6.x. Si dice `REVISION: 5.0` (la imagen del JetBot, JetPack 4.5) o no arranca, se graba (paso 3).
3. **Graba la microSD** en la Mac: baja `jetson-nano-jp461-sd-card-image.zip` (6.56 GB) de https://developer.nvidia.com/jetson-nano-sd-card-image y `bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip` (revisa la imagen y te dice qué disco), luego con `diskN` al final (graba). **Borra toda la microSD.**
4. **La primera vez, sin monitor:** barril de 5 V 4 A con el jumper J48 puesto, cable micro-USB de datos a la Mac, `bash mac/consola-serie.sh`, y la configuración inicial: idioma, zona, **tu usuario** (no `jetbot` ni `nvidia`) con tu contraseña, red por cable.
5. **Tu llave y el SSH:** `ssh-keygen -t ed25519 -f ~/.ssh/jetson-dojo` en la Mac, el bloque `Host jetson-dojo` en `~/.ssh/config`, copiar `jetson/` y la `.pub` a `~/dojo/` de la Jetson, `sudo bash ~/dojo/jetson/usuario.sh <tu-usuario> ~/dojo/jetson-dojo.pub` y `bash mac/probar-ssh.sh jetson-dojo`.
6. **Sin escritorio:** `leer-jetson.py --salida ~/dojo/antes-crudo.txt`, `sudo systemctl set-default multi-user.target`, `sudo reboot`, y `leer-jetson.py` otra vez.
7. **La energía:** `sudo nvpmodel -q` (MAXN = 0) y `sudo python3 ~/dojo/jetson/carga.py 5` (≈ 6.5 min).
8. Trae las capturas a `entrada/` con `scp` y en la Mac:

```bash
python3 pipeline/ficha.py && python3 pipeline/tegra.py && python3 pipeline/revisar.py
python3 verificar.py
```

Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página y en `GUION.md`.

## Qué hay aquí

| | |
|---|---|
| `jetson/leer-jetson.py`, `jetson/carga.py` | Leen la Jetson y la miden. Python 3.6, sin paquetes. Dejan `~/dojo/jetson-crudo.txt` y `~/dojo/carga-crudo.txt`. |
| `jetson/usuario.sh`, `jetson/sshd-dojo.conf` | Tu usuario, tu llave y el SSH solo con llave (OpenSSH 7.6: el bloque va hasta arriba de `/etc/ssh/sshd_config`). |
| `mac/grabar-sd.sh`, `mac/consola-serie.sh`, `mac/probar-ssh.sh` | Grabar la microSD, la consola serie de la primera vez y la prueba desde tu Mac. |
| `entrada/` | `a-mano.json` (lo que ves en la caja) y las capturas: MUESTRAS del laboratorio hasta que pongas las tuyas. `entrada/anteriores/`: capturas viejas. |
| `mundo/` | `comun.py`, `catalogo.json` (L4T → JetPack → TensorRT, con sus fuentes), las 16 muestras (7 de la Jetson, 3 de carga, 3 de la Mac, 3 a mano), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente. |
| `pipeline/ficha.py`, `pipeline/tegra.py`, `pipeline/revisar.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

JetPack 4.6.1 (L4T R32.7.1, la última imagen de microSD de la Jetson Nano; 4.6.2 a 4.6.6 llegan por `apt` desde `repo.download.nvidia.com`, `r32.7`), TensorRT 8.2.1, CUDA 10.2, Ubuntu 18.04 con Python 3.6.9 y OpenSSH 7.6p1. Los scripts de la Jetson se probaron en la Mac con `python:3.6-slim` (Python 3.6.15, aarch64) en Docker.

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas de `mundo/muestras/` las escribió el kit. Los formatos de `nv_tegra_release`, `tegrastats`, `nvpmodel` y del kernel siguen los que publica NVIDIA (fuentes en `mundo/muestras/LEEME.md`). JetBot es un proyecto abierto de NVIDIA (NVIDIA-AI-IOT/jetbot).
