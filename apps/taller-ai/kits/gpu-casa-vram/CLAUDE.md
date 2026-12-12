# Dojo de entrenamiento ML engineer's · Tu GPU en casa · Estación 3: El presupuesto de VRAM

Este es un mini-proyecto de práctica. Un profesor tiene una laptop gamer de 2020 (RTX 2060 de 6 GB, sin batería), que en la estación 2 quedó con WSL2, Docker Engine y el NVIDIA Container Toolkit, y con la Mac entrando por SSH (`ssh laptop-dojo`). En la estación 4 va a entrenar ahí una ResNet-50 con fotos de 224 × 224 y 13 clases. Aquí se responde antes: **¿cuánta memoria de la GPU pide, y qué batch cabe?** Primero con una cuenta, en la Mac; después midiendo, en la laptop; y con un OOM (*out of memory*) provocado a propósito.

En la Mac se escriben cuatro cosas:

- `pipeline/presupuesto.py`: los bloques (pesos, gradientes, estados del optimizador, activaciones, contexto de CUDA, lo de Windows, margen) y el batch máximo (→ `prediccion.json` y `prediccion.md`).
- `pipeline/contar.py`: los parámetros y las activaciones de la ResNet-50, contados con PyTorch en la CPU de la Mac (→ `modelo.json`).
- `pipeline/comparar.py`: lee lo que dejó `laptop/medir.sh` y lo pone junto a la predicción (→ `comparacion.json` y `comparacion.md`).
- `pipeline/oom.py`: lee el mensaje del OOM y dice por qué no cupo.

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** La cuenta de `contar.py` sí es real: corre PyTorch en la CPU de la Mac. Pero en `entrada/` y en `mundo/muestras/` hay **MUESTRAS**: una ficha y mediciones con la forma exacta de las reales, escritas por el kit. **No son de ninguna laptop.** Sus números salen de la cuenta más unos gastos inventados para practicar. Mientras la persona no traiga su medición, todo lo que sale de `comparar.py` es de una muestra, y lo dice («MUESTRA del kit» en la primera línea de la captura). Siempre que muestres un número, di si viene de su laptop, de la cuenta de la Mac o de una muestra. En `caso.env`, los que dicen `[supuesto]` (`WINDOWS_MIB`, `CONTEXTO_MIB`, `MARGEN_PCT`, `LIBRE_MIN_MIB`, `TOLERANCIA_PCT`) se quedan como están: lo medido no se escribe ahí, sale en `comparacion.md`.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `laptop/medir.sh` | Corre en Ubuntu (WSL2) de la laptop, lanzado desde la Mac por SSH. Anota `nvidia-smi` de Windows y de WSL, corre `medir.py` en el contenedor `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` y deja `~/dojo/vram/medicion-cruda.txt`. | **No.** |
| `laptop/medir.py` | La medición, dentro del contenedor: el contexto, el modelo, la inferencia por batch (con `torch.inference_mode()`), el entrenamiento por batch con AdamW hasta el primer OOM, y el OOM. `--ensayo` recorre el camino en la CPU de la Mac sin medir nada. | **No** (salvo que un arreglo lo pida). |
| `entrada/` | `equipo.json` (la ficha de la estación 1) y `medicion-cruda.txt`. Vienen MUESTRAS; luego van las de la persona. `entrada/anteriores/`: las viejas. | Solo para poner lo de la laptop. |
| `mundo/` | `comun.py`, `muestras/` (3 fichas, 3 mediciones, 4 mensajes de OOM), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | El modelo, los bytes de FP32, el optimizador, los supuestos y las escaleras de batches. | Solo si un arreglo lo pide. |
| `pipeline/presupuesto.py` | La cuenta → `prediccion.json` y `prediccion.md`. El contrato va arriba. | **Sí** (pasos 1 y 3). |
| `pipeline/contar.py` | La ResNet-50 en la CPU → `modelo.json`. | **Sí** (paso 2). |
| `pipeline/comparar.py` | La medición + la cuenta → `comparacion.json` y `comparacion.md`. | **Sí** (paso 5). |
| `pipeline/oom.py` | El mensaje del OOM, leído. | **Sí** (paso 6). |
| `modelo.json`, `prediccion.*`, `comparacion.*` | Lo que escriben los scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 9 checks de «listo». | No. |
| `romper.py` | Mete fallas en la entrada, en `caso.env` o en `laptop/medir.py`. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la laptop de la persona pueden diferir, dilo.
- Todo en la Mac corre con el venv activo (`source .venv/bin/activate`): `python`, no `python3` del sistema (ahí no está PyTorch).
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la laptop no lo puedes correr tú.** Dale a la persona el comando exacto, di en qué máquina va (la Mac, que le habla a la laptop por SSH) y cuánto tarda, y espera a que te pegue la salida.
- **En la laptop, solo `medir.sh`.** No instales nada fuera de Docker, ni PyTorch dentro de WSL, ni un driver de Linux. No cambies `PYTORCH_CUDA_ALLOC_CONF` para «arreglar» un OOM sin antes leerlo con `oom.py`: el OOM a propósito es parte de la estación.
- Antes de medir, pídele que cierre en Windows lo que use la GPU (juegos, videos en el navegador): lo que ya ocupa Windows entra en la cuenta.
- Antes de correr algo que cambia archivos, dilo: `python pipeline/contar.py`, `presupuesto.py` y `comparar.py` sin `--muestra`, `python mundo/reiniciar.py`, `python romper.py`, mover capturas en `entrada/`. Lo que solo lee se puede correr directo: `verificar.py`, los `--muestra`, `--imprime`, `oom.py`, `medir.py --ensayo`, `grep`, `shasum`.
- Enséñale a mirar, en este orden: `python verificar.py <check>`, `prediccion.md` o `comparacion.md`, la captura (`grep -n "^### " entrada/medicion-cruda.txt`, `sed -n '/^### entrenamiento/,/^### /p' entrada/medicion-cruda.txt`), y por último la laptop (`ssh laptop-dojo '…'`).
- Los tiempos: `contar.py`, unos 2 s en la CPU de la Mac; `verificar.py`, unos 5 s; `pip install -r requirements.txt`, de 1 a 3 min. En la laptop, la imagen de PyTorch baja la primera vez (≈ 3.3 GB comprimida: de 5 a 30 min según tu internet) y `medir.sh` tarda ≈ 2 min. Son estimaciones del kit: la primera corrida real las confirma.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-12 10:42 · Construir con ayuda · paso 3 (la predicción)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su laptop, de la cuenta de la Mac o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "gpu-casa-vram",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-12T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-12T10:42:30-06:00", "ronda": "guiado", "paso": "prediccion", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-12T10:41:02-06:00", "pasan": ["mundo", "scripts"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python -m json.tool taller/progreso.json > /dev/null`.
