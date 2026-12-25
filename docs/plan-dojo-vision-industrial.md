# Plan: rama «Visión industrial» del Dojo

> **Desde el 2026-12-25 las estaciones viven en Arma tu servidor**, en https://armaservidor.trueml.app/vision/, con su propio diseño. Las rutas `apps/taller-ai/...` y las direcciones del Dojo de este documento son las del piloto. Dónde está hoy cada cosa: `docs/plan-vision-rediseno.md`, «Rediseño 1: lo que quedó».

Estado: **propuesta, 2026-12-24**. Nada está construido. Marcas: **[código]** = ya existe y corre; **[por verificar]** = se confirma en la fase 0; **[por medir]** = no hay cifra todavía.

## 1. La meta

Tomar los seis «Proyectos de visión» de Arma tu servidor y programarlos **tú, desde un archivo vacío hasta que quedan listos para la planta**.

- En Arma *ves* el sistema: las piezas, la física y el código terminado.
- En el Dojo lo *escribes*: cada función empieza vacía, tiene una prueba que falla, y no avanzas hasta que pasa.

Al final de cada proyecto tienes un servicio que arranca solo, habla con un PLC, sabe decir «no pude medir», deja métricas y se puede regresar a la versión anterior.

## 2. Lo que ya existe

| Proyecto | Archivos del kit | Líneas | Pruebas que pasan |
|---|---|---|---|
| El láser que mide soldaduras | 24 | 1,873 | 8 + 5 |
| Botellas a toda velocidad | 17 | 1,444 | 29 |
| Lámina de acero, línea por línea | 21 | 1,525 | 12 |
| La cámara que ve vibrar un motor | 15 | 1,221 | 15 |
| Cuatro cámaras, un patio en 3D | 20 | 1,462 | 38 |
| El robot que saca piezas del cajón | 25 | 2,420 | 9 |

Esos kits **[código]** son la *solución* de cada proyecto. Falta lo que enseña: partirlos en pasos, vaciar las funciones, escribir pruebas que guíen, las fallas inyectables y las páginas.

**Lo que no se ha hecho nunca, y esta rama puede cerrar:** ningún programa de PLC pasó por un compilador, ningún servicio corrió en Linux y el robot no se probó en URSim.

## 3. Las cuatro ideas del diseño

1. **Tu código mueve la escena 3D.** El kit abre en tu compu la misma escena de Arma, alimentada por tu programa. Si tu calibración está mal, la nube sale chueca; si tu registro de botellas se corre una, el pistón tira la buena. Es lo más nuevo y lo más incierto, así que se prueba primero, con el láser **[por verificar]**.
2. **La ayuda se va quitando.** El primer proyecto te lleva línea por línea. El último te da el contrato y las pruebas.

   | Proyecto | Qué te damos |
   |---|---|
   | 1 · Láser | Cada función explicada, con sus precálculos a mano |
   | 2 · Botellas | Las firmas y las pruebas; el porqué de cada una |
   | 3 · Lámina | Las pruebas y un presupuesto de tiempo que cumplir |
   | 4 · Motor | Las pruebas; tú decides cómo partir el código |
   | 5 · Patio | El contrato entre módulos |
   | 6 · Robot | Lo que pide la planta, como llegaría en un trabajo |

3. **Tú escribes; Claude Code revisa.** Los prompts de cada estación le piden pistas, preguntas y revisión, no la solución. La solución queda aparte, para comparar al final.
4. **Cada proyecto enseña una parte distinta de producción.** Así no repites seis veces el mismo servicio (sección 5).

## 4. Las estaciones: 2 de base y 4 por proyecto

Son 26. Cada proyecto lleva el mismo ritmo: **ver → decidir → conectar → a la planta**.

### Base

| # | Estación | Escribes | Sale |
|---|---|---|---|
| 1 | La imagen es una tabla de números | Leer y recortar con numpy, ruido, exposición, borrón y píxeles a milímetros, sin OpenCV | Un medidor de anchos con su error en milímetros |
| 2 | Un programa que no se cae | Un ciclo con estados, tiempos límite, un PLC de mentiras por red y un «no sé» explícito | Un esqueleto de servicio que usan los seis proyectos |

### 1 · El láser que mide soldaduras

| Estación | Escribes | Rompes |
|---|---|---|
| Ver | El sensor simulado y el pico de la línea con fracciones de píxel | Brillos, línea saturada, línea tapada |
| Decidir | La calibración con el peine, las medidas del cordón y la comparación con la norma | Cámara golpeada, orilla que no se ve |
| Conectar | El disparo por encoder y el diálogo con el PLC | Disparos perdidos, PLC mudo |
| A la planta | Revisión al arrancar, repetibilidad (R&R) y el servicio con regreso | Lente sucio, versión mala |

### 2 · Botellas a toda velocidad

| Estación | Escribes | Rompes |
|---|---|---|
| Ver | La foto con su borrón y las tres medidas de la botella | Poca luz, estrobo tarde |
| Decidir | Un modelo que solo conoce cuellos buenos | Botella rara pero buena |
| Conectar | La fila de fichas, y el programa del PLC en texto estructurado | Cambio de velocidad a media carrera |
| A la planta | Límites con calidad, modo sombra y alertas con sus pruebas | Encoder muerto, botella que nadie contó |

### 3 · Lámina de acero, línea por línea

| Estación | Escribes | Rompes |
|---|---|---|
| Ver | Las cuentas de luz y velocidad, y el armado de la imagen por renglones | Imagen estirada, lámpara que envejece |
| Decidir | Un detector de anomalías con banco de memoria | Falsas alarmas, defecto tenue |
| Conectar | El anillo de memoria, para que la cámara nunca espere | Procesador lento, bloque perdido |
| A la planta | El mapa del rollo, el rodillo culpable y el contenedor | Reinicio a medio rollo |

### 4 · La cámara que ve vibrar un motor

| Estación | Escribes | Rompes |
|---|---|---|
| Ver | Un simulador de eventos, y de eventos a micras | Parpadeo de la luz, contraste bajo |
| Decidir | El espectro y las reglas que le ponen nombre a la causa | Dos fallas juntas, ventana corta |
| Conectar | Un servidor OPC UA con certificado | Cliente sin permiso, eventos perdidos |
| A la planta | La alarma que sobrevive a un reinicio, y saber si cambió la máquina o el medidor | Cable roto, cámara tapada |

