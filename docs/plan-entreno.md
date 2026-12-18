# Plan: «Entreno», el gimnasio diario de programación del Dojo

Versión 2, del 2026-12-18. **Aprobado el 2026-12-18**: el dueño contestó las 5 preguntas (sección 11). Las fases van
**una a la vez**. Sale del borrador `docs/entreno/PLAN.md` de VisionParos (rama `algorithms-learning-vs-coding`),
revisado el 2026-12-18 para volverlo parte de TrueML. Este documento lo reemplaza: no hay una rutina personal aparte,
el dueño usa el mismo kit público. La idea, los tipos de ejercicio, los módulos y `ver` son los mismos; cambian dónde
vive, el mundo de los datos, para quién está escrito y cómo se entrega.

Marcas en este documento: **[código]** visto en el repo el 2026-12-18 · **[original]** viene tal cual del borrador de
VisionParos · **[supuesto]** decisión de diseño que el dueño puede cambiar · **[por verificar]** versión, flag o cifra
que se confirma con su fuente en la fase que la usa · **[por medir]** sale de correrlo en la Mac o en Windows ·
**[decidido]** lo contestó el dueño el 2026-12-18.

**Regla de nombres y de parecido.** Nada de lo que ve el alumno dice VisionParos, el nombre del dueño ni algo de su
trabajo, **y nada se le parece** **[decidido]**: ni fábricas, ni líneas de producción, ni máquinas, paros, ciclos,
turnos, cámaras fijas, NVR, «cámara congelada» o «cámara tapada». El mundo es Alba, la empresa ficticia de Sensei
(sección 4), y el alumno se entrena para un puesto de ML/AI engineer en una empresa de producto. Las páginas le hablan
de «tú».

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
   **[decidido]**
2. **Un solo kit, `kits/entreno/`, que crece por módulos.** La repetición espaciada cruza módulos (un repaso de
   `merge_asof` puede caer en la semana de SQL), así que todo va en una sola CLI con un solo historial. Cada fase le
   agrega su módulo. La referencia de Claude para armar las pruebas sale en `kits/entreno-solucion/`, como en las
   estaciones; el `CLAUDE.md` del kit prohíbe abrirla salvo que el alumno lo pida. **[supuesto]**
3. **Sí tiene dependencias, a diferencia de los demás kits.** Se instala con `uv` (que es justo lo primero que enseña
   la semana 0) y `brew install ffmpeg`. Dependencias **[original]**: numpy, pandas, pyarrow,
   opencv-python-headless, pillow, rich, typer; el módulo 12 agrega fastapi, pydantic y uvicorn. Versiones fijadas en
   el lock **[por verificar]**.
4. **Mac y Windows, los dos probados** **[decidido]**. En Windows el kit corre **dentro de WSL2 (Ubuntu)**, no en
   PowerShell: el módulo 0 enseña `find`, `grep`, pipes y `xargs`, y así los comandos, las rutas y las salidas de las
   hojas son las mismas en las dos máquinas. El arranque para Windows instala WSL2, `uv` y ffmpeg con un script, y
   enlaza a la estación `/gpu-casa/entorno/` para quien quiera Docker con GPU. Diferencias que hay que cuidar
   **[por verificar]**: la carpeta del kit va en el disco de Linux (`~/`), no en `/mnt/c` (lento y con permisos raros);
   `ver` guarda el PNG del primer cuadro y lo abre con `open` en la Mac y `explorer.exe` en WSL; el módulo 12 usa
   Docker Desktop con WSL2. Linux nativo funciona igual que WSL, pero no se prueba aparte.
5. **Las semanas se abren una a la vez en la CLI, no en la web.** Todo el contenido se publica completo, pero
   `entreno hoy` solo ofrece la semana en curso y la siguiente se abre al terminar la actual (o con
   `entreno abrir <semana>`, que queda anotado). Así se conserva el «no ves la siguiente hasta terminar» del plan
   original sin que Claude entregue cada lunes.
6. **Cada módulo tiene su hoja en hojas.trueml.app**, no dentro del Dojo. Ocho hojas nuevas (sección 7). Su motor es
   el de la hoja de pandas de VisionParos (corre el código y pega la salida real) y el diseño lo pone el build de
   `apps/cheat-sheets`. El módulo 12 no tiene hoja propia: usa las de Docker y gateway que ya existen, más unas
   tarjetas de perfilado en la hoja de Python.
