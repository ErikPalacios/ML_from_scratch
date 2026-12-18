# Plan: «Entreno», el gimnasio diario de programación del Dojo

Versión 1, del 2026-12-18. **Borrador: espera las respuestas del dueño (sección 11).** Sale del plan personal
`docs/entreno/PLAN.md` de VisionParos (rama `algorithms-learning-vs-coding`), revisado el 2026-12-18 para volverlo
parte de TrueML. La idea, los tipos de ejercicio, los módulos y `ver` son los mismos; cambia dónde vive, para quién
está escrito y cómo se entrega.

Marcas en este documento: **[código]** visto en el repo el 2026-12-18 · **[original]** viene tal cual del plan de
VisionParos · **[supuesto]** decisión de diseño que el dueño puede cambiar · **[por verificar]** versión, flag o cifra
que se confirma con su fuente en la fase que la usa · **[por medir]** sale de correrlo en la Mac.

**Regla de nombres.** Nada de lo que ve el alumno dice VisionParos, «la planta», el nombre del dueño ni algo de su
trabajo. Los datos son sintéticos y la empresa es ficticia (sección 4). Las páginas le hablan al alumno de «tú».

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
- **Las hojas** (hojas.trueml.app, `apps/cheat-sheets`) **[código]**: nueve hojas (`estimaciones`, `docker`,
  `kubernetes`, `recorrido`, `git`, `triton`, `gateway`, `prometheus`, `vllm`), cada una en `sheets/<id>/` con su
  generador en `fuentes/`, declarada en `sheets.json`. El build les pega el diseño TrueML, así que un generador que
  escupe HTML propio sigue sirviendo. Ya existen las de **Docker** y **gateway** (FastAPI en producción).
- **La hoja de pandas de VisionParos** (`dojo/hojas/pandas/generar.py`, 976 líneas) **[código]**: corre el código de
  cada tarjeta y pega la salida real. Sus datos son inventados (`M1`, `M2`, paros de 6 filas), pero el dominio son
  paros de máquinas con causas y «chokotei». Se porta a la empresa ficticia antes de publicarse (fase 6).
- **La teoría ya está en Sensei** **[código]**. Entreno no la repite: cada módulo enlaza a su lección.

| Módulo | Lección de Sensei que es su teoría |
|---|---|
| 0 Arranque | «La terminal y la shell» (`terminal`), «Python, paquetes y entornos» (`python-ecosistema`, explica `uv`) |
| 1–2 Python de proyecto | `python-ecosistema`, «Tiempo, hashes e identificadores» (`tiempo-hash`, zonas horarias), «Archivos y formatos» (`formatos`) |
| 3–4 ffmpeg | «Una foto, vista por un modelo» (`imagenes`) para cuadros; el resto no tiene lección hoy |
| 5–6 numpy | «Cómo guarda números una computadora» (`numeros-maquina`, `uint8`), `imagenes` |
| 7–8 pandas | `formatos`, `tiempo-hash` |
| 9 OpenCV + PIL | `imagenes` |
| 10 SQL | «Bases de datos: tablas, SQL y llave-valor» (`bases-de-datos`) |
| 11 Depuración y evaluación | «Pruebas y CI/CD» (`pruebas-ci`), «¿Aprendió de verdad?» (`aprendio`, matriz de confusión), «Ruido, muestras y pruebas A/B» (`ruido`, bootstrap) |
| 12 Servir y operar | La estación Empaquetado del Dojo, las hojas de Docker y del gateway |

## 2. La meta

