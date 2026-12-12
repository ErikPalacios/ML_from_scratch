# Dojo de entrenamiento ML engineer's · Tu GPU en casa · Estación 1: ¿Qué GPU tengo y cuánto me cabe?

Este es un mini-proyecto de práctica. Un profesor tiene una laptop gamer de 2020 (RTX 2060 de 6 GB, sin batería) y quiere que atienda a sus estudiantes con un LLM y entrene sus modelos. Antes de instalar nada hay que saber **qué es exactamente esa laptop**: su GPU, su VRAM, su compute capability, su driver, su Windows, su RAM, su disco y su cargador. Aquí se lee la laptop con un script de PowerShell que **solo lee** (`windows/leer-equipo.ps1`), y en la Mac se escribe el contrato de la ficha (`equipo.schema.json`), la ficha (`pipeline/ficha.py` → `equipo.json`) y la predicción de qué LLM cabe y qué falta antes de la estación 2 (`pipeline/predecir.py` → `prediccion.json` y `prediccion.md`). La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** En `entrada/` y en `mundo/muestras/` hay **MUESTRAS**: capturas con la forma exacta de una real, escritas por el kit para practicar. **No son de ninguna laptop.** Mientras la persona no corra `leer-equipo.ps1` en la suya, todo lo que sale de `ficha.py` y `predecir.py` es de una muestra, y la ficha lo dice (`"muestra": true`). Siempre que muestres un número, di si viene de su captura o de una muestra. Los números de `mundo/catalogo.json` (VRAM de las tarjetas, bytes de los modelos, drivers, builds) traen su fuente; el 1.5 GiB del programa y el 0.90 de UTIL son supuestos que mide la estación 3.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `windows/leer-equipo.ps1` | El script de la laptop: nvidia-smi, CIM/WMI, el registro y Windows Update. Escribe `equipo-crudo.txt` en UTF-8. En ASCII a propósito (PowerShell 5.1). | **No.** Se lee y se corre en la laptop (paso 7). |
| `entrada/equipo-crudo.txt` | La captura que se lee. Viene la MUESTRA del laboratorio; en el paso 7 va la de la persona. `entrada/anteriores/`: capturas viejas. | Solo para poner la captura de la laptop. |
| `mundo/` | `catalogo.json` (la tabla de la rama, modelos, drivers, builds, descargas), `comun.py`, `muestras/` (7 capturas de muestra), `fichas-ejemplo.json`, `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Los números del caso: A_LA_VEZ, CONTEXTO, UTIL, PROGRAMA_GIB, DRIVER_MIN, MIRRORED_BUILD, DISCO_GB, RAM_WSL_MIN_GB. | Solo si un arreglo lo pide. |
| `equipo.schema.json` | El contrato de la ficha (JSON Schema, Draft 2020-12). | **Sí** (paso 3). |
| `pipeline/ficha.py` | La captura → `equipo.json`, validado y con la huella de la captura. El contrato va arriba. | **Sí** (paso 4). |
| `pipeline/predecir.py` | La fila de la tabla, los avisos, la escalera de LLMs y el informe. El contrato va arriba. | **Sí** (pasos 5 y 6). |
| `equipo.json`, `prediccion.json`, `prediccion.md` | Lo que escriben `ficha.py` y `predecir.py`. | No a mano: se regeneran. |
| `verificar.py` | Los 8 checks de «listo». | No. |
| `romper.py` | Mete fallas en la entrada, en `caso.env` o en el esquema. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la laptop de la persona pueden diferir, dilo.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la laptop no lo puedes correr tú**: dale a la persona el comando de PowerShell exacto y espera a que te pegue la salida.
- **La laptop no se toca.** No le pidas instalar nada, ni cambiar la política de ejecución (`Set-ExecutionPolicy`), ni actualizar el driver o Windows en esta estación: eso es de la estación 2. Lo único que corre ahí es `powershell -ExecutionPolicy Bypass -File .\leer-equipo.ps1 -Voltios <V> -Amperes <A>` (el Bypass vale solo para esa corrida) y comandos que solo leen (`nvidia-smi`, `Get-CimInstance`, `Get-ItemProperty`, `Get-Content`, `Get-ExecutionPolicy -List`). Sin permisos de administrador.
- La captura viaja a la Mac como archivo de texto (USB o correo). Si llega en UTF-16 (alguien la guardó con «>» en PowerShell 5.1), se convierte con `iconv -f UTF-16 -t UTF-8`; no se reescribe a mano.
- Usa el Python del entorno (`source .venv/bin/activate`).
- Antes de correr algo que cambia archivos (`python pipeline/ficha.py` y `predecir.py` sin `--muestra`, `python mundo/reiniciar.py`, `python romper.py`, mover capturas en `entrada/`), dilo. Lo que solo lee (`verificar.py`, `ficha.py --muestra`, `predecir.py --muestra`, `xxd`, `grep`, `shasum`) se puede correr directo.
- Enséñale a mirar, en este orden: `python verificar.py <check>`, la captura (`grep -n "^### " entrada/equipo-crudo.txt`, `xxd entrada/equipo-crudo.txt | head -2`), `equipo.json`, `prediccion.md`.
- Los tiempos: todo en la Mac tarda segundos; `leer-equipo.ps1` en la laptop, de 1 a 5 min (casi todo, la búsqueda de actualizaciones; `-SinActualizaciones` la salta).
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-12 10:42 · Construir con ayuda · paso 4 (la ficha)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su captura o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "gpu-casa-identifica",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-12T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-12T10:42:30-06:00", "ronda": "guiado", "paso": "ficha", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-12T10:41:02-06:00", "pasan": ["mundo", "entrada"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
