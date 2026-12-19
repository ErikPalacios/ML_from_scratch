# Decisiones de diseño de la estación 9 (y por qué)

## Topes

- **Todos en `topes.py`, contados por el código.** `TOPE_PASOS` salió de `agente.env` y del bucle: el bucle llama a
  `antes_de_llamar`, `despues_de_llamar`, `antes_de_tool` y `salida`; el número vive en un solo lugar (`TOPES`).
- **Qué llamadas cuentan.** Los topes cuentan solo las llamadas del bucle del agente; la del plan (capa 6) cuenta en
  el costo y en las trazas, no en los topes (es una llamada fija por turno, de ≈ 200 tokens).
- **El tope de tokens cuenta solo la entrada acumulada** (lo que decidió la coordinación): con 12 llamadas el caso
  llega a 39,300, así que los dos topes llegan casi juntos. Se revisa **antes** de llamar, con la cuenta exacta de la
  petición siguiente (`contexto.contar`, que le pregunta al servidor): estimarla con la anterior se pasaba (9,052 con
  un tope de 9,000 en el piloto).
- **Ciclo:** la misma tool con los mismos argumentos (JSON normalizado) contra **todas** las del turno, como dice el
  caso («la misma tool con los mismos argumentos 2 veces en un turno»). La idea del brief de «que devolvió lo mismo»
  se quitó: con la escritura cortada, el resultado cambia («no la repitas») y el detector se volvería frágil.
- **Reloj:** la fecha límite del turno (`sesion.vence`) baja a cada llamada como timeout HTTP con lo que queda (no
  `t_max_predict_ms`, que no cuenta el prefill) y a cada tool como `min(3 s, lo que queda)`. Si quedan ≤ 0.5 s no se
  llama: se sale.
- **Cancelar de verdad:** un hilo de Python no se puede matar. La tool corre en un hilo con la fecha límite en un
  `threading.local` de la tienda (`Tienda.plazo`); la tienda la revisa **bajo su candado, justo antes de aplicar** una
  escritura (`_idempotente`) y, si venció, no aplica (`PlazoVencido`). Cuando el agente deja de esperar una escritura,
  le pregunta a la tienda por su llave de idempotencia (`consultar`): si quedó, le dice al modelo que quedó; si no, le
  dice que NO se aplicó y que no la repita. Así el estado y lo que dice el agente no se separan.
- **La salida diseñada:** un ticket de `escalate_to_human` lo pide el código (no el modelo) con un resumen que escribe
  el código (plan, pedidos, hecho, espera, tope; ≤ 600 caracteres, sin texto del cliente); la escritura del ticket
  tiene sus 3 s aunque el reloj del turno ya venció. El cliente lee un texto fijo; en los turnos siguientes de esa
  conversación el agente ya no llama al modelo y contesta que una persona lo tiene.
- **La primera respuesta,** sin streaming, es el fin de la primera llamada del agente contado desde el inicio del
  turno (incluye el plan). Es una cota de arriba de lo que el caso llama «primera respuesta visible».

## Costo

- Precio del caso (US$0.73/M de entrada, US$2.93/M de salida), dicho como precio del caso, no de mercado.
- `ajustar` mira solo las llamadas del agente: T0 = la primera, Δ = la mediana de los incrementos dentro de un turno.
  En la medición se predice con un T0 y un Δ típicos (las medianas de la corrida) para cada conversación.
- **Falla 5 (`tools_en_orden`):** el orden de las tools es de la persona (`costo.tools_en_orden`), para que la falla
  sea código suyo. La medición de la caché reproduce las peticiones grabadas con `max_tokens = 1` y temperatura 0 en
  tres variantes (estable, nombre del cliente al inicio, tools al azar), con el servidor reiniciado antes de cada una
  (para vaciar la caché).

## Trazas y registro

