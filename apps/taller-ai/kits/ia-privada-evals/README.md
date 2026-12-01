# Dojo · IA Privada · Estación 6: El gate, con el modelo propio

Un mini-proyecto para practicar la sexta estación de IA Privada: el **examen** que decide si un cambio puede salir, ahora **dentro del despacho**. Es el gate de la estación 9 del entrenamiento RAG (el mismo golden set, las mismas métricas, el mismo juez calibrado contra personas, la misma comparación pareada) con tres cambios: el juez es un modelo **detrás del gateway**, con su **clave de servicio** y **sin respaldo** (un veredicto de otro modelo no vale); el examen corre en la **zona sin salida** y no arranca si su entorno podría salir (llaves de nube, telemetría de herramientas de evals); y el gate gana reglas del despacho: **nada salió**, **contestó el modelo propio** y **cita como antes**. La base contra la que se compara es la corrida vigente de la RAG 9 (`rag9`: Qwen3 0.6B directo); el candidato es tu RAG con **chat-grande** (Qwen3 1.7B) por el gateway. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/ia-privada/evals/

## Dónde corre

Todo en tu Mac, sin GPU y sin nube. Es el despacho en miniatura de la estación 5, ya armado: llama-server con Qwen3 1.7B (chat-grande), Qwen3 0.6B (chat-chico, el respaldo) y, nuevo, **Qwen3 4B, el juez** (el de la RAG 9); LiteLLM 1.111.0 con su base en Postgres (Docker); tu API del RAG; y la zona (`sandbox-exec` de macOS). En el despacho el juez es el mismo Qwen3 32B que contesta, de noche, con su clave.

## Arranque

```bash
brew install llama.cpp                 # llama-server 1.1.0 o más nuevo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py                # una vez: ≈ 5.2 GB de Hugging Face, cada archivo con su sha256
python mundo/preparar.py               # una vez: el cliente de la base de LiteLLM (Prisma)
python mundo/crear.py                  # el almacén y el índice del RAG, las 68 calificaciones y la corrida rag9
python mundo/motores.py arrancar       # Postgres y los tres motores, dentro de la zona
python mundo/gateway.py arrancar       # el gateway de la estación 5 (≈ 1 a 2 min)
python pipeline/claves.py              # la clave «rag» de tu RAG (estación 5)
python mundo/api.py arrancar           # tu API, en la zona
python verificar.py mundo despacho
```

Necesitas Python 3.10 a 3.15, Docker Desktop abierto (para Postgres) e internet solo para instalar y bajar los modelos. Los pesos de los tres motores son 4.6 GB; con el gateway y la API, el RSS medido fue ≈ 5.1 GB en una Mac con 16 GB (macOS comprime y saca de la memoria los pesos del motor que no se usa). Cierra lo que no uses. Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El despacho: los motores y Postgres (`motores.py`), la zona (`red.py`, `red/zona.sb`, `red/sitecustomize.py`), lo que arranca el gateway (`gateway.py`) y la API (`api.py`), la entrada (corpus, directorio, golden set, `calificaciones.jsonl` y `corrida-rag9/`), el catálogo de modelos, `crear.py`, `preparar.py`, `reiniciar.py` y el esqueleto. No se toca. |
| `motores.env`, `gateway.env` | Cómo se sirven los tres motores y las variables del gateway. Vienen dados. |
| `gateway.yaml` | El gateway de la estación 5. Le agregas el juez (paso 1). |
| `config.yaml` | Tu RAG y, desde `evals`, el examen: el split, los umbrales del juez y las reglas del gate. |
| `pipeline/` | Tu RAG y lo de la estación 5, ya hechos (`claves.py`, `despacho.py`, `inventario.py`); el examen de la RAG 9 en versión despacho (`correr.py`, `metricas.py`, `juez.py`, `gate.py`); y lo que escribes tú: `clave_juez.py`, `juez_despacho.py`, `guardas_red.py` y `reglas_despacho.py`. Cada archivo trae arriba su contrato. |
| `corridas/` | Los exámenes: `rag9/` (la base vigente), tus corridas, `calibracion.json`, `VIGENTE` e `historial.jsonl`. |
| `juez.env`, `rag.env` | Cómo se conectan el examen al juez y tu RAG al gateway: los escriben `clave_juez.py` y `claves.py`. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el marketplace, las personas, los documentos, las preguntas y las calificaciones. Los modelos son de sus autores: [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B), [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) y [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org); [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT) y [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0). El gateway es [LiteLLM](https://github.com/BerriAI/litellm) (MIT, salvo la carpeta `enterprise/`); los motores, [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); la API usa [FastAPI](https://fastapi.tiangolo.com) y [uvicorn](https://www.uvicorn.org) (BSD).