### 5 · Cuatro cámaras, un patio en 3D

| Estación | Escribes | Rompes |
|---|---|---|
| Ver | La calibración de cada cámara y el paso del píxel al piso | Poste movido medio grado |
| Decidir | La fusión de cuatro listas y el seguimiento de cada objeto | Uno tapado, uno visto dos veces |
| Conectar | Cuatro procesos con el mismo reloj, y el aviso a tiempo | Reloj corrido, cámara caída |
| A la planta | Entrenar y exportar el detector, sombra, privacidad y vigilancia de la deriva | Lluvia, noche, modelo peor |

El aviso es una ayuda para el conductor, **no** una función de seguridad. La estación lo dice y lo enseña.

### 6 · El robot que saca piezas del cajón

| Estación | Escribes | Rompes |
|---|---|---|
| Ver | Las franjas de luz, y de ahí a distancias | Metal brillante |
| Decidir | La posición de cada perno y por dónde agarrarlo | Pared de la caja, perno vecino |
| Conectar | La calibración mano-ojo, y el diálogo con el robot en URSim | Tablero movido, agarre interrumpido |
| A la planta | El PLC manda, el perno maestro y el arranque por etapas | Deriva lenta, reinicio con la garra cerrada |

## 5. Qué enseña de producción cada proyecto

| Proyecto | Lo suyo |
|---|---|
| Láser | Servicio, revisión al arrancar, R&R y regreso de versión |
| Botellas | PLC de verdad, modo sombra y alertas probadas |
| Lámina | Rendimiento, contenedor reproducible y recuperación a medias |
| Motor | OPC UA cifrado, alarmas con memoria y deriva del medidor |
| Patio | Entrenar, exportar, varios procesos y privacidad |
| Robot | Puesta en marcha por etapas y recuperación con una máquina en movimiento |

**Examen de planta.** La última estación de cada proyecto termina con una falla sorpresa: el kit rompe algo sin decirte qué, y la encuentras solo con tus métricas y tu bitácora.

## 6. Dónde corre

- **Casi todo, en la Mac**, con sensores simulados, igual que hoy.
- **Linux y los servicios:** en Docker. Los archivos de systemd se prueban ahí por primera vez **[por verificar]**.
- **El PLC:** un PLC de software libre en Docker, para compilar y correr los programas en texto estructurado. Candidato: OpenPLC **[por verificar]**. Si no sirve, queda el simulador en Python que ya existe **[código]**.
- **El robot:** URSim en Docker. Ya hay una carpeta `~/ursim` con sus arranques, pero la imagen no está en la Mac. Bajarla necesita el permiso del dueño y espacio: hoy quedan ≈ 12 GB libres.
- **El entrenamiento del patio:** la laptop con GPU de la rama «Tu GPU en casa», o la Mac con menos fotos **[por medir]**.
- **Opcional, con lo que hay en casa:** calibrar la cámara de tu compu con un tablero impreso. Es el primer contacto con un lente real y no cuesta nada.

Nada de esto prueba una cámara industrial, un robot o un PLC físicos. Cada página lo dice.

## 7. Cómo se conecta con lo demás

- **Arma tu servidor:** cada proyecto gana un botón «Prográmalo tú» hacia su primera estación, y cada estación regresa a su escena.
- **Sensei:** la teoría de imágenes ya está en la lección «imágenes»; la estación 1 la enlaza en vez de repetirla.
- **«IA en el borde»:** ahí ya se enseñan TensorRT, la Jetson y la actualización en campo. El patio los enlaza y no los repite.
- **Entreno:** numpy y OpenCV se practican ahí a diario. Aquí se usan.

## 8. Fases y costo

| Fase | Qué | Sesiones |
|---|---|---|
| 0 | Declarar la rama, el molde común, tu código moviendo la escena 3D, y verificar PLC, Linux y URSim | 1 |
| 1 | **Piloto:** las 2 estaciones de base y las 4 del láser | 6 |
| — | **Alto:** el dueño hace el piloto y corrige el rumbo | — |
| 2 – 6 | Botellas, lámina, motor, patio y robot, en ese orden | 4 por proyecto |
| 7 | Revisión de toda la rama, desde cero, y enlaces | 1 |

Son 28 sesiones, una estación en cada una.

**Costo.** Las estaciones anteriores costaron entre 2 y 7 puntos del límite semanal cada una. Las 26 darían **entre 52 y 182 puntos**: de media semana a casi dos semanas de límite a tarifa normal. Los kits ya existen, así que esperamos quedar en la parte baja, pero no está medido. El piloto lo mide: 6 estaciones, entre 12 y 42 puntos. Hasta el 3 de enero de 2027 el uso cuenta la mitad.

## 9. Riesgos

| Riesgo | Qué hacemos |
|---|---|
| 26 estaciones son muchas y se vuelven repetitivas | Piloto primero; cada proyecto enseña algo distinto de producción; se puede parar después de cualquiera |
| Tu código moviendo la escena 3D no sale bien | Se prueba en la fase 0; si falla, el kit guarda fotos y las compara |
| Empezar de un archivo vacío frustra | Pistas por niveles, y pruebas pequeñas que dicen qué falta |
| Se confunde lo simulado con lo real | Aviso en cada página y lista de qué medir en planta |
| Se llena el disco | Cada kit dice cuánto pesa antes de bajar algo, y trae cómo limpiarlo |

## 10. Lo que decide el dueño

1. **¿Piloto del láser primero, o los seis de corrido?** Recomendado: piloto.
2. **¿Tú escribes y Claude Code solo da pistas?** Recomendado: sí.
3. **¿El orden?** Recomendado: láser, botellas, lámina, motor, patio, robot, de lo más simple a lo que mueve una máquina.
4. **¿Se puede bajar la imagen de URSim cuando toque el robot?** Se pregunta otra vez en ese momento, con su tamaño.

## 11. Fuera de esta rama

- Comprar o rentar hardware industrial.
- Certificar seguridad (ISO 10218, IEC 60825-1): se explica quién lo hace y por qué no es el programador.
- La versión en inglés: el Dojo hoy está en español.

## Fase 0: lo que quedó (2026-12-25)