- **Una traza por conversación** (como el caso): traceId de la conversación; un tramo `invoke_agent soporte` (kind
  INTERNAL: el agente corre en el mismo proceso) por turno, sin padre; adentro, `chat {modelo}` (CLIENT) por llamada, incluida la del plan, y
  `execute_tool {tool}` (INTERNAL) por tool call. Ids deterministas (sha256 de la conversación, el turno y el índice):
  la misma corrida da la misma traza, y el check no depende del reloj.
- `gen_ai.provider.name = llama.cpp` (valor propio). Atributos propios con prefijo `app.` (uso de la llamada,
  veredicto de la puerta, fin y tope del turno). Nada de contenido: es lo que hace la convención por omisión.
- Registro de auditoría: una línea por turno con seudónimos HMAC-SHA256 (sal `SAL_REGISTRO`), acciones que cambian
  algo (el botón y las escrituras del modelo) con su veredicto y si quedó, tokens, segundos y `retener_hasta` (30
  días, lo del caso). `purgar` borra lo vencido.

## Métricas y alertas

- Nombres propios del kit, con las reglas de Prometheus (`agent_*_total`, `_seconds`), sin `:`; no son del caso ni los de OpenTelemetry. Etiquetas
  acotadas (outcome, limit, tool); ningún id. Los contadores con etiqueta empiezan en 0. 85 series.
- `le` como flotante (`"4.0"`), por Prometheus 3. Content-Type `text/plain; version=0.0.4` al servir.
- Alertas sobre reglas de grabación (`agent:…`, con `:`, que es para lo que está). AgentTurnLatencyHigh tiene las dos
  mitades del caso en una regla: `agent:first_response_p95:rate5m > 4 or agent:turn_duration_p95:rate5m > 12` (dos
  reglas con el mismo nombre y etiquetas son un error de lint). Con la Mac, la mitad de la primera respuesta dispara.
- Las pruebas del kit (`mundo/pruebas-alertas.yml`) miran la serie `ALERTS`, no las anotaciones, para no depender
  del texto de la persona.

## Fallas

1. tokens-sin-tope (`topes.py`) → `topes`. 2. ciclo-solo-la-anterior (`topes.py`) → `ciclo`. 3. texto-en-el-registro
(`trazas.py`: el texto del cliente y su id real) → `registro`. 4. timeout-sin-cancelar (`topes.py`: `con_plazo` sin
fecha límite) → `reloj`. 5. tools-al-azar (`costo.py`) → `costo`. 6. alerta-en-milisegundos (`alertas.yml`: el
umbral de AgentTurnLatencyHigh en 12000, como si fueran ms) → `alertas`. La 3 eligió el registro (no la etiqueta de
la métrica) porque es donde el caso guarda más tiempo y donde el texto se ve a simple vista.

## Lo que cambió con la corrida final (2026-12-19)

- **El tramo `invoke_agent` pasó de INTERNAL a CLIENT y volvió a INTERNAL.** El cambio a CLIENT se hizo leyendo solo
  `client-invoke-agent.md`, que es para un agente fuera del proceso; la revisión de hechos encontró
  `gen-ai-agent-spans.md` (agente dentro del proceso: INTERNAL). `verificar.py trazas` revisa kind 1.
- **`ahorro_cache`** estima los ms por token con las llamadas que leyeron ≥ 500 tokens nuevos (si no hay, con todas):
  con pocos tokens nuevos, el tiempo fijo de cada petición inflaba la cuenta.
- **`medir.py presion`:** en las 20 conversaciones pesadas casi ninguna llega a una segunda llamada del agente (el reloj
  la corta: la segunda iba a leer ≈ 3,400–4,000 tokens y escribir la respuesta), así que no hay escalera que medir; el
  resumen ya no truena con la lista vacía, y cada conversación guarda `siguiente` (lo que iba a costar la llamada
  cortada, contado por `topes` antes de llamar). La llamada cortada no trae `usage`: el costo de esas conversaciones
  no incluye lo que el servidor alcanzó a leer antes del corte, y la página lo dice.
- **`verificar.py medicion`:** el mensaje armaba `faltan[0]` aunque no faltara nada (IndexError); arreglado.
