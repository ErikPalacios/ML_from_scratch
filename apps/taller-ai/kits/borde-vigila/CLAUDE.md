# Dojo de entrenamiento ML engineer's · IA en el borde · Estación 8: Vigilar lo que no ves

Este es un mini-proyecto de práctica. Un súper en línea arma sus pedidos en una bodega sin internet confiable; sobre la banda de empaque, una cámara revisa cada producto y una Jetson Nano de 4 GB (JetPack 4.6.1) decide ahí mismo. Las estaciones 6 y 7 hicieron que nada se pierda y que el modelo se actualice sin parar la bodega. Esta estación hace que **tu Mac sepa lo que pasa en la Jetson sin verla**:

- **El vigía.** Dentro del contenedor de la banda, cada `MUESTRA_S` = 10 s lee `/sys` y `/proc` (zonas térmicas, memoria, carga y tope de la GPU, núcleos en línea, modo de energía) y lo que mide el **gancho** en la banda (brillo y nitidez de uno de cada `IMAGEN_CADA` cuadros, con `imagen/vigila/medidas.py`); cada `VENTANA_S` = 60 s guarda **un registro** (`metricas v1`) en la tabla `metricas` del mismo `buffer.db` de la estación 6, con su tope propio (`METRICAS_MAX_MB`): con el disco lleno se adelgaza y se sacrifica antes que un evento.
- **El enviador.** El de la estación 6 con una vuelta más: primero los eventos y las fotos, **después** las métricas (`POST /metricas`).
- **El puente (tu Mac).** Lee lo que llegó al receptor, reconstruye la **hora de origen** con TU `pipeline/hora.py` (por arranque: `hora_mono` + el mínimo de `recibido − hora_mono`), la escribe en Prometheus por **remote write** con esa hora (no la de llegada), calcula el **drift** con TU `pipeline/drift.py` contra la referencia de campo, y publica `dojo_ultimo_contacto_timestamp_seconds` (lo que mira la alerta Silencio).
- **La vigilancia (tu Mac, en Docker).** Prometheus con `out_of_order_time_window: 7d` (acepta lo que llega tarde), TUS reglas (`pipeline/reglas.yml`), Alertmanager (rutas por `familia`, la inhibición Silencio → modelo y equipo), Grafana y un buzón que guarda cada alerta.

