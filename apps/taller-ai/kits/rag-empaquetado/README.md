# Dojo · RAG · Estación 10: Empaquetado (Docker)

Un mini-proyecto para practicar la décima estación del entrenamiento RAG (caso C11) en tu Mac: meter el asistente en **contenedores** sin cambiarle una línea de lógica. Escribes la **imagen** de la API (un `Dockerfile` con la base por **digest**, las bibliotecas antes del código, un **usuario sin privilegios** y un **healthcheck** que de verdad revisa algo), su **`.dockerignore`** (los 3.9 GB de modelos y tus llaves se quedan fuera), y un **`compose.yaml`** con tres servicios: el **LLM** (la imagen oficial de llama.cpp, con los pesos montados de solo lectura y un **límite de memoria** sacado de una cuenta), un trabajo que **construye el índice** en un **volumen** (y no lo vuelve a construir si el corpus no cambió) y la **API**, que solo arranca cuando las otras dos están listas. Escribes también lo que dice si la API está **lista de verdad** (`/listo`). La red del LLM no tiene salida a internet, la API solo escucha en tu Mac y las llaves llegan al arrancar, nunca dentro de la imagen. Al final, el examen de la estación 9 decide si el contenedor contesta igual que tu Mac. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/rag/empaquetado/

## Arranque

```bash
brew install llama.cpp                 # llama-server 1.1.0 o más nuevo: el juez y la base del examen corren en tu Mac
# Docker Desktop abierto (Docker 27 o más nuevo, con Compose v2), con 8 GB o más para su máquina virtual
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/imagenes.py               # una vez: la imagen de llama.cpp y la de Python, por digest (≈ 0.3 GB)
python mundo/modelos.py                # una vez: ≈ 3.9 GB de Hugging Face, cada archivo con su sha256
python mundo/crear.py
python verificar.py mundo
```

Sin GPU y sin nube. Docker en una Mac corre Linux en una máquina virtual sin acceso a la GPU: el LLM del contenedor corre en CPU, y lo mides contra el de tu Mac. Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El corpus del 22, el directorio, el golden set y las calificaciones para el juez (`entrada/`), los catálogos de modelos y de imágenes y lo que los baja (`modelos.py`, `imagenes.py`), lo que arma el almacén (`crear.py`), lo que arranca el LLM y el juez en tu Mac (`servidor.py`) y la API fuera de Docker (`api.py`). No se toca. |
| `almacen/` y `modelo/` | La entrada, las llaves y los cuatro modelos. Los escribe el mundo; los contenedores los montan, nunca los copian. |
| `Dockerfile`, `.dockerignore`, `compose.yaml` | Tu empaque. Cada uno trae arriba su contrato. |
| `pipeline/indexar.py`, `pipeline/listo.py` | Tu código: el trabajo que construye el índice en el volumen y lo que decide si la API está lista. La API (estación 8), el retrieval (estación 6) y el examen (estación 9) vienen dados. |
| `.env`, `llm.env`, `rag.env` | La plataforma y la imagen del LLM, la configuración del LLM en su contenedor (con su llave) y a dónde llama la API (con la misma llave). |
| `config.yaml` | Lo de las estaciones 5 a 9 y, desde `empaque`, lo de esta. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`; impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py` (baja la pila y guarda tus cinco archivos en `.respaldo/`).

## Créditos

Todo el contenido es ficticio: el marketplace, las personas, los documentos, las preguntas y las calificaciones. Los modelos son de sus autores: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT), [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0), [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) y [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor de los modelos es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), también en su imagen oficial de contenedor; la API usa [FastAPI](https://fastapi.tiangolo.com) y [uvicorn](https://www.uvicorn.org) (BSD), sobre la imagen oficial de [Python](https://hub.docker.com/_/python). Docker y Docker Compose son de Docker, Inc.
