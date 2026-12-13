# Dojo · IA en el borde · Estación 8: Vigilar lo que no ves

Un mini-proyecto para practicar la octava estación de «IA en el borde»: la Jetson de la banda está en una bodega, sin pantalla, con una red que se cae y una luz que cambia; nadie la ve. Esta estación hace que **tu Mac sepa lo que pasa allá sin preguntarle**: un **vigía** dentro del contenedor de la banda mide cada 10 s el equipo (temperatura, memoria, GPU, modo de energía) y lo que ve la cámara (brillo y nitidez de cada cuadro, con el mismo código que la referencia), guarda **un registro por minuto** en el buffer de la estación 6 (no uno por muestra: la microSD), y el **enviador** lo manda **después** de los eventos. En tu Mac, el **puente** reconstruye la **hora de origen** de cada registro (el reloj de la Jetson no es confiable) y lo escribe en **Prometheus por remote write**, con su hora, aunque llegue 2 horas tarde (`out_of_order_time_window`); calcula el **drift** contra la referencia de campo (PSI de las imágenes, z de los dudosos); y las **alertas** distinguen «se cayó la red» de «cambió la luz» de «el modelo empeoró», sin gritar cinco veces por un solo problema.

En la Mac escribes cinco cosas y unas reglas: la hora (`pipeline/hora.py`: `desfase_por_arranque()`, `hora_real()`, `desfase_reloj()`), el presupuesto de escritura (`pipeline/registro.py`: `presupuesto()`), la referencia (`pipeline/referencia.py`: `medir_foto()`, `referencia_campo()`), el drift (`pipeline/drift.py`: `psi()`, `z_dudosos()`, `evaluar()`), los silencios (`pipeline/huecos.py`: `silencios()`, `causa()`) y las alertas (`pipeline/reglas.yml` con sus pruebas `pipeline/pruebas.yml`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/vigila/

## Dónde corre

- **En tu Mac:** el pipeline, `verificar.py` y `romper.py` (Python 3.10 o más nuevo, sin paquetes), la imagen (`mac/construir.sh`: la de la estación 7 más una capa con `imagen/vigila/`), el receptor (`mac/receptor.sh`: el de la estación 6 más la tabla de métricas), el puente (`mac/puente.py`), el buzón de alertas (`mac/buzon.py`) y la vigilancia en Docker (`mac/vigilancia.sh`: Prometheus 3.16.0, Alertmanager 0.35.1 y Grafana 13.4.0, en `127.0.0.1`). Las pruebas: `mac/probar-py36.sh` (≈ 1 min: el vigía, la tabla y el enviador con Python 3.6.9) y `mac/probar-vigila.sh` (≈ 12 min: la banda, el enviador, el receptor, el puente, la vigilancia y 5 escenarios, en contenedores de la Mac con un `/sys` falso y engines falsos). Lo que sale de la Mac es **REAL**.
- **En la Jetson (JetPack 4.6.1: Python 3.6.9, Docker 20.10):** los scripts de `jetson/`, en `~/dojo/vigila/`: `preparar.sh` (solo revisa), `jalar.sh`, `servicio.sh` (la banda de la estación 7 con la imagen nueva), `vigia-una-vez.sh`, `estado.sh`, `sin-red.sh` (corta la red hacia tu Mac unos minutos, con regreso automático) y `cambiar-luz.sh` (marca cuándo cambiaste la luz a mano).
- Mientras no traigas lo tuyo, las capturas de la Jetson en `entrada/` son **MUESTRAS** (la primera línea dice «MUESTRA del kit»), y la corrida de `mundo/muestras/corrida/` (lo que recibiría tu Mac en 4 h de banda con un corte de red, luz baja, un corte de luz y un modelo que duda más) también. Las de la Mac (`construir`, `mac-py36`, `mac-vigila`, `mac-reglas`) son REALES de la Mac donde se escribió el kit; las tuyas las reemplazan.

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts vigila capturas     # hora, registro, referencia, drift, huecos, reglas y listo esperan tu código
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Mac y tu Jetson, en orden

Hace falta la estación 7 hecha (la banda con sus ranuras corriendo en la Jetson, el receptor de la estación 6 en tu Mac, tu registro en el puerto 5005). Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página.

```bash
cp ~/dojo-b7/borde-ota/decision.json entrada/estacion7/               # Mac: la imagen de la estación 7
bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh      # Mac: segundos (una capa nueva)
bash mac/probar-py36.sh && bash mac/probar-vigila.sh                    # Mac: ≈ 13 min
bash mac/receptor.sh arrancar                                           # Mac: en lugar del de la estación 6
bash mac/vigilancia.sh arrancar                                         # Mac: Prometheus, Alertmanager, Grafana, puente y buzón
bash mac/llevar.sh
ssh jetson-dojo 'bash ~/dojo/vigila/preparar.sh'
ssh jetson-dojo 'bash ~/dojo/vigila/jalar.sh <ip-de-tu-mac>:5005/dojo/banda-vigila:<huella>'
ssh jetson-dojo 'bash ~/dojo/vigila/servicio.sh instalar && bash ~/dojo/vigila/vigia-una-vez.sh'
python3 pipeline/hora.py && python3 pipeline/registro.py                # Mac: con lo que va llegando
python3 pipeline/referencia.py                                          # después de REF_CAMPO_H = 2 h de banda
ssh -t jetson-dojo 'sudo -v && bash ~/dojo/vigila/sin-red.sh 20'      # 20 min sin red: Silencio, y nada se pierde (-t: sudo)
ssh -t jetson-dojo 'bash ~/dojo/vigila/cambiar-luz.sh'                  # tú bajas la luz: ImagenesCambiaron
python3 pipeline/drift.py && python3 pipeline/huecos.py
bash mac/vigilancia.sh probar-reglas && bash mac/vigilancia.sh recargar
ssh jetson-dojo 'bash ~/dojo/vigila/estado.sh'
bash mac/traer.sh && python3 pipeline/vigila.py && python3 verificar.py
```

Tablero: http://127.0.0.1:9984 (Grafana, «Banda vigilada»). Alertas: http://127.0.0.1:9983. Lo que llegó al buzón: `python3 mac/buzon.py leer 20`.

## Qué hay aquí

| | |
|---|---|
| `imagen/` | `Dockerfile` (FROM la imagen de la estación 7, una sola COPY), `.dockerignore` y `vigila/`: `vigia.py` (mide y guarda un registro por ventana), `gancho.py` (mide cada IMAGEN_CADA cuadros dentro de la banda, sin frenarla), `medidas.py` (brillo y nitidez: el MISMO archivo que usa tu referencia), `metricas.py` (el registro `metricas v1` y su tabla en `buffer.db`), `enviador_vigila.py` (eventos primero, métricas después), `servicio_vigila.py`, `vigia_banda.py` y `falso_imagen.py` (imágenes falsas para la Mac). Todo Python 3.6. |
| `mac/` | `contexto.sh`, `construir.sh`, `subir.sh`, `llevar.sh`, `traer.sh`, `receptor.sh` + `receptor_vigila.py`, `puente.py` (remote write), `buzon.py`, `vigilancia.sh` + `vigilancia/` (compose, `prometheus.yml`, `alertmanager.yml`, Grafana), `raiz_falsa.py` (un `/sys` falso), `reproducir.py` (la corrida de muestra como si llegara ahora), `probar-py36.sh` + `pruebas_py36.py`, `probar-vigila.sh`. |
| `jetson/` | `comun.sh`, `preparar.sh`, `jalar.sh`, `servicio.sh`, `vigia-una-vez.sh`, `estado.sh`, `sin-red.sh`, `cambiar-luz.sh`. Usan los de la estación 7 en `~/dojo/ota/` sin tocarlos. |
| `entrada/` | Las capturas: 4 de tu Mac, 7 de la Jetson; `estacion7/decision.json`. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, `referencia-a4.json` (brillo, nitidez y confianza de las fotos de la estación 4), las muestras, `de-otras/` (lo que se usa de las estaciones 3, 5, 6 y 7, copiado byte por byte con su sha256), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` y `[por medir]` los confirma la primera corrida real. |
| `pipeline/hora.py`, `registro.py`, `referencia.py`, `drift.py`, `huecos.py`, `reglas.yml`, `pruebas.yml` | Los escribes tú. `pipeline/vigila.py` viene hecho (junta todo en `decision.json`). |
| `verificar.py` / `romper.py` | Los 11 checks de la estación y las 8 fallas. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Lo que recibe tu Mac, el estado del puente y el buzón viven fuera del kit, en `~/dojo-b6/recibido/` y `~/dojo-b8/`; los datos de Prometheus y Grafana, en sus volúmenes de Docker. Nada de eso va al zip ni al repo.

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-13)

En la Mac, de verdad: macOS 26 en un M4, Docker Desktop 29.2.0, la imagen `dojo/banda-vigila` (sobre `dojo/banda-ota`: Ubuntu 18.04 de `l4t-base:r32.7.1`, Python 3.6.9, numpy 1.13.3, sqlite 3.22.0), `python:3.6-slim`, Prometheus 3.16.0, Alertmanager 0.35.1, Grafana 13.4.0. La banda, el vigía, el enviador, el receptor, el puente y las alertas corrieron juntos con un `/sys` falso y engines falsos (5 escenarios). **El `/sys` de verdad de la Jetson (zonas, GPU, nvpmodel), lo que cuesta medir las imágenes en su CPU, lo que escribe la microSD, el reloj sin NTP después de un corte de luz, la red de la bodega y tu cámara con otra luz no se corrieron para escribir este kit: están por probar en la Jetson** (sus capturas son MUESTRAS).

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas MUESTRA y la corrida de muestra las escribió el kit. Las fotos son del Grocery Store Dataset (Klasson, Zhang y Kjellström, WACV 2019), las mismas de la estación 4. JetPack y l4t-base son de NVIDIA; Prometheus y Alertmanager, de la CNCF; Grafana, de Grafana Labs; Docker y Python, de sus autores.
