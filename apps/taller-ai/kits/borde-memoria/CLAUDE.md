# Dojo de entrenamiento ML engineer's · IA en el borde · Estación 4: 4 GB para todo

Este es un mini-proyecto de práctica. Un súper en línea arma sus pedidos en una bodega sin internet confiable; sobre la banda de empaque, una cámara revisa cada producto antes de cerrar la caja, y la decisión la toma ahí mismo una Jetson Nano de 4 GB (la de un JetBot). La estación 1 dejó la Jetson lista (JetPack 4.6.x, sin escritorio, `ssh jetson-dojo`), la estación 2 eligió un engine FP16 de TensorRT y la estación 3 armó la pipeline de la cámara (`~/dojo/camara/camara.py`, con su `decision.json`: el `--pre` y el engine). Esta estación responde tres preguntas para que la banda aguante el turno entero:

- **¿Cuánto queda libre con todo corriendo, y cabe un segundo engine?** (la estación 7 querrá dos a la vez). `escalones.py` levanta las piezas una por una (reposo, la cadena de GStreamer con la cámara, el contexto de CUDA, el engine con sus bibliotecas, la pipeline entera) y mide lo que costó cada una como la caída de `MemAvailable`. La persona **predice antes** (`entrada/prediccion.json`) y compara.
- **¿Qué swap conviene?** `presion.py` pide memoria con la cámara corriendo hasta su guarda, con zram (el de fábrica), con un archivo de swap en la microSD y sin swap; `swap.sh` cambia el swap y lo regresa.
- **¿En qué modo de energía, y con o sin ventilador, se sostienen los 15 FPS?** `sostenido.sh` corre la cámara 10 minutos en cada combinación (MAXN con y sin ventilador, 5W con y sin ventilador, MAXN con `jetson_clocks`) con `registrar.py` anotando `tegrastats` y los topes de frecuencia cada segundo, y al final lo regresa todo.

En la Mac se escriben cuatro cosas:

- `pipeline/registro.py`: `parsear()` una línea de `tegrastats`, `leer_csv()` el CSV del registrador, `por_minuto()` y `resumen()`. Lo usan los otros tres.
- `pipeline/presupuesto.py`: `entrada/escalones.txt` contra `entrada/prediccion.json` → `presupuesto.json` y `presupuesto.md`.
- `pipeline/swap.py`: `entrada/presion-*.txt` y `swap-ver.txt` → `swap.json` y `swap.md`.
- `pipeline/energia.py`: `entrada/sostenido-*.txt` y sus `.csv` → `energia.json`, `energia.md` y `decision.json` (lo que reciben las estaciones 5 y 7).

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** En `entrada/` y en `mundo/muestras/` hay **MUESTRAS**: capturas con la forma exacta de una real (los CSV los escribe el mismo `registrar.py`; las demás copian la forma que dejan los scripts, probada en el contenedor; las fuentes de cada forma están en `mundo/muestras/LEEME.md`), escritas por el kit para practicar. **No son de ninguna Jetson.** Sus cifras son plausibles (la física de la Nano y los foros de NVIDIA), nunca medidas. Mientras la persona no traiga las suyas, todo lo que sale de los cuatro scripts es de una muestra, y lo dicen (`"muestra": true`, y la primera línea de cada captura dice «MUESTRA del kit»). Siempre que muestres un número, di si viene de su Jetson o de una muestra. Los números de `caso.env` traen su fuente en un comentario; los que dicen `[supuesto]` o `[por verificar]` los confirma la primera corrida real.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `jetson/preparar.sh` | Solo revisa: la estación 3 en `~/dojo/camara/`, el engine contra la decisión, `tegrastats`, `nvpmodel`, `jetson_clocks`, el ventilador, las zonas térmicas, el swap, que no haya escritorio, lugar en `/var` y sudo. ≈ 5 s. | **No.** Corre en la Jetson. |
| `jetson/registrar.py` | `tegrastats` (con `sudo`, si no, no da la frecuencia de la GPU) → un CSV con columnas fijas + la línea cruda aparte. `flush()` en cada fila (sobrevive a `kill -9`), `os.fsync()` cada 10 (sobrevive a un corte de luz), rota cada hora, Ctrl+C cierra limpio. Al final de cada fila, los **topes** de frecuencia de `/sys` (el throttling baja el tope; el DVFS solo la frecuencia actual). | **No.** |
| `jetson/escalones.py`, `jetson/cuda_ctx.py` | Los 5 escalones de la memoria. `cuda_ctx.py` es el proceso hijo que crea el contexto de CUDA (`cudaFree(0)`) y luego carga el engine. ≈ 2 min; usa la cámara. `--falso` para el contenedor. | **No.** |
| `jetson/presion.py` | Pide memoria en trozos de 64 MiB y la toca, con la cámara corriendo (`--con-camara`), hasta pedir `PRESION_MB` o hasta su guarda (`MemAvailable` + el swap libre, con el de zram multiplicado por lo que **no** cuesta en RAM, ≈ 0.5, porque zram guarda las páginas comprimidas en la misma RAM; menos el trozo, bajo `RESERVA_PRESION_MB`): nunca llega al OOM killer. Se pone primero en la fila del OOM killer (`oom_score_adj` 1000). | **No.** |
| `jetson/swap.sh` | `ver`, `archivo` (con `dd`, prioridad 0, **sin** `/etc/fstab`), `quitar-archivo`, `zram-off` (`swapoff` + `reset` de cada `/dev/zramN`: `systemctl stop nvzramconfig` no lo apaga) y `zram-on`. `--simular` dice qué haría. | **No.** |
| `jetson/sostenido.sh` | Una corrida de 10 min: enfría, pone el modo, `jetson_clocks` si se pide, el ventilador en manual (255 o 0), 60 s de reposo, la cámara, vigila la temperatura (se detiene a `TEMP_ABORTAR`) y al salir, pase lo que pase (`trap`), regresa el modo 0, `jetson_clocks --restore` y el ventilador en automático. `--simular` dice qué haría. | **No.** |
| `jetson/por_segundo.py` | Cuadros por segundo de una captura de `camara.py` (lo usa `sostenido.sh`). | **No.** |
| `mac/llevar.sh`, `mac/traer.sh` | Ida (scripts, `caso.env`, la decisión de la estación 3) y vuelta (las capturas a `entrada/`, las anteriores a `entrada/anteriores/`). | **No.** |
| `mac/contenedor.sh` | Un Ubuntu 18.04 de ARM con el Python de la Jetson, en Docker; `--memoria 512m` le pone un límite de memoria. | **No.** |
| `entrada/` | Las capturas, `prediccion.json` y `estacion3/decision.json`. MUESTRAS hasta que traiga las suyas. `entrada/anteriores/`: lo viejo; nunca se borra. | Solo `traer.sh`, la copia de la decisión y **la predicción, que escribe la persona antes de medir**. |
| `mundo/` | `comun.py`, `muestras/` (el laboratorio y 7 variantes), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Los números del caso. | Solo si un arreglo lo pide. |
| `pipeline/registro.py`, `presupuesto.py`, `swap.py`, `energia.py` | Lo que escribe la persona. El contrato va arriba de cada uno; la «plomería (dada)» ya viene escrita. | **Sí** (pasos 2 a 7). |
| `presupuesto.*`, `swap.*`, `energia.*`, `decision.json` | Lo que escriben los scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 8 checks de «listo». | No. |
| `romper.py` | Mete fallas en `entrada/` o en los scripts de la Jetson. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Lo que hay que entender (y decir con cuidado)