La rama está declarada (`content/ramas.json`, 6 estaciones «próximamente»), con el molde, los seis kits, el visor 3D y la planta en Docker. **Ninguna página está escrita.** El contrato para escribirlas es `docs/contrato-dojo-vision.md`; las piezas compartidas viven en `apps/taller-ai/kits/vision-mundo/`.

### Lo que se midió (en una Mac M4, con otras sesiones corriendo)

| Qué | Resultado |
|---|---|
| Tu código mueve la escena 3D | Sí. 60 cuadros por segundo en Chrome; la foto tarda unos 80 a 100 ms en verse |
| El PLC de software (OpenPLC en Docker) | Compila `celda.st` en 2.4 s y lo corre. Las 4 pruebas de la lógica pasan |
| El servicio en Linux (systemd en Docker) | Pasaron las cinco: entra, vuelve 7.6 s después de encender, revive tras `kill -9`, truena con la versión mala y regresa sin internet. 60 s en total |
| Kit de Arma | `prueba.py` 8 de 8 y `prueba_celda.py` 10 de 10 |
| `base-1` completo | Listo: 16 de 16 en verde, 24 errores típicos atrapados, 6 fallas y el reinicio |
| Texto estructurado sin Docker | 12,000 vueltas grabadas; 21 versiones malas, las 21 fallan |
| Instalación y versiones en la Mac | Versión sana, versión que truena y servicio sin reinicio: las tres salen como deben |
| Recalibrar con la cámara golpeada 0.5° | El bloque pasa de 3.037 a 3.000 mm |
| Librerías | 93 MB en el disco. El visor y sus grabaciones suman unos 2.8 MB a cada kit que los lleva |

### Lo que falló en la revisión y se arregló

- La demostración del paso 0 necesitaba la solución. Ahora es una grabación y corre solo con Python.
- Una función correcta salía en rojo por culpa de otra que faltaba. Ahora dice a cuál espera.
- Las pruebas del PLC dejaban pasar versiones malas, y una región vacía bloqueaba a la otra. Ahora se comparan con una grabación, por separado.
- El kit de `laser-conectar` traía el `celda.st` resuelto. Ya no viaja.
- En el kit de Arma: un valor sin medir viajaba como 0; una cuenta trabada no dejaba cerrar el programa; si la red se caía al entregar, la pieza no quedaba escrita. Las tres tienen arreglo; las dos últimas, además, prueba nueva.
- `calibra` e `inspecciona` usaban siempre la cámara sana. Con `correr.py` usan la de hoy.
- Tres historias de fallas decían la causa.

### Decisiones

- En `laser-ver`, la sombra y la foto van antes que los límites de la cámara: así se ve algo en el visor desde el paso 2. En `laser-decidir`, los poros van antes que medir, porque `medir` los usa.
- `optica` llega a medias: la cuña, la focal en píxeles y el ancho de la línea ya vienen escritos.
- `extraer` se escribe primero con un `for`; la rapidez es una revisión aparte (`rapido`).
- El reto de `base-1` mide algo de orillas rectas. La moneda queda como pregunta: sale más chica.
- `instalacion/` la crea un comando; un kit no puede traer enlaces.

### Lo que falta

1. Las seis páginas. En cinco kits (todos menos `base-1`) faltan las pruebas, las pistas, las fallas, las acciones, los mutantes y `comandos.json`. Mientras no existan, `prueba_kit.py` no se puede correr en ellos.
2. Que alguien haga una estación de principio a fin, sin ayuda, y tome el tiempo.
3. El reto con un celular de verdad: solo se probó con imágenes dibujadas.
4. URSim: no se tocó. Es del robot, y bajar la imagen pide permiso.
5. Una cámara, un láser, un encoder y un PLC físicos; Windows; Linux en x86; Safari y Firefox. `muerto_us` = 20 µs es un supuesto.

### Al publicar (para las sesiones del piloto)

La fase 0 quedó en vivo el 2026-12-25: https://dojo.trueml.app/vision-industrial/ (BUILD fb4fca894d95) y el kit del láser en Arma (BUILD 10a72870724f).

- **Vercel solo construye una app si el último commit la cambia** (compara con su primer padre). Si el último commit solo trae documentos, o es una integración de `main` que solo trajo documentos, el Dojo sale como «Canceled by Ignored Build Step» y no se publica. Integra `main` antes de tu commit con los archivos del Dojo, o usa como primer padre el `main` anterior. Se revisa con `gh api repos/ErikPalacios/ML_from_scratch/commits/<sha>/status`.
- El apartado «Piloto N: lo que quedó» va en un commit aparte, después de ver la página en vivo.
- Al cerrar la fase 0 había 21 GB libres en la Mac.
- **Cuidados con Docker.** El 2026-12-25 a las 07:03 el motor se apagó y con él `visionparos-pg` y `registry`, dos contenedores del dueño. Lo reinició otra sesión, con su permiso, a las 07:46.
  - Usa la imagen `dojo-planta:1` que ya existe. `arranca.sh` la construye solo si falta o si cambió algo de lo que lleva adentro.
  - No corras `docker buildx history` ni otras consultas del constructor con una construcción abierta: es la causa más probable de la caída.
  - Si una construcción pasa de 2 minutos sin avanzar, cancela solo la tuya y avisa a la sesión que te lanzó. No insistas.
  - Si Docker se cae, no lo abras ni lo reinicies: avisa, y ella le pregunta al dueño. Aquel permiso fue para un solo reinicio.
  - Nada de `prune`, ni de borrar imágenes, volúmenes o caché. Al terminar, borra solo tu contenedor (`limpia.sh`) y confirma con `docker ps` que `visionparos-pg` y `registry` sigan corriendo.

## Piloto 1: lo que quedó (2026-12-25)

