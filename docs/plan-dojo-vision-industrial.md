# Plan: rama «Visión industrial» del Dojo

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