- **Memoria unificada (*unified memory*).** En la Jetson la GPU no tiene memoria propia: lo que pide CUDA sale de la misma RAM que usa Linux. Por eso baja `MemAvailable` y sube el «RAM usado» de `tegrastats`, pero **no** aparece en el RSS (*resident set size*, `VmRSS`) del proceso. `/proc/meminfo` trae `NvMapMemUsed` (lo que el driver nvmap le dio a la GPU, sin sudo); el detalle por proceso, `/sys/kernel/debug/nvmap/iovmm/clients`, pide root.
- **`MemAvailable`, no `MemFree`.** `MemFree` es la RAM que nadie usa, ni para la page cache (copias de archivos que Linux guarda por si se vuelven a leer y suelta cuando hace falta). `MemAvailable` es la estimación del kernel de cuánto puede pedir un programa nuevo sin ir a swap. El presupuesto se hace con la caída de `MemAvailable`.
- **Lo que pesa no es el engine.** El archivo del engine FP16 son ≈ 47 MiB; al deserializarlo, TensorRT carga cuBLAS y cuDNN si sus tácticas los usan, y NVIDIA dice que eso cuesta 600–800 MiB en la Nano (y no se suelta hasta que el proceso termina). Por eso la predicción tiene una partida «bibliotecas» y el escalón `engine` las mide juntas. El contexto de CUDA solo no tiene cifra publicada para la Nano: se mide.
- **Un segundo engine** en otro proceso paga su propio contexto y sus bibliotecas: cabe si lo libre con la pipeline corriendo alcanza para `cuda + engine + MARGEN_MB`. En el mismo proceso costaría mucho menos, pero eso no se midió aquí.
- **Swap.** zram es swap comprimido **en la RAM** (JetPack lo prende de fábrica: 4 dispositivos, la mitad de la RAM, prioridad 5); no escribe en la microSD. Un archivo de swap en la microSD escribe cada página que sale (una A1 garantiza 500 escrituras de 4 KB por segundo, ≈ 2 MB/s): lento y la desgasta. La GPU no se va a swap: el swap solo mueve páginas de la CPU.
- **Modos de energía (`nvpmodel`).** 0 = MAXN (10 W: 4 núcleos, CPU 1479 MHz, GPU 921.6 MHz) y 1 = 5W (2 núcleos, CPU 918, GPU 640 según la guía; en `/sys` puede leerse 921.6 y 614.4). **El modo sobrevive al reinicio**: `sostenido.sh` regresa a 0 al terminar; si una corrida se corta a la mitad, `sudo nvpmodel -m 0`.
- **`jetson_clocks`** fija la frecuencia mínima en la máxima del modo (no la sube) y desde L4T 32.4 ya no prende el ventilador (solo con `--fan`).
- **Throttling** (el freno por calor): a 97 °C de CPU-therm y 97.5 °C de GPU-therm el kernel **baja el tope** de frecuencia; a 102 °C se apaga. La frecuencia actual también baja sola cuando no hay trabajo (DVFS: escalado dinámico de voltaje y frecuencia): por eso el throttling se busca en el tope, no en la frecuencia actual. PLL-therm ≥ 70 °C hace que la DRAM refresque más seguido (`dmesg` lo dice): es un aviso, no un freno. `PMIC@100C` es un valor fijo del driver: no se usa.
- **El ventilador** (J15, 5 V con PWM) gira solo por temperatura (`temp_control=1`, desde ≈ 51 °C). «Sin ventilador» en esta estación = `temp_control=0` y `target_pwm=0`; al final, `temp_control=1` otra vez.
- **Potencia contra energía por cuadro.** `POM_5V_IN` es la potencia de entrada del módulo (mW); la energía por cuadro es mW / FPS = mJ por cuadro. El ventilador va en la tarjeta base, fuera de ese medidor: `energia.py` le suma `FAN_MW` (un supuesto).
- **Por probar en la Jetson** (no se corrió para escribir el kit): la salida exacta de `tegrastats` con 4.6.1, los nombres de las zonas térmicas, las rutas de `/sys` de la GPU, `nvzramconfig`, que `tegrastats` entregue cada línea a un tubo (`stdbuf -oL`), y si el ventilador del JetBot es de PWM.

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la Jetson de la persona pueden diferir, dilo.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la Jetson no lo puedes correr tú** (salvo por `ssh jetson-dojo '…'` cuando la persona ya lo dejó listo y te lo pide). Dale el comando exacto, di en qué máquina va (la Mac o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida.
- **La predicción va antes de medir.** Que la persona llene `entrada/prediccion.json` con sus números y sus fuentes antes de correr `escalones.py`; no se la llenes tú.
- **Lo que no se toca de la Jetson:** nada queda escrito en `/etc` (el swap no va a `/etc/fstab`, no `systemctl disable`), el modo vuelve a 0, el ventilador a automático, y nada de `apt`. Los cambios de swap se regresan con `swap.sh quitar-archivo` y `swap.sh zram-on` (o reiniciando). Si un script se cortó, `bash ~/dojo/memoria/swap.sh ver` y `nvpmodel -q` dicen cómo quedó.
- **Calor:** `sostenido.sh` se detiene a `TEMP_ABORTAR` (95 °C, antes del freno). Sin ventilador en MAXN puede subir mucho: es parte de la lección, pero no se cocina la tarjeta. No subas `TEMP_ABORTAR`.
- **La cámara es de un proceso a la vez.** `escalones.py`, `presion.py --con-camara` y `sostenido.sh` la usan: uno a la vez, y nada de `camara.py` en otra terminal.
- **Python 3.6 en la Jetson.** Lo de `jetson/` no usa `capture_output=`, `text=`, `dataclasses`, `from __future__ import annotations`, `perf_counter_ns`, `:=` ni `f"{x=}"`. Si cambias algo ahí, pruébalo antes en la Mac con `bash mac/contenedor.sh python3 /jetson/<script> …`.
- Antes de correr algo que cambia archivos, dilo: los cuatro `pipeline/*.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, `mac/llevar.sh`, `mac/traer.sh`. Lo que solo lee se puede correr directo: `verificar.py`, `grep`, `sed -n`, `shasum`, `cat`.
- Enséñale a mirar, en este orden: `python3 verificar.py <check>`, `presupuesto.md`, `swap.md` o `energia.md`, la captura (`grep -n "^### " entrada/escalones.txt`, `grep "MemAvailable\|NvMapMemUsed" entrada/escalones.txt`, `sed -n '/^### trozos/,/^### alto/p' entrada/presion-zram.txt`, `sed -n '/^### vigilancia/,$p' entrada/sostenido-m0-sin.txt`), y por último la Jetson.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-13 10:42 · Construir con ayuda · paso 3 (presupuesto)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su Jetson o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "borde-memoria",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-13T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-13T10:42:30-06:00", "ronda": "guiado", "paso": "presupuesto", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-13T10:41:02-06:00", "pasan": ["mundo", "scripts", "capturas"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
