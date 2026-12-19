# Dojo de entrenamiento ML engineer's · Agentes · Estación 1: El bucle, desde cero

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin rentar GPU (el modelo corre en tu Mac), sin Docker y sin nube, la primera estación de la rama «Agentes»: **el agente de soporte del marketplace**, con 2 tools de lectura (`get_order` y `search_help_center`), servido con Qwen3 4B en llama-server. Aquí se escribe el agente sin framework: el prompt de tools a mano y su parser, el cliente de la API con el campo `tools`, la validación antes de ejecutar, el bucle con sus `tool_call_id` y su tope de pasos. Al final se mide qué tan bien decide cada tamaño de modelo. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`, `tienda.py`); las 8 tools del caso con su esquema, su validación y su ejecución (`tools.py`; esta estación usa 2); el modelo de guion (`guion.py`, `guiones/`: un servidor que contesta lo que dice un archivo); las 40 peticiones de la medición (`peticiones.json`); `oraculo.py` (compara argumentos); `modelos.json` y `modelos.py`; `servidor.py` (arranca, para y revisa llama-server, con su log en `.taller/servidor.log`); `referencia/` (la medición en la Mac del dojo); `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | Los GGUF de los tres tamaños, bajados por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh` | Cómo se sirve el modelo (puerto 9941, alias `agente`, contexto, razonamiento apagado, clave) y el comando que arranca llama-server. | No: vienen dados (se leen en el paso 1). |
| `agente.env` | Cómo se porta el agente: `TOPE_PASOS`, `MAX_TOKENS`, `TOOL_CHOICE`, `TEMPERATURA`, `SEMILLA`, `TIMEOUT_S`. | **Sí** (paso 3). |
| `pipeline/a_mano.py` | El prompt de tools escrito a mano y el parser de `<tool_call>`. | **Sí** (paso 2). |
| `pipeline/bucle.py` | El agente: `llamar`, `leer`, `validar`, `ejecutar` y `correr_turno`. El contrato va arriba del archivo. | **Sí** (pasos 3 a 6). |
| `pipeline/turno.py` | Corre un turno desde la terminal (contra el modelo real, o con `--guion`), y una llamada a mano con `--a-mano`. | No: viene dado. |
| `medir.py` | Las 40 peticiones contra el modelo que esté arriba, con tu código, y la tabla con intervalos. | No. |
| `verificar.py` | Revisa los criterios de «listo», uno por check. Casi todos usan el modelo de guion; `servidor`, `a-mano` y `real` usan el modelo de verdad. | No. |
| `romper.py` | Mete fallas en `agente.env`, `servidor.env` o `servir.sh` y, si hace falta, reinicia el servidor. Nunca toca `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |
| `taller/registro.py` | Lo usan `verificar.py` y `romper.py` para anotar sus corridas y las fallas cerradas. | No. |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: el modelo es un **pasante** que no puede abrir el archivo; escribe una **papeleta** (la tool call) y la **archivista** (tu programa) la revisa, la ejecuta y le devuelve el resultado.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en una Mac en vez del modelo servido en la nube del marketplace; 2 tools en vez de 8; un turno a la vez; un tope de 6 llamadas por turno en vez de 12 por conversación.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (la temperatura 0.7 de la medición) se reporta como rango o con su intervalo.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3 (`python3`).
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`. Puedes correr directo lo que solo lee: `python3 verificar.py`, `python3 mundo/servidor.py estado|log`, `python3 mundo/modelos.py --listar`, `curl http://127.0.0.1:9941/…`, `python3 pipeline/turno.py`, `python3 medir.py --tabla`.
- El servidor corre en segundo plano y comparte el puerto 9941 con los otros kits de la rama: un tamaño a la vez. Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` es de práctica: no la pegues en ningún otro lado.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-11-27 10:42 · Construir con ayuda · paso 2 (a mano)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-bucle",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-11-27T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-11-27T10:42:30-06:00", "ronda": "guiado", "paso": "a mano", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-11-27T10:41:02-06:00", "pasan": ["mundo", "servidor"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
