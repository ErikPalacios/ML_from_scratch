# Dojo · IA Privada · Estación 5: Tu RAG, al despacho

Un mini-proyecto para practicar la quinta estación de IA Privada: llevar **tu RAG** (el del entrenamiento RAG: su índice, su retrieval, su API con citas y su golden set) **al despacho**. No se reconstruye nada: lo que cambia es **dónde y con qué corre**. Tu API ahora le pide las respuestas a un **gateway** (LiteLLM 1.111.0) con **su propia clave**, el modelo que contesta es el **propio** (chat-grande) con un **respaldo** local (chat-chico), y todo corre en una **zona sin salida a internet**. Escribes la configuración del gateway, la clave de tu RAG, el **cliente del despacho** (cuenta tokens con el tokenizer de Qwen, lee la ventana del gateway y manda un seudónimo en vez del correo), mides **cuánto cuesta el gateway**, haces el **inventario de la zona** («nada sale», con evidencia) y un **simulacro** con el motor grande caído. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/ia-privada/rag/

## Dónde corre

Todo en tu Mac, sin GPU y sin nube. Los motores son **llama-server de verdad**: Qwen3 1.7B (chat-grande; en el despacho, Qwen3 32B en vLLM) y Qwen3 0.6B (chat-chico, el LLM de la RAG). El gateway es **LiteLLM de verdad**, con su base en un Postgres en Docker. La zona es **sandbox-exec** de macOS: lo que corre dentro (motores, gateway, API y lo que mides) no puede abrir ninguna conexión fuera de 127.0.0.1.

## Arranque

```bash
brew install llama.cpp                 # llama-server 1.1.0 o más nuevo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py                # una vez: ≈ 2.7 GB de Hugging Face, cada archivo con su sha256
python mundo/preparar.py               # una vez: el cliente de la base de LiteLLM (Prisma)
python mundo/crear.py                  # el almacén y el índice de tu RAG
python mundo/motores.py arrancar       # Postgres y los dos motores, dentro de la zona
python mundo/red.py probar             # desde la zona, internet no se ve
python verificar.py mundo
```

Necesitas Python 3.10 a 3.15, Docker Desktop abierto (para Postgres) e internet solo para instalar y bajar los modelos. Los dos motores, el gateway y la API juntos usan ≈ 4.3 GB de memoria (medido en una Mac con 16 GB). Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El despacho: los motores y Postgres (`motores.py`), la zona (`red.py`, `red/zona.sb` y el registro de salidas `red/sitecustomize.py`), lo que arranca tu gateway (`gateway.py`) y tu API (`api.py`), la entrada del RAG (corpus, directorio y golden set), el catálogo de modelos, `crear.py`, `preparar.py`, `reiniciar.py` y el esqueleto. No se toca. |
| `motores.env` | Cómo se sirven los dos motores: modelo, dirección, contexto, razonamiento y su clave. Viene dado. |
| `config.yaml` | Tu RAG (retrieval, prompt, citas y la API), tal cual. Viene dado. |
| `pipeline/` | Tu RAG ya hecho (la API de la estación 8, el retrieval de la 6, el cliente del LLM) y lo que escribes tú: `claves.py`, `despacho.py`, `medir.py`, `inventario.py` y `respaldo.py`. Cada archivo trae arriba su contrato. |
| `gateway.env` / `gateway.yaml` | Las variables y la configuración del gateway. Las escribes tú. |
| `rag.env` | Cómo se conecta tu RAG al gateway: lo escribe `pipeline/claves.py`. |
| `resultados/` | Lo que escriben `medir.py`, `inventario.py` y `respaldo.py`. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py` (también borra la base del gateway).

## Créditos

Todo el contenido es ficticio: el marketplace, las personas, los documentos y las preguntas. Los modelos son de sus autores: [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) y [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org); [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT) y [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0). El gateway es [LiteLLM](https://github.com/BerriAI/litellm) (MIT, salvo la carpeta `enterprise/`); los motores, [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); la API usa [FastAPI](https://fastapi.tiangolo.com) y [uvicorn](https://www.uvicorn.org) (BSD).
