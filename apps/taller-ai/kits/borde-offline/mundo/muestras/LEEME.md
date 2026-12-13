# Las muestras del kit

Todo lo de esta carpeta lo dejó `hacer_muestras.py` de la solución. Hay dos clases de archivos, y cada uno lo dice:

- **REALES, de la Mac** donde se escribió el kit (2026-12-13: macOS 26 en un M4, Docker Desktop 29.2.0). Las corrió `mac/probar-py36.sh` (desde `probar-jetson.sh` de la solución) con estos mismos scripts: la banda y el enviador en la imagen de la estación (Python 3.6.9, SQLite 3.22.0) con la fuente sintética, el receptor en `python:3.6-slim`, la red de Docker en lugar de la de tu casa. Solo dos cosas se cambiaron al copiarlas: la carpeta temporal de esa prueba se escribe `~/dojo-b6` y el nombre de esa Mac, en la primera línea, `tu-mac`.
- **MUESTRAS de la Jetson**: la primera línea dice «MUESTRA del kit». **No son de ninguna Jetson: ninguna cámara, ningún corte de luz de verdad ni ninguna microSD corrió para escribirlas.** Su forma es la que dejan los scripts de `jetson/` (corridos en la Mac por `probar-py36.sh`); sus números son plausibles, nunca medidos.

| Archivo | Clase | De dónde |
|---|---|---|
| `construir.txt` | REAL | `mac/construir.sh` (1 capa nueva sobre las 22 de la estación 5) |
| `mac-py36.txt` | REAL | `mac/pruebas_py36.py` en `dojo-camara-py36:jp46`: las versiones de cada lado, UPSERT que no existe en 3.22, guardar y reabrir, 2000 commits (los bytes que de verdad se escriben), el disco lleno en un tmpfs de 8 MB y el envío con duplicados |
| `mac-arranque.txt` | REAL | `servicio.py banda` sin el socket de la cámara (código 8) y con uno falso (`arranque.py` de la estación 5: sin GPU, código 3) |
| `mac-servicio.txt`, `mac-red.txt`, `mac-corte.txt`, `mac-disco.txt` | REAL | `jetson/servicio.sh instalar`, `sin-red.sh 60` (con `docker network disconnect`), `despues-del-corte.sh` (después de `docker kill` + `docker start`: **no** es un corte de luz) y `disco-lleno.sh` (en un volumen tmpfs de 16 MB) |
| `mac-kill.txt` | REAL | el enviador muere entre «la Mac guardó» y «marqué enviado» → duplicados ignorados; `kill -9` de banda.py → Docker la reinicia; `docker kill` → no; 5 `docker kill` a media escritura con `integrity_check` |
| `mac-seguridad.txt` | REAL | 401, 403 desde otra red, 413, 400, el token de solo lectura que no sale en `docker inspect` |
| `mac-resumen.json` | REAL | el `/resumen` del receptor al final |
| `preparar.txt`, `jalar.txt` | MUESTRA | la forma de `jetson/preparar.sh` y `jalar.sh`; Docker 20.10.7, la microSD de 64 GB, el reloj sin sincronizar **[supuesto]** |
| `servicio.txt` | MUESTRA | el `docker run` de la banda sale del `decision.json` de la estación 5 (con `-v /tmp:/tmp`); arriba y sana en ≈ 31 s (el HEALTHCHECK corre cada 30 s) |
| `sin-red.txt` | MUESTRA | 300 s sin red a un producto cada 1.5 s; el enviador espera lo que le quedaba (hasta 60 s con *jitter*) y vacía en 41.7 s **[supuesto]**; `### escrituras`: 14 208 B por evento **[supuesto: ≈ 1.4× los 9.9 KB de WAL que midió la revisión de hechos con SQLite 3.22]** |
| `antes-del-corte.txt`, `despues-del-corte.txt` | MUESTRA | la banda arriba a los 74.6 s del boot (≈ 45 de JetPack + ≈ 30 de NetworkManager-wait-online, por verificar), ext4 recuperó su journal, el reloj volvió al 10 de diciembre (la última sincronización: sin NTP ni pila) **[supuesto]** |
| `disco-lleno.txt` | MUESTRA | 64 MB ext4 `-m 0`; se llena en ≈ 145 s con todas las fotos; la forma de los avisos es la REAL de `mac-disco.txt` |
| `estacion5/decision.json` | MUESTRA | la que da la solución de la estación 5 con sus muestras (`"muestra": true`) |

`variantes/` (salen mal a propósito; las usan `verificar.py` y `romper.py`):

- `sin-red-huecos.txt`: la Mac no recibió los seq 1702–1704 (3 perdidos).
- `despues-del-corte-no-volvio.txt`: la banda sin `--restart` (estado exited después del corte).
- `disco-lleno-se-cayo.txt`: `guardar()` truena con el disco lleno (Traceback, la banda exited).

`esperado.json`: lo que dan las muestras con la solución (`verificar.py` lo compara con lo que da tu código).
