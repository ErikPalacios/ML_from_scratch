# Dojo · Agentes · Estación 1: El bucle, desde cero

Un mini-proyecto para practicar la primera estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, con 2 **tools** de lectura: `get_order` (un pedido del cliente) y `search_help_center` (las políticas). Se sirve **Qwen3 4B** (Q4_K_M) con **llama-server** de llama.cpp.

Construyes el agente sin ningún framework:

- un **prompt de tools** escrito a mano y el **parser** que lee la `<tool_call>` del texto;
- el cliente de la API con el campo `tools`;
- la **validación** antes de ejecutar;
- el **bucle** con sus `tool_call_id`;
- y el **tope** de pasos con un «no terminé» honesto.

Al final mides 40 peticiones fijas con tres tamaños de modelo (4B, 1.7B y 0.6B), con y sin el campo `tools`. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/bucle/

## Arranque

```bash
brew install llama.cpp           # llama-server 1.2.0 o más nuevo
python3 mundo/modelos.py 4b      # una vez: ≈ 2.5 GB de Hugging Face, con su sha256
python3 verificar.py mundo
```

Para medir los tres tamaños (paso 8), baja también `python3 mundo/modelos.py 1.7b` (≈ 1.3 GB) y `0.6b` (≈ 0.8 GB). Si otro kit del dojo ya los tiene, se enlazan sin bajar nada.

No necesitas Docker, GPU ni entorno virtual: el kit usa solo la biblioteca estándar de Python. Después de bajar los modelos tampoco necesitas internet. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. Tiene: el marketplace ficticio (`datos/`, `tienda.py`); las tools con su esquema y su ejecución (`tools.py`); el modelo de guion (`guion.py` y `guiones/`); las 40 peticiones de la medición (`peticiones.json`); lo que baja los modelos y arranca el servidor (`modelos.py`, `servidor.py`); la medición de referencia (`referencia/`); `reiniciar.py`; y el esqueleto. |
| `modelo/` | Los GGUF. Los escribe `mundo/modelos.py`. |
| `servidor.env` y `servir.sh` | Cómo se sirve el modelo y el comando que lo arranca. Vienen dados. |
| `agente.env` | Cómo se porta tu agente: tope de pasos, `max_tokens`, `tool_choice`, temperatura, semilla y timeout. Lo llenas tú. |
| `pipeline/a_mano.py`, `pipeline/bucle.py` | Tu agente, con el contrato arriba de cada archivo. `pipeline/turno.py` lo usa desde la terminal. |
| `medir.py` | Las 40 peticiones contra el modelo que esté arriba, con tu código. Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes, sus pedidos y su centro de ayuda. Los modelos son [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B), [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) y [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) (Apache-2.0), en las conversiones a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT).
