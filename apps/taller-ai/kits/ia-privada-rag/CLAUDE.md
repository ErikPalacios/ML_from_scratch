# Dojo de entrenamiento ML engineer's · IA Privada · Estación 5: Tu RAG, al despacho

Este es un mini-proyecto de práctica. El despacho de abogados ya tiene su gateway (LiteLLM 1.111.0), su modelo propio y una zona de servicio sin salida a internet; aquí se lleva **el RAG del entrenamiento RAG** (el asistente interno del marketplace: su corpus, su índice, su retrieval, su API con citas y su golden set) a esa zona. **No se reconstruye el RAG**: lo que cambia es dónde y con qué corre. Se escriben la configuración del gateway, la **clave virtual** de tu RAG, el **cliente del despacho** (cuenta tokens con el tokenizer de Qwen3, lee la ventana del gateway, manda un seudónimo), la **medida** de cuánto agrega el gateway, el **inventario de la zona** y un **simulacro** con el motor grande caído. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué es distinto del despacho.** Todo lo que corre es de verdad: llama-server con Qwen3 1.7B (chat-grande) y Qwen3 0.6B (chat-chico, el respaldo), LiteLLM 1.111.0 con su base en Postgres (Docker), tu API con e5 y el reranker. Lo distinto: en el despacho chat-grande es Qwen3 32B en vLLM con 3 copias; la zona es una VLAN sin puerta de enlace con su firewall, y aquí es **sandbox-exec** de macOS (mundo/red/zona.sb); el corpus es el del marketplace (152 chunks), no los 30,000 expedientes. Dilo en una línea cada vez que muestres un número.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | `motores.py` (los dos llama-server en la zona, 8101 y 8104, y Postgres en 5434), `red.py` (correr algo en la zona, probar la pared, ver el registro de salidas), `red/zona.sb` (el perfil de sandbox-exec), `red/sitecustomize.py` (el registro: anota en `.taller/salidas.log` cada intento de un Python de la zona de salir y lo corta), `gateway.py` (arranca tu gateway en la zona, log en `.taller/gateway.log`), `api.py` (arranca tu API en la zona, log en `.taller/api.log`), `entrada/` (corpus, directorio y golden set del RAG), `modelos.json`, `modelos.py`, `crear.py`, `preparar.py`, `reiniciar.py`, `comun.py` y el esqueleto. | **No.** |
| `motores.env` | Cómo se sirve cada motor: modelo, HOST, puerto, contexto, razonamiento y la clave de los motores. | Solo si un arreglo lo pide. |
| `config.yaml` | Tu RAG (retrieval, prompt, citas, la API). | No. |
| `pipeline/api.py`, `llm.py` y lo demás del RAG | Tu RAG ya hecho. `api.py` es la versión del despacho: crea su cliente con `despacho.cliente_para(persona)` y su evento `fin` dice qué modelo contestó (`modelo`) y si hubo respaldo (`respaldos`). `llm.py` guarda las cabeceras de cada respuesta. | No. |
| `gateway.env`, `gateway.yaml` | El gateway: sus variables y su configuración. | **Sí** (paso 1). |
| `pipeline/claves.py` | La clave «rag» en el gateway y `rag.env`. | **Sí** (paso 2). |
| `pipeline/despacho.py` | El cliente del despacho. | **Sí** (paso 3). |
| `pipeline/medir.py` | Directo al motor contra por el gateway. | **Sí** (paso 4). |
| `pipeline/inventario.py` | El inventario de la zona. | **Sí** (paso 5). |
| `pipeline/respaldo.py` | El simulacro: se cae el grande. | **Sí** (paso 6). |
| `rag.env` | La clave de tu RAG y la sal de los seudónimos. Secretos de práctica: no los pegues en el chat ni en otro lado. | Lo escribe `claves.py`. |
| `resultados/` | `medir.json`, `inventario.json`, `respaldo.json`. | Lo escribe tu código. |
| `verificar.py` | Los 10 checks de «listo». | No. |
| `romper.py` | Mete fallas en `gateway.env`, `motores.env`, `rag.env` o en la clave «rag» del gateway. Nunca en `pipeline/` ni en `gateway.yaml`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del despacho (un 1.7B en vez de un 32B, sandbox-exec en vez de una VLAN, 14 preguntas de dev en vez de un examen de 200), dilo en una línea.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Un tiempo medido en la Mac nunca se presenta como el del despacho.
- Todo corre con el Python del entorno: `source .venv/bin/activate` y después `python …`.
- **Lo del despacho corre en la zona.** Los motores, el gateway y la API ya se lanzan dentro (`mundo/motores.py`, `mundo/gateway.py`, `mundo/api.py`). Lo que mide o habla con el despacho también: `python mundo/red.py correr -- python pipeline/medir.py` (y `respaldo.py`). El inventario se corre desde afuera, como quien audita: `python pipeline/inventario.py`.
- Antes de correr algo que cambia el estado (`python mundo/motores.py arrancar|parar`, `python mundo/gateway.py arrancar|parar`, `python mundo/api.py arrancar|parar`, `python pipeline/claves.py`, `pipeline/medir.py`, `pipeline/respaldo.py`, `python mundo/reiniciar.py`, `python romper.py`), dilo. Lo que solo lee (`python verificar.py`, `python mundo/motores.py estado|log`, `python mundo/gateway.py estado|log`, `python mundo/red.py probar|salidas`, `python pipeline/claves.py --ver`, `python pipeline/inventario.py`, `python pipeline/preguntar.py …`, `curl` al gateway) se puede correr directo.
- **Las claves.** La maestra solo vive en `gateway.env` y solo la usan los scripts de administración; la de los motores, en `motores.env` y `gateway.env`. Nunca escribas ninguna de las dos en `rag.env`, en el chat ni en un comando que se vaya a pegar en la página. Al mostrar una clave, solo sus primeros caracteres.
- **Nada sale del despacho.** Ningún modelo, respaldo ni herramienta que apunte fuera de 127.0.0.1, aunque «sea solo por si acaso». Si algo intenta salir, se busca por qué, no se abre la pared.
- El gateway tarda ≈ 1 minuto en arrancar (LiteLLM importa mucho); la primera vez, ≈ 2 (crea sus tablas). No es un error.
- Al terminar la sesión: `python mundo/api.py parar`, `python mundo/gateway.py parar` y `python mundo/motores.py parar`.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-01 10:42 · Construir con ayuda · paso 4 (medir)
- **Hice:** …
- **Medí:** … (números reales que salieron, medidos en tu Mac)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "ia-privada-rag",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-01T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-01T10:42:30-06:00", "ronda": "guiado", "paso": "medir", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-01T10:41:02-06:00", "pasan": ["mundo", "entorno"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
