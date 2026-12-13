# Dojo · IA en el borde · Estación 6: Sin internet

Un mini-proyecto para practicar la sexta estación de «IA en el borde»: la bodega no tiene internet confiable, y la banda tiene que seguir decidiendo aunque se vaya la red, se vaya la luz o se llene la microSD. Cada producto que la banda decide se guarda como un **evento** (un JSON de ≈ 320 B, no el video) en un **buffer** SQLite en la Jetson, con un id que nace al guardar; un segundo contenedor, el **enviador**, los manda a tu Mac cuando hay red, y la Mac guarda cada id una sola vez. Las fotos de los productos dudosos viajan igual: son las que la estación 7 usará para reentrenar.

En la Mac escribes cuatro cosas: las cuentas de un día (`pipeline/offline.py`: bytes, días que aguanta el buffer, lo que se escribe a la microSD), el corte de red (`pipeline/entrega.py`), el corte de luz (`pipeline/cortes.py`) y el disco lleno (`pipeline/disco.py`); `offline.py` deja la `decision.json` de las estaciones 7 y 8. Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/offline/

## Dónde corre

- **En tu Mac (con Docker Desktop):** la imagen de esta estación (`mac/construir.sh`: la de la estación 5 más una capa con `imagen/offline/`), el **receptor** (`mac/receptor.py`, Python de la biblioteca estándar, escucha en la IP de tu Mac en tu red) y **todas las pruebas con Python 3.6.9 y SQLite 3.22.0 en Docker** (`mac/probar-py36.sh`: los mismos scripts de `jetson/`, la red cortada con `docker network disconnect`, `kill -9`, un disco lleno de 16 MB, 401/403/413). Lo que sale de la Mac es **REAL**. Python 3.10 o más nuevo, sin paquetes, para `pipeline/`, `verificar.py` y `romper.py`.
- **En la Jetson (JetPack 4.6.1: Ubuntu 18.04, Python 3.6.9, SQLite 3.22.0, Docker 20.10):** los scripts de `jetson/`, en `~/dojo/offline/`: `preparar.sh` (solo revisa), `jalar.sh`, `servicio.sh instalar` (banda y enviador con `--restart unless-stopped`), `estado.sh`, `sin-red.sh`, `despues-del-corte.sh` y `disco-lleno.sh`.
- Mientras no traigas lo tuyo, las capturas de la Jetson en `entrada/` son **MUESTRAS** (la primera línea dice «MUESTRA del kit»). Las de la Mac que trae el kit son REALES de la Mac donde se escribió; las tuyas las reemplazan.

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts receptor py36 mac capturas     # entrega, cortes, disco y listo esperan tu código
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Mac y tu Jetson, en orden

Hace falta la estación 5 (la imagen `dojo/banda:<huella>` en tu Mac y en la Jetson, el volumen `dojo-motores` con el engine, tu registro en el puerto 5005). Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página.

```bash
cp ~/dojo-b5/borde-contenedor/decision.json entrada/estacion5/     # Mac: la imagen y el docker run de la estación 5
bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh   # Mac: segundos (una capa nueva)
bash mac/probar-py36.sh                                              # Mac: ≈ 10 min, todo con Python 3.6 en Docker
bash mac/token.sh && bash mac/receptor.sh arrancar                   # Mac: el token (nunca se imprime) y el receptor
bash mac/token.sh --llevar && bash mac/llevar.sh
ssh jetson-dojo 'bash ~/dojo/offline/preparar.sh'
ssh jetson-dojo 'bash ~/dojo/offline/jalar.sh <ip-de-tu-mac>:5005/dojo/banda-offline:<huella>'
ssh jetson-dojo 'bash ~/dojo/offline/servicio.sh instalar'          # ≈ 1 min
ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/sin-red.sh'      # ≈ 7 min; el SSH se congela durante el corte
ssh jetson-dojo 'bash ~/dojo/offline/despues-del-corte.sh --antes'  # y desconecta la corriente de la Jetson 10 s
ssh jetson-dojo 'bash ~/dojo/offline/despues-del-corte.sh'          # cuando vuelva el SSH, sin arrancar nada a mano
ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/disco-lleno.sh'  # ≈ 5 min, en un disco de prueba de 64 MB
bash mac/traer.sh
python3 pipeline/entrega.py && python3 pipeline/cortes.py && python3 pipeline/disco.py && python3 pipeline/offline.py
python3 verificar.py
```

## Qué hay aquí

| | |
|---|---|
| `imagen/` | `Dockerfile` (FROM la imagen de la estación 5, una sola COPY), `.dockerignore` y `offline/`: `evento.py` (el evento y su id), `buffer.py` (SQLite: WAL, `synchronous=FULL`, la reserva, la purga), `banda.py` (la banda que guarda eventos; con la cámara o con la fuente sintética), `enviador.py` (manda, confirma, reintenta con espera creciente), `servicio.py` (el ENTRYPOINT) y `sintetica/` (una captura de la estación 3, byte por byte). |
| `mac/` | `contexto.sh`, `construir.sh`, `subir.sh`, `token.sh`, `receptor.py` + `receptor.sh`, `resumen.sh`, `llevar.sh`, `traer.sh`, `probar-py36.sh` + `pruebas_py36.py`. |
| `jetson/` | `comun.sh`, `preparar.sh`, `jalar.sh`, `servicio.sh`, `estado.sh`, `sin-red.sh`, `despues-del-corte.sh`, `disco-lleno.sh`. |
| `entrada/` | Las capturas: 9 de tu Mac (`construir` y las `mac-*` de `probar-py36.sh`) y `mac-resumen.json`; 7 de la Jetson (`preparar`, `jalar`, `servicio`, `sin-red`, `antes-del-corte`, `despues-del-corte`, `disco-lleno`); `estacion5/decision.json`. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, las muestras (el laboratorio, 3 variantes que salen mal a propósito y `esperado.json`), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` y `[por medir]` los confirma la primera corrida real. |
| `pipeline/offline.py`, `entrega.py`, `cortes.py`, `disco.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 7 fallas. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |
| `secretos/` | El token (lo crea `mac/token.sh`, permisos 600). Nunca va al zip, al repo, a la imagen ni a una variable de entorno. |

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-13)

En la Mac, de verdad: macOS 26 en un M4, Docker Desktop 29.2.0, la imagen `dojo/banda-offline` (Ubuntu 18.04 de `l4t-base:r32.7.1`: Python 3.6.9, SQLite 3.22.0), `dojo-camara-py36:jp46` (la imagen de pruebas de la estación 2: Python 3.6.9, SQLite 3.22.0) y `python:3.6-slim` (Python 3.6.15, SQLite 3.34.1) para el receptor. La red cortada, `kill -9`, `docker kill` a media escritura y el disco lleno corrieron con esas imágenes. **La cámara, la GPU, un corte de luz de verdad (con la microSD y ext4), lo que escribe la microSD, systemd y el reloj sin NTP no se corrieron para escribir este kit: están por probar en la Jetson** (las capturas de la Jetson son MUESTRAS).

## Créditos

El laboratorio, su bodega y su Jetson son ficticios; las capturas MUESTRA las escribió el kit. JetPack y l4t-base son de NVIDIA; Docker, SQLite y Python, de sus autores.
