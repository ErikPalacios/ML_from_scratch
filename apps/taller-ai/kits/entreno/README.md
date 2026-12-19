# Entreno · el gimnasio diario del Dojo

25–30 minutos al día, de lunes a viernes, para que el código de todos los días te salga sin buscarlo. No es un
curso: cada día **inspeccionas** datos, **escribes** un comando o una función, **predices** una salida antes de verla
y anotas qué te costó. Las pruebas corren con 3 semillas, así que lo que escribes tiene que servir con datos que no
has visto.

**Un tema a la vez, en orden.** Cada semana agrega una sola cosa nueva y usa lo de las anteriores:

| Semana | Tema | Su hoja rápida |
|---|---|---|
| 0 | **Terminal I**: moverte y mirar | terminal |
| 1 | Terminal II: texto y tuberías | terminal |
| 2 | Terminal III: tu máquina de trabajo | bash |
| 3–4 | ffprobe y ffmpeg | ffmpeg |
| 5–7 | Python de proyecto | python |
| 8–9 | numpy | numpy |
| 10–11 | pandas | pandas |
| 12 | SQL | sql |
| 13 | OpenCV y PIL | opencv |
| 14 | Pruebas y evaluación | pytest |
| 15 | Servir y operar | docker y gateway |

Los datos son de **Alba**, el marketplace ficticio de Sensei: publicaciones, el log del modelo que sugiere la categoría
de cada foto y los videos cortos de producto que quien vende graba con su teléfono. Todo es sintético y se genera en
tu máquina con semilla; nada se baja de internet.

Esta versión del kit abre la **semana 0, Terminal I**: moverte entre carpetas (`pwd`, `cd`, `ls`), mirar un archivo
sin abrirlo (`head`, `tail`, `wc`, `less`), comodines y comillas, buscar con `find`, medir con `du` y `df`, y crear,
copiar, mover y borrar (`mkdir`, `cp`, `mv`, `rm`). Son 10 ejercicios y el reto del sábado. Nada de Python todavía:
`uv`, `pathlib` y tu herramienta `ver` llegan en la semana 5, con todo lo de la terminal ya en las manos.

La hoja rápida de la terminal, con la salida real de cada comando en la Mac y en WSL2, está en
https://hojas.trueml.app/terminal/. Cada ejercicio enlaza a la tarjeta exacta que le toca.

## Arranque en la Mac

Tres pasos. Los comandos van uno por bloque y sin comentarios al final: en `zsh`, la terminal de la Mac, un `#`
escrito a mano no es comentario y rompe el comando.

Instala las tres herramientas (`jq` ya viene en macOS 15 o más nuevo; `brew` lo deja al día):

```bash
brew install uv ffmpeg jq
```

Entra a esta carpeta:

```bash
cd ~/entreno
```

Y pide lo de hoy. La primera vez instala Python y los paquetes (≈ 1 min) y genera `mundo/`:

```bash
uv run entreno hoy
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
   ```

   Recarga la configuración de la terminal, para que encuentre `uv`:

   ```bash
   source ~/.bashrc
   ```

   Y pide lo de hoy:

   ```bash
   uv run entreno hoy
   ```

Linux nativo (Ubuntu) funciona igual que WSL2: corre el mismo script.

## El día a día

| Comando | Tiempo | Qué hace |
|---|---|---|
| `uv run entreno hoy` | 1 min | Qué toca hoy |
| `uv run entreno inspeccionar` | 3 min | Te da la carpeta de los datos y 2–6 preguntas con respuesta exacta |
| `uv run entreno datos 06` | | Te dice dónde quedaron los datos de un ejercicio, para probar a mano. Con `--rehacer` los deja como nuevos |
| `uv run entreno revisar` | 15 min | Corre las pruebas de tu solución con 3 semillas |
| `uv run entreno predecir` | 2 min | Te enseña un comando y predices su salida antes de verla |
| `uv run entreno bitacora "me costó…"` | 3 min | Una línea de qué te costó |

Sin número, cada comando toma el siguiente ejercicio pendiente; con número (`06`) o nombre (`find-pesados`,
`entrega`), ese. Si te cansa escribir `uv run`:

```bash
alias entreno='uv run entreno'
```

Tus soluciones van en la carpeta `solucion/` de cada ejercicio. Lee primero su `ENUNCIADO.md`: dice qué hacer, define
cada término nuevo, enlaza a la tarjeta de la hoja y a la lección de Sensei donde está la teoría. Esta semana casi
todas las soluciones son un archivo `comando.sh`: un archivo de texto con tus comandos, uno por línea.

Los seis tipos de ejercicio: **Inspecciona** (miras y contestas), **Escribe**, **Predice**, **Encuentra el bug** (corre
sin error y da mal el resultado), **Repara** (truena, y lees el error) y **De memoria** (sin la hoja).

Puedes trabajar con Claude Code abierto en esta carpeta: te explica, te da una pista o te revisa como en un PR, pero
no escribe tu solución salvo que se lo pidas (las reglas están en `CLAUDE.md`).

### O en tu navegador: `entreno ui`

```bash
uv run entreno ui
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
| `ejercicios/00-terminal-1/` | La semana 0: 10 ejercicios y el reto del sábado. Cada uno trae `ENUNCIADO.md`, `datos.py` (genera los datos con semilla), `pruebas.py`, `preguntas.yaml` (inspeccionar y predecir), `etiquetas` (los conceptos) y `solucion/` (la tuya). |
| `ejercicios/01-terminal-2/`, `ejercicios/05-python/` | Lo que ya está escrito de las semanas 1 y 5. Están cerradas: se abren cuando termines la anterior. |
| `mundo/` | Alba en miniatura, para caminarla con lo que vas aprendiendo: publicaciones (CSV y Parquet), una semana del log del clasificador y videos de producto. Lo genera `entreno hoy` la primera vez. |
| `ver/` | Tu herramienta `ver`. Empieza vacía: la escribes en la semana 5. |
| `datos/` | Los datos de cada ejercicio por semilla. Se generan solos; puedes borrarlos. |
| `BITACORA.md` | Tu bitácora, legible en el celular. |
| `progreso.sqlite` | Tu historial completo (intentos, respuestas, predicciones). Se queda en tu máquina. |
| `taller/progreso.json` | El resumen: semana, ejercicios, racha de predicciones, aciertos por concepto. |
| `instalar-wsl.sh` | El arranque de Windows/WSL2. |

Lo que viene en las próximas versiones del kit: la semana 1 completa (Terminal II), los repasos espaciados por
concepto (empiezan en esa semana, y solo con lo que ya practicaste), `entreno pista`, `entreno abrir` y
`entreno progreso` completo.

## Créditos

Todo el contenido es ficticio: Alba, sus publicaciones, sus logs y sus videos. Los videos se hacen con
[FFmpeg](https://ffmpeg.org) (`testsrc2`, `drawbox`). Paquetes: [typer](https://typer.tiangolo.com),
[rich](https://github.com/Textualize/rich), [PyYAML](https://pyyaml.org), [pandas](https://pandas.pydata.org) y
[pyarrow](https://arrow.apache.org), instalados con [uv](https://docs.astral.sh/uv/).
