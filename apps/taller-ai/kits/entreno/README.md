# Entreno · el gimnasio diario del Dojo

25–30 minutos al día, de lunes a viernes, para que el código de todos los días te salga sin buscarlo: `pathlib`,
la terminal, ffmpeg, numpy, pandas, SQL, pytest. No es un curso: cada día **inspeccionas** datos, **escribes** una
función o un comando, **predices** una salida antes de verla y anotas qué te costó. Las pruebas corren con 3
semillas, así que tu código tiene que servir con datos que no has visto.

Los datos son de **Alba**, el marketplace ficticio de Sensei: publicaciones, el log del modelo que sugiere la categoría
de cada foto y los videos cortos de producto que quien vende graba con su teléfono. Todo es sintético y se genera en
tu máquina con semilla; nada se baja de internet.

Esta versión del kit trae la **semana 0**: `uv`, `pathlib` y la terminal (`find`, `grep`, pipes, `xargs`, `jq`, `du`,
`head`/`tail`, `wc`), 10 ejercicios y el reto del sábado: escribir `ver`, tu herramienta para mirar cualquier archivo.

## Arranque en la Mac

```bash
brew install uv ffmpeg jq        # jq ya viene en macOS 15 o más nuevo; brew lo deja al día
cd entreno                       # esta carpeta
uv run entreno hoy               # la primera vez instala Python y los paquetes (≈ 1 min) y genera mundo/
```

## Arranque en Windows (dentro de WSL2)

En Windows, el kit corre **dentro de WSL2** (un Ubuntu dentro de tu Windows), no en PowerShell: así los comandos de
la terminal, las rutas y las salidas son los mismos que en la Mac.

1. **Instala WSL2 con Ubuntu** (una vez). En PowerShell **como administrador**:

   ```powershell
   wsl --install -d Ubuntu-24.04
   ```

   Reinicia si te lo pide, abre «Ubuntu» desde el menú Inicio y crea tu usuario de Linux. Si ya tienes WSL2 (por
   ejemplo, de la estación «Tu GPU en casa» del Dojo, https://dojo.trueml.app/gpu-casa/entorno/), sáltate este paso.

2. **Copia el kit a tu carpeta de Linux**, no a `C:\`. Desde Ubuntu, el disco de Windows se ve en `/mnt/c/…`, y ahí
   todo corre lento y con permisos raros. Si bajaste el kit en Windows:

   ```bash
   cp -r /mnt/c/Users/TU_USUARIO/Downloads/entreno ~/entreno
   cd ~/entreno
   ```

3. **Instala ffmpeg, jq y uv** con el script del kit (pide tu contraseña de Ubuntu para `apt`):

   ```bash
   bash instalar-wsl.sh
   source ~/.bashrc                 # para que la terminal encuentre uv
   uv run entreno hoy
   ```

Linux nativo (Ubuntu) funciona igual que WSL2: corre el mismo script.

## El día a día

```bash
uv run entreno hoy               # qué toca hoy
uv run entreno inspeccionar      # 3 min: mira los datos y contesta 2–3 preguntas exactas
uv run entreno datos 04          # te dice dónde quedaron los datos de un ejercicio, para probar a mano
uv run entreno revisar           # 15 min: corre las pruebas de tu solución con 3 semillas
uv run entreno predecir          # 2 min: predice la salida antes de verla
uv run entreno bitacora "…"      # 3 min: una línea de qué te costó
```

Sin número, cada comando toma el siguiente ejercicio pendiente; con número (`04`) o nombre (`find-pesados`, `ver`),
ese. Si te cansa escribir `uv run`: `alias entreno='uv run entreno'`.

Tus soluciones van en la carpeta `solucion/` de cada ejercicio (y `ver` en `ver/ver.py`). Lee primero su
`ENUNCIADO.md`: dice qué hacer, define cada término nuevo y enlaza a la lección de Sensei donde está la teoría.
`revisar` rechaza nombres que no dicen nada (`t`, `d`, `df2`, `tmp`).

Puedes trabajar con Claude Code abierto en esta carpeta: te explica, te da una pista o te revisa como en un PR, pero
no escribe tu solución salvo que se lo pidas (las reglas están en `CLAUDE.md`).

### O en tu navegador: `entreno ui`

```bash
uv run entreno ui                # abre una página local con la semana, cada enunciado y los botones
```

`entreno ui` abre en tu navegador una página con la semana entera (qué pasaste, qué falló, qué toca hoy), el
enunciado de cada ejercicio y botones que hacen lo mismo que la terminal: **Inspeccionar** (las preguntas, cada una
comprobada al momento), **Revisar** (las pruebas con 3 semillas, cada check con ✓ o ✖ y su mensaje), **Predecir**
(el comando, tu predicción, la salida y tu racha), la **Bitácora** y **Abrir en VS Code**. Escribe en el mismo
`progreso.sqlite` que la terminal: puedes mezclar las dos.

Corre solo en tu máquina (`http://127.0.0.1:8765/`), sin internet, y se apaga con Ctrl+C. En la Mac abre el
navegador sola; en WSL2 abre el de Windows (con `wslview` si lo tienes, si no con `explorer.exe`); si no puede, te
imprime la dirección para que la copies. `--sin-navegador` solo imprime la dirección; `--puerto 9000` usa otro
puerto. Tu código lo sigues escribiendo en VS Code: la página no edita archivos.

## Qué hay aquí

| | |
|---|---|
| `entreno/` | La CLI y la página local (`entreno/pagina/`, con el diseño Dojo de TrueML copiado para que funcione sin internet). No se toca. |
| `ejercicios/00-arranque/` | Los 10 ejercicios y el reto del sábado: `ENUNCIADO.md`, `datos.py` (genera los datos con semilla), `pruebas.py`, `preguntas.yaml` (inspeccionar y predecir), `etiquetas` (los conceptos) y `solucion/` (la tuya). |
| `mundo/` | Alba en miniatura, para mirarla con `ver`: publicaciones (CSV y Parquet), una semana del log del clasificador y videos de producto. Lo genera `entreno hoy` la primera vez. |
| `ver/` | Tu herramienta `ver`: empieza vacía, es el reto del sábado. |
| `datos/` | Los datos de cada ejercicio por semilla. Se generan solos; puedes borrarlos. |
| `BITACORA.md` | Tu bitácora, legible en el celular. |
| `progreso.sqlite` | Tu historial completo (intentos, respuestas, predicciones). Se queda en tu máquina. |
| `taller/progreso.json` | El resumen: semana, ejercicios, racha de predicciones, aciertos por concepto. |
| `instalar-wsl.sh` | El arranque de Windows/WSL2. |

Lo que viene en las próximas versiones del kit: los repasos espaciados por concepto (empiezan en la semana 1),
`entreno pista`, `entreno abrir`, `entreno progreso` completo y las semanas 1 a 12.

La hoja de terminal de la semana 0 (`find`, `grep`, tuberías, `jq`, `xargs`, con salidas reales en Mac y WSL2) ya está
en https://hojas.trueml.app/terminal/.

## Créditos

Todo el contenido es ficticio: Alba, sus publicaciones, sus logs y sus videos. Los videos se hacen con
[FFmpeg](https://ffmpeg.org) (`testsrc2`, `drawbox`). Paquetes: [typer](https://typer.tiangolo.com),
[rich](https://github.com/Textualize/rich), [PyYAML](https://pyyaml.org), [pandas](https://pandas.pydata.org) y
[pyarrow](https://arrow.apache.org), instalados con [uv](https://docs.astral.sh/uv/).
