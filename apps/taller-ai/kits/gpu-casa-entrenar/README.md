# Dojo · Tu GPU en casa · Estación 4: Entrenar en tu GPU

Un mini-proyecto para practicar la cuarta estación de «Tu GPU en casa»: **ajustar** (*fine-tuning*) la ResNet-50 con pesos de ImageNet a las 13 clases del caso (fotos del Grocery Store Dataset), en la GPU de la laptop, de dos maneras: en **FP32** y en **FP16 mixto** (*mixed precision*: `torch.autocast` con su `GradScaler`). Se mide el batch máximo de cada una con una escalera hasta el OOM, las fotos por segundo, la exactitud, y qué hace la **acumulación de gradientes** (*gradient accumulation*) cuando el batch que quieres no cabe. Al final, el modelo sale a **ONNX con opset 13** (lo que entiende TensorRT 8.2 en la Jetson Nano), con su paridad contra PyTorch: es el modelo que la rama «IA en el borde» lleva a la Jetson.

En tu Mac escribes cuatro programas:

- `pipeline/datos.py`: del dataset a las 13 clases → `datos/manifest.csv` y `datos/labels.json`.
- `pipeline/entrenar.py`: el modelo, un paso de entrenamiento en FP32 o FP16 mixto (con acumulación), una época, la evaluación y la escalera de batches. Corre igual en la Mac y en la laptop.
- `pipeline/comparar.py`: FP32 contra FP16, la acumulación y la Mac contra la laptop → `comparacion.md`.
- `pipeline/exportar.py`: los pesos → `modelo/model.onnx` (opset 13), su paridad y lo que viaja con él.

En la laptop corren dos scripts: `datos/bajar.sh` (las fotos, una vez) y `laptop/entrenar.sh` (tu `entrenar.py`, dentro del contenedor de PyTorch).

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/entrenar/

## Dónde corre

- **En tu Mac:** Python 3.11 o más nuevo y un venv con PyTorch 2.15.0, torchvision 0.29.2, onnx y onnxruntime (`requirements.txt`; el venv queda en ≈ 1 GB). Ahí escribes y pruebas todo: con la GPU de la Mac (MPS) corres una escalera chica y un ensayo con 16 fotos por clase (≈ 2 min), y la exportación a ONNX (en la CPU, ≈ 10 s).
- **En la laptop, dentro de WSL (Ubuntu), desde tu Mac por SSH:** `datos/bajar.sh` y `laptop/entrenar.sh`. Pide la estación 2 (Docker Engine con el NVIDIA Container Toolkit) y usa la misma imagen que la estación 3: `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime`.
- Mientras no traigas lo tuyo, `entrada/` trae **MUESTRAS**: una ficha, una escalera y tres corridas con la forma exacta de las reales. No son de ninguna laptop.

## Arranque (en la Mac)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bash datos/bajar.sh                                               # las fotos: ≈ 124 MB, una sola vez
cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json    # tu ficha de la estación 1 (si no, se queda la MUESTRA)
python verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop (cuando `verificar.py` llegue a `mac` en verde)

```bash
ssh laptop-dojo 'mkdir -p ~/dojo/entrenar'
tar -czf - caso.env mundo pipeline laptop datos/bajar.sh | ssh laptop-dojo 'tar -xzf - -C ~/dojo/entrenar'
ssh laptop-dojo 'bash ~/dojo/entrenar/datos/bajar.sh'                # ≈ 124 MB, una vez
ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh escalera'   # ≈ 3 min
ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp32'       # ≈ 5 min
ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp16'       # ≈ 4 min
ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh acum'       # ≈ 6 min
mkdir -p entrada/anteriores && mv entrada/escalera-cruda.txt entrada/entrenamiento-*.txt entrada/anteriores/
scp 'laptop-dojo:~/dojo/entrenar/*.txt' entrada/                  # escalera-cruda.txt y entrenamiento-{fp32,fp16,acum}.txt
mkdir -p corridas && scp -r laptop-dojo:~/dojo/entrenar/corridas/laptop-fp16 corridas/
python pipeline/comparar.py && python pipeline/exportar.py && python verificar.py
```