Una sección nueva del Dojo, **dojo.trueml.app/entreno/**, con un kit único que instalas una vez y usas 25–30 minutos
al día, lunes a viernes, durante 12 semanas. No es un curso: cada día tecleas, predices, inspeccionas datos y
rompes cosas **[original]**. Las estaciones del Dojo te enseñan a armar un sistema; Entreno te deja la mano suelta
para escribir el código de todos los días (pathlib, ffmpeg, numpy, pandas, SQL, pytest) sin buscar cada línea.

Tres ideas que la sostienen **[original]**:

1. **Ver los datos va primero.** Cada ejercicio abre inspeccionando su archivo, con `ver`, una herramienta que el
   alumno escribe en la semana 0 y va creciendo hasta el final.
2. **Predecir antes de correr.** La app no muestra la salida hasta que escribes la tuya, y guarda la racha.
3. **Lo que se toca una vez se olvida.** Repetición espaciada por concepto (1, 3, 7 y 21 días), con datos nuevos en
   cada repaso.

## 3. Decisiones

1. **Vive en el Dojo como sección propia, no como app ni como rama.** `/entreno/` (portada de la sección) y
   `/entreno/<modulo>/` (una página por módulo). Comparte diseño, tablero y kits con el Dojo, sin tocar el esquema de
   `ramas.json`. La portada del Dojo la ofrece en un bloque aparte, «Entreno diario», no entre los entrenamientos.
   **[supuesto]**
2. **Un solo kit, `kits/entreno/`, que crece por módulos.** La repetición espaciada cruza módulos (un repaso de
   `merge_asof` puede caer en la semana de SQL), así que todo va en una sola CLI con un solo historial. Cada fase le
   agrega su módulo. La referencia de Claude para armar las pruebas sale en `kits/entreno-solucion/`, como en las
   estaciones; el `CLAUDE.md` del kit prohíbe abrirla salvo que el alumno lo pida. **[supuesto]**
3. **Sí tiene dependencias, a diferencia de los demás kits.** Se instala con `uv` (que es justo lo primero que enseña
   la semana 0) y `brew install ffmpeg`. Dependencias **[original]**: numpy, pandas, pyarrow,
   opencv-python-headless, pillow, rich, typer; el módulo 12 agrega fastapi, pydantic y uvicorn. Versiones fijadas en
   el lock **[por verificar]**. Corre en Mac; Linux probablemente sí, Windows no se promete **[supuesto]**.
4. **Las semanas se abren una a la vez en la CLI, no en la web.** Todo el contenido se publica completo, pero
   `entreno hoy` solo ofrece la semana en curso y la siguiente se abre al terminar la actual (o con
   `entreno abrir <semana>`, que queda anotado). Así se conserva el «no ves la siguiente hasta terminar» del plan
   original sin que Claude entregue cada lunes.
5. **Cada módulo tiene su hoja en hojas.trueml.app**, no dentro del Dojo. Ocho hojas nuevas (sección 7). Su motor es
   el de la hoja de pandas de VisionParos (corre el código y pega la salida real) y el diseño lo pone el build de
   `apps/cheat-sheets`. El módulo 12 no tiene hoja propia: usa las de Docker y gateway que ya existen, más unas
   tarjetas de perfilado en la hoja de Python.
6. **No duplicar.** Lo que ya enseña otra parte de TrueML se enlaza y aquí quedan solo los drills: la teoría en
   Sensei (tabla de la sección 1), Docker y FastAPI en la estación Empaquetado y sus hojas, las métricas en `aprendio`.
7. **Explicar desde cero sin volverlo curso.** El plan original dice «nada de teoría que no se use al día
   siguiente»; TrueML pide definir cada concepto antes de usarlo. Las dos se cumplen así: el enunciado define en una
   línea cada término nuevo (con su nombre en inglés) y enlaza a la tarjeta de la hoja y a la lección de Sensei; la
   pista (`entreno pista`) dice qué función usar. **[supuesto]**
8. **Claude Code construye el gimnasio, el alumno teclea todas las soluciones.** Igual que en el original, ahora
   escrito en el `CLAUDE.md` del kit: Claude puede explicar, dar la pista o revisar como en un PR (🔴 🟡 💬), pero no
   escribe la solución salvo que el alumno lo pida en el chat. **[original]**
9. **El progreso va al tablero con su propia forma.** `taller/progreso.json` del kit guarda la semana actual, rachas
   de predicción y aciertos por concepto. «Tu tablero» aprende a leer ese formato y lo muestra en una sección
   «Entreno» aparte de las estaciones (fase 11). El historial completo se queda en `progreso.sqlite`, en la Mac.
10. **Datos sintéticos siempre, con semilla** **[original]**: mp4 hechos con ffmpeg (`testsrc`, `drawbox`, un reloj
    en los metadatos), CSV inventados, tablas en SQLite. Nada se baja de internet.
11. **No se anuncia hasta que el dueño haga la semana 0.** Las fases 1 y 2 se publican, pero la sección queda en «Lo
    que viene» y con `noindex` hasta que el dueño confirme que los 30 minutos y el tamaño de los ejercicios
    funcionan, el ajuste que pide el §9 del plan original. **[supuesto]**

## 4. La empresa ficticia

Los ejercicios necesitan un mundo con video, tablas de eventos y horas, que es lo que hace que ffmpeg, `merge_asof` y
las zonas horarias importen. **[supuesto]**: **una fábrica ficticia de envases**, con 4 líneas de producción, una
cámara por línea grabando a un NVR en trozos de 10 minutos, un CSV de ciclos por máquina y un registro de paros.
Todo lo genera `mundo/` con semilla.

Por qué una fábrica y no el marketplace del tronco: el marketplace no tiene video continuo ni horas que alinear.
Por qué no el dominio de VisionParos tal cual: es el problema del trabajo del dueño. La fábrica es genérica (envases,
no la industria del dueño), sus nombres son inventados y nada sale de datos reales. El dueño confirma (sección 11).

## 5. Cómo se ve un día **[original]**

| Minutos | Qué | Comando |
|---|---|---|
| 5 | **Repaso**: un ejercicio de hace 1, 3, 7 o 21 días, mismo concepto, otra semilla | `entreno hoy` lo elige |
| 3 | **Mira los datos** del reto con `ver` y contesta 2–3 preguntas | `entreno inspeccionar` |
| 15 | **Reto**: escribe la función o el comando; las pruebas dicen si está bien | `entreno revisar` |
| 2 | **Predice** antes de correr cada prueba | `entreno predecir` |
| 3 | **Bitácora**: una línea de qué te costó | `entreno bitacora` |

Sábado (45 min): un reto largo que junta la semana. Domingo nada. Después de las 12 semanas, modo mantenimiento:
solo repasos (10 min al día) y un reto los sábados.

Tipos de ejercicio y proporción, sin cambios **[original]**: Escribe 40 % · Inspecciona 20 % · Encuentra el bug 15 % ·
Predice 15 % · Repara y De memoria 10 %. Las pruebas corren con 3 semillas, una nueva en cada repaso, y rechazan
nombres como `t`, `d`, `df2` o `tmp`.

## 6. Módulos

Los mismos 13 del plan original **[original]**, en el mismo orden, con estos cambios:

| Sem. | Módulo | Ej. | Cambio para TrueML |
|---|---|---|---|
| 0 | Arranque: `uv`, `pathlib`, terminal, `ver` v0 | 10 | Ninguno |
| 1–2 | Python de proyecto | 25 | Suma tarjetas de `timeit`/`cProfile` (salen del módulo 12) |
| 3–4 | ffmpeg / ffprobe | 22 | El NVR y las horas son de la fábrica ficticia |
| 5–6 | numpy | 25 | Ninguno |
| 7–8 | pandas | 25 | Los datos de la hoja y de los ejercicios pasan a la fábrica ficticia |
| 9 | OpenCV + PIL | 15 | Ninguno |
| 10 | SQL (SQLite) | 15 | Postgres queda como nota: el kit no lo instala |
| 11 | Depuración, pruebas y evaluación | 20 | Las métricas enlazan a `aprendio` y `ruido` en vez de explicarse |
| 12 | Servir y operar | 18 | Docker y FastAPI enlazan a Empaquetado y sus hojas; quedan los drills (pydantic, el worker con reintentos, `compose` sin internet, perfilar memoria) |

Total ≈ 175 ejercicios más los repasos. Fuera a propósito, igual que el original: git, matemática de modelos,
frameworks de deep learning y scikit-learn como API.

Retos del sábado: los 13 del original, con «paros», «ciclos» y «turnos» de la fábrica ficticia. El proyecto final
(semana 12) queda igual: mp4 → inventario → clips → features → modelo de juguete → API con Docker, inspeccionado con
`ver` en cada paso.

## 7. Las hojas nuevas

Ocho, en hojas.trueml.app, cada una con salidas reales, pestañas, tarjetas numeradas, la sección de trampas
«✖ así / ✔ así sí» y versión para imprimir **[original]**. Las de ffmpeg y terminal corren sus comandos sobre
archivos del `mundo/` y pegan la salida.

| id | Hoja | Módulo |
|---|---|---|
| `terminal` | Terminal: `find`, `grep`, pipes, `jq`, `xargs` | 0 |
| `python` | Python de proyecto (+ perfilado) | 1–2, 12 |
| `ffmpeg` | ffmpeg / ffprobe | 3–4 |
| `numpy` | numpy | 5–6 |
| `pandas` | pandas (la de VisionParos, portada a la fábrica ficticia) | 7–8 |
| `opencv` | OpenCV + PIL | 9 |
| `sql` | SQL | 10 |
| `pytest` | pytest + métricas de clasificación | 11 |

Las hojas de TrueML no se reescriben por alumno: la idea original de que «la hoja termina siendo tuya» se conserva
con un archivo local, `hojas/mis-tarjetas.md`, donde `entreno bitacora --tarjeta` agrega la tarjeta que te mordió
(Claude Code la corre y pega su salida). Los ejercicios Predice salen de las tarjetas de la hoja pública: la CLI
muestra el código, tapa la salida y la destapa cuando escribes la tuya.

## 8. `ver`

Sin cambios **[original]**: el alumno lo escribe en la semana 0 (CSV y mp4) y cada módulo le agrega su formato
(`.parquet`, `.npy`/`.npz`, imágenes, `.json`/`.yaml`, `.sqlite`). El kit trae sus pruebas, no su código. La
solución de referencia va en `kits/entreno-solucion/` como todo lo demás.

## 9. El kit

```
kits/entreno/
  README.md · CLAUDE.md · BITACORA.md
  pyproject.toml · uv.lock
  entreno/                    # la CLI: hoy, revisar, predecir, inspeccionar, pista, abrir, progreso, bitacora
  ejercicios/<modulo>/<nn>-<slug>/
    ENUNCIADO.md · datos.py · pruebas.py · preguntas.yaml · etiquetas
    solucion/                 # la del alumno; la CLI solo lee aquí
  mundo/                      # la fábrica ficticia: mp4 con ffmpeg, CSV de ciclos y paros, tablas
  ver/                        # vacío al empezar: es el primer reto
  hojas/mis-tarjetas.md
  datos/                      # generados, en .gitignore
  taller/progreso.json        # lo que importa «Tu tablero»
  progreso.sqlite             # el historial completo
kits/entreno-solucion/        # referencia de cada ejercicio y de ver
```

Repetición espaciada: SM-2 simplificado por **etiqueta de concepto**, no por ejercicio **[original]**. Un fallo
adelanta el repaso de ese concepto; tres aciertos seguidos lo alejan.

## 10. Fases

Cada fase cabe en una ventana de 5 horas: un módulo, sus ejercicios, su reto del sábado, su hoja y su página.
Termina con merge a main, push y la página verificada en vivo. **Una a la vez**; las fases 3 en adelante esperan a
que el dueño termine la semana 0.

| Fase | Qué |
|---|---|
| 0 | Respuestas del dueño (sección 11) y el ajuste de este plan |
| 1 | La CLI completa (`hoy`, `revisar` con 3 semillas, `predecir`, `inspeccionar`, `pista`, `abrir`, `progreso`, `bitacora`), el SM-2 por concepto, el `mundo/` de la fábrica, `CLAUDE.md` y el armazón de `/entreno/` en «Lo que viene» |
| 2 | Semana 0: 10 ejercicios, el reto `ver` v0, la hoja `terminal` y la página `/entreno/arranque/` |
| — | **El dueño hace la semana 0** y se ajustan tamaño y tiempos |
| 3 | Python de proyecto (25 ejercicios, 2 retos, hoja `python`) |
| 4 | ffmpeg / ffprobe (22, 2 retos, hoja `ffmpeg`); si no cabe, se parte en ejercicios (4A) y hoja (4B) |
| 5 | numpy (25, 2 retos, hoja `numpy`) |
| 6 | pandas (25, 2 retos, la hoja `pandas` portada a la fábrica ficticia) |
| 7 | OpenCV + PIL (15, reto, hoja `opencv`) |
| 8 | SQL (15, reto, hoja `sql`) |
| 9 | Depuración, pruebas y evaluación (20, reto, hoja `pytest`) |
| 10 | Servir y operar (18, el proyecto final) |
| 11 | «Tu tablero» lee el progreso de Entreno, la portada del Dojo lo ofrece, sale de «Lo que viene» y se quita el `noindex` |
| 12 | Revisión final: hechos (flags de ffmpeg, versiones), explicaciones desde cero, celular y tablet, enlaces a Sensei y a las hojas |

## 11. Preguntas para el dueño

1. ¿La sección va en el Dojo (`/entreno/`), o prefieres una app aparte (`entreno.trueml.app`)? Mi recomendación: el
   Dojo.
2. ¿La fábrica ficticia de envases te sirve como mundo, o prefieres otro? ¿Hay algo de VisionParos que no deba
   parecerse ni de lejos (nombres de causas, formato del CSV de ciclos, el NVR)?
3. ¿Esperamos a que hagas la semana 0 antes de seguir con la fase 3, como pide tu plan, o se encadenan todas?
4. ¿El plan original de VisionParos se queda como tu rutina personal, o este lo reemplaza y tú usas el kit público?
5. ¿Mac solamente, o hay que probarlo también en tu Windows con la RTX 2060?
