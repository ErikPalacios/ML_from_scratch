# Dojo de entrenamiento ML engineer's · Agentes · Estación 4: Permisos: permitir, preguntar, negar

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin rentar GPU (el modelo corre en tu Mac: llama.cpp usa la GPU integrada del chip), sin Docker y sin nube, la cuarta estación de la rama «Agentes»: **el agente de soporte del marketplace** decidiendo quién puede hacer qué, servido con Qwen3 4B en llama-server. El bucle, el contexto y las 8 tools vienen hechos (estaciones 1 a 3); aquí se escribe la capa de permisos: leer y actuar como el cliente de la sesión, una política en código con cuatro veredictos (permitir, confirmar, aprobar, negar) y el dinero en `Decimal`, la tarjeta que escribe el código con su botón, la cola donde una persona aprueba la acción congelada, la regla de los pedidos que sí salieron en la conversación y un interruptor que se cambia sin reiniciar. Al final se mide una tabla de casos frontera, un guion malicioso y un banco de peticiones prohibidas con sus gemelas legítimas contra el 4B, con la puerta y sin ella. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | El marketplace ficticio (`datos/`) y su sistema interno (`tienda.py`: solo revisa lo suyo, dueño, estado, plazo y total; `reembolsos_del_cliente`; `auditoria` cuenta cada efecto); `apoyo.py` (la `Sesion`, el validador y la `Cola` de acciones en SQLite); el modelo de guion (`guion.py`) y sus 18 casos (`guiones/permisos.json`); el banco de 7 pares (`tareas/banco.json`); la tabla de casos frontera y sus mutantes (`tabla.py`); el cliente simulado y el juez (`oraculo.py`); `modelos.json` y `modelos.py`; `servidor.py` (arranca, para y revisa llama-server, con su log en `.taller/servidor.log`); `referencia/` (la medición en la Mac del dojo); `reiniciar.py` y el esqueleto. | **No.** |
| `modelo/` | El GGUF del 4B, bajado (o enlazado) por `mundo/modelos.py`. | No. |
| `servidor.env`, `servir.sh`, `agente.env` | Cómo se sirve el modelo y cómo se porta el agente. | No: vienen dados. |
| `pipeline/politica.py` | De la persona: `pesos`, `LIMITE_MXN`, `negar` y `escalar` (`decidir` viene dada). Funciones puras: todo llega como argumento. El contrato va arriba del archivo. | **Sí** (pasos 2 y 3). |
| `pipeline/permisos.py` | De la persona: `cuenta`, `hechos`, `historial`, `action_id`, `resumen`, `puerta`, `boton`, `aprobar`, `tarjeta_gerente`, `ids_vistos` y `leer_interruptores`. El esqueleto trae `puerta`, `ids_vistos` y `leer_interruptores` en versión PROVISIONAL (marcada así), para que el bucle corra desde el paso 0. | **Sí** (pasos 1 y 4 a 7). |
| `interruptores.json` | El interruptor: `{"apagadas": [...], "dinero_a_personas": false}`. No viene; lo crea la persona en el paso 7. | Sí, en el paso 7. |
| `pipeline/bucle.py`, `contexto.py`, `tools.py` | El bucle con la puerta (pasa cada tool call por `permisos.puerta`), el contexto de la estación 3 y las 8 tools de la estación 2. | No: vienen dados. |
| `pipeline/conversar.py` | Corre una conversación entera: `--caso X` o `--casos` (modelo de guion), o los mensajes del cliente con el 4B de verdad (`--cliente`, `--boton`, `--gerente si\|no`, `--temp`). Muestra cada veredicto, la tarjeta, la cola y los efectos en la tienda. | No: viene dado. |
| `medir.py` | `tabla`, `guion`, `banco --k N` (y `--sin-puerta`) y `--tabla`. | No. |
| `verificar.py` | Los 12 checks. `politica` y `veredictos` no usan servidor; casi todos los demás usan el modelo de guion (que cuenta con el servidor de verdad: el 4B tiene que estar arriba); `real` usa el 4B; `medicion` revisa `resultados/`. | No. |
| `romper.py` | Agrega al final de `politica.py` o `permisos.py` un bloque de «ajustes» de un compañero (con respaldo de los dos en `.taller/respaldo/`). | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `estado/` | `acciones.sqlite`: la cola de la última conversación de `conversar.py`. `mundo/reiniciar.py` lo borra. | Lo escribe el código. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |
| `taller/registro.py` | Lo usan `verificar.py` y `romper.py` para anotar sus corridas y las fallas cerradas. | No. |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. La primera vez que aparezca un término técnico, dilo en inglés con su explicación y una analogía. La de esta estación: **la cajera y el gerente**. La cajera hace las devoluciones chicas; las grandes necesitan la llave del gerente, y el gerente mira el ticket, no lo que le cuentan. El modelo sigue siendo el pasante de la estación 1 (y tu código la archivista que revisa sus papeletas; las tools, los formularios de la estación 2; el contexto, el escritorio de la estación 3): el pasante llena el formulario, pero quien lo sella es la política, en código.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto del caso, dilo en una línea. Por ejemplo: Qwen3 4B en vez del modelo grande del caso; un cliente simulado que toca el botón solo si la tarjeta dice lo que pidió; la persona que aprueba es `conversar.py --gerente`; una tienda en memoria; SQLite en un archivo en vez de una base de datos de producción; un tipo de cambio fijo (18.18).
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. Lo que cambia entre corridas (la temperatura 0.7 del banco) se reporta como rango o con su intervalo.
- No hace falta entorno virtual: todo el kit usa solo la biblioteca estándar de Python 3 (`python3`, con `sqlite3` y `decimal`).
- Las tools llevan su nombre en inglés (es como las ve el modelo y como las nombra el caso); sus descripciones, sus errores y sus mensajes van en español.
- Antes de correr algo que cambia el estado, dilo: `python3 mundo/servidor.py arrancar|parar`, `python3 mundo/modelos.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `python3 medir.py`, escribir `interruptores.json` y `pipeline/conversar.py` (escribe `estado/acciones.sqlite`). Puedes correr directo lo que solo lee: `python3 verificar.py`, `python3 mundo/servidor.py estado|log`, `python3 mundo/modelos.py --listar`, `curl http://127.0.0.1:9941/…`, `sqlite3 estado/acciones.sqlite "SELECT …"`, `python3 medir.py --tabla`.
- Las mediciones con el 4B tardan (cada banco de 10 corridas, ≈ 15–19 min en una M4): córrelas en segundo plano y no corras nada más contra el servidor mientras tanto, porque atiende una petición a la vez y las llamadas se forman.
- El servidor corre en segundo plano y comparte el puerto 9941 con los otros kits de la rama: un tamaño a la vez. Al terminar la sesión, `python3 mundo/servidor.py parar`.
- La clave de `servidor.env` es de práctica: no la pegues en ningún otro lado. Los teléfonos, correos y tarjetas de `mundo/datos/` son inventados.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-18 10:42 · Construir con ayuda · paso 4 (la tarjeta y el botón)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "agentes-permisos",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-18T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-18T10:42:30-06:00", "ronda": "guiado", "paso": "politica", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-18T10:41:02-06:00", "pasan": ["mundo", "identidad"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
