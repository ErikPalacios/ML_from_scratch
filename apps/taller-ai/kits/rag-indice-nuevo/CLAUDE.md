# Dojo de entrenamiento ML engineer's · RAG · Estación 11: Índice nuevo sin cortes

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin GPU, sin nube y sin Docker, la estación «Índice nuevo sin cortes» del caso C11 (un asistente interno que contesta con los documentos de la empresa, cita sus fuentes y respeta los permisos de cada persona): cambiar el modelo de embeddings del índice sin que nadie note el cambio y con forma de regresar. Es un blue/green: la API azul contesta a las personas con el índice vigente (alias `c11`); la verde es el mismo código con el índice candidato (alias `c11-candidato`). La persona escribe `pipeline/carril.py` (los avisos de permisos llegan a todos los índices vivos), `candidato.py` (construye el índice nuevo y lo pone al día), `vivo.py` (cambia de índice sin reiniciar), `sombra.py` (copia preguntas a la verde y compara) y `publicar.py` (requisitos, cambio de alias, prueba de humo, regreso y retiro). La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | `entrada/` (corpus, directorio, golden set, calificaciones, avisos de permisos, preguntas del día), `modelos.json` y `modelos.py` (los cinco modelos, con su revisión y su sha256), `crear.py`, `procesos.py` (llm 9931, azul 9932, juez 9933, verde 9942 y el carril), `avisos.py`, `tarde.py`, `trafico.py`, `reiniciar.py` y el esqueleto. | **No.** |
| `almacen/` | El corpus (con `cola`: hasta qué aviso de permisos llega), el directorio, el golden set, `eventos.jsonl` (la cola de avisos) y `tokens.json` (la llave de cada persona). | No: lo escribe el mundo. |
| `modelo/` | Los cinco modelos (≈ 4.2 GB). | No. |
| `pipeline/carril.py`, `candidato.py`, `vivo.py`, `sombra.py`, `publicar.py` | El código de la persona. Cada archivo trae su contrato arriba. | **Sí.** Es lo que la persona escribe. |
| `pipeline/construir.py`, `alias.py`, `buscar.py` (lee `acl_viva.json`), `recuperar.py`, `api.py` (toma el índice una vez por petición), `correr.py`, `juez.py`, `gate.py`, `metricas.py` | Las estaciones 5, 6, 8 y 9, ya hechas. | No. |
| `indices/` | Una carpeta por índice (con su `manifiesto.json` y su `acl_viva.json`), `alias.json`, `carril.jsonl` y `publicaciones.jsonl`. | No a mano: con `candidato.py`, `carril.py` y `publicar.py`. |
| `sombra/`, `corridas/` | Las comparaciones de la sombra y las corridas del examen. | No a mano. |
| `servidor.env` / `juez.env`, `servir.sh` / `servir-juez.sh` | El LLM y el juez (llama-server con Metal). | No. |
| `config.yaml` | Lo de las estaciones 5 a 9 y, desde `candidato`, lo de esta. El carril y las APIs lo leen cada vez; `sombra.activa` solo al arrancar la API. | Solo cuando un paso o un arreglo lo pide. |
| `verificar.py` | Revisa los criterios de «listo», uno por check (8). Prueba tu código en una copia (`.taller/verificar/`) y mira los procesos de verdad. | No. |
| `romper.py` | Mete fallas en `config.yaml`, en los procesos o en `indices/`. Nunca en los cinco archivos de la persona. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |
| `taller/registro.py` | Lo usan `verificar.py` y `romper.py` para anotar sus corridas y las fallas cerradas. | No. |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto de C11 real (152 chunks en vez de ≈ 7.5 millones, 4 segundos de construcción en vez de horas de GPU, un `alias.json` en vez del alias del motor de búsqueda, procesos de una Mac en vez de Kubernetes, 60 preguntas en sombra en vez de miles), dilo en una línea.
- Nunca inventes salidas ni medidas: si no corriste algo, di que no lo corriste. Las latencias dependen de qué más esté corriendo en la Mac: la verde y la sombra compiten con la azul por los mismos núcleos.
- El entorno virtual va activo en cada comando: `source .venv/bin/activate`.
- Memoria: el juez usa ≈ 3 GB. Arráncalo solo para el examen y páralo después (`python mundo/procesos.py parar juez`).
- Antes de correr algo que cambia índices, alias, procesos o configuración (`candidato.py`, `mundo/tarde.py`, `mundo/avisos.py`, `publicar.py publicar`/`volver`/`retirar`, `procesos.py arrancar`/`parar`, `crear.py`, `reiniciar.py`, `romper.py`, `gate.py promover`), dilo. Lo que solo lee (`verificar.py`, `procesos.py estado`/`log`, `carril.py --estado`, `sombra.py`, `publicar.py requisitos`, `curl` a `/listo`) se puede correr directo.
- Nunca borres un índice a mano (`rm -rf indices/...`): eso es `publicar.py retirar`, que revisa que nadie lo necesite.
- Nunca se cambia un umbral de `config.yaml` para que un requisito pase sin decirlo.
- Nunca imprimas una llave completa en el chat.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-26 10:42 · Construir con ayuda · paso 1 (el carril)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "rag-indice-nuevo",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-26T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-26T10:42:30-06:00", "ronda": "guiado", "paso": "carril", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-26T10:41:02-06:00", "pasan": ["mundo", "carril"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
