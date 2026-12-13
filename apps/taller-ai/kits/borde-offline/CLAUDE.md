# Dojo de entrenamiento ML engineer's · IA en el borde · Estación 6: Sin internet

Este es un mini-proyecto de práctica. Un súper en línea arma sus pedidos en una bodega sin internet confiable; sobre la banda de empaque, una cámara revisa cada producto y una Jetson Nano de 4 GB (JetPack 4.6.1) decide ahí mismo. La estación 5 empacó la banda en una imagen de Docker. Esta estación hace que **nada se pierda** cuando falta algo:

- **¿Qué viaja?** Un **evento** por producto (un JSON de ≈ 320 B: veredicto, confianza, modelo, hora) y la foto de los dudosos; nunca el video (a 4 Mb/s serían 43.2 GB al día; los eventos, ≈ 18 MB).
- **¿Se va la red?** La banda guarda cada evento en un **buffer** SQLite en la microSD (un commit por evento) y un segundo contenedor, el **enviador**, los manda a la Mac cuando hay red, con espera creciente y *jitter*. La Mac guarda cada `id` una vez (`INSERT OR IGNORE`): la entrega es «al menos una vez» y el id la vuelve «efectivamente una vez».
- **¿Se va la luz?** `--restart unless-stopped` + `docker.service` arrancan los dos contenedores con la Jetson; `synchronous=FULL` hace que un corte se lleve a lo más el evento en curso; `integrity_check` lo confirma.
- **¿Se llena la microSD?** Primero se pausan las fotos, luego se hace lugar (fotos enviadas, la reserva de 1 MB, lo enviado más viejo en lotes de 200) y solo si nada alcanza se pierde un evento, con un **hueco** en `seq` que la Mac ve. La banda nunca se cae.

