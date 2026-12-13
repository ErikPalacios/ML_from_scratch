# Dojo · Tu GPU en casa · Estación 3: El presupuesto de VRAM

Un mini-proyecto para practicar la tercera estación de «Tu GPU en casa»: saber **antes de correr** cuánta memoria de la GPU (VRAM) va a pedir la ResNet-50 del caso con fotos de 224 × 224, y después **medirlo** en la laptop. En la cuenta van los pesos, los gradientes, los estados del optimizador (AdamW) y las activaciones según el batch; en la medición, lo que ya ocupa Windows, el contexto de CUDA, `torch.cuda.memory_allocated` contra `memory_reserved` contra `nvidia-smi`, inferencia contra entrenamiento, y un **OOM** (*out of memory*) provocado a propósito y explicado.

En tu Mac escribes cuatro programas:

- `pipeline/presupuesto.py`: los bloques de la memoria y el batch máximo.
- `pipeline/contar.py`: cuenta los parámetros y las activaciones de la ResNet-50 con PyTorch en CPU.
- `pipeline/comparar.py`: pone tu predicción junto a lo medido.
- `pipeline/oom.py`: lee el mensaje del OOM.

En la laptop solo corre un script: `laptop/medir.sh`, que lanza `laptop/medir.py` dentro del contenedor de PyTorch.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/vram/

## Dónde corre

- **En tu Mac:** Python 3.11 o más nuevo y un venv con PyTorch 2.15.0 para CPU (`requirements.txt`; el venv queda en ≈ 820 MB). La cuenta corre en la CPU en segundos: no hace falta GPU para predecir.
- **En la laptop, dentro de WSL (Ubuntu), desde tu Mac por SSH:** `laptop/medir.sh`. Pide la estación 2 terminada (Docker Engine con el NVIDIA Container Toolkit). La primera vez baja la imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` (≈ 3.3 GB comprimida).
- Mientras no traigas lo tuyo, `entrada/` trae **MUESTRAS**: la ficha del laboratorio y una medición con la forma exacta de una real. No son de ninguna laptop.

## Arranque (en la Mac)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # tu ficha de la estación 1 (si no, se queda la MUESTRA)
python verificar.py mundo scripts entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop

```bash
ssh laptop-dojo 'mkdir -p ~/dojo/vram'
scp -r laptop caso.env laptop-dojo:~/dojo/vram/
caffeinate -i ssh laptop-dojo 'bash ~/dojo/vram/laptop/medir.sh'   # ≈ 2 min, más la primera descarga de la imagen
mkdir -p entrada/anteriores && mv entrada/medicion-cruda.txt entrada/anteriores/
scp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/
python pipeline/presupuesto.py && python pipeline/comparar.py && python verificar.py
```

Cierra antes lo que use la GPU en Windows (juegos, videos en el navegador): lo que ya ocupa Windows entra en la cuenta, y si cambia, cambia el batch que cabe. `caffeinate -i` evita que la Mac se duerma a la mitad: si se duerme, el SSH se corta y la captura queda sin `### fin`.

## Qué hay aquí

| | |
|---|---|
| `laptop/medir.sh`, `laptop/medir.py` | La medición en la laptop. `medir.py --ensayo` recorre el mismo camino en la CPU de tu Mac, sin medir nada. |
| `entrada/` | Tu ficha (`equipo.json`) y tu medición (`medicion-cruda.txt`): MUESTRAS hasta que pongas las tuyas. `entrada/anteriores/`: las viejas. |
| `mundo/` | `comun.py`, las 10 muestras (3 fichas, 3 mediciones y 4 mensajes de OOM), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso y los supuestos (`WINDOWS_MIB`, `CONTEXTO_MIB`, `MARGEN_PCT`…), cada uno con su fuente. |
| `pipeline/` | Lo que escribes: `presupuesto.py`, `contar.py`, `comparar.py` y `oom.py`. |
| `verificar.py` / `romper.py` | Los 9 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-12)

PyTorch 2.15.0 y torchvision 0.29.2 (en la Mac, para CPU; en la laptop, la imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime`, con CUDA 13.2, que pide el driver de NVIDIA de la rama 580 o más nueva). La ResNet-50 es la de torchvision, sin pesos preentrenados: para medir memoria ocupan lo mismo y no hay nada que bajar.

## Créditos

El laboratorio y sus laptops son ficticios; las mediciones de `mundo/muestras/` las escribió el kit. La ResNet-50 es de torchvision (BSD-3-Clause).
