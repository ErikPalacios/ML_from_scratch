# Dojo de entrenamiento ML engineer's · IA Privada · Estación 7: Observabilidad y fallas

Este es un mini-proyecto de práctica. El despacho de abogados ya tiene su servidor: 3 réplicas de Qwen3 32B AWQ en vLLM (una por L40S), LiteLLM delante y un servicio de preguntas (el RAG). Un TI de dos personas tiene que saber **antes de que llamen** si algo se cayó o se alentó. Aquí se arma la vigilancia completa con Prometheus, Alertmanager y blackbox de verdad: qué leer y cada cuánto (`prometheus.yml`), las alertas del despacho (`reglas.yml`), sus pruebas con promtool (`pruebas.yml`), a quién le llegan (`alertmanager.yml`), la pregunta de prueba del SLA (`blackbox.yml`), el gateway publicando sus métricas sin etiquetas de persona (`gateway.yaml`), un simulacro que tira piezas de verdad y mide cuánto tarda el aviso (`pipeline/simulacro.py`), y qué modelo cabe en una GPU NVIDIA cualquiera (`pipeline/elegir.py`). La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Prometheus 3.16.0, Alertmanager 0.35.1, blackbox_exporter 0.29.1, promtool, LiteLLM 1.111.0 y llama-server (chat-chico, Qwen3 0.6B) son de verdad. Las 3 réplicas de chat-grande son **el vLLM del dojo** (`mundo/vllm_dojo.py`, de la estación 3): un simulador que habla la API y publica las métricas de vLLM 0.34.0 con sus nombres reales, pero sus tiempos son la cuenta de servilleta de una L40S. **No es vLLM y no mide nada.** Lo que solo existe en una GPU de verdad (KV cache lleno con preemptions reales, un OOM) va en el paso 7, en la GPU de la persona o en una rentada. Siempre que muestres un número, di de dónde salió.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El despacho en miniatura: `despacho.py` (levanta, para y revisa todo), `motores.py` (r1–r3 y chico), `gateway.py`, `claves.py`, `buzon.py` (el correo: /ahora, /manana, /latido y el dead man's switch), `servicio.py` (el servicio de preguntas, con PRUEBA-0001), `trafico.py` (los abogados), `recargar.py`, `promtool.py`, `gpu.py` (túnel o GPU rentada), `modelos.py`, catálogos, muestras de nvidia-smi, `ocultas.yml` y el esqueleto. | **No.** |
| `compose.yaml` | La máquina de gestión: Prometheus :9972, Alertmanager :9973, blackbox :9974 y Postgres :5436 (la base de LiteLLM). | No. |
| `motores.env`, `gateway.env` | Cómo se sirven los motores y las variables del gateway. Dados. | Solo si un arreglo lo pide. |
| `gateway.yaml` | El gateway (el de la estación 4). | **Sí** (paso 1: sus métricas). |
| `observabilidad/prometheus.yml` | Qué lee Prometheus, cada cuánto y a quién avisa. | **Sí** (paso 2). |
| `observabilidad/reglas.yml` | Las alertas del despacho. | **Sí** (paso 3). |
| `observabilidad/pruebas.yml` | Las pruebas de las reglas con promtool. | **Sí** (paso 4). |
| `observabilidad/alertmanager.yml`, `observabilidad/blackbox.yml` | A quién llega cada aviso, y la pregunta de prueba. | **Sí** (paso 5). |
| `observabilidad/secretos/` | Las llaves que leen Prometheus y blackbox (las escribe `mundo/claves.py`). | **No**, y no las pegues en ningún YAML. |
| `pipeline/simulacro.py` | El simulacro: tira r2, chat-chico y Prometheus, y mide el aviso. El contrato va arriba. | **Sí** (paso 6). |
| `pipeline/elegir.py`, `gpu.env` | Qué modelo cabe en una GPU (de nvidia-smi) y dónde está la tuya. | **Sí** (paso 7). |
| `verificar.py` | Los 13 checks de «listo», contra lo que corre. | No. |
| `romper.py` | Mete fallas en la configuración, la infraestructura o el mundo. Nunca en `pipeline/`. | No. Y no leas su código ni `mundo/ocultas.yml` para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del despacho, dilo en una línea: la máquina de gestión son contenedores (en el despacho, otra máquina en la zona de gestión); el correo es el buzón; el latido llega cada ≈ 2 min (en el despacho, un correo diario); el tráfico es 0.03 preguntas/s (el pico del despacho, 0.21); la sonda pregunta a chat-chico (en el despacho, a chat-grande); el horario hábil vale 1 siempre (DOJO_HORARIO=siempre) para practicar a cualquier hora; Prometheus guarda 2 días (el despacho, 90).
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Un número del vLLM del dojo nunca se presenta como medido.
- Usa el Python del entorno (`source .venv/bin/activate`). Docker en esta Mac: los scripts del mundo usan su propio `DOCKER_CONFIG` (`.docker/`, sin el llavero de macOS); si corres `docker compose` a mano, antes `export DOCKER_CONFIG=$PWD/.docker`.
- Cómo llega cada cambio a lo que corre: `python mundo/promtool.py revisar` y `python mundo/recargar.py prometheus` (después de `prometheus.yml` o `reglas.yml`); `python mundo/promtool.py prueba` (después de `pruebas.yml`); `python mundo/recargar.py alertmanager` y `blackbox`; `python mundo/gateway.py arrancar` (después de `gateway.yaml`).
- Antes de correr algo que cambia el estado (`mundo/despacho.py arrancar|parar|borrar`, `mundo/motores.py arrancar|parar`, `mundo/gateway.py arrancar`, `mundo/recargar.py`, `mundo/claves.py`, `mundo/servicio.py indexar`, `python pipeline/simulacro.py`, `docker compose stop|start`, `python mundo/reiniciar.py`, `python romper.py`), dilo. Lo que solo lee (`verificar.py`, `mundo/despacho.py estado`, `mundo/motores.py estado|log`, `mundo/buzon.py leer`, `mundo/servicio.py estado`, `mundo/promtool.py`, `pipeline/elegir.py --muestra`, `curl` a /metrics, /api/v1/… o /probe) se puede correr directo. `verificar.py avisos` manda dos alertas de prueba al buzón: dilo la primera vez.
- Enséñale a mirar, en este orden: `python verificar.py <check>`, http://localhost:9972/targets, /alerts y /graph, `python mundo/buzon.py leer`, http://localhost:9973, `curl` a un /metrics, y los logs de `.taller/`.
- Los tiempos: `mundo/despacho.py arrancar` ≈ 1.5 min (la primera vez, más: Docker baja imágenes y LiteLLM crea su base); `verificar.py` ≈ 1 min; el simulacro ≈ 10 min.
- **La GPU cuesta dinero o es de la persona.** Nunca abras cuentas, nunca escribas datos de pago ni llaves, nunca lances un pod: lo hace la persona. En su GPU propia no instales nada sin que lo pida. Puedes correr `python mundo/gpu.py vigilar|estado|apagar` cuando te lo pida; al terminar una sesión rentada, no cierres la ronda hasta ver que el pod ya no existe.
- Al terminar la sesión: `python mundo/despacho.py parar`.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-01 10:42 · Construir con ayuda · paso 3 (las reglas)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son del vLLM del dojo, de llama-server o de una GPU)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "ia-privada-observabilidad",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-01T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-01T10:42:30-06:00", "ronda": "guiado", "paso": "reglas", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-01T10:41:02-06:00", "pasan": ["mundo", "gateway"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