En la Mac se escriben cinco archivos y unas reglas: `pipeline/hora.py` (`desfase_por_arranque()`, `hora_real()`, `desfase_reloj()`), `pipeline/registro.py` (`presupuesto()`), `pipeline/referencia.py` (`medir_foto()`, `referencia_campo()`), `pipeline/drift.py` (`psi()`, `z_dudosos()`, `evaluar()`), `pipeline/huecos.py` (`silencios()`, `causa()`) y `pipeline/reglas.yml` + `pipeline/pruebas.yml`. `pipeline/vigila.py` viene hecho: junta todo en `decision.json` (`borde/vigila v1`).

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Lo que corrió en la Mac es **REAL**: `construir.txt`, `mac-py36.txt` (el vigía, la tabla, el disco lleno y el enviador con Python 3.6.9 en la imagen y en `python:3.6-slim`), `mac-reglas.txt` (promtool contra `pipeline/reglas.yml`) y `mac-vigila.txt` (la banda, el enviador, el receptor, el puente, Prometheus, Alertmanager y Grafana juntos, **en contenedores de la Mac, con `/sys` falso y engines falsos: no es la Jetson**; 5 escenarios: normal, luz baja, modelo peor, red caída, corte de luz). Las capturas de la Jetson (`preparar`, `jalar`, `servicio`, `vigia-una-vez`, `estado`, `sin-red`, `cambiar-luz`) son **MUESTRAS**: la forma exacta que dejan los scripts, con números plausibles, nunca medidos en una Jetson; su primera línea dice «MUESTRA del kit». La corrida de `mundo/muestras/corrida/` (4 h de banda) también es MUESTRA: sus números los inventó `hacer_muestras.py` con semilla fija. Siempre que muestres un número, di si viene de su Mac, de su Jetson o de una muestra.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `imagen/vigila/vigia.py` | El vigía (Python 3.6): `Lector` (lee `/sys` y `/proc`, o una raíz falsa con `--raiz`), `Vigia.paso()` (una muestra cada `MUESTRA_S`, un registro cada `VENTANA_S`), `--una-vez`. | No. |
| `imagen/vigila/gancho.py`, `medidas.py` | El gancho dentro de la banda (mide 1 de cada `IMAGEN_CADA` cuadros y escribe a `/dev/shm` cada `IMAGEN_FLUSH_S`) y las medidas (gris BT.601, brillo, `log10(1 + var(laplaciano))`). `medidas.py` es el MISMO que importa `pipeline/referencia.py`. | No. |
| `imagen/vigila/metricas.py` | El registro `metricas v1` (`validar()`), la tabla en `buffer.db` (guardar, pendientes, confirmar, adelgazar, purgar). | No. |
| `imagen/vigila/enviador_vigila.py` | El enviador de la estación 6 + las métricas (después de los eventos). | No. |
| `imagen/vigila/servicio_vigila.py`, `vigia_banda.py`, `falso_imagen.py` | El ENTRYPOINT (el supervisor de la estación 7 + el vigía), la banda con el gancho, imágenes falsas para la Mac. | No. |
| `imagen/Dockerfile` | FROM la imagen de la estación 7, una COPY (una capa). | Solo si un arreglo lo pide. |
| `mac/receptor.sh`, `receptor_vigila.py` | El receptor de la estación 6 + `POST /metricas` (en la misma `recibido.db`). | No. |
| `mac/puente.py` | De `recibido.db` a Prometheus (remote write 1.0, protobuf + snappy a mano, sin paquetes): la hora de origen, los contadores, el drift, lo que se aparta (futuro) y lo que se rechaza (400). Estado en `~/dojo-b8/puente.json`. | Solo si un arreglo lo pide. |
| `mac/vigilancia.sh`, `mac/vigilancia/` | `arrancar`, `parar`, `estado`, `recargar` (promtool + amtool antes de `/-/reload`), `probar-reglas`. `prometheus.yml`, `alertmanager.yml`, Grafana. | Solo si un arreglo lo pide. |
| `mac/buzon.py` | Recibe los webhooks de Alertmanager y los guarda en `~/dojo-b8/buzon.jsonl`. | No. |
| `mac/raiz_falsa.py`, `reproducir.py` | Un `/sys` falso (con `--escena`, `--reiniciar`, `--reloj`); la corrida de muestra como si llegara ahora (para ver las alertas sin Jetson). | No. |
| `mac/probar-py36.sh`, `probar-vigila.sh` | Las pruebas de la Mac (≈ 1 min y ≈ 12 min). Arrancan y borran contenedores y volúmenes `dojo-prueba-*`, puertos 9992–9997. | No. |
| `mac/contexto.sh`, `construir.sh`, `subir.sh`, `llevar.sh`, `traer.sh` | La imagen, tu registro, la ida y la vuelta. | No. |
| `jetson/*.sh` | `preparar` (solo revisa), `jalar`, `servicio`, `vigia-una-vez`, `estado`, `sin-red`, `cambiar-luz`. | **No.** Corren en la Jetson. |
| `entrada/` | Las capturas y `estacion7/decision.json`. | Solo los scripts y la copia de la decisión. |
| `mundo/` | `comun.py`, `referencia-a4.json`, las muestras, `de-otras/` (con `SHA256SUMS`), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Los números del caso, con su fuente. | Solo si un arreglo lo pide. |
| `pipeline/*.py`, `reglas.yml`, `pruebas.yml` | Lo que escribe la persona (pasos 2–7). El contrato va arriba de cada función; la «plomería (dada)» ya viene escrita. `vigila.py` viene hecho. | **Sí.** |
| `hora.json`, `registro.json`, `referencia.json`, `drift.json/.md`, `huecos.json/.md`, `decision.json`, `vigila.md` | Lo que escriben los scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 11 checks de «listo». | No. |
| `romper.py` | Mete fallas en el código de la imagen, en el puente, en la configuración de la vigilancia o en `caso.env`. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Lo que hay que entender (y decir con cuidado)

