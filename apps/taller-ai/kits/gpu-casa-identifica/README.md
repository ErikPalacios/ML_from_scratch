# Dojo · Tu GPU en casa · Estación 1: ¿Qué GPU tengo y cuánto me cabe?

Un mini-proyecto para practicar la primera estación de «Tu GPU en casa»: leer una laptop con GPU NVIDIA **sin instalar nada** y decidir, con cuentas, qué LLM le cabe y qué hay que arreglar antes de montarle WSL2 y Docker. Escribes el contrato de la ficha del equipo (un JSON Schema), la ficha (`equipo.json`) y la predicción: la fila de la tabla de la rama, la escalera de modelos para tu VRAM y la lista de pendientes. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/gpu-casa/identifica/

## Dónde corre

- **En tu laptop o PC con GPU NVIDIA (paso 7), con Windows:** solo `windows/leer-equipo.ps1`, en PowerShell, sin administrador. Lee nvidia-smi, Windows, la RAM, el disco, las gráficas, la batería y Windows Update, y escribe `equipo-crudo.txt`. No instala ni cambia nada.
- **En tu Mac (todo lo demás):** Python con jsonschema. Mientras no traigas tu captura, `entrada/` tiene una **MUESTRA** del laboratorio (no es de ninguna laptop: tiene la forma exacta de una captura real).

## Arranque (en la Mac)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python verificar.py mundo entrada
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## En la laptop (paso 7)

En PowerShell (Inicio → «PowerShell»; no hace falta «Ejecutar como administrador»):

```powershell
cd $HOME\Downloads
Invoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-identifica.zip -OutFile gpu-casa-identifica.zip -UseBasicParsing
Expand-Archive gpu-casa-identifica.zip -DestinationPath gpu-casa-identifica
cd gpu-casa-identifica\windows
powershell -ExecutionPolicy Bypass -File .\leer-equipo.ps1 -Voltios 19.5 -Amperes 10.3
```

`-Voltios` y `-Amperes`: los de la línea OUTPUT de la etiqueta de **tu** cargador. `-ExecutionPolicy Bypass` vale solo para esa corrida. Pasa `equipo-crudo.txt` a la Mac (USB o correo) y en la carpeta del kit:

```bash
cp /ruta/a/equipo-crudo.txt entrada/equipo-crudo.txt
python pipeline/ficha.py && python pipeline/predecir.py
python verificar.py
```

## Qué hay aquí

| | |
|---|---|
| `windows/leer-equipo.ps1` | El script de la laptop. Solo lee. |
| `entrada/` | La captura que se lee: la MUESTRA del laboratorio, hasta que pongas la tuya. |
| `mundo/` | El catálogo de la rama (tarjetas, modelos, drivers, builds, descargas, cada dato con su fuente), las 7 muestras y el esqueleto. No se toca. |
| `caso.env` | Los números del caso: 2 conversaciones de 4,096 tokens, UTIL 0.90, el driver mínimo, el build de mirrored, el disco y la RAM. |
| `equipo.schema.json`, `pipeline/ficha.py`, `pipeline/predecir.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py`.

## Créditos

El laboratorio y sus laptops son ficticios; las capturas de `mundo/muestras/` las escribió el kit. Los modelos de la escalera son de la familia [Qwen3](https://huggingface.co/Qwen) (Apache-2.0); sus tamaños salen de la API de Hugging Face. [jsonschema](https://github.com/python-jsonschema/jsonschema) es MIT.
