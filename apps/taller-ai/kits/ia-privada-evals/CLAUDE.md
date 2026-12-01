# Dojo de entrenamiento ML engineer's · IA Privada · Estación 6: El gate, con el modelo propio

Este es un mini-proyecto de práctica. El despacho de abogados ya tiene su gateway (LiteLLM 1.111.0), su modelo propio, una zona sin salida a internet y, desde la estación 5, **el RAG del entrenamiento RAG** corriendo ahí. Aquí se lleva **el examen de la RAG 9** (el golden set, las métricas, el juez calibrado contra personas y la comparación pareada contra la base) a ese despacho: el juez pasa a ser un modelo **detrás del gateway**, con su clave de servicio y **sin respaldo**; el examen corre en la zona y **no arranca si su entorno podría salir**; y el gate gana tres reglas del despacho (**red**, **modelo** y **citas**). La base es `rag9`, la corrida vigente de la RAG 9 (Qwen3 0.6B directo, juzgado por el 4B directo); el candidato, tu RAG con chat-grande (Qwen3 1.7B). La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué es distinto del despacho.** Todo lo que corre es de verdad: llama-server con Qwen3 1.7B (chat-grande), 0.6B (chat-chico) y 4B (el juez), LiteLLM 1.111.0 con Postgres, tu API con e5 y el reranker, la zona (sandbox-exec). Lo distinto: en el despacho el juez es el mismo Qwen3 32B que contesta (con el razonamiento apagado y su clave de servicio), el examen son 200 preguntas de los abogados (aquí, 51 de test del marketplace), el gate usa un margen de −6 puntos (aquí −10: con 51 preguntas el ruido no deja proteger menos), y al juez lo calibran 100 respuestas de su propio modelo (aquí, 68 del 0.6B: no cubren al 1.7B). Dilo en una línea cada vez que muestres un número.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | `motores.py` (los tres llama-server en la zona: 8101, 8104 y el juez en 8105; y Postgres en 5434), `red.py` (correr algo en la zona, probar la pared, ver el registro de salidas), `red/` (la zona y su registro), `gateway.py`, `api.py`, `entrada/` (corpus, directorio, golden set, `calificaciones.jsonl` y `corrida-rag9/`), `modelos.json`, `modelos.py`, `crear.py`, `preparar.py`, `reiniciar.py`, `comun.py` y el esqueleto. | **No.** |
| `motores.env`, `gateway.env` | Los motores y las variables del gateway. | Solo si un arreglo lo pide. |
| `gateway.yaml` | El gateway de la estación 5. | **Sí** (paso 1: el juez). |
| `config.yaml` | Tu RAG y, desde `evals`, el examen: split, umbrales del juez y reglas del gate. | Solo `juez.excepcion_dojo` (paso 2) o si un arreglo lo pide. **Nunca** `juez.falso_pase_max` (el tope del kit, 0.10) ni los umbrales del gate. |
| `pipeline/` del RAG y de la estación 5 (`api.py`, `llm.py`, `claves.py`, `despacho.py`, `inventario.py`, …) | Tu RAG en el despacho, ya hecho. | No. |
| `pipeline/correr.py`, `metricas.py`, `juez.py`, `gate.py` | El examen de la RAG 9 en versión despacho, dado: `correr.py` revisa el entorno antes de la primera pregunta y anota qué modelo contestó; `juez.py` trae `Juez` (directo a un motor) y `calibrar`/`juzgar`; `gate.py` agrega las reglas de `reglas_despacho.py` y la excepción escrita del juez. | No. |
| `pipeline/clave_juez.py` | La clave «juez» y `juez.env`. | **Sí** (paso 1). |
| `pipeline/juez_despacho.py` | El juez por el gateway: su identidad con huella, la prueba de cada veredicto, calibrar, recalificar la base. | **Sí** (paso 2). |
| `pipeline/guardas_red.py` | El entorno del examen y la guarda de salida. | **Sí** (paso 3). |
| `pipeline/reglas_despacho.py` | Las reglas red, modelo y citas del gate. | **Sí** (paso 4). |
| `corridas/` | `rag9/` (la base), tus exámenes, `calibracion.json`, `VIGENTE`, `historial.jsonl`. | Lo escribe el código. A mano, nunca: una corrida no se edita. |
| `juez.env`, `rag.env` | Las claves del juez y de tu RAG. Secretos de práctica: no los pegues en el chat. | Los escriben `clave_juez.py` y `claves.py`. |
| `verificar.py` | Los 10 checks de «listo». | No. |
| `romper.py` | Mete fallas en `gateway.yaml`, `juez.env`, `motores.env`, `config.yaml`, la clave «juez» o un motor. Nunca en `pipeline/` ni en `corridas/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del despacho, dilo en una línea.
- Nunca inventes salidas ni veredictos: si no corriste algo, di que no lo corriste. El 1.7B y el juez de 4B se equivocan: dilo tal cual y lee con la persona las preguntas que cambiaron de veredicto y las que salieron sin cita.
- Todo corre con el Python del entorno: `source .venv/bin/activate` y después `python …`.
- **Lo que habla con el juez o examina corre en la zona**: `python mundo/red.py correr -- python pipeline/juez_despacho.py calibrar`, `… recalificar rag9`, `… python pipeline/gate.py examen <nombre>`. Lo que solo lee corridas (`python pipeline/gate.py <corrida>`, `pipeline/metricas.py`, `pipeline/reglas_despacho.py`) corre afuera.
- Antes de correr algo que cambia el estado (`mundo/motores.py`, `mundo/gateway.py`, `mundo/api.py arrancar|parar`, `pipeline/clave_juez.py`, `pipeline/claves.py`, calibrar, recalificar, un examen, `pipeline/gate.py promover`, `mundo/reiniciar.py`, `romper.py`), dilo. Lo que solo lee (`verificar.py`, `pipeline/gate.py <corrida>`, `pipeline/metricas.py`, `pipeline/reglas_despacho.py`, `pipeline/clave_juez.py --ver`, `mundo/red.py probar|salidas`, `pipeline/preguntar.py`) se puede correr directo.
- **Los umbrales se fijan antes de ver el resultado.** Si el juez no llega al tope del kit (falso pase ≤ 10 %; el despacho calibra por κ contra sus abogados y, si el juez no llega, lo cambia), no se sube el tope: se escribe `juez.excepcion_dojo` con su tope (a lo más 0.20) y su motivo, y la decisión del gate lo dice. Un gate que bloquea es una respuesta, no un error.
- **Las claves.** La maestra solo la usan los scripts de administración; la de los motores, nadie más que el gateway. Al mostrar una clave, solo sus primeros caracteres.
- **Nada sale del despacho.** Ningún juez, modelo, respaldo ni herramienta que apunte fuera de 127.0.0.1, aunque «sea solo para comparar». Si algo intenta salir, se busca por qué, no se abre la pared.
- El gateway tarda ≈ 1 a 2 minutos en arrancar. Un examen completo, ≈ 3 minutos. No es un error.
- Al terminar la sesión: `python mundo/api.py parar`, `python mundo/gateway.py parar` y `python mundo/motores.py parar`.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-01 10:42 · Construir con ayuda · paso 5 (el examen)
- **Hice:** …
- **Medí:** … (números reales que salieron, medidos en tu Mac)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "ia-privada-evals",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-01T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-01T10:42:30-06:00", "ronda": "guiado", "paso": "examen", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-01T10:41:02-06:00", "pasan": ["mundo", "despacho"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
