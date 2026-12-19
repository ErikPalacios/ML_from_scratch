# Dojo · Agentes · Estación 3: Contexto y memoria

Un mini-proyecto para practicar la tercera estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, con sus 8 tools (las de la estación 2, ya hechas), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp, ahora en **conversaciones largas**: clientes que preguntan de varios pedidos y pegan chats, correos y pólizas enteras.

El modelo trabaja en un escritorio donde caben 8,192 tokens (su **ventana de contexto**). Cada llamada vuelve a poner todo encima: las reglas, las 8 tools, cada mensaje y cada resultado. Sin cuidado, en el turno 10 ya no cabe y el servidor contesta un error. Aquí escribes lo que mantiene el escritorio en orden:

- **contar** los tokens como los cuenta el servidor, antes de llamar;
- un **presupuesto**: si no cabe, no se llama (se pasa a una persona en vez de tronar);
- el **recorte**: los resultados viejos de las tools se vuelven un talón con lo necesario para volver a pedirlos;
- los **hechos** y la **compactación**: lo que no se puede perder (pedidos, folios, montos, pendientes) lo guarda tu código, y los turnos viejos se reemplazan por ese bloque;
- un **principio que no cambia**, para que el servidor reuse lo que ya leyó (el caché del prefijo);
- un **registro de pasos** en SQLite: si el proceso se cae después de pagar, la conversación sigue sin pagar dos veces;
- una **memoria** entre conversaciones hecha solo de lo que devolvieron las tools, nunca de lo que escribió el cliente.

Al final mides las 4 conversaciones largas con tres modos (sin nada, solo recorte, completo), el caché del prefijo, lo que pierde un resumen escrito por el modelo y una caída justo después de pagar. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/contexto/

## Arranque

```bash
brew install llama.cpp           # llama-server 1.2.0 o más nuevo
python3 mundo/modelos.py 4b      # una vez: ≈ 2.5 GB de Hugging Face, con su sha256 (si otro kit del dojo ya lo tiene, se enlaza)
python3 verificar.py mundo
```

No necesitas Docker, rentar GPU (el modelo corre en tu Mac) ni entorno virtual: el kit usa solo la biblioteca estándar de Python (con `sqlite3`, que ya viene). Después de bajar el modelo tampoco necesitas internet. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. Tiene: el marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`, que ahora puede «caerse» justo después de aplicar un efecto y deja consultar una operación por su llave); la sesión y el validador (`apoyo.py`); el modelo de guion (`guion.py` y `guiones/`), que cuenta los tokens con el servidor de verdad y contesta su mismo error de contexto; las 4 conversaciones largas (`tareas/largas.json`); `oraculo.py`, que dice si una conversación se resolvió; lo que baja el modelo y arranca el servidor (`modelos.py`, `servidor.py`); la medición de referencia (`referencia/`); `reiniciar.py`; y el esqueleto. |
| `modelo/` | El GGUF. Lo escribe `mundo/modelos.py`. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo (la ventana de 8,192) y cómo se porta el agente (`MODO=nada\|recorte\|completo`). Vienen dados. |
| `pipeline/contexto.py`, `registro.py`, `memoria.py` | **Lo tuyo**, con el contrato arriba de cada archivo. |
| `pipeline/bucle.py`, `pipeline/tools.py`, `pipeline/conversar.py` | El bucle (dado), las 8 tools de la estación 2 (dadas) y una conversación entera desde la terminal, con sus tokens por llamada. |
| `medir.py` | Las mediciones: la escalera de tokens, las conversaciones largas con los tres modos, el caché, el resumen del modelo, el bloque de hechos y la caída después de pagar. Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 11 checks de la estación y las 6 fallas (que se meten en tus archivos, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |
| `estado/` | Lo que el agente guarda entre corridas: `registro.sqlite` y `memoria/`. Lo crean tus archivos; `mundo/reiniciar.py` lo borra. |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos, correos y tarjetas inventados), sus pedidos, sus chats y su centro de ayuda. El modelo es [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT).
