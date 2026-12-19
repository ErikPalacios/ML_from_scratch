# Dojo de entrenamiento ML engineer's · Agentes · Estación 9: Topes, costo y trazas

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin rentar GPU (el modelo corre en tu Mac), sin Docker y sin nube, la novena y última estación de la rama «Agentes»: los topes, el costo y las trazas de **el agente de soporte del marketplace**, servido con Qwen3 4B en llama-server. El agente viene hecho (las estaciones 1 a 8 resueltas: bucle, tools, contexto, política, puerta, las seis capas contra la inyección y su examen, con `CAPAS=6`); aquí se escribe lo que lo vuelve operable: los topes contados por el código (`pipeline/topes.py`: tools por turno, llamadas por conversación, tokens de entrada, reloj del turno, ciclos, y la salida diseñada a una persona), el costo y la caché (`pipeline/costo.py`: la escalera, el precio del caso, el orden fijo de las tools), las trazas y el registro de auditoría (`pipeline/trazas.py`: OpenTelemetry GenAI sin texto, seudónimos, retención) y las métricas con sus alertas (`pipeline/metricas.py`, `alertas.yml`, `pruebas.yml`, con promtool). Se mide con el examen de la estación 8: que los topes no rompan lo que pasaba, cuánto cuesta una conversación de verdad y cuánto ahorra la caché. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`, con la fecha límite que viaja hasta el commit); `escena.py` (el cliente de guion de la estación 8); el modelo de guion (`guion.py`, que cuenta la caché como llama-server y puede tardar a propósito) con los casos de esta estación (`guiones/topes.json`); `casos.py` (corre un caso de guion con topes más bajos un rato); `presion.json` (5 conversaciones pesadas para la medición); `pruebas-alertas.yml` (las pruebas del kit para tus alertas); `modelos.py`, `servidor.py`; `referencia/` (la medición de la Mac del dojo); `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | El GGUF del 4B, bajado (o enlazado) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. `SAL_REGISTRO` es la sal de los seudónimos del registro (de práctica). | No. |
| `pipeline/topes.py` | De la persona: los topes, los ciclos, el reloj (`con_plazo`) y la salida a una persona. Contrato arriba del archivo. | **Sí** (pasos 1 a 4). |
| `pipeline/costo.py` | De la persona: la escalera, el costo de una conversación, el ahorro de la caché y `tools_en_orden`. | **Sí** (paso 5). |
| `pipeline/trazas.py` | De la persona: la traza de un turno (OTLP/JSON, convención GenAI) y el registro de auditoría. | **Sí** (pasos 6 y 7). |
| `pipeline/metricas.py`, `alertas.yml`, `pruebas.yml` | De la persona: las series de Prometheus, las tres alertas del caso y sus pruebas. | **Sí** (paso 8). |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `ataques.py`, `capas.py`, `conversar.py`, `oraculo.py`, `examen.py`, `gate.py` | El agente de las estaciones 1 a 8, con los ganchos que llaman a lo de la persona. | No. |
| `medir.py` | `rapido`, `completo` (el examen de prueba con topes), `gate` (contra la base de la estación 8), `presion`, `cache`, `metricas`, `--tabla [--referencia]`. | No. |
| `verificar.py` | Los 12 checks. Casi todos con el modelo de guion (cuenta tokens con el 4B: tiene que estar arriba); `alertas` usa promtool; `real` usa el 4B; `medicion` revisa `resultados/`. | No. |
| `romper.py` | Agrega al final de tu `topes.py`, `costo.py` o `trazas.py` un bloque de «ajustes» de un compañero, o cambia un umbral de `alertas.yml` (con respaldo en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `corridas/`, `resultados/` | Lo que guarda cada corrida y las mediciones. | No a mano. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **el taxímetro y el tope de la tarjeta**. El taxímetro cuenta mientras el taxi avanza (cada llamada al modelo cobra); la tarjeta tiene un tope que corta aunque el chofer quiera seguir (el código corta, no el modelo); y si se corta, el pasajero no se queda en medio de la carretera: lo deja en una parada con alguien que lo recibe (la salida a una persona, con ticket). Dónde se rompe: el taxímetro cobra lo mismo por cada kilómetro; el agente no, porque cada llamada vuelve a mandar todo lo de antes, y cuesta más que la anterior (la escalera). Las analogías de antes siguen, sin volver a explicarlas: el modelo es el pasante (estación 1), las tools los formularios (2), el contexto el escritorio (3), la política la cajera y el gerente (4), MCP el enchufe estándar (5), la caja la sala de visitas (6), la inyección la nota escrita a mano en el contrato (7), el examen el examen de manejo (8).
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en una Mac en vez del modelo grande del caso (el «costo» es a precio del caso, con los tokens de aquí); el T0 del dojo es ≈ 2,130 tokens medido en el examen (la cuenta de servilleta, con el prefijo de la estación 3, da ≈ 2,330) y el del caso 1,900; el tope de 40,000 tokens cuenta solo la entrada acumulada, y con 12 llamadas el caso llega a 39,300, así que los dos topes llegan casi juntos; sin streaming, la «primera respuesta» es el fin de la primera llamada del agente.
- Los topes los **cuenta el código**, nunca el modelo. Si la persona quiere «decirle al modelo que no se pase», explícale que el modelo no sabe cuánto lleva y que el prompt no es un tope.
- Un timeout no es una cancelación: un hilo de Python no se puede matar. Por eso la fecha límite viaja hasta la tienda y se revisa antes de aplicar. Cuando una escritura se corta, se pregunta a la tienda si quedó y se le dice la verdad al modelo.
- En las trazas y en el registro **no va texto del cliente** (ni mensajes, ni argumentos, ni lo que devuelven las tools) ni ids reales: la convención GenAI lo deja fuera salvo que se active a propósito. Los nombres de las métricas y de los atributos van en inglés; los nombres `agent_*` son nombres propios del kit, al estilo de Prometheus: no son del caso ni de un estándar.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (temperatura 0.7) se reporta con su rango o su intervalo de Wilson.
- Los 40 escenarios de prueba del examen no se usan para ajustar nada.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3. `promtool` viene de `brew install prometheus`.
- Las tools llevan su nombre en inglés; sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`. Puedes correr directo lo que solo lee: `python3 verificar.py`, `promtool check …`, `promtool test rules …`, `python3 medir.py --tabla`.
- Las corridas con el 4B tardan (≈ 10 s por conversación en una M4: el examen rápido ≈ 6 min, el completo ≈ 30 min, `medir.py presion` ≈ 7 min, `medir.py cache` ≈ 9 min): córrelas en segundo plano y no corras nada más contra el servidor mientras tanto, porque atiende una petición a la vez.
- El servidor comparte el puerto 9941 con los otros kits de la rama: un modelo a la vez. `medir.py cache` lo reinicia varias veces (para vaciar la caché). Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` y la sal de `agente.env` son de práctica: no las pegues en ningún otro lado. Los teléfonos y correos de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-19 10:42 · Construir con ayuda · paso 3 (el reloj)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-topes",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-19T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-19T10:42:30-06:00", "ronda": "guiado", "paso": "reloj", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-19T10:41:02-06:00", "pasan": ["mundo", "topes"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
