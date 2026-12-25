# Dojo · RAG · Estación 12: Monitoreo y probe de permisos

Un mini-proyecto para practicar la última estación del entrenamiento RAG (caso C11) en tu Mac: **enterarte de que el asistente anda mal antes de que te lo cuente alguien**. Un RAG falla en silencio: contesta HTTP 200, rápido y sin errores, mientras la ingesta lleva horas sin traer nada, la búsqueda regresa vacía o una persona recibe un documento que ya no puede ver. Escribes **cómo contar** en qué terminó cada pregunta, el **medidor** del atraso de la ingesta y de los permisos, la **sonda** (*probe*) que pregunta con una persona sin permiso y con una que sí lo tiene, la medida de **fidelidad** (cuántas respuestas salen de sus fuentes) y las **ocho alertas** de Prometheus con sus pruebas. Al final paras a propósito el proceso de los permisos y mides si el aviso llega antes del plazo de 5 minutos. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/rag/monitoreo/

## Arranque

```bash
brew install llama.cpp prometheus      # llama-server 1.1.0 o más nuevo y Prometheus 3 (trae promtool)
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py                # una vez: ≈ 3.9 GB de Hugging Face, cada archivo con su sha256
python mundo/crear.py
python mundo/procesos.py arrancar      # el asistente: LLM, API, carril de permisos e ingesta
python verificar.py mundo
```

Sin GPU, sin nube y sin Docker: todo son procesos de tu Mac. Si ya hiciste la estación 11, `DOJO_MODELOS=/ruta/a/rag-indice-nuevo/modelo python mundo/modelos.py` toma de ahí los cuatro modelos y no baja nada. Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El corpus, el directorio, los canarios, los cambios de las fuentes, los casos de control del juez y las preguntas del día (`entrada/`), los modelos (`modelos.py`), lo que arma el almacén y el índice (`crear.py`), lo que arranca y para los procesos (`procesos.py`), la ingesta (`ingesta.py`), los cambios (`cambios.py`) y avisos de permisos (`avisos.py`) que mandan las fuentes, la gente preguntando (`trafico.py`), el buzón al que llegan las alertas (`buzon.py`), el atajo a `promtool` (`promtool.py`) y el simulacro (`simulacro.py`). No se toca. |
| `almacen/` y `modelo/` | Lo que dicen las fuentes, el directorio, las llaves y los cuatro modelos. Los escribe el mundo. |
| `pipeline/contar.py`, `medidor.py`, `sonda.py`, `fidelidad.py` | Tu código. Cada archivo trae arriba su contrato. La API, el retrieval, el índice y el carril vienen dados. |
| `observabilidad/reglas.yml`, `pruebas.yml` | También tuyos: las ocho alertas y las pruebas que demuestran que suenan cuando deben. `prometheus.yml` viene dado. |
| `indices/` y `vigilancia/` | El índice con sus permisos al día, y lo que anotan la sonda, la medida de fidelidad y el simulacro. |
| `config.yaml` | Lo de las estaciones 5 a 11 y, desde `sonda`, lo de esta. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 7 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`; impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Al terminar el día: `python mundo/procesos.py parar`. Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py` (guarda tus seis archivos en `.respaldo/`).

## Créditos

Todo el contenido es ficticio: el marketplace, las personas, los documentos y las preguntas. Los modelos son de sus autores: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT), [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0), [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) y [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor de los modelos es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); las alertas usan [Prometheus](https://prometheus.io) y su [cliente de Python](https://github.com/prometheus/client_python) (Apache-2.0); la API usa [FastAPI](https://fastapi.tiangolo.com) (MIT) y [uvicorn](https://www.uvicorn.org) (BSD-3-Clause).
