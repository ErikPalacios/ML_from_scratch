# Dojo · RAG · Estación 11: Índice nuevo sin cortes

Un mini-proyecto para practicar la undécima estación del entrenamiento RAG (caso C11) en tu Mac: cambiarle al asistente el **modelo de embeddings** sin apagarlo. Un modelo nuevo obliga a volver a calcular todos los vectores, así que se construye un **índice nuevo al lado del vigente** y se cambia de uno a otro. Escribes el **carril de permisos** para que una revocación llegue a todos los índices vivos, también al que se está construyendo; el **candidato**, que se pone al día con lo que cambió mientras se hacía; el **cambio en caliente**, que abre el índice nuevo mientras el viejo sigue contestando; la **sombra**, que le pasa a la API candidata una copia de las preguntas reales sin que nadie espere por ella; y **publicar**, que solo mueve el alias si el índice pasó todo (los permisos, la sombra y el examen de la estación 9), hace una prueba de humo y **regresa sola** si algo sale mal. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/rag/indice-nuevo/

## Arranque

```bash
brew install llama.cpp                 # llama-server 1.1.0 o más nuevo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py                # una vez: ≈ 4.2 GB de Hugging Face, cada archivo con su sha256
python mundo/crear.py
python verificar.py mundo
```

Sin GPU, sin nube y sin Docker: todo son procesos de tu Mac. Si ya hiciste la estación 10, `DOJO_MODELOS=/ruta/a/rag-empaquetado/modelo python mundo/modelos.py` toma de ahí los cuatro modelos que ya tienes y solo baja el nuevo (≈ 0.3 GB). Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El corpus, el directorio, el golden set, los avisos de permisos y las preguntas del día (`entrada/`), los modelos (`modelos.py`), lo que arma el almacén (`crear.py`), lo que arranca y para los cinco procesos (`procesos.py`), los avisos que mandan las fuentes (`avisos.py`), la tarde en que se construye el índice (`tarde.py`) y la gente preguntando (`trafico.py`). No se toca. |
| `almacen/` y `modelo/` | La entrada, la cola de avisos de permisos, las llaves y los cinco modelos. Los escribe el mundo. |
| `pipeline/carril.py`, `candidato.py`, `vivo.py`, `sombra.py`, `publicar.py` | Tu código. Cada archivo trae arriba su contrato. El índice (estación 5), el retrieval (estación 6), la API (estación 8) y el examen (estación 9) vienen dados. |
| `indices/` | Una carpeta por índice, `alias.json` y lo que anotan el carril y tus publicaciones. |
| `config.yaml` | Lo de las estaciones 5 a 9 y, desde `candidato`, lo de esta. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`; impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Al terminar el día: `python mundo/procesos.py parar`. Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py` (guarda tus cinco archivos en `.respaldo/`).

## Créditos

Todo el contenido es ficticio: el marketplace, las personas, los documentos, las preguntas y las calificaciones. Los modelos son de sus autores: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) e [intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) (MIT), [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0), [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) y [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor de los modelos es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); la API usa [FastAPI](https://fastapi.tiangolo.com) (MIT) y [uvicorn](https://www.uvicorn.org) (BSD-3-Clause).
