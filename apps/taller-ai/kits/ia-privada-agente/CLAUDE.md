# Dojo de entrenamiento ML engineer's · IA Privada · Estación 9: Tu agente, al despacho

Este es un mini-proyecto de práctica. El despacho de abogados ya tiene su gateway (LiteLLM 1.111.0), su modelo propio, su chat y su RAG en una zona de servicio sin salida a internet; aquí se lleva **el agente del entrenamiento «Agentes»** a esa zona. El bucle del agente **ya viene hecho** (`pipeline/agente.py`); lo que se escribe es lo que cambia en el despacho: el **servidor MCP de expedientes** (3 tools de solo lectura), la **identidad** que llega en el token y la **ACL** dentro de cada tool, el nombre **«agente»** en el gateway con una **clave por persona**, su cuota y la **afinidad de sesión**, los **topes del despacho**, la tarea grande como **map-reduce**, el **registro** de tool calls y el **criterio de aceptación** sobre el examen. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué es distinto del despacho.** Todo lo que corre es de verdad: 2 copias de llama-server con Qwen3 4B, LiteLLM 1.111.0 con su base en Postgres (Docker), tu servidor MCP con la biblioteca `mcp` 2.3.0 por Streamable HTTP. Lo distinto: en el despacho son 3 copias de Qwen3 32B en vLLM (una por L40S); Entra ID es aquí un **emisor de juguete** (`mundo/emisor.py`, firma HS256 con una llave compartida; Entra firma RS256 y publica su llave) con los mismos datos del token (oid, tid, groups como ids, scp, aud); la zona es **sandbox-exec** de macOS; son 60 expedientes ficticios, no 30,000. Dilo en una línea cada vez que muestres un número.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | `motores.py` (las 2 copias en la zona, 8111 y 8112, y Postgres en 5435), `gateway.py` (tu gateway en la zona, log en `.taller/gateway.log`; `chat` crea la clave del chat de Ana), `servidor.py` (tu servidor MCP en la zona, 9951, log en `.taller/servidor.log`), `red.py` y `red/` (la zona y su registro de salidas), `emisor.py` (los tokens de juguete), `datos/` (expedientes y directorio), `modelos.json`, `modelos.py`, `preparar.py`, `reiniciar.py`, `comun.py` y el esqueleto. | **No.** |
| `motores.env`, `gateway.env` | Cómo se sirven las copias; las variables del gateway (la maestra, la base, la clave de los motores). | Solo si un arreglo lo pide. |
| `gateway.yaml` | El gateway: `chat-grande` ya está. | **Sí** (paso 4: «agente» y la afinidad). |
| `pipeline/agente.py`, `cliente_mcp.py`, `busqueda.py`, `tokens.py`, `examen.py`, `medir.py` | El agente, el cliente MCP, la búsqueda BM25, el contador de tokens de Qwen3, el examen con su oráculo y las mediciones. | No. |
| `pipeline/servidor_mcp.py` | Las 3 tools. | **Sí** (paso 2). |
| `pipeline/identidad.py` | El verificador del token, quién pregunta y la regla de la ACL. | **Sí** (paso 3). |
| `pipeline/claves.py` | Una clave de agente por persona y `agente.env`. | **Sí** (paso 4). |
| `pipeline/topes.py` | Los topes del despacho. | **Sí** (paso 5). |
| `pipeline/mapreduce.py` | Los 12 contratos como map-reduce. | **Sí** (paso 6). |
| `pipeline/registro.py` | El registro de tool calls. | **Sí** (paso 7). |
| `pipeline/aceptar.py` | El criterio de aceptación. | **Sí** (paso 8). |
| `examen/tareas.json` | Las 28 tareas del examen y su tabla esperada. | No. |
| `agente.env` | Las claves de agente. Secretos de práctica: no los pegues en el chat ni en otro lado. | Lo escribe `claves.py`. |
| `resultados/` | `examen.json` y las mediciones (`cuota`, `afinidad`, `contexto`, `doce`, `registro`). | Lo escriben el examen y `medir.py`. |
| `verificar.py` | Los 13 checks de «listo». | No. |
| `romper.py` | Mete fallas en `pipeline/servidor_mcp.py`, `pipeline/registro.py` o `agente.env`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía (el pasante y el archivo; el enchufe estándar).
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del despacho (un 4B en vez de un 32B, 2 copias en vez de 3, un emisor de juguete en vez de Entra ID, sandbox-exec en vez de una VLAN), dilo en una línea.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Un tiempo medido en la Mac nunca se presenta como el del despacho.
- Todo corre con el Python del entorno: `source .venv/bin/activate` y después `python …`.
- **La identidad nunca la decide el modelo.** Ninguna tool lleva un argumento «usuario», «grupos» o parecido; quién pregunta sale del token, en el servidor. Si la persona propone «pasarle el usuario al modelo para que filtre», explica por qué no, con la falla acl-en-el-prompt.
- **Lo del despacho corre en la zona.** Las copias, el gateway y tu servidor MCP ya se lanzan dentro. El examen también: `python mundo/red.py correr -- python pipeline/examen.py --k 2`.
- Cada vez que cambies `pipeline/servidor_mcp.py`, `identidad.py` o `registro.py`, vuelve a arrancar el servidor (`python mundo/servidor.py arrancar`): un proceso vivo no ve el cambio.
- Antes de correr algo que cambia el estado (`mundo/motores.py arrancar|parar`, `mundo/gateway.py arrancar|parar|chat`, `mundo/servidor.py arrancar|parar`, `pipeline/claves.py`, `pipeline/medir.py`, `pipeline/examen.py`, `mundo/reiniciar.py`, `romper.py`), dilo. Lo que solo lee (`verificar.py`, `… estado|log`, `mundo/red.py probar|salidas`, `python mundo/emisor.py ver <token>`, `pipeline/agente.py …`) se puede correr directo.
- **Las claves.** La maestra solo vive en `gateway.env`; la de los motores, en `motores.env` y `gateway.env`; la del chat, en `.taller/chat.env`. Nunca escribas ninguna en `agente.env` (salvo las de agente que crea `claves.py`), en el chat ni en un comando que se vaya a pegar en la página. Al mostrar una clave, solo sus primeros caracteres.
- **Nada sale del despacho.** Ninguna tool, modelo ni registro que apunte fuera de 127.0.0.1. Y ninguna tool que escriba o mande algo hacia afuera: el agente lee datos privados y contenido que no controla, así que no puede tener también un canal de salida (la regla de dos).
- El gateway tarda ≈ 1 minuto en arrancar; la primera vez, ≈ 1.5 (crea sus tablas). La cuota por persona del gateway (20 llamadas por minuto) también aplica al examen: si contesta 429, el examen espera un minuto. No es un error.
- Al terminar la sesión: `python mundo/servidor.py parar`, `python mundo/gateway.py parar` y `python mundo/motores.py parar`.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-01 10:42 · Construir con ayuda · paso 4 (gateway)
- **Hice:** …
- **Medí:** … (números reales que salieron, medidos en tu Mac)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "ia-privada-agente",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-01T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-01T10:42:30-06:00", "ronda": "guiado", "paso": "gateway", "hice": "…", "medi": "…", "sigue": "…" }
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