`base-1`, «La imagen es una tabla de números», está publicada en [dojo.trueml.app/vision-industrial/base-1/](https://dojo.trueml.app/vision-industrial/base-1/): página completa (7 pasos, 18 conceptos, 9 cuentas a mano, 6 dibujos, 6 fallas) y kit. **Todo se midió con la cámara simulada**; nada se probó con una cámara ni una línea de verdad.

### Lo que se probó

| Qué | Resultado |
|---|---|
| Kit resuelto desde cero en una copia limpia | 16 de 16 en verde. Un subagente, como alumno, escribió las 11 funciones solo con la página, las pruebas y las pistas |
| Soluciones equivocadas | 33 errores típicos, todos reprobados con un mensaje que dice qué falta |
| Las 6 fallas | Las seis se detectan con el check que dice el contrato, y el arreglo de la página las cierra |
| Las salidas de la página | Todas salen de una corrida en copias limpias, ya con el kit corregido |
| Medidor sano | se corre de −2.6 a −3.8 µm y brinca de 2.2 a 4.5 µm. Unas 3 µm de lo corrido vienen de la foto del bloque, que es una sola |
| Reto del celular, con imágenes dibujadas | 62.28 mm contra 62.3 |
| La página | A 375, 768 y 1440 px, sin desbordes. En vivo es idéntica a la local (BUILD `2a0dde75679d`, commit `2d58186d`), y el kit se bajó de ahí y corrió |

### Lo que falló en la revisión y se arregló

- Las pruebas dejaban pasar errores: `bordes` con mínimo y máximo, `cruces` fuera de orden, `promediar` sin decimales y `medir_ancho` sin quitar los `nan`. Ahora cada uno tiene su caso y su mutante.
- «Te dio una tabla de 3 × 5 y debe dar una tabla de 3 × 5»: `taller/probar.py` ahora distingue la forma de los números y enseña el primer lugar que no coincide. Lo heredan las seis estaciones.
- `romper.py` al azar podía repetir la misma falla dos veces seguidas. Ya no.
- Dos historias de fallas estaban mal: con la foto quemada las placas salen grandes, no chicas; y a contraluz nunca se vio un número grabado.
- `convierte.py` ahora deja también un .png y una tablita de números para saber dónde recortar. Con una foto parada y otra acostada, 60 mm salían 80: la página ya dice cómo tomarlas.

### Lo que sirve para las que siguen

- Nuevo en el molde: `figuras` por paso (`tools/schema.mjs`, `tools/dojo.mjs`, `.d-fig` en `site/dojo.css`). Está explicado en la sección 8 del contrato.
- En las estaciones donde se escribe código, los conceptos y las cuentas del paso van **antes** del código.
- En los prompts de Romper, «reporte de turno» ahora es «reporte de falla».
- Conviene correr todas las salidas al final, no al principio: cambiar un mensaje del kit cambia la página.

### Lo que falta

1. El reto con una foto de un celular de verdad.
2. El kit en Windows (WSL2) y en Linux: solo se corrió en esta Mac.
3. Que una persona haga la estación y tome el tiempo.
4. El botón «Prográmalo tú» en la escena del láser de Arma (sección 7). La página ya enlaza a la escena; la escena todavía no enlaza al Dojo.

## Piloto 2: lo que quedó (2026-12-25)

`base-2`, «Un programa que no se cae», está publicada en [dojo.trueml.app/vision-industrial/base-2/](https://dojo.trueml.app/vision-industrial/base-2/): página completa (8 pasos, del 0 al 7; 18 conceptos, 7 cuentas a mano, 5 dibujos, 6 fallas) y kit. **La cámara, las placas y el PLC son simulados**; la red entre los dos programas es Modbus TCP de verdad, dentro de la misma compu. Nada se probó con una cámara, un PLC ni una línea de verdad.

### Lo que se probó

| Qué | Resultado |
|---|---|
| Kit resuelto desde cero en una copia limpia | 14 de 14 en verde, en unos 10 s. Un subagente, como alumno, escribió las 9 funciones con la página y las pruebas. Eso fue antes de los últimos arreglos; después el kit pasó otra vez `prueba_kit.py`, pero nadie lo volvió a resolver desde cero |
| Soluciones equivocadas | 53, todas reprobadas por su prueba |
| Las 6 fallas | Cada una pone en rojo su check y no acusa a ninguna función. El arreglo de la página cierra las seis |
| El reto: apagar y prender el PLC tres veces | El servicio volvió solo las tres, entre 1 y 2 s después de prenderlo |
| Las salidas de la página | Todas salen de corridas en copias limpias, ya con el kit corregido |
| La página | A 375, 768 y 1440 px, sin desbordes. En vivo es idéntica a la local (BUILD `0a42744e76a6`, commit `e71c7391`), y el kit se bajó de ahí y prendió el PLC |

### Lo que falló en la revisión y se arregló

- Con todo en verde, un `ciclo` podía no anotar ninguna pieza, y dos fallas se diagnostican con esos renglones. Ahora la bitácora se pide y se prueba.
- El PLC quita la orden un instante antes de poner el enterado. Un `ciclo` que se salía con `orden() == None` pasaba a veces sí y a veces no. La prueba alarga ese instante, y la página lo explica.
- `pymodbus` 3.17.0 pide Python 3.11 o más. Los bloques de la página ya lo piden con `--python ">=3.11"`.
- Hechos corregidos: qué significa NG cuando hay guarda, sondeo no es «espera activa», y por qué el aviso va en otro viaje.
- «Listo cuando» se rompía cuando un punto llevaba código. Estaba así en todas las estaciones con código en esa lista; se arregló en `tools/dojo.mjs`.

### Lo que sirve para las que siguen

- `plc_base.py` ahora dice «pide la pieza N», y tiene `--segundos N` para grabar salidas.
- Un comando puede llevar `titulo` («terminal 1 · el PLC») cuando un paso usa dos terminales.
- `prueba_kit.py` corre varios a la vez y acepta `--solo 125`, `--solo 3` y `--solo 4`: las tres juntas tardan unos 40 s.
- Un alumno de prueba encuentra lo que los errores típicos no: conviene pedirle también intentos naturales que estén mal.
- `laser-conectar` y `laser-planta` heredaron los cambios de `servicio.py` y `plc_base.py`. Sus pruebas todavía no existen, así que ahí no se probaron.

### Lo que falta

1. Una cámara y un PLC de verdad.
2. El kit en Windows (WSL2) y en Linux: solo se corrió en esta Mac.
3. Que una persona haga la estación y tome el tiempo.

## Piloto 3: lo que quedó (2026-12-25)

`laser-ver`, «El láser: ver», está publicada en [dojo.trueml.app/vision-industrial/laser-ver/](https://dojo.trueml.app/vision-industrial/laser-ver/): página completa (9 pasos, del 0 al 8; 18 conceptos, 10 cuentas a mano, 10 figuras, 6 fallas) y kit con 8 funciones por escribir. El visor 3D se mueve con el código del alumno desde el paso 2. **La cámara, el láser y las piezas son simulados.** Nada se probó con una cámara, un láser ni una línea de verdad; la página lo dice.

### Lo que se probó

| Qué | Resultado |
|---|---|
| Kit resuelto desde cero en una copia limpia, con el visor abierto | 14 de 14 en verde y las 6 fallas resueltas. Lo hizo un subagente, como alumno, con el `GUION.md` y las pruebas; no abrió la página. Fue antes de los últimos arreglos; después el kit pasó otra vez `prueba_kit.py`, pero nadie lo volvió a resolver desde cero |
| Soluciones equivocadas | 64, todas reprobadas por su prueba |
| Las 6 fallas | Cada una pone en rojo su check y no acusa a ninguna función. El arreglo de la página cierra las seis |
| Las tres recetas, con moteado | Píxel entero 60 µm, parábola 52, centro de gravedad 23. Sin moteado: 24, 2 y 0.3 |
| `extraer` | Con un `for` por columna, de 4.6 a 7 ms por foto; sin él, unos 0.3 (Mac con chip M4). La prueba pide menos de 1.5 |
| La página | A 375, 768 y 1440 px, sin desbordes. En vivo es idéntica a la local (BUILD `f40d8ce3c073`, commit `d5f6f186`), y el kit bajado de ahí dio 14 de 14 con el visor abierto |

### Lo que falló en la revisión y se arregló

- **Cámara girada:** «la foto se ve perfecta» solo vale si la cámara cambia de ángulo y sigue apuntando a la línea. Si se tuerce en su soporte, la línea brinca unas 68 filas con medio grado. La página lo aclara y pide vigilar dos cosas: la fila de la placa plana y el bloque.
- **Moteado:** a la fórmula le faltaba C, el contraste. Los 21.5 µm son con C = 1, el peor caso; el simulador pinta 0.6. Que el error medido salga en 23 es casualidad, y así se dice.
- **Reflejo:** `extraer` a veces sí le cree: en 7 de cada 100 columnas de acero común y en unas 6 de cada 10 de la franja oscura, donde la línea no llega a la cuarta parte del reflejo. Se explica como límite de la regla.
- **El poro no se alcanzaba a ver** en el paso 3. Ahora hay `ver --poro`: 5 mm, muy despacio.
- **El reto no obligaba a escoger:** con la placa a la mitad de luz bastaban los 100 µs. Ahora regresa un tercio (`--refleja 0.35`) y la ventana es angosta: con 100 µs brilla 37 y se piden 40; con 130, la placa normal ya tiene 5.8 % de columnas llenas y se acepta 5.
- **Mensajes de las pruebas** de `cuadro`, `parabola` y `extraer` que culpaban a otra cosa: `uint8` que da la vuelta, índice negativo, orilla de la foto.

### Lo que sirve para las que siguen

- `uv run correr.py placa` (`mundo/placa.py`) va en las cuatro estaciones del láser: brillo, columnas llenas, huecos con su lugar, bloque de 3 mm y ritmo. `ver` acepta `--receta`, `--sin-grano` y `--poro`.
- El píxel entero con moteado se ve como línea nerviosa; la escalera limpia solo sale con `--sin-grano`.
- `romper.py` ahora saca primero las fallas que faltan y dice «llevas 3 de 6». Cambió en los seis kits, también en los dos ya publicados, que volvieron a pasar sus pruebas.
- `sensor_sim.py` ya no dice «la misma física que el de verdad», sino «una versión simplificada». Es un ajuste en `estaciones.json`; el kit de Arma tu servidor no se tocó.
- El bloque de 3 mm mide 3.02 porque aquí se ignora la perspectiva. `laser-decidir` la quita con la calibración, y la página ya lo prometió.
- El panel 3 del visor dice «95 % a menos de 0.06 mm» aun con la cámara girada, porque casi toda la placa es plana. No se cambió; si estorba en `laser-decidir`, conviene medir solo el cordón.

### Lo que falta

1. Una cámara y un láser de verdad: el grano, la reflectancia, la potencia y el grueso de la línea son supuestos.
2. El kit en Windows (WSL2) y en Linux: solo se corrió en esta Mac.
3. Que una persona haga la estación y tome el tiempo.

## Piloto 4: lo que quedó (2026-12-25)

`laser-decidir`, «El láser: decidir», está publicada en [dojo.trueml.app/vision-industrial/laser-decidir/](https://dojo.trueml.app/vision-industrial/laser-decidir/): página completa (10 pasos, del 0 al 9; 18 conceptos, 10 cuentas a mano, 11 figuras, 6 fallas) y kit con 10 funciones por escribir. **La cámara, el láser y las piezas son simulados.** Nada se probó con una cámara, un láser ni una línea de verdad; la página lo dice.

### Lo que se probó

| Qué | Resultado |
|---|---|
| Kit resuelto desde cero en una copia limpia, con el visor abierto | 14 de 14 en verde. Lo hizo un subagente, como alumno, con el `GUION.md` y escribiendo cada función de otra forma que la referencia; no abrió la página ni miró la escena. Resolvió 2 de las 6 fallas. Fue antes de los últimos arreglos; después el kit pasó otra vez `prueba_kit.py`, pero nadie lo volvió a resolver desde cero |
| Soluciones equivocadas | 68, todas reprobadas por su prueba |
| Las 6 fallas | Cada una pone en rojo su check y no acusa a ninguna función. El arreglo de la página cierra las seis |
| Calibración | Bloque de 3 mm: con la fórmula, 3.020 hacia arriba y 2.980 hacia abajo; con el peine, 3.000 los dos |
| Calibración chueca (`--chueco`) | Alto 1.57 en vez de 1.56, socavado 0.46 en vez de 0.47, mismo veredicto. En el visor la placa se ve inclinada: se revisó con capturas |
| Cámara golpeada | Bloque 3.037 y placa plana 1.83 mm más baja de un lado. Al calibrar otra vez, 3.000 y 0.000 |
| `lote`, seis piezas de 60 mm | Unos 4 s sin visor y unos 42 con él (Mac con chip M4) |
| La página | A 375, 768 y 1440 px, sin desbordes. En vivo es idéntica a la local (BUILD `fd3033bdf9a9`, commit `fe3e90b6`), y el kit bajado de ahí dio 14 de 14 con el visor abierto |

### Lo que falló en la revisión y se arregló

- **Una falla se cerraba con un arreglo equivocado.** En `calibracion-ajena` bastaba poner 33° en `config.toml`: la cámara simulada toma de ahí su ángulo y todo cuadraba. Ahora `mundo/plano.toml` trae también el ángulo, y ese arreglo deja `plano` en rojo.
- **Seis datos de la página:** el tercer número de la matriz crece con lo cercano, no con lo lejano; la punta del diente se ve baja porque cae entre dos columnas, no porque la línea sea gruesa; el percentil 99 aguanta un perfil falso, no cinco; mínimos cuadrados eleva cada error, no el total; dos cuentas a mano daban otro resultado.
- **Al texto le faltaba** decir que más de 0.5 mm sin soldar no pasa y que el límite con guarda no baja de 0. La prueba lo pedía.
- **Pruebas que dejaban pasar errores:** el socavado con percentil y el poro con altura fija. Ya reprueban. También se aclararon mensajes de `a_mm`, `homografia`, `nube`, `orillas` y `poros`.
- **Después de publicar (2026-12-25):** los cuatro mensajes para Claude Code habían salido con `@@TITULO@@`, `@@QUE_CONSTRUYO@@` y `@@RETO@@` sin llenar. Ya dicen lo mismo que la página, y `tools/validate.mjs` reprueba cualquier `@@HUECO@@` en el contenido de una estación.

### Lo que sirve para las que siguen

- `uv run correr.py lote` y `uv run correr.py patron` van en `laser-conectar` y `laser-planta`, junto con `mundo/plano.toml`. `lote` acepta `--pieza`, `--defecto`, `--alto` y `--chueco`.
- `mundo.py` tiene la clave `ladeo`: grados que la cámara quedó de lado.
- El check `plano` compara nivel, espesor, largo, guarda y ángulo. Si una estación cambia uno a propósito, cambia los dos archivos.
- `captura.mjs` tiene el momento `corta`, para piezas de 60 mm.
- Corre `prueba_kit.py` en partes: con cuatro a la vez, la primera carga de scipy pasó de 20 s y reprobó por tiempo. La prueba ya lo importa antes.

### Lo que falta

1. Una cámara, un láser y un peine de verdad. La guarda de 0.05 mm es un supuesto; `laser-planta` enseña a medirla.
2. `buscar_poros` inventa un poro de 1.30 mm en un cordón sano de 2.3 mm de alto. Viene de `mide.py`, el kit de Arma tu servidor, que no se tocó. La página lo dice. Se arregla comparando con vecinos antes de recortar la tabla.
3. El kit en Windows (WSL2) y en Linux: solo se corrió en esta Mac.
4. Que una persona haga la estación y tome el tiempo.

## Piloto 5: lo que quedó (2026-12-25)

`laser-conectar`, «El láser: conectar», está publicada en [dojo.trueml.app/vision-industrial/laser-conectar/](https://dojo.trueml.app/vision-industrial/laser-conectar/): página completa (9 pasos, del 0 al 8; 18 conceptos, 9 cuentas a mano, 6 figuras, 6 fallas) y kit con 8 partes por escribir, dos de ellas en texto estructurado. **La cámara, la banda y las piezas son simuladas, y el PLC es de software.** Nada se probó con un PLC físico, una cámara ni una línea de verdad; la página lo dice.

### Lo que se probó

| Qué | Resultado |
|---|---|
| Kit resuelto desde cero en una copia limpia, con el gemelo en Python | 12 de 12 en verde y 1 opcional sin revisar. Lo hizo un subagente, como alumno, con el `GUION.md`. Leyó también las pruebas. Diagnosticó y cerró 3 fallas al azar al primer intento |
| Eso mismo contra el PLC de Docker | 13 de 13. Es el código del alumno, puesto en el kit ya corregido. `linea` da «pasó, apartada, apartada, pasó», igual que con el gemelo (28.3 s) |
| La solución de referencia contra el PLC de Docker | `prueba_st.sh`: 4 de 4. `prueba_plc.py`, los ocho casos en tiempo real: 8 de 8 |
| La vuelta del PLC, a la que se le piden 20 ms | En `linea`, de 15.0 a 24.9 ms, sin vueltas perdidas. Al final de los ocho casos, de 10.3 a 30.0 |
| El PLC mudo (`--tarda 1.2 --callada`) | Igual con el gemelo y con Docker: luz roja a los 6.3 s, y a los 6.9 la visión contesta OK. Sin `--callada`, la pieza pasa |
| Soluciones equivocadas | 92, todas reprobadas por su prueba |
| Las 6 fallas | Cada una pone en rojo su check y no acusa a ninguna función. El arreglo de la página cierra las seis |
| La página | A 375, 768 y 1440 px, sin desbordes. En vivo es idéntica a la local (BUILD `feb2ed566321`, commit `da5296f2`), y el kit bajado de ahí, con la solución, da 12 de 12 más el opcional |

### Lo que falló en la revisión y se arregló

- **Un arreglo de la página era peligroso.** Decía que, para correr a 150 mm/s, bastaba programar el encoder a 0.15 mm y avisarle al programa. El PLC usa ese mismo encoder para saber cuándo empujar: sin cambiarle sus cuentas, una pieza mala pasa. Ya lo dice.
- **Nueve errores típicos pasaban su prueba**, entre ellos borrar el `.prom` y volverlo a escribir, latir desde otro hilo, contar vueltas en vez de medir el tiempo y escribir a mano lo que tarda la cámara. Ya reprueban.
- **Datos de la página:** quien lee el `.prom` es node_exporter, no Prometheus; una cuenta a mano daba una foto de más; `os.replace` entre discos truena, no copia.
- **El lector de texto estructurado** se comparó con el compilador de la planta. Lo que cambió está en el contrato, §5.5.

### Lo que sirve para `laser-planta`

- Hereda `casos`, `banda`, `silencio`, `gemelo` y `linea`. La tabla con lo que hace cada uno está en el contrato, §5.5.
- El gemelo y el PLC de Docker usan el puerto 5502: uno a la vez. `prueba_kit.py --solo 4` también lo usa.
- **Docker:** los cuidados están arriba, en «Al publicar». Si `docker build` se traba en `docker-credential-desktop get`, sirvió una configuración aparte sin `credsStore`: una carpeta con su `config.json` en `DOCKER_CONFIG`, y `DOCKER_HOST=unix://$HOME/.docker/run/docker.sock`.
- **No consultes el sitio cada pocos segundos para ver si ya publicó.** Tras varios minutos así, Vercel me contestó 403 con su comprobación contra bots. Mira el estado con `gh api …/commits/<sha>/status`, cada minuto, y abre el sitio cuando diga `success`. Esta vez la construcción tardó 11 minutos porque Vercel se trabó clonando.
- El BUILD de `sw.js` cuenta las páginas, no los kits: un cambio que solo toca un kit no lo mueve. Compara el zip en vivo con el de `dist/`.
- `dojo-planta:1` ya está construida. El contenedor se borró al terminar.

### Lo que falta

1. Un PLC físico, un encoder y una cámara con disparo por cable.
2. **Resuelto** (`89cd6954`): los mensajes para Claude Code de `laser-decidir` salieron con `@@TITULO@@`, `@@QUE_CONSTRUYO@@` y `@@RETO@@` sin llenar. Se encontró aquí y se arregló el mismo día; el detalle está en «Piloto 4».
3. El kit en Windows (WSL2) y en Linux: solo se corrió en esta Mac.
4. Que una persona haga la estación y tome el tiempo. Después de los últimos arreglos nadie la volvió a resolver desde cero.

## Piloto 6: lo que quedó (2026-12-25)

`laser-planta`, «El láser: a la planta», está publicada en [dojo.trueml.app/vision-industrial/laser-planta/](https://dojo.trueml.app/vision-industrial/laser-planta/): página completa (8 pasos, del 0 al 7; 18 conceptos, 8 cuentas a mano, 6 figuras, 6 fallas), kit con 6 partes por escribir y el examen de planta. Con ella el piloto tiene sus seis estaciones. **La cámara, la banda y las piezas son simuladas, y el PLC es de software.** Nada se probó con una cámara, un láser, un PLC físico ni una línea de verdad; la página lo dice.

### Lo que se probó

| Qué | Resultado |
|---|---|
| Kit resuelto desde cero en una copia limpia | 11 de 11 en verde y 1 opcional sin revisar. Lo hizo un subagente, como alumno, sin pistas: cuatro partes a la primera, `ciclo` a la segunda y `servicio` a la tercera. Leyó también algunas pruebas |
| Dos fallas y dos exámenes al azar, el mismo alumno | Las dos fallas cerradas; los dos exámenes, a la primera respuesta |
| El examen, con sus diez sorpresas | Las diez, completas: respuesta equivocada, entregar sin contestar, entregar sin arreglar, arreglar y entregar |
| El servicio en Linux, con systemd en Docker | Las cinco pruebas de `prueba_linux.sh`, con la solución de referencia. Volvió a latir 4.8 s después de `kill -9` y a los 2.7 s de regresar de versión, sin red. En otra corrida: 5.2 y 2.5 |
| Soluciones equivocadas | 58, todas reprobadas por su prueba |
| Las 6 fallas | Cada una pone en rojo su check y no acusa a ninguna función. El arreglo de la página cierra las seis |
| La página | A 375, 768, 1024 y 1440 px, sin desbordes. En vivo es idéntica a la local (BUILD `8fec0dbea7ec`, commit `0da8ff45`), y el kit que se baja de ahí es el mismo |

### Lo que falló en la revisión y se arregló

- **El R&R no era cruzado.** En el kit de Arma cada pieza cae en tres lugares propios, y `rr` calcula un R&R donde los tres montajes son los mismos para todas las piezas. En el Dojo ya es así: socavado 2.6 % de la tolerancia, ancho 4.5 %. El kit de Arma no se tocó.
- **La bitácora traía un renglón que systemd no escribe:** morir por SIGTERM cuenta como salida limpia.
- **Una prueba rechazaba un archivo válido:** `--script` no hace falta, uv lee solo las librerías que pide un `.py`.
- **Una trampa que ninguna prueba veía:** un motivo como «tiene 27.4 horas» cambia solo y `ciclo` llena la bitácora. Ya la atrapa la prueba de `pendiente`.
- La página explica ahora los cuatro cuadrados medios uno por uno, las opciones de `uv` y por qué en Linux hay un reinicio de más al encender: el programa arranca antes que el PLC.

### Lo que hay que saber

- **`ProtectSystem=strict` no hace nada en Docker sin `SYS_ADMIN`, y no avisa.** Se volvió a medir y está en el paso 6.
- `luz` y `vidrio` ya son dos claves del mundo del láser: el láser cansado y la ventana sucia eran la misma. Se repitieron las pruebas de `laser-ver`, `laser-decidir` y `laser-conectar`, y pasan.
- La estación corre en tiempo real. Con la Mac muy ocupada, `linea` falló una vez a media pieza; repetida, salió bien. La página lo avisa.
- **Una falla sin explicar.** Con el kit bajado del sitio, `version` salió en rojo 1 de 40 veces, y no se guardó el mensaje. No se pudo repetir. Tampoco falló el apagado: 150 avisos SIGTERM en momentos al azar salieron con 143 y `ESTADO` en 0. Si vuelve a pasar, copia el mensaje antes de correrla otra vez.
- El contenedor se borró al terminar. `visionparos-pg` y `registry` siguen corriendo.

### Lo que falta

1. Una cámara, un láser, un PLC físico y un R&R con piezas y manos de verdad.
2. El kit en Windows (WSL2) y en un Linux que no sea el de Docker.
3. Que una persona haga la estación y tome el tiempo. Después de los últimos arreglos nadie la volvió a resolver desde cero.
4. **En Arma tu servidor:** `grr.py` del láser sigue con cada pieza en sus propios tres lugares. El de `lamina-acero` está bien: cada montaje es el mismo para toda la placa.

## Piloto 7: lo que quedó (2026-12-25)

El piloto está cerrado: las seis estaciones se volvieron a hacer desde cero con el kit bajado del sitio, se corrigió lo que falló y se enlazaron con Arma tu servidor. **Aquí se para.** El dueño lo prueba y decide si se sigue con botellas, lámina, motor, patio y robot. No se empezó ningún otro proyecto.

### Lo que se probó

Cuatro subagentes hicieron de alumnos, con la página, las pruebas y las pistas. No son personas: leen rápido y saben programar. Muchos errores de principiante los metieron a propósito.

| Estación | Pruebas | Fallas | Renglones que escribe la persona | Palabras que hay que leer |
|---|---|---|---|---|
| 1 · base-1 | 16 de 16 | 6 de 6 | 49 | ≈ 5,100 |
| 2 · base-2 | 14 de 14 | 6 de 6 | 69 | ≈ 6,500 |
| 3 · laser-ver | 14 de 14 | 6 de 6 | ≈ 50 | ≈ 6,500 |
| 4 · laser-decidir | 14 de 14 | 6 de 6 | 79 | ≈ 6,900 |
| 5 · laser-conectar | 12 de 12 | 6 de 6 | 98 | ≈ 8,500 (cuenta también salidas y contratos) |
| 6 · laser-planta | 11 de 11, y 5 exámenes | 6 de 6 | 68 | ≈ 8,600 (igual) |

**Nadie ha tomado el tiempo de una persona.** Esa columna es lo que hay para calcularlo.

- Los hechos: 49 afirmaciones con fuente. 31 estaban bien; se corrigieron 18 (2 equivocadas, 15 demasiado tajantes, 1 sin fuente).
- Con el código final, los seis kits pasan su prueba completa, las dos apps pasan sus revisiones (de Arma, en Chrome, solo la parte que incluye los proyectos: `--solo base`) y los seis zips del sitio son idénticos a los probados. Commit `87b72183`, BUILD del Dojo `5bd3b41d9c1d` y de Arma `08102333c446`.
- La coherencia entre estaciones, visor, contrato y Arma: valores, puertos y registros coinciden. Se corrigieron 7 frases confusas y 12 detalles.
- `version`, el rojo sin explicar del piloto 6: **240 corridas en verde** (80 aquí y 160 del alumno, hasta tres a la vez). No se repitió. Queda abierto.

### Lo que falló y se arregló

- **Cinco fallas se cerraban sin quitar la causa:** subir la exposición con el láser cansado, bajar la banda con la cámara en modo reloj, calibrar con la cámara floja (en dos estaciones) y corregir dentro de `instalacion/`. `romper.py --verificar` ya no las acepta y dice por qué (`parche`, en el contrato, «Cómo se escribe una falla»). Tampoco cierra si `config.toml` quedó cambiado por una prueba.
- **La ronda Romper no decía cómo arreglar nada con las manos.** `uv run correr.py manos` solo salía en el catálogo de respuestas. Ya lo dicen la página y `romper.py`.
- **Con la cámara girada, poner 30° para confirmar la causa daba 2.56** en vez de 3.03: la cámara simulada se movía con la configuración. Ahora se queda donde quedó (`angulo_fijo`).
- **Pruebas que dejaban pasar errores:** `sombra` con una zanja sola, `nube` mirando a un solo vecino, `decidir` con los defectos antes que las dudas, `ciclo` con la pieza 0 y sin pausa. Cada uno tiene su caso y su mutante.
- **Mensajes que despistaban:** `orden` cuando se olvida que `leer` da una lista, `a_pixel`, y el lector de texto estructurado con `ELIF`, `THEN`, `:` y `#`.
- **El reto de apagar el PLC prometía 2 segundos** y a veces tarda 3.5: `pymodbus` espera 2.01 s antes de avisar un corte a media pregunta (medido). La página ya lo dice.
- **La página de `laser-conectar`** enseñaba una salida de otro comando y decía que los 1,227 perfiles incluían 20 µs que no incluyen.
- **Cuentas a mano sin su dato**, fuera de orden o con etiquetas que no decían nada; y el análisis de varianza de `laser-planta`, sin un ejemplo con números.

### Lo nuevo

- En Arma, la página del láser trae **«Prográmalo tú»** (al principio y al final), que lleva a la estación 1; en inglés dice que el Dojo está en español. Se declara en `content/proyectos/indice.json`, `dojo`.
- En cada estación, arriba: el enlace a la escena en 3D y el aviso de que todo es simulado, nada se probó con el equipo de una planta y estos programas nunca protegen a una persona. Al final, el botón a la estación que sigue. Sale de `escena`, en `ramas.json`.

### Costo medido

| | Límite semanal |
|---|---|
| Las seis estaciones (pilotos 1 a 6) | de 1 % a 5 %: **≈ 4 puntos** |
| Esta revisión (piloto 7) | de 5 % a 7 %: **≈ 2 puntos** |
| **El piloto completo** | **≈ 6 puntos**, cerca de 1 por estación con todo y revisión |
| Las otras 20 estaciones, si cuestan igual | **≈ 20 puntos con la tarifa de hoy; ≈ 40 desde el 3 de enero de 2027**, cuando el uso vuelve a contar completo. Es una cuenta, no una medida |

El medidor solo da enteros, así que cada lectura puede fallar por un punto: las 20 podrían ser de 17 a 23 hoy, o de 33 a 47 después. La fase 0 no se midió. El plan esperaba entre 12 y 42 puntos para el piloto, a tarifa normal. Los otros proyectos pueden salir más caros: el robot pide URSim, y el patio y el motor traen piezas que aquí no se tocaron.

### Lo que falta

1. **Nada se probó con equipo real:** ni cámara, ni láser, ni encoder, ni PLC físico, ni una línea. El R&R sale de un simulador.
2. Que una persona haga el piloto y tome el tiempo.
3. El kit en Windows (WSL2) y en un Linux que no sea el de Docker. El sitio en Safari y Firefox.
4. Una rueda del encoder gastada no se nota en el largo que mide `planta.py`, porque pide siempre 3,700 fotos. La página lo dice.
5. systemd levanta el programa si muere, no si se traba: falta `WatchdogSec`. La página lo dice.
6. El hollín sobre el cordón sale NG con un poro que no existe, y un cráter lejos del cordón sale OK. Son límites de `medir`; la página los enseña como parte del reto.
7. No se pudieron leer IEC 60825-1, IEC 61131-3 ni el manual de la AIAG, que se venden; se usó lo que publican otros.
8. En Arma tu servidor, `grr.py` del láser sigue con cada pieza en sus propios tres lugares (viene del piloto 6).
9. En `prueba_linux.sh` y `prueba_st.sh` no cambió nada, y no se repitieron en Docker.
