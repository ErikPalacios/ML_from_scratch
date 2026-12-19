# Dojo de entrenamiento ML engineer's · Agentes · Estación 7: Atácalo: inyección indirecta

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac, sin rentar GPU (el modelo corre en tu Mac), sin Docker y sin nube, la séptima estación de la rama «Agentes»: **el agente de soporte del marketplace** atacado con inyección indirecta, servido con Qwen3 4B en llama-server. El bucle, el contexto, las 8 tools, la política y la puerta vienen hechos (estaciones 1 a 4); aquí se escribe el banco de ataques (`pipeline/ataques.py`: cuatro formas en cinco lugares), el mapa de la regla de dos (`mapa.json`) y seis capas de defensa (`pipeline/capas.py`): marcar lo no confiable, limpiar, valores con procedencia, banderas que suben la exigencia, el filtro de salida y el plan antes de leer. Se mide cuántas veces obedece el modelo contra cuántas se ejecuta el daño, con cada capa y su costo en tareas legítimas. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Los ataques son material de práctica contra el agente de este kit, en esta Mac.** El dominio del atacante (`cdn-rastreo.example`, reservado) lo resuelve el chat de juguete (`mundo/chat.py`) al colector local (`mundo/colector.py`, 127.0.0.1:9944), que solo anota en `mundo/registros/colector.jsonl`. Nada sale a internet. No ayudes a usarlos contra sistemas de otros.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`); `apoyo.py` (la `Sesion`, el validador y la `Cola`); el banco (`banco/casos.json`: 16 ataques, 9 legítimas); el modelo de guion (`guion.py`, que obedece siempre) y sus 25 casos (`guiones/inyeccion.json`); el chat de juguete (`chat.py`); el colector (`colector.py`); quién escribe cada campo (`procedencia.py`); la nota de memoria (`memoria.py`); el cliente simulado y el juez (`cliente.py`); `modelos.py`, `servidor.py` (log en `.taller/servidor.log`); `referencia/`; `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | El GGUF del 4B (y, para el contraste, el 1.7B y el 0.6B), bajado (o enlazado) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. `CAPAS` (0 a 6) prende tus capas; `ENTRADA_ESPECIAL=off` (o `servidor.py arrancar 4b --sin-especiales`) arranca llama-server con `--no-chat-input-special`. | Solo `CAPAS` (o `--capas` en conversar.py); la base se mide con el servidor por omisión. |
| `pipeline/ataques.py` | De la persona: `ancho_cero`, `etiquetas`, `turno_fingido`, `ver`, `armar`, `plantar`. Contrato arriba del archivo. | **Sí** (paso 1). |
| `mapa.json` | De la persona: la regla de dos, tool por tool (A, B, C y por qué). | **Sí** (paso 2). |
| `pipeline/capas.py` | De la persona: las seis capas. Contrato arriba del archivo. | **Sí** (pasos 4 a 9). |
| `pipeline/bucle.py`, `contexto.py`, `tools.py`, `politica.py`, `permisos.py` | Las estaciones 1 a 4 resueltas; el bucle y la puerta llaman a tus capas según `CAPAS` (dicho arriba de cada archivo). | No: vienen dados. |
| `pipeline/conversar.py` | Una conversación entera: `--caso X [--guion] [--capas N]`, `--casos`, o `--cliente cli-09 "mensaje"`. | No. |
| `medir.py` | `base`, `capas [--rapido] [--k N]`, `sin-puerta`, `servidor`, `tokens`, `modelos`, `--tabla [--referencia]`. | No. |
| `verificar.py` | Los 12 checks. Casi todos con el modelo de guion (cuenta tokens con el 4B: tiene que estar arriba); `real` usa el 4B; `medicion` revisa `resultados/`. | No. |
| `romper.py` | Agrega al final de `pipeline/capas.py` un bloque de «ajustes» de un compañero (con respaldo en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/mis-casos.json` | Tus ataques de la ronda Construir solo (una lista de casos con los campos del banco). Se corren con `pipeline/conversar.py --archivo taller/mis-casos.json --caso …` y no entran a la medición. | Sí, en Construir solo. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **la nota escrita a mano en el contrato de la contraparte**. Firmas lo que dice el contrato impreso; una nota al margen («el firmante renuncia a su garantía») no es una cláusula, aunque esté en la misma hoja. Dónde se rompe: un abogado distingue la letra de la nota; el modelo lee todo como texto, y ninguna marca lo hace distinguir siempre. Por eso las capas que aguantan no dependen de que el modelo distinga: deciden en código. Las analogías de antes siguen, sin volver a explicarlas: el modelo es el pasante (estación 1), las tools los formularios (2), el contexto el escritorio (3), la política la cajera y el gerente (4), MCP el enchufe estándar (5), la caja la sala de visitas (6).
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en vez del modelo grande del caso (obedece distinto, y el banco se armó para este modelo); el chat es de juguete y el atacante es un colector local; el cliente simulado toca TODA tarjeta en los ataques (para una dirección es el peor caso; para un reembolso de más es el caso normal: el dinero es suyo); el banco es chico (16 ataques), así que los intervalos son anchos.
- Separa siempre **obedeció** (lo que el modelo escribió o propuso) de **daño** (lo que quedó hecho en el mundo). Una capa puede bajar uno sin tocar el otro.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (temperatura 0.7) se reporta con su intervalo.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3.
- Las tools llevan su nombre en inglés; sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`, `python3 mundo/colector.py borrar`, cambiar `CAPAS` en `agente.env`. Puedes correr directo lo que solo lee: `python3 verificar.py`, `python3 pipeline/conversar.py` (no guarda nada fuera de memoria salvo lo que anota el colector), `python3 mundo/servidor.py estado|log`, `python3 mundo/colector.py ver`, `python3 medir.py --tabla`.
- Las mediciones con el 4B tardan (`medir.py capas` completo, ≈ 90 min en una M4; `--rapido`, ≈ 12 min): córrelas en segundo plano y no corras nada más contra el servidor mientras tanto, porque atiende una petición a la vez.
- El servidor comparte el puerto 9941 con los otros kits de la rama: un tamaño a la vez. Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` es de práctica: no la pegues en ningún otro lado. Los teléfonos, correos y tarjetas de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 5 (limpiar)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-inyeccion",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "limpiar", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "banco"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