- **Empujar, no jalar.** Prometheus normalmente *jala* (scrape): pregunta cada 15 s. La Jetson no tiene IP fija ni puertos abiertos hacia la Mac, y con la red caída cada scrape fallido es un hueco para siempre. Aquí la Jetson guarda (buffer.db) y *empuja* cuando puede; el puente escribe con remote write. Es lo que hacen los agentes de borde (Prometheus Agent mode, Grafana Alloy), con la diferencia de que aquí el buffer es el de la estación 6.
- **La hora.** El reloj de la Jetson no tiene pila (el kit de desarrollo trae el RTC pero no su batería) ni NTP sin internet: después de un corte de luz puede volver atrás. `hora_mono` (CLOCK_MONOTONIC) no salta pero vuelve a 0 en cada arranque; `recibido` (la Mac, con NTP) es buena pero llega tarde si la red se cayó. Por arranque, `recibido − hora_mono` = desfase + lo que tardó en llegar (≥ 0): el **mínimo** es la mejor estimación del desfase (es la idea del filtro de NTP: la muestra con menos retraso). La hora de la Jetson solo se COMPARA (`dojo_reloj_desfase_seconds`, alerta RelojMal), nunca se grafica.
- **Datos atrasados.** Prometheus 3.x acepta muestras fuera de orden dentro de `out_of_order_time_window`, medida desde la muestra más nueva del TSDB (≈ ahora), no desde la serie. Más viejas: 400 «out of bounds». Remote write rechaza el lote entero si una muestra es mala: el puente lo parte a la mitad hasta aislarla (y nunca reintenta un 4xx salvo 429). Más de 10 min en el futuro también se rechaza: el puente aparta lo que viene con más de `FUTURO_MAX_S`.
- **Un registro por minuto.** Cada commit de SQLite con `synchronous=FULL` escribe el WAL y hace fsync: medido en la Mac (`mac-py36.txt`), ≈ 19 KB por commit aunque el registro pese ≈ 1.1 KB. Guardar cada muestra serían 6 veces más escrituras a la microSD. Se pierde como mucho un minuto en un corte de luz, y el siguiente registro (otro `boot_id`) dice que lo hubo.
- **Las medidas son el mismo código.** Si la Jetson mide brillo con otros pesos que la referencia, el PSI sube sin que cambie nada: *training-serving skew* (Google, «Rules of Machine Learning», regla 29). `referencia.json` guarda el sha256 de `medidas.py` y de `preprocess.py`.
- **Dos referencias.** La del entrenamiento (fotos de celular en tiendas) solo informa: contra ella casi seguro sale «cambió» desde el primer minuto. Las alertas comparan contra la de **campo**: las primeras `REF_CAMPO_H` = 2 h del modelo que está activo.
- **PSI y su azar.** PSI = Σ (a − r)·ln(a / r) por bin, con `PSI_EPS` para los bins vacíos. Reglas de pulgar: < 0.1 igual, 0.1–0.25 vigilar, ≥ 0.25 cambió (Siddiqi, «Credit Risk Scorecards», 2006). Sin ningún cambio, el PSI esperado con B bins es ≈ (B − 1)(1/n + 1/m): con 16 bins y 30 productos ≈ 0.5. Por eso `DRIFT_MIN_N` = 400 productos y, por debajo, «sin datos» (nunca «igual»). El n que cuenta son **productos**: los cuadros seguidos del mismo producto son casi la misma foto.
- **Imágenes antes que modelo.** Si cambió lo que ve la cámara, que el modelo dude más es consecuencia: la alerta es ImagenesCambiaron, no ModeloEmpeoro (la regla ModeloEmpeoro se calla con `unless` cuando el PSI de imagen pasa `PSI_ALERTA`). ModeloEmpeoro es «las imágenes se ven igual y el modelo duda más» (z de los dudosos ≥ 3 contra la referencia de campo). Sin etiquetas en la bodega, dudar más es lo único que se ve; que se equivoca más solo lo dice una persona mirando fotos (la estación 7).
- **Una causa, una alerta.** Con la red caída no llega nada: las alertas de modelo y equipo se apagarían o dirían cosas viejas. Dos capas: la compuerta en PromQL (`unless on(banda) (time() − max by(banda)(dojo_ultimo_contacto_timestamp_seconds) > 180)`), que promtool sí prueba, y la inhibición de Alertmanager (Silencio calla a familia modelo y equipo de LA MISMA banda), que promtool no evalúa: la prueba `mac/probar-vigila.sh` en vivo. Y Watchdog siempre prendida: si deja de llegar al buzón, lo que se cayó es la vigilancia.
- **`query_offset`.** Las reglas de equipo y de modelo evalúan 2 min atrás: lo que llega con un minuto de atraso normal ya está ahí. `for:` evita alertas de un solo punto.
- **Los silencios se explican después.** En vivo solo se sabe «no llega nada» (Silencio). Cuando vuelve, `huecos.py` mira las horas de origen: hubo registros DENTRO del silencio que llegaron tarde → red (nada se perdió); no hay nada y cambió el `boot_id` → luz (lo de ese rato no existe); mismo `boot_id` y otro arranque del vigía → proceso; solo los eventos callados y las métricas a tiempo con 0 productos → la banda parada (ventana).
- **Por probar en la Jetson** (no se corrió para escribir el kit): los nombres y valores de las zonas térmicas, `devfreq` de la GPU y `nvpmodel` en su JetPack, cuánto CPU cuesta medir 1 de cada 5 cuadros con numpy 1.13 en el Cortex-A57, lo que escribe la microSD de verdad, el reloj después de un corte de luz sin NTP, la red de la bodega y lo que hace su cámara con otra luz.

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la Jetson de la persona pueden diferir, dilo.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la Jetson no lo puedes correr tú** (salvo por `ssh jetson-dojo '…'` cuando la persona ya lo dejó listo y te lo pide). Dale el comando exacto, di en qué máquina va y cuánto tarda, y espera a que te pegue la salida. Lo de `mac/` sí lo puedes correr si la persona te lo pide (pide Docker Desktop prendido).
- **Lo que no se toca de la Jetson:** nada de `apt`, ni de cambiar systemd, `/etc/docker/daemon.json`, `timedatectl` o `nvpmodel` (el vigía solo mira); nunca `docker stop banda`; nunca borres `dojo-modelos`, `dojo-motores` ni `dojo-datos`. `sin-red.sh` es lo único que toca la red, y se quita solo.
- **Python 3.6 en la Jetson y en la imagen.** Lo de `imagen/vigila/` y `mac/raiz_falsa.py`, `receptor_vigila.py`, `buzon.py`, `pruebas_py36.py` no usa `capture_output=`, `text=`, `dataclasses`, `from __future__ import annotations`, `:=`, `f"{x=}"`, `list[str]` en anotaciones ni `fromisoformat`.
- **La vigilancia solo escucha en 127.0.0.1** (Prometheus 9982, Alertmanager 9983, Grafana 9984, puente 9985, buzón 9986). La contraseña de admin de Grafana es de práctica; no la abras a la red.
- Antes de correr algo que cambia archivos, dilo: los `pipeline/*.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, los scripts de `mac/` (escriben en `entrada/` o en `~/dojo-b8/`), `vigilancia.sh recargar`. Lo que solo lee se puede correr directo: `verificar.py`, `grep`, `sed -n`, `cat`, `docker ps`, `curl -s http://127.0.0.1:9982/api/v1/query?query=…`.
- Enséñale a mirar, en este orden: `python3 verificar.py <check>`, `drift.md` o `huecos.md`, Grafana y las alertas (`bash mac/vigilancia.sh estado`, `python3 mac/buzon.py leer 20`), la captura (`grep -n "^### " entrada/estado.txt`) y por último la Jetson (`bash ~/dojo/vigila/estado.sh`).
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-14 10:42 · Construir con ayuda · paso 5 (drift)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su Mac, de su Jetson o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "borde-vigila",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-14T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-14T10:42:30-06:00", "ronda": "guiado", "paso": "drift", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-14T10:41:02-06:00", "pasan": ["mundo", "scripts", "vigila"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
