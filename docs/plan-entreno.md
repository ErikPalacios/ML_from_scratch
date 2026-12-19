# Plan: «Entreno», el gimnasio diario de programación del Dojo

**Versión 3, del 2026-12-19.** Cambia el orden: **un tema a la vez, en orden, y cada uno con su hoja rápida** (lo
pidió el dueño al llegar al ejercicio 02 de la semana 0, que mezclaba la terminal con una librería de Python que no
conocía; sección 11). La versión 2 (2026-12-18, aprobada ese día) sale del borrador `docs/entreno/PLAN.md` de
VisionParos, revisado para volverlo parte de TrueML: no hay una rutina personal aparte, el dueño usa el mismo kit
público. Las fases van **una a la vez**.

Marcas en este documento: **[código]** visto en el repo · **[original]** viene tal cual del borrador de VisionParos ·
**[supuesto]** decisión de diseño que el dueño puede cambiar · **[por verificar]** versión, flag o cifra que se
confirma con su fuente en la fase que la usa · **[por medir]** sale de correrlo en la Mac o en Windows ·
**[decidido]** lo contestó el dueño · **[v3]** cambió en esta versión.

**Regla de nombres y de parecido.** Nada de lo que ve el alumno dice VisionParos, el nombre del dueño ni algo de su
trabajo, **y nada se le parece** **[decidido]**: ni fábricas, ni líneas de producción, ni máquinas, paros, ciclos,
turnos, cámaras fijas, NVR, «cámara congelada» o «cámara tapada». El mundo es Alba, la empresa ficticia de Sensei
(sección 4), y el alumno se entrena para un puesto de ML/AI engineer en una empresa de producto. Las páginas le hablan
de «tú».

**Regla del orden** **[v3] [decidido]**. Cada semana agrega **un solo tema nuevo** y usa únicamente lo de las semanas
anteriores. Lo que un tema necesita va antes que él: la terminal antes que ffmpeg (ffmpeg se usa desde la terminal),
ffmpeg y la terminal antes que Python (`subprocess` llama a lo que ya sabes teclear), Python antes que numpy, numpy
antes que pandas. Mezclar temas solo pasa después, en los repasos espaciados y en los retos del sábado, **y solo con
lo que ya se practicó**. Cada tema tiene su hoja rápida, y cada ejercicio enlaza a la tarjeta exacta de esa hoja.

## 1. Qué hay hoy

- **El molde de un kit del Dojo** **[código]**: `apps/taller-ai/kits/<id>/` con `mundo/` (lo que no se toca),
  `verificar.py`, `romper.py`, `CLAUDE.md` (las reglas para Claude Code, incluida la de no escribir la solución),
  `BITACORA.md` y `taller/progreso.json`. La solución vive aparte en `kits/<id>-solucion/`. Los kits usan solo la
  biblioteca estándar de Python y corren sin entorno virtual.
- **«Tu tablero»** (`/tablero/`, `tools/tablero.mjs`) **[código]** importa el `progreso.json` de cada kit, pero su
  forma es la de una estación: cuatro rondas (`guiado`, `solo`, `romper_ayuda`, `romper_solo`), fallas y bitácora,
  agrupadas por etapa de la T. **No sabe leer progreso por concepto ni rachas.**
- **Las ramas del Dojo** (`content/ramas.json`) **[código]** tienen forma de proyecto: caso de referencia, cifras,
  estaciones con su etapa de la T (`datos` … `monitoreo`). Entreno no es un proyecto ni recorre la T: **no va como
  rama**.
- **Las hojas** (hojas.trueml.app, `apps/cheat-sheets`) **[código]**: diez hojas (`estimaciones`, `docker`,
  `kubernetes`, `recorrido`, `git`, `triton`, `gateway`, `prometheus`, `vllm` y, desde el 2026-12-18, `terminal`, la
  primera del Entreno), cada una en `sheets/<id>/` con su generador en `fuentes/`, declarada en `sheets.json`. El build les pega el diseño TrueML, así que un generador que
  escupe HTML propio sigue sirviendo. Ya existen las de **Docker** y **gateway** (FastAPI en producción).
- **La hoja de pandas de VisionParos** (`dojo/hojas/pandas/generar.py`, 976 líneas) **[código]**: corre el código de
  cada tarjeta y pega la salida real. Sus datos son inventados (`M1`, `M2`, paros de 6 filas), pero el dominio son
  paros de máquinas con causas y «chokotei». **De ella se toma solo el motor** (correr y pegar) y la forma de las
  tarjetas; todos los datos, nombres y ejemplos se reescriben con Alba (fase 6).
- **Alba, la empresa de Sensei** (`apps/sensei/content/empresa.json`) **[código]**: un marketplace que sugiere la
  categoría de cada foto al publicar, con ≈ 2.5 M publicaciones al día, ≈ 3 fotos por publicación, 500 categorías,
  quien vende en Ciudad de México y las máquinas en us-east-1 con logs en UTC, un umbral de baja confianza de 0.3,
  etiquetas que llegan tarde (moderación en días, la cola humana en ≈ 5 días hábiles) y la versión de modelo
  `resnet50-2026-10-01`. Es la empresa del tronco del Dojo también.
- **Windows ya tiene camino en el Dojo** **[código]**: la estación 2 de «Tu GPU en casa» (`/gpu-casa/entorno/`)
  instala WSL2 y Docker en una laptop con Windows, y `docs/corridas-gpu-casa.md` guarda lo aprendido.
- **La teoría ya está en Sensei** **[código]**. Entreno no la repite: cada módulo enlaza a su lección.

| Semana | Tema | Lección de Sensei que es su teoría |
|---|---|---|
| 0 | Terminal I | «La terminal y la shell» (`terminal`), «El sistema operativo: Linux, archivos y permisos» (`sistema-operativo`) |
| 1 | Terminal II | `terminal` (flujos y tuberías), «Archivos y formatos» (`formatos`, CSV y JSON Lines) |
| 2 | Terminal III | `terminal` (scripts, ssh, procesos), `sistema-operativo` (permisos) |
| 3–4 | ffprobe y ffmpeg | «Una foto, vista por un modelo» (`imagenes`) para cuadros; el resto no tiene lección hoy |
| 5–7 | Python de proyecto | «Python, paquetes y entornos» (`python-ecosistema`, explica `uv`), «Tiempo, hashes e identificadores» (`tiempo-hash`, zonas horarias), `formatos` |
| 8–9 | numpy | «Cómo guarda números una computadora» (`numeros-maquina`, `uint8`), `imagenes` |
| 10–11 | pandas | `formatos`, `tiempo-hash` |
| 12 | SQL | «Bases de datos: tablas, SQL y llave-valor» (`bases-de-datos`) |
| 13 | OpenCV y PIL | `imagenes` |
| 14 | Pruebas y evaluación | «Pruebas y CI/CD» (`pruebas-ci`), «¿Aprendió de verdad?» (`aprendio`, matriz de confusión), «Ruido, muestras y pruebas A/B» (`ruido`, bootstrap) |
| 15 | Servir y operar | La estación Empaquetado del Dojo, las hojas de Docker y del gateway |

## 2. La meta