7. **No duplicar.** Lo que ya enseña otra parte de TrueML se enlaza y aquí quedan solo los drills: la teoría en
   Sensei (tabla de la sección 1), Docker y FastAPI en la estación Empaquetado y sus hojas, las métricas en `aprendio`.
8. **Explicar desde cero sin volverlo curso.** El plan original dice «nada de teoría que no se use al día
   siguiente»; TrueML pide definir cada concepto antes de usarlo. Las dos se cumplen así: el enunciado define en una
   línea cada término nuevo (con su nombre en inglés) y enlaza a la tarjeta de la hoja y a la lección de Sensei; la
   pista (`entreno pista`) dice qué función usar. **[supuesto]**
9. **Claude Code construye el gimnasio, el alumno teclea todas las soluciones.** Igual que en el original, ahora
   escrito en el `CLAUDE.md` del kit: Claude puede explicar, dar la pista o revisar como en un PR (🔴 🟡 💬), pero no
   escribe la solución salvo que el alumno lo pida en el chat. **[original]**
10. **El progreso va al tablero con su propia forma.** `taller/progreso.json` del kit guarda la semana actual, rachas
   de predicción y aciertos por concepto. «Tu tablero» aprende a leer ese formato y lo muestra en una sección
   «Entreno» aparte de las estaciones (fase 11). El historial completo se queda en `progreso.sqlite`, en tu máquina.
11. **Datos sintéticos siempre, con semilla** **[original]**: mp4 hechos con ffmpeg (`testsrc2`, `drawbox`,
    `drawtext`, la hora de grabación y la rotación en los metadatos, como los graba un teléfono), CSV y Parquet
    inventados, tablas en SQLite. Nada se baja de internet.
12. **No se anuncia hasta que el dueño haga la semana 0.** Las fases 1 y 2 se publican, pero la sección queda en «Lo
    que viene» y con `noindex` hasta que el dueño confirme que los 30 minutos y el tamaño de los ejercicios
    funcionan, en la Mac y en Windows. Es el ajuste que pide el §9 del borrador original. **[decidido]**

## 4. El mundo: Alba

**[decidido]** El mundo es **Alba**, la empresa ficticia de Sensei y del tronco del Dojo: un marketplace donde
cualquiera publica lo que vende y que sugiere la categoría de cada foto. Es el trabajo típico de un ML/AI engineer en
una empresa de producto, no se parece en nada al de VisionParos, y quien ya leyó Sensei reconoce los números.

Los ejercicios necesitan video, tablas de eventos y horas que alinear. Alba ya tiene fotos, eventos, logs en UTC con
quien vende en Ciudad de México, etiquetas que llegan días después y versiones de modelo que cambian con un rollout.
Le falta el video, y se le agrega una cosa:

- **Videos de producto** **[supuesto]**: quien vende puede subir hasta 3 videos cortos por publicación (≤ 60 s),
  grabados con su teléfono. Son el material de ffmpeg, numpy y OpenCV: llegan con fps variable (VFR), rotación en los
  metadatos, códecs y resoluciones distintos, a veces sin audio, a veces con la hora de grabación y a veces sin ella.
  Alba saca de cada uno una vista previa de 15 s, una miniatura y cuadros para el clasificador de categoría, y
  moderación revisa los segundos que alguien reportó.

El hecho nuevo (`videos_producto`) se agrega a `apps/sensei/content/empresa.json` con su nota en la fase 1, para que
Sensei y Entreno digan lo mismo. Todo lo demás se usa tal cual: ≈ 3 fotos por publicación, 500 categorías, umbral de
baja confianza 0.3, `resnet50-2026-10-01`, rollout shadow → canary 5 % → 25 % → 100 %, logs en UTC con la hora que
pone quien guarda la línea, la regla de maduración de 30 días. `mundo/` lo genera todo con semilla en miniatura: unos
200 videos de 5 a 40 s, ≈ 2,000 publicaciones, un log de predicciones de una semana con dos versiones del modelo y las
etiquetas de moderación que llegan tarde.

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

