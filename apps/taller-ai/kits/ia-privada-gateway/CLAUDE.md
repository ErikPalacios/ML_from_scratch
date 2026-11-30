# Dojo de entrenamiento ML engineer's · IA Privada · Estación 4: Gateway de modelos

Este es un mini-proyecto de práctica. El despacho de abogados tiene 3 copias de Qwen3 32B (una por L40S) y un modelo chico de respaldo, y 200 personas que entran por Open WebUI. Delante de todo va un **gateway**: **LiteLLM 1.111.0**. Aquí se escribe su configuración (los modelos con sus copias, el reparto, los reintentos, el respaldo, los timeouts y el registro sin texto), las **claves virtuales** de cada app, la **cuota por abogada en tokens**, una prueba del **reparto** en la hora pico y un **simulacro** de copias caídas. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué es simulado.** El gateway es LiteLLM 1.111.0 de verdad, con su base en Postgres (Docker): claves, cuotas, 429, reintentos, respaldo y registro son su comportamiento real. Los motores detrás son **el vLLM del dojo** (`mundo/vllm_dojo.py`, el de la estación 3), un simulador que habla la API de vLLM 0.34.0 y tarda lo que diría la cuenta de servilleta de una L40S: **no es vLLM y no mide nada**. Así que un TTFT es «la cuenta del simulador pasando por un LiteLLM real»; dilo así siempre que muestres un tiempo.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | `motores.py` (las 3 copias de chat-grande en 8101–8103, el chico en 8104 y Postgres en 5433), `gateway.py` (arranca, para y revisa tu gateway, con su log en `.taller/gateway.log`), `preguntar.py` (pregunta como una abogada desde Open WebUI: preguntas del despacho seguidas con su Id en `user`), `vllm_dojo.py`, `dataset.py` (las preguntas del despacho, ≈ 6,000 tokens), `preparar.py`, `reiniciar.py`, `comun.py`, `modelos.json`, `gpus.json` y el esqueleto. | **No.** |
| `gateway.env` | Las variables: `LITELLM_MASTER_KEY`, `DATABASE_URL`, `VLLM_CLAVE`, `GATEWAY_URL` y el modo sin internet. | **Sí** (paso 1). |
| `config.yaml` | El gateway. | **Sí** (pasos 2, 4 y 5). |
| `pipeline/claves.py` | Las claves de cada app (`open-webui`, `sonda`, `pruebas`) y el presupuesto «abogada». | **Sí** (pasos 3 y 4). |
| `cuota.env` | La cuota de cada persona, en tokens. | **Sí** (paso 4). |
| `pipeline/reparto.py` | La hora pico contra el gateway, por estrategia de reparto. | **Sí** (paso 5). |
| `pipeline/respaldo.py` | El simulacro: se cae una copia, luego las tres. | **Sí** (paso 6). |
| `claves.local.json`, `webui.env` | Las claves que escribe `claves.py`. Secretos de práctica: no los pegues en el chat ni en otro lado. | Los escribe tu código. |
| `resultados/` | Lo que escriben `reparto.py` y `respaldo.py`. | Lo escribe tu código. |
| `verificar.py` | Los 10 checks de «listo». | No. |
| `romper.py` | Mete fallas en `config.yaml`, `cuota.env`, `webui.env` o un motor. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del despacho (el simulador en vez de 3 L40S, 127.0.0.1 en vez de la zona de servicio, un Postgres en Docker, 60 preguntas en vez de una hora pico entera), dilo en una línea.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Un número del simulador nunca se presenta como medido en una GPU.
- Todo corre con el Python del entorno: `source .venv/bin/activate` y después `python …`.
- Antes de correr algo que cambia el estado (`python mundo/motores.py arrancar|parar`, `python mundo/gateway.py arrancar|parar`, `python pipeline/claves.py`, `python pipeline/reparto.py`, `python pipeline/respaldo.py`, `python mundo/reiniciar.py`, `python romper.py`), dilo. Lo que solo lee (`python verificar.py`, `python mundo/motores.py estado|log`, `python mundo/gateway.py estado|log`, `python pipeline/claves.py --listar`, `python pipeline/reparto.py --comparar`, `python mundo/preguntar.py <persona>`, `curl` al gateway) se puede correr directo.
- **Las claves.** La maestra solo vive en `gateway.env` y solo la usan los scripts de administración. Nunca la escribas en `webui.env`, en el chat ni en un comando que se vaya a pegar en la página. Al mostrar una clave, solo sus primeros caracteres.
- **Nada sale del despacho.** Ningún modelo ni respaldo que apunte fuera de 127.0.0.1, aunque «sea solo por si acaso».
- El gateway tarda ≈ 1 minuto en arrancar (LiteLLM importa mucho); la primera vez, ≈ 2 (crea sus tablas). No es un error.
- Al terminar la sesión: `python mundo/gateway.py parar` y `python mundo/motores.py parar`.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-11-30 10:42 · Construir con ayuda · paso 4 (cuota)
- **Hice:** …
- **Medí:** … (números reales que salieron; los tiempos, del simulador detrás de LiteLLM)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "ia-privada-gateway",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-11-30T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-11-30T10:42:30-06:00", "ronda": "guiado", "paso": "cuota", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-11-30T10:41:02-06:00", "pasan": ["mundo", "entorno"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