Una sección nueva del Dojo, **dojo.trueml.app/entreno/**, con un kit único que instalas una vez y usas 25–30 minutos
al día, lunes a viernes, durante **16 semanas** **[v3]**. No es un curso: cada día tecleas, predices, inspeccionas
datos y rompes cosas **[original]**. Las estaciones del Dojo te enseñan a armar un sistema; Entreno te deja la mano
suelta para escribir el código de todos los días (la terminal, ffmpeg, Python, numpy, pandas, SQL, pytest) sin buscar
cada línea.

Cuatro ideas que la sostienen:

1. **Un tema a la vez** **[v3]**. Nunca dos cosas nuevas en el mismo ejercicio (regla del orden, arriba).
2. **Ver los datos va primero** **[original]**. Cada ejercicio abre inspeccionando su archivo: en las semanas de
   terminal con `ls`, `head` y `wc`; desde la semana 5, con `ver`, la herramienta que el alumno escribe ahí y va
   creciendo hasta el final.
3. **Predecir antes de correr** **[original]**. La app no muestra la salida hasta que escribes la tuya, y guarda la
   racha.
4. **Lo que se toca una vez se olvida** **[original]**. Repetición espaciada por concepto (1, 3, 7 y 21 días), con
   datos nuevos en cada repaso.

## 3. Decisiones

1. **Vive en el Dojo como sección propia, no como app ni como rama.** `/entreno/` (portada de la sección) y
   `/entreno/<tema>/` (una página por tema). Comparte diseño, tablero y kits con el Dojo, sin tocar el esquema de
   `ramas.json`. La portada del Dojo la ofrece en un bloque aparte, «Entreno diario», no entre los entrenamientos.
   **[decidido]**
2. **Un solo kit, `kits/entreno/`, que crece por semanas.** La repetición espaciada cruza temas (un repaso de `find`
   puede caer en la semana de numpy), así que todo va en una sola CLI con un solo historial. Cada fase le agrega su
   semana. La referencia de Claude para armar las pruebas sale en `kits/entreno-solucion/`, como en las estaciones; el
   `CLAUDE.md` del kit prohíbe abrirla salvo que el alumno lo pida. **[supuesto]**
3. **Sí tiene dependencias, a diferencia de los demás kits.** Se instala con `uv` y `brew install ffmpeg jq`. En las
   semanas 0 a 4 el alumno solo corre `uv run entreno …`, sin saber todavía qué es `uv`: se le explica en la semana 5,
   que es donde toca **[v3]**. Dependencias **[original]**: numpy, pandas, pyarrow, opencv-python-headless, pillow,
   rich, typer; la semana 15 agrega fastapi, pydantic y uvicorn. Versiones fijadas en el lock **[por verificar]**.
4. **Mac y Windows, los dos probados** **[decidido]**. En Windows el kit corre **dentro de WSL2 (Ubuntu)**, no en
   PowerShell: así los comandos, las rutas y las salidas de las hojas son las mismas en las dos máquinas, y donde la
   Mac (BSD) y Ubuntu (GNU) difieren, el enunciado y la hoja enseñan las dos. El arranque para Windows instala WSL2,
   `uv` y ffmpeg con un script, y enlaza a la estación `/gpu-casa/entorno/` para quien quiera Docker con GPU.
   Diferencias que hay que cuidar **[por verificar]**: la carpeta del kit va en el disco de Linux (`~/`), no en
   `/mnt/c` (lento y con permisos raros); `ver` guarda el PNG del primer cuadro y lo abre con `open` en la Mac y
   `explorer.exe` en WSL; la semana 15 usa Docker Desktop con WSL2. Linux nativo funciona igual que WSL, pero no se
   prueba aparte. Desde el 2026-12-19 `probar.py` también corre en Ubuntu 24.04 con Docker, que cubre las herramientas
   de GNU; falta la corrida en la laptop con WSL2 de verdad.
5. **Las semanas se abren una a la vez en la CLI, no en la web.** Todo el contenido se publica completo, pero
   `entreno hoy` solo ofrece la semana en curso y la siguiente se abre al terminar la actual (o con
   `entreno abrir <semana>`, que queda anotado). Un ejercicio de una semana cerrada no se deja revisar **[código]**.
6. **Una hoja rápida por tema, en hojas.trueml.app, ordenadas como se aprenden** **[v3] [decidido]** (sección 7).
   Nueve hojas: `terminal`, `bash`, `ffmpeg`, `python`, `numpy`, `pandas`, `sql`, `opencv`, `pytest`. Cada una se
   construye en la primera fase de su tema, con el formato «hoja rápida» de la de terminal (un `generar.py`, tarjetas
   como datos, la salida real de cada comando en Mac y en Ubuntu, pestañas, «Trampas que no truenan», PDF A3). La
   semana 15 no tiene hoja propia: usa las de Docker y gateway que ya existen. **Cada ENUNCIADO enlaza a la tarjeta
   exacta** (`https://hojas.trueml.app/<hoja>/#<pestaña>-<n>`), así que los números de las tarjetas no se mueven: una
   tarjeta nueva va al final de su pestaña.
7. **No duplicar.** Lo que ya enseña otra parte de TrueML se enlaza y aquí quedan solo los drills: la teoría en
   Sensei (tabla de la sección 1), Docker y FastAPI en la estación Empaquetado y sus hojas, las métricas en `aprendio`.
8. **Explicar desde cero sin volverlo curso.** El plan original dice «nada de teoría que no se use al día
   siguiente»; TrueML pide definir cada concepto antes de usarlo. Las dos se cumplen así: el enunciado define en una
   línea cada término nuevo (con su nombre en inglés y una comparación), enlaza a la tarjeta de la hoja y a la lección
   de Sensei; la pista (`entreno pista`) dice qué comando o función usar. **[supuesto]**
9. **Claude Code construye el gimnasio, el alumno teclea todas las soluciones.** Escrito en el `CLAUDE.md` del kit:
   Claude puede explicar, dar la pista o revisar como en un PR (🔴 🟡 💬), pero no escribe la solución salvo que el
   alumno lo pida en el chat, y al explicar usa solo lo de la semana abierta y las anteriores **[v3]**. **[original]**
10. **El progreso va al tablero con su propia forma.** `taller/progreso.json` del kit guarda la semana actual, rachas
    de predicción y aciertos por concepto. «Tu tablero» aprende a leer ese formato y lo muestra en una sección
    «Entreno» aparte de las estaciones. El historial completo se queda en `progreso.sqlite`, en tu máquina.
11. **Datos sintéticos siempre, con semilla** **[original]**: mp4 hechos con ffmpeg (`testsrc2`, `drawbox`, la hora de
    grabación y la rotación en los metadatos, como los graba un teléfono), CSV y Parquet inventados, tablas en SQLite.
    Nada se baja de internet. Las pruebas corren con 3 semillas.
12. **No se anuncia hasta que el dueño haga la semana 0.** La sección queda en «Lo que viene» y con `noindex` hasta
    que el dueño confirme que los 30 minutos y el tamaño de los ejercicios funcionan, en la Mac y en Windows.
    **[decidido]**
13. **Los repasos solo traen lo ya practicado** **[v3]**. El SM-2 agenda un concepto cuando el alumno ya pasó un
    ejercicio con esa etiqueta; nunca adelanta uno de una semana que no ha abierto. Las etiquetas de cada ejercicio
    (archivo `etiquetas`) nombran solo conceptos de su tema.
14. **SQL va antes que OpenCV** **[v3] [supuesto]**. SQL usa las mismas tablas que pandas (las predicciones, las
    etiquetas, las versiones), así que se practica con la cabeza todavía en ellas, y es lo que más se pregunta en una
    entrevista de ML/AI después de Python. OpenCV queda una semana después, junto antes de evaluar.
15. **16 semanas en vez de 13** **[v3] [supuesto]**. La terminal pasa de media semana a tres (moverte y mirar; texto y
    tuberías; tu máquina de trabajo) y Python de dos a tres. A cambio ninguna semana estrena dos temas.
16. **Las tuberías son de la semana 1, con una excepción chica** **[v3]**. La semana 0 usa `… | wc -l` y `… | head`,
    definidas en una línea en el ejercicio 03, porque contar lo que imprime un comando es parte de mirar. `grep`,
    `sort`, `uniq`, `cut`, `xargs`, `jq`, las redirecciones y los códigos de salida esperan a la semana 1.

## 4. El mundo: Alba

**[decidido]** El mundo es **Alba**, la empresa ficticia de Sensei y del tronco del Dojo: un marketplace donde
cualquiera publica lo que vende y que sugiere la categoría de cada foto. Es el trabajo típico de un ML/AI engineer en
una empresa de producto, no se parece en nada al de VisionParos, y quien ya leyó Sensei reconoce los números.

Los ejercicios necesitan video, tablas de eventos y horas que alinear. Alba ya tiene fotos, eventos, logs en UTC con
quien vende en Ciudad de México, etiquetas que llegan días después y versiones de modelo que cambian con un rollout.
Le falta el video, y se le agregó una cosa (hecho `videos_producto` en `apps/sensei/content/empresa.json`
**[código]**):

- **Videos de producto**: quien vende puede subir hasta 3 videos cortos por publicación (≤ 60 s), grabados con su
  teléfono. Son el material de la terminal, ffmpeg, numpy y OpenCV: llegan en carpetas por día y por publicación, con
  fps variable (VFR), rotación en los metadatos, códecs y resoluciones distintos, nombres con espacio, `.MP4` en
  mayúsculas, a veces sin audio y a veces sin la hora de grabación. Alba saca de cada uno una vista previa de 15 s,
  una miniatura y cuadros para el clasificador de categoría, y moderación revisa los segundos que alguien reportó.

Todo lo demás se usa tal cual: ≈ 3 fotos por publicación, 500 categorías, umbral de baja confianza 0.3,
`resnet50-2026-10-01`, rollout shadow → canary 5 % → 25 % → 100 %, logs en UTC con la hora que pone quien guarda la
línea, la regla de maduración de 30 días. `mundo/` lo genera todo con semilla en miniatura.

## 5. Cómo se ve un día **[original]**

| Minutos | Qué | Comando |
|---|---|---|
| 5 | **Repaso**: un ejercicio de hace 1, 3, 7 o 21 días, mismo concepto, otra semilla (desde la semana 1) | `entreno hoy` lo elige |
| 3 | **Mira los datos** del reto y contesta 2–6 preguntas con respuesta exacta | `entreno inspeccionar` |
| 15 | **Reto**: escribe el comando o la función; las pruebas dicen si está bien | `entreno revisar` |
| 2 | **Predice** antes de ver cada salida | `entreno predecir` |
| 3 | **Bitácora**: una línea de qué te costó | `entreno bitacora` |

Sábado (45 min): un reto largo que junta la semana. Domingo nada. Después de las 16 semanas, modo mantenimiento:
solo repasos (10 min al día) y un reto los sábados.

Seis tipos de ejercicio, y **cada semana trae de todos** **[v3]**: Escribe (≈ 40 %) · Inspecciona (≈ 15 %) · Predice
(≈ 15 %) · Encuentra el bug (≈ 10 %: corre sin error y da mal el resultado; parte de `con_bug.*`) · Repara (≈ 10 %:
truena, y lees el error; parte de `roto.*`) · De memoria (≈ 10 %: sin la hoja). Las pruebas corren con 3 semillas, una
nueva en cada repaso, y en Python rechazan nombres como `t`, `d`, `df2` o `tmp`.

## 6. Semanas y ejercicios **[v3]**

| Sem. | Carpeta | Tema | Hoja | Reto del sábado |
|---|---|---|---|---|
| 0 | `00-terminal-1` | **Terminal I: moverte y mirar** | terminal | La entrega que nadie revisó |
| 1 | `01-terminal-2` | **Terminal II: texto y tuberías** | terminal | El parte de la semana |
| 2 | `02-terminal-3` | **Terminal III: tu máquina de trabajo** | bash | El trabajo de la noche |
| 3 | `03-ffmpeg-1` | **ffprobe y ffmpeg I: mirar y cortar** | ffmpeg | Clips alrededor de un reporte (reto 3 del original) |
| 4 | `04-ffmpeg-2` | **ffmpeg II: transformar** | ffmpeg | Segmentos y su buscador (reto 4) |
| 5 | `05-python` | **Python I: proyecto, rutas y archivos** | python | `ver` v0 (reto 0) |
| 6 | `06-python-2` | **Python II: datos en memoria, tiempo y procesos** | python | El inventario de videos (reto 1) |
| 7 | `07-python-3` | **Python III: escala** | python | El inventario en paralelo (reto 2) |
| 8 | `08-numpy-1` | **numpy I: arreglos** | numpy | La curva de movimiento (reto 5) |
| 9 | `09-numpy-2` | **numpy II: imágenes y lotes** | numpy | Revisión de calidad al subir (reto 6) |
| 10 | `10-pandas-1` | **pandas I: tablas** | pandas | Features por publicación (reto 8) |
| 11 | `11-pandas-2` | **pandas II: unir, tiempo y forma** | pandas | El log de predicciones (reto 7) |
| 12 | `12-sql` | **SQL** | sql | El log, ahora en SQL (reto 10) |
| 13 | `13-opencv` | **OpenCV y PIL** | opencv | La hoja de contacto (reto 9) |
| 14 | `14-evaluacion` | **Pruebas y evaluación** | pytest | Evalúa el clasificador (reto 11) |
| 15 | `15-servir` | **Servir y operar** | docker, gateway | Proyecto final (reto 12) |

≈ 165 ejercicios y 16 retos. Fuera a propósito, igual que el original: git, matemática de modelos, frameworks de deep
learning y scikit-learn como API.

En las listas: **I** Inspecciona · **E** Escribe · **P** Predice · **B** Encuentra el bug · **R** Repara · **M** De
memoria. «hecho» = ya está en el kit con sus pruebas y su referencia; lo demás se escribe en la fase de su semana, y
ahí se puede ajustar un ejercicio si al construirlo resulta que mezcla dos cosas.

### Semana 0 · Terminal I: moverte y mirar (hecha, 2026-12-19)

Sin Python, sin tuberías (salvo `| wc -l` y `| head`), sin `grep`. La carpeta de trabajo, las rutas, mirar un archivo
sin abrirlo, comodines y comillas, `find`, `du` y `df`, y crear, copiar, mover y borrar.

| # | Tipo | Ejercicio | Qué practica | Tarjetas |
|---|---|---|---|---|
| 01 | I | El mapa de las subidas | `pwd`, `cd`, `ls -l`, `-a`, `-t`, `-S` | moverte-1, 2, 4, 5, 6, mirar-5 |
| 02 | P | ¿Dónde quedas parado? | rutas absolutas y relativas, `..`, `.` | moverte-2, 3, 5 |
| 03 | I | Un CSV visto a ojo | `head`, `tail`, `wc`, `less`; la línea no es la fila | mirar-1, 2, 3, 7, tuberias-3 |
| 04 | E | Una muestra del log | `head -n`, `tail -n`, `wc -l` sobre un JSON Lines | mirar-1, 2, 3 |
| 05 | E | Los videos número 2 | `*`, `?`, `[ ]`, comillas, nombres con espacio | shell-1, 2, 3, 5 |
| 06 | E | Los videos pesados | `find -name`, `-type`, `-size` | find-1, 2, 5, mirar-6 |
| 07 | B | Faltan videos en el conteo | el patrón de `find` sin comillas; `-iname` | find-1, 6, trampas-3 |
| 08 | E | Cuánto ocupa cada día | `du -sk`, `df`; ocupar no es pesar | mirar-6, 8, trampas-8 |
| 09 | R | El script que truena | `mkdir -p`, `cp -R`, `mv`, `rm -r`; leer el primer error | moverte-7 a 10, shell-1 |
| 10 | M | Seis comandos de memoria | la semana, sin hoja | (ninguna) |
| Sáb | Reto | La entrega que nadie revisó | `informe.sh` (7 conteos) y `limpiar.sh` (respaldo, basura de macOS, carpetas vacías) | find-3, 5, 6, 7, 8, moverte-8, mirar-6 |

### Semana 1 · Terminal II: texto y tuberías

Buscar y contar texto, conectar comandos, a dónde va lo que imprimen y cómo saber si fallaron, JSON desde la
terminal. Cuatro ejercicios ya existen (venían de la semana 0 vieja).

| # | Tipo | Ejercicio | Qué practica | Estado |
|---|---|---|---|---|
| 01 | I | El log a ojo, con grep | `grep`, `-c`, `-v`, `-i`, `-n` | nuevo |
| 02 | E | Los 504 de cada día | `grep -c` por archivo | hecho |
| 03 | E | Las categorías más publicadas | `cut`, `sort`, `uniq -c`, `sort -rn`, `head`: la tubería armada paso a paso | nuevo |
| 04 | B | El conteo que cambia según el orden | `uniq` sin `sort` | nuevo |
| 05 | P | Adivina antes de correr | 7 tuberías cortas | hecho |
| 06 | E | Guardar la salida y saber si falló | `>`, `>>`, `2>`, `$?`, `&&`, `\|\|` | nuevo |
| 07 | E | Dónde duda el modelo | `jq`: campos, `select`, `-r` | hecho |
| 08 | R | El filtro de jq que truena | leer el error de `jq`; `null`, comillas del shell | nuevo |
| 09 | B | El espacio que rompe la cuenta | `find -print0 \| xargs -0` | hecho |
| 10 | M | De memoria | la semana, sin hoja | nuevo |
| Sáb | Reto | El parte de la semana | `parte.sh`: líneas por día, errores por status, las 5 categorías con más dudas y la latencia más alta del log de la semana; `baja.sh`: la lista de publicaciones de baja confianza para revisión | nuevo |

### Semana 2 · Terminal III: tu máquina de trabajo

Lo que hace falta para trabajar en un servidor de entrenamiento: el entorno, scripts que fallan bien, procesos,
permisos, red. Nada necesita un servidor de verdad: el kit trae un servicio local y salidas guardadas.

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | I | ¿De dónde sale ese comando? | `env`, `$PATH`, `which`, `command -v`, `type` |
| 02 | P | Variables y comillas | `"$x"` contra `'$x'`, `$(…)`, `export` |
| 03 | E | Tu primer script | shebang, `chmod +x`, `set -euo pipefail`, `"$1"`, `$#` |
| 04 | E | Repetir y decidir | `for` sobre archivos, `if [ -f … ]`, `while read` |
| 05 | B | El script que siguió aunque falló | sin `set -e`; el error escondido en una tubería |
| 06 | E | Lanzar, mirar y matar | `&`, `jobs`, `ps`, `kill`, `nohup`, Ctrl-C y Ctrl-Z |
| 07 | E | Pregúntale al servicio | `curl -s`, `-o`, `-w '%{http_code}'`, `-H`, `-d`, contra un servicio local del kit, con `jq` |
| 08 | R | Permiso denegado | `ls -l`, `chmod`, 644 y 755, `+x` |
| 09 | I | La máquina con GPU | leer una salida guardada de `nvidia-smi`; `ssh -G` con un `~/.ssh/config` de ejemplo; `rsync --dry-run`; para qué sirve `tmux` |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | El trabajo de la noche | un script que procesa las subidas de un día, deja su log, sale con código distinto de 0 si algo falló y se puede volver a lanzar sin repetir lo ya hecho |

### Semanas 3 y 4 · ffprobe y ffmpeg, solo desde la terminal

Todavía sin Python: el JSON de `ffprobe` se lee con `jq`, que ya es conocido. Videos de producto de teléfono: VFR,
rotación (`displaymatrix`), sin audio, hora de grabación que falta. El ffmpeg de Homebrew no trae `drawtext`
**[código]**; cada flag se confirma en la documentación de ffmpeg y se corre en el 9.x de la Mac y el 6.1 de Ubuntu
**[por verificar]**.

**Semana 3 · mirar y cortar**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | I | ¿Qué trae este video? | `ffprobe -show_format -show_streams`: contenedor, streams, códec |
| 02 | E | La ficha en JSON | `ffprobe -of json \| jq`: duración, resolución, fps |
| 03 | P | Dos fps distintos | `r_frame_rate` contra `avg_frame_rate`; fracciones como 30000/1001 |
| 04 | E | Cortar sin recodificar | `-ss`, `-t`, `-to`, `-c copy` |
| 05 | B | El corte que empieza antes | los keyframes: `-c copy` no puede empezar a medio grupo |
| 06 | E | ¿Dónde están los keyframes? | `ffprobe -select_streams v -show_entries frame=pict_type,pts_time` |
| 07 | E | ¿Trae audio? | contar streams; `-an`, `-map 0:v:0` |
| 08 | R | El ffmpeg que truena | opciones de entrada contra opciones de salida, `-y`, formato desconocido |
| 09 | I | La hora y la rotación | `creation_time`, `side_data` (`displaymatrix`) |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | Clips alrededor de un reporte | moderación reportó segundos de varios videos: un clip de 6 s alrededor de cada uno, con `-c copy` y recodificando, y cuánto se movió el inicio. En bash y `jq` |

**Semana 4 · transformar**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | Recodificar | `-c:v libx264`, `-crf`, `-preset`, `-pix_fmt yuv420p` |
| 02 | E | Tamaño y fps | `-vf scale=…:-2`, `fps=` |
| 03 | E | La miniatura | `-ss` antes de `-i`, `-frames:v 1`, `-q:v` |
| 04 | E | Sacar cuadros | `-vf fps=1`, el patrón `%04d.jpg` |
| 05 | P | ¿Cuántos cuadros salen? | duración × fps, `-frames`, el caso VFR |
| 06 | B | El video acostado | la rotación en los metadatos; `-display_rotation` y la etiqueta `rotate` del ffmpeg viejo |
| 07 | E | De VFR a fps constante | detectarlo (`r` ≠ `avg`) y fijarlo |
| 08 | E | Partir en segmentos | `-f segment`, `-segment_time`, `-reset_timestamps 1`; por qué corta en keyframes |
| 09 | R | La vista previa que no reproduce | `pix_fmt`, `-movflags +faststart` |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | Segmentos y su buscador | parte cada video en segmentos de 4 s y escribe el buscador «¿qué segmento tiene el segundo t?», que funcione con VFR. En bash y `jq` |

### Semanas 5 a 7 · Python de proyecto

Aquí se explica `uv`, que el alumno lleva cinco semanas usando sin verlo, y Python llega con la terminal y ffmpeg ya
en las manos: `subprocess` llama a comandos que ya sabe teclear.

**Semana 5 · Python I: proyecto, rutas y archivos** (cinco ejercicios ya existen)

| # | Tipo | Ejercicio | Qué practica | Estado |
|---|---|---|---|---|
| 01 | I | Lo que pides y lo que instalas | `pyproject.toml` contra `uv.lock` | hecho |
| 02 | E | Todos los videos de una carpeta | `pathlib`: `rglob`, `suffix`, ordenar | hecho |
| 03 | P | Las partes de una ruta | `name`, `stem`, `suffix`, `parent`, `/`, `relative_to` | nuevo |
| 04 | B | Funcionaba en mi laptop | rutas relativas a la carpeta de trabajo | hecho |
| 05 | E | Leer y escribir JSON Lines | `json.loads` línea a línea, `encoding="utf-8"`, `ensure_ascii` | nuevo |
| 06 | E | El resumen de las subidas | JSON y diccionarios | hecho |
| 07 | E | El CSV que `cut` no pudo | `csv.DictReader`: comillas y saltos de línea adentro | nuevo |
| 08 | E | Un comando tuyo | `typer`: argumentos, `--opción`, código de salida | nuevo |
| 09 | R | Leer un traceback | de abajo hacia arriba: `FileNotFoundError`, `ModuleNotFoundError` | nuevo |
| 10 | M | De memoria | la semana, sin hoja | nuevo |
| Sáb | Reto | `ver` v0 | forma, tipos, primeras filas y nulos de un CSV; streams, duración, fps y rotación de un mp4 | hecho |

**Semana 6 · Python II: datos en memoria, tiempo y procesos**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | Contar y agrupar | `dict`, `defaultdict`, `Counter` |
| 02 | E | Ordenar por lo que importa | `sorted` con `key`, dos llaves, `min` y `max` con `key` |
| 03 | P | Listas que se comparten | comprehensions, slicing, alias y el argumento por defecto mutable |
| 04 | E | Una fila con nombre | `dataclass`, tipos, `frozen` |
| 05 | E | La hora de quien vende | ISO con `Z`, `zoneinfo`, de UTC a Ciudad de México |
| 06 | B | Los eventos que cambiaron de día | la hora sin zona (naive) |
| 07 | E | Llamar a ffprobe desde Python | `subprocess.run`, `capture_output`, `check`, leer su JSON |
| 08 | E | Un archivo malo no tumba el lote | `try`/`except` preciso |
| 09 | R | `None` donde esperabas un número | `KeyError`, `TypeError` en datos sucios |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | El inventario de videos | un CLI que recorre la carpeta de videos subidos y escribe el inventario en CSV: publicación, duración, fps declarado, resolución, rotación, códec, ¿trae audio?, hora de grabación (o vacío) |

**Semana 7 · Python III: escala**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | Sin cargar todo | generadores, `yield` |
| 02 | P | Perezoso o ya | generador contra lista; se agota al recorrerlo |
| 03 | E | `logging` en vez de `print` | niveles, formato, a un archivo |
| 04 | E | Varios a la vez | `concurrent.futures`: `ThreadPoolExecutor.map`, el orden, las excepciones |
| 05 | B | Los resultados en desorden | `as_completed` y a quién le toca cada resultado |
| 06 | E | ¿Cuánto tarda? | `time.perf_counter`, `timeit` |
| 07 | I | ¿En qué se va el tiempo? | `cProfile` y `pstats` |
| 08 | E | ¿Cuánta memoria? | `tracemalloc`: lista contra generador |
| 09 | R | El proceso que se queda colgado | `timeout` en `subprocess`, reintentos |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | El inventario en paralelo | el mismo inventario con generador y `concurrent.futures`, con logging y sin reventar la memoria |

### Semanas 8 y 9 · numpy

**Semana 8 · arreglos**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | I | Un arreglo a ojo | `shape`, `dtype`, `ndim`, `nbytes` de un `.npy` |
| 02 | E | Crear y rebanar | índices, slices, pasos |
| 03 | P | Vista o copia | cambiar un slice cambia el original |
| 04 | E | Máscaras | comparaciones, `&` y `\|`, `np.where` |
| 05 | E | Por eje | `mean`, `sum`, `max` con `axis` en `(n, h, w, 3)` |
| 06 | B | 200 + 100 = 44 | `uint8` que da la vuelta; `astype` antes de restar |
| 07 | E | Broadcasting | restar la media por canal, normalizar |
| 08 | P | ¿Qué forma sale? | broadcasting y `keepdims` |
| 09 | R | «operands could not be broadcast together» | leer las formas en el error |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | La curva de movimiento | diferencia de cuadros vectorizada: movimiento por segundo de un video y el cuadro más quieto para la miniatura. Sin `for` sobre píxeles |

**Semana 9 · imágenes y lotes**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | De la foto a lo que pide el modelo | `float32`, `/255`, media y desviación, `(h, w, 3)` → `(3, h, w)`, el lote |
| 02 | E | Cambiar la forma | `reshape`, `transpose`, `stack`, `concatenate` |
| 03 | E | Las 3 categorías más probables | `argmax`, `argsort`, `argpartition` |
| 04 | E | Softmax y baja confianza | softmax estable; el umbral 0.3 de Alba |
| 05 | P | Casi iguales | `float32` contra `float64`, `np.isclose`, `NaN` |
| 06 | B | El promedio que salió `nan` | `nanmean`; la división entera |
| 07 | E | Muestreo que se repite igual | `np.random.default_rng(semilla)`, `permutation` |
| 08 | E | Guardar y cargar | `.npy`, `.npz`, `memmap` |
| 09 | R | El bucle de 40 segundos | vectorizarlo |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | Revisión de calidad al subir | con numpy sobre miniaturas: video negro, demasiado oscuro, casi sin movimiento (¿es una foto con música?) y casi duplicados entre publicaciones |

### Semanas 10 y 11 · pandas

Los retos 7 y 8 del original cambian de lugar: el de features solo pide filtrar y agrupar (semana 10) y el del log
pide unir y manejar horas (semana 11).

**Semana 10 · tablas**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | I | Una tabla a ojo | `shape`, `dtypes`, `head`, `isna().sum()`, `describe` |
| 02 | E | Leerla bien | `read_csv` con `dtype`, `parse_dates`, `na_values`; `read_parquet` |
| 03 | E | Filtrar y elegir | `loc`, máscaras, `isin`, `between`, `query` |
| 04 | P | `loc` contra `iloc` | el índice que no va de 0 a n |
| 05 | E | Columnas nuevas | `assign`, `np.where`, `map`, `.str` |
| 06 | B | La asignación que no cambió nada | asignación encadenada, copias |
| 07 | E | Agrupar | `groupby` con `agg` y nombres; `value_counts` |
| 08 | E | Ordenar y quitar repetidos | `sort_values`, `nlargest`, `drop_duplicates` |
| 09 | R | `object` donde esperabas número | `KeyError`, tipos mal leídos |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | Features por publicación | las features de un modelo de juguete de «¿la van a recategorizar?», separadas por fecha para que no se cuele el futuro |

**Semana 11 · unir, tiempo y forma**

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | Unir dos tablas | `merge`: `how`, `on`, `validate`, `indicator` |
| 02 | B | El merge que duplicó filas | una llave repetida |
| 03 | P | ¿Cuántas filas salen? | inner, left y outer con llaves repetidas y nulas |
| 04 | E | Fechas con zona | `to_datetime(utc=True)`, `dt.tz_convert`, `dt.floor` |
| 05 | E | Por día | `resample`, `Grouper` |
| 06 | E | La versión vigente | `merge_asof`: qué modelo estaba activo en cada predicción |
| 07 | E | Cambiar la forma | `pivot_table`, `melt`, `unstack` |
| 08 | E | Muchos archivos, una tabla | `concat`, `to_parquet` |
| 09 | R | Llaves que no casan | tipos distintos en el `merge`; con zona contra sin zona |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | El log de predicciones | limpiarlo, pasarlo a hora de Ciudad de México, unirle con `merge_asof` la versión del modelo vigente (el rollout cambia a mitad de semana) y las etiquetas de moderación que llegaron días después |

### Semana 12 · SQL (SQLite)

Las mismas tablas de las semanas de pandas, ahora en una base. Postgres queda como nota: el kit no lo instala.

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | I | Una base a ojo | `.tables`, `.schema`, `COUNT(*)`, `LIMIT` |
| 02 | E | Elegir filas | `SELECT`, `WHERE`, `ORDER BY`, `IN`, `BETWEEN`, `LIKE` |
| 03 | E | Agrupar | `GROUP BY`, `HAVING`, `COUNT(DISTINCT …)` |
| 04 | P | `NULL` no es igual a nada | `= NULL` contra `IS NULL`; `COUNT(col)` contra `COUNT(*)` |
| 05 | E | Unir | `INNER JOIN`, `LEFT JOIN`, y por qué se duplican filas |
| 06 | B | El `LEFT JOIN` que se volvió `INNER` | la condición en `WHERE` en vez de en `ON` |
| 07 | E | Exactitud por versión | `CASE WHEN`, promedios condicionales |
| 08 | E | Por pasos | subconsultas y `WITH` |
| 09 | E | La última predicción de cada publicación | funciones de ventana: `ROW_NUMBER`, `LAG`, `PARTITION BY` |
| 10 | E | Desde Python | `sqlite3` con parámetros `?` (nunca armar el SQL con f-strings); `pd.read_sql` |
| 11 | R | «no such column», «ambiguous column name» | leer el error de SQL |
| 12 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | El log, ahora en SQL | las preguntas del reto de la semana 11, con una vista de exactitud por día y por versión del modelo |

### Semana 13 · OpenCV y PIL

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | I | Una imagen a ojo | forma, `dtype`, modo; lo que da PIL y lo que da `cv2` |
| 02 | E | Leer y escribir | `cv2.imread` (devuelve `None` si falla), `imwrite`, `Image.open` |
| 03 | B | Los colores cambiados | BGR contra RGB |
| 04 | E | Cambiar el tamaño | interpolación, conservar la proporción, relleno (letterbox) |
| 05 | E | Recortar, rotar, voltear | y la foto acostada: `ImageOps.exif_transpose` |
| 06 | P | ¿Qué forma sale? | `resize` pide `(ancho, alto)`; `cvtColor` a gris |
| 07 | E | Un video, cuadro por cuadro | `VideoCapture`, `CAP_PROP_*`, saltar a un cuadro |
| 08 | E | Dibujar y guardar | `rectangle`, `putText`, calidad de JPEG |
| 09 | E | ¿Está oscura? | histograma y brillo |
| 10 | R | `NoneType` tres líneas después | el `imread` que falló sin avisar |
| 11 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | La hoja de contacto | cuadros clave de cada video y una hoja en PNG para revisar 50 videos de un vistazo |

### Semana 14 · Pruebas y evaluación

Las métricas enlazan a `aprendio` y `ruido` en vez de explicarse; el umbral de abstención es el 0.3 de Alba.

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | Tu primera prueba | `pytest`: `assert`, nombres, correr una sola |
| 02 | E | Muchos casos, una prueba | `parametrize` y los casos de la orilla |
| 03 | E | Archivos de prueba | fixtures y `tmp_path` |
| 04 | B | La prueba que siempre pasa | una prueba que no prueba nada |
| 05 | E | Errores y decimales | `pytest.raises`, `approx` |
| 06 | R | Parar y mirar | `breakpoint()`, `pdb`, un traceback largo |
| 07 | E | La matriz de confusión | a mano, con numpy o pandas |
| 08 | E | Por clase | precisión, recall, F1; macro contra micro |
| 09 | P | 95 % de exactitud | clases desbalanceadas |
| 10 | E | Abstenerse | el umbral 0.3: cobertura contra exactitud |
| 11 | E | ¿Qué tan seguro es ese número? | intervalo por bootstrap |
| 12 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | Evalúa el clasificador | matriz de confusión, métricas por clase, el umbral con abstención, intervalo por bootstrap; informe en una página |

### Semana 15 · Servir y operar

Docker y FastAPI enlazan a la estación Empaquetado y a sus hojas; aquí quedan los drills.

| # | Tipo | Ejercicio | Qué practica |
|---|---|---|---|
| 01 | E | Validar lo que llega | `pydantic`: tipos, límites, mensajes |
| 02 | E | Un endpoint | FastAPI: `/predict` y `/health`; `TestClient` |
| 03 | P | ¿Qué código HTTP sale? | 200, 404, 422, 500 |
| 04 | B | El modelo que se carga en cada request | cargar una vez, al arrancar |
| 05 | E | Un worker con reintentos | backoff, idempotencia |
| 06 | E | El Dockerfile de la API | capas, usuario sin root, `.dockerignore` |
| 07 | E | Dos servicios | `compose`, sin internet |
| 08 | R | El contenedor que no arranca | `docker logs`, el puerto, la ruta |
| 09 | E | Latencia y memoria | p50 y p95; perfilar la API |
| 10 | M | De memoria | la semana, sin hoja |
| Sáb | Reto | Proyecto final | videos subidos → inventario → cuadros → features → modelo de juguete → API con Docker, inspeccionado con `ver` en cada paso |

### Los retos del original, en su semana nueva

Los 13 retos del borrador original se conservan, reescritos para Alba **[decidido]**, y se suman 3 de terminal:

| Reto del original | Semana |
|---|---|
| 0 `ver` v0 | 5 |
| 1 el inventario de videos · 2 el inventario en paralelo | 6 · 7 |
| 3 clips alrededor de un reporte · 4 segmentos y su buscador | 3 · 4 (pasan de Python a bash y `jq`) |
| 5 la curva de movimiento · 6 revisión de calidad | 8 · 9 |
| 7 el log de predicciones · 8 features por publicación | 11 · 10 |
| 9 la hoja de contacto | 13 |
| 10 el log en SQL | 12 |
| 11 evalúa el clasificador | 14 |
| 12 proyecto final | 15 |
| nuevos: la entrega que nadie revisó · el parte de la semana · el trabajo de la noche | 0 · 1 · 2 |

## 7. Las hojas: una por tema, en orden **[v3]**

Nueve hojas rápidas en hojas.trueml.app. La portada las muestra en su propia sección, **«Entreno: una hoja por tema,
en orden»**, numeradas (`"entreno": N` en `sheets.json`; hecho el 2026-12-19). Todas con el formato de la de terminal:
salidas reales en Mac y en Ubuntu, pestañas, tarjetas numeradas, «Trampas que no truenan: ✖ así / ✔ así sí» y PDF A3.
Ninguna tarjeta es la respuesta de un ejercicio (regla 1 del `BRIEF.md` de cada hoja).

| N | id | Semanas | Pestañas | Estado |
|---|---|---|---|---|
| 1 | `terminal` | 0–1 | moverte · mirar · shell · find · grep · tuberías · salida · xargs · jq · trampas | **hecha**: 63 tarjetas, 9 trampas |
| 2 | `bash` | 2 | entorno · variables y comillas · scripts · repetir y decidir · procesos · permisos · red (`curl`, `ssh`, `rsync`) · la máquina (`nvidia-smi`, `free`, `top`) · trampas | fase 3 |
| 3 | `ffmpeg` | 3–4 | ffprobe · cortar · recodificar · tamaño y fps · cuadros y miniaturas · audio y streams · rotación y metadatos · segmentos · trampas | fases 5 y 6 |
| 4 | `python` | 5–7 | uv · pathlib · archivos (JSON, CSV) · colecciones · tiempo · subprocess · errores y logging · generadores y concurrencia · medir y perfilar · trampas | fases 7 a 9 |
| 5 | `numpy` | 8–9 | crear · rebanar · máscaras · ejes · broadcasting · tipos · formas · azar · guardar · trampas | fases 10 y 11 |
| 6 | `pandas` | 10–11 | leer · mirar · filtrar · columnas · agrupar · unir · tiempo · forma · guardar · trampas | fases 12 y 13 |
| 7 | `sql` | 12 | mirar · filtrar · agrupar · unir · `CASE` · `WITH` · ventanas · desde Python · trampas | fase 14 |
| 8 | `opencv` | 13 | leer y escribir · color · tamaño · geometría · video · dibujar · PIL · trampas | fase 15 |
| 9 | `pytest` | 14 | pruebas · casos · fixtures · errores · depurar · métricas · trampas | fase 16 |

**Terminal III va en su propia hoja, `bash`, no dentro de `terminal`.** La de terminal ya tiene 63 tarjetas en 10
pestañas; con scripts, procesos, permisos y red pasaría de 90, y dejaría de ser rápida. Además el tema cambia: la
primera es para mirar datos, la segunda para trabajar en una máquina. Las cinco tarjetas de `uv` y `pathlib` que traía
la hoja de terminal se quitaron (2026-12-19) y son el principio de la hoja `python`: su código está en el historial de
`apps/cheat-sheets/sheets/terminal/fuentes/generar.py`.

Las hojas de TrueML no se reescriben por alumno: la idea original de que «la hoja termina siendo tuya» se conserva
con un archivo local, `hojas/mis-tarjetas.md`, donde `entreno bitacora --tarjeta` agrega la tarjeta que te mordió.

## 8. `ver`

El alumno lo escribe en la **semana 5** **[v3]** (CSV y mp4), cuando ya sabe Python, y cada tema le agrega su formato
(`.parquet`, `.npy`/`.npz`, imágenes, `.json`/`.yaml`, `.sqlite`). El kit trae sus pruebas, no su código. La solución
de referencia va en `kits/entreno-solucion/` como todo lo demás. En las semanas 0 a 4 «ver los datos» se hace con lo
que cada semana enseña: `ls` y `head`, luego `grep` y `jq`, luego `ffprobe`.

## 9. El kit

```
kits/entreno/
  README.md · CLAUDE.md · BITACORA.md
  pyproject.toml · uv.lock
  entreno/                    # la CLI y la página local: hoy, inspeccionar, datos, revisar, predecir, bitacora, ui
  ejercicios/<nn>-<tema>/<nn>-<slug>/
    ENUNCIADO.md · datos.py · pruebas.py · preguntas.yaml · etiquetas
    con_bug.* (Encuentra el bug) · roto.* (Repara)
    solucion/                 # la del alumno; la CLI solo lee aquí
  mundo/                      # Alba en miniatura: videos de producto, publicaciones, log de predicciones
  ver/                        # vacío hasta la semana 5
  datos/                      # generados, en .gitignore
  taller/progreso.json        # lo que importa «Tu tablero»
  progreso.sqlite             # el historial completo
kits/entreno-solucion/        # la referencia de cada ejercicio, la de ver y probar.py
```

- El nombre de cada ejercicio (`06-find-pesados`) es único en todo el kit, porque `datos/` va por nombre; el número se
  repite entre semanas y la CLI lo resuelve primero en la semana abierta **[código]**.
- El id de un ejercicio es `<carpeta de la semana>/<nombre>`. Cuando un ejercicio cambia de semana, su id viejo se
  anota en `MOVIDOS` (`entreno/historial.py`) y el historial de la persona se pasa solo al id nuevo la siguiente vez
  que abre el kit **[código]**.
- `SEMANA_ABIERTA` vive en `entreno/acciones.py`; `ENTRENO_SEMANA_ABIERTA` la cambia para probar las semanas que
  siguen (lo usa `probar.py`).
- Los scripts que mueven o borran se prueban sobre una copia nueva de los datos (`ctx.copia()`), y
  `entreno datos <ej> --rehacer` deja como nuevos los datos de práctica.

Repetición espaciada: SM-2 simplificado por **etiqueta de concepto**, no por ejercicio **[original]**. Un fallo
adelanta el repaso de ese concepto; tres aciertos seguidos lo alejan. Solo entra un concepto ya practicado (decisión
13).

## 10. Fases **[v3]**

Cada fase cabe en una ventana de 5 horas y termina con merge a main, push y lo publicado verificado en vivo. **Una a
la vez** **[decidido]**; de la fase 3 en adelante esperan a que el dueño termine la semana 0.

**Windows en cada fase.** La sesión construye y prueba en la Mac y corre `probar.py` en Ubuntu 24.04 con Docker (las
herramientas de GNU). Lo que depende de WSL2 de verdad (`explorer.exe`, el disco de Windows, Docker Desktop) entra
como **[por medir]** en `docs/corridas-entreno-windows.md`, la hoja de corrida que el dueño ejecuta en su laptop.

| Fase | Qué | Estado |
|---|---|---|
| 0 | Respuestas del dueño y el plan v2 | hecha, 2026-12-18 |
| 1 | El kit con la CLI mínima y la semana 0 vieja; la página local `entreno ui`; la hoja `terminal` | hecha, 2026-12-18 |
| R | **El reorden**: este plan v3; la semana 0 rehecha como Terminal I (11 ejercicios, todos los tipos); los ejercicios de la semana vieja repartidos en `01-terminal-2` y `05-python`; el historial que se pasa solo; la hoja `terminal` con «Moverte» y la sección «Entreno» en la portada de las hojas | hecha, 2026-12-19 |
| — | **El dueño hace la semana 0**, en la Mac y en Windows, y se ajustan tamaño, tiempos y lo que truene en WSL2 | puede empezar ya |
| 2 | **Terminal II** completa (6 ejercicios nuevos y el reto, con su referencia) y lo que piden los repasos: SM-2 por concepto, `progreso`, `pista`, `abrir`. Tarjetas que falten en la hoja `terminal`, al final de su pestaña | sigue |
| 3 | **Terminal III** (10 ejercicios y el reto) y la hoja `bash`. Si no cabe: 3A ejercicios, 3B hoja | |
| 4 | La web: `/entreno/` en «Lo que viene» con `noindex`, una página por semana ya hecha (0 a 2), y la hoja de corrida de Windows completa | |
| 5 | **ffmpeg I** (semana 3) y la hoja `ffmpeg` con sus primeras pestañas | |
| 6 | **ffmpeg II** (semana 4) y el resto de la hoja | |
| 7 | **Python I** (semana 5: 5 ejercicios nuevos; los otros 5 y `ver` ya están) y la hoja `python` con uv, pathlib y archivos | |
| 8 | **Python II** (semana 6) y sus pestañas de la hoja | |
| 9 | **Python III** (semana 7) y las pestañas de concurrencia y perfilado | |
| 10 | **numpy I** (semana 8) y la hoja `numpy` | |
| 11 | **numpy II** (semana 9) y el resto de la hoja | |
| 12 | **pandas I** (semana 10) y la hoja `pandas` (el motor de la de VisionParos, con todo el contenido nuevo de Alba) | |
| 13 | **pandas II** (semana 11) y el resto de la hoja | |
| 14 | **SQL** (semana 12) y la hoja `sql` | |
| 15 | **OpenCV y PIL** (semana 13) y la hoja `opencv` | |
| 16 | **Pruebas y evaluación** (semana 14) y la hoja `pytest` | |
| 17 | **Servir y operar** (semana 15) y el proyecto final, con Docker Desktop en los dos sistemas | |
| 18 | «Tu tablero» lee el progreso de Entreno, la portada del Dojo lo ofrece, sale de «Lo que viene» y se quita el `noindex` | |
| 19 | Revisión final: hechos (flags de ffmpeg, versiones), explicaciones desde cero, nada que se parezca a VisionParos, celular y tablet, enlaces a Sensei y a cada tarjeta, y la hoja de corrida de Windows de punta a punta | |

Cada fase de una semana hace lo mismo: los ejercicios con sus pruebas (3 semillas), la referencia en
`kits/entreno-solucion/`, la sección de esa semana en `probar.py` (que termina en **TODO BIEN** en la Mac y en
Ubuntu), las tarjetas de la hoja con sus enlaces desde cada ENUNCIADO, `SEMANAS` y `README.md` al día, y la copia del
dueño (`~/entreno`) actualizada sin tocar sus `solucion/`, su bitácora ni su progreso.

## 11. Lo que contestó el dueño

**2026-12-18.**

1. **¿Dojo o app aparte?** Dojo: sección `/entreno/`.
2. **¿Qué mundo?** Que nada se parezca a VisionParos y que sirva para un puesto de ML/AI en la industria. Se usa
   Alba (sección 4); la regla de parecido va al principio de este documento y se revisa en la fase 19.
3. **¿Esperar la semana 0 antes de la fase 3?** Sí.
4. **¿Rutina personal aparte?** No hay: este plan reemplaza al borrador de VisionParos y el dueño usa el kit público.
5. **¿Mac o Windows?** Los dos: Windows por WSL2 (decisión 4).

**2026-12-19, el reorden.** Al llegar al ejercicio 02 de la semana 0 (pathlib) el dueño se topó con una librería que
no conocía, en una semana que también traía `uv`, `find`, `grep`, `jq` y `xargs`, y lo sintió desordenado. Pidió:

6. **Un tema a la vez, en orden, con lo que cada tema necesita antes.** Aceptó el orden terminal → ffmpeg → Python →
   numpy → pandas → lo demás, y dejó el orden fino a criterio de quien lo construye («tú dale el orden que mejor
   consideres, pero que esté más ordenado»). De ahí salen la regla del orden y las decisiones 13 a 16.
7. **Una hoja rápida pero completa por tema**, para guiarse cuando no conoce una librería o un comando, y **las hojas
   ordenadas**: una de terminal, una de cada librería (decisión 6 y sección 7).
8. **Arreglar la semana 0 con el plan nuevo** (fase R).

**Aprobado por el dueño el 2026-12-19** («Sí, así»): SQL antes que OpenCV (decisión 14), las 16 semanas (decisión 15) y
que Terminal III tenga su propia hoja `bash` (sección 7). Antes de seguir con la fase 2 quiere hacer la semana 0 y
revisarla: lo que encuentre al hacerla se arregla primero.

> Las dos secciones que siguen son el registro de la fase 1, del 2026-12-18. Describen la semana 0 **vieja**
> («Arranque: uv, pathlib y la terminal», carpeta `00-arranque/`), que el reorden del 2026-12-19 repartió en tres
> semanas. Lo que vale hoy está en «Entreno, el reorden: lo que quedó», al final.

## Entreno fase 1: lo que quedó (2026-12-18)

**Hecho.** El kit `apps/taller-ai/kits/entreno/` con la semana 0 completa, sin página web:

- La CLI `entreno` (uv + typer + rich): `hoy`, `inspeccionar` (preguntas con respuesta exacta por semilla, 2
  intentos), `revisar` (3 semillas, cada una en su proceso; dice qué salió y qué se esperaba; rechaza nombres como
  `t`, `d`, `df2`, `tmp`), `predecir` (tapa la salida, guarda aciertos y racha), `bitacora`, y además `datos <ej>`
  (los datos de un ejercicio para probar a mano) y `mundo`. `pista`, `abrir` y `progreso` existen pero solo avisan que
  llegan después; la tabla `repasos` del SM-2 ya está en `progreso.sqlite`, vacía. Historial en `progreso.sqlite` y
  resumen en `taller/progreso.json` (semana, ejercicios, racha, aciertos por concepto, bitácora).
- `mundo/` se genera en la máquina con semilla 2026: 2,000 publicaciones (CSV y Parquet), una semana del log del
  clasificador (dos versiones del modelo, 504 y 429 con `null`) y ≈ 15 videos de producto reales hechos con ffmpeg
  (rotación ±90 en el display matrix, alguno sin audio, alguno sin hora de grabación, uno con espacio en el nombre).
- 10 ejercicios en `ejercicios/00-arranque/`: 5 Escribe (02 pathlib, 04 find, 05 grep, 07 jq, 10 json), 2
  Inspecciona (01 uv.lock, 03 CSV), 1 Predice (06, nueve comandos), 2 Encuentra el bug (08 pathlib, 09 xargs), más el
  reto `sab-ver` (`ver` v0: CSV y mp4, el kit trae sus pruebas, no su código). Repara y De memoria no entran en la
  semana 0.
- `kits/entreno-solucion/`: la referencia y `probar.py`, que en una copia limpia comprueba que todo falla con
  `solucion/` vacía, que `con_bug.*` falla, que la referencia pasa con 3 semillas, que `inspeccionar` y `predecir`
  van de punta a punta, y que las respuestas exactas cuadran con `wc`, `grep`, `du` y `ffprobe` de la máquina.
  Resultado en la Mac: **TODO BIEN**.
- El hecho `videos_producto` en `apps/sensei/content/empresa.json` (grupo «otros sistemas»).
- El build del Dojo no cambió (mismo BUILD `d095b6ffd4a0`, 0 zips de entreno) y `check.mjs` pasa.

**Para empezar la semana 0 en la Mac** (copia el kit fuera del repo para que tus soluciones y tu progreso no
aparezcan en git):

```bash
cd ~/Documents/ML_from_scratch && git pull
cp -R apps/taller-ai/kits/entreno ~/entreno && cd ~/entreno
brew install uv ffmpeg jq
uv run entreno hoy
```

**Para empezar en Windows** (dentro de WSL2). En PowerShell como administrador, una vez: `wsl --install -d Ubuntu-24.04`.
Luego, en Ubuntu:

```bash
sudo apt-get update && sudo apt-get install -y git
git clone --depth 1 --filter=blob:none --sparse https://github.com/ErikPalacios/ML_from_scratch.git ~/trueml
cd ~/trueml && git sparse-checkout set apps/taller-ai/kits/entreno apps/taller-ai/kits/entreno-solucion
cp -r apps/taller-ai/kits/entreno ~/entreno && cd ~/entreno
bash instalar-wsl.sh && source ~/.bashrc
uv run entreno hoy
```

Y, para medir WSL2: `cd ~/trueml/apps/taller-ai && python3 kits/entreno-solucion/probar.py` (≈ 1–2 min), con lo que
salga anotado en `docs/corridas-entreno-windows.md`.

**Pendiente.**

- Windows/WSL2 sin correr: todo `docs/corridas-entreno-windows.md` está **[por medir]** (ffmpeg 6.1 de Ubuntu,
  `-display_rotation`, `find`/`du` de GNU, tiempos del primer `uv run`).
- El ffmpeg de Homebrew (9.1) no trae `drawtext`: en la Mac los videos salen sin el id de la publicación escrito
  encima (no afecta ningún ejercicio).
- Una predicción de `find -size -1k` se quitó porque la `find` de la Mac y la de Linux redondean distinto.
- Cuando salga la semana 1, la copia en `~/entreno` se actualiza sin pisar tus `solucion/`, `ver/` ni el progreso (la
  fase 2 trae el comando o el `rsync` exacto).
- Fase 2: SM-2 por concepto, `progreso`, `pista`, `abrir`, la hoja `terminal`, `/entreno/` en «Lo que viene» con
  `noindex`, `/entreno/arranque/` y la hoja de corrida de Windows completa.

## Entreno fase 1: la página local `entreno ui` (2026-12-18)

El dueño pidió una interfaz «aunque sea sencilla, para entenderle rápido». **Decisión:** es una página **local, dentro
del kit**, no la web pública. La web de Entreno en el Dojo (`/entreno/`, `/entreno/arranque/`) sigue en la fase 2.

- `uv run entreno ui` levanta un servidor de la biblioteca estándar de Python (`http.server`), sin dependencias nuevas,
  sin internet y solo en `127.0.0.1` (puerto 8765, o el siguiente libre). Abre el navegador con `open` en la Mac,
  `wslview` o `explorer.exe` en WSL2; si no puede, imprime la dirección. `--sin-navegador` y `--puerto` para lo demás.
- Una sola página con el diseño Dojo (`tokens.css`, `dojo.css` y la T de `trueml-mark.js` copiados a
  `entreno/pagina/` para que funcione sin conexión), clara en el celular: la semana con el estado de cada ejercicio
  (pendiente, pasó, falló) y «Para hoy» resaltado, la tarjeta «Cómo funciona un día», y por ejercicio su
  `ENUNCIADO.md`, la ruta de `solucion/`, «Abrir en VS Code» (`code <kit> <ENUNCIADO.md>`) y los paneles
  Inspeccionar, Revisar (cada check con ✓/✖ y su mensaje, por semilla), Predecir (con racha) y Bitácora.
- La lógica se sacó de `cli.py` a `entreno/acciones.py`: la usan la terminal y la página, así que escriben el mismo
  `progreso.sqlite`, `taller/progreso.json` y `BITACORA.md`. La CLI se comporta igual que antes.
- Seguridad: la página trae un token nuevo en cada arranque y la API no contesta sin él (otra página abierta en el
  navegador no puede pedirle que corra cosas); además rechaza cualquier `Host` que no sea `127.0.0.1` o `localhost`
  (contra *DNS rebinding*). No enseña soluciones ni abre `entreno-solucion`.
- `probar.py` suma la sección 7: arranca `entreno ui` en un puerto libre y comprueba por HTTP la página, la API sin
  token o con otro Host (403), revisar (pasa y falla), inspeccionar (intento malo, todas bien), predecir y bitácora.
- Pendiente: probarla en WSL2 (que `wslview`/`explorer.exe` abran el navegador de Windows y que la página cargue
  desde Windows en `127.0.0.1`, que WSL2 reenvía), anotado en `docs/corridas-entreno-windows.md`.

## Entreno, el reorden: lo que quedó (2026-12-19)

**Hecho.**

- **Este plan v3**: el orden nuevo, la lista de ejercicios de cada semana, los 13 retos en su semana, las nueve hojas
  en orden y las fases.
- **La semana 0 es Terminal I** (`ejercicios/00-terminal-1/`): 10 ejercicios y el reto, sin Python. 2 Inspecciona
  (01, 03), 4 Escribe (04, 05, 06, 08), 1 Predice (02, con 8 comandos; hay 13 predicciones más repartidas en otros seis ejercicios), 1 Encuentra el
  bug (07), 1 Repara (09, tipo nuevo: parte de `roto.sh`) y 1 De memoria (10, tipo nuevo). El reto del sábado es «La
  entrega que nadie revisó»: `informe.sh` y `limpiar.sh`. De la semana vieja se reusaron `03-csv-a-ojo` (reescrito sin
  pandas ni Parquet) y `find-pesados` (ahora 06).
- **Lo demás de la semana vieja se movió, no se borró**: `grep-504`, `predice-tuberias` (antes `predice-terminal`),
  `jq-baja-confianza` y `bug-xargs` a `01-terminal-2/`; `uv-lock`, `pathlib-videos`, `bug-por-publicacion`,
  `resumen-subidas` y `sab-ver` a `05-python/`. Siguen pasando con su referencia.
- **El historial no se pierde**: `historial.conectar()` pasa una sola vez cada id viejo a su id nuevo (`MOVIDOS`). Los
  intentos del dueño en `00-arranque/01-uv-lock` cuentan ahora como `05-python/01-uv-lock`.
- **La CLI y la página local** solo abren la semana 0, dicen el título de cada semana (`catalogo.SEMANAS`), enseñan
  `roto.*` como archivo de partida y aceptan `entreno datos <ej> --rehacer`. `Ctx` ganó `copia()`, `comandos()` y
  `linea()` para probar scripts que mueven o borran y archivos de un comando por línea.
- **`probar.py`** cubre la semana 0 como la ve la persona y, con todas las semanas abiertas, lo movido a las semanas 1
  y 5, la migración del historial y que el README no traiga comandos con comentario al final. **TODO BIEN** en la Mac
  (zsh, BSD) y en Ubuntu 24.04 con Docker (bash, GNU findutils 4.9, ffmpeg 6.1).
- **El README del kit** ya no trae bloques con `# comentario` al final de la línea (en `zsh` interactivo ese `#` no es
  comentario y rompía el comando copiado).
- **La hoja `terminal`** (hojas.trueml.app/terminal/): 63 tarjetas en 10 pestañas. Pestaña nueva «Moverte» (10
  tarjetas: `pwd`, `cd`, rutas, `ls -l`, `-a`, `-t`, `mkdir -p`, `cp -R`, `mv`, `rm -r`), y `less`, `df`, `[ ]`,
  `find -size`, `-iname`, `!` y `-empty -delete`, más la trampa 9 (`find -size -1k` da cosas distintas en la Mac y en
  Linux, con las dos salidas reales). Salió la pestaña de `uv` y `pathlib`. Cada ENUNCIADO de la semana 0 enlaza a
  sus tarjetas.
- **La portada de las hojas** tiene la sección «Entreno: una hoja por tema, en orden».

**Hechos comprobados al construir** (en la documentación o corriéndolos en las dos máquinas):

- `cp -R carpeta/ destino` en macOS copia el contenido, no la carpeta (`man cp`); en GNU copia la carpeta. Los
  ejercicios y la hoja lo escriben sin diagonal.
- `find -size -1k`: GNU redondea el tamaño hacia arriba a la unidad y solo encuentra archivos vacíos; BSD compara los
  bytes. Con `c` (bytes) dan lo mismo. `-size +500k` sí coincide en las dos.
- `ls -l` enseña el nombre de usuario: la hoja usa `ls -ln`. El total de `ls -l` va en bloques de 512 bytes en la Mac
  y de 1 KB en Linux.
- `du` da KB distintos en APFS y en ext4 para los mismos archivos: las pruebas comparan contra el `du` de la máquina.

**Para seguir la semana 0** (el dueño ya tiene `~/entreno` actualizado): cierra la página local si la tienes abierta
y vuelve a correr

```bash
cd ~/entreno
```

```bash
uv run entreno ui
```

**Pendiente.**

- Windows/WSL2 de verdad sigue **[por medir]** (`docs/corridas-entreno-windows.md`).
- La web pública `/entreno/` no existe todavía (fase 4).
- Fase 2: Terminal II completa y los repasos.
