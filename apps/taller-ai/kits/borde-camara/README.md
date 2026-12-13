# Dojo · IA en el borde · Estación 3: La cámara en tiempo real

Un mini-proyecto para practicar la tercera estación de «IA en el borde»: conectar la cámara CSI (una IMX219) a la Jetson Nano de 4 GB, armar la cadena de GStreamer de la cámara hasta Python, correr el engine FP16 de la estación 2 cuadro por cuadro, medir el FPS de punta a punta y en qué se va cada milisegundo, decidir por producto con un voto de varios cuadros, y elegir con números si el preprocesado va en la CPU o en el hardware de imagen de la Jetson (el VIC).

En la Mac escribes tres cosas: la lectura de las capturas y los tiempos por cuadro (`pipeline/tiempos.py`), los veredictos por producto con el video de la banda (`pipeline/veredictos.py`) y el presupuesto con su decisión (`pipeline/presupuesto.py`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/camara/

## Dónde corre

- **En la Jetson (JetPack 4.6.x: Ubuntu 18.04, Python 3.6.9, GStreamer 1.14.5, OpenCV 4.1.1, TensorRT 8.2.1):** los scripts de `jetson/`: `preparar.sh` (solo revisa), `probar-camara.sh`, `gst.py`, `camara.py`, `grabar.sh` y `stream.sh`, con `motor.py` y `preprocess.py` de las estaciones 2 y 4. Llegan a `~/dojo/camara/` con `mac/llevar.sh`, junto con la decisión de la estación 2, el video de la banda y su guion.
- **En tu Mac:** Python 3.10 o más nuevo, sin paquetes, para `pipeline/`, `verificar.py` y `romper.py`. `mac/hacer-video.py` (el video de la banda) corre con **el venv de la estación 4** (`~/dojo-a4/.venv`) y necesita `ffmpeg`. `mac/ver-stream.sh` necesita `ffplay` (viene con ffmpeg). Docker, solo para probar lo de la Jetson con su Python: `bash mac/contenedor.sh …` (Ubuntu 18.04 de ARM, Python 3.6.9, GStreamer 1.14.5 en software).
- Mientras no traigas lo tuyo, `entrada/` tiene **MUESTRAS** del laboratorio. No son de ninguna Jetson: tienen la forma exacta de una captura real, y lo dicen en su primera línea («MUESTRA del kit»).

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts       # camara, tiempos, video, presupuesto y listo esperan tu código
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Jetson, en orden

Hace falta la estación 2 de esta rama (el engine FP16 en `~/dojo/motores/` y su `decision.json` en `~/dojo-b2/borde-tensorrt/`), la estación 4 de «Tu GPU en casa» en `~/dojo-a4/` (sus fotos y su venv) y la cámara conectada a CAM0 con la Jetson apagada.

```bash
cp ~/dojo-b2/borde-tensorrt/decision.json entrada/estacion2/              # Mac: qué engine eligió la estación 2
~/dojo-a4/.venv/bin/python mac/hacer-video.py ~/dojo-a4 entrada/video     # Mac: 60 s de banda, 40 productos (≈ 10 s, ≈ 4 MB)
bash mac/llevar.sh                                                         # Mac: scripts, decisión, video y guion (≈ 5 MB)
ssh jetson-dojo 'bash ~/dojo/camara/preparar.sh'                           # Jetson: ¿está todo? (solo revisa)
ssh jetson-dojo 'bash ~/dojo/camara/probar-camara.sh'                      # Jetson: la cámara sola (≈ 30 s)
ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre cpu --orden Milk'   # 60 s; luego --pre vic
ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre cpu --cada-cuadro'   # el video; luego --pre vic
bash mac/traer.sh                                                          # Mac: las capturas a entrada/
python3 pipeline/tiempos.py && python3 pipeline/veredictos.py && python3 pipeline/presupuesto.py
python3 verificar.py
```

Para ver lo que ve la cámara: `--ver 8080` en `camara.py` y abre `http://<IP de la Jetson>:8080/` en el navegador de la Mac (`ssh jetson-dojo hostname -I` te la da); o `jetson/stream.sh <ip-de-tu-mac>` y `bash mac/ver-stream.sh` (video H.264 por RTP). Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página y en `GUION.md`.

## Qué hay aquí

| | |
|---|---|
| `jetson/` | Lo que corre en la Jetson (Python 3.6 y bash): `preparar.sh`, `probar-camara.sh` (la cámara sola: dmesg, nvargus, una foto y sus FPS), `gst.py` (las cadenas de GStreamer, en un solo lugar), `camara.py` (cámara o video → engine → veredicto, con los tiempos de cada cuadro), `captura.py` (cómo escribe sus capturas), `grabar.sh`, `stream.sh`, y `motor.py` y `preprocess.py` (byte por byte los de las estaciones 2 y 4). |
| `mac/` | `hacer-video.py` (el video de la banda con su guion), `llevar.sh` y `traer.sh` (ida y vuelta por SSH), `ver-stream.sh` y `contenedor.sh` (un Ubuntu 18.04 de ARM con el Python y el GStreamer de la Jetson, en Docker). |
| `entrada/` | Las 5 capturas de la Jetson, `estacion2/decision.json` y `video/guion.csv` (el video, `banda.mp4`, no va en el zip: lo haces tú). MUESTRAS hasta que traigas las tuyas. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, `imx219.json` (los modos del sensor), `camara.sdp`, las muestras (5 del laboratorio, la decisión de la estación 2, el guion y 4 variantes que salen mal a propósito), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` los confirma la primera corrida real. |
| `pipeline/tiempos.py`, `pipeline/veredictos.py`, `pipeline/presupuesto.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-13)

JetPack 4.6.1 (L4T R32.7.1) con GStreamer 1.14.5, OpenCV 4.1.1 (con GStreamer, según los foros de NVIDIA: `camara.py --info` lo revisa), TensorRT 8.2.1 y Python 3.6.9. Los scripts de la Jetson se probaron en la Mac en un contenedor `ubuntu:18.04` de ARM (Python 3.6.9, GStreamer 1.14.5 en software, `python3-opencv` 3.2 de apt, que **no** trae GStreamer: por eso se probó con el lector `tubo`) y con una Jetson de mentira (sin TensorRT, sin GPU, sin cámara, sin VIC): corren en 3.6 y escriben la forma correcta, con un video real hecho por `mac/hacer-video.py`. **`nvarguscamerasrc`, `nvvidconv`, `nvv4l2decoder`, `nvjpegenc`, `nvv4l2h264enc`, `tegrastats` y el engine no se corrieron para escribir este kit: están por probar en la Jetson.**

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas de `mundo/muestras/` las escribió el kit (fuentes de su forma en `mundo/muestras/LEEME.md`). Las fotos del video: *Grocery Store Dataset*, de Marcus Klasson, Cheng Zhang y Hedvig Kjellström (WACV 2019), licencia MIT (la estación 4 trae su `LICENSE`); `entrada/video/guion.csv` lista sus rutas. GStreamer es LGPL; JetPack, Argus y TensorRT son de NVIDIA.
