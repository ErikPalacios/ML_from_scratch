# Dojo de entrenamiento ML engineer's · RAG · Estación 10: Empaquetado (Docker)

Este es un mini-proyecto de práctica. Reproduce en pequeño, en una Mac sin GPU y sin nube, la estación «Empaquetado (Docker)» del caso C11 (un asistente interno que contesta con los documentos de la empresa, cita sus fuentes y respeta los permisos de cada persona): la API con citas de la estación 8, su LLM y su índice, cada uno en su contenedor, levantados juntos con Docker Compose. La persona escribe la imagen de la API (`Dockerfile` y `.dockerignore`), el `compose.yaml` con tres servicios (`llm`: la imagen oficial de llama.cpp; `indexar`: un trabajo que construye el índice en un volumen; `api`), el trabajo del índice (`pipeline/indexar.py`) y lo que decide si la API está lista (`pipeline/listo.py`, detrás de `GET /listo`). Al final corre el examen de la estación 9 contra el contenedor, con la API de su Mac como base. La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `mundo/` | `entrada/` (el corpus del 22, el directorio, el golden set y las calificaciones para el juez), `modelos.json` y `modelos.py` (los cuatro modelos, con su revisión y su sha256), `imagenes.py` (las dos imágenes base por digest; escribe la plataforma en `.env`), `crear.py`, `servidor.py` (el LLM y el juez en la Mac, puertos 9931 y 9933), `api.py` (la API fuera de Docker, en el 9932), `reiniciar.py` y el esqueleto. | **No.** |
| `almacen/` | El corpus, el directorio, el golden set, las calificaciones y `tokens.json` (la llave de cada persona). Los contenedores lo montan de solo lectura. | No: lo escribe el mundo. |
| `modelo/` | Los cuatro modelos (≈ 3.9 GB). Los contenedores los montan de solo lectura; nunca entran a una imagen. | No. |
| `Dockerfile`, `.dockerignore`, `compose.yaml` | El empaque de la persona. Cada uno trae su contrato arriba. | **Sí.** Es lo que la persona escribe. |
| `pipeline/indexar.py`, `pipeline/listo.py` | El código de la persona. Cada archivo trae su contrato arriba. | **Sí.** |
| `.env`, `llm.env`, `rag.env` | La plataforma y la imagen del LLM (por digest); las variables `LLAMA_ARG_*` y la llave del LLM en su contenedor; la URL, la llave y el alias con que la API llama al LLM. | Solo si un paso o un arreglo lo pide. Las llaves nunca se copian a `compose.yaml` ni al chat. |
| `pipeline/api.py` (con `GET /listo`), `llm.py` (lee `LLM_URL`, `LLM_CLAVE` y `LLM_ALIAS` del entorno), el retrieval de las estaciones 5 y 6, `correr.py`, `metricas.py`, `juez.py`, `gate.py` | La API de la estación 8 y el examen de la estación 9, ya hechos. | No. |
| `servidor.env` / `juez.env`, `servir.sh` / `servir-juez.sh` | El LLM y el juez en la Mac (Metal): la base del examen y el juez corren ahí. | No. |
| `indices/`, `corridas/` | El índice de la Mac (el que usa la API fuera de Docker) y lo que produce el examen. El del contenedor vive en el volumen `rag-c11_indices`. | No a mano. |
| `config.yaml` | Lo de las estaciones 5 a 9 y, desde `empaque`, lo de esta (la ventana mínima del LLM y el tiempo máximo de cada revisión de `/listo`). Viaja **dentro** de la imagen: si cambia, se reconstruye. | Solo cuando un paso o un arreglo lo pide. |
| `verificar.py` | Revisa los criterios de «listo», uno por check (8). `--rapido` corre todos menos `examen`. | No. |
| `romper.py` | Mete fallas en `llm.env`/`rag.env`, `config.yaml`, el corpus del almacén o lo que corre en la Mac. Nunca en los cinco archivos de la persona. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (ronda Construir con ayuda) y solo los objetivos (ronda Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |
| `taller/registro.py` | Lo usan `verificar.py` y `romper.py` para anotar sus corridas y las fallas cerradas. | No. |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando algo en el dojo es distinto de C11 real (el LLM en CPU dentro de una máquina virtual en vez de vLLM en una GPU de la plataforma, un compose en una Mac en vez de Kubernetes, llaves en archivos `.env` en vez de un gestor de secretos, un registry que no existe), dilo en una línea.
- Nunca inventes salidas ni medidas: si no corriste algo, di que no lo corriste. El LLM en el contenedor es más lento que en la Mac (sin Metal): mídelo y dilo tal cual.
- El entorno virtual va activo en cada comando: `source .venv/bin/activate`. Docker Desktop tiene que estar abierto.
- Antes de correr algo que cambia contenedores, volúmenes, el almacén o la configuración (`docker compose up`/`down`/`restart`, `docker build`, `docker volume rm`, `mundo/crear.py`, `mundo/reiniciar.py`, `mundo/servidor.py`, `mundo/api.py`, `romper.py`, `pipeline/gate.py promover`), dilo. Lo que solo lee (`verificar.py`, `docker compose ps`/`logs`/`config`, `docker image ls`, `docker inspect`, `curl` a `/listo`) se puede correr directo. **Nunca** `docker system prune` ni borrar imágenes o volúmenes que no sean de esta estación.
- Nunca imprimas una llave completa en el chat: para comparar dos, compáralas en un comando (`diff`, `==`) o enseña sus primeros 4 caracteres.
- Nunca se cambia la configuración para que un check pase sin decirlo. Un límite de memoria sale de una cuenta, no de subirlo hasta que deje de fallar.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-11-28 10:42 · Construir con ayuda · paso 1 (la imagen)
- **Hice:** …
- **Medí:** … (números reales que salieron)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "rag-empaquetado",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-11-28T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-11-28T10:42:30-06:00", "ronda": "guiado", "paso": "imagen", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-11-28T10:41:02-06:00", "pasan": ["mundo", "imagen"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
