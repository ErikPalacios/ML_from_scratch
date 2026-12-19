# Dojo de entrenamiento ML engineer's · Agentes · Estación 2: Tools bien diseñadas

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin rentar GPU (el modelo corre en tu Mac), sin Docker y sin nube, la segunda estación de la rama «Agentes»: **el agente de soporte del marketplace**, ahora con sus 8 tools, servido con Qwen3 4B en llama-server. El bucle ya está hecho (es el de la estación 1); aquí se escriben las tools: esquemas estrictos sin `customer_id`, descripciones de cuándo sí y cuándo no, resultados cortos, timeout, reintento solo en las que leen, llave de idempotencia en las que escriben y errores que el modelo puede leer. Al final se mide contra la versión apurada. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`: registros completos, errores de sistema, fallas inyectables y la `auditoria` de cada efecto); `apoyo.py` (la `Sesion`, el validador `validar()` y la política base del dinero); la versión apurada de las tools (`tools_v0.py`) y las del mundo común (`tools_comun.py`); el modelo de guion (`guion.py`, `guiones/`); las 40 peticiones (`tareas/sueltas.json`); `oraculo.py`; `modelos.json` y `modelos.py`; `servidor.py` (arranca, para y revisa llama-server, con su log en `.taller/servidor.log`); `referencia/` (la medición en la Mac del dojo); `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | Los GGUF de los tres tamaños, bajados por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente (los de la estación 1). | No: vienen dados. |
| `pipeline/tools.py` | Las 8 tools de la persona: `TOOLS`, `CLASE`, `VISTAS`, `ejecutar`, `con_tiempo`, `al_backend`, `llave`, `traducir` y `que_hacer`. El esqueleto trae `al_backend`, `llave`, `traducir` y `que_hacer` en versión PROVISIONAL (marcada así), para que `ejecutar` corra desde el paso 3; cada una se reescribe en su paso. El contrato va arriba del archivo. | **Sí** (pasos 1 a 6). |
| `pipeline/bucle.py` | El bucle de la estación 1, ya resuelto. Recibe el juego de tools (`juego=`): las de la persona o las de la versión 0. | No: viene dado. |
| `pipeline/turno.py` | Corre un turno desde la terminal: contra el modelo real o con `--guion`, con `--tools v0` o las de la persona, y con `--falla operacion:falla` para inyectar un timeout o un 503. Muestra los efectos en la tienda. | No: viene dado. |
| `medir.py` | `sueltas --tools v0\|comun\|tuyas`, `tokens`, `errores`, `duplicados`, `gramatica` y `--tabla`. | No. |
| `verificar.py` | Los 10 checks. Casi todos usan la tienda con fallas y el modelo de guion; `servidor` y `real` usan el modelo de verdad; `medicion` revisa `resultados/`. | No. |
| `romper.py` | Agrega al final de `pipeline/tools.py` un bloque de «ajustes» de un compañero (con respaldo en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |
| `taller/registro.py` | Lo usan `verificar.py` y `romper.py` para anotar sus corridas y las fallas cerradas. | No. |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: una tool es un **formulario**. Uno bien hecho tiene opciones cerradas, trae ya impreso el número de cliente y, cuando algo está mal, dice «este campo no puede ir vacío: escribe tu CP de 5 dígitos» en vez de «Error 0x80004005». El modelo sigue siendo el **pasante** de la estación 1 que llena papeletas, y tu código la **archivista** que las revisa antes de tocar el archivo.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en una Mac en vez del modelo servido en la nube del marketplace; una tienda en memoria en vez de los sistemas internos; un turno a la vez.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (la temperatura 0.7 de la medición) se reporta como rango o con su intervalo.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3 (`python3`).
- Las tools llevan su nombre en inglés (es como las ve el modelo y como las nombra el caso); sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`. Puedes correr directo lo que solo lee: `python3 verificar.py`, `python3 mundo/servidor.py estado|log`, `python3 mundo/modelos.py --listar`, `curl http://127.0.0.1:9941/…`, `python3 pipeline/turno.py`, `python3 medir.py --tabla`. La tienda de `turno.py` vive en memoria y se pierde al terminar: sus efectos no se guardan.
- El servidor corre en segundo plano y comparte el puerto 9941 con los otros kits de la rama: un tamaño a la vez. Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` es de práctica: no la pegues en ningún otro lado. Los teléfonos, correos y tarjetas de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 3 (resultados cortos)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-tools",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "cortos", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "esquemas"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
