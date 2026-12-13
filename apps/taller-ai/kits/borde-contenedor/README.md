# Dojo · IA en el borde · Estación 5: Un contenedor ARM64

Un mini-proyecto para practicar la quinta estación de «IA en el borde»: la banda de la cámara (la estación 3, con el engine de la estación 2 y el límite de memoria de la estación 4) se empaca en una **imagen** de Docker para la Jetson (linux/arm64), se construye en tu Mac, viaja a la Jetson (sin registro con `docker save | ssh | docker load`, y con tu propio registro, como lo haría una bodega con diez bandas) y corre en un **contenedor** con `--runtime nvidia`. El engine de TensorRT no va dentro de la imagen: se construye en el primer arranque y se guarda en un volumen; los siguientes arranques lo reusan.

En la Mac escribes tres cosas: la revisión de la imagen (`pipeline/imagen.py`), la comparación de los arranques (`pipeline/arranques.py`) y el sobrecosto del contenedor con su límite de memoria (`pipeline/contenedor.py`, que deja la `decision.json` de las estaciones 6 y 7). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/contenedor/

## Dónde corre

- **En tu Mac (Apple Silicon o Intel, con Docker Desktop):** la imagen se construye y se inspecciona aquí (`mac/`), con `docker buildx --platform linux/arm64`. También aquí: tu registro (`registry:3`), la copia de la imagen base y un **Docker 20.10 dentro de un contenedor** (`mac/viejo.sh`) que hace lo mismo que el Docker de la Jetson con tu imagen. Lo que sale de la Mac es **REAL**. Python 3.10 o más nuevo, sin paquetes, para `pipeline/`, `verificar.py` y `romper.py`.
- **En la Jetson (JetPack 4.6.1: L4T R32.7.1, Ubuntu 18.04, Docker 20.10, nvidia-docker2):** los scripts de `jetson/` (Python 3.6 y bash), en `~/dojo/contenedor/`: `preparar.sh` (solo revisa), `daemon_json.py` (el registro en `/etc/docker/daemon.json`, fusionando), `jalar.sh`, `correr.sh` (el `docker run` de la banda), `arranques.sh`, `sobrecosto.sh` y `muestrear.py`.
- Mientras no traigas lo tuyo, las capturas de la Jetson en `entrada/` son **MUESTRAS** (la primera línea dice «MUESTRA del kit»). Las de la Mac que trae el kit son REALES de la Mac donde se escribió (con la imagen `dojo-b5-banda`); las tuyas las reemplazan.

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts mac capturas     # imagen, arranques, contenedor y listo esperan tu código
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Mac y tu Jetson, en orden

Hace falta la estación 4 de «Tu GPU en casa» (el modelo en `~/dojo-a4/modelo/`), las estaciones 2 y 3 de esta rama en la Jetson y la decisión de la estación 4 (`~/dojo-b4/decision.json`). Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página.

```bash
cp ~/dojo-b4/decision.json entrada/estacion4/                        # Mac: lo que dejó libre la estación 4
bash mac/contexto.sh && bash mac/construir.sh && bash mac/inspeccionar.sh   # Mac: ≈ 2–4 min la primera vez
bash mac/respaldar-base.sh                                            # Mac: tu copia de l4t-base (≈ 250 MB)
bash mac/viejo.sh                                                     # Mac: el Docker 20.10 con tu imagen (≈ 3–5 min)
bash mac/llevar.sh && ssh jetson-dojo 'bash ~/dojo/contenedor/preparar.sh'
bash mac/mandar.sh                                                    # Mac → Jetson sin registro (minutos)
bash mac/registro.sh subir                                            # y con registro: la Jetson lo jala con jalar.sh
ssh -t jetson-dojo 'bash ~/dojo/contenedor/arranques.sh'              # ≈ 10–15 min: el primero construye el engine
ssh -t jetson-dojo 'bash ~/dojo/contenedor/sobrecosto.sh'             # ≈ 3 min: la banda fuera y dentro del contenedor
bash mac/traer.sh
python3 pipeline/imagen.py && python3 pipeline/arranques.py && python3 pipeline/contenedor.py
python3 verificar.py
```

## Qué hay aquí

| | |
|---|---|
| `imagen/` | La imagen: `Dockerfile` (la base por digest, apt y pip, el modelo, la cámara y el código, en ese orden), `.dockerignore`, `arranque.py` (el ENTRYPOINT: revisa la GPU, el contrato y el engine, lo construye o lo reusa, y lanza la banda) y `camara/`, las copias byte por byte de las estaciones 2, 3 y 4. |
| `mac/` | `contexto.sh`, `construir.sh`, `inspeccionar.sh`, `respaldar-base.sh`, `registro.sh`, `mandar.sh`, `viejo.sh`, `llevar.sh` y `traer.sh`. |
| `jetson/` | `preparar.sh`, `daemon_json.py`, `jalar.sh`, `correr.sh`, `arranques.sh`, `sobrecosto.sh` y `muestrear.py`. |
| `entrada/` | Las capturas: 6 de tu Mac (`construir`, `mac-arranque`, `mac-runtime`, `respaldo`, `registro`, `viejo`) y `imagen.json`; 7 de la Jetson (`preparar`, `mandar`, `jalar`, `arranque-1`, `arranque-2`, `arranque-sin-runtime`, `sobrecosto`); `estacion4/decision.json`. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, los `.csv` de montaje de JetPack 4.6.1 (`csv-jetpack461/`, su `LEEME.md` dice cuáles son reales), el `daemon.json` de fábrica, las muestras (el laboratorio y 4 variantes que salen mal a propósito), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` y `[por medir]` los confirma la primera corrida real. |
| `pipeline/imagen.py`, `arranques.py`, `contenedor.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 7 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-13)

En la Mac, de verdad: macOS 26 en un M4, Docker Desktop 29.2.0 (buildx 0.31.1), `docker:20.10.21-dind` (el Docker de Ubuntu 18.04) y `registry:3`, con la imagen base `nvcr.io/nvidia/l4t-base:r32.7.1` (digest `sha256:a374d816…`). La imagen se construyó, se inspeccionó, se arrancó sin GPU (para en «### alto» con el código 3), viajó al Docker 20.10 por `docker save` y por el registro, y se reconstruyó sin `nvcr.io` desde la copia de la base. El primer y el segundo arranque se probaron con una Jetson de mentira (sin GPU: una `libcudart` y un `tensorrt` falsos que construyen un engine falso). **La GPU, TensorRT, el runtime de NVIDIA, la cámara y la memoria de la Nano dentro de un contenedor no se corrieron para escribir este kit: están por probar en la Jetson** (las capturas de la Jetson son MUESTRAS).

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas MUESTRA las escribió el kit. JetPack, TensorRT, l4t-base y nvidia-container-runtime son de NVIDIA; Docker y `registry` (CNCF Distribution), de sus autores.