Los mismos 13 del borrador original **[original]**, en el mismo orden, con estos cambios:

| Sem. | Módulo | Ej. | Cambio para TrueML |
|---|---|---|---|
| 0 | Arranque: `uv`, `pathlib`, terminal, `ver` v0 | 10 | Arranque doble: Mac y WSL2 |
| 1–2 | Python de proyecto | 25 | Suma tarjetas de `timeit`/`cProfile` (salen del módulo 12); `zoneinfo` con quien vende en Ciudad de México y logs en UTC |
| 3–4 | ffmpeg / ffprobe | 22 | Videos de producto de teléfono en vez de grabación continua: VFR, rotación (`displaymatrix`), sin audio, hora de grabación que falta; `-f segment` sirve para reproducir en la app y para repartir trabajo, no para un NVR |
| 5–6 | numpy | 25 | Ninguno (el ejemplo de `(h, w, 3)` a lo que pide el modelo usa el preproceso de Alba) |
| 7–8 | pandas | 25 | Datos de Alba: predicciones, etiquetas tardías, versiones del modelo, publicaciones |
| 9 | OpenCV + PIL | 15 | Ninguno |
| 10 | SQL (SQLite) | 15 | Postgres queda como nota: el kit no lo instala |
| 11 | Depuración, pruebas y evaluación | 20 | Las métricas enlazan a `aprendio` y `ruido` en vez de explicarse; el umbral de abstención es el 0.3 de Alba |
| 12 | Servir y operar | 18 | Docker y FastAPI enlazan a Empaquetado y sus hojas; quedan los drills (pydantic, el worker con reintentos, `compose` sin internet, perfilar memoria) |

Total ≈ 175 ejercicios más los repasos. Fuera a propósito, igual que el original: git, matemática de modelos,
frameworks de deep learning y scikit-learn como API.

### Retos del sábado

Los 13 del original, con la misma habilidad de fondo, reescritos para Alba **[decidido: nada se parece a VisionParos]**:

0. `ver` v0: shape, dtypes, head y nulos de un CSV; streams, duración, fps y rotación de un mp4.
1. Un CLI que recorre la carpeta de videos subidos y escribe el inventario en CSV: publicación, duración, fps
   declarado, resolución, rotación, códec, ¿trae audio?, hora de grabación (o vacío).
2. El mismo inventario en paralelo, con generador + `concurrent.futures`, logging y sin reventar la memoria.
3. Moderación reportó segundos de varios videos: corta un clip de 6 s alrededor de cada uno, con `-c copy` y
   recodificando, y mide cuánto se movió el inicio por los keyframes.
4. Parte cada video en segmentos de 4 s para reproducirlo en la app, y escribe el buscador «¿qué segmento tiene el
   segundo t?» que funcione aunque el video sea VFR.
5. Diferencia de cuadros vectorizada: la curva de movimiento por segundo de un video y, con ella, el cuadro más
   quieto para la miniatura. Sin `for` sobre píxeles.
6. Revisión de calidad al subir, con numpy sobre miniaturas: video negro, demasiado oscuro, casi sin movimiento en todo
   el clip (¿es una foto con música?) y videos casi duplicados entre publicaciones (hash de miniaturas).
7. El log de predicciones del clasificador: limpiarlo, pasarlo a hora de Ciudad de México, unirle con `merge_asof`
   la versión del modelo vigente en cada predicción (el rollout cambia a mitad de semana) y las etiquetas de moderación
   que llegaron días después.
8. Features por publicación para un modelo de juguete de «¿la van a recategorizar?», separadas por tiempo para que
   no se cuele el futuro.
9. Saca cuadros clave de cada video y arma una hoja de contacto en PNG para revisar 50 videos de un vistazo.
10. Las preguntas del reto 7 en SQL, con una vista de exactitud por día y por versión del modelo.
11. Evalúa el clasificador de juguete: matriz de confusión, métricas por clase, el umbral de 0.3 con abstención,
    intervalo por bootstrap; informe en una página.
