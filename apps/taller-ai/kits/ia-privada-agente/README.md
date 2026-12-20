# Dojo · IA Privada · Estación 9: Tu agente, al despacho

Un mini-proyecto para practicar la novena estación de IA Privada: llevar **el agente del entrenamiento «Agentes»** (su bucle, sus topes, su examen) **al despacho de abogados**. El agente ahora lee expedientes de verdad (60 expedientes ficticios con su ACL), así que lo que cambia es **quién pregunta y qué puede ver**: escribes un **servidor MCP propio** con 3 tools de solo lectura (`buscar_expedientes`, `leer_pagina`, `comparar_clausulas`), la **identidad** que llega en un token con los datos de Entra ID y la **ACL** dentro de cada tool, el nombre **«agente»** en el gateway con **su clave y su cuota** por persona y la **afinidad de sesión**, los **topes del despacho**, la tarea grande como **map-reduce**, el **registro** de tool calls sin texto y el **examen** que decide si entra. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/ia-privada/agente/

## Dónde corre

Todo en tu Mac, sin GPU y sin nube. Las dos copias del modelo son **llama-server de verdad** con Qwen3 4B (en el despacho, 3 copias de Qwen3 32B en vLLM, una por L40S); `chat-grande` y `agente` son dos nombres del gateway sobre esas mismas copias. El gateway es **LiteLLM 1.111.0 de verdad**, con su base en un Postgres en Docker. Tu servidor MCP usa la biblioteca oficial `mcp` 2.3.0 por Streamable HTTP. Entra ID es un **emisor de tokens de juguete** (`mundo/emisor.py`) que firma tokens con los mismos datos que manda Entra ID. La zona es **sandbox-exec** de macOS: lo que corre dentro no puede abrir ninguna conexión fuera de 127.0.0.1.

## Arranque

```bash
brew install llama.cpp                 # llama-server 1.2.0 o más nuevo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python mundo/modelos.py                # una vez: ≈ 2.5 GB de Hugging Face, cada archivo con su sha256
python mundo/preparar.py               # una vez: el cliente de la base de LiteLLM (Prisma)
python mundo/motores.py arrancar       # Postgres y las dos copias de Qwen3 4B, dentro de la zona
python mundo/red.py probar             # desde la zona, internet no se ve
python verificar.py mundo
```

Necesitas Python 3.11 o más nuevo, Docker Desktop abierto (para Postgres) e internet solo para instalar y bajar los modelos. Si ya tienes los modelos de otra estación (el mundo de «Agentes» trae el 4B), `DOJO_MODELOS=/ruta/a/su/carpeta/modelo python mundo/modelos.py` los enlaza en vez de bajarlos. Con todo arriba, las dos copias usan ≈ 3.5 GB de memoria cada una y el gateway y tu servidor ≈ 0.2 GB: ≈ 7.2 GB, más ≈ 44 MB de Postgres en Docker (medido con `python pipeline/medir.py memoria` en una Mac con 16 GB). Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | El despacho: las copias y Postgres (`motores.py`), el gateway (`gateway.py`), tu servidor MCP en la zona (`servidor.py`), la zona (`red.py`, `red/`), el emisor de tokens (`emisor.py`), los expedientes y el directorio (`datos/`), el catálogo de modelos, `preparar.py`, `reiniciar.py` y el esqueleto. No se toca. |
| `motores.env`, `gateway.env` | Cómo se sirven las copias y las variables del gateway. Vienen dados. |
| `gateway.yaml` | El gateway del despacho con `chat-grande`. Le agregas «agente» (paso 4). |
| `pipeline/` | Lo dado (el agente, el cliente MCP, la búsqueda, el contador de tokens, el examen y las mediciones) y lo que escribes tú: `servidor_mcp.py`, `identidad.py`, `claves.py`, `topes.py`, `mapreduce.py`, `registro.py` y `aceptar.py`. Cada archivo trae arriba su contrato. |
| `examen/tareas.json` | Las 28 tareas del examen, con la tabla esperada de cada una. |
| `agente.env` | Las claves de agente (una por persona): lo escribe `pipeline/claves.py`. |
| `resultados/` | Lo que escriben el examen y las mediciones. |
| `verificar.py` / `romper.py` | Los 13 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python mundo/reiniciar.py` (también borra la base del gateway y el registro).

## Créditos

Todo el contenido es ficticio: el despacho, los clientes, las contrapartes, las personas, los expedientes y las cifras. El modelo es de sus autores: [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org); el tokenizer, de [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) (Apache-2.0). El gateway es [LiteLLM](https://github.com/BerriAI/litellm) (MIT, salvo la carpeta `enterprise/`); las copias, [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT); el servidor MCP usa [la biblioteca oficial de MCP para Python](https://github.com/modelcontextprotocol/python-sdk) (MIT) y [uvicorn](https://www.uvicorn.org) (BSD).
