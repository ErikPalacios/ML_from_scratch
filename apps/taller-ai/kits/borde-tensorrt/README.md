# Dojo · IA en el borde · Estación 2: Del modelo al borde

Un mini-proyecto para practicar la segunda estación de «IA en el borde»: llevar la ResNet-50 de la estación 4 de «Tu GPU en casa» (un ONNX en opset 13 con su contrato) a la Jetson Nano de 4 GB, compilarla con TensorRT 8.2 en FP32, FP16 e INT8, medir cada engine, clasificar las 1,601 fotos de prueba en la Jetson y decidir con una tabla de exactitud contra latencia cuál se lleva la estación 3.

En la Mac escribes tres cosas: la lectura de los logs de `trtexec` (`pipeline/motores.py`), la exactitud y la paridad de cada engine contra PyTorch (`pipeline/exactitud.py`) y la tabla con su decisión (`pipeline/tabla.py`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/tensorrt/

## Dónde corre

- **En la Jetson (JetPack 4.6.x: Ubuntu 18.04, Python 3.6.9, TensorRT 8.2.1, CUDA 10.2):** los scripts de `jetson/`. `preparar.sh` (una vez: numpy de apt, pip 21.3.1 y Pillow 8.4.0 en `--user`), `capacidades.py`, `construir.sh`, `medir.sh`, `inferir.py` y `evaluar.py`. Llegan a `~/dojo/tensorrt/` con `mac/llevar.sh`, junto con el modelo (`~/dojo/modelo/`) y las fotos de prueba (`~/dojo/fotos/`). Los engines quedan en `~/dojo/motores/`.
- **En tu Mac:** Python 3.10 o más nuevo, sin paquetes, para `pipeline/`, `verificar.py` y `romper.py`. `mac/llevar.sh` y `mac/traer.sh` (bash). `mac/tensores.py` y el plan B `mac/resnet50-imagenet.py` corren con **el venv de la estación 4** (`~/dojo-a4/.venv`: numpy, Pillow, PyTorch, onnxruntime). Docker, solo para probar los scripts de la Jetson con su Python: `bash mac/contenedor.sh …` (Ubuntu 18.04 de ARM, Python 3.6.9, numpy 1.13.3 y Pillow 8.4.0).
- Mientras no traigas lo tuyo, `entrada/` tiene **MUESTRAS** del laboratorio. No son de ninguna Jetson: tienen la forma exacta de una captura real, y lo dicen en su primera línea («MUESTRA del kit»).

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts contrato capturas
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Jetson, en orden

Hace falta la estación 1 de esta rama (la Jetson con JetPack 4.6.x, sin escritorio, en MAXN y con `ssh jetson-dojo`) y la estación 4 de «Tu GPU en casa» en `~/dojo-a4/` (su `modelo/`, sus fotos y su venv). Sin esa estación: el plan B, `~/dojo-a4/.venv/bin/python mac/resnet50-imagenet.py ~/dojo-a4 ~/dojo-b2-imagenet` (pesos públicos de ImageNet: mide velocidad y paridad, no exactitud).

```bash
bash mac/llevar.sh ~/dojo-a4                                        # Mac: el ONNX, su contrato, 1,601 fotos y los scripts (≈ 150 MB)
ssh -t jetson-dojo 'bash ~/dojo/tensorrt/preparar.sh'               # Jetson, una vez: numpy, pip y Pillow (pide tu contraseña)
ssh jetson-dojo 'python3 ~/dojo/tensorrt/capacidades.py'            # qué sabe hacer la GPU
ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp32'            # minutos; luego fp16 e int8
ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp32'                # ≈ 1 min; luego fp16 e int8
ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp32'           # las 1,601 fotos; luego fp16
bash mac/traer.sh                                                    # Mac: las capturas a entrada/
python3 pipeline/motores.py && python3 pipeline/exactitud.py && python3 pipeline/tabla.py
python3 verificar.py
```

Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página y en `GUION.md`.

## Qué hay aquí

| | |
|---|---|
| `jetson/` | Lo que corre en la Jetson (Python 3.6 y bash): `preparar.sh`, `capacidades.py`, `onnx_info.py` (el opset sin el paquete onnx), `construir.sh` y `medir.sh` (trtexec, con tegrastats al lado), `motor.py` (el engine desde Python, sin pycuda), `inferir.py`, `evaluar.py` y `preprocess.py` (byte por byte el de la estación 4). |
| `mac/` | `llevar.sh` y `traer.sh` (ida y vuelta por SSH), `tensores.py` (los tensores de la paridad), `resnet50-imagenet.py` (el plan B), `contenedor.sh` (un Ubuntu 18.04 de ARM con el Python, el numpy y la Pillow de la Jetson, en Docker) y `sesgo.py` (¿el mismo preprocesado da el mismo tensor allá?). |
| `entrada/` | Las 10 capturas de la Jetson y `contrato/` (labels, preprocesado, paridad, export, índice de fotos y tensores-paridad.json): MUESTRAS hasta que traigas las tuyas. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, las muestras (10 del laboratorio, 5 variantes que salen mal a propósito y el contrato), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` los confirma la primera corrida real. |
| `pipeline/motores.py`, `pipeline/exactitud.py`, `pipeline/tabla.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 9 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

JetPack 4.6.1 (L4T R32.7.1) con TensorRT 8.2.1, CUDA 10.2, Ubuntu 18.04 y Python 3.6.9; en la Jetson, numpy 1.13.3 (apt), pip 21.3.1 y Pillow 8.4.0. Las banderas y el formato de `trtexec` son los del código de TensorRT 8.2.1 (github.com/NVIDIA/TensorRT, etiqueta `8.2.1`). Los scripts de la Jetson se probaron en la Mac en un contenedor `ubuntu:18.04` de ARM (Python 3.6.9) con lo mismo que instala `preparar.sh`, y con una Jetson de mentira (sin TensorRT ni GPU): corren en 3.6 y escriben la forma correcta, pero **ningún engine se construyó para escribir este kit**.

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas de `mundo/muestras/` las escribió el kit (fuentes de su forma en `mundo/muestras/LEEME.md`). Las fotos: *Grocery Store Dataset*, de Marcus Klasson, Cheng Zhang y Hedvig Kjellström (WACV 2019), licencia MIT (la estación 4 trae su `LICENSE`); `mundo/muestras/contrato/indice.csv` lista sus rutas de prueba. La ResNet-50 es de torchvision (código BSD-3-Clause); sus pesos de ImageNet pueden traer sus propios términos para un uso comercial. TensorRT y JetPack son de NVIDIA.
