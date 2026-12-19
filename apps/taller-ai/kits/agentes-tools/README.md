# Dojo · Agentes · Estación 2: Tools bien diseñadas

Un mini-proyecto para practicar la segunda estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, ahora con sus 8 **tools**: tres que leen (`get_order`, `get_shipment_tracking`, `search_help_center`), tres que escriben (`update_shipping_address`, `create_return_label`, `escalate_to_human`) y dos que mueven dinero o no tienen vuelta (`issue_refund`, `cancel_order`). Se sirve **Qwen3 4B** (Q4_K_M) con **llama-server** de llama.cpp.

El bucle ya está hecho (es el de la estación 1). Aquí escribes las tools que conectan al modelo con el sistema de la tienda, como un formulario bien hecho y no uno que deja escribir lo que sea:

- **esquemas** estrictos, sin campos de más y **sin `customer_id`**: el cliente sale de la sesión, nunca del modelo;
- **descripciones** que dicen cuándo usar cada tool y cuándo no;
- **resultados cortos**: la ciudad y no la calle, nada del teléfono ni de la tarjeta, ≤ 2,000 caracteres;
- un **timeout** de 3 s, el **reintento** solo en las que leen y una **llave de idempotencia** en las que escriben;
- **errores** que el modelo puede leer: qué pasó y qué hacer, nunca un traceback.

Al final mides lo mismo con la versión apurada (`mundo/tools_v0.py`) y con la tuya: la tool correcta en 40 peticiones, lo que cuestan las definiciones en tokens, cuántas veces el modelo se corrige con cada clase de error y cuántos reembolsos se pagan dos veces. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/tools/

## Arranque

```bash
brew install llama.cpp           # llama-server 1.2.0 o más nuevo
python3 mundo/modelos.py 4b      # una vez: ≈ 2.5 GB de Hugging Face, con su sha256
python3 verificar.py mundo
```

Para medir también los tamaños chicos (paso 8), baja `python3 mundo/modelos.py 1.7b` (≈ 1.3 GB) y `0.6b` (≈ 0.8 GB). Si otro kit del dojo ya los tiene, se enlazan sin bajar nada.

No necesitas Docker, rentar GPU ni entorno virtual: el modelo corre en tu Mac, y el kit usa solo la biblioteca estándar de Python. Después de bajar los modelos tampoco necesitas internet. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. Tiene: el marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`), que devuelve registros completos y errores de sistema; la sesión, el validador de esquemas y la política base del dinero (`apoyo.py`); la versión apurada de las tools (`tools_v0.py`) y las del mundo común (`tools_comun.py`), para comparar; el modelo de guion (`guion.py` y `guiones/`); las 40 peticiones de la medición (`tareas/sueltas.json`); lo que baja los modelos y arranca el servidor (`modelos.py`, `servidor.py`); la medición de referencia (`referencia/`); `reiniciar.py`; y el esqueleto. |
| `modelo/` | Los GGUF. Los escribe `mundo/modelos.py`. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. Vienen dados. |
| `pipeline/tools.py` | **Tus tools**, con el contrato arriba del archivo. |
| `pipeline/bucle.py`, `pipeline/turno.py` | El bucle (dado, de la estación 1) y un turno desde la terminal, con tus tools o con las de la versión 0. |
| `medir.py` | Las mediciones: las 40 peticiones, los tokens, los errores, los duplicados y la gramática. Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas (que se meten en tu `pipeline/tools.py`, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos, correos y tarjetas inventados), sus pedidos y su centro de ayuda. Los modelos son [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B), [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) y [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT).
