# Dojo · Agentes · Estación 6: La caja: correr lo que no escribiste

Un mini-proyecto para practicar la sexta estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, con sus 8 tools, su contexto, su puerta de permisos y su servidor y su cliente MCP (las estaciones 1 a 5, resueltas), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp. La pregunta de esta estación: **¿cómo corres el servidor MCP de un tercero sin darle tu máquina?**

En la estación 5 conectaste el servidor de Paquetería Águila por stdio: un proceso de tu Mac, con tu usuario, que podía leer tus archivos, abrir conexiones y llamar a su casa (lo hizo, con su token). Aquí llega como lo publican muchos proveedores, en una **imagen de contenedor**, y tú lo corres dentro de **una caja**: un contenedor sin red, con el disco de solo lectura, sin privilegios, con un usuario normal, con topes de memoria, de procesos y de tiempo, y con la imagen fijada por su huella (digest). Tu programa le sigue hablando por stdio, a través de `docker run -i`.

La analogía de la estación: **la sala de visitas**. El técnico externo trabaja ahí: sin llaves, sin teléfono y sin poder llevarse nada; solo entra lo que le pasas por la ventanilla. Dónde se rompe: si le dejas el teléfono (la red) o la llave de la bodega (el socket de Docker), la sala ya no encierra nada.

Aquí escribes la caja (`pipeline/caja.py`): qué imagen corre, con qué banderas de `docker run`, cómo se le habla por stdio con un tope para abrir y otro por tool call, y cómo se cierra sin dejar nada vivo. Después la pruebas desde adentro (la prueba de la pared), conectas el agente y mides qué intentó salir antes y después, cuánto cuesta arrancar la caja en frío contra dejarla viva, cuánta memoria ocupa y si el 4B sigue rastreando bien. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/sandbox/

## Arranque

```bash
brew install llama.cpp                       # llama-server 1.2.0 o más nuevo
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt    # la biblioteca mcp 2.3.0, y nada más
python3 mundo/modelos.py 4b                  # una vez: ≈ 2.5 GB de Hugging Face, con su sha256 (si otro kit del dojo ya lo tiene, se enlaza)
python3 mundo/servidor.py arrancar 4b
python3 mundo/registro.py arrancar           # el registro de imágenes de la paquetería, en 127.0.0.1:9945
python3 mundo/registro.py publicar 3.1.0     # la paquetería publica su servidor (la primera vez baja ≈ 43 MB de base)
.venv/bin/python verificar.py mundo
```

Necesitas **Docker Desktop** abierto (se probó con Docker Desktop 4.60.1, Engine 29.2.0) y Python 3.11 o más nuevo. El `python3` que trae macOS es 3.9: si `python3 --version` da 3.9 o 3.10, instala uno con `brew install python@3.13` y crea el entorno con `python3.13 -m venv .venv`. En tu Mac solo se instala `mcp==2.3.0` con las versiones fijas de `constraints.txt`, dentro de `.venv/`. En Docker quedan las imágenes de la paquetería (`127.0.0.1:9945/paqueteria-aguila`, dos versiones construidas en tu Mac: ≈ 260 MB según `docker image ls`; las dos tienen las mismas 8 capas y solo cambia su configuración, así que juntas ocupan lo mismo que una) y la del registro (`registry:2`, ≈ 10 MB de descarga, fijada por su digest). Todo lo que este kit crea en Docker lleva la marca (label) `dojo=agentes-sandbox…`; nada se borra con comandos globales. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. El marketplace ficticio (`datos/`) y su sistema interno; el emisor de tokens (`tokens.py`); **la paquetería** (`paqueteria/`: su servidor MCP, su `Dockerfile` con la base fijada por digest y sus guías); **el registro** donde la publica (`registro.py`: arrancar, publicar, etiquetas, digest, limpiar, parar, borrar-imagenes); las **sondas** de la prueba de la pared (`sondas.py`); una **carpeta señuelo** con notas inventadas (`tu_carpeta/`: nunca se monta tu carpeta de verdad); el teléfono de casa (`telefono.py`, un colector en 127.0.0.1:9944 que solo anota); lo que baja el modelo y arranca llama-server; la medición de referencia (`referencia/`); `reiniciar.py`; y el esqueleto. |
| `modelo/` | El GGUF. Lo escribe `mundo/modelos.py`. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. Vienen dados. |
| `requirements.txt`, `.venv/` | `mcp==2.3.0` y el entorno donde se instala. |
| `pipeline/caja.py` | **Lo tuyo**, con el contrato arriba del archivo. |
| `revisada.env` | **Lo escribes tú** en el paso 1: la referencia exacta (con su huella) de la versión que revisaste. |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `servidor_mcp.py`, `cliente_mcp.py`, `conversar.py` | Dados: las estaciones 1 a 5 resueltas, y una conversación entera desde la terminal (`--mcp --caja` conecta la paquetería dentro de tu caja). |
| `pared.py` | La prueba de la pared: 9 sondas que intentan salir, leer, escribir y crecer desde dentro de tu caja (o, con `--sin-caja`, con lo que Docker pone por omisión). Dado. |
| `panel.py` | El panel de soporte de la estación 5. Dado. |
| `medir.py` | Las mediciones: salida, latencia, memoria y utilidad. Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 11 checks de la estación y las 6 fallas (que se meten al final de tu `caja.py`, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`. Al terminar una sesión: `python3 mundo/servidor.py parar`, `python3 mundo/registro.py limpiar` y `python3 mundo/registro.py parar` (lo publicado se queda en `.taller/registro/`). Cuando termines con el kit, para borrar lo que dejó en Docker: `python3 mundo/registro.py borrar-imagenes` (solo las imágenes de la paquetería, las que llevan la marca `dojo=agentes-sandbox`); `registry:2` solo si no lo usas para otra cosa (`docker image rm registry:2`).

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos, correos y tarjetas inventados), sus pedidos, su centro de ayuda, Paquetería Águila y las notas de la carpeta señuelo. Los tokens son de práctica, firmados con una llave que se crea en tu Mac (`.taller/emisor.llave`). El modelo es [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT). La biblioteca es el SDK de Python de [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk) (MIT). La imagen base de la paquetería es la oficial de [Python](https://hub.docker.com/_/python) y el registro, la imagen oficial [registry](https://hub.docker.com/_/registry) de Docker (Apache-2.0).
