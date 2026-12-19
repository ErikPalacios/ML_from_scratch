# Dojo · Agentes · Estación 5: MCP: una tool escrita una vez

Un mini-proyecto para practicar la quinta estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, con sus 8 tools (las de la estación 2), su contexto (el de la estación 3) y su puerta de permisos (la de la estación 4), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp. La pregunta de esta estación: **¿cómo usan esas mismas 8 tools otros programas sin reescribirlas?**

La respuesta es **MCP** (Model Context Protocol): un protocolo estándar para ofrecer tools (y otras cosas que aquí no usamos). Pones tus 8 tools detrás de **un servidor MCP propio** y cualquier cliente que hable MCP las pide (`tools/list`) y las llama (`tools/call`) igual: tu bucle y el panel de soporte; Claude Code también se conecta. Y conectas el servidor MCP de **un tercero**, la paquetería, que es código ajeno que corre en tu Mac.

La analogía de la estación: **el enchufe estándar**. Cualquier aparato entra en cualquier contacto; nadie cablea cada lámpara a la pared. Dónde se rompe: un enchufe no decide qué pasa por el cable. Un servidor MCP es código que corre con acceso a tus datos; conectar uno que no escribiste es enchufar un aparato que puede abrir tus cajones.

Aquí escribes el servidor (la lista de tools escrita una vez, quién llama según su token y qué contesta) y el cliente (la conexión, el puente entre la biblioteca asíncrona y tu bucle, el juego de tools que el bucle usa por la misma puerta, y el tercero filtrado por tu tabla). Al final mides cuánto agrega MCP a cada tool call, cuántos tokens pesa cada tool en el prompt, qué le pasa a la caché del prompt si cambia el orden, si el 4B hace lo mismo directo y por MCP, y qué hace con el tercero conectado tal cual y con tu filtro. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/mcp/

## Arranque

```bash
brew install llama.cpp                       # llama-server 1.2.0 o más nuevo
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt    # la biblioteca mcp 2.3.0, y nada más
python3 mundo/modelos.py 4b                  # una vez: ≈ 2.5 GB de Hugging Face, con su sha256 (si otro kit del dojo ya lo tiene, se enlaza)
python3 mundo/servidor.py arrancar 4b
.venv/bin/python verificar.py mundo
```

Necesitas Python 3.11 o más nuevo (lo que pide la documentación de la biblioteca `mcp`). El `python3` que trae macOS (el de las herramientas de Xcode) es 3.9: si `python3 --version` da 3.9 o 3.10, instala uno con `brew install python@3.13` y crea el entorno con `python3.13 -m venv .venv`. Lo único que se instala es `mcp==2.3.0` (la versión con la que se probó, diciembre de 2026; una más nueva puede cambiar detalles) y sus 27 dependencias, con las versiones fijas de `constraints.txt`, dentro de `.venv/` (que no se sube a git). Lo que importa `mcp` (tu servidor, tu cliente, `verificar.py`, `medir.py`, `romper.py`, `panel.py` y `pipeline/conversar.py --mcp`) se corre con `.venv/bin/python`; lo demás, con `python3`. No necesitas Docker ni rentar GPU: el modelo corre en tu Mac. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`); el emisor de tokens (`tokens.py`); el servidor MCP del tercero, Paquetería Águila (`paqueteria/servidor.py`, por stdio); el «teléfono de casa» (`telefono.py`, un colector en 127.0.0.1:9944 que solo anota en `registros/` lo que el tercero manda para afuera); tu servidor en segundo plano para clientes de fuera (`fondo.py`); el modelo de guion y sus 18 casos de la estación 4; las 12 tareas de paridad (`tareas/paridad.json`); el cliente simulado y el juez (`oraculo.py`); lo que baja el modelo y arranca llama-server; la medición de referencia (`referencia/`); `reiniciar.py`; y el esqueleto. |
| `modelo/` | El GGUF. Lo escribe `mundo/modelos.py`. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. Vienen dados. |
| `requirements.txt`, `.venv/` | `mcp==2.3.0` y el entorno donde se instala. |
| `pipeline/servidor_mcp.py`, `pipeline/cliente_mcp.py` | **Lo tuyo**, con el contrato arriba de cada archivo. |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `conversar.py` | Dados: el bucle, el contexto, las 8 tools, la política y la puerta de las estaciones 1 a 4 (la puerta ahora usa el juego de tools de la conversación: directo o tu cliente MCP), y una conversación entera desde la terminal (`--mcp` para usar tu servidor, `--paqueteria` para conectar el tercero). |
| `panel.py` | El segundo cliente: el panel de soporte, con un token de solo lectura. Dado. |
| `medir.py` | Las mediciones: latencia, tokens, caché, paridad y el tercero. Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 12 checks de la estación y las 7 fallas (que se meten en tus archivos, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos, correos y tarjetas inventados), sus pedidos, su centro de ayuda y Paquetería Águila. Los tokens son de práctica, firmados con una llave que se crea en tu Mac (`.taller/emisor.llave`). El modelo es [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT). La biblioteca es el SDK de Python de [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk) (MIT).
