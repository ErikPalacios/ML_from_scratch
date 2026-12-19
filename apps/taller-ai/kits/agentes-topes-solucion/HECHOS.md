# Hechos de fuera de la estación 9 (verificados con web el 2026-12-19, o corriendo en la Mac del dojo)

Lo que la página dice que no sale de una corrida del kit sale de aquí. `contenido.py` los copia de su diccionario
HECHOS, que se escribe solo con esto.

## OpenTelemetry, convenciones GenAI

- Viven en su propio repositorio (open-telemetry/semantic-conventions-genai). Única versión publicada (al 19 de diciembre
  de 2026, vuelto a consultar en la revisión final): **v0.1.0, del
  21 de noviembre de 2026**. Cada documento lleva la insignia **Development**: pueden cambiar (v0.1.0 ya renombró
  tramos, métricas de tokens y `cache_creation` → `cache_write`).
- Tramo de una llamada al modelo: nombre `{gen_ai.operation.name} {gen_ai.request.model}` (`chat agente` en el kit),
  kind CLIENT. `gen_ai.operation.name` y `gen_ai.provider.name` son obligatorios.
- `gen_ai.usage.input_tokens` **incluye** los de caché; `gen_ai.usage.cache_read.input_tokens` es el subconjunto
  leído de la caché (se pone cuando está disponible y no es cero).
- `gen_ai.provider.name` no tiene un valor para llama.cpp en la lista del estándar; se permite uno propio: el kit usa
  `llama.cpp` y lo dice.
- Tramo de una tool: `execute_tool {gen_ai.tool.name}`, kind INTERNAL; `gen_ai.tool.call.id` solo si el modelo lo dio.
- Tramo del agente: `invoke_agent {gen_ai.agent.name}`, kind **INTERNAL** cuando el agente corre dentro del mismo
  proceso (`gen-ai-agent-spans.md`: «Span kind SHOULD be INTERNAL», para un agente «invoked within the instrumented
  process»). `client-invoke-agent.md` (kind CLIENT) es para un agente que es un servicio aparte, fuera del proceso.
  El kit corre el agente en el mismo programa: INTERNAL. El nombre, de baja cardinalidad. (Lo encontró la revisión
  de hechos del 2026-12-19, leyendo los dos documentos en la etiqueta v0.1.0.)
- El contenido (mensajes, instrucciones, definiciones de tools, argumentos y resultados de tools) es **opt-in**:
  por omisión no se captura. La variable es `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`, por omisión `NO_CONTENT`.
- `gen_ai.client.token.usage` ya no existe en v0.1.0 (la reemplazan contadores e histogramas de tokens de inferencia).
  El nombre de la métrica de duración de inferencia no se confirmó: la página no lo nombra.
- OTLP/JSON: traceId y spanId en hex, llaves en lowerCamelCase, enteros de 64 bits como texto decimal, enums como
  enteros (kind 1 INTERNAL, 3 CLIENT).

## Prometheus y promtool

- promtool 3.17.0 (Homebrew, `brew install prometheus`; corrido en la Mac del dojo).
- `promtool check metrics` lee de la entrada estándar; `--extended` da la cardinalidad.
- `promtool test rules`: `exp_alerts` vacío afirma que la alerta **no** dispara.
- Nombres: los contadores llevan `_total`; unidades base (`_seconds`, no milisegundos). Los dos puntos están
  reservados para las reglas de grabación (recording rules). La única cita: «Do not use labels to store dimensions
  with high cardinality» (guía de nombres de Prometheus).
- Prometheus 3: un scrape sin Content-Type reconocido falla; `le="1"` se normaliza a `le="1.0"`.
- `for`: cuánto tiene que seguir cierta la expresión para pasar de pending a firing.

## llama-server 1.2.0 (build 13368, commit 7b923e60a)

- `usage.prompt_tokens_details.cached_tokens` = `timings.cache_n`; `timings.prompt_n` son los tokens nuevos.
- `cache_prompt` viene prendido; `--cache-ram` por omisión 8192 MiB (corrido: `llama-server --help`).
- Cerrar el socket cancela la tarea en el servidor (leído en el código; **comprobado corriendo** en la Mac del dojo:
  la petición siguiente contestó en < 1 s y el log dice `cancel task`).
- `t_max_predict_ms` no sirve de fecha límite del turno (no cuenta el prefill y solo corta después de un salto de
  línea): la fecha límite se hace en el cliente, con el timeout HTTP del tiempo que queda, y `max_tokens` topa la salida.

## Python 3.14

- Los hilos no se pueden destruir, detener ni interrumpir (`threading`); `Future.cancel()` devuelve False si ya corre.

## El caso (`apps/ml-system-design/js/content/c12-agente.js`)

- Escalera: T0 = 1,900, Δ = 250, 6 llamadas → 15,150 de entrada (+ ≈ 900 de salida = 16,050; el caso redondea a
  ≈ 15.9k). 12 llamadas → 39,300 de entrada.
- Precio del caso (precio interno de su flota, aproximado; no de mercado): ≈ US$0.73 por millón de entrada y
  ≈ US$2.93 por millón de salida → ≈ US$0.014 por conversación; la alerta de costo a US$0.025 (≈ 1.8×).
- Topes: ≤ 8 tool calls por turno, ≤ 12 llamadas por conversación, ≤ 40,000 tokens, ≤ 20 s por turno, 3 s por tool.
  Metas: p95 del turno 12 s; primera respuesta 4 s. ≈ 150,000 conversaciones al día.
- Retención del registro de llamadas y tool calls: 30 días.
- Una traza por conversación; cada turno, un tramo; dentro, uno por llamada al LLM y uno por tool call (≈ 12 tramos
  por traza, ≈ 150k trazas al día).
- 8 alertas, con sus pruebas de promtool en `reference/c12/monitoring/alerts.yml`. Las tres del kit, del caso:
  AgentStepLimitHit (> 2 % de los turnos durante 15 min, ticket), AgentTurnLatencyHigh (p95 del turno > 12 s o de la
  primera respuesta > 4 s durante 10 min, page; el kit hace las dos mitades en una sola regla con `or`, porque
  dos reglas con el mismo nombre y las mismas etiquetas son un error de lint de promtool), AgentCostPerConversationHigh
  (> US$0.025 por conversación, promedio de 1 h sostenido 30 min, ticket). El caso avisa: un contador con etiquetas no existe hasta su primer incremento
  (por eso el kit los pone en 0 desde el principio).

## Claude Code (documentación oficial, para el recuadro opcional)

- `--max-turns` y `--max-budget-usd`, solo en modo `-p`; el presupuesto usa la estimación local y puede pasarse.
- `/usage` (alias `/cost`) muestra el costo estimado de la sesión.
- La telemetría OpenTelemetry está apagada por omisión (`CLAUDE_CODE_ENABLE_TELEMETRY=1`); el texto de los prompts
  y los detalles de las tools no se registran salvo que se prenda su variable. `OTEL_METRICS_INCLUDE_SESSION_ID`
  viene en true: el id de sesión va como atributo de las métricas, y se puede apagar.
