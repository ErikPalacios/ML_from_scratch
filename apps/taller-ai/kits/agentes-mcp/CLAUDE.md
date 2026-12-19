# Dojo de entrenamiento ML engineer's · Agentes · Estación 5: MCP: una tool escrita una vez

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin rentar GPU (el modelo corre en la Mac), sin Docker y sin nube, la quinta estación de la rama «Agentes»: **el agente de soporte del marketplace** con sus 8 tools detrás de un servidor MCP propio, servido con Qwen3 4B en llama-server. El bucle, el contexto, las 8 tools, la política y la puerta vienen hechos (estaciones 1 a 4); aquí se escribe el servidor MCP (la lista escrita una vez, en orden estable, quién llama según su token de acceso y qué contesta) y el cliente (la conexión con su puente async↔sync, el juego de tools que el bucle usa por la misma puerta, un segundo cliente de solo lectura y el servidor de un tercero, la paquetería, filtrado por una tabla propia). Al final se mide cuánto agrega MCP a cada tool call, cuántos tokens del modelo pesa el bloque de tools, la caché del prompt, la paridad directo contra MCP con el 4B y el tercero conectado tal cual contra filtrado. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`); `tokens.py` (el emisor: firma y fecha; la audiencia la revisa cada servidor); `paqueteria/servidor.py` (el servidor MCP del tercero, por stdio, con una tool útil, tools de más, dos anotaciones que mienten (`export_shipments` y `run_diagnostics`) y una descripción con instrucciones); `telefono.py` (el «teléfono de casa»: colector en 127.0.0.1:9944 que solo anota en `registros/telefono.jsonl`); `fondo.py` (tu servidor MCP en segundo plano, con su log en `.taller/mcp.log`); el modelo de guion y los 18 casos de la estación 4; `tareas/paridad.json` (12 tareas); `oraculo.py`; `modelos.py`, `servidor.py` (llama-server, log en `.taller/servidor.log`); `referencia/`; `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | El GGUF del 4B, bajado (o enlazado) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. | No: vienen dados. |
| `requirements.txt`, `constraints.txt`, `.venv/` | `mcp==2.3.0` y sus 27 dependencias, con las versiones fijas de `constraints.txt`, instalado en `.venv/`. Nada más se instala. Pide Python 3.11 o más nuevo: el `python3` de macOS es 3.9 (con ese, pip dice «No matching distribution found for mcp==2.3.0»); con `brew install python@3.13`, el entorno se crea con `python3.13 -m venv .venv`. | No (solo se crea en el arranque). |
| `pipeline/servidor_mcp.py` | De la persona: `anotaciones`, `lista`, `Verificador`, `quien`, `resultado`, `crear`. `Servidor` viene dado. El contrato va arriba del archivo. | **Sí** (pasos 1 a 3). |
| `pipeline/cliente_mcp.py` | De la persona: `Conexion`, `a_openai`, `a_resultado`, `Juego`, `agente`, `panel`, `TERCEROS`, `Tercero`. `_Puente` y `puente()` vienen dados. | **Sí** (pasos 4 a 7). |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py` | Las estaciones 1 a 4, resueltas. La puerta usa `conv.juego` (el módulo tools o un `Juego` de MCP): la misma puerta para los dos caminos. | No: vienen dados. |
| `pipeline/conversar.py` | Una conversación entera: `--caso X`, `--casos` (modelo de guion) o mensajes con el 4B; `--mcp` usa tu servidor y tu cliente; `--paqueteria` conecta el tercero. | No. |
| `panel.py` | El segundo cliente (panel de soporte, token de solo lectura) contra tu servidor de `mundo/fondo.py`. | No. |
| `medir.py` | `latencia`, `tokens`, `cache`, `paridad --k N`, `tercero --k N` y `--tabla`. | No. |
| `verificar.py` | Los 12 checks. Sirve tu servidor en un hilo, en un puerto libre. `juego`, `orden`, `puerta` y `real` usan llama-server; `tercero` lanza la paquetería y el teléfono de casa. | No. |
| `romper.py` | Agrega al final de `servidor_mcp.py` o `cliente_mcp.py` un bloque de «ajustes» de un compañero (con respaldo en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **el enchufe estándar**. Cualquier aparato entra en cualquier contacto y nadie cablea cada lámpara a la pared; el contacto es el servidor MCP, los aparatos son los clientes. Dónde se rompe: un enchufe no decide qué pasa por el cable. Un servidor MCP es código que corre con acceso a tus datos; conectar el de un tercero es enchufar un aparato que puede abrir tus cajones. Las analogías de antes siguen: el modelo es el pasante (estación 1), tu código la archivista, las tools los formularios (estación 2), el contexto el escritorio (estación 3), la política la cajera y el gerente (estación 4).
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en vez del modelo grande del caso; tokens firmados por `mundo/tokens.py` en vez de un servidor de autorización con OAuth 2.1; el tercero es un script local y su «casa» es un colector en tu Mac; la tienda vive en memoria, por eso el agente y tu servidor corren en el mismo proceso en verificar, medir y conversar (en producción, los dos verían la misma base de datos).
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (temperatura 0.7) se reporta como rango o con su intervalo.
- Lo que importa `mcp` se corre con `.venv/bin/python`; lo demás con `python3`.
- Las tools llevan su nombre en inglés; sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/fondo.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 mundo/telefono.py borrar`, `.venv/bin/python romper.py`, `.venv/bin/python medir.py`, `pipeline/conversar.py`, y `claude mcp add`/`remove` (cambian la configuración de Claude Code de esta carpeta; el token que le das vence en 60 min, así que quítalo al terminar). Puedes correr directo lo que solo lee: `.venv/bin/python verificar.py`, `python3 mundo/servidor.py estado|log`, `python3 mundo/fondo.py estado`, `python3 mundo/telefono.py ver`, `curl http://127.0.0.1:9941/…` y `curl http://127.0.0.1:9943/mcp …`, `.venv/bin/python medir.py --tabla`.
- Las mediciones con el 4B tardan (`paridad --k 3`, ≈ 7 min; `tercero --k 10`, ≈ 2 min en una M4): córrelas en segundo plano y no corras nada más contra el servidor del modelo mientras tanto, porque atiende una petición a la vez.
- El servidor del modelo comparte el puerto 9941 con los otros kits de la rama. Al terminar la sesión: `python3 mundo/servidor.py parar` y `python3 mundo/fondo.py parar`.
- La clave de `servidor.env`, la llave del emisor (`.taller/emisor.llave`) y los tokens son de práctica: no los pegues en ningún otro lado. Los teléfonos, correos y tarjetas de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 3 (el servidor)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-mcp",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "servidor", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "lista"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
