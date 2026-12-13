# Dojo · IA en el borde · Estación 7: Actualizar en campo

Un mini-proyecto para practicar la séptima estación de «IA en el borde»: el modelo de la banda se equivoca con productos que no vio al entrenar (otra luz, empaques nuevos). Las fotos dudosas que la estación 6 trajo a tu Mac se **etiquetan a mano** (nunca con lo que dijo el modelo), se separan sin fuga (campo-train / campo-test por el hash del id), se **reentrena** en la laptop mezclando las fotos de la estación 4 (para no olvidar lo viejo) y, si el modelo nuevo pasa el **gate** (no cae en la prueba vieja, mejora en campo-test), se arma un **paquete** con el sha256 de cada archivo. En la Jetson, el paquete entra en la **ranura** que no corre (A/B), se construye su engine en una **ventana** con la banda parada (no cabe en memoria con la banda corriendo), corre en **sombra** junto al modelo de siempre (los dos ven los mismos cuadros; solo el de siempre decide), y solo si la sombra pasa el criterio se **promueve**. Después, una **vigilancia** de 400 productos: si algo sale mal, la banda **regresa sola** a la ranura anterior (también si el modelo nuevo no arranca tres veces seguidas).

En la Mac escribes cuatro cosas: el lazo (`pipeline/lazo.py`: `separar()` y `contar()`), el gate y el manifiesto del paquete (`pipeline/paquete.py`), el criterio de la sombra y de la vigilancia (`pipeline/criterio.py`: `evaluar_sombra()` y `evaluar_vigilancia()`, el mismo archivo corre dentro de la imagen) y lo que se lleva la estación 8 (`pipeline/ota.py`: `ventana()` e `historial()`). Lo construyes con Claude, lo rehaces tú solo, lo rompes con ayuda y lo rompes solo.

La guía completa (conceptos, paso a paso, fallas y los prompts de cada ronda) está en el Dojo: https://dojo.trueml.app/borde/ota/

## Dónde corre

- **En tu Mac:** el lazo (`mac/juntar.py`, `mac/etiquetar.py`, `pipeline/lazo.py`), el paquete (`pipeline/paquete.py`, con el `.venv` de la estación 4 de «Tu GPU en casa»), la imagen (`mac/construir.sh`: la de la estación 6 más una capa con `imagen/ota/`) y **todas las pruebas de las ranuras y del rollback** (`mac/probar-ranuras.sh` sin Docker; `mac/probar-py36.sh` y `mac/probar-rollback.sh` con Python 3.6.9 en Docker y engines falsos). Lo que sale de la Mac es **REAL**. Python 3.10 o más nuevo, sin paquetes, para `pipeline/lazo.py`, `criterio.py`, `ota.py`, `verificar.py` y `romper.py`.
- **En la laptop (la de la estación 4, con su GPU):** `laptop/reentrenar.py` en el contenedor de PyTorch de la estación 4 (`mac/reentrenar-laptop.sh` lo lleva, lo corre por SSH y trae el resultado). Sin laptop, la Mac lo ensaya corto en MPS (`--subconjunto 8 --epocas 1`).
- **En la Jetson (JetPack 4.6.1: Python 3.6.9, TensorRT 8.2.1, Docker 20.10):** los scripts de `jetson/`, en `~/dojo/ota/`: `preparar.sh` (solo revisa), `jalar.sh`, `servicio.sh instalar`, `ota.sh` (estado, adoptar, instalar, sombra, evaluar, promover, regresar, historial, reparar), `construir.sh` (la ventana), `vigilar.sh` y `estado.sh`.
- Mientras no traigas lo tuyo, las capturas de la Jetson y la del reentreno de la laptop en `entrada/` son **MUESTRAS** (la primera línea dice «MUESTRA del kit»). Las de la Mac (`construir`, `mac-ranuras`, `mac-rollback`, `mac-py36`, `mac-reentreno`) son REALES de la Mac donde se escribió el kit; las tuyas las reemplazan.

## Arranque (en la Mac)

```bash
python3 verificar.py mundo scripts ranuras rollback mac capturas     # lazo, paquete, criterio y listo esperan tu código
```

Después abre Claude Code en esta carpeta y pega el prompt de la ronda en la que vas.

## Con tu Mac, tu laptop y tu Jetson, en orden

Hace falta la estación 6 hecha (la banda y el enviador corriendo en la Jetson, `recibido/` con las fotos dudosas en tu Mac, tu registro en el puerto 5005) y la estación 4 de «Tu GPU en casa» en la laptop (y su `.venv` en la Mac para el paquete). Los comandos exactos, con lo que tarda cada uno, están en el Guiado de la página.

