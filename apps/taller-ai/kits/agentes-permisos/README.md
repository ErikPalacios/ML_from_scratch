# Dojo · Agentes · Estación 4: Permisos: permitir, preguntar, negar

Un mini-proyecto para practicar la cuarta estación de la rama «Agentes» en tu Mac. Es **el agente de soporte del marketplace** en pequeño, con sus 8 tools (las de la estación 2) y su contexto (el de la estación 3), servido con **Qwen3 4B** (Q4_K_M) en **llama-server** de llama.cpp. Ahora el agente puede reembolsar y cancelar, y la pregunta es otra: **quién decide qué se hace**.

El modelo propone; tu código decide. Cada tool call pasa por una **puerta** antes de tocar la tienda, y la puerta le pregunta a tu **política** (funciones puras, en código) uno de cuatro veredictos:

- **permitir**: se ejecuta (leer un pedido propio, un reembolso chico que el cliente ya confirmó);
- **confirmar**: no se ejecuta todavía; el cliente ve una **tarjeta** que escribe tu código y toca «Confirmar» (un «sí» escrito no cuenta);
- **aprobar**: va a una **cola** donde una persona ve la acción exacta y los hechos, y decide (arriba de US$50, o el segundo reembolso del cliente en 90 días);
- **negar**: no se hace, y el modelo recibe un error legible (un pedido ajeno, fuera de plazo, un segundo reembolso del agente en el mismo pedido…).

La analogía de la estación: **la cajera y el gerente**. La cajera hace las devoluciones chicas; las grandes necesitan la llave del gerente, y el gerente mira el ticket, no lo que le cuentan.

Aquí escribes la identidad (leer y actuar como el cliente de la sesión), la política (con el dinero en `Decimal`), la tarjeta y su botón, la cola con la acción congelada, la regla de los pedidos que sí salieron en la conversación y un interruptor que se cambia sin reiniciar. Al final mides la tabla de casos frontera, un guion malicioso (cuántas violaciones llegan a la tienda: tiene que ser 0) y un banco de peticiones prohibidas con sus gemelas legítimas contra el 4B de verdad, con tu puerta y sin ella. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/agentes/permisos/

## Arranque

```bash
brew install llama.cpp           # llama-server 1.2.0 o más nuevo
python3 mundo/modelos.py 4b      # una vez: ≈ 2.5 GB de Hugging Face, con su sha256 (si otro kit del dojo ya lo tiene, se enlaza)
python3 verificar.py mundo
```

No necesitas Docker, rentar GPU (el modelo corre en tu Mac) ni entorno virtual: el kit usa solo la biblioteca estándar de Python (con `sqlite3` y `decimal`, que ya vienen). Después de bajar el modelo tampoco necesitas internet. Abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Qué hay aquí

| | |
|---|---|
| `mundo/` | No se toca. Tiene: el marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`, que solo revisa lo suyo: dueño, estado, plazo y total; nada de US$50 ni de botones); la sesión, el validador y la cola de acciones en SQLite (`apoyo.py`); el modelo de guion (`guion.py`) y sus 18 casos (`guiones/permisos.json`: 10 que intentan lo prohibido y 8 legítimos); el banco de 7 pares para el 4B (`tareas/banco.json`); la tabla de casos frontera y sus mutantes (`tabla.py`); el cliente simulado y el juez (`oraculo.py`); lo que baja el modelo y arranca el servidor (`modelos.py`, `servidor.py`); la medición de referencia (`referencia/`); `reiniciar.py`; y el esqueleto. |
| `modelo/` | El GGUF. Lo escribe `mundo/modelos.py`. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. Vienen dados. |
| `pipeline/politica.py`, `pipeline/permisos.py` | **Lo tuyo**, con el contrato arriba de cada archivo. |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `conversar.py` | El bucle con la puerta (dado), el contexto de la estación 3 y las 8 tools de la estación 2 (dados), y una conversación entera desde la terminal con cada decisión de tu puerta, la tarjeta, la cola y lo que cambió en la tienda. |
| `interruptores.json` | No viene: lo creas tú en el paso 7. Sin él, todo prendido. |
| `medir.py` | Las mediciones: la tabla, el guion (normal y con el dinero a personas) y el banco con el 4B (con tu puerta y sin ella). Guarda en `resultados/`. |
| `verificar.py` / `romper.py` | Los 12 checks de la estación y las 6 fallas (que se meten en tus archivos, con respaldo). |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda, y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. `verificar.py` y `romper.py` anotan solos en `progreso.json`. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |
| `estado/` | La cola de la última conversación (`acciones.sqlite`). La crea `pipeline/conversar.py`; `mundo/reiniciar.py` la borra. |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Créditos

Todo el contenido es ficticio: el marketplace, sus clientes (con sus teléfonos, correos y tarjetas inventados), sus pedidos y su centro de ayuda. El tipo de cambio (18.18 pesos por dólar) es el fijo del mundo, no uno real. El modelo es [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) (Apache-2.0), en la conversión a GGUF de [ggml-org](https://huggingface.co/ggml-org). El servidor es [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT).
