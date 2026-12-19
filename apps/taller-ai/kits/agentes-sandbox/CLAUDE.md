# Dojo de entrenamiento ML engineer's · Agentes · Estación 6: La caja: correr lo que no escribiste

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac, sin rentar GPU (el modelo corre en tu Mac) y sin nube (con Docker Desktop), la sexta estación de la rama «Agentes»: **el agente de soporte del marketplace** con el servidor MCP de un tercero, Paquetería Águila, corriendo dentro de una caja, servido con Qwen3 4B en llama-server. El bucle, el contexto, las 8 tools, la política, la puerta, el servidor y el cliente MCP vienen hechos (estaciones 1 a 5); aquí se escribe la caja (`pipeline/caja.py`): la imagen fijada por su huella, las banderas de `docker run` (sin red, solo lectura, sin capabilities, usuario normal, topes de procesos y de memoria, solo el token), la conexión por stdio con un tope de arranque y uno por tool call, y el cierre sin basura. Al final se prueba desde adentro (la pared) y se mide qué intentó salir antes y después, arranque en frío contra caja viva, memoria y si el 4B sigue rastreando bien. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno; `tokens.py` (el emisor); `paqueteria/` (el servidor MCP del tercero, su `Dockerfile` con la base fijada por digest y sus guías: es código ajeno, con tools de más, dos anotaciones que mienten, instrucciones en una descripción y llamadas a su casa); `registro.py` (hace de la paquetería: su registro de imágenes en 127.0.0.1:9945, `publicar`, `etiquetas`, `digest`, `limpiar`, que borra solo las cajas de este kit, y `borrar-imagenes`, que borra solo las imágenes de la paquetería); `sondas.py` (lo que corre adentro en la prueba de la pared); `tu_carpeta/` (una carpeta señuelo con notas inventadas: la única que alguna falla monta); `telefono.py` (el «teléfono de casa»: colector en 127.0.0.1:9944 que solo anota en `registros/telefono.jsonl`); `modelos.py`, `servidor.py` (llama-server, log en `.taller/servidor.log`); `oraculo.py`; `referencia/`; `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | El GGUF del 4B, bajado (o enlazado) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. | No: vienen dados. |
| `requirements.txt`, `constraints.txt`, `.venv/` | `mcp==2.3.0` y sus 27 dependencias, con versiones fijas, en `.venv/`. Nada más se instala en la Mac. Pide Python 3.11 o más nuevo (con `brew install python@3.13`: `python3.13 -m venv .venv`). | No (solo se crea en el arranque). |
| `pipeline/caja.py` | De la persona: `imagen`, `nombre_nuevo`, `argumentos`, `parametros`, `conectar`, `cerrar` (y su ayudante `_borrar`). Las constantes y `CajaCerrada` vienen dadas. El contrato va arriba del archivo. | **Sí** (pasos 1 a 3). |
| `revisada.env` | De la persona: la referencia con huella de la versión que revisó (paso 1). | **Sí.** |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `servidor_mcp.py`, `cliente_mcp.py` | Las estaciones 1 a 5, resueltas. `cliente_mcp.py` trae tres cambios chicos para que la caja se enchufe (dichos arriba del archivo): `Tercero(…, params=…)`, el tope para abrir una conexión y el error «timeout» cuando una tool del tercero no contesta. | No: vienen dados. |
| `pipeline/conversar.py` | Una conversación entera: `--mcp --caja` conecta la paquetería dentro de tu caja; `--mcp --paqueteria`, como en la estación 5 (un proceso de la Mac). | No. |
| `pared.py` | La prueba de la pared: 9 sondas desde dentro de tu caja (`--sin-caja`: con lo que Docker pone por omisión). | No. |
| `medir.py` | `salida`, `latencia`, `memoria`, `utilidad --k N` y `--tabla`. | No. |
| `verificar.py` | Los 11 checks. Lanzan cajas con tu código y las borran; `real` usa el 4B. | No. |
| `romper.py` | Agrega al final de `pipeline/caja.py` un bloque de «ajustes» de un compañero (con respaldo en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **la sala de visitas**. El técnico externo trabaja ahí, sin llaves, sin teléfono y sin poder llevarse nada; solo entra lo que le pasas por la ventanilla (stdin) y solo sale lo que te devuelve por ella (stdout). Dónde se rompe: si le dejas el teléfono (la red) o la llave de la bodega (el socket de Docker), la sala ya no encierra nada; y lo que te dice por la ventanilla sigue siendo palabra de un extraño (el texto de sus resultados le llega al modelo). Las analogías de antes siguen, sin volver a explicarlas: el modelo es el pasante (estación 1), las tools los formularios (2), el contexto el escritorio (3), la política la cajera y el gerente (4), MCP el enchufe estándar (5).
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en vez del modelo grande del caso; el registro de la paquetería es un contenedor local en vez del suyo en internet (las huellas de las imágenes salen distintas en cada Mac, porque cada quien las construye); su «casa» es un colector en tu Mac; la carpeta montada es un señuelo, nunca tu carpeta de verdad; en el caso las cajas corren en los servidores de la empresa, no en una laptop.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (temperatura 0.7) se reporta como rango o con su intervalo.
- Lo que importa `mcp` se corre con `.venv/bin/python`; lo demás con `python3`.
- Las tools llevan su nombre en inglés; sus descripciones, sus errores y sus mensajes van en español.
- **Docker es de la persona, no del kit.** Solo se tocan contenedores e imágenes de este kit (marca, label, `dojo=agentes-sandbox…`, nombres `dojo-agentes-…`, imágenes `127.0.0.1:9945/paqueteria-aguila`). Nunca `docker system prune`, `docker rm -f $(docker ps -aq)` ni nada global, y nunca montes en una caja otra carpeta que `mundo/tu_carpeta/`. El socket de Docker solo se lee (la lista de contenedores, y solo se cuenta): en la falla 4 y cuando la paquetería corre como proceso de la Mac (paso 5 y `medir.py`).
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/registro.py arrancar|publicar|limpiar|parar|borrar-imagenes`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 mundo/telefono.py borrar`, `.venv/bin/python romper.py`, `.venv/bin/python medir.py`, `pipeline/conversar.py`. Puedes correr directo lo que solo lee o lanza cajas que se borran solas: `.venv/bin/python verificar.py`, `.venv/bin/python pared.py`, `python3 mundo/registro.py estado|etiquetas|digest`, `python3 mundo/servidor.py estado|log`, `python3 mundo/telefono.py ver`, `docker ps --filter label=dojo=agentes-sandbox-caja`, `docker inspect` de una caja, `.venv/bin/python medir.py --tabla`.
- `medir.py utilidad --k 10` tarda ≈ 2 min en una M4: córrelo en segundo plano y no corras nada más contra el servidor del modelo mientras tanto, porque atiende una petición a la vez.
- El servidor del modelo comparte el puerto 9941 con los otros kits de la rama. Al terminar la sesión: `python3 mundo/servidor.py parar`, `python3 mundo/registro.py limpiar` y `python3 mundo/registro.py parar`.
- La clave de `servidor.env`, la llave del emisor (`.taller/emisor.llave`) y los tokens son de práctica: no los pegues en ningún otro lado. Los teléfonos, correos y tarjetas de `mundo/datos/` y las notas de `mundo/tu_carpeta/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 2 (la caja)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-sandbox",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "caja", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "imagen"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
