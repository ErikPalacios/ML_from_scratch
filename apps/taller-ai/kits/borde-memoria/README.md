# Dojo · IA en el borde · Estación 4: 4 GB para todo

Un mini-proyecto para practicar la cuarta estación de «IA en el borde»: la Jetson Nano tiene 4 GB para todo (el sistema, la cámara, la GPU, el engine y tu código comparten la misma RAM). Aquí se mide cuánto cuesta cada pieza de la pipeline de la estación 3 y cuánto queda libre, se prueba qué swap conviene (zram, un archivo en la microSD o ninguno) y se corren 10 minutos seguidos en cada modo de energía, con y sin ventilador, para saber cuál sostiene los 15 FPS sin frenarse por calor.

En la Mac escribes cuatro cosas: la lectura del registrador de `tegrastats` (`pipeline/registro.py`), el presupuesto de la memoria contra tu predicción (`pipeline/presupuesto.py`), el swap (`pipeline/swap.py`) y la energía con su decisión (`pipeline/energia.py`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/memoria/

## Dónde corre

- **En la Jetson (JetPack 4.6.x: Ubuntu 18.04, Python 3.6.9, TensorRT 8.2.1):** los scripts de `jetson/`: `preparar.sh` (solo revisa), `registrar.py` (el registrador de `tegrastats`), `escalones.py` (con `cuda_ctx.py`), `presion.py`, `swap.sh`, `sostenido.sh` y `por_segundo.py`. Llegan a `~/dojo/memoria/` con `mac/llevar.sh`, junto con la decisión de la estación 3. Usan la estación 3 que ya está en `~/dojo/camara/` (no la copian).
- **En tu Mac:** Python 3.10 o más nuevo, sin paquetes, para `pipeline/`, `verificar.py` y `romper.py`. Docker, solo para probar lo de la Jetson con su Python: `bash mac/contenedor.sh …` (Ubuntu 18.04 de ARM, Python 3.6.9).
- Mientras no traigas lo tuyo, `entrada/` tiene **MUESTRAS** del laboratorio. No son de ninguna Jetson: tienen la forma exacta de una captura real, y lo dicen en su primera línea («MUESTRA del kit»).

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts capturas     # registro, presupuesto, swap, energia y listo esperan tu código
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Jetson, en orden

Hace falta la estación 3 de esta rama (`~/dojo/camara/` en la Jetson y su `decision.json` en `~/dojo-b3/` de tu Mac) y, para las corridas con ventilador, un ventilador de 5 V con PWM en J15. Las corridas sostenidas son 5 × 10 min más lo que tarda en enfriar: ≈ 1.5 h. Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página.

```bash
cp ~/dojo-b3/decision.json entrada/estacion3/                       # Mac: el engine y el --pre de la estación 3
bash mac/llevar.sh                                                   # Mac: scripts, caso.env y la decisión a ~/dojo/memoria/
ssh jetson-dojo 'bash ~/dojo/memoria/preparar.sh'                    # Jetson: ¿está todo? (solo revisa, ≈ 5 s)
ssh jetson-dojo 'python3 ~/dojo/memoria/registrar.py --etiqueta prueba --segundos 30'
ssh -t jetson-dojo 'sudo -v && python3 ~/dojo/memoria/escalones.py'  # ≈ 2 min, usa la cámara
ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh ver'                 # y las tres pruebas de presión (la página)
ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si'           # 10 min; luego 0 no, 1 si, 1 no, 0 si --clocks
bash mac/traer.sh                                                    # Mac: las capturas a entrada/
python3 pipeline/presupuesto.py && python3 pipeline/swap.py && python3 pipeline/energia.py
python3 verificar.py
```

## Qué hay aquí

| | |
|---|---|
| `jetson/` | Lo que corre en la Jetson (Python 3.6 y bash): `preparar.sh`, `registrar.py` (tegrastats → CSV, con flush y fsync), `escalones.py` y `cuda_ctx.py` (la memoria pieza por pieza), `presion.py` (pide memoria hasta su guarda), `swap.sh` (ver y cambiar el swap, sin tocar `/etc`), `sostenido.sh` (10 min en un modo, con o sin ventilador, y lo regresa todo al final) y `por_segundo.py`. |
| `mac/` | `llevar.sh` y `traer.sh` (ida y vuelta por SSH), `contenedor.sh` (un Ubuntu 18.04 de ARM con el Python de la Jetson, en Docker; con `--memoria 512m`, un límite de memoria como el de la estación 5). |
| `entrada/` | Las capturas de la Jetson (11 `.txt`, 6 `.csv` y las líneas crudas de la prueba del registrador), tu `prediccion.json` y `estacion3/decision.json`. MUESTRAS hasta que traigas las tuyas. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, las muestras (el laboratorio y 7 variantes que salen mal a propósito), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` los confirma la primera corrida real. |
| `pipeline/registro.py`, `presupuesto.py`, `swap.py`, `energia.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 8 checks de la estación y las 6 fallas. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso de la ronda Construir con ayuda y solo los objetivos para Construir solo. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-13)

JetPack 4.6.1 (L4T R32.7.1, kernel 4.9) con TensorRT 8.2.1 y Python 3.6.9. Los scripts de la Jetson se probaron en la Mac en un contenedor `ubuntu:18.04` de ARM (Python 3.6.9) con una Jetson de mentira (un `tegrastats`, un `nvpmodel` y un `jetson_clocks` falsos, zonas térmicas y ventilador en carpetas, sin GPU ni cámara): corren en 3.6, escriben la forma correcta, se detienen limpio y regresan lo que cambian. **`tegrastats`, `nvpmodel`, `jetson_clocks`, zram, el ventilador, `/proc/meminfo` de la Nano y el engine no se corrieron para escribir este kit: están por probar en la Jetson.** Las rutas y comandos salen de la documentación de L4T 32.7.1, del código del kernel y de los paquetes de NVIDIA (ver `mundo/muestras/LEEME.md`).

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas de `mundo/muestras/` las escribió el kit (fuentes de su forma en `mundo/muestras/LEEME.md`). JetPack, TensorRT, `tegrastats`, `nvpmodel` y `jetson_clocks` son de NVIDIA.