En la Mac se escriben cuatro cosas: `pipeline/offline.py` (`cuentas()`: los bytes y los días; y la `decision.json` de las estaciones 7 y 8), `pipeline/entrega.py` (`entrega()`: el corte de red), `pipeline/cortes.py` (`cortes()`: el corte de luz) y `pipeline/disco.py` (`disco()`: el disco lleno).

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Lo que corrió en la Mac es **REAL**: `construir.txt` y las `mac-*.txt` salieron de `mac/probar-py36.sh` (la imagen de la estación con Python 3.6.9 y SQLite 3.22.0 —los de la Jetson— y la fuente sintética; el receptor en `python:3.6-slim`; la red de Docker; un tmpfs como disco). Las capturas de la Jetson (`preparar`, `jalar`, `servicio`, `sin-red`, `antes/despues-del-corte`, `disco-lleno`) son **MUESTRAS**: la forma exacta que dejan los scripts, números plausibles, nunca medidos; su primera línea dice «MUESTRA del kit» y lo que sale de ellas dice `"muestra": true`. Ojo: `mac-corte.txt` es `docker kill` + `docker start`, **no** un corte de luz (el caché de la VM sobrevive). Siempre que muestres un número, di si viene de su Mac, de su Jetson o de una muestra.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `imagen/offline/evento.py` | El evento: sus campos, `hacer_id()` = `<banda>-<arranque8>-<seq>`, `validar()` (lo usa el receptor). | No. |
| `imagen/offline/buffer.py` | SQLite: WAL, `synchronous` de `caso.env`, `max_page_count` en cada `abrir()`, `guardar()` (el id nace aquí, con el seq de banda.py), las fotos con escritura atómica (temporal → fsync → rename → fsync de la carpeta), la reserva, `hacer_lugar()`, `purgar()`, `confirmar()`, `contar()`, `revisar()`. | No. |
| `imagen/offline/banda.py` | La banda: cámara (con el engine de la estación 5) o fuente sintética; un evento por producto; `seq` 1, 2, 3… por arranque; la muestra de fotos dudosas; avisos «!» solo cuando algo cambia. | No. |
| `imagen/offline/enviador.py` | Lotes de 50, confirma solo lo que la Mac dijo, `HTTPError` (401/403 → «### alto»; 413 → mitades) antes que `URLError`/`socket.timeout`, espera 1, 2, 4… 60 s con *jitter*, purga lo enviado viejo. | No. |
| `imagen/offline/servicio.py` | El ENTRYPOINT: `banda` (espera el socket de la cámara, `arranque.py --solo-engine` de la estación 5, y banda.py), `enviador`, `sano` (HEALTHCHECK), `revisar`, `linea`, `resumen`, `info`. | No. |
| `imagen/Dockerfile` | FROM la imagen de la estación 5, una COPY (una capa), HEALTHCHECK sin `--start-interval` (Docker 20.10). | Solo si un arreglo lo pide. |
| `mac/receptor.py` + `receptor.sh` | El receptor en tu Mac (stdlib, Python 3.6+): token Bearer (comparado como bytes con `compare_digest`), solo redes RFC 1918 o `--red`, 403 → 401 → 413 → 400, `INSERT OR IGNORE`, fotos con sha256, `/resumen` con los huecos. | No. |
| `mac/token.sh` | Crea el token (600, nunca se imprime) y lo lleva a la Jetson. | No. |
| `mac/probar-py36.sh` + `pruebas_py36.py` | Todas las pruebas con Docker en la Mac (≈ 10 min). | No. |
| `mac/contexto.sh`, `construir.sh`, `subir.sh`, `llevar.sh`, `traer.sh`, `resumen.sh` | La imagen, tu registro, la ida y la vuelta. | No. |
| `jetson/*.sh` | `preparar` (solo revisa), `jalar`, `servicio` (instalar/estado/logs/quitar), `estado`, `sin-red` (se suelta solo: el SSH se congela), `despues-del-corte` (`--antes` y después), `disco-lleno` (un disco de prueba de 64 MB). | **No.** Corren en la Jetson. |
| `entrada/` | Las capturas (REALES de la Mac, MUESTRAS de la Jetson), `mac-resumen.json` y `estacion5/decision.json`. | Solo los scripts y la copia de la decisión. |
| `mundo/` | `comun.py`, las muestras (laboratorio, 3 variantes, `esperado.json`), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Los números del caso, con su fuente. | Solo si un arreglo lo pide. |
| `pipeline/*.py` | Lo que escribe la persona. El contrato va arriba de cada función; la «plomería (dada)» ya viene escrita. | **Sí** (pasos 3 a 7). |
| `cuentas.json`, `entrega.*`, `cortes.*`, `disco.*`, `offline.md`, `decision.json` | Lo que escriben los scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 10 checks de «listo». | No. |
| `romper.py` | Mete fallas en el código de la imagen, en los scripts, en el receptor, en `caso.env` o en `entrada/`. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `secretos/` | El token. | **Nunca** lo leas en voz alta, lo copies a otro lado ni lo pongas en una variable de entorno. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Lo que hay que entender (y decir con cuidado)

- **Store-and-forward.** Guardar primero (en la Jetson, durable) y mandar después. Analogía: el buzón de la oficina de correos; la carta queda en el buzón aunque el cartero no pase hoy.
- **Al menos una vez + id idempotente.** El enviador puede mandar un evento dos veces (murió entre el 200 de la Mac y marcar «enviado»: REAL en `mac-kill.txt`). Por eso el id nace al guardar y la Mac lo ignora si ya lo tiene. Sin id estable, cada reenvío sería un producto nuevo para las estaciones 7 y 8.
- **`seq` y los huecos.** `seq` es un contador de `banda.py` por arranque (1, 2, 3…), asignado antes de guardar: un evento que no cupo deja un hueco que la Mac ve. No es AUTOINCREMENT (no garantiza seguidos y escribe más). Lo que no se ve: el último evento antes de un corte de luz (el arranque siguiente tiene otro id).
- **WAL y `synchronous`.** WAL deja que la banda escriba mientras el enviador lee. FULL: cada commit hace fsync del WAL (un corte se lleva a lo más el evento en curso). NORMAL: no corrompe, pero un corte puede perder los últimos commits. OFF: puede corromper. El costo de FULL es escribir más: ≈ 18.8 KB a la microSD por evento de 320 B (REAL en la Mac, SQLite 3.22; en la Jetson **por medir**: `### escrituras` de `sin-red.txt`).
- **Un commit por evento** (decisión de la estación, sin el dueño). Con lotes de N, un corte pierde hasta N eventos; si el ritmo sube mucho, se cambia.
- **Escritura atómica.** Temporal en la misma carpeta → `fsync` → `os.replace` → `fsync` de la carpeta. El nombre bueno solo aparece cuando el contenido ya está en la tarjeta.
- **El disco lleno.** Con el disco lleno, borrar en SQLite también escribe (el WAL crece para anotar el borrado): por eso la reserva de 1 MB, que se suelta al primer «no cabe», y la purga en lotes de 200. `max_page_count` no se guarda en el archivo: se pone en cada `abrir()`.
- **`--restart unless-stopped`.** Docker arranca el contenedor cuando arranca dockerd (con la Jetson) y si el proceso sale ≠ 0. `docker kill` lo marca «parado a mano» y no vuelve (REAL en `mac-kill.txt`); las pruebas usan `docker exec … kill -9`. `RestartCount` vuelve a 0 cuando arranca dockerd: después de un corte, 0 es normal. Un fallo al **crear** el contenedor durante el boot no se reintenta: por eso todo «no está listo» (el socket de la cámara, el engine) es una salida ≠ 0 dentro de `servicio.py`.
- **El socket de la cámara.** Se monta la carpeta (`-v /tmp:/tmp`), no el archivo: si Docker arranca la banda antes que `nvargus-daemon`, montar el archivo haría que Docker creara un DIRECTORIO con ese nombre. `servicio.py` espera el socket hasta 60 s y si no, sale con 8.
- **El reloj.** La Nano no trae pila en el RTC y la bodega no tiene NTP: después de un corte la hora puede ser la de la última sincronización (días atrás). Los tiempos de la estación se miden con relojes monotónicos (`/proc/uptime`, la vida del proceso); el evento lleva `hora_mono` y `arranque`.
- **El token y la red.** HTTP en claro con un token Bearer en la red local (decisión de la estación, sin el dueño): alguien en la misma Wi-Fi puede leer el token y meter fotos falsas al reentrenamiento de la estación 7. Firmar el cuerpo con HMAC y TLS son «lo que cambia». El token va como archivo de solo lectura (`--mount …,readonly`), nunca en una variable de entorno (sale en `docker inspect`).
- **Por probar en la Jetson** (no se corrió para escribir el kit): la cámara y el engine dentro del servicio, un corte de luz de verdad (microSD, ext4, systemd, el socket de la cámara a tiempo), lo que escribe la microSD por evento, el disco lleno en ext4 y el reloj después del corte.

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la Jetson de la persona pueden diferir, dilo.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la Jetson no lo puedes correr tú** (salvo por `ssh jetson-dojo '…'` cuando la persona ya lo dejó listo y te lo pide). **El corte de luz lo hace la persona con el cable**: tú nunca apagas ni reinicias la Jetson. Dale el comando exacto, di en qué máquina va y cuánto tarda, y espera a que te pegue la salida. Lo de `mac/` sí lo puedes correr si la persona te lo pide (pide Docker Desktop prendido).
- **Lo que no se toca de la Jetson:** nada de `apt`, ni de cambiar systemd, NetworkManager o `/etc/docker/daemon.json` en esta estación. `disco-lleno.sh` usa un archivo de 64 MB montado en `/mnt/dojo-lleno`, nunca la microSD de verdad.
- **El token:** nunca lo imprimas, nunca lo pegues en el chat, nunca lo pongas en `-e`. Si la persona lo pega, dile que lo rote (`bash mac/token.sh --nuevo` y `--llevar`).
- **Python 3.6 en la Jetson y en la imagen.** Lo de `imagen/offline/` y `mac/receptor.py` no usa `capture_output=`, `text=`, `dataclasses`, `from __future__ import annotations`, `:=`, `f"{x=}"`, `ThreadingHTTPServer` ni `fromisoformat`. Y SQLite 3.22: nada de UPSERT (`ON CONFLICT … DO`).
- Antes de correr algo que cambia archivos, dilo: los cuatro `pipeline/*.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, los scripts de `mac/` (escriben en `entrada/`; `probar-py36.sh` arranca y borra contenedores `dojo-b6-*`). Lo que solo lee se puede correr directo: `verificar.py`, `grep`, `sed -n`, `cat`, `docker ps`, `bash mac/resumen.sh`.
- Enséñale a mirar, en este orden: `python3 verificar.py <check>`, `entrega.md`, `cortes.md`, `disco.md` u `offline.md`, la captura (`grep -n "^### " entrada/sin-red.txt`, `sed -n '/^### linea/,/^### tiempos/p' entrada/sin-red.txt`, `sed -n '/^### contenedores/,/^### buffer/p' entrada/despues-del-corte.txt`), `bash mac/resumen.sh` (lo que la Mac recibió) y por último la Jetson (`bash ~/dojo/offline/estado.sh`).
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-14 10:42 · Construir con ayuda · paso 4 (entrega)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su Mac, de su Jetson o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "borde-offline",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-14T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-14T10:42:30-06:00", "ronda": "guiado", "paso": "entrega", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-14T10:41:02-06:00", "pasan": ["mundo", "scripts", "receptor", "py36"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