Los tiempos son estimaciones del kit; la primera corrida real los confirma. Cierra antes lo que use la GPU en Windows (juegos, videos en el navegador) y deja la laptop conectada: sin batería, un jalón del cable apaga todo. Si la Mac se duerme, el SSH se corta y la corrida también: `caffeinate -i ssh laptop-dojo '…'`.

## Qué hay aquí

| | |
|---|---|
| `datos/bajar.sh` | Baja el Grocery Store Dataset fijado en un commit, revisa su sha256 y lo descomprime en `datos/`, **sin** la carpeta de iconic images. Corre en la Mac y en la laptop. |
| `laptop/entrenar.sh` | En la laptop: corre tu `pipeline/entrenar.py` en el contenedor (`escalera`, `fp32`, `fp16` o `acum`) y deja la captura. |
| `entrada/` | Tu ficha (`equipo.json`), la escalera (`escalera-cruda.txt`) y las 3 corridas (`entrenamiento-*.txt`): MUESTRAS hasta que pongas las tuyas. `entrada/anteriores/`: las viejas. |
| `mundo/` | `comun.py`, `preprocess.py` (el preprocesado del contrato), los índices del dataset (`grocery/`), las 9 muestras, `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso (clases, modelo, batches, opset…), cada uno con su fuente; los `[supuesto]` los confirma tu corrida. |
| `pipeline/` | Lo que escribes: `datos.py`, `entrenar.py`, `comparar.py` y `exportar.py`. |
| `corridas/`, `modelo/` | Lo que dejan las corridas (pesos de 94 MB) y lo que viaja a la Jetson (`model.onnx`, `labels.json`, `preprocesado.json`, `paridad.json`, `export.json`). |
| `verificar.py` / `romper.py` | Los 11 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py`.

## Lo que se lleva la Jetson

`modelo/` es la entrega de esta estación a la rama «IA en el borde»: `model.onnx` (entrada `input` float32 [batch, 3, 224, 224], salida `logits` [batch, 13], opset 13), `labels.json` (la salida k es la clase k), `preprocesado.json` (EXIF → RGB → lado corto a 256 → recorte central de 224 → media y desviación de ImageNet), `paridad.json` (32 fotos de test con los logits de PyTorch, para comparar el engine de TensorRT) y `export.json` (de qué pesos salió, con sus huellas). Sale de `corridas/laptop-fp16/pesos.pt` (o del que recomiende `comparacion.md`: `python pipeline/exportar.py --pesos corridas/laptop-fp32/pesos.pt`).

## Versiones con las que se escribió (2026-12-12)

PyTorch 2.15.0, torchvision 0.29.2, onnx 1.23.2, onnxruntime 1.32.0 y onnxscript 0.7.2 en la Mac; en la laptop, la imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` (CUDA 13.2, driver de NVIDIA de la rama 580 o más nueva). Pesos: `ResNet50_Weights.IMAGENET1K_V2` de torchvision (97.8 MB, se bajan la primera vez a `TORCH_HOME`). Dataset: Grocery Store Dataset en el commit `fc80ba90f803d79d0383df52c5a4ac5de99ff6fc` (MIT).

## Créditos

Fotos: *Grocery Store Dataset*, de Marcus Klasson, Cheng Zhang y Hedvig Kjellström («A Hierarchical Grocery Store Image Dataset with Visual and Semantic Labels», WACV 2019), licencia MIT (`mundo/grocery/LICENSE`). Se usan solo sus fotos propias: la carpeta de iconic images, que los autores bajaron de terceros («we have downloaded», dice su README), no se queda en el disco. La ResNet-50 es de torchvision (código BSD-3-Clause); sus pesos se entrenaron con ImageNet, y la documentación de torchvision avisa que los modelos preentrenados pueden traer sus propios términos, derivados del dataset: para un uso comercial, revísalos. El laboratorio y sus laptops son ficticios; las capturas de `mundo/muestras/` las escribió el kit.
