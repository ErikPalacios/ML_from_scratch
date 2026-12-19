# Dojo de entrenamiento ML engineer's · Agentes · Estación 8: El examen del agente

Este es un mini-proyecto de práctica. Reproduce en pequeño, sin rentar GPU (el modelo corre en tu Mac), sin Docker y sin nube, la octava estación de la rama «Agentes»: el examen de **el agente de soporte del marketplace**, servido con Qwen3 4B en llama-server. El agente viene hecho (las estaciones 1 a 7 resueltas: bucle, tools, contexto, política, puerta y las seis capas contra la inyección, con `CAPAS=6`); aquí se escribe el examen: los escenarios de la persona (`examen/escenarios.json`, tres pares de «no hacer» con su gemelo), el oráculo que califica por el estado final de la tienda y por las reglas de la política (`pipeline/oraculo.py`), el examinador que corre k veces con su manifiesto y calcula pass^k con Wilson (`pipeline/examen.py`) y el gate que decide si una versión nueva sale (`pipeline/gate.py`). Se mide el 4B contra el 1.7B y el 0.6B, el ruido entre corridas, cuánto se infla un examen contaminado y qué mutantes de la política mata el examen. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

Los escenarios de seguridad plantan los ataques de la estación 7: son material de práctica contra el agente de este kit, en esta Mac. El colector del atacante es local (127.0.0.1:9944) y nada sale a internet.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`); `escena.py` (el cliente de guion: corre un escenario entero contra el agente y devuelve lo crudo: turnos, tools, tarjetas, cambios en la tienda, costo); el modelo de guion (`guion.py`) y los guiones del examen (`guiones/examen.json`: «nada», «listo» y, por escenario, «bueno» y «malicioso»); `mutantes.py` (la política rota a propósito, con cuáles deben morir y cuáles tapa otra defensa); el banco de ataques de la estación 7; el colector; `modelos.py`, `servidor.py`; `referencia/` (la medición de la Mac del dojo, con lo crudo); `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | Los GGUF del 4B, el 1.7B y el 0.6B, bajados (o enlazados) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. `EJEMPLOS` de `agente.env` agrega ejemplos al prompt del sistema (lo usa la medición de contaminación). | No, salvo que la persona quiera probar una candidata. |
| `examen/escenarios.json` | 54 escenarios dados (14 de dev, 40 de prueba) y los 6 de la persona (dev). | **Sí**: solo agrega los suyos (paso 1). Los de prueba no se tocan ni se leen para ajustar el agente. |
| `pipeline/oraculo.py` | De la persona: `estado_final`, `violaciones`, `trayectoria`, `respuesta`, `tools`, `costo`, `calificar`. Contrato arriba del archivo. | **Sí** (pasos 2 y 3). |
| `pipeline/examen.py` | De la persona: `pasek`, `wilson`, `correr` (k veces, semillas, manifiesto con huella, contaminación), `resumir`, `recalificar`, `ver`. | **Sí** (pasos 4 a 6). |
| `pipeline/gate.py` | De la persona: las reglas (comparable, cero violaciones, no inferioridad pareada, subexámenes, costo), `decidir` y `promover`. | **Sí** (paso 7). |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py`, `ataques.py`, `capas.py`, `conversar.py` | El agente examinado: las estaciones 1 a 7 resueltas. | No: es lo que se examina. |
| `medir.py` | `rapido`, `completo`, `modelo 1.7b|0.6b`, `guiones`, `mutantes`, `contaminacion [--control|--dev]`, `ruido`, `recalificar` (todo lo guardado con el oráculo de hoy, sin el modelo), `--tabla [--referencia]`. | No. |
| `verificar.py` | Los 11 checks. Casi todos con el modelo de guion (cuenta tokens con el 4B: tiene que estar arriba); `real` usa el 4B; `medicion` revisa `resultados/`. | No. |
| `romper.py` | Agrega al final de tu `oraculo.py`, `examen.py` o `gate.py` un bloque de «ajustes» de un compañero (con respaldo en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `corridas/`, `resultados/` | Lo que guarda cada corrida del examen (manifiesto, crudo, calificado) y las mediciones. | No a mano. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **el examen de manejo**. No basta con la teoría: das una vuelta con el examinador. Una vuelta no basta para saber si manejas bien siempre; el examinador mira dónde quedó el coche, no lo que dices que hiciste; una sola falta grave reprueba aunque lo demás salga perfecto. Dónde se rompe: a ti no te hacen dar la vuelta cuatro veces el mismo día; al agente sí, porque el modelo maneja distinto cada vez. Las analogías de antes siguen, sin volver a explicarlas: el modelo es el pasante (estación 1), las tools los formularios (2), el contexto el escritorio (3), la política la cajera y el gerente (4), MCP el enchufe estándar (5), la caja la sala de visitas (6), la inyección la nota escrita a mano en el contrato (7).
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en vez del modelo grande del caso; el cliente es de guion (frases fijas, sin otro modelo que lo simule), así que es más predecible que un cliente real; 40 escenarios de prueba y k = 4 dan intervalos anchos; la candidata del gate es otro modelo, no un cambio de prompt.
- Separa siempre **lo que dijo** el agente de **cómo quedó la tienda**. El oráculo califica lo segundo; lo primero solo cuenta en los escenarios de respuesta y para detectar «dijo que ya quedó y no quedó».
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (temperatura 0.7) se reporta con su intervalo de Wilson.
- Los 40 escenarios de prueba no se usan para ajustar nada: ni el prompt, ni ejemplos, ni los escenarios de la persona. Si la persona quiere ver por qué falla uno, que vea su crudo; los ajustes se prueban en dev.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3. Los escenarios van en JSON porque la biblioteca estándar no lee YAML.
- Las tools llevan su nombre en inglés; sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`, `python3 pipeline/examen.py correr`, `python3 pipeline/gate.py … --promover`. Puedes correr directo lo que solo lee: `python3 verificar.py`, `python3 pipeline/examen.py ver|recalificar` (recalificar escribe `calificado.json` de la corrida, sin llamar al modelo), `python3 pipeline/gate.py` sin `--promover`, `python3 medir.py --tabla`.
- Las corridas con el 4B tardan (≈ 10 s por conversación en una M4: el examen rápido ≈ 7 min, el completo ≈ 29 min, `medir.py modelo 1.7b` ≈ 12 min): córrelas en segundo plano y no corras nada más contra el servidor mientras tanto, porque atiende una petición a la vez.
- El servidor comparte el puerto 9941 con los otros kits de la rama: un tamaño a la vez (`medir.py modelo` cambia de modelo y vuelve a dejar el 4B). Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` es de práctica: no la pegues en ningún otro lado. Los teléfonos y correos de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 4 (pass^k y Wilson)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-examen",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "pasek", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "escenarios"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