12. **Proyecto final**: videos subidos → inventario → cuadros → features → modelo de juguete → API con Docker,
    inspeccionado con `ver` en cada paso.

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
| `pandas` | pandas (el motor de la de VisionParos, con todo el contenido nuevo de Alba) | 7–8 |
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
  mundo/                      # Alba en miniatura: videos de producto, publicaciones, log de predicciones, etiquetas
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
Termina con merge a main, push y la página verificada en vivo. **Una a la vez** **[decidido]**, y las fases 3 en
adelante esperan a que el dueño termine la semana 0.

**Windows en cada fase.** La sesión construye y prueba en la Mac. Lo que depende del sistema (rutas, `open` contra
`explorer.exe`, la versión de ffmpeg de Ubuntu contra la de Homebrew, Docker Desktop) se escribe para los dos y entra
como **[por medir]** en `docs/corridas-entreno-windows.md`: una hoja de corrida que el dueño ejecuta en su laptop con
WSL2, como la de «Tu GPU en casa». Si algo truena allá, se arregla en la fase siguiente antes de seguir.

| Fase | Qué |
|---|---|
| 0 | Respuestas del dueño y el ajuste de este plan (hecho el 2026-12-18; la fase 1 se reordenó ese día para poder practicar en cuanto termine) |
| 1 | **Lo mínimo para practicar la semana 0** **[decidido]**: la CLI mínima (`hoy`, `revisar` con 3 semillas, `predecir`, `inspeccionar`, `bitacora`), la parte del `mundo/` de Alba que pide la semana 0 (CSV, Parquet y unos videos de producto), los 10 ejercicios con sus pruebas, las pruebas del reto `ver` v0, el hecho `videos_producto` en `empresa.json`, `CLAUDE.md`, el arranque para Mac y para WSL2, y `kits/entreno-solucion/` con la semana 0. Sin página web: se practica desde el kit |
| 2 | Lo que no detiene la práctica: el SM-2 completo por concepto, `progreso`, `pista` y `abrir`, la hoja `terminal`, el armazón de `/entreno/` en «Lo que viene», la página `/entreno/arranque/` y la hoja de corrida de Windows. Los primeros repasos caen en la semana 1, así que la semana 0 no los necesita |
| — | **El dueño hace la semana 0, en la Mac y en Windows** (puede empezar en cuanto termina la fase 1, en paralelo con la 2), y se ajustan tamaño, tiempos y lo que haya tronado en WSL2 |
| 3 | Python de proyecto (25 ejercicios, 2 retos, hoja `python`) |
| 4 | ffmpeg / ffprobe (22, 2 retos, hoja `ffmpeg`); si no cabe, se parte en ejercicios (4A) y hoja (4B) |
| 5 | numpy (25, 2 retos, hoja `numpy`) |
| 6 | pandas (25, 2 retos, la hoja `pandas` con el motor de VisionParos y todo el contenido de Alba) |
| 7 | OpenCV + PIL (15, reto, hoja `opencv`) |
| 8 | SQL (15, reto, hoja `sql`) |
| 9 | Depuración, pruebas y evaluación (20, reto, hoja `pytest`) |
| 10 | Servir y operar (18, el proyecto final, Docker Desktop en los dos sistemas) |
| 11 | «Tu tablero» lee el progreso de Entreno, la portada del Dojo lo ofrece, sale de «Lo que viene» y se quita el `noindex` |
| 12 | Revisión final: hechos (flags de ffmpeg, versiones), explicaciones desde cero, nada que se parezca a VisionParos, celular y tablet, enlaces a Sensei y a las hojas, y la hoja de corrida de Windows completa de punta a punta |

## 11. Lo que contestó el dueño (2026-12-18)

1. **¿Dojo o app aparte?** Dojo: sección `/entreno/`.
2. **¿Qué mundo?** Que nada se parezca a VisionParos y que sirva para un puesto de ML/AI en la industria. Se usa
   Alba (sección 4); la regla de parecido va al principio de este documento y se revisa en la fase 12.
3. **¿Esperar la semana 0 antes de la fase 3?** Sí.
4. **¿Rutina personal aparte?** No hay: este plan reemplaza al borrador de VisionParos y el dueño usa el kit público.
5. **¿Mac o Windows?** Los dos: Windows por WSL2 (decisión 4).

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