```bash
cp ~/dojo-b6/borde-offline/decision.json entrada/estacion6/        # Mac: la imagen de la estación 6
bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh   # Mac: segundos (una capa nueva)
bash mac/probar-ranuras.sh && bash mac/probar-py36.sh && bash mac/probar-rollback.sh   # Mac: ≈ 10 min en total
bash mac/llevar.sh
ssh jetson-dojo 'bash ~/dojo/ota/preparar.sh'
ssh jetson-dojo 'bash ~/dojo/ota/jalar.sh <ip-de-tu-mac>:5005/dojo/banda-ota:<huella>'
ssh jetson-dojo 'bash ~/dojo/ota/servicio.sh instalar && bash ~/dojo/ota/ota.sh adoptar'   # el modelo de siempre, en la ranura a
python3 mac/juntar.py && python3 mac/etiquetar.py --abrir           # Mac: las dudosas; la etiqueta la pones tú
python3 pipeline/lazo.py
bash mac/reentrenar-laptop.sh                                        # laptop por SSH: ≈ 5 min con GPU
~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno ~/dojo-b7/reentreno && bash mac/llevar.sh --paquete <version>
ssh jetson-dojo 'bash ~/dojo/ota/ota.sh instalar <version>'
ssh jetson-dojo 'bash ~/dojo/ota/construir.sh b'                    # la ventana: ≈ 8 min con la banda parada
ssh jetson-dojo 'bash ~/dojo/ota/ota.sh sombra iniciar b'           # y espera ≈ 25 min (1,000 pares)
ssh jetson-dojo 'bash ~/dojo/ota/ota.sh evaluar && bash ~/dojo/ota/ota.sh promover'
ssh jetson-dojo 'bash ~/dojo/ota/vigilar.sh'                         # ≈ 10 min (400 productos)
ssh jetson-dojo 'bash ~/dojo/ota/ota.sh historial'
bash mac/traer.sh && python3 pipeline/ota.py && python3 verificar.py
```

## Qué hay aquí

| | |
|---|---|
| `imagen/` | `Dockerfile` (FROM la imagen de la estación 6, una sola COPY), `.dockerignore` y `ota/`: `ranuras.py` (el orquestador: estado, instalar, construir, sombra, evaluar, promover, regresar, reparar), `sombra.py` (el segundo engine en el mismo proceso), `servicio_ota.py` (el supervisor: el contador de arranques, la ventana, la vigilancia) y `falso.py` (engines falsos para probar en la Mac). |
| `mac/` | `contexto.sh`, `construir.sh`, `subir.sh`, `llevar.sh`, `traer.sh`, `juntar.py`, `etiquetar.py`, `simular_campo.py` (un campo de ensayo con las fotos de la estación 4), `reentrenar-laptop.sh`, `probar-ranuras.sh`, `probar-py36.sh`, `probar-rollback.sh`. |
| `laptop/` | `reentrenar.py` (mezcla la estación 4 con campo-train, mide antes y después, exporta el ONNX) y `reentrenar.sh`. |
| `jetson/` | `comun.sh`, `preparar.sh`, `jalar.sh`, `servicio.sh`, `ota.sh`, `construir.sh`, `vigilar.sh`, `estado.sh`. |
| `entrada/` | Las capturas: 5 de tu Mac, 11 de la Jetson, 1 de la laptop; `criterio.json` (los umbrales de la sombra y la vigilancia) y `estacion6/decision.json`. `entrada/anteriores/`: lo viejo, nunca se borra. |
| `mundo/` | `comun.py`, las muestras (el laboratorio), `de-otras/` (lo que se usa de las estaciones 3, 5 y 6, copiado byte por byte con su sha256), `reiniciar.py` y el esqueleto. No se toca. |
| `caso.env` | Los números del caso, cada uno con su fuente; los `[supuesto]` y `[por medir]` los confirma la primera corrida real. |
| `pipeline/lazo.py`, `paquete.py`, `criterio.py`, `ota.py` | Los escribes tú. |
| `verificar.py` / `romper.py` | Los 10 checks de la estación y las 9 fallas. |
| `CLAUDE.md` | Las reglas para Claude Code en este proyecto. |
| `BITACORA.md`, `taller/progreso.json` | Tu registro. Impórtalo en «Tu tablero» del Dojo: https://dojo.trueml.app/tablero/ |

Las fotos del campo, el reentreno y los paquetes viven fuera del kit, en `~/dojo-b7/` (`campo/`, `reentreno/`, `paquete/`): nunca van al zip ni al repo.

Para empezar la ronda Construir solo desde el esqueleto: `python3 mundo/reiniciar.py`.

## Versiones con las que se escribió (2026-12-13)

En la Mac, de verdad: macOS 26 en un M4, Docker Desktop 29.2.0, la imagen `dojo/banda-ota` (Ubuntu 18.04 de `l4t-base:r32.7.1`: Python 3.6.9, numpy 1.13.3), `python:3.6-slim` (Python 3.6.15) y el `.venv` de la estación 4 (PyTorch 2.15, MPS) para el reentreno corto y el paquete. Las ranuras, el rollback (5 escenarios), el contador de arranques y la ventana corrieron con engines falsos (`DOJO_OTA_FALSO=1`). **La GPU, TensorRT construyendo el engine nuevo, dos engines en el mismo proceso, la memoria de la ventana, la sombra con la cámara, el reentreno con CUDA y la red de verdad no se corrieron para escribir este kit: están por probar en la Jetson y en la laptop** (sus capturas son MUESTRAS).

## Créditos

El laboratorio, su bodega, su Jetson y su laptop son ficticios; las capturas MUESTRA las escribió el kit. Las fotos son del Grocery Store Dataset (Klasson, Zhang y Kjellström, WACV 2019), las mismas de la estación 4. JetPack, TensorRT y l4t-base son de NVIDIA; Docker, PyTorch y Python, de sus autores.
